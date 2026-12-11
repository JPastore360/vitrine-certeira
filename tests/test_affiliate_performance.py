import csv
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_affiliate_performance import (
    aggregate_rows,
    parse_number,
    read_csv_rows,
)


class AffiliatePerformanceTests(unittest.TestCase):
    def test_brazilian_currency(self):
        self.assertEqual(parse_number("R$ 1.234,56", money=True), 1234.56)
        self.assertEqual(parse_number("125,90", money=True), 125.90)

    def test_aggregates_clicks_and_orders(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "affiliate.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow([
                    "inicio_periodo", "fim_periodo", "marketplace", "sub_id",
                    "id_produto", "nome_produto", "cliques", "pedidos",
                    "vendas_br", "comissao_estimada_br", "comissao_confirmada_br",
                ])
                writer.writerow([
                    "2026-12-01", "2026-12-07", "Shopee", "vc_site_casa",
                    "SKU-1", "Produto Teste", "100", "5", "1000,00", "80,00", "60,00",
                ])
                writer.writerow([
                    "2026-12-01", "2026-12-07", "Shopee", "vc_site_casa",
                    "SKU-1", "Produto Teste", "20", "1", "200,00", "16,00", "12,00",
                ])
            rows = read_csv_rows(path)
            grouped = aggregate_rows(rows)

        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["clicks"], 120)
        self.assertEqual(grouped[0]["orders"], 6)
        self.assertAlmostEqual(grouped[0]["conversion_rate"], 0.05)
        self.assertEqual(grouped[0]["commission_confirmed_brl"], 72)

    def test_cancellation_warning_has_priority(self):
        item = {
            "marketplace": "Shopee", "tracking_id": "", "sub_id": "", "channel": "",
            "campaign": "", "product_id": "1", "product_name": "Produto",
            "category": "Casa", "clicks": 100, "orders": 4, "items_sold": 4,
            "gross_sales_brl": 500, "commission_estimated_brl": 50,
            "commission_confirmed_brl": 30, "cancelled_orders": 2,
            "period_start": "2026-12-01", "period_end": "2026-12-07",
        }
        result = aggregate_rows([item])[0]
        self.assertEqual(result["recommendation"], "Investigar cancelamentos/devoluções")


if __name__ == "__main__":
    unittest.main()
