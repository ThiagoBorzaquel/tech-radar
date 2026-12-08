import unittest
from unittest.mock import MagicMock, patch


from scripts import update


class RequestTests(unittest.TestCase):
    def test_get_uses_short_timeout(self):
        response = MagicMock()
        response.read.return_value = b"ok"
        with patch.object(update.urllib.request, "urlopen", return_value=response) as urlopen:
            self.assertEqual(update.get("https://example.com"), b"ok")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], update.REQUEST_TIMEOUT_SECONDS)
        self.assertEqual(update.REQUEST_TIMEOUT_SECONDS, 8)


class FeedParserTests(unittest.TestCase):
    def test_parses_rss_and_tags_items(self):
        content = b"""<rss version="2.0"><channel><item>
          <title>New AI model announced - Example</title>
          <link>https://example.com/story</link>
          <pubDate>Sat, 05 Dec 2026 12:00:00 GMT</pubDate>
          <source>Example</source>
        </item></channel></rss>"""
        entries = update.parse_feed(content, ("https://example.com/rss", "Example", "dev", "en"))
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "New AI model announced")
        self.assertEqual(entries[0]["url"], "https://example.com/story")
        self.assertIn("ia", entries[0]["tags"])
        self.assertIn("global", entries[0]["tags"])

    def test_stooq_quote_uses_daily_close_history(self):
        response = b"Symbol,Date,Open,High,Low,Close,Volume\nAAPL.US,2026-12-04,10,12,9,10,100\nAAPL.US,2026-12-05,10,12,9,11,120\n"
        with patch.object(update, "get", return_value=response):
            quote = update.stooq_quote(("AAPL", "Apple", "Big Tech"))
        self.assertEqual(quote["price"], 11)
        self.assertAlmostEqual(quote["pct"], 10)
        self.assertEqual(quote["source"], "Stooq")

    def test_parses_atom_alternate_link(self):
        content = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
          <title>New release</title>
          <link rel="alternate" href="https://example.com/release"/>
          <updated>2026-12-05T12:00:00Z</updated>
        </entry></feed>"""
        entries = update.parse_feed(content, ("https://example.com/atom", "Example", "dev", "pt"))
        self.assertEqual(entries[0]["url"], "https://example.com/release")
        self.assertIn("brasil", entries[0]["tags"])

    def test_failed_feed_is_reported_without_discarding_other_sections(self):
        with patch.object(update, "get", side_effect=OSError("feed down")):
            entries, healthy = update.fetch_feed(("https://example.com/rss", "Example", "ia", "en"))
        self.assertEqual(entries, [])
        self.assertFalse(healthy)


class CollectionTests(unittest.TestCase):
    def test_submits_each_quote_to_quote_function(self):
        first = update.Q[0]
        with patch.object(update, "Q", [first]), \
                patch.object(update, "FEEDS", []), \
                patch.object(update, "quote", return_value=None) as quote, \
                patch.object(update, "crypto", return_value={}), \
                patch.object(update, "security", return_value={}), \
                patch.object(update, "ai", return_value={}), \
                patch.object(update, "dev", return_value={}), \
                patch.object(update, "space", return_value=[]), \
                patch.object(update, "space_conditions", return_value={}), \
                patch.object(update, "games", return_value={}), \
                patch.object(update, "services", return_value={}), \
                patch.object(update, "defi", return_value={}):
            update.collect_data()
        quote.assert_called_once_with(first)


class DataValidationTests(unittest.TestCase):
    def test_rejects_snapshot_when_all_sources_are_down(self):
        data = {"quotes": [], "news": [], "sourceStatus": {"RSS": {"status": "down"}}}
        with self.assertRaises(ValueError):
            update.validate_data(data)

    def test_accepts_partial_snapshot_when_any_source_is_healthy(self):
        data = {"quotes": [], "news": [], "sourceStatus": {"RSS": {"status": "partial"}}}
        self.assertIs(update.validate_data(data), data)

class NewSourceTests(unittest.TestCase):
    def test_security_orders_kev_by_epss_and_includes_nvd_cvss(self):
        vulnerabilities = [
            {"cveID": "CVE-2026-0001", "vendorProject": "A", "product": "A", "vulnerabilityName": "A",
             "dateAdded": "2026-12-01", "knownRansomwareCampaignUse": "Unknown"},
            {"cveID": "CVE-2026-0002", "vendorProject": "B", "product": "B", "vulnerabilityName": "B",
             "dateAdded": "2026-12-02", "knownRansomwareCampaignUse": "Unknown"},
        ]
        def fake_json(url):
            if "known_exploited" in url:
                return {"count": 2, "vulnerabilities": vulnerabilities}
            if "first.org" in url:
                return {"data": [
                    {"cve": "CVE-2026-0001", "epss": "0.20"},
                    {"cve": "CVE-2026-0002", "epss": "0.90"},
                ]}
            if "nist.gov" in url:
                return {"vulnerabilities": [
                    {"cve": {"id": "CVE-2026-0001", "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 7.5, "baseSeverity": "HIGH"}}]}}},
                    {"cve": {"id": "CVE-2026-0002", "metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 9.8, "baseSeverity": "CRITICAL"}}]}}},
                ]}
            if "haveibeenpwned" in url or "ransomware.live" in url:
                return []
            self.fail(f"Unexpected data source: {url}")

        with patch.object(update, "J", side_effect=fake_json):
            result = update.security()
        self.assertEqual(result["kev"][0]["cve"], "CVE-2026-0002")
        self.assertEqual(result["kev"][0]["cvss"]["score"], 9.8)
        self.assertEqual(result["epss_available"], 2)

    def test_space_conditions_parses_noaa_rows_and_iss_position(self):
        def fake_json(url):
            if "planetary-k-index" in url:
                return [{"time_tag": "2026-12-06T09:00:00", "Kp": 3.0}]
            if "wheretheiss" in url:
                return {"latitude": 10.1, "longitude": -20.2, "altitude": 420, "velocity": 27000}
            self.fail(f"Unexpected data source: {url}")

        with patch.object(update, "J", side_effect=fake_json):
            result = update.space_conditions()
        self.assertEqual(result["kp"], 3.0)
        self.assertEqual(result["iss"]["lat"], 10.1)
        self.assertTrue(result["noaa_ok"])
        self.assertTrue(result["iss_ok"])


if __name__ == "__main__":
    unittest.main()
