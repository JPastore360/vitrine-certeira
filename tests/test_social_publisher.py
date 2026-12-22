import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from scripts import social_publisher as publisher


class SocialPublisherTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.product = {
            "id": "shopee-123",
            "store": "Shopee",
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
        self.assertIn("link do nosso perfil", caption)
        self.assertIn("Achado do Dia", caption)
        self.assertNotIn(self.product["affiliateUrl"], caption)

    def test_pinterest_link_stays_on_claimed_domain(self):
        link = publisher.pinterest_landing_url(self.product)
        self.assertTrue(link.startswith("https://vitrinecerteira.com.br/"))
        self.assertIn("utm_source=pinterest", link)

    def test_daily_offer_page_has_clickable_affiliate_button_and_disclosure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "achado-do-dia.html"
            publisher.build_daily_offer_page(self.product, path)
            page = path.read_text(encoding="utf-8")
        self.assertIn(self.product["name"], page)
        self.assertIn(self.product["affiliateUrl"], page)
        self.assertIn('rel="sponsored nofollow noopener"', page)
        self.assertIn("VER OFERTA NA SHOPEE", page)
        self.assertIn("link de afiliado", page)
        self.assertIn("https://vitrinecerteira.com.br/achado-do-dia.html", page)

    def test_daily_offer_page_rejects_non_https_image_or_affiliate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "achado-do-dia.html"
            with self.assertRaises(ValueError):
                publisher.build_daily_offer_page(dict(self.product, affiliateUrl="http://example.com"), path)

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

    def test_unified_login_verifies_assigned_instagram_asset(self):
        with mock.patch.object(
            publisher,
            "graph_api_request",
            side_effect=[
                {"data": [{"id": "17841400090948840", "permitted_roles": ["MANAGE"]}]},
                {"id": "17841400090948840", "username": "juliopastoreoficial"},
            ],
        ) as request:
            account = publisher.verify_instagram_asset("17841400090948840", "fake-test-token")
        self.assertEqual(account["username"], "juliopastoreoficial")
        self.assertEqual(request.call_count, 2)
        request.assert_any_call("GET", "me/assigned_instagram_accounts", "fake-test-token", {})
        request.assert_any_call(
            "GET",
            "17841400090948840",
            "fake-test-token",
            {"fields": "id,username"},
        )

    def test_unified_login_blocks_wrong_instagram_asset(self):
        response = {
            "data": [{
                "id": "111",
                "permitted_roles": ["MANAGE"],
            }]
        }
        with mock.patch.object(publisher, "graph_api_request", return_value=response) as request:
            with self.assertRaisesRegex(RuntimeError, "não aparece entre os ativos"):
                publisher.verify_instagram_asset("17841400090948840", "fake-test-token")
        request.assert_called_once_with("GET", "me/assigned_instagram_accounts", "fake-test-token", {})

    def test_unified_login_blocks_wrong_username(self):
        response = {
            "data": [{
                "id": "17841400090948840",
                "permitted_roles": ["MANAGE"],
            }]
        }
        with mock.patch.object(
            publisher,
            "graph_api_request",
            side_effect=[
                response,
                {"id": "17841400090948840", "username": "anotheraccount"},
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "fluxo espera"):
                publisher.verify_instagram_asset("17841400090948840", "fake-test-token")


if __name__ == "__main__":
    unittest.main()
