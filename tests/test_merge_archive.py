import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILLS = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SKILLS / "vibe-publish-main"))
import vibe_publish_main as publication
import vibe_publish as archive


class MergeArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.checkout = Path(temporary.name)
        self.knowledge = self.checkout / ".vibe-kb"
        self.project = "fixture"
        self.source = "fixture/business"
        self.repo = "fixture/knowledge"
        self.source_info = {"full_name": self.source, "id": 42, "default_branch": "main"}
        self.branch = "feat/archive"
        self.baseline = "a" * 40
        self.development = "b" * 40
        self.merge_sha = "c" * 40
        self.published = "d" * 40
        self.paths = [f"orders/.docs/file-{number:02}.md" for number in range(31)]
        for path in self.paths:
            artifact = self.knowledge / path
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_text(f"# {artifact.stem}\n", encoding="utf-8")
        config = {"project": self.project, "knowledge": {
            "repository": self.repo, "access": "github-cli"}}
        (self.knowledge / "vibe-kb-config.json").write_text(json.dumps(config), encoding="utf-8")

    def test_merge_reconciles_31_files_from_two_daily_batches(self):
        daily_files = (archive.read_files(self.knowledge, self.project, self.paths[:30])
                       + archive.read_files(self.knowledge, self.project, self.paths[30:]))
        remote_paths = [item["path"] for item in daily_files]
        active = "orders/.spec/E2E-1/adr/0001-outbox.md"
        archived = self.knowledge / "orders/.spec/E2E-1/archived/adr/0001-outbox.md"
        archived.parent.mkdir(parents=True)
        archived.write_text("# Outbox\n", encoding="utf-8")
        active_remote = "projects/fixture/modules/orders/spec/E2E-1/adr/0001-outbox.md"
        archived_remote = active_remote.replace("/adr/", "/archived/adr/")
        branch = archive.mapped_branch(42, self.branch, 0)
        pr = {
            "number": 1, "merged": True, "merged_at": "2026-01-01T00:00:00Z",
            "merge_commit_sha": self.merge_sha,
            "base": {"ref": "main", "repo": {"id": 42}},
            "head": {"ref": self.branch, "repo": {"id": 42}, "sha": "e" * 40},
        }
        main_head = self.baseline
        committed = {}

        def git(_checkout, *args):
            if args[0] == "worktree":
                return f"worktree {self.checkout}\0"
            if args[0] == "remote":
                return f"https://github.com/{self.source}.git"
            if args[0] == "rev-parse":
                return self.merge_sha
            self.fail(f"Unexpected Git command: {args}")

        def head(_client, _repo, name):
            self.assertIn(name, ("main", branch))
            return main_head if name == "main" else self.development

        def api(_client, route, payload=None, **_kwargs):
            nonlocal main_head
            if route == f"repos/{self.source}":
                return self.source_info
            if route == f"repos/{self.repo}":
                return {"full_name": self.repo, "id": 43, "private": True,
                        "default_branch": "main", "permissions": {"push": True}}
            if route == f"repos/{self.source}/pulls/1":
                return pr
            if route.startswith(f"repos/{self.source}/pulls?"):
                return [pr]
            if route == f"repos/{self.repo}/compare/{self.baseline}...{self.development}":
                return {"files": [{"filename": path} for path in (*remote_paths, active_remote, archived_remote)]}
            if route == "user":
                return {"id": 1, "login": "fixture"}
            if route == f"repos/{self.repo}/git/commits/{self.baseline}":
                return {"tree": {"sha": "empty"}}
            if route == f"repos/{self.repo}/git/trees/empty?recursive=1":
                return {"truncated": False, "tree": [{"path": active_remote, "mode": "100644"}]}
            if route.startswith(f"repos/{self.repo}/contents/"):
                path, revision = route.split("/contents/")[1].split("?ref=")
                if revision == self.baseline and path == active_remote:
                    return {"type": "file", "encoding": "base64", "content": "IyBPdXRib3gK"}
                if revision == self.published and path in committed:
                    return {"type": "file", "encoding": "base64", "content": committed[path]}
                raise archive.ApiError("fixture file lookup", 404)
            if route == "graphql":
                self.assertFalse(committed, "All selected files and Wiki must publish in one commit")
                data = payload["variables"]["input"]
                self.assertEqual(data["branch"]["branchName"], "main")
                self.assertEqual(data["expectedHeadOid"], self.baseline)
                self.assertEqual(data["fileChanges"]["deletions"], [{"path": active_remote}])
                committed.update((row["path"], row["contents"])
                                 for row in data["fileChanges"]["additions"])
                main_head = self.published
                return {"data": {"createCommitOnBranch": {"commit": {"oid": self.published}}}}
            self.fail(f"Unexpected API route: {route}")

        with (patch.object(archive, "git", git), patch.object(archive, "api", api),
              patch.object(publication, "api", api), patch.object(publication, "head", head)):
            with self.assertRaisesRegex(archive.PublishError, "Archived spec stays local"):
                publication.publish_main(self.checkout, [archived.relative_to(self.knowledge).as_posix()],
                                         None, {}, merged_pr=1)
            with self.assertRaisesRegex(archive.PublishError, "Move .* locally"):
                publication.publish_main(self.checkout, [], None, {}, merged_pr=1,
                                         archive_from=["orders/.spec/E2E-1/missing.md"])
            incomplete = {}
            with self.assertRaisesRegex(archive.PublishError, "Reconcile all"):
                publication.publish_main(self.checkout, self.paths[:30], None, incomplete, merged_pr=1, archive_from=[active])
            self.assertEqual(incomplete["unreconciled_knowledge_paths"], remote_paths[30:])
            preview = {}
            publication.publish_main(self.checkout, self.paths, None, preview, merged_pr=1, archive_from=[active])
            self.assertEqual(preview["status"], "preview")
            self.assertFalse(committed)
            result = {}
            publication.publish_main(self.checkout, self.paths, preview["approval_token"], result, merged_pr=1, archive_from=[active])

        self.assertEqual(result["status"], "published")
        self.assertEqual(result["sha"], self.published)
        self.assertEqual(set(committed), {*remote_paths, "README.md"})
        wiki = base64.b64decode(committed["README.md"]).decode()
        self.assertNotIn(active_remote, wiki)
        self.assertNotIn(archived_remote, wiki)
        self.assertEqual(archived.read_text(), "# Outbox\n")
        for artifact in daily_files:
            self.assertEqual(committed[artifact["path"]], artifact["contents"])
            self.assertIn(f"](./{artifact['path']})", wiki)

    def test_daily_limit_remains_30(self):
        with self.assertRaisesRegex(archive.PublishError, "Select 1 to 30"):
            archive.read_files(self.knowledge, self.project, self.paths)
