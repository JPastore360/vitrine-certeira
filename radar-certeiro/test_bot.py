import unittest
from types import SimpleNamespace
from unittest.mock import patch

import bot


class RadarCerteiroTests(unittest.TestCase):
    def test_classify_known_categories(self):
        self.assertEqual(bot.classify("Fone Bluetooth sem fio"), "tecnologia")
        self.assertEqual(bot.classify("Organizador de cozinha"), "casa")
        self.assertEqual(bot.classify("Produto sem categoria"), "outros")

    def test_allowed_landing_url_requires_exact_https_domain(self):
        self.assertTrue(bot.is_allowed_landing_url("https://vitrinecerteira.com.br/produtos/item/"))
        self.assertTrue(bot.is_allowed_landing_url("https://www.vitrinecerteira.com.br/produtos/item/"))
        self.assertFalse(bot.is_allowed_landing_url("http://vitrinecerteira.com.br/produtos/item/"))
        self.assertFalse(bot.is_allowed_landing_url("https://vitrinecerteira.com.br.evil.test/item"))
        self.assertFalse(bot.is_allowed_landing_url("https://evil.test@vitrinecerteira.com.br/item"))
        self.assertFalse(bot.is_allowed_landing_url("https://vitrinecerteira.com.br:444/item"))

    @patch("bot.requests.get")
    def test_read_offers_discards_external_links(self, get):
        get.return_value = SimpleNamespace(
            content=b"""<?xml version='1.0'?>
            <rss><channel>
              <item><title>Fone Bluetooth</title><link>https://vitrinecerteira.com.br/produtos/fone/</link><guid>fone-1</guid></item>
              <item><title>Link externo</title><link>https://example.com/item</link><guid>bad-1</guid></item>
            </channel></rss>""",
            raise_for_status=lambda: None,
        )
        offers = bot.read_offers()
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0]["guid"], "fone-1")
        self.assertEqual(offers[0]["category"], "tecnologia")

    def test_offer_message_escapes_untrusted_title(self):
        message = bot.offer_message({
            "title": "<Oferta> & teste",
            "link": "https://vitrinecerteira.com.br/produtos/item/",
            "category": "outros",
        })
        self.assertIn("&lt;Oferta&gt; &amp; teste", message)
        self.assertNotIn("<Oferta>", message)


if __name__ == "__main__":
    unittest.main()
