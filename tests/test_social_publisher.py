import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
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

    def test_product_used_in_last_21_days_is_not_reused(self):
        recent_date = (self.now - timedelta(days=2)).date().isoformat()
        state = {"published": [{"date": recent_date, "productId": self.product["id"]}]}
        with self.assertRaises(ValueError):
            publisher.choose_product(self.feed, state, now=self.now)

    def test_same_day_retry_reuses_same_product(self):
        state = {"published": [{
            "date": self.now.date().isoformat(),
            "productId": self.product["id"],
            "channels": {"instagram": {"status": "published"}},
        }]}
        selected = publisher.choose_product(self.feed, state, now=self.now)
        self.assertEqual(selected["id"], self.product["id"])

    def test_caption_contains_affiliate_disclosure(self):
        caption = publisher.build_caption(self.product)
        self.assertIn("Aviso de afiliado", caption)
        self.assertIn("https://vitrinecerteira.com.br/", caption)
        self.assertNotIn(self.product["affiliateUrl"], caption)

    def test_pinterest_link_stays_on_claimed_domain(self):
        link = publisher.pinterest_landing_url(self.product)
        self.assertTrue(link.startswith("https://vitrinecerteira.com.br/"))
        self.assertIn("utm_source=pinterest", link)

    def test_pinterest_rss_is_valid_and_uses_enclosure_image(self):
        date_key = self.now.date().isoformat()
        image_url = "https://vitrinecerteira.com.br/social-content/generated/test.jpg"
        item = publisher.pinterest_item_from_product(self.product, date_key, image_url)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pinterest-rss.xml"
            publisher.write_pinterest_rss([item], path)
            root = ET.parse(path).getroot()
            channel = root.find("channel")
            self.assertIsNotNone(channel)
            rss_item = channel.find("item")
            self.assertIsNotNone(rss_item)
            self.assertEqual(rss_item.findtext("title"), self.product["name"])
            self.assertTrue(rss_item.findtext("link").startswith("https://vitrinecerteira.com.br/"))
            enclosure = rss_item.find("enclosure")
            self.assertEqual(enclosure.attrib["url"], image_url)
            self.assertEqual(enclosure.attrib["type"], "image/jpeg")

    def test_meta_graph_api_version_is_explicit(self):
        self.assertEqual(publisher.META_GRAPH_VERSION, "v27.0")
        self.assertTrue(publisher.META_GRAPH_BASE.startswith("https://graph.facebook.com/"))

    def test_expected_username_is_fixed_to_connected_account(self):
        self.assertEqual(publisher.EXPECTED_INSTAGRAM_USERNAME, "juliopastoreoficial")


if __name__ == "__main__":
    unittest.main()
