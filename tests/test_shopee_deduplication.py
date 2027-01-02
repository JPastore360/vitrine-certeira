import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import collect_shopee_bestsellers as collector


class ShopeeDeduplicationTests(unittest.TestCase):
    def test_duplicate_reason_preserves_existing_affiliate_link_priority(self):
        reason = collector.first_duplicate_reason(
            item_id="123",
            affiliate_link_key="https://s.shopee.com.br/existing",
            product_link_key="",
            name="Produto novo",
            image="https://images.example.com/new.jpg",
            existing_ids={"123"},
            existing_links={"https://s.shopee.com.br/existing"},
            candidate_links=set(),
            existing_product_links=set(),
            candidate_product_links=set(),
            existing_names=[],
            candidate_names=[],
            existing_image_names={},
            candidate_image_names={},
        )
        self.assertEqual(reason, "affiliate_link_in_catalog")

    def test_duplicate_reason_detects_catalog_item_id_when_link_is_new(self):
        reason = collector.first_duplicate_reason(
            item_id="123",
            affiliate_link_key="https://s.shopee.com.br/new",
            product_link_key="",
            name="Produto novo",
            image="https://images.example.com/new.jpg",
            existing_ids={"123"},
            existing_links=set(),
            candidate_links=set(),
            existing_product_links=set(),
            candidate_product_links=set(),
            existing_names=[],
            candidate_names=[],
            existing_image_names={},
            candidate_image_names={},
        )
        self.assertEqual(reason, "item_id_in_catalog")

    def test_tracking_parameters_do_not_make_a_new_url(self):
        first = "https://www.example.com/item/123?utm_source=feed&ref_=abc&variant=blue"
        second = "https://example.com/item/123?variant=blue"
        self.assertEqual(
            collector.normalize_url(first),
            collector.normalize_url(second),
        )

    def test_same_product_with_reordered_seller_title_is_duplicate(self):
        existing = "Fone Bluetooth Sem Fio TWS com Cancelamento de Ruído"
        candidate = "TWS Fone Sem Fio Bluetooth com Cancelamento de Ruído"
        self.assertTrue(collector.is_duplicate_name(candidate, [existing]))

    def test_different_capacity_variants_are_not_merged_by_title_alone(self):
        existing = "Smartphone Samsung Galaxy A15 128GB 6GB RAM"
        candidate = "Smartphone Samsung Galaxy A15 256GB 8GB RAM"
        self.assertFalse(collector.is_duplicate_name(candidate, [existing]))

    def test_same_image_only_is_not_enough_to_reject(self):
        known = {"https://images.example/item.jpg": ["Fone Bluetooth TWS"]}
        self.assertFalse(
            collector.is_duplicate_image_name(
                "Garrafa térmica inox 1 litro",
                "https://images.example/item.jpg",
                known,
            )
        )

    def test_same_image_and_similar_title_are_duplicate(self):
        known = {
            "https://images.example/item.jpg": [
                "Pulverizador Agrícola Lateral Manual 5 Litros"
            ]
        }
        self.assertTrue(
            collector.is_duplicate_image_name(
                "Pulverizador Manual Agrícola 5 Litros",
                "https://images.example/item.jpg",
                known,
            )
        )

    def test_same_image_catches_reworded_listing_titles(self):
        known = {
            "https://images.example/gamer-kit.jpg": [
                "Kit Mobilador Completo Gamer Teclado Mouse RGB Hub Usb Tipo C Free Fire Android OTG Tripé Flexível"
            ]
        }
        self.assertTrue(
            collector.is_duplicate_image_name(
                "Mobilador Gamer para Celular Free Fire Roblox com Teclado RGB Mouse Gamer Mouse Pad Hub USB-C para Jogos Android Mobile",
                "https://images.example/gamer-kit.jpg",
                known,
            )
        )

    def test_existing_rendered_cards_are_indexed(self):
        original = collector.HTML_FILE
        fixture = """
        <script>const products = [
          { name: "Produto seed", affiliateUrl: "https://s.shopee.com.br/abc",
            productLink: "https://shop.example/item/1", image: "https://img.example/1.jpg",
            itemId: "1" }
        ];
        </script>
        <article class="product-card">
          <a class="product-photo" href="https://s.shopee.com.br/def">
            <img src="https://img.example/2.jpg" alt="Produto prerenderizado">
          </a>
          <div class="product-body"><h2>Produto prerenderizado</h2></div>
        </article>
        """
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".html", delete=False
            ) as handle:
                handle.write(fixture)
                temporary_path = Path(handle.name)
            collector.HTML_FILE = temporary_path
            names, links, ids, product_links, image_pairs = (
                collector.extract_existing_html_products()
            )
            self.assertIn("Produto seed", names)
            self.assertIn("Produto prerenderizado", names)
            self.assertIn("https://s.shopee.com.br/def", links)
            self.assertIn("1", ids)
            self.assertIn("https://shop.example/item/1", product_links)
            self.assertIn(
                ("https://img.example/2.jpg", "Produto prerenderizado"),
                image_pairs,
            )
        finally:
            collector.HTML_FILE = original
            if "temporary_path" in locals():
                temporary_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
