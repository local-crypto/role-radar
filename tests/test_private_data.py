import json
import tempfile
import unittest
from pathlib import Path

from private_data import DATA_FILES, restore, save


class PrivateDataTests(unittest.TestCase):
    def test_restore_and_save_round_trip_runtime_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            private = Path(tmp) / "private"
            workspace = Path(tmp) / "workspace"
            snapshot = Path(tmp) / "snapshot"
            private.mkdir()
            workspace.mkdir()
            snapshot.mkdir()
            (private / "seen_jobs.json").write_text('{"https://example.test/job":"2026-12-13"}')
            (workspace / "crawled_jobs.json").write_text('[{"job_title":"SDE 2"}]')

            restored = restore(private, workspace)
            self.assertIn("seen_jobs.json", restored)
            self.assertEqual(json.loads((workspace / "seen_jobs.json").read_text()), {"https://example.test/job": "2026-12-13"})
            self.assertEqual(json.loads((workspace / "linkedin_jobs.json").read_text()), [])
            # Simulate crawler/notification state changes after restoring the private snapshot.
            (workspace / "crawled_jobs.json").write_text('[{"job_title":"SDE 2"}]')

            saved = save(workspace, snapshot)
            self.assertIn("crawled_jobs.json", saved)
            self.assertEqual(json.loads((snapshot / "crawled_jobs.json").read_text()), [{"job_title": "SDE 2"}])
            self.assertEqual(set(saved), set(DATA_FILES))

    def test_personal_candidate_profile_is_not_embedded_in_public_code(self):
        repo = Path(__file__).resolve().parents[1]
        code = (repo / "notify.py").read_text()
        self.assertIn("candidate_profile.json", DATA_FILES)
        self.assertNotIn("5 years in telecom platform engineering", code)
        self.assertNotIn("8 years of experience", code)

    def test_runtime_state_files_are_ignored_by_public_code_repository(self):
        repo = Path(__file__).resolve().parents[1]
        ignored = set((repo / ".gitignore").read_text().splitlines())
        self.assertTrue(set(DATA_FILES).issubset(ignored))

    def test_workflow_uses_private_repo_and_restores_schedule_after_verification(self):
        repo = Path(__file__).resolve().parents[1]
        workflow = (repo / ".github/workflows/crawl.yml").read_text()
        self.assertIn("local-crypto/role-radar-data", workflow)
        self.assertIn("secrets.PRIVATE_DATA_REPO_TOKEN", workflow)
        self.assertIn("private_data.py restore", workflow)
        self.assertIn("private_data.py save", workflow)
        self.assertIn("\n  schedule:\n", workflow)
        self.assertIn("- cron: '19 6-11,13-19 * * *'", workflow)
        self.assertIn("- cron: '19 22 * * *'", workflow)
        self.assertIn("- cron: '19 12 * * *'", workflow)

    def test_restore_requires_private_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                restore(Path(tmp) / "missing", Path(tmp) / "workspace")


if __name__ == "__main__":
    unittest.main()
