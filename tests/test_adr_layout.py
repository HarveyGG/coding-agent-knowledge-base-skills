import base64
from pathlib import Path
import sys
import tempfile
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
sys.path.insert(0, str(SKILLS / "vibe-archive"))
from vibe_publish import PublishError, read_files


class AdrLayoutTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_rejects_adrs_in_docs_in_both_publication_modes(self):
        fixtures = {
            "orders/.docs/ADR-0001.md": "# Adopt outbox\n",
            "orders/.docs/0001-adopt-outbox.md": "# Adopt outbox\n",
            "orders/.docs/design/ADRs/outbox.md": "# Adopt outbox\n",
            "orders/.docs/outbox.md": "# Architecture Decision Record: Adopt outbox\n",
            "orders/.docs/queue.md": "# ADR 0002: Choose a queue\n",
        }
        for name, text in fixtures.items():
            self.write(name, text)
            for merged in (False, True):
                with self.subTest(name=name, merged=merged):
                    with self.assertRaisesRegex(PublishError, r"ADR files cannot be published under \.docs"):
                        read_files(self.root, "fixture", [name], merged_archive=merged)

    def test_publishes_project_and_archived_adrs_and_normal_architecture(self):
        fixtures = {
            "orders/.spec/E2E-1-outbox/adr/0001-adopt-outbox.md": "# Adopt outbox\n",
            "orders/.spec/E2E-1-outbox/archived/adr/ADR-0002.md": "# ADR 0002: Choose a queue\n",
            "orders/.docs/ARCHITECTURE.md": "# Architecture\n\nThe outbox decision is recorded in ADR 0001.\n",
        }
        for name, text in fixtures.items():
            self.write(name, text)
        expected = {
            f"projects/fixture/modules/{name.replace('/.', '/', 1)}": text
            for name, text in fixtures.items()
        }
        for merged in (False, True):
            with self.subTest(merged=merged):
                result = read_files(self.root, "fixture", list(fixtures), merged_archive=merged)
                self.assertEqual({item["path"]: base64.b64decode(item["contents"]).decode()
                                  for item in result}, expected)
