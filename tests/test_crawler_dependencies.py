import unittest

from crawler_dependencies import load_html_dependencies


class CrawlerDependencyTests(unittest.TestCase):
    def test_missing_dependency_fails_with_actionable_message(self):
        def missing_import(_name):
            raise ImportError("module not installed")

        with self.assertRaisesRegex(RuntimeError, "python -m pip install requests beautifulsoup4 lxml"):
            load_html_dependencies(missing_import)

    def test_dependencies_are_returned_without_install_side_effects(self):
        class FakeBeautifulSoup:
            BeautifulSoup = object

        def importer(name):
            return {"requests": "requests-module", "bs4": FakeBeautifulSoup}[name]

        requests, beautifulsoup = load_html_dependencies(importer)
        self.assertEqual(requests, "requests-module")
        self.assertIs(beautifulsoup, object)


if __name__ == "__main__":
    unittest.main()
