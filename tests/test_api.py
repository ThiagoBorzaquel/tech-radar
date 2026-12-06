import unittest
from datetime import datetime, timezone

from api.data import merge_failed_sections
from api.health import health_payload


class ApiReliabilityTests(unittest.TestCase):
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
