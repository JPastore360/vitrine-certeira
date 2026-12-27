import unittest

from scripts.google_growth_bot import audit_social_channels, build_catalog_ranking


def make_product(item_id, name, category, *, sales=1200, rating=4.8, commission=0.12):
    return {
        "id": f"shopee-{item_id}",
        "itemId": str(item_id),
        "name": name,
        "category": category,
        "categoryName": category,
        "price": "R$ 99,90",
        "image": f"https://images.example.com/{item_id}.jpg",
        "affiliateUrl": f"https://s.shopee.com.br/{item_id}",
        "sales": sales,
        "ratingStar": rating,
        "commissionRate": commission,
    }


class GrowthReportConsistencyTests(unittest.TestCase):
    def test_report_uses_the_same_taxonomy_eligibility_and_deduplication_as_catalog(self):
        misclassified_phone = make_product(
            "phone-1",
            "Fone Bluetooth OWS Sem Fio para Academia",
            "fitness",
        )
        duplicate_phone = make_product(
            "phone-2",
            "Fone Bluetooth OWS Sem Fio para Academia",
            "fitness",
        )
        misclassified_weights = make_product(
            "weights-1",
            "Kit Halteres e Anilhas para Musculação",
            "casa",
        )

        prepared, categories, ranked = build_catalog_ranking(
            [misclassified_phone, duplicate_phone, misclassified_weights]
        )

        self.assertEqual(len(prepared), 2)
        self.assertEqual(categories["Tecnologia"], 1)
        self.assertEqual(categories["Academia & Fitness"], 1)
        self.assertEqual(sum(categories.values()), len(prepared))
        self.assertEqual(len(ranked), len(prepared))
        self.assertEqual(
            {item["category"] for item in ranked},
            {"Tecnologia", "Academia & Fitness"},
        )

    def test_social_audit_distinguishes_repository_configuration_from_live_delivery(self):
        channels = audit_social_channels()

        self.assertIn("instagram", channels)
        self.assertIn("pinterest", channels)
        self.assertIn("telegram", channels)
        for channel in channels.values():
            self.assertIn("configured_in_repository", channel)
            self.assertFalse(channel["runtime_delivery_verified"])


if __name__ == "__main__":
    unittest.main()
