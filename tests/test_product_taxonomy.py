import unittest

from scripts.product_taxonomy import category_label, classify_product_category


class ProductTaxonomyTests(unittest.TestCase):
    def test_reclassifies_cross_category_products(self):
        cases = [
            ("Colchonete Academia EVA 100x50cm Tapete Yoga Pilates Fitness", "casa", "fitness"),
            ("Fone Bluetooth OWS Sem Fio para Academia e Caminhada", "fitness", "tech"),
            ("Smartwatch Esportivo Fitness Relógio Inteligente", "fitness", "tech"),
            ("Suporte para celular de motocicleta à prova d'água", "tools", "auto"),
            ("Suporte magnético para celular automotivo para carro", "tech", "auto"),
            ("Mangueira de Jardim Trançada Reforçada", "tools", "agro"),
            ("Kit Ferramentas de Jardinagem para Horta", "tools", "agro"),
            ("Pistola de Pintura Elétrica 500W Pulverizador de Tinta", "agro", "tools"),
            ("Escova de Limpeza Ajustável para Janela, Banheiro e Cozinha", "tools", "casa"),
            ("Kit Potes de Vidro Herméticos para Marmita Fitness", "fitness", "casa"),
            ("Esteira para Sofá Porta Copos e Organizador", "tech", "casa"),
            ("Kit com 3 Esponjas para Maquiagem", "casa", "beauty"),
            ("Organizador de Cosméticos e Maquiagem Acrílico", "beauty", "util"),
            ("Aromatizador de Carro com Clipe para Ar Condicionado", "perfume", "auto"),
            ("Kit Halteres e Anilhas para Musculação", "casa", "fitness"),
            ("Esteira Elétrica Ergométrica Dobrável", "casa", "fitness"),
            ("Bicicleta Ergométrica para Treino em Casa", "util", "fitness"),
            ("Headset Gamer Bluetooth", "tech", "games"),
        ]
        for name, current, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(classify_product_category(name, current), expected)

    def test_preserves_ambiguous_and_multi_use_items(self):
        self.assertEqual(classify_product_category("Garrafa de água portátil", "util"), "util")
        self.assertEqual(classify_product_category("Smartwatch Fitness Esportivo", "tech"), "tech")
        self.assertEqual(classify_product_category("Aromatizador de ambiente", "util"), "util")

    def test_preserves_fragrances_and_excludes_holders(self):
        self.assertEqual(
            classify_product_category("Body Splash Florat Red + Hidratante Corporal", "beauty"),
            "perfume",
        )
        self.assertEqual(
            classify_product_category("Expositor de Perfumes e Cosméticos 3 Andares", "perfume"),
            "util",
        )

    def test_category_labels_are_consistent(self):
        self.assertEqual(category_label("fitness"), "Academia & Fitness")
        self.assertEqual(category_label("auto"), "Automotivo")
        self.assertEqual(category_label("unknown"), "Utilidades")


if __name__ == "__main__":
    unittest.main()
