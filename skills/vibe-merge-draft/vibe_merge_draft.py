"""Preview and explicitly apply published knowledge changes to local Vibe drafts."""

import argparse
import base64
from difflib import unified_diff
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory, mkdtemp

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vibe-archive"))
from vibe_publish import PART, REPO, SECRET, SHA, TYPES, PublishError, api, git, head


LIMIT = 256 * 1024
CATEGORY = {key: TYPES[key] for key in (".docs", ".lessons", ".spec")}


def regular_path(root, name):
    path = root
    parts = Path(name).parts
    for index, part in enumerate(parts):
        path /= part
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            continue
        expected = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
        if not expected(mode):
            raise PublishError(f"Expected a regular file or directory at {path}")
    return path


def checked_text(data):
    if data is not None:
        if len(data) > LIMIT or b"\0" in data or SECRET.search(data):
            raise PublishError("A selected version is oversized, binary, or contains a suspected secret")
        data.decode("utf-8")
    return data


def read_draft(path):
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
            return checked_text(stream.read(LIMIT + 1))
    except FileNotFoundError:
        return None


def diff(before, after, left, right):
    lines = unified_diff((before or b"").decode().splitlines(keepends=True),
                         (after or b"").decode().splitlines(keepends=True),
                         fromfile=left, tofile=right)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def report_change(row, before, after, remote):
    patch = diff(before, after, "local before", "local after")
    lines = patch.splitlines()[2:]
    return {
        "local_path": row["local_path"],
        "action": "added" if before is None else "deleted" if after is None else "modified",
        "lines_added": sum(line.startswith("+") for line in lines),
        "lines_removed": sum(line.startswith("-") for line in lines),
        "diff": patch,
        "previous_local_edits": row["local_changes"],
        "local_diff_from_published_main": diff(remote, after, "published main", "local after"),
    }


def remote_tree(client, repo, revision):
    commit = api(client, f"repos/{repo}/git/commits/{revision}", operation="published knowledge revision")
    tree_sha = commit["tree"]["sha"]
    if not SHA.fullmatch(tree_sha):
        raise PublishError("Unexpected published tree revision")
    tree = api(client, f"repos/{repo}/git/trees/{tree_sha}?recursive=1", operation="published knowledge paths")
    if tree.get("truncated") is not False:
        raise PublishError("GitHub returned an incomplete knowledge tree")
    return {entry["path"]: entry for entry in tree["tree"]}


def remote_text(client, repo, entry):
    if entry is None:
        return None
    oid = entry["sha"]
    if (entry["type"] != "blob" or entry["mode"] not in {"100644", "100755"}
            or not SHA.fullmatch(oid) or entry.get("size", 0) > LIMIT):
        raise PublishError("Selected published path is not a supported regular Markdown file")
    blob = api(client, f"repos/{repo}/git/blobs/{oid}", operation="published knowledge file")
    if blob["encoding"] != "base64":
        raise PublishError("Unexpected published file encoding")
    return checked_text(base64.b64decode("".join(blob["content"].split()), validate=True))


def merge_versions(local, base, remote):
    if remote is None:
        return None, "Document is absent from published main; review the deletion separately."
    if local == base:
        return remote, None
    if remote == base or local == remote:
        return local, None
    if local is None or base is None:
        return None, "Overlapping additions or edits to a locally deleted document."
    with TemporaryDirectory() as directory:
        files = [Path(directory) / name for name in ("draft", "base", "main")]
        for path, data in zip(files, (local, base, remote), strict=True):
            path.write_bytes(data)
        merged = subprocess.run(
            ["git", "merge-file", "--stdout", "--diff3", "-L", "LOCAL DRAFT",
             "-L", "SHARED BASE", "-L", "PUBLISHED MAIN", *files],
            capture_output=True, timeout=15,
        )
    if merged.returncode >= 128 or merged.returncode < 0:
        raise PublishError("Git could not perform the text merge")
    if merged.returncode:
        return None, merged.stdout.decode()
    return checked_text(merged.stdout), None


def write_atomic(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def replace_draft(path, original, merged, backup):
    if merged is None:
        backup.parent.mkdir(parents=True, exist_ok=True)
        os.rename(path, backup)
        try:
            if read_draft(backup) != original or path.exists() or path.is_symlink():
                raise PublishError(f"Draft changed while applying: {path}")
        except (OSError, ValueError):
            try:
                os.link(backup, path)
            except FileExistsError:
                pass  # Preserve the newer editor save and the backup.
            raise
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if original is not None else 0o600
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        moved = False
        try:
            os.fchmod(stream.fileno(), mode)
            stream.write(merged)
            stream.flush()
            os.fsync(stream.fileno())
            if original is not None:
                backup.parent.mkdir(parents=True, exist_ok=True)
                os.rename(path, backup)
                moved = True
                if read_draft(backup) != original:
                    raise PublishError(f"Draft changed while applying: {path}")
            # Create the replacement without overwriting any file saved by an editor in the meantime.
            os.link(temporary, path)
        except (OSError, PublishError):
            if moved:
                try:
                    os.link(backup, path)
                except FileExistsError:
                    pass  # An editor's newer file stays in place; the original remains in the backup.
            raise
        finally:
            temporary.unlink(missing_ok=True)


def selections(module, names):
    if not PART.fullmatch(module) or len(names) != len(set(names)) or not 1 <= len(names) <= 30:
        raise PublishError("Choose one valid module and up to 30 distinct documents")
    for name in sorted(names):
        path = Path(name)
        parts = path.parts
        if (path.as_posix() != name or len(parts) < 2 or parts[0] not in CATEGORY
                or (parts[0] == ".spec" and len(parts) < 3)
                or path.suffix != ".md" or any(not PART.fullmatch(part) for part in parts[1:])):
            raise PublishError("Choose module-relative Markdown under .docs, .lessons, or a ticket .spec")
        yield f"{module}/{name}", "/".join((CATEGORY[parts[0]], *parts[1:]))


def prepare(args, root, result):
    config = json.loads(regular_path(root, "vibe-kb-config.json").read_text(encoding="utf-8"))
    knowledge = config["knowledge"]
    repo, project = knowledge["repository"], config["project"]
    if (not REPO.fullmatch(repo) or not PART.fullmatch(project)
            or knowledge["access"] != "github-cli" or knowledge.get("publish_branch", "main") != "main"):
        raise PublishError("Configure a GitHub CLI private knowledge repository with main as its publication branch")
    selected = list(selections(args.module, args.file))
    resolutions = {}
    selected_names = {name for name, _ in selected}
    removals = {f"{args.module}/{name}" for name in args.delete_removed}
    if not removals <= selected_names:
        raise PublishError("Select each requested removal with --file")
    for resolution in args.resolve:
        name, separator, candidate = resolution.partition("=")
        name = f"{args.module}/{name}"
        if not separator or not candidate or name not in selected_names or name in resolutions:
            raise PublishError("Provide unique resolutions as selected module-relative path=candidate file")
        resolutions[name] = Path(candidate)
    client = "gh"
    info = api(client, f"repos/{repo}", operation="private knowledge repository verification")
    if (info["full_name"].lower() != repo.lower() or info["private"] is not True
            or info["default_branch"] != "main" or not isinstance(info["id"], int)):
        raise PublishError("Could not verify the configured private knowledge main")
    latest = head(client, repo, "main")
    if not latest:
        raise PublishError("Published knowledge main has no commit")
    state_path = regular_path(root, ".merge-draft/bases.json")
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    source = f"projects/{project}/modules/{args.module}"
    changes = []
    writes = []
    trees = {latest: remote_tree(client, repo, latest)}
    for local_name, relative in selected:
        remote_name = f"{source}/{relative}"
        key = f"{info['id']}:{remote_name}"
        recorded = state.get(key)
        if args.base and recorded and args.base != recorded:
            raise PublishError(f"Explicit base differs from the recorded base for {local_name}")
        local = read_draft(regular_path(root, local_name))
        base_sha = recorded if key in state else args.base
        first_import = local is None and key not in state and args.base is None
        if not first_import and (not isinstance(base_sha, str) or not SHA.fullmatch(base_sha)):
            raise PublishError(f"No verified base recorded for {local_name}; supply its known --base SHA")
        if not first_import and base_sha not in trees:
            comparison = api(client, f"repos/{repo}/compare/{base_sha}...{latest}", operation="published base ancestry")
            if comparison.get("merge_base_commit", {}).get("sha") != base_sha:
                raise PublishError("The supplied base is outside the published main history")
            trees[base_sha] = remote_tree(client, repo, base_sha)
        base = None if first_import else remote_text(client, repo, trees[base_sha].get(remote_name))
        remote = remote_text(client, repo, trees[latest].get(remote_name))
        merged, conflict = merge_versions(local, base, remote)
        remote_deleted = base is not None and remote is None
        delete_local = local_name in removals
        if delete_local and (not remote_deleted or local is None):
            raise PublishError(f"Local removal requires a verified remote deletion and an existing draft: {local_name}")
        if delete_local or (recorded and local is None and remote is None):
            conflict = None
        resolved = local_name in resolutions
        if resolved:
            if not conflict or remote is None:
                raise PublishError(f"Resolution requires an existing published document with a conflict: {local_name}")
            if not resolutions[local_name].is_file():
                raise PublishError(f"Resolution file is missing for {local_name}")
            merged = read_draft(resolutions[local_name])
            if merged is None:
                raise PublishError(f"Resolution file is missing for {local_name}")
        blocked = bool(conflict) and not resolved
        if blocked:
            status = "conflict"
        elif delete_local:
            status = "delete"
        elif resolved:
            status = "resolved"
        elif first_import:
            status = "import"
        else:
            status = "unchanged" if merged == local else "update"
        changes.append({
            "local_path": local_name, "remote_path": remote_name, "base_sha": base_sha,
            "local_sha256": digest(local), "base_sha256": digest(base), "remote_sha256": digest(remote),
            "result_sha256": digest(merged),
            "status": status,
            "remote_deleted": remote_deleted,
            "local_changes": diff(base, local, "base", "local draft"),
            "remote_changes": diff(base, remote, "base", "published main"),
            "proposed_changes": "" if blocked else diff(local, merged, "local draft", "merged draft"),
            "conflict": conflict,
        })
        writes.append((local_name, local, merged, key, remote))
    preview = {
        "workspace": str(root), "checkout": str(args.checkout), "repository": repo,
        "repository_id": info["id"], "main_sha": latest, "module": args.module, "changes": changes,
        "remote_deletions": [
            {"local_path": row["local_path"], "remote_path": row["remote_path"],
             "message": ("远端已删除，本地没有该文件" if row["local_sha256"] is None
                         else "远端已删除，等待确认移除本地原稿" if row["status"] == "delete"
                         else "远端已删除，本地原稿已保留")}
            for row in changes if row["remote_deleted"]
        ],
    }
    token = digest(json.dumps(preview, ensure_ascii=False, sort_keys=True).encode())
    result.update(preview)
    if any(row["status"] == "conflict" for row in changes):
        result["status"] = "conflict"
        if args.approve:
            raise PublishError("Prepare explicit conflict resolutions and preview again before applying")
        return
    result.update(status="preview", approval_token=token)
    if not args.approve:
        return
    if args.approve != token:
        raise PublishError("Preview changed. Review the new comparison and obtain fresh approval")
    if head(client, repo, "main") != latest:
        raise PublishError("Published main moved. Generate a fresh preview")
    for local_name, local, *_ in writes:
        if read_draft(regular_path(root, local_name)) != local:
            raise PublishError("A local draft changed. Generate a fresh preview")

    result["status"] = "applying"
    backups = Path(mkdtemp(prefix="originals-", dir=state_path.parent)) if any(
        local != merged for _, local, merged, _, _ in writes
    ) else None
    result.update(backup_directory=str(backups) if backups else None, applied_paths=[], applied_diff=[])
    for row, (local_name, local, merged, key, remote) in zip(changes, writes, strict=True):
        path = regular_path(root, local_name)
        if merged != local:
            if read_draft(path) != local:
                raise PublishError(f"Draft changed while applying: {local_name}")
            replace_draft(path, local, merged, backups / local_name)
            result["applied_paths"].append(local_name)
            after = read_draft(regular_path(root, local_name))
            if after != merged:
                raise PublishError(f"A concurrent edit prevented verification of the applied diff: {local_name}")
            result["applied_diff"].append(report_change(row, local, after, remote))
            if row["status"] == "delete":
                for deletion in result["remote_deletions"]:
                    if deletion["local_path"] == local_name:
                        deletion["message"] = "远端已删除，本地原稿已按确认移至备份"
        if state.get(key) != latest:
            state[key] = latest
            write_atomic(state_path, (json.dumps(state, sort_keys=True, indent=2) + "\n").encode(), 0o600)
    result["status"] = "applied" if result["applied_paths"] else "unchanged"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--module", required=True)
    parser.add_argument("--file", required=True, action="append", help="Path relative to the selected module")
    parser.add_argument("--base", help="Known published commit for files without a recorded base")
    parser.add_argument("--resolve", default=[], action="append", metavar="PATH=FILE",
                        help="Explicit candidate file for a conflict, using its module-relative path")
    parser.add_argument("--delete-removed", default=[], action="append", metavar="PATH",
                        help="Preview moving a verified remotely deleted draft into local backup")
    parser.add_argument("--approve", help="Token from an explicitly approved clean preview")
    args = parser.parse_args()
    result = {"status": "failed"}
    try:
        args.checkout = args.checkout.resolve()
        listing = git(args.checkout, "worktree", "list", "--porcelain", "-z")
        primary = Path(listing.split("\0", 1)[0].removeprefix("worktree "))
        root = primary / ".vibe-kb"
        if root.is_symlink() or not root.is_dir():
            raise PublishError("Initialize a regular .vibe-kb workspace before merging drafts")
        if args.approve:
            lock = regular_path(root, ".merge-draft/lock")
            lock.parent.mkdir(mode=0o700, exist_ok=True)
            fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w") as stream:
                fcntl.flock(stream, fcntl.LOCK_EX)
                prepare(args, root, result)
        else:
            prepare(args, root, result)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        result["status"] = "partial" if result.get("applied_paths") else "failed"
        result["error"] = str(error) if isinstance(error, PublishError) else "Local or published merge inputs could not be validated"
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {"preview", "applied", "unchanged"} else 1


if __name__ == "__main__":
    sys.exit(main())
