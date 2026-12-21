import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_catalog_pages import card_html


class AffiliateClickTrackingMarkupTests(unittest.TestCase):
    def test_product_cards_expose_stable_analytics_metadata(self):
        markup = card_html({
            "id": "shopee-123",
            "itemId": "123",
            "name": "Luva para treino",
            "category": "fitness",
            "categoryName": "Academia & Fitness",
            "affiliateUrl": "https://s.shopee.com.br/example",
            "image": "https://example.com/image.jpg",
            "price": "R$ 24,90",
            "sales": 321,
            "ratingStar": 4.9,
        })

        self.assertIn('data-vc-product-id="123"', markup)
        self.assertIn('data-vc-product-category="fitness"', markup)
        self.assertIn('data-vc-product-name="Luva para treino"', markup)
        self.assertIn('data-vc-product-sales="321"', markup)
        self.assertIn('data-vc-product-rating="4.9"', markup)
        self.assertIn('class="product-photo"', markup)
        self.assertIn('class="product-button"', markup)

    def test_homepage_tracking_uses_product_metadata_and_placement(self):
        source = (ROOT / "scripts" / "build_catalog_pages.py").read_text(encoding="utf-8")

        self.assertIn("card?.dataset?.vcProductId", source)
        self.assertIn("card?.dataset?.vcProductSales", source)
        self.assertIn("card?.dataset?.vcProductRating", source)
        self.assertIn("link_placement:placement", source)
        self.assertIn("product_position:position", source)
        self.assertIn("link.dataset.vcTracked==='1'", source)
        self.assertIn("affiliate_network:marketplace", source)


if __name__ == "__main__":
    unittest.main()
