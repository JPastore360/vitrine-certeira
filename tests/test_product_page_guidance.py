import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from generate_top_product_pages import PRODUCT_CHECKLISTS, product_checklist, product_page


class ProductPageGuidanceTests(unittest.TestCase):
    def setUp(self):
        self.product = {
            "name": "Fone Bluetooth Sem Fio",
            "category": "tech",
            "description": "Fone sem fio com conexão Bluetooth.",
            "price": "R$ 89,90",
            "image": "https://cf.shopee.com.br/file/example-image",
            "affiliateUrl": "https://s.shopee.com.br/example123",
            "sales": 1200,
            "ratingStar": 4.8,
            "commissionRate": 0.12,
            "shopName": "Loja Parceira",
        }

    def test_all_supported_categories_have_four_conservative_checks(self):
        self.assertEqual(
            set(PRODUCT_CHECKLISTS),
            {"tech", "fitness", "casa", "tools", "auto", "agro", "perfume", "beauty", "games", "util"},
        )
        for category in PRODUCT_CHECKLISTS:
            with self.subTest(category=category):
                checks = product_checklist(category)
                self.assertEqual(len(checks), 4)
                self.assertTrue(all(len(item) > 30 for item in checks))

    def test_unknown_category_uses_safe_general_guidance(self):
        self.assertEqual(product_checklist("unknown"), product_checklist("util"))

    def test_product_page_renders_category_guidance_and_affiliate_cta(self):
        page = product_page(self.product, "fone-bluetooth-sem-fio-123456", "2027-01-02")
        self.assertIn("<h2>O que conferir antes de comprar</h2>", page)
        for item in product_checklist("tech"):
            self.assertIn(item, page)
        self.assertIn(
            'href="https://s.shopee.com.br/example123" target="_blank" rel="nofollow sponsored noopener"',
            page,
        )
        self.assertIn("a Vitrine Certeira poderá receber uma comissão", page)
        self.assertIn("Estes são critérios gerais para a categoria", page)


if __name__ == "__main__":
    unittest.main()
