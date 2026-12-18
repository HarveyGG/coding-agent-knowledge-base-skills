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
from vibe_publish import ApiError, COMMIT, PublishError, SECRET, SHA, api, head, matches, prepare_publication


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


def generated_readme(client, repo, baseline, documents):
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
    content = render_wiki_index(files.items()).encode()
    return {"path": "README.md", "contents": base64.b64encode(content).decode()}


def publish_main(checkout, paths, approval, result):
    if any(Path(path).as_posix() != path or Path(path).suffix != ".md"
           or Path(path).parts[1:2] == (".scripts",) for path in paths):
        raise PublishError("Direct publication accepts knowledge Markdown documents")
    if len(paths) != len(set(paths)):
        raise PublishError("Select each document once")
    context = prepare_publication(checkout, paths, result)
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
    changes = []
    additions = []
    for path, entry in zip(result["local_files"], context.additions, strict=True):
        change = describe(client, repo, baseline, entry)
        change["local_path"] = path
        changes.append(change)
        if change["change"] != "unchanged":
            additions.append(entry)
    readme = generated_readme(client, repo, baseline, context.additions)
    wiki_change = describe(client, repo, baseline, readme, generated=True)
    changes.append(wiki_change)
    if wiki_change["change"] != "unchanged":
        additions.append(readme)
    preview = {"target_branch": "main", "repository": repo, "repository_id": repo_info["id"],
               "main_baseline": baseline, "source_repository": context.source,
               "source_repository_id": context.source_info["id"], "source_branch": context.branch,
               "source_sha": context.source_sha, "actor": actor["login"], "actor_id": actor["id"],
               "changes": changes}
    token = checksum(json.dumps(preview, sort_keys=True, ensure_ascii=False).encode())
    result.update(preview, approval_token=token)
    if approval is None:
        result["status"] = "preview"
        return
    if token != approval:
        raise PublishError("Preview changed. Show the updated preview and obtain fresh approval")
    if not additions:
        result.update(status="unchanged", sha=baseline)
        return

    # GitHub applies the approved snapshot only if the main head still matches.
    message = {"headline": "Publish approved Vibe knowledge and Wiki index to main",
               "body": f"Vibe-Source: {context.source}\nVibe-Branch: {context.branch}\n"
                       f"Vibe-Source-Commit: {context.source_sha}\nVibe-Direct-Approval: {token}"}
    payload = {"query": COMMIT, "variables": {"input": {
        "branch": {"repositoryNameWithOwner": repo, "branchName": "main"},
        "expectedHeadOid": baseline, "message": message, "fileChanges": {"additions": additions},
    }}}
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
    if not matches(client, repo, oid, [*context.additions, readme]) or head(client, repo, "main") != oid:
        raise PublishError("Could not verify the published files and current main head")
    result.update(status="published", published_files=[
        f"https://github.com/{repo}/blob/{oid}/{quote(entry['path'], safe='/')}" for entry in additions
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    parser.add_argument("--file", action="append", required=True, help="Path relative to .vibe-kb")
    parser.add_argument("--approve", metavar="TOKEN", help="Use only after the user approves exactly this preview")
    args = parser.parse_args()
    result = {"status": "failed"}
    try:
        publish_main(args.checkout.resolve(), args.file, args.approve, result)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        result["error"] = str(error) if isinstance(error, PublishError) else "Publication inputs or response could not be validated"
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {"preview", "published", "unchanged"} else 1


if __name__ == "__main__":
    sys.exit(main())
