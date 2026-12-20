import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "submit_indexnow.py"
SPEC = importlib.util.spec_from_file_location("submit_indexnow", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class IndexNowUrlTests(unittest.TestCase):
    def test_homepage(self):
        self.assertEqual(
            MODULE.public_url_for_path("index.html"),
            "https://vitrinecerteira.com.br/",
        )

    def test_generated_directory_page(self):
        self.assertEqual(
            MODULE.public_url_for_path("achados/fones/index.html"),
            "https://vitrinecerteira.com.br/achados/fones/",
        )

    def test_html_file(self):
        self.assertEqual(
            MODULE.public_url_for_path("politica-de-privacidade.html"),
            "https://vitrinecerteira.com.br/politica-de-privacidade.html",
        )

    def test_non_html_is_ignored(self):
        self.assertIsNone(MODULE.public_url_for_path("sitemap.xml"))

    def test_host_is_always_canonical(self):
        url = MODULE.public_url_for_path("guias/ofertas/index.html")
        self.assertTrue(url.startswith("https://vitrinecerteira.com.br/"))
        self.assertNotIn("www.", url)


if __name__ == "__main__":
    unittest.main()
