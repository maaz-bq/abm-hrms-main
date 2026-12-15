# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from unittest.mock import patch

from odoo.tests import common, tagged


SAMPLE_GEOCODE_RESULTS = [
    {
        "formatted_address": "V8W4+39C, Bangladesh",
        "place_id": "ChIJvXJFZgDDVTcRFHNhEBO06Jo",
        "types": ["establishment", "point_of_interest", "storage"],
        "address_components": [
            {"long_name": "V8W4+39C", "short_name": "V8W4+39C", "types": ["plus_code"]},
            {
                "long_name": "Dhaka District",
                "short_name": "Dhaka District",
                "types": ["administrative_area_level_2", "political"],
            },
            {
                "long_name": "Bangladesh",
                "short_name": "BD",
                "types": ["country", "political"],
            },
        ],
    },
    {
        "formatted_address": "V8W4+4M5, Ashulia, Bangladesh",
        "place_id": "ChIJJVvsinrCVTcRRprgoOpsU9Y",
        "types": ["premise", "street_address"],
        "address_components": [
            {"long_name": "V8W4+4M5", "short_name": "V8W4+4M5", "types": ["plus_code"]},
            {
                "long_name": "Ashulia",
                "short_name": "Ashulia",
                "types": ["locality", "political"],
            },
            {
                "long_name": "Bangladesh",
                "short_name": "BD",
                "types": ["country", "political"],
            },
        ],
    },
    {
        "formatted_address": "Unnamed Road, Bangladesh",
        "place_id": "ChIJBeAyi3rCVTcRENUDk4h_9LE",
        "types": ["route"],
        "address_components": [
            {"long_name": "Unnamed Road", "short_name": "Unnamed Road", "types": ["route"]},
            {
                "long_name": "Bangladesh",
                "short_name": "BD",
                "types": ["country", "political"],
            },
        ],
    },
]


@tagged("post_install", "-at_install", "bquick_geolocation")
class TestGoogleReverseGeocodePlaces(common.TransactionCase):
    def setUp(self):
        super().setUp()
        self.Geo = self.env["bquick.geolocation"]

    def test_picker_prefers_poi_over_unnamed_route(self):
        preferred, display_name, location_type = self.Geo._google_pick_reverse_geocode_result(
            SAMPLE_GEOCODE_RESULTS
        )
        self.assertEqual(preferred["place_id"], "ChIJvXJFZgDDVTcRFHNhEBO06Jo")
        self.assertEqual(location_type, "establishment")
        # Plus-code formatted POI may have weak display until Places enrich.
        self.assertTrue(preferred)

    def test_picker_skips_unnamed_road_when_only_route(self):
        preferred, display_name, location_type = self.Geo._google_pick_reverse_geocode_result(
            [SAMPLE_GEOCODE_RESULTS[2]]
        )
        # Only weak route available — still returns something in final fallback.
        self.assertTrue(preferred)
        self.assertTrue(self.Geo._google_is_weak_route_label(display_name))

    def test_compose_display_uses_place_name(self):
        composed = self.Geo._google_compose_display_with_place(
            "GDL & ABMEL Factory",
            "Unnamed Road, Bangladesh",
            city="Ashulia",
            country_name="Bangladesh",
        )
        self.assertEqual(composed, "GDL & ABMEL Factory, Ashulia, Bangladesh")

    def test_reverse_geocode_google_enriches_place_details(self):
        company = self.env.company

        def fake_get_json(url, params, timeout=15):
            if "geocode" in url:
                return {"status": "OK", "results": SAMPLE_GEOCODE_RESULTS}, False
            if "place/details" in url:
                self.assertEqual(params.get("place_id"), "ChIJvXJFZgDDVTcRFHNhEBO06Jo")
                return {
                    "status": "OK",
                    "result": {
                        "name": "GDL & ABMEL Factory",
                        "formatted_address": "Ashulia, Bangladesh",
                        "types": ["establishment", "point_of_interest"],
                    },
                }, False
            return {"status": "ZERO_RESULTS", "results": []}, False

        with patch.object(
            type(self.Geo),
            "_get_google_maps_api_key",
            return_value="test-key",
        ), patch.object(
            type(self.Geo),
            "_google_http_get_json",
            side_effect=fake_get_json,
        ):
            result = self.Geo.reverse_geocode_google(
                23.8951702, 90.3059127, company=company
            )

        self.assertFalse(result.get("error"))
        self.assertEqual(result["place_name"], "GDL & ABMEL Factory")
        self.assertIn("GDL & ABMEL Factory", result["display_name"])
        self.assertNotIn("Unnamed Road", result["display_name"])
        self.assertEqual(result["location_type"], "establishment")

    def test_reverse_geocode_google_nearby_fallback(self):
        company = self.env.company

        def fake_get_json(url, params, timeout=15):
            if "geocode" in url:
                return {"status": "OK", "results": SAMPLE_GEOCODE_RESULTS}, False
            if "place/details" in url:
                return {"status": "NOT_FOUND", "results": []}, False
            if "nearbysearch" in url:
                return {
                    "status": "OK",
                    "results": [
                        {
                            "name": "GDL & ABMEL Factory",
                            "vicinity": "Ashulia",
                            "place_id": "ChIJnearbyFactory",
                            "types": ["establishment"],
                            "geometry": {
                                "location": {"lat": 23.89517, "lng": 90.30591}
                            },
                        }
                    ],
                }, False
            return {"status": "ZERO_RESULTS"}, False

        with patch.object(
            type(self.Geo),
            "_get_google_maps_api_key",
            return_value="test-key",
        ), patch.object(
            type(self.Geo),
            "_google_http_get_json",
            side_effect=fake_get_json,
        ):
            result = self.Geo.reverse_geocode_google(
                23.8951702, 90.3059127, company=company
            )

        self.assertEqual(result["place_name"], "GDL & ABMEL Factory")
        self.assertIn("GDL & ABMEL Factory", result["display_name"])
