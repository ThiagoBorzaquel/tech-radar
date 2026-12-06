from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
from threading import Lock
import time

from scripts.update import collect_data

CACHE_TTL_SECONDS = 600
DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "data.json"
_cache = None
_cache_at = 0
_cache_lock = Lock()

SECTION_SOURCES = {
    "quotes": ("Yahoo Finance", "Stooq"),
    "security": ("CISA KEV",),
    "space": ("Launch Library 2",),
    "news": ("Feeds RSS/Atom",),
    "services": ("OpenAI Status", "GitHub Status", "Cloudflare Status", "AWS Status"),
    "defi": ("DefiLlama", "DefiLlama Stablecoins", "DefiLlama Hacks"),
}


def valid_data(data):
    return isinstance(data, dict) and isinstance(data.get("quotes"), list) and isinstance(data.get("news"), list)


def load_disk_snapshot():
    try:
        with DATA_FILE.open(encoding="utf-8") as snapshot:
            data = json.load(snapshot)
        return data if valid_data(data) else None
    except (OSError, ValueError) as exc:
        print("Não foi possível ler o snapshot local:", exc)
        return None


def merge_failed_sections(data, previous):
    if not previous:
        return data

    statuses = data.get("sourceStatus") or {}
    stale_sections = []
    for section, sources in SECTION_SOURCES.items():
        if sources and all((statuses.get(source) or {}).get("status") == "down" for source in sources):
            data[section] = previous.get(section, data.get(section))
            stale_sections.append(section)

    failed_quotes = (statuses.get("Stooq") or {}).get("failures", [])
    if failed_quotes:
        current_symbols = {quote.get("sym") for quote in data.get("quotes", [])}
        old_quotes = {
            quote.get("sym"): quote for quote in previous.get("quotes", [])
            if quote.get("sym") in failed_quotes and quote.get("sym") not in current_symbols
        }
        if old_quotes:
            data["quotes"].extend(old_quotes.values())
            stale_sections.append("quotes")

    failed_feeds = (statuses.get("Feeds RSS/Atom") or {}).get("failures", [])
    if failed_feeds:
        current_urls = {item.get("url") for item in data.get("news", [])}
        old_items = [
            item for item in previous.get("news", [])
            if (item.get("feed") or item.get("source")) in failed_feeds and item.get("url") not in current_urls
        ]
        if old_items:
            data["news"].extend(old_items)
            data["news"].sort(key=lambda item: item.get("ts", ""), reverse=True)
            data["news"] = data["news"][:250]
            stale_sections.append("news")

    crypto = data.get("crypto") or {}
    previous_crypto = previous.get("crypto") or {}
    for source, keys in (
        ("CoinGecko", ("coins", "global", "trending", "brl")),
        ("alternative.me", ("fng",)),
        ("mempool.space", ("chain",)),
    ):
        if (statuses.get(source) or {}).get("status") == "down":
            for key in keys:
                if key in previous_crypto:
                    crypto[key] = previous_crypto[key]
            if any(key in previous_crypto for key in keys):
                stale_sections.append("crypto")
    data["crypto"] = crypto

    security = data.get("security") or {}
    previous_security = previous.get("security") or {}
    if (statuses.get("Have I Been Pwned") or {}).get("status") == "down":
        security["breaches"] = previous_security.get("breaches", security.get("breaches", []))
        stale_sections.append("security")
    if (statuses.get("ransomware.live") or {}).get("status") == "down":
        security["ransomware"] = previous_security.get("ransomware", security.get("ransomware", []))
        stale_sections.append("security")
    for source, field in (("FIRST EPSS", "epss"), ("NVD CVSS", "cvss")):
        if (statuses.get(source) or {}).get("status") == "down":
            old_vulnerabilities = {x.get("cve"): x for x in previous_security.get("kev", [])}
            for vulnerability in security.get("kev", []):
                old = old_vulnerabilities.get(vulnerability.get("cve"))
                if old and old.get(field) is not None:
                    vulnerability[field] = old[field]
                    stale_sections.append("security")
    data["security"] = security

    ai = data.get("ai") or {}
    previous_ai = previous.get("ai") or {}
    for source, key in (("Hugging Face", "models"), ("arXiv", "papers")):
        if (statuses.get(source) or {}).get("status") == "down" and key in previous_ai:
            ai[key] = previous_ai[key]
            stale_sections.append("ai")
    data["ai"] = ai

    dev = data.get("dev") or {}
    previous_dev = previous.get("dev") or {}
    for source, keys in (("Hacker News", ("hn",)), ("GitHub API", ("gh", "gh_ai"))):
        if (statuses.get(source) or {}).get("status") == "down":
            for key in keys:
                if key in previous_dev:
                    dev[key] = previous_dev[key]
                    stale_sections.append("dev")
    data["dev"] = dev

    space_conditions = data.get("spaceConditions") or {}
    previous_space_conditions = previous.get("spaceConditions") or {}
    for source, keys in (("NOAA SWPC", ("kp", "kp_time")), ("ISS Position", ("iss",))):
        if (statuses.get(source) or {}).get("status") == "down":
            for key in keys:
                if key in previous_space_conditions:
                    space_conditions[key] = previous_space_conditions[key]
                    stale_sections.append("space")
    data["spaceConditions"] = space_conditions

    for source, key in (("Steam", "sellers"), ("Steam", "specials"), ("Steam", "soon"),
                        ("SteamSpy", "top"), ("Epic Games", "epic_now"), ("Epic Games", "epic_next")):
        if (statuses.get(source) or {}).get("status") == "down" and key in (previous.get("games") or {}):
            data.setdefault("games", {})[key] = previous["games"][key]
            stale_sections.append("games")

    for source, key in (("OpenAI Status", "OpenAI"), ("GitHub Status", "GitHub"),
                        ("Cloudflare Status", "Cloudflare"), ("AWS Status", "AWS")):
        if (statuses.get(source) or {}).get("status") == "down":
            old_items = (previous.get("services") or {}).get("items") or []
            old_item = next((item for item in old_items if item.get("name") == key), None)
            if old_item:
                items = data.setdefault("services", {}).setdefault("items", [])
                data["services"]["items"] = [old_item if item.get("name") == key else item for item in items]
                stale_sections.append("services")

    for source, keys in (("DefiLlama", ("protocols", "tvl")),
                         ("DefiLlama Stablecoins", ("stablecoins", "stablecoin_total")),
                         ("DefiLlama Hacks", ("hacks",))):
        if (statuses.get(source) or {}).get("status") == "down":
            for key in keys:
                if key in (previous.get("defi") or {}):
                    data.setdefault("defi", {})[key] = previous["defi"][key]
                    stale_sections.append("defi")

    data["staleSections"] = sorted(set(stale_sections))
    data["stale"] = bool(stale_sections)
    return data


def collect_cached():
    global _cache, _cache_at
    with _cache_lock:
        if _cache is not None and time.monotonic() - _cache_at < CACHE_TTL_SECONDS:
            return _cache

        previous = _cache or load_disk_snapshot()
        try:
            data = collect_data()
            if not valid_data(data):
                raise ValueError("Formato de dados inválido")
            data = merge_failed_sections(data, previous)
            if any((value or {}).get("status") != "down" for value in (data.get("sourceStatus") or {}).values()):
                _cache = data
                _cache_at = time.monotonic()
            elif previous:
                failed_sources = data.get("sourceStatus") or {}
                data = previous.copy()
                data["sourceStatus"] = failed_sources
                data["stale"] = True
                data["staleSections"] = ["all"]
            return data
        except Exception as exc:
            print("Falha ao coletar dados para o Vercel:", exc)
            if previous:
                stale = previous.copy()
                stale["stale"] = True
                stale["staleSections"] = ["all"]
                return stale
            raise


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            data = collect_cached()
            body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=0, s-maxage=600, stale-while-revalidate=60")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            print("Sem dados de coleta disponíveis:", exc)
            body = json.dumps({"error": "Não foi possível atualizar os dados"}).encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
