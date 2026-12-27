import unittest

from scripts.product_taxonomy import category_label, classify_product_category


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

    def test_corrects_clear_misclassified_categories(self):
        cases = [
            ("Fone Bluetooth OWS Sem Fio para Academia", "fitness", "tech"),
            ("Colchonete Academia EVA 100x50cm Tapete Yoga Pilates", "casa", "fitness"),
            ("Kit Parafusadeira Elétrica/Furadeira 48 Peças", "auto", "tools"),
            ("Mangueira de Jardim Trançada Reforçada", "auto", "agro"),
            ("Suporte Para Telefone Celular De Motocicleta", "tools", "auto"),
            ("Mini Liquidificador Portátil + Cabo USB", "tech", "casa"),
            ("Câmera de Segurança Wi-Fi IP", "casa", "tech"),
            ("Aromatizador de Carro com Clipe", "casa", "auto"),
            ("Lixador de Pé Elétrico para Pedicure", "tools", "beauty"),
            ("Bolsa Fitness Braçadeira de Celular", "tech", "fitness"),
        ]
        for name, current, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(classify_product_category(name, current), expected)

    def test_does_not_reclassify_incidental_terms(self):
        cases = [
            ("Fone Bluetooth para academia e caminhada", "tech", "tech"),
            ("Mini Liquidificador Portátil com Cabo USB", "casa", "casa"),
            ("Smartphone Motorola Moto G17 128GB", "tech", "tech"),
            ("Mangueira de Jardim para lavagem de carro", "agro", "agro"),
            ("Kit 2 Mesas de Cabeceira com Porta-Celular", "casa", "casa"),
            ("Ventilador portátil recarregável com carregador", "casa", "casa"),
            ("Expositor de Perfumes e Cosméticos", "util", "util"),
        ]
        for name, current, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(classify_product_category(name, current), expected)

    def test_corrects_additional_misclassified_products(self):
        cases = [
            ("Kit Halteres e Anilhas para Musculação", "casa", "fitness"),
            ("Esteira Elétrica Ergométrica Dobrável", "casa", "fitness"),
            ("Bicicleta Ergométrica para Treino em Casa", "util", "fitness"),
            ("Escova de Limpeza Ajustável para Janela, Banheiro e Cozinha", "tools", "casa"),
            ("Kit Potes de Vidro Herméticos para Marmita Fitness", "fitness", "casa"),
            ("Esteira para Sofá Porta Copos e Organizador", "tech", "casa"),
            ("Kit com 3 Esponjas para Maquiagem", "casa", "beauty"),
            ("Organizador de Cosméticos e Maquiagem Acrílico", "beauty", "util"),
            ("Expositor de Perfumes e Cosméticos 3 Andares", "perfume", "util"),
            ("Carregador de Bateria Automotivo 12V", "tech", "auto"),
            ("Aspirador Automotivo Portátil", "tech", "auto"),
            ("Headset Gamer Bluetooth", "tech", "games"),
        ]
        for name, current, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(classify_product_category(name, current), expected)

    def test_category_labels_are_consistent(self):
        self.assertEqual(category_label("fitness"), "Academia & Fitness")
        self.assertEqual(category_label("auto"), "Automotivo")
        self.assertEqual(category_label("unknown"), "Utilidades")

    def test_leaves_unrelated_products_unchanged(self):
        self.assertEqual(classify_product_category("Organizador de cozinha", "casa"), "casa")


if __name__ == "__main__":
    unittest.main()
