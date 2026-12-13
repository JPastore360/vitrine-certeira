import csv
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from scripts.analyze_affiliate_performance import (
    aggregate_rows,
    export_report,
    parse_number,
    read_csv_rows,
)


class AffiliatePerformanceTests(unittest.TestCase):
    def test_brazilian_currency(self):
        self.assertEqual(parse_number("R$ 1.234,56", money=True), Decimal("1234.56"))
        self.assertEqual(parse_number("125,90", money=True), Decimal("125.90"))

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
        self.assertEqual(grouped[0]["commission_confirmed_brl"], Decimal("72.00"))

    def test_custom_minimum_clicks_is_respected(self):
        row = {
            "marketplace": "Shopee", "tracking_id": "", "sub_id": "", "channel": "",
            "campaign": "", "product_id": "2", "product_name": "Produto",
            "category": "Casa", "clicks": 25, "orders": 1, "items_sold": 1,
            "gross_sales_brl": Decimal("100"), "commission_estimated_brl": Decimal("10"),
            "commission_confirmed_brl": Decimal("0"), "cancelled_orders": 0,
            "period_start": "2026-12-01", "period_end": "2026-12-07",
        }
        result = aggregate_rows([row], min_clicks=30)[0]
        self.assertEqual(result["recommendation"], "Amostra insuficiente: coletar mais dados")

    def test_private_report_files_are_generated(self):
        row = {
            "marketplace": "Amazon", "tracking_id": "vc-site", "sub_id": "", "channel": "site",
            "campaign": "", "product_id": "3", "product_name": "Produto Amazon",
            "category": "Tech", "clicks": 50, "orders": 3, "items_sold": 3,
            "gross_sales_brl": Decimal("300"), "commission_estimated_brl": Decimal("20"),
            "commission_confirmed_brl": Decimal("18"), "cancelled_orders": 0,
            "period_start": "2026-12-01", "period_end": "2026-12-07",
        }
        with tempfile.TemporaryDirectory() as folder:
            result = export_report([row], Path(folder), min_clicks=20)
            self.assertTrue(result["html"].is_file())
            self.assertTrue(result["json"].is_file())
            self.assertTrue(result["csv"].is_file())
            self.assertIn("Comissão confirmada", result["html"].read_text(encoding="utf-8"))


    def test_confirmed_commission_ranks_ahead_of_larger_estimate(self):
        base = {
            "marketplace": "Shopee", "tracking_id": "", "sub_id": "", "channel": "",
            "campaign": "", "category": "Casa", "clicks": 100, "orders": 2,
            "items_sold": 2, "gross_sales_brl": Decimal("1000"),
            "commission_estimated_brl": Decimal("0"), "commission_confirmed_brl": Decimal("0"),
            "cancelled_orders": 0, "period_start": "2026-12-01", "period_end": "2026-12-07",
        }
        provisional = {
            **base, "product_id": "estimate", "product_name": "Estimativa alta",
            "commission_estimated_brl": Decimal("500"),
        }
        confirmed = {
            **base, "product_id": "confirmed", "product_name": "Comissão confirmada",
            "commission_estimated_brl": Decimal("20"),
            "commission_confirmed_brl": Decimal("10"),
        }
        ranked = aggregate_rows([provisional, confirmed])
        self.assertEqual(ranked[0]["product_id"], "confirmed")
        self.assertEqual(ranked[0]["priority_rank"], 0)
        self.assertEqual(ranked[1]["priority_rank"], 1)

    def test_cancellation_warning_has_priority(self):
        item = {
            "marketplace": "Shopee", "tracking_id": "", "sub_id": "", "channel": "",
            "campaign": "", "product_id": "1", "product_name": "Produto",
            "category": "Casa", "clicks": 100, "orders": 4, "items_sold": 4,
            "gross_sales_brl": Decimal("500"), "commission_estimated_brl": Decimal("50"),
            "commission_confirmed_brl": Decimal("30"), "cancelled_orders": 2,
            "period_start": "2026-12-01", "period_end": "2026-12-07",
        }
        result = aggregate_rows([item])[0]
        self.assertEqual(result["recommendation"], "Investigar cancelamentos/devoluções")


if __name__ == "__main__":
    unittest.main()
