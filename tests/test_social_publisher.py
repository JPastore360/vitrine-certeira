import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from scripts import social_publisher as publisher


class SocialPublisherTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.product = {
            "id": "shopee-123",
            "name": "Organizador multiuso para cozinha",
            "price": "R$ 29,90",
            "image": "https://images.example.com/product.jpg",
            "affiliateUrl": "https://s.shopee.com.br/example",
            "category": "casa",
            "categoryName": "Casa & Cozinha",
            "sales": 1200,
            "ratingStar": 4.8,
            "commissionRate": 0.12,
        }
        self.feed = {
            "lastValidatedAt": self.now.isoformat(),
            "products": [self.product],
        }

    def test_parse_price_brazilian_format(self):
        self.assertEqual(publisher.parse_price("R$ 1.234,56"), 1234.56)
        self.assertIsNone(publisher.parse_price("preço indisponível"))

    def test_product_requires_https_affiliate_link(self):
        item = dict(self.product, affiliateUrl="http://s.shopee.com.br/example")
        self.assertFalse(publisher.product_is_publishable(item))

    def test_product_requires_image_and_minimum_quality(self):
        self.assertFalse(publisher.product_is_publishable(dict(self.product, image="")))
        self.assertFalse(publisher.product_is_publishable(dict(self.product, ratingStar=4.2)))
        self.assertFalse(publisher.product_is_publishable(dict(self.product, sales=20)))

    def test_product_can_be_selected_when_feed_is_fresh(self):
        selected = publisher.choose_product(self.feed, {"published": []}, now=self.now)
        self.assertEqual(selected["id"], self.product["id"])

    def test_stale_feed_is_blocked(self):
        old = self.now - timedelta(hours=publisher.MAX_FEED_AGE_HOURS + 1)
        feed = dict(self.feed, lastValidatedAt=old.isoformat())
        with self.assertRaises(ValueError):
            publisher.choose_product(feed, {"published": []}, now=self.now)

    def test_recently_used_product_is_not_reused(self):
        recent_date = (self.now - timedelta(days=2)).date().isoformat()
        state = {"published": [{"date": recent_date, "productId": self.product["id"]}]}
        with self.assertRaises(ValueError):
            publisher.choose_product(self.feed, state, now=self.now)

    def test_same_day_retry_reuses_the_same_product(self):
        state = {"published": [{
            "date": self.now.date().isoformat(),
            "productId": self.product["id"],
            "channels": {"instagram": {"status": "scheduled"}},
        }]}
        selected = publisher.choose_product(self.feed, state, now=self.now)
        self.assertEqual(selected["id"], self.product["id"])

    def test_caption_includes_affiliate_disclosure_and_site(self):
        caption = publisher.build_caption(self.product)
        self.assertIn("Aviso de afiliado", caption)
        self.assertIn("https://vitrinecerteira.com.br/", caption)
        self.assertNotIn(self.product["affiliateUrl"], caption)

    def test_normalized_media_url_extraction(self):
        self.assertEqual(
            publisher.extract_normalized_url({"data": {"url": "https://cdn.metricool.com/image.jpg"}}),
            "https://cdn.metricool.com/image.jpg",
        )
        self.assertEqual(publisher.extract_normalized_url({"data": "https://cdn.metricool.com/image.jpg"}), "https://cdn.metricool.com/image.jpg")
        self.assertEqual(publisher.extract_normalized_url({"error": "forbidden"}), "")


if __name__ == "__main__":
    unittest.main()
