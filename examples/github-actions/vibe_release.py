"""Promote a sealed Vibe archive after a verified business PR merge, and render its Wiki."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "vibe-publish-main"))
from wiki_index import render_wiki_index


SHA = re.compile(r"[a-f0-9]{40}")
REPOSITORY = re.compile(r"[\w.-]+/[\w.-]+", re.ASCII)


class ReleaseError(Exception):
    pass


def run(*args, cwd=None, data=None):
    return subprocess.run(args, cwd=cwd, input=data, text=True, capture_output=True, check=True)


def api(path, paginate=False):
    options = ("--paginate", "--slurp") if paginate else ()
    return json.loads(run("gh", "api", "--hostname", "github.com", *options, path).stdout)


def promotion(event, source, allowed_base):
    if event["action"] != "closed" or event["pull_request"]["merged"] is not True:
        raise ReleaseError("Expected a merged business PR")
    number = int(event["number"])
    pr = api(f"repos/{source}/pulls/{number}")
    base, head = pr["base"], pr["head"]
    if (pr["merged"] is not True or base["ref"] != allowed_base
            or base["repo"]["full_name"].lower() != source.lower()
            or base["repo"]["id"] != event["repository"]["id"]
            or pr["merge_commit_sha"] != event["pull_request"]["merge_commit_sha"]):
        raise ReleaseError("PR did not match the configured business repository and merge target")
    source_id = base["repo"]["id"]
    if not head.get("repo") or head["repo"]["id"] != source_id:
        raise ReleaseError("This release adapter supports branches in the business repository")
    branch = head["ref"]
    owner = source.split("/")[0]
    pages = api(f"repos/{source}/pulls?state=closed&head={quote(owner + ':' + branch)}&per_page=100",
                paginate=True)
    merged_at = (pr["merged_at"], number)
    previous = [item for page in pages for item in page
                if item["merged_at"] and (item["merged_at"], item["number"]) < merged_at
                and item["head"]["ref"] == branch and (item["head"].get("repo") or {}).get("id") == source_id]
    last = max(previous, key=lambda item: (item["merged_at"], item["number"]), default=None)
    slug = re.sub(r"[^a-z0-9-]+", "-", branch.lower()).strip("-")[:42] or "branch"
    digest = hashlib.sha256(branch.encode()).hexdigest()[:16]
    return f"vibe/{source_id}/{slug}-{digest}/{last['number'] if last else 0}", f"vibe-sealed/{source_id}/{number}", pr


class KnowledgeGit:
    def __init__(self, directory, repo):
        self.directory = directory
        self.repo = repo
        run("git", "clone", "--quiet", "--bare", f"git@github.com:{repo}.git", str(directory))
        self.git("config", "user.name", "Vibe Knowledge Publisher")
        self.git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")

    def git(self, *args, data=None):
        return run("git", *args, cwd=self.directory, data=data).stdout.rstrip("\n")

    def remote(self, ref):
        output = self.git("ls-remote", "--refs", "origin", ref)
        if not output:
            return None
        oid, found = output.split("\t")
        if found != ref or not SHA.fullmatch(oid):
            raise ReleaseError("Unexpected remote Git reference")
        self.git("fetch", "--quiet", "--no-tags", "origin", ref)
        fetched = self.git("rev-parse", "FETCH_HEAD")
        if not SHA.fullmatch(fetched):
            raise ReleaseError("Unexpected fetched Git object")
        return fetched

    def ancestor(self, older, newer):
        try:
            self.git("merge-base", "--is-ancestor", older, newer)
            return True
        except subprocess.CalledProcessError as error:
            if error.returncode == 1:
                return False
            raise

    def push(self, oid, ref):
        self.git("push", "origin", f"{oid}:{ref}")

    def seal(self, archive, tag, pr, source, project):
        ref = f"refs/tags/{tag}"
        sealed = self.remote(ref)
        if sealed:
            return sealed
        current = self.remote("refs/heads/main")
        if not current:
            raise ReleaseError("Knowledge main is missing")
        candidate = self.remote(f"refs/heads/{archive}")
        if candidate and not self.ancestor(candidate, current):
            message = self.git("show", "-s", "--format=%B", candidate)
            trailers = dict(line.split(": ", 1) for line in message.splitlines() if line.startswith("Vibe-") and ": " in line)
            source_sha = trailers.get("Vibe-Source-Commit", "")
            if (trailers.get("Vibe-Source", "").lower() != source.lower()
                    or trailers.get("Vibe-Branch") != pr["head"]["ref"] or not SHA.fullmatch(source_sha)):
                raise ReleaseError("Archive metadata does not match the merged PR")
            head_sha = pr["head"]["sha"]
            if head_sha != source_sha:
                comparison = api(f"repos/{source}/compare/{source_sha}...{head_sha}")
                if comparison.get("merge_base_commit", {}).get("sha") != source_sha:
                    raise ReleaseError("Archived business revision is outside the PR history")
            merge_base = self.git("merge-base", current, candidate)
            changes = self.git("diff", "--name-only", "--no-renames", "-z", merge_base, candidate)
            if any(not path.startswith(f"projects/{project}/modules/") for path in changes.split("\0") if path):
                raise ReleaseError("Knowledge branch changes paths outside the configured project")
        selection = candidate or current
        try:
            self.push(selection, ref)
            return selection
        except subprocess.CalledProcessError:
            sealed = self.remote(ref)
            if sealed:
                return sealed
            raise ReleaseError("Could not record the sealed knowledge revision")

    def with_wiki_index(self, tree):
        files = self.git("ls-tree", "-r", "-z", tree, "--", "projects").split("\0")
        documents = []
        for entry in files:
            if entry:
                metadata, path = entry.split("\t", 1)
                documents.append((path, metadata.split()[0]))
        blob = self.git("hash-object", "-w", "--stdin", data=render_wiki_index(documents))
        entries = self.git("ls-tree", "-z", tree).split("\0")
        entries = [entry for entry in entries if entry and entry.split("\t", 1)[1] != "README.md"]
        entries.append(f"100644 blob {blob}\tREADME.md")
        return self.git("mktree", "-z", data="\0".join(entries) + "\0")

    def publish(self, sealed=None, pr_url=None):
        ref = "refs/heads/main"
        for _ in range(3):
            current = self.remote(ref)
            if not current:
                raise ReleaseError("Knowledge main is missing")
            current_tree = self.git("rev-parse", f"{current}^{{tree}}")
            merged_tree = current_tree
            if sealed and not self.ancestor(sealed, current):
                try:
                    merged_tree = self.git("merge-tree", "--write-tree", current, sealed)
                except subprocess.CalledProcessError as error:
                    if error.returncode == 1:
                        raise ReleaseError(f"Knowledge merge conflict. Sealed revision: {sealed}") from error
                    raise
            changed = self.git("diff", "--name-only", "--no-renames", "--diff-filter=AMT", "-z",
                               current_tree, merged_tree).split("\0")
            for path in changed:
                parts = path.split("/")
                if (len(parts) >= 8 and parts[0] == "projects" and parts[2] == "modules"
                        and parts[4] == "spec" and parts[6].lower() == "archived"):
                    raise ReleaseError("Staged archive contains an archived spec. "
                                       "Reconcile with archive-after-merge using explicit archive selection.")
            tree = self.with_wiki_index(merged_tree)
            if tree == current_tree:
                print("Knowledge documents and Wiki index are unchanged; no commit needed.", flush=True)
                return current
            if sealed and merged_tree != current_tree:
                parents = ("-p", current, "-p", sealed)
                message = f"Publish Vibe knowledge and Wiki index for {pr_url}"
            else:
                parents = ("-p", current)
                message = "Refresh Vibe Knowledge Wiki index"
            commit = self.git("commit-tree", tree, *parents, "-m", message)
            try:
                self.push(commit, ref)
                return commit
            except subprocess.CalledProcessError:
                if self.remote(ref) == current:
                    raise ReleaseError("Knowledge main rejected the publication. Check its branch rules.")
        raise ReleaseError("Knowledge main moved repeatedly. Retry the workflow.")


def main():
    repo, project = os.environ["VIBE_KNOWLEDGE_REPO"], os.environ["VIBE_PROJECT"]
    source, mode = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_EVENT_NAME"]
    if not REPOSITORY.fullmatch(repo) or not REPOSITORY.fullmatch(source) or not re.fullmatch(r"[\w.-]+", project):
        raise ReleaseError("Invalid repository binding")
    if repo.lower() == source.lower():
        raise ReleaseError("Business and knowledge repositories must be separate")
    with TemporaryDirectory() as temp:
        knowledge = KnowledgeGit(Path(temp) / "knowledge.git", repo)
        if mode == "pull_request_target":
            event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
            archive, tag, pr = promotion(event, source, os.environ["VIBE_BUSINESS_BASE"])
            sealed = knowledge.seal(archive, tag, pr, source, project)
            published = knowledge.publish(sealed, f"https://github.com/{source}/pull/{pr['number']}")
            print(f"Knowledge main: {published}; sealed: {sealed}; archive: {archive}", flush=True)
        elif mode == "workflow_dispatch":
            published = knowledge.publish()
        else:
            raise ReleaseError("Unexpected release trigger")
        receipt = {"source_sha": published, "wiki_sha": published,
                   "wiki_url": f"https://github.com/{repo}#vibe-knowledge-wiki"}
        print(json.dumps(receipt))
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
                summary.write(f"Knowledge main and Wiki revision: `{published}`\n\n"
                              f"[{repo} Wiki]({receipt['wiki_url']})\n")


if __name__ == "__main__":
    try:
        main()
    except (ReleaseError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
