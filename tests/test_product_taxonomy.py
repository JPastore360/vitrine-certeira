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
            ("Protetor Diário Carefree Proteção com Perfume 80 Unidades", "perfume"),
            ("Celimax Brightening Pore+ Dark Spot Cream 35ml, 7ml", "perfume"),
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
            ("Revitalizador de farol remove amarelado", "casa", "auto"),
            ("Kit Acessórios Banheiro Cabide Toalheiros Papeleira", "agro", "casa"),
            ("Fita Selante De PVC À Prova D'Água Para Cozinha", "tools", "casa"),
            ("Cuticle Pusher Nail Oil Pen Portable Ceramic", "perfume", "beauty"),
            ("Acnezil Gel 20g", "perfume", "beauty"),
            ("HUAWEI Band 10 Relógio Smartchwatch", "fitness", "tech"),
            ("Pulverizador de Espuma de Pressão Manual para Lavar Carro e Jardinagem", "casa", "auto"),
            ("Snow Foam Pulverizador Manual Lavagem Automotiva", "agro", "auto"),
            ("Mangueira Mágica para Jardim e Lavagem de Carro", "auto", "agro"),
            ("Pulverizador Portátil Borrifador Manual Alta Pressão 2 Litros", "agro", "casa"),
            ("Suportes Práticos de Controle Remoto, Suportes de Parede", "tech", "casa"),
            ("Relógio masculino de 2 polegadas com Bluetooth", "fitness", "tech"),
            ("Kit Mobilador Completo Gamer Teclado Mouse RGB Free Fire", "tech", "games"),
            ("Fone de Ouvido Bluetooth Gamer com Microfone", "tech", "games"),
            ("Y10 Motocicleta Bluetooth Fone de Ouvido Capacete", "tech", "auto"),
            ("Bolsa Pochete Unissex Esportiva Impermeável Fitness Para Celular", "tech", "fitness"),
            ("Mini Projetor de Luz Noturna Estrela de Astronauta Decoração Galáxia", "tech", "casa"),
            ("Lampião LED Solar para Barraca e Acampamento", "tech", "util"),
            ("Suporte para Botijão de Gás Multiuso com Rodinhas Jardinagem", "agro", "casa"),
            ("Suporte Porta Papel Higiênico com Suporte para Celular", "tech", "casa"),
            ("Suporte Magnético para Celular Automotivo para Carro", "tech", "auto"),
            ("1/2/3/4 Suporte magnético com imã para celular universal potente automotivo para carro", "tech", "auto"),
            ("Serrote Podador de Galhos Altos 2em1 Poda e Serra", "tools", "agro"),
            ("Vassoura Metálica para Grama e Jardim", "casa", "agro"),
            ("Removedor de Cutículas e Lixa Eletrônica Portátil Lixadeira Unha", "tools", "beauty"),
            ("Adaptador de Carro de Carregamento Rápido USB-C", "tech", "auto"),
            ("Casinha Plástica Cachorro N5 e N6 com Colchonete", "fitness", "casa"),
            ("Colchonete de Carrinho + Protetor de cinto DUPLA FACE", "fitness", "casa"),
            ("colchonete para carrinho acolchoado tamanho universal fofinha", "fitness", "casa"),
            ("Capa Colchonete para carrinho de bebê tamanho universal dupla face", "fitness", "casa"),
            ("Colchão Carrinho Moises Colchonete Fronha 100% Algodão Menino Menina Neutro", "fitness", "casa"),
            ("Corda De Pular Infantil 2,2m Com Glitter Brinquedo", "fitness", "util"),
            ("Colchão Carrinho Moisés Colchonete Fronha 100% Algodão Menino Menina", "fitness", "casa"),
            ("Caneta Rejunte Reparadora Permanente para Banheiro", "tools", "casa"),
            ("Kit 100 Esponjas + Aplicador metálico De Unha", "tools", "beauty"),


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

    def test_leaves_unrelated_products_unchanged(self):
        self.assertEqual(classify_product_category("Organizador de cozinha", "casa"), "casa")


if __name__ == "__main__":
    unittest.main()
