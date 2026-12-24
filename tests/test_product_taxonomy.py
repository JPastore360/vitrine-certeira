import unittest

from scripts.product_taxonomy import classify_product_category


class ProductTaxonomyTests(unittest.TestCase):
    def test_moves_clear_skincare_out_of_perfumes_and_household(self):
        cases = [
            ("Principia Gel de Limpeza Suave GL-02", "casa"),
            ("Hidratante Labial Carmed Crystal Pink", "perfume"),
            ("NIVEA Creme Hidratante Lata 145g", "perfume"),
            ("Sérum facial com niacinamida", "perfume"),
            ("Kit Dupla Renovadores Faciais Kokeshi Pele Porcelana Olhos Gueixa", "perfume"),
        ]
        for name, category in cases:
            with self.subTest(name=name):
                self.assertEqual(classify_product_category(name, category), "beauty")

    def test_preserves_fragrances_and_gift_sets(self):
        self.assertEqual(
            classify_product_category("Body Splash Florat Red + Hidratante Corporal", "perfume"),
            "perfume",
        )
        self.assertEqual(
            classify_product_category("Kit Perfume + Hidratante + Body Splash", "perfume"),
            "perfume",
        )

    def test_preserves_electrical_face_devices_in_tools(self):
        self.assertEqual(
            classify_product_category("Limpador Facial Elétrico Recarregável USB", "tools"),
            "tools",
        )
        self.assertEqual(
            classify_product_category("Massageador Facial Elétrico", "tools"),
            "tools",
        )

    def test_leaves_unrelated_products_unchanged(self):
        self.assertEqual(classify_product_category("Organizador de cozinha", "casa"), "casa")


if __name__ == "__main__":
    unittest.main()
