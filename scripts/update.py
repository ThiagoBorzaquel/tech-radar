#!/usr/bin/env python3
"""Tech Radar: coleta só fontes públicas e grava data/data.json.
Mercado: Yahoo Finance (gráfico público) | Cripto: CoinGecko, alternative.me (Fear & Greed), mempool.space
Segurança: CISA KEV, Have I Been Pwned (lista pública de vazamentos) | IA: Hugging Face, arXiv
Dev: Hacker News, GitHub | Espaço: Launch Library 2 | Notícias: RSS/Atom públicos e Google News."""
import json, re, os, email.utils, datetime as dt, urllib.request, urllib.parse as up, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
UTC = dt.timezone.utc
UA = {"User-Agent": "Mozilla/5.0 (compatible; TechRadar/1.0)"}
def get(u):
    h = dict(UA)
    if "api.github.com" in u and os.environ.get("GITHUB_TOKEN"): h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=25).read()
J = lambda u: json.loads(get(u))
def safe(f, d=None):
    try: return f()
    except Exception as e: print("erro:", getattr(f, "__name__", "?"), e); return d

# ---------- Mercado ----------
Q = [("^IXIC","Nasdaq Composite","Índices"),("^NDX","Nasdaq 100","Índices"),("^SOX","Semicondutores (SOX)","Índices"),("^GSPC","S&P 500","Índices"),
 ("AAPL","Apple","Big Tech"),("MSFT","Microsoft","Big Tech"),("GOOGL","Alphabet","Big Tech"),("AMZN","Amazon","Big Tech"),("META","Meta","Big Tech"),("TSLA","Tesla","Big Tech"),("NFLX","Netflix","Big Tech"),
 ("NVDA","Nvidia","Chips e IA"),("AVGO","Broadcom","Chips e IA"),("AMD","AMD","Chips e IA"),("TSM","TSMC","Chips e IA"),("ASML","ASML","Chips e IA"),("INTC","Intel","Chips e IA"),("ORCL","Oracle","Chips e IA"),("PLTR","Palantir","Chips e IA"),
 ("QQQ","ETF Nasdaq 100 (QQQ)","ETFs temáticos"),("SMH","ETF Semicondutores (SMH)","ETFs temáticos"),("BOTZ","ETF Robótica e IA (BOTZ)","ETFs temáticos"),("CIBR","ETF Cibersegurança (CIBR)","ETFs temáticos"),("ARKK","ARK Innovation (ARKK)","ETFs temáticos"),
 ("COIN","Coinbase","Cripto na bolsa"),("MSTR","Strategy (MSTR)","Cripto na bolsa"),("IBIT","ETF Bitcoin (IBIT)","Cripto na bolsa"),
 ("NTDOY","Nintendo","Games e entretenimento"),("SONY","Sony","Games e entretenimento"),("EA","Electronic Arts","Games e entretenimento"),("TTWO","Take-Two","Games e entretenimento"),("RBLX","Roblox","Games e entretenimento"),("U","Unity","Games e entretenimento"),
 ("NU","Nubank","Brasil e LatAm"),("MELI","Mercado Livre","Brasil e LatAm"),("STNE","StoneCo","Brasil e LatAm"),("PAGS","PagSeguro","Brasil e LatAm"),("TOTS3.SA","Totvs","Brasil e LatAm")]
def quote(q):
    s, n, g = q
    try:
        r = J("https://query1.finance.yahoo.com/v8/finance/chart/" + up.quote(s) + "?range=1d&interval=15m")["chart"]["result"][0]
        m = r["meta"]; p = m["regularMarketPrice"]; pv = m.get("chartPreviousClose") or m.get("previousClose")
        cl = [round(c, 4) for c in r["indicators"]["quote"][0]["close"] if c is not None]
        return dict(sym=s, name=n, group=g, price=p, pct=(p / pv - 1) * 100 if pv else None, spark=cl[-40:])
    except Exception as e: print("erro", s, e)

# ---------- Cripto ----------
def crypto():
    cg = "https://api.coingecko.com/api/v3/"
    mk = J(cg + "coins/markets?vs_currency=usd&order=market_cap_desc&per_page=25&page=1&sparkline=true&price_change_percentage=24h,7d")
    coins = [dict(sym=c["symbol"].upper(), name=c["name"], price=c["current_price"], p24=c.get("price_change_percentage_24h_in_currency"), p7=c.get("price_change_percentage_7d_in_currency"),
                  mcap=c["market_cap"], vol=c["total_volume"], spark=[round(x, 4) for x in (c.get("sparkline_in_7d") or {}).get("price", [])[::4]]) for c in mk]
    out = dict(coins=coins)
    gl = safe(lambda: J(cg + "global")["data"], {})
    if gl: out["global"] = dict(mcap=gl["total_market_cap"]["usd"], chg=gl["market_cap_change_percentage_24h_usd"], btc=gl["market_cap_percentage"]["btc"], eth=gl["market_cap_percentage"]["eth"], vol=gl["total_volume"]["usd"])
    tr = safe(lambda: J(cg + "search/trending")["coins"], [])
    out["trending"] = [dict(name=t["item"]["name"], sym=t["item"]["symbol"], rank=t["item"].get("market_cap_rank")) for t in tr[:7]]
    br = safe(lambda: J(cg + "simple/price?ids=bitcoin,ethereum&vs_currencies=brl"), {})
    out["brl"] = dict(btc=br.get("bitcoin", {}).get("brl"), eth=br.get("ethereum", {}).get("brl"))
    fg = safe(lambda: J("https://api.alternative.me/fng/?limit=30")["data"], [])
    if fg: out["fng"] = dict(value=int(fg[0]["value"]), label=fg[0]["value_classification"], hist=[int(x["value"]) for x in fg[::-1]])
    mp = "https://mempool.space/api/"
    fe = safe(lambda: J(mp + "v1/fees/recommended"), {}); da = safe(lambda: J(mp + "v1/difficulty-adjustment"), {})
    out["chain"] = dict(height=safe(lambda: int(get(mp + "blocks/tip/height"))), fast=fe.get("fastestFee"), half=fe.get("halfHourFee"), hour=fe.get("hourFee"),
                        diff_chg=da.get("difficultyChange"), diff_prog=da.get("progressPercent"), diff_left=da.get("remainingBlocks"),
                        hashrate=safe(lambda: J(mp + "v1/mining/hashrate/3d")["currentHashrate"]))
    return out

# ---------- Segurança ----------
def security():
    k = J("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"); v = sorted(k["vulnerabilities"], key=lambda x: x["dateAdded"], reverse=True)
    lim = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    out = dict(kev_total=k.get("count"), kev_30d=sum(1 for x in v if x["dateAdded"] >= lim),
               kev=[dict(cve=x["cveID"], vendor=x["vendorProject"], product=x["product"], name=x["vulnerabilityName"], date=x["dateAdded"], ransom=x.get("knownRansomwareCampaignUse") == "Known") for x in v[:15]])
    b = safe(lambda: sorted(J("https://haveibeenpwned.com/api/v3/breaches"), key=lambda x: x["AddedDate"], reverse=True)[:10], [])
    out["breaches"] = [dict(name=x["Title"], date=x["BreachDate"], added=x["AddedDate"][:10], count=x["PwnCount"], data=x["DataClasses"][:5]) for x in b]
    return out

# ---------- IA, Dev, Espaço ----------
def ai():
    hf = safe(lambda: J("https://huggingface.co/api/models?sort=trendingScore&direction=-1&limit=12"), [])
    models = [dict(id=m["id"], task=m.get("pipeline_tag"), likes=m.get("likes"), dl=m.get("downloads")) for m in hf]
    papers = []
    def pap():
        root = ET.fromstring(get("https://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=8")); ns = "{http://www.w3.org/2005/Atom}"
        for e in root.iter(ns + "entry"): papers.append(dict(title=" ".join((e.findtext(ns + "title") or "").split()), url=e.findtext(ns + "id"), date=(e.findtext(ns + "published") or "")[:10]))
    safe(pap); return dict(models=models, papers=papers)
def dev():
    ids = safe(lambda: J("https://hacker-news.firebaseio.com/v0/topstories.json")[:20], [])
    def it(i):
        x = safe(lambda: J(f"https://hacker-news.firebaseio.com/v0/item/{i}.json"))
        if x and x.get("title"): return dict(title=x["title"], url=x.get("url") or f"https://news.ycombinator.com/item?id={i}", score=x.get("score"), com=x.get("descendants"), id=i)
    with ThreadPoolExecutor(8) as ex: hn = [h for h in ex.map(it, ids) if h]
    d7 = (dt.date.today() - dt.timedelta(days=7)).isoformat(); d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    def gh(q):
        r = J("https://api.github.com/search/repositories?q=" + up.quote(q) + "&sort=stars&order=desc&per_page=10")["items"]
        return [dict(name=x["full_name"], desc=(x.get("description") or "")[:140], stars=x["stargazers_count"], lang=x.get("language"), url=x["html_url"]) for x in r]
    return dict(hn=hn, gh=safe(lambda: gh(f"created:>{d7}"), []), gh_ai=safe(lambda: gh(f"topic:llm created:>{d30}"), []))
def space():
    r = J("https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=8&mode=list")["results"]
    return [dict(name=x["name"], net=x["net"], status=(x.get("status") or {}).get("name"), prov=x.get("lsp_name") or ((x.get("launch_service_provider") or {}).get("name"))) for x in r]


# ---------- Games ----------
def games():
    out = {}
    def steam():
        t = J("https://steamspy.com/api.php?request=top100in2weeks")
        L = sorted(t.values(), key=lambda x: x.get("ccu", 0), reverse=True)[:12]
        out["top"] = [dict(id=x["appid"], name=x["name"], ccu=x.get("ccu"), avg=x.get("average_2weeks"), pos=x.get("positive"), neg=x.get("negative")) for x in L]
    def store():
        f = J("https://store.steampowered.com/api/featuredcategories?cc=br&l=pt")
        pick = lambda k: [dict(id=i["id"], name=i["name"], price=i.get("final_price"), disc=i.get("discount_percent")) for i in (f.get(k, {}).get("items") or [])[:10]]
        out["sellers"], out["specials"], out["soon"] = pick("top_sellers"), pick("specials"), pick("coming_soon")
    def epic():
        els = J("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=pt-BR&country=BR&allowCountries=BR")["data"]["Catalog"]["searchStore"]["elements"]
        now, nxt = [], []
        for e in els:
            p = e.get("promotions") or {}; slug = ((e.get("offerMappings") or [{}])[0].get("pageSlug")) or e.get("productSlug") or e.get("urlSlug")
            for key, dst in (("promotionalOffers", now), ("upcomingPromotionalOffers", nxt)):
                for o in p.get(key) or []:
                    for x in o.get("promotionalOffers", []):
                        if x["discountSetting"]["discountPercentage"] == 0: dst.append(dict(title=e["title"], slug=slug, start=x["startDate"], end=x["endDate"]))
        out["epic_now"], out["epic_next"] = now, nxt
    for f in (steam, store, epic): safe(f)
    return out

# ---------- Notícias ----------
def gn(q, lang):
    h = {"pt": ("pt-BR", "BR", "BR:pt-419"), "en": ("en-US", "US", "US:en")}[lang]
    return f"https://news.google.com/rss/search?q={up.quote_plus(q + ' when:3d')}&hl={h[0]}&gl={h[1]}&ceid={h[2]}"
FEEDS = [(gn("artificial intelligence OR OpenAI OR Anthropic OR LLM", "en"), "Google News IA", "ia", "en"), (gn("inteligência artificial", "pt"), "Google News IA", "ia", "pt"),
 ("https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "The Verge", "ia", "en"), ("https://www.technologyreview.com/topic/artificial-intelligence/feed", "MIT Technology Review", "ia", "en"),
 ("https://www.coindesk.com/arc/outboundfeeds/rss/", "CoinDesk", "cripto", "en"), ("https://cointelegraph.com/rss", "Cointelegraph", "cripto", "en"), ("https://decrypt.co/feed", "Decrypt", "cripto", "en"),
 ("https://portaldobitcoin.uol.com.br/feed/", "Portal do Bitcoin", "cripto", "pt"), (gn("bitcoin OR criptomoedas", "pt"), "Google News Cripto", "cripto", "pt"),
 ("https://www.bleepingcomputer.com/feed/", "BleepingComputer", "seguranca", "en"), ("https://feeds.feedburner.com/TheHackersNews", "The Hacker News", "seguranca", "en"), ("https://krebsonsecurity.com/feed/", "Krebs on Security", "seguranca", "en"),
 ("https://www.cisa.gov/cybersecurity-advisories/all.xml", "CISA", "seguranca", "en"), ("https://www.darkreading.com/rss.xml", "Dark Reading", "seguranca", "en"), (gn("ciberataque OR vazamento de dados OR segurança digital", "pt"), "Google News Segurança", "seguranca", "pt"),
 ("https://techcrunch.com/feed/", "TechCrunch", "bigtech", "en"), ("https://www.theverge.com/rss/index.xml", "The Verge", "bigtech", "en"), ("https://feeds.arstechnica.com/arstechnica/index", "Ars Technica", "bigtech", "en"), ("https://www.wired.com/feed/rss", "Wired", "bigtech", "en"),
 (gn("Apple OR Google OR Microsoft OR Amazon OR Meta", "en"), "Google News Big Tech", "bigtech", "en"),
 (gn("semiconductor OR Nvidia OR TSMC OR chips", "en"), "Google News Chips", "hardware", "en"), ("https://www.tomshardware.com/feeds/all", "Tom's Hardware", "hardware", "en"),
 ("https://www.nasa.gov/feed/", "NASA", "espaco", "en"), (gn("SpaceX OR NASA OR ESA OR Starship", "en"), "Google News Espaço", "espaco", "en"),
 ("https://tecnoblog.net/feed/", "Tecnoblog", "brasil", "pt"), ("https://canaltech.com.br/rss/", "Canaltech", "brasil", "pt"), ("https://olhardigital.com.br/feed/", "Olhar Digital", "brasil", "pt"), (gn("tecnologia startups Brasil", "pt"), "Google News Brasil", "brasil", "pt"),
 ("https://feeds.feedburner.com/ign/games-all", "IGN", "games", "en"), ("https://www.gamespot.com/feeds/mashup/", "GameSpot", "games", "en"), ("https://www.eurogamer.net/feed", "Eurogamer", "games", "en"), ("https://www.pcgamer.com/rss/", "PC Gamer", "games", "en"), ("https://www.polygon.com/rss/index.xml", "Polygon", "games", "en"), (gn("PlayStation OR Xbox OR Nintendo OR Steam OR video games", "en"), "Google News Games", "games", "en"), (gn("games OR jogos OR PlayStation OR Xbox OR Nintendo", "pt"), "Google News Games", "games", "pt"),
 ("https://github.blog/feed/", "GitHub Blog", "dev", "en")]
RX = [("ia", re.compile(r"\b(AI|IA|LLMs?|GPT-?\d*)\b")), ("ia", re.compile(r"openai|anthropic|claude|gemini|chatgpt|deepseek|mistral|inteligência artificial|artificial intelligence|machine learning|copilot", re.I)),
 ("hacks", re.compile(r"hack|breach|ransomware|leak|vazament|ataque|exploit|zero-day|malware|phishing|stolen|drain|ciberataque|data theft|invadid", re.I)),
 ("cripto", re.compile(r"bitcoin|crypto|cripto|ethereum|blockchain|stablecoin|solana|\bBTC\b|\bETH\b", re.I)),
 ("hardware", re.compile(r"\bchips?\b|semiconductor|semicondutor|nvidia|tsmc|\bintel\b|\bamd\b|\bgpus?\b|processador", re.I)),
 ("games", re.compile(r"\bgames?\b|gaming|\bjogos?\b|steam|playstation|xbox|nintendo|esports|\bgamers?\b", re.I)),
 ("espaco", re.compile(r"\bnasa\b|spacex|\bspace\b|foguete|satélite|satellite|artemis|starship|rocket", re.I))]
NS = "{http://www.w3.org/2005/Atom}"
def pdate(s):
    for f in (lambda: email.utils.parsedate_to_datetime(s).astimezone(UTC), lambda: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))):
        try:
            d = f(); return d if d.tzinfo else d.replace(tzinfo=UTC)
        except Exception: pass
def feed(f):
    url, src, topic, lang = f; out = []
    try:
        root = ET.fromstring(get(url))
        for it in list(root.iter("item")) + list(root.iter(NS + "entry")):
            t = (it.findtext("title") or it.findtext(NS + "title") or "").strip(); l = (it.findtext("link") or "").strip()
            if not l:
                for a in it.findall(NS + "link"):
                    if a.get("rel") in (None, "alternate"): l = a.get("href", ""); break
            d = pdate(it.findtext("pubDate") or it.findtext(NS + "published") or it.findtext(NS + "updated") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or "")
            s = (it.findtext("source") or src).strip()
            if s and t.endswith(" - " + s): t = t[:-len(s) - 3]
            if t and l.startswith("http") and d:
                tags = {topic, "brasil" if lang == "pt" else "global"} | {k for k, r in RX if r.search(t)}
                out.append(dict(title=t, url=l, source=s, lang=lang, ts=d.isoformat(), tags=sorted(tags)))
    except Exception as e: print("erro feed", src, e)
    return out[:20]

def collect_data():
    with ThreadPoolExecutor(12) as ex:
        news, seen = [], {}
        for lst in ex.map(feed, FEEDS):
            for n in lst:
                k = re.sub(r"\W+", "", n["title"].lower())[:60]
                if k in seen: seen[k]["tags"] = sorted(set(seen[k]["tags"]) | set(n["tags"]))
                else: seen[k] = n; news.append(n)
        quotes = [q for q in ex.map(quote, Q) if q]
        parts = {k: ex.submit(safe, f) for k, f in (("crypto", crypto), ("security", security), ("ai", ai), ("dev", dev), ("space", space), ("games", games))}
        P = {k: v.result() for k, v in parts.items()}
    news.sort(key=lambda n: n["ts"], reverse=True)
    return dict(updated=dt.datetime.now(UTC).isoformat(), quotes=quotes, crypto=P["crypto"] or {}, security=P["security"] or {}, ai=P["ai"] or {}, dev=P["dev"] or {}, space=P["space"] or [], games=P["games"] or {}, news=news[:250])

def main():
    data = collect_data()
    with open("data/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(len(data["quotes"]), "cotações,", len(data["news"]), "notícias")

if __name__ == "__main__":
    main()
