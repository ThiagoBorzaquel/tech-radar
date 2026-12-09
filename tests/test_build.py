import tempfile
import unittest
from pathlib import Path

from scripts import build


class StaticBuildTests(unittest.TestCase):
    def test_build_writes_crawlable_routes_and_sitemap(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory) / "site"
            build.build(output, data_version="test-1", base_path="/tech-radar")
            page = (output / "cripto" / "index.html").read_text(encoding="utf-8")
            sitemap = (output / "sitemap.xml").read_text(encoding="utf-8")
            manifest = (output / "manifest.webmanifest").read_text(encoding="utf-8")
            worker = (output / "sw.js").read_text(encoding="utf-8")
            self.assertIn('<h1>Criptomoedas</h1>', page)
            self.assertIn("https://tech-radar-coral.vercel.app/cripto/", page)
            self.assertIn("data/data-test-1.json", page)
            self.assertIn("https://tech-radar-coral.vercel.app/servicos/", sitemap)
            self.assertIn("/tech-radar/", manifest)
            self.assertIn('CACHE_NAME = "tech-radar-v2"', worker)


if __name__ == "__main__":
    unittest.main()
