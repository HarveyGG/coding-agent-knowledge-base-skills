"""Preview and publish explicitly approved Vibe files to knowledge main."""

import argparse
import base64
from difflib import unified_diff
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

from wiki_index import render_wiki_index

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vibe-archive"))
from vibe_publish import (
    ApiError, COMMIT, PublishError, SECRET, SHA, api, artifact_path, head, is_archived_spec,
    local_artifact, mapped_branch, matches, merged_rounds, prepare_publication, remote_path,
)


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def describe(client, repo, baseline, entry, *, generated=False):
    after = base64.b64decode(entry["contents"])
    try:
        before = api(client, f"repos/{repo}/contents/{quote(entry['path'], safe='/')}?ref={baseline}",
                     operation="publication preview")
    except ApiError as error:
        if error.status != 404:
            raise
        old = None
    else:
        if not isinstance(before, dict) or before.get("type") != "file" or before.get("encoding") != "base64":
            raise PublishError("Selected target is not a regular text file")
        old = base64.b64decode("".join(before["content"].split()), validate=True)
    change = "unchanged" if old == after else "add" if old is None else "update"
    description = {"remote_path": entry["path"], "change": change,
                   "before_sha256": None if old is None else checksum(old), "after_sha256": checksum(after)}
    if generated:
        old_bytes = old if old is not None else b""
        if SECRET.search(old_bytes):
            raise PublishError("Existing README contains a suspected secret and cannot be previewed")
        description["generated"] = True
        description["diff"] = "\n".join(unified_diff(old_bytes.decode().splitlines(), after.decode().splitlines(),
                                                     fromfile="main/README.md", tofile="generated/README.md",
                                                     lineterm=""))
    return description


def generated_readme(client, repo, baseline, documents, deletions=()):
    revision = api(client, f"repos/{repo}/git/commits/{baseline}", operation="knowledge baseline tree lookup")
    tree_sha = revision["tree"]["sha"]
    tree = api(client, f"repos/{repo}/git/trees/{tree_sha}?recursive=1", operation="knowledge index input")
    if tree.get("truncated") is not False:
        raise PublishError("GitHub did not return a complete knowledge tree; Wiki preview is blocked")
    files = {entry["path"]: entry["mode"] for entry in tree["tree"]}
    for path in ["README.md", *(document["path"] for document in documents)]:
        if files.get(path, "100644") not in {"100644", "100755"}:
            raise PublishError(f"Selected target is not a regular file: {path}")
    for document in documents:
        files.setdefault(document["path"], "100644")
    for path in deletions:
        files.pop(path, None)
    content = render_wiki_index(files.items()).encode()
    return {"path": "README.md", "contents": base64.b64encode(content).decode()}


def absent(client, repo, revision, path):
    try:
        api(client, f"repos/{repo}/contents/{quote(path, safe='/')}?ref={revision}", operation="archive removal verification")
    except ApiError as error:
        if error.status == 404:
            return True
        raise
    return False


def archive_deletions(context, paths, archive_from):
    deletions = []
    for value in archive_from:
        path = artifact_path(value)
        parts = path.parts
        if (path.as_posix() != value or parts[1] != ".spec"
                or is_archived_spec(path) or value in paths):
            raise PublishError("Archive source must be an unselected active project artifact")
        destination = Path(*parts[:3], "archived", *parts[3:])
        if local_artifact(context.root, path).exists() or not local_artifact(context.root, destination).is_file():
            raise PublishError(f"Move {value} to {destination.as_posix()} locally before removing its active remote path")
        deletions.append(remote_path(context.project, path))
    return sorted(set(deletions))


def verify_round(context, baseline, merged_pr, selected, deletions, result):
    rounds = merged_rounds(context.client, context.source, context.branch, context.source_info)
    numbers = [pr["number"] for pr in rounds]
    if merged_pr not in numbers:
        raise PublishError("Could not identify the merged PR knowledge branch")
    position = numbers.index(merged_pr)
    branch = mapped_branch(context.source_info["id"], context.branch, numbers[position - 1] if position else 0)
    revision = head(context.client, context.repo, branch)
    result.update(knowledge_development_branch=branch, knowledge_development_sha=revision)
    if revision is None:
        return
    if revision == baseline:
        return
    comparison = api(context.client, f"repos/{context.repo}/compare/{baseline}...{revision}",
                     operation="merged knowledge delta")
    changes = comparison["files"]
    if len(changes) >= 300:
        raise PublishError("Knowledge delta may be truncated")
    covered = set(selected) | set(deletions)
    pending = {path for row in changes for path in
               (row["filename"], row.get("previous_filename")) if path and path not in covered
               and not is_archived_spec(path, remote=True)}
    if pending:
        result["unreconciled_knowledge_paths"] = sorted(pending)
        raise PublishError("Reconcile all mapped development files before publishing")


def publish_main(checkout, paths, approval, result, *, merged_pr=None, archive_from=(), include_archived=False):
    if merged_pr is None and any(Path(path).as_posix() != path or Path(path).suffix != ".md"
           or Path(path).parts[1:2] == (".scripts",) for path in paths):
        raise PublishError("Direct publication accepts knowledge Markdown documents")
    if not paths and not (merged_pr is not None and archive_from):
        raise PublishError("Select a file or a merged project archive move")
    if len(paths) != len(set(paths)):
        raise PublishError("Select each document once")
    context = prepare_publication(checkout, paths, result, merged_pr=merged_pr,
                                  include_archived=include_archived)
    client, repo = context.client, context.repo
    repo_info = context.repository_info
    if (context.knowledge.get("publish_branch", "main") != "main" or repo_info.get("default_branch") != "main"):
        raise PublishError("Direct publication requires the configured private knowledge main")
    if repo_info.get("permissions", {}).get("push") is not True:
        raise PublishError("The current GitHub identity lacks knowledge repository write permission")
    actor = api(client, "user", operation="publication identity verification")
    if not isinstance(actor.get("id"), int) or not actor.get("login"):
        raise PublishError("Could not verify the current GitHub identity")
    baseline = head(client, repo, "main")
    if not baseline:
        raise PublishError("Initialize knowledge main before requesting direct publication")
    deletions = archive_deletions(context, paths, archive_from)
    if merged_pr is not None:
        verify_round(context, baseline, merged_pr, [entry["path"] for entry in context.additions], deletions, result)
    changes = []
    additions = []
    for path, entry in zip(result["local_files"], context.additions, strict=True):
        change = describe(client, repo, baseline, entry)
        change["local_path"] = path
        changes.append(change)
        if change["change"] != "unchanged":
            additions.append(entry)
    removals = [path for path in deletions if not absent(client, repo, baseline, path)]
    changes.extend({"remote_path": path, "change": "archive"} for path in removals)
    readme = generated_readme(client, repo, baseline, context.additions, deletions) if deletions else generated_readme(client, repo, baseline, context.additions)
    wiki_change = describe(client, repo, baseline, readme, generated=True)
    changes.append(wiki_change)
    if wiki_change["change"] != "unchanged":
        additions.append(readme)
    preview = {"target_branch": "main", "repository": repo, "repository_id": repo_info["id"],
               "main_baseline": baseline, "source_repository": context.source,
               "source_repository_id": context.source_info["id"], "source_branch": context.branch,
               "source_sha": context.source_sha, "actor": actor["login"], "actor_id": actor["id"],
               "changes": changes}
    if include_archived:
        preview["include_archived"] = True
    if merged_pr is not None:
        preview.update(merged_pr=merged_pr, knowledge_development_sha=result["knowledge_development_sha"])
    token = checksum(json.dumps(preview, sort_keys=True, ensure_ascii=False).encode())
    result.update(preview, approval_token=token)
    if approval is None:
        result["status"] = "preview"
        return
    if token != approval:
        raise PublishError("Preview changed. Reconcile the new merge preview or obtain fresh direct-publication approval")
    if not additions and not removals:
        result.update(status="unchanged", sha=baseline, wiki_url=f"https://github.com/{repo}/blob/{baseline}/README.md")
        return

    # GitHub applies the approved snapshot only if the main head still matches.
    message = {"headline": "Publish approved Vibe knowledge and Wiki index to main",
               "body": f"Vibe-Source: {context.source}\nVibe-Branch: {context.branch}\n"
                       f"Vibe-Source-Commit: {context.source_sha}\nVibe-Direct-Approval: {token}"}
    if merged_pr is not None:
        message = {"headline": f"Archive merged business PR #{merged_pr} and update Wiki",
                   "body": f"Vibe-Source: {context.source}\nVibe-Branch: {context.branch}\n"
                           f"Vibe-Merge-Commit: {context.source_sha}"}
    payload = {"query": COMMIT, "variables": {"input": {
        "branch": {"repositoryNameWithOwner": repo, "branchName": "main"},
        "expectedHeadOid": baseline, "message": message, "fileChanges": {"additions": additions},
    }}}
    if removals:
        payload["variables"]["input"]["fileChanges"]["deletions"] = [{"path": path} for path in removals]
    try:
        response = api(client, "graphql", payload, operation="direct publication")
        oid = response["data"]["createCommitOnBranch"]["commit"]["oid"]
        if not SHA.fullmatch(oid):
            raise ValueError("Invalid publication SHA")
    except (ApiError, ValueError, KeyError, TypeError) as error:
        try:
            current = head(client, repo, "main")
        except ApiError:
            current = None
        if current == baseline:
            raise PublishError("GitHub did not accept the direct publication; check write permissions and branch rules") from error
        result["status"] = "unverified"
        raise PublishError("Knowledge main moved or the response was lost. Verify the commit before requesting approval again") from error
    result.update(status="unverified", sha=oid)
    if (not matches(client, repo, oid, [*context.additions, readme])
            or any(not absent(client, repo, oid, path) for path in deletions)
            or head(client, repo, "main") != oid):
        raise PublishError("Could not verify the published files and current main head")
    result.update(status="published", wiki_url=f"https://github.com/{repo}/blob/{oid}/README.md", published_files=[
        f"https://github.com/{repo}/blob/{oid}/{quote(entry['path'], safe='/')}" for entry in additions
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--file", action="append", default=[], help="Path relative to .vibe-kb")
    parser.add_argument("--approve", metavar="TOKEN", help="Use only after the user approves exactly this preview")
    parser.add_argument("--merged-pr", type=int)
    parser.add_argument("--archive-from", action="append", default=[])
    parser.add_argument("--include-archived", action="store_true")
    args = parser.parse_args()
    if (args.archive_from and not args.merged_pr) or (args.merged_pr is not None and args.merged_pr <= 0):
        parser.error("Use a valid --merged-pr and only one publication approval mode")
    result = {"status": "failed"}
    try:
        publish_main(args.checkout.resolve(), args.file, args.approve, result,
                     merged_pr=args.merged_pr, archive_from=args.archive_from,
                     include_archived=args.include_archived)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        result["error"] = str(error) if isinstance(error, PublishError) else "Publication inputs or response could not be validated"
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {"preview", "published", "unchanged"} else 1


if __name__ == "__main__":
    sys.exit(main())
