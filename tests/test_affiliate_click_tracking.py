import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_catalog_pages import card_html, commercial_guide_page
from analytics_tracking import analytics_tracking_script
from generate_top_product_pages import product_page as build_product_page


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


class UnifiedAffiliateAnalyticsTests(unittest.TestCase):
    def test_shared_tracker_is_guarded_and_enriched(self):
        script = analytics_tracking_script("category")
        self.assertIn("G-ZRZ9ZCZJEH", script)
        self.assertIn("window.__vcAffiliateTrackingBound", script)
        self.assertIn("link.dataset.vcTracked === '1'", script)
        self.assertIn("affiliate_network: marketplace", script)
        self.assertIn("window.gtag('event', 'product_click'", script)
        self.assertIn("interaction_type: 'product_selection'", script)
        self.assertIn("if (isAffiliateLink)", script)
        self.assertIn("if (isProductLink)", script)
        self.assertIn("product_id: productId", script)
        self.assertIn("link_placement: placement", script)
        self.assertIn("event_source: card?.classList.contains('ai-result') ? 'certinho' : 'category'", script)

    def test_commercial_guide_uses_shared_affiliate_tracking(self):
        from build_catalog_pages import COMMERCIAL_GUIDES
        guide = commercial_guide_page(COMMERCIAL_GUIDES[0], [], "2026-12-23")
        self.assertIn("G-ZRZ9ZCZJEH", guide)
        self.assertIn("window.__vcAffiliateTrackingBound", guide)
        self.assertIn("affiliate_click", guide)
        self.assertIn("link_url: link.href", guide)

    def test_catalog_builder_keeps_transparency_pages_linked_and_discoverable(self):
        source = (ROOT / "scripts" / "build_catalog_pages.py").read_text(encoding="utf-8")
        self.assertIn("/metodologia-de-curadoria.html", source)
        self.assertIn("/politica-de-privacidade.html", source)
        self.assertIn("analytics_tracking_script", source)
        self.assertIn("for static_path, priority in", source)

    def test_individual_product_page_tracks_its_offer_link(self):
        product = {
            "id": "shopee-123",
            "itemId": "123",
            "name": "Fone Bluetooth de teste",
            "description": "Produto de teste para validar rastreamento.",
            "price": "R$ 99,90",
            "image": "https://images.example.com/fone.jpg",
            "affiliateUrl": "https://s.shopee.com.br/example",
            "category": "tech",
            "sales": 1200,
            "ratingStar": 4.8,
            "commissionRate": 0.12,
            "store": "Shopee",
        }
        page = build_product_page(product, "fone-bluetooth-123", "2026-12-23")
        self.assertIn('data-vc-product-id="123"', page)
        self.assertIn('data-vc-product-name="Fone Bluetooth de teste"', page)
        self.assertIn('data-vc-product-category="Tecnologia"', page)
        self.assertIn('data-vc-product-sales="1200"', page)
        self.assertIn('rel="nofollow sponsored noopener"', page)
        self.assertIn("window.__vcAffiliateTrackingBound", page)
        self.assertIn("affiliate_click", page)


if __name__ == "__main__":
    unittest.main()
