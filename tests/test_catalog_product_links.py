import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_catalog_pages import card_html, product_detail_url


class CatalogProductLinkTests(unittest.TestCase):
    def setUp(self):
        self.product = {
            "name": "Fone Bluetooth OWS Sem Fio para Academia",
            "itemId": "12345678901",
            "category": "tech",
            "categoryName": "Tecnologia",
            "description": "Fone sem fio para uso diário.",
            "price": "R$ 49,90",
            "image": "https://cf.shopee.com.br/file/example-image",
            "affiliateUrl": "https://s.shopee.com.br/abc123",
            "ratingStar": 4.8,
            "sales": 1200,
        }

    def test_detail_url_is_returned_only_when_page_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(product_detail_url(self.product, root=root), "")
            expected_slug = "fone-bluetooth-ows-sem-fio-para-academia-12345678901"
            page = root / "produtos" / expected_slug / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text("<html></html>", encoding="utf-8")
            self.assertEqual(product_detail_url(self.product, root=root), f"/produtos/{expected_slug}/")

    def test_existing_detail_page_is_used_but_purchase_cta_stays_affiliate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            slug = "fone-bluetooth-ows-sem-fio-para-academia-12345678901"
            page = root / "produtos" / slug / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text("<html></html>", encoding="utf-8")

            card = card_html(self.product, root=root)
            self.assertIn(f'href="/produtos/{slug}/"', card)
            self.assertIn('href="https://s.shopee.com.br/abc123" target="_blank" rel="nofollow sponsored noopener"', card)
            self.assertIn("Conferir oferta na loja", card)

    def test_missing_detail_page_keeps_image_and_purchase_links_affiliate(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = card_html(self.product, root=Path(tmp))
            self.assertIn('class="product-photo" href="https://s.shopee.com.br/abc123"', card)
            self.assertIn('class="product-button" href="https://s.shopee.com.br/abc123"', card)
            self.assertNotIn('href="/produtos/', card)


if __name__ == "__main__":
    unittest.main()
