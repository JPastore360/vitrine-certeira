import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import telegram_publisher


class TelegramPublisherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = self.root / "manifest.json"
        self.state = self.root / "telegram-publisher-state.json"
        self.payload = {
            "date": "2026-12-24",
            "slot": "evening",
            "productId": "shopee-43852360893",
            "imageUrl": "https://example.com/product.jpg",
            "caption": "Oferta de teste",
            "dailyOfferPage": "https://vitrinecerteira.com.br/vitrine/",
        }
        self.manifest.write_text(json.dumps(self.payload), encoding="utf-8")
        self.state.write_text(json.dumps({"publications": {
            "2026-12-24:afternoon": {
                "status": "published",
                "productId": "shopee-43852360893",
                "messageId": 5,
            }
        }}), encoding="utf-8")

    @mock.patch.dict("os.environ", {
        "TELEGRAM_BOT_TOKEN": "test-token",
        "TELEGRAM_CHAT_ID": "@test-channel",
    })
    @mock.patch("scripts.telegram_publisher.STATE_PATH")
    @mock.patch("scripts.telegram_publisher.urllib.request.urlopen")
    def test_blocks_product_already_published_in_another_slot(self, urlopen, state_path):
        state_path.__str__.return_value = str(self.state)
        # Path methods are used by the publisher, so patch with the actual Path object.
        state_path.return_value = self.state
        with mock.patch.object(telegram_publisher, "STATE_PATH", self.state):
            result = telegram_publisher.publish(self.manifest)
        self.assertEqual(result, 0)
        urlopen.assert_not_called()

    @mock.patch.dict("os.environ", {
        "TELEGRAM_BOT_TOKEN": "test-token",
        "TELEGRAM_CHAT_ID": "@test-channel",
    })
    @mock.patch("scripts.telegram_publisher.urllib.request.urlopen")
    def test_blocks_retry_after_same_slot_was_published(self, urlopen):
        data = json.loads(self.state.read_text(encoding="utf-8"))
        data["publications"]["2026-12-24:evening"] = {
            "status": "published",
            "productId": "shopee-43852360893",
            "messageId": 6,
        }
        self.state.write_text(json.dumps(data), encoding="utf-8")
        with mock.patch.object(telegram_publisher, "STATE_PATH", self.state):
            result = telegram_publisher.publish(self.manifest)
        self.assertEqual(result, 0)
        urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
