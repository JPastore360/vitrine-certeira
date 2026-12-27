import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts.sync_shopee_conversions import (
    build_conversion_query,
    date_range_timestamps,
    fetch_conversion_reports,
    smoke_test_conversion_report,
    summarize_conversions,
    write_private_report,
)


def sample_conversion(conversion_id, order_id, amount, subid, item_id):
    return {
        "conversionId": conversion_id,
        "purchaseTime": 1798400000,
        "clickTime": 1798390000,
        "totalCommission": amount,
        "utmContent": subid,
        "orders": [{
            "orderId": order_id,
            "orderStatus": "PENDING",
            "items": [{
                "itemId": item_id,
                "itemName": f"Produto {item_id}",
                "shopName": "Loja Teste",
                "itemPrice": "50.00",
                "qty": 2,
                "itemTotalCommission": amount,
                "displayItemStatus": "PENDING",
            }],
        }],
    }


class ShopeeConversionSyncTests(unittest.TestCase):
    def test_date_range_uses_sao_paulo_local_day_boundaries(self):
        start, end = date_range_timestamps("2026-12-01", "2026-12-01")
        self.assertEqual(end - start, 24 * 60 * 60 - 1)

    def test_rejects_reversed_date_range(self):
        with self.assertRaisesRegex(ValueError, "anterior"):
            date_range_timestamps("2026-12-02", "2026-12-01")

    def test_query_contains_documented_conversion_fields_and_escaped_cursor(self):
        query = build_conversion_query(100, 200, limit=50, scroll_id='cursor"\nvalue')
        self.assertIn("conversionReport(", query)
        self.assertIn("purchaseTimeStart: 100", query)
        self.assertIn("totalCommission", query)
        self.assertIn("itemTotalCommission", query)
        self.assertIn('scrollId: "cursor\\\"\\nvalue"', query)

    def test_live_smoke_test_checks_schema_without_fetching_or_writing_order_report(self):
        response = {
            "data": {
                "conversionReport": {
                    "nodes": [],
                    "pageInfo": {"hasNextPage": True, "scrollId": "next-page"},
                }
            }
        }
        request = Mock(return_value=response)
        result = smoke_test_conversion_report("app", "secret", 100, 200, request_fn=request)
        self.assertEqual(result, {
            "response_valid": True,
            "records_returned": 0,
            "has_next_page": True,
        })
        request.assert_called_once()
        self.assertIn("limit: 1", request.call_args.args[2])

    def test_live_smoke_test_rejects_invalid_conversion_report_shape(self):
        request = Mock(return_value={"data": {"conversionReport": None}})
        with self.assertRaisesRegex(RuntimeError, "data.conversionReport"):
            smoke_test_conversion_report("app", "secret", 100, 200, request_fn=request)

    def test_fetches_each_cursor_page_and_deduplicates_conversion_ids(self):
        first = {
            "data": {
                "conversionReport": {
                    "nodes": [sample_conversion("conv-1", "order-1", "4.50", "instagram", "item-1")],
                    "pageInfo": {"hasNextPage": True, "scrollId": "cursor-1"},
                }
            }
        }
        second = {
            "data": {
                "conversionReport": {
                    "nodes": [
                        sample_conversion("conv-1", "order-1", "4.50", "instagram", "item-1"),
                        sample_conversion("conv-2", "order-2", "3.25", "pinterest", "item-2"),
                    ],
                    "pageInfo": {"hasNextPage": False, "scrollId": None},
                }
            }
        }
        calls = []

        def fake_request(app_id, secret, query):
            calls.append(query)
            return [first, second][len(calls) - 1]

        records, pages = fetch_conversion_reports(
            "id", "secret", 100, 200, limit=50, request_fn=fake_request
        )
        self.assertEqual(pages, 2)
        self.assertEqual(len(calls), 2)
        self.assertNotIn("scrollId:", calls[0])
        self.assertIn('scrollId: "cursor-1"', calls[1])
        self.assertEqual([item["conversionId"] for item in records], ["conv-1", "conv-2"])

    def test_missing_cursor_stops_instead_of_repeating_or_dropping_pages(self):
        request = Mock(return_value={
            "data": {"conversionReport": {
                "nodes": [],
                "pageInfo": {"hasNextPage": True, "scrollId": None},
            }}
        })
        with self.assertRaisesRegex(RuntimeError, "não retornou scrollId"):
            fetch_conversion_reports("id", "secret", 100, 200, request_fn=request)

    def test_summary_counts_unique_orders_and_keeps_commission_estimated(self):
        records = [
            sample_conversion("conv-1", "order-1", "4.50", "instagram", "item-1"),
            sample_conversion("conv-2", "order-1", "2.00", "instagram", "item-2"),
            sample_conversion("conv-3", "order-2", "3.25", "", "item-1"),
        ]
        summary = summarize_conversions(records)
        self.assertEqual(summary["conversions"], 3)
        self.assertEqual(summary["orders"], 2)
        self.assertEqual(summary["items_sold"], 6)
        self.assertEqual(summary["estimated_commission_brl"], "9.75")
        self.assertEqual(summary["commission_status"], "estimated_only")
        self.assertEqual(summary["order_status_counts"], {"PENDING": 3})
        instagram = next(row for row in summary["by_sub_id"] if row["utm_content"] == "instagram")
        self.assertEqual(instagram["orders"], 1)

    def test_report_is_written_only_to_the_selected_private_directory(self):
        records = [sample_conversion("conv-1", "order-1", "4.50", "site", "item-1")]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "private"
            path = write_private_report(records, "2026-12-01", "2026-12-02", target, pages=1)
            self.assertTrue(path.is_file())
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["commission_status"], "estimated_only")
            self.assertEqual(payload["summary"]["conversions"], 1)
            self.assertIn("ConversionReport traz comissões estimadas", payload["summary"]["confirmed_commission_note"])


if __name__ == "__main__":
    unittest.main()
