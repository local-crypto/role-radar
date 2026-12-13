import unittest
from unittest.mock import patch

import notify


class PracticeEmailTests(unittest.TestCase):
    def test_practice_email_subject_has_stable_filter_phrase(self):
        self.assertEqual(
            notify.practice_email_subject(2, "Dec 13 13:32"),
            "2 new interview practice roles 30-60 LPA | Dec 13 13:32 UTC",
        )

    def test_failed_delivery_does_not_mark_jobs_seen(self):
        job = {"job_url": "https://example.test/role", "category": "interview_practice"}
        with patch.object(notify, "score_jobs_parallel", return_value=[(job, 90)]), \
             patch.object(notify, "send_email", return_value=False) as send, \
             patch.object(notify, "_save_score_cache"):
            qualified_seen, practice_seen = notify.run_hourly([job], {}, {})
        self.assertEqual(qualified_seen, {})
        self.assertEqual(practice_seen, {})
        self.assertIn("interview practice roles 30-60 LPA", send.call_args.args[0])

    def test_qualified_and_practice_categories_get_separate_emails(self):
        qualified = {"job_url": "https://example.test/q", "category": "qualified"}
        practice = {"job_url": "https://example.test/p", "category": "interview_practice"}
        with patch.object(notify, "score_jobs_parallel", side_effect=lambda jobs: [(jobs[0], 85)]), \
             patch.object(notify, "send_email", return_value=True) as send, \
             patch.object(notify, "_save_score_cache"):
            qseen, pseen = notify.run_hourly([qualified, practice], {}, {})
        self.assertEqual(qseen, {qualified["job_url"]: qseen[qualified["job_url"]]})
        self.assertEqual(psen := set(pseen), {practice["job_url"]})
        self.assertEqual(send.call_count, 2)
        self.assertIn("India SDE2 jobs", send.call_args_list[0].args[0])
        self.assertIn("interview practice roles 30-60 LPA", send.call_args_list[1].args[0])


if __name__ == "__main__":
    unittest.main()
