import unittest

from notify import hourly_email_subject, parse_recipients


class RecipientParsingTests(unittest.TestCase):
    def test_hourly_subject_uses_India_SDE2_not_upstream_Netherlands_label(self):
        self.assertEqual(hourly_email_subject(7, "Dec 13 13:32"), "7 new India SDE2 jobs | Dec 13 13:32 UTC")

    def test_single_default_inbox(self):
        self.assertEqual(parse_recipients("vanshrana2012@gmail.com"), ["vanshrana2012@gmail.com"])

    def test_future_multiple_inboxes_trim_and_deduplicate(self):
        self.assertEqual(
            parse_recipients(" first@example.com, second@example.com, first@example.com "),
            ["first@example.com", "second@example.com"],
        )

    def test_empty_entries_are_ignored(self):
        self.assertEqual(parse_recipients(" ,  ,"), [])


if __name__ == "__main__":
    unittest.main()
