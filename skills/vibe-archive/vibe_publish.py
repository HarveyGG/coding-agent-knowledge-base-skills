"""Submit explicitly selected Vibe files to a private GitHub knowledge branch."""

import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote


REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
ADR_DIRECTORY = {"adr", "adrs", "architecture-decision-records", "architectural-decision-records"}
ADR_NAME = re.compile(
    r"^(?:adr|architectur(?:e|al)[._ -]+decision[._ -]+records?)(?:[. _:-]|$)",
    re.IGNORECASE,
)
ADR_NUMBERED = re.compile(r"^[0-9]{4,}-[a-z0-9][a-z0-9-]*$", re.IGNORECASE)
TYPES = {".docs": "docs", ".lessons": "lessons", ".spec": "spec", ".scripts": "scripts"}
SECRET = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{24,}|"
    rb"\bgithub_pat_[A-Za-z0-9_]{24,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
)
COMMIT = """
mutation($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}
"""


class PublishError(ValueError):
    pass


class ApiError(PublishError):
    def __init__(self, operation, status=None):
        self.status = status
        super().__init__(f"GitHub {operation} failed" + (f" (HTTP {status})" if status else ""))


@dataclass(frozen=True)
class Publication:
    client: str
    repo: str
    knowledge: dict
    repository_info: dict
    source: str
    source_info: dict
    branch: str
    source_sha: str
    additions: list
    root: Path
    project: str


def git(cwd, *args):
    result = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=10
    )
    if result.returncode:
        raise PublishError(f"Cannot resolve Git {args[0]} for the active checkout")
    return result.stdout.rstrip("\n")


def repo_name(origin):
    match = re.fullmatch(
        r"(?:https://github\.com/|(?:ssh://)?git@github\.com[:/])"
        r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", origin
    )
    if not match:
        raise PublishError("The source checkout needs an unambiguous GitHub origin")
    return match[1]


def api(client, path, payload=None, operation="request", *, method=None):
    args = [client, "api", "--hostname", "github.com", path]
    if method:
        args += ["--method", method]
    if payload is not None:
        args += ["--input", "-"]
    try:
        result = subprocess.run(
            args, input=json.dumps(payload) if payload is not None else None,
            capture_output=True, text=True, timeout=45
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ApiError(operation) from error
    if result.returncode:
        status = re.search(r"\(HTTP (\d{3})\)", result.stderr)
        raise ApiError(operation, int(status[1]) if status else None)
    try:
        data = json.loads(result.stdout)
    except ValueError as error:
        raise ApiError(operation) from error
    if isinstance(data, dict) and data.get("errors"):
        raise ApiError(operation)
    return data


def is_adr(path, text):
    heading = next((line[2:].strip() for line in text.splitlines()
                    if line.startswith("# ")), "")
    return (
        any(part.lower() in ADR_DIRECTORY for part in path.parts[2:-1])
        or bool(ADR_NAME.match(path.stem))
        or bool(ADR_NUMBERED.fullmatch(path.stem))
        or bool(ADR_NAME.match(heading))
    )


def is_archived_spec(path, *, remote=False):
    parts = Path(path).parts
    if remote:
        return (len(parts) >= 8 and parts[0] == "projects" and parts[2] == "modules"
                and parts[4] == "spec" and parts[6].lower() == "archived")
    return len(parts) >= 5 and parts[1] == ".spec" and parts[3].lower() == "archived"


def artifact_path(name):
    path = Path(name)
    if path.is_absolute() or any(not PART.fullmatch(part.lstrip(".")) or part in (".", "..") for part in path.parts):
        raise PublishError("Use safe paths relative to .vibe-kb")
    if len(path.parts) < 3 or path.parts[1] not in TYPES:
        raise PublishError("Expected module/.docs, .lessons, .spec or .scripts")
    if path.parts[1] == ".spec" and len(path.parts) < 4:
        raise PublishError("A .spec artifact must belong to a ticket or project")
    return path


def remote_path(project, path):
    module, category, *remaining = path.parts
    return "/".join(("projects", project, "modules", module, TYPES[category], *remaining))


def local_artifact(root, path):
    cursor = root
    if cursor.is_symlink():
        raise PublishError("Unsafe knowledge directory")
    for part in path.parts:
        cursor /= part
        if cursor.is_symlink():
            raise PublishError("Symlink artifacts and directories cannot be uploaded")
    return cursor


def read_files(root, project, files, *, merged_archive=False, include_archived=False):
    # A merge reconciles a round that may contain several daily archive batches.
    limit = 300 if merged_archive else 30
    minimum = 0 if merged_archive else 1
    if not minimum <= len(files) <= limit:
        raise PublishError(f"Select {minimum} to {limit} explicitly named artifacts")
    if not PART.fullmatch(project):
        raise PublishError("Invalid configured project name")
    additions = []
    for name in sorted(set(files)):
        path = artifact_path(name)
        if is_archived_spec(path) and not include_archived:
            raise PublishError(f"Archived spec stays local: {name}. Use --include-archived only when explicitly requested.")
        if path.suffix not in {".md", ".py", ".sh", ".js", ".ts", ".sql"} or (
            path.parts[1] != ".scripts" and path.suffix != ".md"
            and not (merged_archive and path.parts[1] == ".spec")
        ):
            raise PublishError("Select Markdown or an allowed reusable script")
        cursor = local_artifact(root, path)
        if not cursor.is_file():
            raise PublishError("Selected artifact is not a regular file")
        with cursor.open("rb") as stream:
            content = stream.read(256 * 1024 + 1)
        if len(content) > 256 * 1024 or b"\0" in content or SECRET.search(content):
            raise PublishError("Artifact rejected: size, binary data, or suspected secret")
        text = content.decode("utf-8")
        if path.parts[1] == ".docs" and is_adr(path, text):
            raise PublishError(
                f"ADR files cannot be published under .docs: {name}. "
                "Use .spec/<project>/adr/ or .spec/<project>/archived/adr/."
            )
        additions.append({"path": remote_path(project, path), "contents": base64.b64encode(content).decode()})
    if sum(len(row["contents"]) for row in additions) > 1024 * 1024:
        raise PublishError("Archive exceeds the batch size limit")
    return additions


def head(client, repo, branch):
    try:
        value = api(client, f"repos/{repo}/git/ref/heads/{quote(branch, safe='/')}",
                    operation="branch lookup")["object"]["sha"]
    except ApiError as error:
        if error.status in (404, 409):
            return None
        raise
    if not SHA.fullmatch(value):
        raise PublishError("Unexpected knowledge branch revision")
    return value


def ensure_publication_base(client, repo, base, repo_info):
    revision = head(client, repo, base)
    if revision:
        return revision
    if base != repo_info.get("default_branch"):
        raise PublishError("Missing knowledge publication branch differs from the repository default")
    branches = api(client, f"repos/{repo}/branches?per_page=1", operation="knowledge repository branch listing")
    if branches != []:
        # Another publisher may have initialized it between the ref and branch lookups.
        revision = head(client, repo, base)
        if revision:
            return revision
        raise PublishError("Knowledge publication branch is missing from a non-empty repository")

    try:
        api(client, f"repos/{repo}/contents/README.md", {
            "branch": base,
            "message": "Initialize Vibe knowledge repository",
            "content": base64.b64encode(b"# Vibe Knowledge Repository\n").decode(),
        }, operation="knowledge repository initialization", method="PUT")
    except ApiError:
        revision = head(client, repo, base)
        if revision:
            return revision
        raise
    revision = head(client, repo, base)
    if not revision:
        raise PublishError("Could not verify the initialized knowledge publication branch")
    return revision


def matches(client, repo, revision, additions):
    for entry in additions:
        try:
            current = api(client, f"repos/{repo}/contents/{quote(entry['path'], safe='/')}"
                          f"?ref={revision}", operation="artifact verification")
        except ApiError as error:
            if error.status == 404:
                return False
            raise
        if not isinstance(current, dict) or current.get("type") != "file":
            return False
        if current.get("encoding") != "base64" or "".join(current["content"].split()) != entry["contents"]:
            return False
    return True


def prepare_publication(checkout, files, result, *, merged_pr=None, include_archived=False):
    primary = Path(git(checkout, "worktree", "list", "--porcelain", "-z")
                   .split("\0", 1)[0].removeprefix("worktree "))
    root = primary / ".vibe-kb"
    config_path = root / "vibe-kb-config.json"
    if root.is_symlink() or config_path.is_symlink():
        raise PublishError("Unsafe Vibe knowledge config path")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    project = config["project"]
    additions = read_files(root, project, files, merged_archive=merged_pr is not None,
                           include_archived=include_archived)
    result["local_files"] = [str(root / path) for path in sorted(set(files))]
    knowledge = config.get("knowledge") or {}
    repo = knowledge.get("repository", "")
    if not isinstance(repo, str) or not REPO.fullmatch(repo):
        raise PublishError("Configure knowledge.repository as owner/repo")
    result["repository"] = repo
    if knowledge.get("access") != "github-cli":
        raise PublishError("Configure knowledge.access as github-cli")
    primary_origin = repo_name(git(primary, "remote", "get-url", "origin"))
    source = repo_name(git(checkout, "remote", "get-url", "origin"))
    if source.lower() != primary_origin.lower():
        raise PublishError("Active checkout origin differs from the primary workspace")
    if source.lower() == repo.lower():
        raise PublishError("The knowledge repository must be separate from the business source")
    branch = git(checkout, "symbolic-ref", "--short", "HEAD") if merged_pr is None else None
    source_sha = git(checkout, "rev-parse", "HEAD")
    if not SHA.fullmatch(source_sha):
        raise PublishError("The business branch has no valid commit")
    client = "gh"
    source_info = api(client, f"repos/{source}", operation="source verification")
    kb_info = api(client, f"repos/{repo}", operation="knowledge repository verification")
    if (source_info.get("full_name", "").lower() != source.lower()
            or kb_info.get("full_name", "").lower() != repo.lower()
            or kb_info.get("private") is not True):
        raise PublishError("Source identity or private knowledge repository could not be verified")
    if merged_pr is None and branch == source_info["default_branch"]:
        raise PublishError("Select a business development branch before publishing")
    if not isinstance(source_info.get("id"), int):
        raise PublishError("GitHub source repository ID is missing")
    if merged_pr is not None:
        pr = api(client, f"repos/{source}/pulls/{merged_pr}", operation="merged PR verification")
        if (pr.get("merged") is not True or pr.get("number") != merged_pr
                or pr.get("merge_commit_sha") != source_sha
                or pr["base"]["repo"]["id"] != source_info["id"]
                or pr["base"]["ref"] != source_info["default_branch"]):
            raise PublishError("Use a checkout at the exact verified default-branch PR merge SHA")
        branch = pr["head"]["ref"]
        if (pr["head"].get("repo") or {}).get("id") != source_info["id"]:
            raise PublishError("Merged knowledge archive requires a same-repository PR")
        result["merged_pr"] = merged_pr
        result["business_head_sha"] = pr["head"]["sha"]
    return Publication(client, repo, knowledge, kb_info, source, source_info, branch, source_sha, additions, root, project)


def merged_rounds(client, source, branch, source_info):
    # The most recent merged PR is the boundary between uses of the same branch.
    # Paginate closed PRs by the source owner and branch to find the merge epoch.
    owner = source.split("/")[0]
    page = 1
    merged = []
    while True:
        batch = api(client, f"repos/{source}/pulls?state=closed&head={quote(owner + ':' + branch)}"
                    f"&per_page=100&page={page}", operation="development round lookup")
        merged.extend(pr for pr in batch if pr.get("merged_at")
                      and pr.get("head", {}).get("ref") == branch
                      and (pr.get("head", {}).get("repo") or {}).get("id") == source_info["id"])
        if len(batch) < 100:
            break
        page += 1
        if page > 10:
            raise PublishError("Cannot establish development round within the lookup limit")
    return sorted(merged, key=lambda pr: (pr["merged_at"], pr["number"]))


def mapped_branch(source_id, branch, previous_pr):
    slug = re.sub(r"[^a-z0-9-]+", "-", branch.lower()).strip("-")[:42] or "branch"
    digest = hashlib.sha256(branch.encode()).hexdigest()[:16]
    return f"vibe/{source_id}/{slug}-{digest}/{previous_pr}"


def publish(checkout, files, result, *, include_archived=False):
    context = prepare_publication(checkout, files, result, include_archived=include_archived)
    client, repo, source = context.client, context.repo, context.source
    branch, source_sha, additions = context.branch, context.source_sha, context.additions
    source_info = context.source_info
    rounds = merged_rounds(client, source, branch, source_info)
    last = rounds[-1] if rounds else None
    if last and last["head"].get("sha") == source_sha:
        raise PublishError("This development round has already merged. Start a new branch or use the authorized correction flow.")
    slug = re.sub(r"[^a-z0-9-]+", "-", branch.lower()).strip("-")[:42] or "branch"
    target = mapped_branch(source_info["id"], branch, last["number"] if last else 0)
    result["branch"] = target
    base = context.knowledge.get("publish_branch", "main")
    if not isinstance(base, str) or base.startswith("vibe/") or not re.fullmatch(r"[A-Za-z0-9_./-]+", base):
        raise PublishError("Invalid knowledge publication branch")
    base_revision = ensure_publication_base(client, repo, base, context.repository_info)
    revision = head(client, repo, target)
    if revision is None:
        revision = base_revision
        try:
            api(client, f"repos/{repo}/git/refs", {"ref": f"refs/heads/{target}", "sha": revision},
                operation="development branch creation")
        except ApiError as error:
            current = head(client, repo, target) if error.status == 422 else None
            if not current:
                raise
            revision = current
    if matches(client, repo, revision, additions):
        return revision, additions
    payload = {"query": COMMIT, "variables": {"input": {
        "branch": {"repositoryNameWithOwner": repo, "branchName": target},
        "expectedHeadOid": revision,
        "message": {"headline": f"Archive Vibe findings for {slug}",
                    "body": f"Vibe-Source: {source}\nVibe-Branch: {branch}\nVibe-Source-Commit: {source_sha}"},
        "fileChanges": {"additions": additions},
    }}}
    try:
        response = api(client, "graphql", payload, operation="archive commit")
        oid = response["data"]["createCommitOnBranch"]["commit"]["oid"]
        if not SHA.fullmatch(oid):
            raise ValueError("Invalid commit revision")
        return oid, additions
    except (ApiError, ValueError, KeyError, TypeError) as error:
        try:
            current = head(client, repo, target)
            if current and current != revision and matches(client, repo, current, additions):
                return current, additions
            if current == revision:
                reason = str(error) if isinstance(error, ApiError) else "Unexpected GitHub commit response"
                raise PublishError(f"{reason}. Branch head is unchanged. Review access, then retry.") from error
        except ApiError:
            pass
        result["status"] = "unverified"
        raise PublishError("Remote commit outcome is unverified. Check the branch before retrying.") from error


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--file", action="append", required=True)
    parser.add_argument("--include-archived", action="store_true")
    args = parser.parse_args()
    result = {"status": "failed", "local_files": args.file}
    try:
        oid, additions = publish(args.checkout.resolve(), args.file, result, include_archived=args.include_archived)
        result.update(status="published", sha=oid, files=[
            f"https://github.com/{result['repository']}/blob/{oid}/{quote(row['path'], safe='/')}"
            for row in additions
        ])
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        result["error"] = str(error) if isinstance(error, PublishError) else "Local archive inputs or remote response could not be validated"
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "published" else 1


if __name__ == "__main__":
    sys.exit(main())
