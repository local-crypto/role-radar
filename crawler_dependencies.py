"""Load crawler runtime imports without attempting shell-based package installation."""
import importlib


def load_html_dependencies(import_module=importlib.import_module):
    try:
        requests = import_module("requests")
        beautifulsoup = import_module("bs4")
        return requests, beautifulsoup.BeautifulSoup
    except ImportError as exc:
        raise RuntimeError(
            "Crawler dependencies are missing. Install them with: "
            "python -m pip install requests beautifulsoup4 lxml"
        ) from exc
