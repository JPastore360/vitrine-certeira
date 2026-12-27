import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from scripts import social_publisher as publisher


class SocialPublisherTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 22, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.product = {
            "id": "shopee-123",
            "store": "Shopee",
            "name": "Organizador multiuso para cozinha",
            "price": "R$ 29,90",
            "image": "https://images.example.com/product.jpg",
            "affiliateUrl": "https://s.shopee.com.br/example",
            "category": "casa",
            "categoryName": "Casa & Cozinha",
            "sales": 1200,
            "ratingStar": 4.8,
            "commissionRate": 0.12,
        }
        self.second_product = dict(
            self.product,
            id="shopee-456",
            name="Fone Bluetooth sem fio",
            price="R$ 59,90",
            image="https://images.example.com/headphones.jpg",
            affiliateUrl="https://s.shopee.com.br/headphones",
            category="tech",
            categoryName="Tecnologia",
            sales=2400,
            ratingStar=4.9,
            commissionRate=0.15,
        )
        self.third_product = dict(
            self.product,
            id="shopee-789",
            name="Kit faixa elástica para treino",
            price="R$ 39,90",
            image="https://images.example.com/bands.jpg",
            affiliateUrl="https://s.shopee.com.br/bands",
            category="fitness",
            categoryName="Fitness",
            sales=1800,
            ratingStar=4.8,
            commissionRate=0.14,
        )
        self.feed = {
            "lastValidatedAt": self.now.isoformat(),
            "products": [self.product, self.second_product, self.third_product],
        }

    def test_parse_price_brazilian_format(self):
        self.assertEqual(publisher.parse_price("R$ 1.234,56"), 1234.56)
        self.assertIsNone(publisher.parse_price("preço indisponível"))

    def test_product_requires_https_affiliate_link(self):
        item = dict(self.product, affiliateUrl="http://s.shopee.com.br/example")
        self.assertFalse(publisher.product_is_publishable(item))

    def test_product_requires_image_and_minimum_quality(self):
        self.assertFalse(publisher.product_is_publishable(dict(self.product, image="")))
        self.assertFalse(publisher.product_is_publishable(dict(self.product, ratingStar=4.2)))
        self.assertFalse(publisher.product_is_publishable(dict(self.product, sales=20)))

    def test_product_can_be_selected_when_feed_is_fresh(self):
        selected = publisher.choose_product(self.feed, {"published": []}, now=self.now)
        self.assertIn(selected["id"], {self.product["id"], self.second_product["id"], self.third_product["id"]})

    def test_three_time_slots_are_resolved_in_brasilia_timezone(self):
        morning = datetime(2026, 12, 22, 10, 30, tzinfo=ZoneInfo("America/Sao_Paulo"))
        afternoon = datetime(2026, 12, 22, 15, 30, tzinfo=ZoneInfo("America/Sao_Paulo"))
        evening = datetime(2026, 12, 22, 19, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.assertEqual(publisher.resolve_slot(morning), "morning")
        self.assertEqual(publisher.resolve_slot(afternoon), "afternoon")
        self.assertEqual(publisher.resolve_slot(evening), "evening")

    def test_different_slots_select_different_products_on_same_day(self):
        state = {"published": [{
            "date": self.now.date().isoformat(),
            "slot": "morning",
            "productId": self.product["id"],
            "channels": {"instagram": {"status": "published"}},
        }]}
        afternoon = self.now.replace(hour=15, minute=30)
        selected = publisher.choose_product(self.feed, state, now=afternoon, slot="afternoon")
        self.assertNotEqual(selected["id"], self.product["id"])

    def test_full_daily_cycle_selects_three_unique_products_and_builds_bio_page(self):
        state = {"published": []}
        slots = [
            ("morning", self.now.replace(hour=10, minute=30)),
            ("afternoon", self.now.replace(hour=15, minute=30)),
            ("evening", self.now.replace(hour=19, minute=0)),
        ]
        selected_offers = []
        for slot, slot_time in slots:
            selected = publisher.choose_product(
                self.feed, state, now=slot_time, slot=slot
            )
            self.assertNotIn(
                selected["id"],
                [offer["id"] for offer in selected_offers],
                f"O slot {slot} reutilizou um produto do mesmo dia.",
            )
            selected_offers.append(dict(selected, slot=slot))
            state["published"].append({
                "date": slot_time.date().isoformat(),
                "slot": slot,
                "productId": selected["id"],
                "channels": {"instagram": {"status": "prepared"}},
            })

        self.assertEqual(len({item["id"] for item in selected_offers}), 3)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vitrine" / "index.html"
            publisher.build_daily_offer_page(selected_offers, path)
            page = path.read_text(encoding="utf-8")

        self.assertEqual(page.count('class="offer-card"'), 3)
        self.assertEqual(page.count('class="cta"'), 3)
        for slot, product in zip(("morning", "afternoon", "evening"), selected_offers):
            self.assertIn(product["name"], page)
            self.assertIn(product["affiliateUrl"], page)
            self.assertIn(publisher.SLOT_LABELS[slot].upper(), page)
        self.assertIn("https://vitrinecerteira.com.br/vitrine/", page)

    def test_same_slot_retry_reuses_the_reserved_product(self):
        state = {"published": [{
            "date": self.now.date().isoformat(),
            "slot": "morning",
            "productId": self.second_product["id"],
            "channels": {"instagram": {"status": "published"}},
        }]}
        selected = publisher.choose_product(self.feed, state, now=self.now, slot="morning")
        self.assertEqual(selected["id"], self.second_product["id"])

    def test_legacy_post_is_migrated_to_its_actual_daypart(self):
        state = {"published": [{
            "date": "2026-12-22",
            "productId": self.product["id"],
            "channels": {"instagram": {"status": "published", "publishedAt": "2026-12-22T18:43:24+00:00"}},
        }]}
        publisher.normalize_state_slots(state)
        self.assertEqual(state["published"][0]["slot"], "afternoon")

    def test_stale_feed_is_blocked(self):
        old = self.now - timedelta(hours=publisher.MAX_FEED_AGE_HOURS + 1)
        feed = dict(self.feed, lastValidatedAt=old.isoformat())
        with self.assertRaises(ValueError):
            publisher.choose_product(feed, {"published": []}, now=self.now)

    def test_product_used_in_last_21_days_is_not_reused(self):
        recent_date = (self.now - timedelta(days=2)).date().isoformat()
        state = {"published": [{"date": recent_date, "productId": self.product["id"]}]}
        selected = publisher.choose_product(self.feed, state, now=self.now)
        self.assertNotEqual(selected["id"], self.product["id"])

    def test_same_day_retry_reuses_same_product(self):
        state = {"published": [{
            "date": self.now.date().isoformat(),
            "slot": "morning",
            "productId": self.product["id"],
            "channels": {"instagram": {"status": "published"}},
        }]}
        selected = publisher.choose_product(self.feed, state, now=self.now, slot="morning")
        self.assertEqual(selected["id"], self.product["id"])

    def test_caption_contains_affiliate_disclosure(self):
        caption = publisher.build_caption(self.product)
        self.assertIn("Aviso de afiliado", caption)
        self.assertIn("Toque no nosso perfil e acesse o LINK DA BIO", caption)
        self.assertIn("https://vitrinecerteira.com.br/vitrine/", caption)
        self.assertNotIn(self.product["affiliateUrl"], caption)

    def test_pinterest_link_targets_individual_product_page_on_claimed_domain(self):
        link = publisher.pinterest_landing_url(self.product)
        self.assertTrue(link.startswith("https://vitrinecerteira.com.br/produtos/"))
        self.assertIn("/organizador-multiuso-para-cozinha-shopee-123/", link)
        self.assertNotIn("?", link)
        self.assertNotIn("affiliateUrl", link)

    def test_social_surfaces_reclassify_products_with_the_shared_taxonomy(self):
        misplaced = dict(
            self.product,
            name="Fone Bluetooth OWS Sem Fio para Academia",
            category="fitness",
            categoryName="Academia & Fitness",
        )
        normalized = publisher.normalize_product_category(misplaced)
        self.assertEqual(normalized["category"], "tech")
        self.assertEqual(normalized["categoryName"], "Tecnologia")

        pin = publisher.pinterest_item_from_product(
            normalized,
            self.now.date().isoformat(),
            normalized["image"],
        )
        self.assertTrue(pin["description"].startswith("Tecnologia:"))

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vitrine" / "index.html"
            publisher.build_daily_offer_page([normalized], path)
            page = path.read_text(encoding="utf-8")
        self.assertIn("Tecnologia", page)
        self.assertNotIn("Academia &amp; Fitness", page)

    def test_pinterest_rss_rejects_external_affiliate_destinations(self):
        item = publisher.pinterest_item_from_product(
            self.product,
            self.now.date().isoformat(),
            self.product["image"],
        )
        item["link"] = self.product["affiliateUrl"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pinterest-rss.xml"
            with self.assertRaisesRegex(ValueError, "Pin bloqueado"):
                publisher.write_pinterest_rss([item], path)
            self.assertFalse(path.exists())

    def test_daily_offer_page_shows_all_daily_products_with_separate_affiliate_buttons(self):
        offers = [
            dict(self.product, slot="afternoon"),
            dict(self.second_product, slot="evening"),
            dict(self.third_product, slot="morning"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vitrine" / "index.html"
            publisher.build_daily_offer_page(offers, path)
            page = path.read_text(encoding="utf-8")
        for product in offers:
            self.assertIn(product["name"], page)
            self.assertIn(product["affiliateUrl"], page)
        self.assertEqual(page.count('class="offer-card"'), 3)
        self.assertEqual(page.count('class="cta"'), 3)
        self.assertIn('rel="sponsored nofollow noopener"', page)
        self.assertIn("VER OFERTA NA SHOPEE", page)
        self.assertIn("links de afiliados", page)
        self.assertIn("https://vitrinecerteira.com.br/vitrine/", page)
        self.assertIn("G-ZRZ9ZCZJEH", page)
        self.assertIn("affiliate_click", page)
        self.assertIn('data-vc-product-id="shopee-123"', page)

    def test_daily_offer_page_rejects_non_https_image_or_affiliate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vitrine" / "index.html"
            with self.assertRaises(ValueError):
                publisher.build_daily_offer_page(dict(self.product, affiliateUrl="http://example.com"), path)

    def test_pinterest_rss_is_valid_and_uses_enclosure_image(self):
        date_key = self.now.date().isoformat()
        image_url = "https://vitrinecerteira.com.br/social-content/generated/test.jpg"
        item = publisher.pinterest_item_from_product(self.product, date_key, image_url)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pinterest-rss.xml"
            publisher.write_pinterest_rss([item], path)
            root = ET.parse(path).getroot()
            channel = root.find("channel")
            self.assertIsNotNone(channel)
            rss_item = channel.find("item")
            self.assertIsNotNone(rss_item)
            self.assertEqual(rss_item.findtext("title"), self.product["name"])
            self.assertTrue(rss_item.findtext("link").startswith("https://vitrinecerteira.com.br/"))
            enclosure = rss_item.find("enclosure")
            self.assertEqual(enclosure.attrib["url"], image_url)
            self.assertEqual(enclosure.attrib["type"], "image/jpeg")

    def test_pinterest_default_daily_batch_starts_at_40_and_is_idempotent(self):
        date_key = self.now.date().isoformat()
        products = [
            dict(
                self.product,
                id=f"shopee-{index}",
                name=f"Produto de teste {index}",
                image=f"https://images.example.com/product-{index}.jpg",
                sales=5000 - index,
            )
            for index in range(100)
        ]

        state = publisher.populate_pinterest_daily_batch(
            products, {"items": [], "usedProductIds": []}, date_key,
            priority_product=products[0],
        )
        daily_items = [item for item in state["items"] if item["date"] == date_key]
        self.assertEqual(state["dailyPinLimit"], 40)
        self.assertEqual(len(daily_items), 40)
        self.assertEqual(len({item["productId"] for item in daily_items}), 40)
        self.assertTrue(all(item["link"].startswith("https://vitrinecerteira.com.br/") for item in daily_items))

        retried = publisher.populate_pinterest_daily_batch(
            products, state, date_key, priority_product=products[0],
        )
        retried_daily = [item for item in retried["items"] if item["date"] == date_key]
        self.assertEqual(len(retried_daily), 40)
        self.assertEqual(len({item["productId"] for item in retried_daily}), 40)
        self.assertEqual(len(retried["usedProductIds"]), 40)

    def test_pinterest_daily_batch_refreshes_existing_category_links_to_product_pages(self):
        date_key = self.now.date().isoformat()
        existing = {
            "guid": f"vitrine-certeira-{date_key}-{self.product['id']}",
            "date": date_key,
            "title": self.product["name"],
            "description": "Existing pin",
            "link": "https://vitrinecerteira.com.br/casa-utilidades.html?utm_source=pinterest",
            "image": self.product["image"],
            "productId": self.product["id"],
        }
        state = publisher.populate_pinterest_daily_batch(
            [self.product],
            {"items": [existing], "usedProductIds": [self.product["id"]]},
            date_key,
        )
        refreshed = state["items"][0]["link"]
        self.assertIn("/produtos/organizador-multiuso-para-cozinha-shopee-123/", refreshed)
        self.assertNotIn("?", refreshed)
        self.assertNotIn("/casa-utilidades.html", refreshed)
        self.assertTrue(state["items"][0]["description"].startswith("Casa & Cozinha:"))

    def test_pinterest_batch_drops_historical_direct_marketplace_destinations(self):
        old_date = (self.now.date() - timedelta(days=3)).isoformat()
        stale_external = {
            "guid": f"vitrine-certeira-{old_date}-old-product-999",
            "date": old_date,
            "title": "Produto antigo",
            "description": "Pin antigo",
            "link": "https://s.shopee.com.br/example",
            "image": self.product["image"],
            "productId": "old-product-999",
        }
        state = publisher.populate_pinterest_daily_batch(
            [],
            {"items": [stale_external], "usedProductIds": ["old-product-999"]},
            self.now.date().isoformat(),
        )
        self.assertEqual(state["items"], [])

    def test_pinterest_batch_refreshes_historical_items_to_our_product_page(self):
        old_date = (self.now.date() - timedelta(days=3)).isoformat()
        old_item = {
            "guid": f"vitrine-certeira-{old_date}-{self.product['id']}",
            "date": old_date,
            "title": self.product["name"],
            "description": "Pin antigo",
            "link": "https://vitrinecerteira.com.br/casa-utilidades.html",
            "image": self.product["image"],
            "productId": self.product["id"],
        }
        state = publisher.populate_pinterest_daily_batch(
            [self.product],
            {"items": [old_item], "usedProductIds": [self.product["id"]]},
            self.now.date().isoformat(),
        )
        self.assertIn("/produtos/organizador-multiuso-para-cozinha-shopee-123/", state["items"][0]["link"])
        self.assertTrue(publisher.is_site_landing_url(state["items"][0]["link"]))

    def test_pinterest_daily_batch_can_scale_to_80_120_and_200(self):
        date_key = self.now.date().isoformat()
        products = [
            dict(
                self.product,
                id=f"shopee-{index}",
                name=f"Produto de teste {index}",
                image=f"https://images.example.com/product-{index}.jpg",
                sales=5000 - index,
            )
            for index in range(205)
        ]
        state = {"items": [], "usedProductIds": [], "dailyPinLimit": 80}
        state = publisher.populate_pinterest_daily_batch(products, state, date_key)
        self.assertEqual(len([x for x in state["items"] if x["date"] == date_key]), 80)
        state["dailyPinLimit"] = 120
        state = publisher.populate_pinterest_daily_batch(products, state, date_key)
        self.assertEqual(len([x for x in state["items"] if x["date"] == date_key]), 120)
        state["dailyPinLimit"] = 200
        state = publisher.populate_pinterest_daily_batch(products, state, date_key)
        daily = [x for x in state["items"] if x["date"] == date_key]
        self.assertEqual(len(daily), 200)
        self.assertEqual(len({x["productId"] for x in daily}), 200)

    def test_pinterest_batch_trims_existing_200_to_40_but_preserves_used_ids(self):
        date_key = self.now.date().isoformat()
        products = [
            dict(
                self.product,
                id=f"shopee-{index}",
                name=f"Produto de teste {index}",
                image=f"https://images.example.com/product-{index}.jpg",
                sales=5000 - index,
            )
            for index in range(205)
        ]
        existing = [
            dict(
                publisher.pinterest_item_from_product(products[index], date_key, products[index]["image"]),
                productId=products[index]["id"],
            )
            for index in range(200)
        ]
        state = publisher.populate_pinterest_daily_batch(
            products,
            {"items": existing, "usedProductIds": [item["id"] for item in products[:200]]},
            date_key,
        )
        daily = [item for item in state["items"] if item["date"] == date_key]
        self.assertEqual(len(daily), 40)
        self.assertEqual(len({item["productId"] for item in daily}), 40)
        self.assertEqual(len(state["usedProductIds"]), 200)
        self.assertEqual(state["dailyPinCount"], 40)

    def test_pinterest_daily_batch_rejects_unsupported_ramp_limit(self):
        with self.assertRaisesRegex(ValueError, "Limite diário do Pinterest inválido"):
            publisher.populate_pinterest_daily_batch(
                [self.product],
                {"items": [], "usedProductIds": [], "dailyPinLimit": 60},
                self.now.date().isoformat(),
            )

    def test_instagram_asset_checks_are_independent_from_pinterest_rss(self):
        manifest = {
            "imageUrl": "https://vitrinecerteira.com.br/social-content/generated/feed.jpg",
            "storyImageUrl": "https://vitrinecerteira.com.br/social-content/generated/story.jpg",
            "pinterestRssUrl": "https://vitrinecerteira.com.br/pinterest-rss.xml",
            "dailyOfferPage": "https://vitrinecerteira.com.br/vitrine/",
        }
        self.assertEqual(
            publisher.public_asset_urls(manifest, mode="instagram"),
            [manifest["imageUrl"], manifest["storyImageUrl"], manifest["dailyOfferPage"]],
        )
        self.assertEqual(
            publisher.public_asset_urls(manifest, mode="pinterest"),
            [manifest["pinterestRssUrl"]],
        )

    def test_instagram_asset_check_does_not_require_pinterest_rss_url(self):
        manifest = {
            "imageUrl": "https://vitrinecerteira.com.br/social-content/generated/feed.jpg",
            "storyImageUrl": "https://vitrinecerteira.com.br/social-content/generated/story.jpg",
            "dailyOfferPage": "https://vitrinecerteira.com.br/vitrine/",
        }
        self.assertEqual(
            publisher.public_asset_urls(manifest, mode="instagram"),
            [manifest["imageUrl"], manifest["storyImageUrl"], manifest["dailyOfferPage"]],
        )
        with self.assertRaisesRegex(ValueError, "URLs públicas HTTPS"):
            publisher.public_asset_urls(manifest, mode="pinterest")

    def test_instagram_feed_pending_states_block_retries_without_meta_calls(self):
        date_key = self.now.date().isoformat()
        manifest = {
            "date": date_key,
            "slot": "morning",
            "productId": self.product["id"],
            "imageUrl": "https://vitrinecerteira.com.br/social-content/generated/feed.jpg",
            "caption": "Oferta selecionada. Aviso de afiliado: podemos receber comissão.",
        }

        for status in ("publishing", "container_created", "review_required"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmp:
                state_path = Path(tmp) / "social-state.json"
                manifest_path = Path(tmp) / "manifest.json"
                state = {
                    "published": [{
                        "date": date_key,
                        "slot": "morning",
                        "productId": self.product["id"],
                        "channels": {
                            "instagram": {
                                "status": status,
                                "containerId": "existing-container",
                            }
                        },
                    }],
                    "lastRun": None,
                }
                with mock.patch.object(publisher, "STATE_PATH", state_path):
                    publisher.save_state(state)
                    publisher.save_json(manifest_path, manifest)
                    with mock.patch.dict("os.environ", {
                        "META_IG_ACCESS_TOKEN": "test-token",
                        "META_IG_USER_ID": "17841400090948840",
                    }):
                        with mock.patch.object(publisher, "verify_instagram_asset") as verify:
                            with mock.patch.object(publisher, "graph_api_request") as graph_request:
                                self.assertEqual(publisher.publish_instagram(manifest_path), 0)
                                verify.assert_not_called()
                                graph_request.assert_not_called()

    def test_meta_graph_api_version_is_explicit(self):
        self.assertEqual(publisher.META_GRAPH_VERSION, "v27.0")
        self.assertTrue(publisher.META_GRAPH_BASE.startswith("https://graph.facebook.com/"))

    def test_story_is_reserved_for_the_afternoon_slot(self):
        manifest = {
            "slot": "morning",
            "productId": self.product["id"],
            "storyImageUrl": "https://vitrinecerteira.com.br/social-content/generated/story.jpg",
        }
        with mock.patch.object(publisher, "load_json", return_value=manifest):
            with mock.patch.dict("os.environ", {
                "META_IG_ACCESS_TOKEN": "test-token",
                "META_IG_USER_ID": "17841400090948840",
            }):
                with mock.patch.object(publisher, "graph_api_request") as graph_request:
                    result = publisher.publish_instagram_story(Path("unused-manifest.json"))
        self.assertEqual(result, 0)
        graph_request.assert_not_called()

    def test_story_publishes_once_and_records_meta_confirmation(self):
        date_key = self.now.date().isoformat()
        state = {
            "published": [{
                "date": date_key,
                "slot": "afternoon",
                "productId": self.product["id"],
                "channels": {},
            }],
            "lastRun": None,
        }
        manifest = {
            "date": date_key,
            "slot": "afternoon",
            "productId": self.product["id"],
            "storyImageUrl": "https://vitrinecerteira.com.br/social-content/generated/story.jpg",
        }
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "social-state.json"
            manifest_path = Path(tmp) / "manifest.json"
            with mock.patch.object(publisher, "STATE_PATH", state_path):
                publisher.save_state(state)
                publisher.save_json(manifest_path, manifest)
                with mock.patch.dict("os.environ", {
                    "META_IG_ACCESS_TOKEN": "test-token",
                    "META_IG_USER_ID": "17841400090948840",
                }):
                    with mock.patch.object(publisher, "verify_instagram_asset") as verify:
                        with mock.patch.object(
                            publisher,
                            "graph_api_request",
                            side_effect=[{"id": "story-container-1"}, {"id": "story-media-1"}],
                        ) as graph_request:
                            with mock.patch.object(publisher, "wait_for_container") as wait:
                                result = publisher.publish_instagram_story(manifest_path)
                                self.assertEqual(result, 0)
                                verify.assert_called_once_with("17841400090948840", "test-token")
                                wait.assert_called_once_with("story-container-1", "test-token")
                                graph_request.assert_any_call(
                                    "POST",
                                    "17841400090948840/media",
                                    "test-token",
                                    {
                                        "media_type": "STORIES",
                                        "image_url": manifest["storyImageUrl"],
                                    },
                                )
                                graph_request.assert_any_call(
                                    "POST",
                                    "17841400090948840/media_publish",
                                    "test-token",
                                    {"creation_id": "story-container-1"},
                                )
                                self.assertEqual(graph_request.call_count, 2)

                                saved = publisher.load_state()
                                story = saved["published"][0]["channels"]["instagramStory"]
                                self.assertEqual(story["status"], "published")
                                self.assertEqual(story["mediaId"], "story-media-1")

                                # A retry after confirmation must never publish the same Story again.
                                result = publisher.publish_instagram_story(manifest_path)
                                self.assertEqual(result, 0)
                                self.assertEqual(graph_request.call_count, 2)

    def test_unified_login_verifies_assigned_instagram_asset(self):
        with mock.patch.object(
            publisher,
            "graph_api_request",
            side_effect=[
                {"data": [{"id": "17841400090948840", "permitted_roles": ["MANAGE"]}]},
                {"id": "17841400090948840", "username": "juliopastoreoficial"},
            ],
        ) as request:
            account = publisher.verify_instagram_asset("17841400090948840", "fake-test-token")
        self.assertEqual(account["username"], "juliopastoreoficial")
        self.assertEqual(request.call_count, 2)
        request.assert_any_call("GET", "me/assigned_instagram_accounts", "fake-test-token", {})
        request.assert_any_call(
            "GET",
            "17841400090948840",
            "fake-test-token",
            {"fields": "id,username"},
        )

    def test_unified_login_blocks_wrong_instagram_asset(self):
        response = {
            "data": [{
                "id": "111",
                "permitted_roles": ["MANAGE"],
            }]
        }
        with mock.patch.object(publisher, "graph_api_request", return_value=response) as request:
            with self.assertRaisesRegex(RuntimeError, "não aparece entre os ativos"):
                publisher.verify_instagram_asset("17841400090948840", "fake-test-token")
        request.assert_called_once_with("GET", "me/assigned_instagram_accounts", "fake-test-token", {})

    def test_unified_login_blocks_wrong_username(self):
        response = {
            "data": [{
                "id": "17841400090948840",
                "permitted_roles": ["MANAGE"],
            }]
        }
        with mock.patch.object(
            publisher,
            "graph_api_request",
            side_effect=[
                response,
                {"id": "17841400090948840", "username": "anotheraccount"},
            ],
        ):
            with self.assertRaisesRegex(RuntimeError, "fluxo espera"):
                publisher.verify_instagram_asset("17841400090948840", "fake-test-token")


if __name__ == "__main__":
    unittest.main()
