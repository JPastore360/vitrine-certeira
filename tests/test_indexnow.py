import importlib.util
import unittest
import tempfile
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


    def test_reads_key_from_public_filename(self):
        key = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / f"{key}.txt"
            key_file.write_text(key + "\n", encoding="utf-8")
            self.assertEqual(MODULE.read_key(Path(directory)), key)

    def test_rejects_public_key_file_content_mismatch(self):
        filename_key = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / f"{filename_key}.txt"
            key_file.write_text("different-public-key", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.read_key(Path(directory))

    def test_rejects_multiple_public_key_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for key in (
                "a1b2c3d4e5f60718293a4b5c6d7e8f90",
                "b1b2c3d4e5f60718293a4b5c6d7e8f90",
            ):
                (Path(directory) / f"{key}.txt").write_text(key, encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.read_key(Path(directory))


if __name__ == "__main__":
    unittest.main()
