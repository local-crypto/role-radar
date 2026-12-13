import unittest

from notify import parse_recipients


class RecipientParsingTests(unittest.TestCase):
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
