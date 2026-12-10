#!/usr/bin/env python3
"""Tech Radar: coleta só fontes públicas e grava data/data.json.
Mercado: Yahoo Finance (gráfico público) | Cripto: CoinGecko, alternative.me (Fear & Greed), mempool.space
Segurança: CISA KEV, Have I Been Pwned (lista pública de vazamentos) | IA: Hugging Face, arXiv
Dev: Hacker News, GitHub | Espaço: Launch Library 2 | Notícias: RSS/Atom públicos e Google News."""
import csv, io, json, re, os, email.utils, datetime as dt, urllib.request, urllib.parse as up, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
UTC = dt.timezone.utc
REQUEST_TIMEOUT_SECONDS = 8
UA = {"User-Agent": "Mozilla/5.0 (compatible; TechRadar/1.0)"}
def get(u):
    h = dict(UA)
    if "api.github.com" in u and os.environ.get("GITHUB_TOKEN"): h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    if "services.nvd.nist.gov" in u and os.environ.get("NVD_API_KEY"): h["apiKey"] = os.environ["NVD_API_KEY"]
    return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=REQUEST_TIMEOUT_SECONDS).read()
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
        return dict(sym=s, name=n, group=g, price=p, pct=(p / pv - 1) * 100 if pv else None, spark=cl[-40:], source="Yahoo Finance")
    except Exception as e:
        print("Yahoo Finance falhou", s, e)
        return stooq_quote(q)

def stooq_quote(q):
    s, n, g = q
    aliases = {"^IXIC": "^ndq", "^NDX": "^ndx", "^SOX": "^sox", "^GSPC": "^spx"}
    symbol = aliases.get(s, s.lower().replace(".sa", ".br") + ("" if "." in s or s.startswith("^") else ".us"))
    try:
        url = "https://stooq.com/q/d/l/?s=" + up.quote(symbol, safe="") + "&i=d"
        rows = list(csv.DictReader(io.StringIO(get(url).decode("utf-8"))))
        closes = [float(row["Close"]) for row in rows if row.get("Close") not in (None, "", "N/D")]
        if not closes:
            return None
        latest = closes[-1]
        previous = closes[-2] if len(closes) > 1 else None
        return dict(sym=s, name=n, group=g, price=latest,
                    pct=(latest / previous - 1) * 100 if previous else None,
                    spark=[round(value, 4) for value in closes[-40:]], source="Stooq")
    except Exception as e:
        print("Stooq falhou", s, e)
        return None

# ---------- Cripto ----------
def crypto():
    cg = "https://api.coingecko.com/api/v3/"
    mp = "https://mempool.space/api/"
    with ThreadPoolExecutor(8) as ex:
        markets = ex.submit(J, cg + "coins/markets?vs_currency=usd&order=market_cap_desc&per_page=25&page=1&sparkline=true&price_change_percentage=24h,7d")
        global_data = ex.submit(safe, lambda: J(cg + "global")["data"], {})
        trending = ex.submit(safe, lambda: J(cg + "search/trending")["coins"], [])
        brl = ex.submit(safe, lambda: J(cg + "simple/price?ids=bitcoin,ethereum&vs_currencies=brl"), {})
        fear_greed = ex.submit(safe, lambda: J("https://api.alternative.me/fng/?limit=30")["data"], [])
        fees = ex.submit(safe, lambda: J(mp + "v1/fees/recommended"), {})
        difficulty = ex.submit(safe, lambda: J(mp + "v1/difficulty-adjustment"), {})
        height = ex.submit(safe, lambda: int(get(mp + "blocks/tip/height")))
        hashrate = ex.submit(safe, lambda: J(mp + "v1/mining/hashrate/3d")["currentHashrate"])
        mk = markets.result()
        gl, tr, br, fg = global_data.result(), trending.result(), brl.result(), fear_greed.result()
        fe, da = fees.result(), difficulty.result()
        block_height, hash_rate = height.result(), hashrate.result()
    coins = [dict(sym=c["symbol"].upper(), name=c["name"], price=c["current_price"], p24=c.get("price_change_percentage_24h_in_currency"), p7=c.get("price_change_percentage_7d_in_currency"),
                  mcap=c["market_cap"], vol=c["total_volume"], spark=[round(x, 4) for x in (c.get("sparkline_in_7d") or {}).get("price", [])[::4]]) for c in mk]
    out = dict(coins=coins)
    if gl: out["global"] = dict(mcap=gl["total_market_cap"]["usd"], chg=gl["market_cap_change_percentage_24h_usd"], btc=gl["market_cap_percentage"]["btc"], eth=gl["market_cap_percentage"]["eth"], vol=gl["total_volume"]["usd"])
    out["trending"] = [dict(name=t["item"]["name"], sym=t["item"]["symbol"], rank=t["item"].get("market_cap_rank")) for t in tr[:7]]
    out["brl"] = dict(btc=br.get("bitcoin", {}).get("brl"), eth=br.get("ethereum", {}).get("brl"))
    if fg: out["fng"] = dict(value=int(fg[0]["value"]), label=fg[0]["value_classification"], hist=[int(x["value"]) for x in fg[::-1]])
    out["chain"] = dict(height=block_height, fast=fe.get("fastestFee"), half=fe.get("halfHourFee"), hour=fe.get("hourFee"),
                        diff_chg=da.get("difficultyChange"), diff_prog=da.get("progressPercent"), diff_left=da.get("remainingBlocks"),
                        hashrate=hash_rate)
    return out

# ---------- Segurança ----------
def security():
    k = J("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"); v = sorted(k["vulnerabilities"], key=lambda x: x["dateAdded"], reverse=True)
    lim = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    candidates = v[:50]
    cves = [x["cveID"] for x in candidates]
    with ThreadPoolExecutor(4) as ex:
        epss_future = ex.submit(safe, lambda: J("https://api.first.org/data/v1/epss?cve=" + up.quote(",".join(cves))), {})
        nvd_future = ex.submit(safe, lambda: J("https://services.nvd.nist.gov/rest/json/cves/2.0?cveIds=" + up.quote(",".join(cves))), {})
        breaches_future = ex.submit(safe, lambda: J("https://haveibeenpwned.com/api/v3/breaches"), None)
        victims_future = ex.submit(safe, lambda: J("https://api.ransomware.live/v2/recentvictims"), None)
        epss_response, nvd_response = epss_future.result(), nvd_future.result()
        breaches, victims = breaches_future.result(), victims_future.result()
    epss = {x["cve"]: float(x["epss"]) for x in epss_response.get("data", []) if x.get("cve") and x.get("epss")}
    cvss = {}
    for item in nvd_response.get("vulnerabilities", []):
        cve = item.get("cve", {})
        metrics = cve.get("metrics", {})
        metric_list = next((metrics.get(key) for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2") if metrics.get(key)), [])
        if metric_list:
            score = metric_list[0].get("cvssData", {}).get("baseScore")
            severity = metric_list[0].get("cvssData", {}).get("baseSeverity") or metric_list[0].get("baseSeverity")
            if score is not None:
                cvss[cve.get("id")] = dict(score=score, severity=severity)
    ranked = sorted(candidates, key=lambda x: (
        epss.get(x["cveID"], -1),
        (cvss.get(x["cveID"]) or {}).get("score", -1),
        x["dateAdded"],
    ), reverse=True)
    out = dict(kev_total=k.get("count"), kev_30d=sum(1 for x in v if x["dateAdded"] >= lim),
               kev=[dict(cve=x["cveID"], vendor=x["vendorProject"], product=x["product"], name=x["vulnerabilityName"], date=x["dateAdded"], ransom=x.get("knownRansomwareCampaignUse") == "Known",
                         epss=epss.get(x["cveID"]), cvss=cvss.get(x["cveID"])) for x in ranked[:15]],
               epss_available=len(epss), nvd_available=len(cvss))
    b = sorted(breaches or [], key=lambda x: x["AddedDate"], reverse=True)[:10]
    out["breaches"] = [dict(name=x["Title"], date=x["BreachDate"], added=x["AddedDate"][:10], count=x["PwnCount"], data=x["DataClasses"][:5]) for x in b]
    out["hibp_ok"] = breaches is not None
    out["ransomware"] = [
        dict(victim=x.get("victim"), group=x.get("group"), activity=x.get("activity"),
             country=x.get("country"), date=(x.get("discovered") or x.get("attackdate") or "")[:10],
             url=x.get("url"))
        for x in (victims or [])[:12] if x.get("victim") and x.get("url", "").startswith("https://")
    ]
    out["ransomware_ok"] = victims is not None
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
    ids = safe(lambda: J("https://hacker-news.firebaseio.com/v0/topstories.json")[:20], None)
    hn_ok = ids is not None
    ids = ids or []
    def it(i):
        x = safe(lambda: J(f"https://hacker-news.firebaseio.com/v0/item/{i}.json"))
        if x and x.get("title"): return dict(title=x["title"], url=x.get("url") or f"https://news.ycombinator.com/item?id={i}", score=x.get("score"), com=x.get("descendants"), id=i)
    with ThreadPoolExecutor(8) as ex: hn = [h for h in ex.map(it, ids) if h]
    d7 = (dt.date.today() - dt.timedelta(days=7)).isoformat(); d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    def gh(q):
        r = J("https://api.github.com/search/repositories?q=" + up.quote(q) + "&sort=stars&order=desc&per_page=10")["items"]
        return [dict(name=x["full_name"], desc=(x.get("description") or "")[:140], stars=x["stargazers_count"], lang=x.get("language"), url=x["html_url"]) for x in r]
    gh_new = safe(lambda: gh(f"created:>{d7}"), None)
    gh_ai = safe(lambda: gh(f"topic:llm created:>{d30}"), None)
    return dict(hn=hn, hn_ok=hn_ok, gh=gh_new or [], gh_ai=gh_ai or [],
                github_ok=gh_new is not None or gh_ai is not None)
def space():
    r = J("https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=8&mode=list")["results"]
    return [dict(name=x["name"], net=x["net"], status=(x.get("status") or {}).get("name"), prov=x.get("lsp_name") or ((x.get("launch_service_provider") or {}).get("name"))) for x in r]

def space_conditions():
    with ThreadPoolExecutor(2) as ex:
        kp_future = ex.submit(safe, lambda: J("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json"), None)
        iss_future = ex.submit(safe, lambda: J("https://api.wheretheiss.at/v1/satellites/25544"), None)
        kp_rows, iss = kp_future.result(), iss_future.result()
    kp = None
    kp_time = None
    if kp_rows and (isinstance(kp_rows[0], dict) or len(kp_rows) > 1):
        if isinstance(kp_rows[0], dict):
            row = kp_rows[-1]
            kp = safe(lambda: float(row.get("Kp")), None)
            kp_time = row.get("time_tag")
        else:
            header, row = kp_rows[0], kp_rows[-1]
            if "Kp" in header and "time_tag" in header:
                kp = safe(lambda: float(row[header.index("Kp")]), None)
                kp_time = row[header.index("time_tag")]
    return dict(kp=kp, kp_time=kp_time,
                iss=dict(lat=iss.get("latitude"), lon=iss.get("longitude"), altitude=iss.get("altitude"), velocity=iss.get("velocity")) if iss else None,
                noaa_ok=kp is not None, iss_ok=iss is not None)

def statuspage(item):
    name, url = item
    try:
        result = J(url)
        status = result.get("status") or {}
        return dict(name=name, url=url.replace("/api/v2/summary.json", ""), state=status.get("indicator", "unknown"), description=status.get("description", ""),
                    components=[dict(name=x.get("name"), state=x.get("status")) for x in result.get("components", [])[:8]])
    except Exception as e:
        print("erro status", name, e)
        return dict(name=name, url=url.replace("/api/v2/summary.json", ""), state="unknown", description="Status indisponível", components=[])

def aws_status():
    try:
        events = J("https://status.aws.amazon.com/data.json")
        return dict(name="AWS", url="https://status.aws.amazon.com/", state="incident" if events else "none",
                    description=f"{len(events)} incidentes ativos" if events else "Sem incidentes ativos",
                    components=[dict(name=x.get("service_name") or x.get("service"), state=x.get("summary")) for x in events[:8]])
    except Exception as e:
        print("erro status AWS", e)
        return dict(name="AWS", url="https://status.aws.amazon.com/", state="unknown", description="Status indisponível", components=[])

def services():
    pages = [
        ("OpenAI", "https://status.openai.com/api/v2/summary.json"),
        ("GitHub", "https://www.githubstatus.com/api/v2/summary.json"),
        ("Cloudflare", "https://www.cloudflarestatus.com/api/v2/summary.json"),
    ]
    with ThreadPoolExecutor(4) as ex:
        aws = ex.submit(aws_status)
        items = list(ex.map(statuspage, pages)) + [aws.result()]
    return dict(updated=dt.datetime.now(UTC).isoformat(), items=items)

def defi():
    with ThreadPoolExecutor(3) as ex:
        protocols_future = ex.submit(safe, lambda: J("https://api.llama.fi/protocols"), None)
        stablecoin_future = ex.submit(safe, lambda: J("https://stablecoins.llama.fi/stablecoins?includePrices=true"), None)
        hacks_future = ex.submit(safe, lambda: J("https://api.llama.fi/hacks"), None)
        protocols, stablecoin_data, hacks = protocols_future.result(), stablecoin_future.result(), hacks_future.result()
    protocol_rows = sorted(
        (x for x in (protocols or []) if isinstance(x.get("tvl"), (int, float))),
        key=lambda x: x["tvl"], reverse=True
    )[:10]
    stablecoins = (stablecoin_data or {}).get("peggedAssets", [])
    stablecoin_total = sum(
        float((x.get("circulating") or {}).get("peggedUSD") or 0)
        for x in stablecoins
    )
    hack_rows = sorted(
        (x for x in (hacks or []) if isinstance(x.get("date"), (int, float))),
        key=lambda x: x["date"], reverse=True
    )[:10]
    return dict(
        protocols=[dict(name=x.get("name"), symbol=x.get("symbol"), tvl=x["tvl"], chain=x.get("chain")) for x in protocol_rows],
        tvl=sum(x["tvl"] for x in protocol_rows),
        stablecoin_total=stablecoin_total,
        stablecoins=[dict(name=x.get("name"), symbol=x.get("symbol"), circulating=(x.get("circulating") or {}).get("peggedUSD")) for x in stablecoins[:10]],
        hacks=[dict(name=x.get("name"), date=dt.datetime.fromtimestamp(x["date"], UTC).date().isoformat(),
                    amount=x.get("amount"), chain=x.get("chain"), url=x.get("source")) for x in hack_rows],
        protocols_ok=protocols is not None, stablecoins_ok=stablecoin_data is not None, hacks_ok=hacks is not None
    )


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
    return fetch_feed(f)[0]

def parse_feed(content, f):
    _, src, topic, lang = f; out = []
    root = ET.fromstring(content)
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
            out.append(dict(title=t, url=l, source=s, feed=src, lang=lang, ts=d.isoformat(), tags=sorted(tags)))
    return out[:20]

def fetch_feed(f):
    url, src, _, _ = f
    try:
        return parse_feed(get(url), f), True
    except Exception as e:
        print("erro feed", src, e)
        return [], False

def source_state(available, total, failures=None):
    status = "inactive" if not total else "down" if not available else "partial" if available < total else "ok"
    return dict(status=status,
                available=available, total=total, failures=failures or [])

def collect_data():
    with ThreadPoolExecutor(64) as ex:
        feed_futures = [ex.submit(fetch_feed, feed) for feed in FEEDS]
        quote_futures = [ex.submit(quote, item) for item in Q]
        parts = {key: ex.submit(safe, func) for key, func in (
            ("crypto", crypto), ("security", security), ("ai", ai), ("dev", dev),
            ("space", space), ("space_conditions", space_conditions), ("games", games),
            ("services", services), ("defi", defi))}
        feed_results = [future.result() for future in feed_futures]
        quote_results = [future.result() for future in quote_futures]
        P = {key: future.result() for key, future in parts.items()}
    news, seen = [], {}
    for lst, _ in feed_results:
        for n in lst:
            k = re.sub(r"\W+", "", n["title"].lower())[:60]
            if k in seen: seen[k]["tags"] = sorted(set(seen[k]["tags"]) | set(n["tags"]))
            else: seen[k] = n; news.append(n)
    quotes = [q for q in quote_results if q]
    news.sort(key=lambda n: n["ts"], reverse=True)
    crypto_data = P["crypto"] or {}
    security_data = P["security"] or {}
    ai_data = P["ai"] or {}
    dev_data = P["dev"] or {}
    games_data = P["games"] or {}
    services_data = P["services"] or {}
    space_data = P["space_conditions"] or {}
    defi_data = P["defi"] or {}
    service_items = services_data.get("items") or []
    epss_available = security_data.get("epss_available", 0)
    nvd_available = security_data.get("nvd_available", 0)
    sources = {
        "Yahoo Finance": source_state(sum(1 for q in quotes if q.get("source") == "Yahoo Finance"), len(Q),
                                      [q[0] for q, result in zip(Q, quote_results) if not result or result.get("source") != "Yahoo Finance"]),
        "Stooq": source_state(sum(1 for q in quotes if q.get("source") == "Stooq"),
                              sum(1 for q, result in zip(Q, quote_results) if not result or result.get("source") != "Yahoo Finance"),
                              [q[0] for q, result in zip(Q, quote_results) if not result]),
        "CoinGecko": source_state(bool(crypto_data.get("coins")), 1),
        "alternative.me": source_state(bool(crypto_data.get("fng")), 1),
        "mempool.space": source_state(any(value is not None for value in (crypto_data.get("chain") or {}).values()), 1),
        "CISA KEV": source_state(bool(security_data.get("kev")), 1),
        "FIRST EPSS": source_state(epss_available, 50),
        "NVD CVSS": source_state(nvd_available, 50),
        "Have I Been Pwned": source_state(bool(security_data.get("hibp_ok")), 1),
        "ransomware.live": source_state(bool(security_data.get("ransomware_ok")), 1),
        "Hugging Face": source_state(bool(ai_data.get("models")), 1),
        "arXiv": source_state(bool(ai_data.get("papers")), 1),
        "Hacker News": source_state(bool(dev_data.get("hn_ok")), 1),
        "GitHub API": source_state(bool(dev_data.get("github_ok")), 1),
        "Launch Library 2": source_state(bool(P["space"]), 1),
        "NOAA SWPC": source_state(bool(space_data.get("noaa_ok")), 1),
        "ISS Position": source_state(bool(space_data.get("iss_ok")), 1),
        "Steam": source_state(bool(games_data.get("sellers") or games_data.get("specials") or games_data.get("soon")), 1),
        "SteamSpy": source_state(bool(games_data.get("top")), 1),
        "Epic Games": source_state("epic_now" in games_data or "epic_next" in games_data, 1),
        "Feeds RSS/Atom": source_state(sum(1 for _, ok in feed_results if ok), len(FEEDS),
                                      [FEEDS[i][1] for i, (_, ok) in enumerate(feed_results) if not ok]),
        "OpenAI Status": source_state(sum(1 for x in service_items if x["name"] == "OpenAI" and x["state"] != "unknown"), 1),
        "GitHub Status": source_state(sum(1 for x in service_items if x["name"] == "GitHub" and x["state"] != "unknown"), 1),
        "Cloudflare Status": source_state(sum(1 for x in service_items if x["name"] == "Cloudflare" and x["state"] != "unknown"), 1),
        "AWS Status": source_state(sum(1 for x in service_items if x["name"] == "AWS" and x["state"] != "unknown"), 1),
        "DefiLlama": source_state(bool(defi_data.get("protocols_ok")), 1),
        "DefiLlama Stablecoins": source_state(bool(defi_data.get("stablecoins_ok")), 1),
        "DefiLlama Hacks": source_state(bool(defi_data.get("hacks_ok")), 1),
    }
    return dict(updated=dt.datetime.now(UTC).isoformat(), quotes=quotes, crypto=crypto_data,
                security=security_data, ai=ai_data, dev=dev_data, space=P["space"] or [], spaceConditions=space_data,
                games=games_data, services=services_data, defi=defi_data, news=news[:250], sourceStatus=sources)

def validate_data(data):
    if not isinstance(data, dict) or not isinstance(data.get("quotes"), list) or not isinstance(data.get("news"), list):
        raise ValueError("Estrutura de dados inválida")
    statuses = data.get("sourceStatus")
    if not isinstance(statuses, dict) or not any(
        (state or {}).get("status") in ("ok", "partial") for state in statuses.values()
    ):
        raise ValueError("Nenhuma fonte de dados está saudável")
    return data

def main():
    data = validate_data(collect_data())
    rss = data["sourceStatus"].get("Feeds RSS/Atom", {})
    if rss.get("status") in ("partial", "down"):
        failures = ", ".join(rss.get("failures", [])[:10]) or "uma ou mais fontes RSS/Atom"
        print(f"::warning title=Falha em feeds RSS/Atom::{failures}")
    with open("data/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.system("git add data/data.json")
    os.system("git commit -m \"Update data/data.json\"")
    os.system("git push origin main")
    print(len(data["quotes"]), "cotações,", len(data["news"]), "notícias")

if __name__ == "__main__":
    main()
