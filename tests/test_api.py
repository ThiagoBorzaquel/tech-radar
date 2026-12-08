import unittest
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import Mock, patch

import api.data as api_data
import api.health as api_health
from api.data import merge_failed_sections
from api.health import health_payload


class ApiReliabilityTests(unittest.TestCase):
    def test_data_endpoint_disables_http_caching(self):
        response_handler = api_data.handler.__new__(api_data.handler)
        response_handler.send_response = Mock()
        response_handler.send_header = Mock()
        response_handler.end_headers = Mock()
        response_handler.wfile = BytesIO()
        data = {"updated": "now", "quotes": [], "news": [], "sourceStatus": {}}

        with patch.object(api_data, "collect_cached", return_value=data) as collect_cached:
            response_handler.do_GET()

        response_handler.send_header.assert_any_call("Cache-Control", "no-store")
        collect_cached.assert_called_once_with(force=True)

    def test_force_refreshes_snapshot_even_when_cache_is_fresh(self):
        cached = {
            "updated": "old",
            "quotes": [],
            "news": [],
            "sourceStatus": {"Feed": {"status": "ok"}},
        }
        fresh = {
            "updated": "new",
            "quotes": [],
            "news": [],
            "sourceStatus": {"Feed": {"status": "ok"}},
        }
        with patch.multiple(api_data, _cache=cached, _cache_at=199.0), \
                patch.object(api_data.time, "monotonic", return_value=200.0), \
                patch.object(api_data, "collect_data", return_value=fresh) as collect_data:
            result = api_data.collect_cached(force=True)

        self.assertEqual(result["updated"], "new")
        collect_data.assert_called_once_with()

    def test_health_endpoint_disables_http_caching(self):
        response_handler = api_health.handler.__new__(api_health.handler)
        response_handler.send_response = Mock()
        response_handler.send_header = Mock()
        response_handler.end_headers = Mock()
        response_handler.wfile = BytesIO()
        data = {
            "updated": datetime.now(timezone.utc).isoformat(),
            "sourceStatus": {"Feed": {"status": "ok"}},
        }

        with patch.object(api_health, "collect_cached", return_value=data):
            response_handler.do_GET()

        response_handler.send_header.assert_any_call("Cache-Control", "no-store")

    def test_refreshes_snapshot_after_two_minutes(self):
        cached = {
            "updated": "old",
            "quotes": [],
            "news": [],
            "sourceStatus": {"Feed": {"status": "ok"}},
        }
        fresh = {
            "updated": "new",
            "quotes": [],
            "news": [],
            "sourceStatus": {"Feed": {"status": "ok"}},
        }
        with patch.multiple(api_data, _cache=cached, _cache_at=79.0), \
                patch.object(api_data.time, "monotonic", return_value=200.0), \
                patch.object(api_data, "collect_data", return_value=fresh) as collect_data:
            result = api_data.collect_cached()

        self.assertEqual(result["updated"], "new")
        collect_data.assert_called_once_with()

    def test_retains_last_good_news_when_all_feeds_fail(self):
        previous = {"quotes": [], "news": [{"title": "Good snapshot"}], "sourceStatus": {}}
        current = {
            "quotes": [],
            "news": [],
            "sourceStatus": {"Feeds RSS/Atom": {"status": "down"}},
        }
        merged = merge_failed_sections(current, previous)
        self.assertEqual(merged["news"], previous["news"])
        self.assertIn("news", merged["staleSections"])

    def test_partial_feed_failure_merges_only_missing_last_good_items(self):
        previous = {
            "quotes": [],
            "news": [
                {"url": "https://example.com/old", "feed": "Broken feed", "ts": "2026-12-01"},
                {"url": "https://example.com/other", "feed": "Healthy feed", "ts": "2026-12-02"},
            ],
            "sourceStatus": {},
        }
        current = {
            "quotes": [],
            "news": [{"url": "https://example.com/new", "feed": "Healthy feed", "ts": "2026-12-06"}],
            "sourceStatus": {"Feeds RSS/Atom": {"status": "partial", "failures": ["Broken feed"]}},
        }
        merged = merge_failed_sections(current, previous)
        self.assertEqual({item["url"] for item in merged["news"]}, {
            "https://example.com/old", "https://example.com/new"
        })
        self.assertIn("news", merged["staleSections"])

    def test_health_is_degraded_when_snapshot_is_stale(self):
        old = datetime(2000, 1, 1, tzinfo=timezone.utc).isoformat()
        payload, healthy = health_payload({
            "updated": old,
            "sourceStatus": {"RSS": {"status": "ok"}},
        })
        self.assertFalse(healthy)
        self.assertEqual(payload["status"], "degraded")


if __name__ == "__main__":
    unittest.main()
