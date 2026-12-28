"""Rolling wire for the daily watch (added 2026-11-05).

Why: the nightly captures are one 3 AM snapshot; on 11/4-11/5 the internet dropped around 3-4 AM and most desks never wrote.
The wire keeps a running, deduplicated list of new stories all day so the 3:45 / 4:20 writers (and the 8:20 missed-story
check) always have fresh material, even when a desk fails.

Registered as Windows task "Watch Rolling Wire": hourly at :28 (3:28 lands just before the 3:35 gap check and the 3:45 writer).
  - every run: free RSS/Atom feeds (one failed feed never stops the run)
  - every 3 hours (00, 03, 06 ... 21 local): ONE broad Perplexity Sonar question (about $0.005-0.01; hard monthly cap below)
  - new items only (dedupe by canonical URL and near-identical title, today + yesterday) -> wire/YYYY-MM-DD.md
  - safety hook: chemical / biological / nuclear / radiological / WMD / dirty bomb / DHS-NTAS / attack on US soil /
    Indiana-Midwest evacuation or shelter -> one mailbox note per item to satya-twin and claude. Satya decides the level;
    this script never touches the safety signal and never drops a threat item.
  - commits only wire/ and pushes, at most once an hour.
  - 12/2: EAST SET (FEEDS_EAST). Kimi's plan lapsed and First Light (the Eastern Hemisphere desk) can go dark, so the wire
    also reads free feeds from Asia, the Middle East, Russia and Central Asia, Africa and Oceania, in their own languages
    (state media kept and labelled). East items are tagged set/region/place/lang in the .jsonl and grouped under
    "## East - <region>" in the .md. East has its own fair share per run (EAST_PER_FEED_CAP, EAST_RUN_CAP, round-robin
    across feeds) so it neither crowds out nor is crowded out by the rest. Feeds are fetched in parallel; Google News one
    at a time with a gap, old set first, East's Google News feeds taking turns (every 2-3 hours, all of them at 3:28),
    and the rest of Google News skipped for the run after a second 429. Dedupe, labels and alerts are the same for East.

Usage: run_wire.py [--no-push] [--no-perplexity] [--force-perplexity] [--no-alerts] [--dry-run [--out=DIR]]
  --dry-run: fetch and dedupe for real, but write ONLY to DIR (default %TEMP%\\wire-dry-run): never wire/, never
  wire_state.json, no mailbox notes, no Perplexity, no build_top, no git, no wire_runs.log line. Prints what East added.
Key: PERPLEXITY_API_KEY in ~/.secrets/keys.env (never printed).
"""
import copy, hashlib, html, json, os, re, subprocess, sys, tempfile, time, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

WATCH = r"C:\Users\lilli\Projects\watch"
WIRE = os.path.join(WATCH, "wire")
STATE = os.path.join(WATCH, "collectors", "wire_state.json")
MAILBOX = r"C:\Users\lilli\AI-Shared\tools\mailbox.py"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0 Safari/537.36"

NOW = datetime.now()
DAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
FEED_WINDOW_H = 6          # only items published in the last 6 hours (hourly runs, so plenty of overlap)
PER_FEED_CAP = 12          # newest N per feed per run, keeps the day's file readable
PPLX_MONTH_CAP = 1.40      # dollars; the wire's own Perplexity budget is about $1.50 a month
ALERT_MAX_INDIVIDUAL = 8   # per run; anything beyond goes in ONE rollup note (nothing is dropped)
ALERT_WINDOW_H = 8         # only alert on items published in the last 8 hours (first run must not replay old news)
FOLLOWUP_H = 6             # 11/17: same story (same safety words + 2 shared content words) alerted in the last 6 h = a follow-up,
                           # batched into ONE follow-up note per 3 h instead of a new alert per outlet (the DC dirty-bomb story came 8x)
EAST_PER_FEED_CAP = 4      # 12/2: newest N per East feed per run (Xinhua, Yonhap, TASS, CLS, Al-Ahram each run 100+ a day)
EAST_RUN_CAP = 25          # 12/2: new East items per run (~600 a day at most; the old set adds ~35 a run). Picked round-robin
                           # across East feeds from where the last run stopped; the rest wait for the next run. Measured 12/2
                           # 20:03: ~78 fresh East items an hour, from 48 of the 68 feeds, so an uncapped East set would add
                           # ~1,800 lines a day and more than double the file the 3:45 writer reads.
GN_GAP_S = 1.5             # 12/2: pause between Google News calls (a burst of ~150 got a 429 on 12/2); all of them run in one line
GN_TIMEOUT = 15            # seconds per Google News call (direct feeds keep 20); they run one at a time, so this bounds the line
GN_LINE_BUDGET_S = 240     # the Google News line stops after 4 minutes; the rest of it waits for the next run

# (name, url, class). AP, Reuters and ISW direct feeds were dead/403 on 2026-11-05; they come via Google News (11/6).
FEEDS = [
    ("AP (via Google News)", "https://news.google.com/rss/search?q=site:apnews.com+when:1d&hl=en-US&gl=US&ceid=US:en", "press"),
    ("Reuters (via Google News)", "https://news.google.com/rss/search?q=site:reuters.com+when:1d&hl=en-US&gl=US&ceid=US:en", "press"),
    ("ISW (via Google News)", "https://news.google.com/rss/search?q=site:understandingwar.org+when:7d&hl=en-US&gl=US&ceid=US:en", "press"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "press"),
    ("NPR", "https://feeds.npr.org/1004/rss.xml", "press"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "press"),
    ("The Guardian World", "https://www.theguardian.com/world/rss", "press"),
    ("DW", "https://rss.dw.com/rdf/rss-en-world", "press"),
    ("France 24", "https://www.france24.com/en/rss", "press"),
    ("NBC News", "https://feeds.nbcnews.com/nbcnews/public/news", "press"),
    ("CBS News World", "https://www.cbsnews.com/latest/rss/world", "press"),
    ("ABC News Intl", "https://abcnews.go.com/abcnews/internationalheadlines", "press"),
    ("CNBC", "https://www.cnbc.com/id/100727362/device/rss/rss.html", "press"),
    ("Times of Israel", "https://www.timesofisrael.com/feed/", "press"),
    ("Japan Times", "https://www.japantimes.co.jp/feed/", "press"),
    ("Google News World", "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en", "press"),
    ("Google News US", "https://news.google.com/rss/headlines/section/topic/NATION?hl=en-US&gl=US&ceid=US:en", "press"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "press"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", "press"),
    ("OpenAI", "https://openai.com/news/rss.xml", "official"),
    # official sources speaking for themselves
    ("US State Dept", "https://www.state.gov/rss-feed/press-releases/feed/", "official"),
    ("State Dept travel advisories", "https://travel.state.gov/_res/rss/TAsTWs.xml", "official"),
    ("CISA cyber advisories", "https://www.cisa.gov/cybersecurity-advisories/all.xml", "official"),
    ("US Defense Dept", "https://www.defense.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=1&Site=945&max=10", "official"),
    ("White House", "https://www.whitehouse.gov/news/feed/", "official"),
    ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", "official"),
    ("WHO news", "https://www.who.int/rss-feeds/news-english.xml", "official"),
    ("NWS extreme alerts", "https://api.weather.gov/alerts/active.atom?status=actual&severity=Extreme", "official"),
    # 12/11: USGS / NWS event feeds, so the news writer has real event facts. Event page links (ShakeMaps, photos) are kept.
    # Significant first so they win dedupe against the same quake in the M4.5+ list; the M4.5+ list is capped (USGS_CAPS).
    ("USGS significant earthquakes (past week)", "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_week.atom", "official"),
    ("USGS M4.5+ earthquakes (past day)", "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.atom", "official"),
    ("NWS flood warnings", "https://api.weather.gov/alerts/active.atom?event=Flood%20Warning", "official"),
    # 12/11: NASA's own feeds. The wire had none, so it missed NASA's 12/10 "Voyager 1 Sending Data to Earth Again" (we made
    # a Science episode on Voyager 1's 11/14 data stop; Polymarket's post on the fix got 333K views before we knew).
    # (www.nasa.gov/feed/ was tried and left out: it serves classroom pages like "Free Fall without Air Resistance".)
    ("NASA Science", "https://science.nasa.gov/feed/", "official"),
    ("NASA Voyager blog", "https://science.nasa.gov/blogs/voyager/feed/", "official"),
]
USGS_CAPS = {"USGS M4.5+ earthquakes (past day)": 6, "NWS flood warnings": 6, "NWS extreme alerts": 6}   # per-run caps, below PER_FEED_CAP

# ---- East set (12/2) -------------------------------------------------------------------------------------------
# (name, url, class, "Region / Place", language, flags). Every feed was fetched live 12/3 ~00:45 UTC through read_feed():
# 200 + real XML, 5+ items, newest under 48 h. Guides: kimi/DESK-PLAN.md and the domains in collectors/first_light_adds.log.
# Flags: state = state-run outlet, labelled [state media] (official for what its government says about itself, a claim on
# anything else; labelled, never dropped). slow = low-volume official source via Google News, checked every 3 hours
# (00, 03 ... 21); East's other Google News feeds go every 2 hours (feed_jobs), to go easy on Google News.
# tz=+HH:MM = the feed's dates carry no zone and are really this one (RBI writes IST).
# East items must carry a date: an undated item would come back as "new" every two days once dedupe forgets it.
# Left out on purpose: ForexFactory calendar (not a news feed, future-dated events, 429 after ~5 fetches), HKMA (dates are
# midnight-only, so items look 8-24 h old and fall outside the window), Bank of Korea via Google News (the bank's own
# English feed below is used), Korea Herald and Inquirer (wrong time zones), plus the finders' bench lists (backups).
FEEDS_EAST = [
    # East Asia
    ("Xinhua English (via Google News)", "https://news.google.com/rss/search?q=site:english.news.cn+when:1d&hl=en-US&gl=US&ceid=US:en", "official", "East Asia / China", "en", "state"),
    ("Xinhua Chinese (via Google News)", "https://news.google.com/rss/search?q=site:news.cn+when:1d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "official", "East Asia / China", "zh", "state"),
    ("China News Service", "https://www.chinanews.com.cn/rss/scroll-news.xml", "press", "East Asia / China", "zh", "state"),
    ("Caixin Global (via Google News)", "https://news.google.com/rss/search?q=site:caixinglobal.com+when:2d&hl=en-US&gl=US&ceid=US:en", "press", "East Asia / China", "en", ""),
    ("Cailian Press CLS (via Google News)", "https://news.google.com/rss/search?q=site:cls.cn+when:1d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "press", "East Asia / China", "zh", ""),
    ("China Foreign Ministry (via Google News)", "https://news.google.com/rss/search?q=site:mfa.gov.cn+when:7d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "official", "East Asia / China", "zh", "slow"),
    ("China Commerce Ministry MOFCOM (via Google News)", "https://news.google.com/rss/search?q=site:www.mofcom.gov.cn+when:7d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "official", "East Asia / China", "zh", "slow"),
    ("China NBS statistics (via Google News)", "https://news.google.com/rss/search?q=site:stats.gov.cn+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "East Asia / China", "en", "slow"),
    ("SCMP China", "https://www.scmp.com/rss/4/feed", "press", "East Asia / Hong Kong", "en", ""),
    ("Focus Taiwan (CNA English)", "https://feeds.feedburner.com/rsscna/engnews", "press", "East Asia / Taiwan", "en", ""),
    ("CNA Taiwan cross-strait", "https://feeds.feedburner.com/rsscna/mainland", "press", "East Asia / Taiwan", "zh-Hant", ""),
    ("NHK News top stories", "https://news.web.nhk/n-data/conf/na/rss/cat0.xml", "press", "East Asia / Japan", "ja", ""),
    ("Kyodo News English (via Google News)", "https://news.google.com/rss/search?q=site:english.kyodonews.net+when:1d&hl=en-US&gl=US&ceid=US:en", "press", "East Asia / Japan", "en", ""),
    ("Bank of Japan", "https://www.boj.or.jp/en/rss/whatsnew.xml", "official", "East Asia / Japan", "en", ""),
    ("Yonhap English", "https://en.yna.co.kr/RSS/news.xml", "press", "East Asia / South Korea", "en", ""),
    ("Bank of Korea", "https://www.bok.or.kr/eng/bbs/E0000634/news.rss?menuNo=400069", "official", "East Asia / South Korea", "en", ""),
    ("NK News", "https://www.nknews.org/feed/", "press", "East Asia / North Korea", "en", ""),
    # Southeast Asia
    ("CNA Asia", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", "press", "Southeast Asia / Singapore", "en", "state"),
    ("Lianhe Zaobao (via Google News)", "https://news.google.com/rss/search?q=site:zaobao.com.sg+when:1d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "press", "Southeast Asia / Singapore", "zh", ""),
    ("Monetary Authority of Singapore (via Google News)", "https://news.google.com/rss/search?q=site:mas.gov.sg+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "Southeast Asia / Singapore", "en", "slow"),
    ("Bangkok Post", "https://www.bangkokpost.com/rss/data/most-recent.xml", "press", "Southeast Asia / Thailand", "en", ""),
    ("Rappler", "https://www.rappler.com/feed/", "press", "Southeast Asia / Philippines", "en", ""),
    ("VnExpress International", "https://e.vnexpress.net/rss/news.rss", "press", "Southeast Asia / Vietnam", "en", ""),
    ("Antara English", "https://en.antaranews.com/rss/news.xml", "official", "Southeast Asia / Indonesia", "en", "state"),
    ("ASEAN Secretariat", "https://asean.org/feed/", "official", "Southeast Asia / ASEAN", "en", ""),
    # South Asia
    ("The Hindu National", "https://www.thehindu.com/news/national/feeder/default.rss", "press", "South Asia / India", "en", ""),
    ("RBI press releases", "https://www.rbi.org.in/pressreleases_rss.xml", "official", "South Asia / India", "en", "tz=+05:30"),
    ("PIB India (via Google News)", "https://news.google.com/rss/search?q=site:pib.gov.in+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "official", "South Asia / India", "en", ""),
    ("Dainik Bhaskar", "https://www.bhaskar.com/rss-feed/1061/", "press", "South Asia / India", "hi", ""),
    ("Dawn", "https://www.dawn.com/feeds/latest-news", "press", "South Asia / Pakistan", "en", ""),
    ("Daily Jang", "https://jang.com.pk/rss/1/1", "press", "South Asia / Pakistan", "ur", ""),
    ("The Daily Star Bangladesh (via Google News)", "https://news.google.com/rss/search?q=site:thedailystar.net+when:1d&hl=en-US&gl=US&ceid=US:en", "press", "South Asia / Bangladesh", "en", ""),
    ("EconomyNext", "https://economynext.com/feed/", "press", "South Asia / Sri Lanka", "en", ""),
    # Oceania
    ("ABC Australia Just In", "https://www.abc.net.au/news/feed/51120/rss.xml", "press", "Oceania / Australia", "en", ""),
    ("Reserve Bank of Australia (via Google News)", "https://news.google.com/rss/search?q=site:rba.gov.au+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "Oceania / Australia", "en", "slow"),
    # Middle East
    ("The National (UAE)", "https://www.thenationalnews.com/arc/outboundfeeds/rss/?outputType=xml", "press", "Middle East / UAE", "en", ""),
    ("Arab News (via Google News)", "https://news.google.com/rss/search?q=site:arabnews.com+when:1d&hl=en-US&gl=US&ceid=US:en", "press", "Middle East / Saudi Arabia", "en", ""),
    ("Saudi Press Agency (via Google News)", "https://news.google.com/rss/search?q=site:spa.gov.sa+when:1d&hl=en-US&gl=US&ceid=US:en", "official", "Middle East / Saudi Arabia", "en", "state"),
    ("Al Jazeera Arabic", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9", "press", "Middle East / Qatar", "ar", ""),
    ("Haaretz English", "https://www.haaretz.com/srv/haaretz-latest-headlines", "press", "Middle East / Israel", "en", ""),
    ("Anadolu Agency", "https://www.aa.com.tr/en/rss/default?cat=guncel", "official", "Middle East / Turkey", "en", "state"),
    ("IRNA English", "https://en.irna.ir/rss", "official", "Middle East / Iran", "en", "state"),
    ("Iran International (Farsi)", "https://www.iranintl.com/fa/feed", "press", "Middle East / Iran", "fa", ""),
    # Russia and Central Asia
    ("TASS English", "https://tass.com/rss/v2.xml", "official", "Russia and Central Asia / Russia", "en", "state"),
    ("Kremlin press service", "http://kremlin.ru/events/all/feed", "official", "Russia and Central Asia / Russia", "ru", ""),
    ("Interfax", "https://www.interfax.ru/rss", "press", "Russia and Central Asia / Russia", "ru", ""),
    ("Meduza English", "https://meduza.io/rss/en/all", "press", "Russia and Central Asia / Russia", "en", ""),
    ("Bank of Russia", "https://www.cbr.ru/rss/RssNews", "official", "Russia and Central Asia / Russia", "ru", ""),
    ("Kazinform English", "https://www.inform.kz/rss/eng.xml", "official", "Russia and Central Asia / Kazakhstan", "en", "state"),
    ("Daryo English", "https://daryo.uz/en/rss-full/", "press", "Russia and Central Asia / Uzbekistan", "en", ""),
    # Africa
    ("AllAfrica latest", "https://allafrica.com/tools/headlines/rdf/latest/headlines.rdf", "press", "Africa / pan-African", "en", ""),
    ("Africanews", "https://www.africanews.com/feed/rss", "press", "Africa / pan-African", "en", ""),
    ("African Union (via Google News)", "https://news.google.com/rss/search?q=site:au.int+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "Africa / African Union", "en", "slow"),
    ("Premium Times Nigeria", "https://www.premiumtimesng.com/feed", "press", "Africa / Nigeria", "en", ""),
    ("BusinessDay Nigeria", "https://businessday.ng/feed/", "press", "Africa / Nigeria", "en", ""),
    ("Daily Maverick", "https://www.dailymaverick.co.za/dmrss/", "press", "Africa / South Africa", "en", ""),
    ("News24 South Africa", "https://feeds.capi24.com/v1/Search/articles/news24/SouthAfrica/rss", "press", "Africa / South Africa", "en", ""),
    ("Nation Kenya (via Google News)", "https://news.google.com/rss/search?q=site:nation.africa+when:2d&hl=en-US&gl=US&ceid=US:en", "press", "Africa / Kenya", "en", ""),
    ("Business Daily Africa", "https://www.businessdailyafrica.com/bd/rss.xml", "press", "Africa / Kenya", "en", ""),
    ("BBC Swahili", "https://feeds.bbci.co.uk/swahili/rss.xml", "press", "Africa / East Africa", "sw", ""),
    ("Ahram Online (via Google News)", "https://news.google.com/rss/search?q=site:english.ahram.org.eg+when:2d&hl=en-US&gl=US&ceid=US:en", "press", "Africa / Egypt", "en", "state"),
    ("Al-Ahram Arabic (via Google News)", "https://news.google.com/rss/search?q=site:gate.ahram.org.eg+when:2d&hl=ar&gl=EG&ceid=EG:ar", "press", "Africa / Egypt", "ar", "state"),
    ("Central Bank of Egypt (via Google News)", "https://news.google.com/rss/search?q=site:cbe.org.eg+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "Africa / Egypt", "en", "slow"),
    ("CNBC Africa (via Google News)", "https://news.google.com/rss/search?q=site:cnbcafrica.com+when:2d&hl=en-US&gl=US&ceid=US:en", "press", "Africa / pan-African business", "en", ""),
    ("RFI Afrique", "https://www.rfi.fr/fr/afrique/rss", "press", "Africa / Francophone", "fr", ""),
    ("Jeune Afrique (via Google News)", "https://news.google.com/rss/search?q=site:jeuneafrique.com+when:2d&hl=fr&gl=FR&ceid=FR:fr", "press", "Africa / Francophone", "fr", ""),
    # Blocs that span the hemisphere
    ("OPEC (via Google News)", "https://news.google.com/rss/search?q=site:opec.org+when:7d&hl=en-US&gl=US&ceid=US:en", "official", "Multilateral / OPEC", "en", "slow"),
    ("SCO Secretariat (via Google News)", "https://news.google.com/rss/search?q=site:sectsco.org+when:14d&hl=en-US&gl=US&ceid=US:en", "official", "Multilateral / SCO", "en", "slow"),
]
EAST_REGIONS = ["East Asia", "Southeast Asia", "South Asia", "Oceania", "Middle East", "Russia and Central Asia", "Africa", "Multilateral"]
CJK_RE = re.compile(r"[぀-ヿ㐀-鿿가-힯]")


def gn_page_name(title):
    """12/2 (verifier): a Google News site: search also returns section, author and index pages. In one run 4 of the 25 East
    items were such pages ("News & Events", "Features | PIB", "Kevin J. Kelley", "驻外报道" = 'overseas reports'), each taking
    a slot from a real story. The headline is the longest piece between ' | ' / ' - ' separators; under 4 words (under 8
    characters in Chinese, Japanese or Korean) it is a page name, not a story. Checked on 300 East Google News items over
    36 h: 15 dropped, about 12 of them page names. A title with a safety word is always kept. East Google News feeds only."""
    if safety_hits(title):
        return False
    head = max(re.split(r"\s+[|–—-]\s+", title.strip()), key=len).strip(" -|–—")
    if CJK_RE.search(head):
        return len(re.sub(r"\s", "", head)) < 8
    return len(head.split()) < 4

DOMAINS = [
    "01 crypto / on-chain / stablecoins", "02 stocks / macro / rates / labor", "03 AI / models / infra / pricing of intelligence",
    "04 energy / grid / compute power / materials", "05 geopolitics / conflict / borders / law", "06 companies / hiring / M&A / who is shipping",
    "07 demographics / migration / prices on the ground / culture", "08 supply chain / freight / food / housing inputs",
    "09 prediction-market resolution events", "10 crypto / stock catalysts", "11 major US cities and regions", "12 sports",
    "13 U.S. politics and elections", "14 weather, climate and disasters", "15 health", "16 law, courts and regulation",
    "17 outages and cyber", "18 disclosure and anomalies", "19 science and space", "20 entertainment and culture markets", "21 uncategorised",
]
DOMAIN_RULES = [  # same order and patterns as Get-Domain in run_msi.ps1, plus election/politics
    (14, r"^M \d+\.\d+ - |^volcano alert:"),  # USGS quake / volcano wire titles: disasters, before any country-name rule
    (5, r"iran|israel|ukrain|russia|\bwar\b|missile|gaza|venezuela|greenland|border|ceasefire|\bnato\b|military|attack|troops|diplomat|hezbollah|houthi|strike"),
    (1, r"bitcoin|crypto|ethereum|stablecoin|blockchain|coinbase|token"),
    (2, r"\bstocks?\b|\bmarkets?\b|\bfed\b|federal reserve|inflation|jobs report|treasury|interest rate|economy|payroll|dow |nasdaq|central bank"),
    (3, r"openai|anthropic|artificial intelligence|\bai\b|chatgpt|claude|chip|data center|cloud computing"),
    (4, r"\boil\b|energy|power grid|electricity|solar|nuclear|gas prices|battery|lithium|brent"),
    (6, r"company|business|earnings|merger|layoff|\bceo\b|launches|revenue|acquisition"),
    (13, r"election|midterm|congress|senate|white house|trump|democrat|republican|poll"),
    (17, r"hack|cyber|outage|breach|ransomware|internet down|cloudflare"),
    (14, r"weather|storm|hurricane|flood|wildfire|earthquake|volcano|climate|tornado|tsunami"),
    (15, r"health|virus|outbreak|\bfda\b|vaccine|hospital|drug approval|\bwho\b|ebola|measles"),
    (16, r"court|judge|lawsuit|ruling|regulation|\bsec\b|\bfcc\b|bill signed"),
    (19, r"nasa|\bspace\b|rocket|satellite|astronom|planet"),
    (12, r"\bsport|\bnfl\b|\bnba\b|\bmlb\b|\bnhl\b|soccer|world cup|olympic"),
    (20, r"\bfilm\b|movie|music|album|box office|streaming|actor|award"),
    (8, r"supply chain|shipping|freight|\bfood\b|grain|\bport\b|factory|housing"),
    (7, r"migration|prices|cost of living|population|culture"),
]

# ---- safety hook -----------------------------------------------------------------------------------------------
SAFETY = [
    # 11/18: "health threats of chemicals found everywhere" (Japan Times science story) matched "threat"; skip "health threat".
    # 11/9: bare "chemical" flagged business news (Mitsui Chemicals takeover). Keep weapons, attacks and accidents.
    ("chemical", r"\bchemical\w*\b.{0,60}\b(weapon|attack|strike|agent|nerve|gas|sarin|chlorine|mustard|spill|leak|release|explosion|blast|fire|toxic|poison|warfare|(?<!health )threat|evacuat|emergency|alert)"
                 r"|\b(weapon|attack|strike|agent|nerve|gas|sarin|chlorine|mustard|spill|leak|release|explosion|blast|fire|toxic|poison|warfare|(?<!health )threat|evacuat|emergency|alert)\w*\b.{0,60}\bchemical"),
    ("biological", r"\bbiological|\bbioweapon|\bbio-?terror|\banthrax\b"),
    # 11/5: bare "nuclear" flagged cost/diplomacy stories (Fukushima bill, Iran proposals). Keep anything that reads as a
    # threat or an accident: weapons, strikes, tests, launches, leaks, radiation, alerts, attacks on plants.
    ("nuclear", r"\bnuclear\b.{0,60}\b(weapon|warhead|bomb|strike|attack|test|missile|launch|threat|escalat|doctrine|drill|mobiliz|explosion|blast|leak|meltdown|radiation|alert|emergency|shell|drone)"
                r"|\b(weapon|warhead|bomb|strike|attack|test|missile|launch|threat|escalat|doctrine|drill|mobiliz|explosion|blast|leak|meltdown|radiation|alert|emergency|shell|drone)\w*\b.{0,60}\bnuclear\b"),
    ("radiological", r"\bradiological|\bradiation (leak|release|alert)"),
    ("WMD", r"\bwmd\b|weapons? of mass destruction"),
    ("dirty bomb", r"dirty bomb"),
    ("DHS/NTAS bulletin", r"\bntas\b|national terrorism advisory|\bdhs\b.{0,40}\b(bulletin|advisory|alert)|\b(bulletin|advisory|alert)\b.{0,40}\bdhs\b"),
    ("attack on US soil", r"attacks? on (the )?(u\.?s\.?|american|united states|homeland)( soil| mainland| territory)|(u\.?s\.?|american|united states) (soil|homeland) (attack|strike)|attack(s|ed)? (in|on) the homeland|homeland attack|terror(ist)? attack in (the )?(u\.?s\.?|united states)"),
    # 12/28 (Claude): the US strike on Cuba (2 AM) never reached the safety twin; box 3 "a NEW place" needs US strikes on a country flagged too.
    ("US strike on another country", r"\b(u\.?s\.?|united states|american|pentagon|trump|hegseth|southcom|centcom)\b.{0,60}\b(strikes?|struck|bomb(s|ed|ing)?|airstrikes?|attack(s|ed)?)\b.{0,60}\b(cuba|havana|venezuela|caracas|mexico|panama|colombia|nicaragua|greenland|north korea|china|russia|iran|iraq|syria|yemen|lebanon|somalia|libya)\b"
                                     r"|\b(cuba|havana|venezuela|caracas|mexico|panama|colombia|nicaragua|greenland|north korea|china|russia)\b.{0,60}\b(u\.?s\.?|american|united states)\b.{0,20}\b(strikes?|struck|airstrikes?|attack)"),
    ("Indiana/Midwest evacuation or shelter", r"(indiana|midwest|fort wayne|indianapolis|ohio|michigan|illinois|chicago|kentucky|wisconsin).{0,80}(evacuat|shelter[- ]in[- ]place|take shelter|shelter order)|(evacuat|shelter[- ]in[- ]place|take shelter|shelter order).{0,80}(indiana|midwest|fort wayne|indianapolis|ohio|michigan|illinois|chicago|kentucky|wisconsin)"),
]

STOP = set("the a an of to in on for and or at by with from as is are was were be been it its this that after over into new says say said".split())


def load_env(name):
    try:
        for line in open(os.path.expanduser("~/.secrets/keys.env"), encoding="utf-8-sig"):
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return None


def canon_url(u):
    try:
        p = urlsplit(u.strip())
        host = p.netloc.lower()
        host = host[4:] if host.startswith("www.") else host
        q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid", "cmp", "ocid", "ref", "taid"))]
        return urlunsplit((p.scheme.lower(), host, p.path.rstrip("/"), urlencode(q), ""))
    except Exception:
        return u.strip()


def tokens(t):
    # 12/2: any script's letters, not only a-z (same result for English). With a-z only, two different Chinese or Arabic
    # headlines that share just "2026" looked identical and the second was dropped as a duplicate.
    return {w for w in re.findall(r"[^\W_]+", t.lower()) if w not in STOP and len(w) > 1}


def similar(a, b):
    return similar_t(tokens(a), tokens(b))


def similar_t(ta, tb):
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= 0.7 or (min(len(ta), len(tb)) >= 5 and len(ta & tb) / min(len(ta), len(tb)) >= 0.9)


def domain_of(title):
    for n, pat in DOMAIN_RULES:
        if re.search(pat, title, re.I):
            return DOMAINS[n - 1]
    return DOMAINS[20]


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\[\d+\]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def parse_date(s, naive_tz=timezone.utc):
    """naive_tz: the zone to assume when a date carries none (UTC unless the feed says otherwise, e.g. RBI = IST)."""
    if not s:
        return None
    s = s.strip()
    try:
        # 12/2: "+09:00" in a mail-style date (Korea Herald) was silently dropped and read as UTC; "+0900" parses right
        d = parsedate_to_datetime(re.sub(r"\s([+-]\d\d):(\d\d)$", r" \1\2", s))
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            try:   # 12/2: News24 writes "Wednesday Dec 02 2026 20:42:23" (UTC, checked against Google News)
                d = datetime.strptime(s, "%A %b %d %Y %H:%M:%S")
            except Exception:
                return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=naive_tz)
    return d.astimezone().replace(tzinfo=None)


def cap_title(title, kids):
    """12/11: NWS alert titles read "Flood Warning issued December 10 at 8:04PM EST by NWS Melbourne FL": the office, never the
    place. Lead with the event, the river when the summary names one, and the counties; keep the office. The issue time is left
    out on purpose (the item keeps its publish time) so a reissue of the same alert gets the same title and is caught as a repeat.
    The office goes right after the event, never at the end: the SAFETY rules need "evacuat"/"shelter" within 80 characters of
    "Indiana"/"Chicago", and a long county list must not push the office out of reach (checker found this, 12/11).
    Two alerts for the same river (or, with no river, the same counties) from one office get one title and merge on purpose.
    Returns None when there is no place to add; the caller then keeps the original title and the normal fuzzy dedupe."""
    event = clean(kids["event"].text) if "event" in kids and kids["event"].text else title.split(" issued ")[0].strip()
    area = clean(kids["areaDesc"].text or "")
    if len(area) > 80:
        cut = area[:80]
        cut = cut.rsplit(";", 1)[0] if ";" in cut else cut.rsplit(" ", 1)[0].rstrip(",")
        area = cut + "; and more"
    summ = clean(kids["summary"].text) if "summary" in kids and kids["summary"].text else ""
    # River names: NWS river warnings say "... St Johns River Near Sanford affecting Seminole County"; flash/dam-release
    # warnings say "Flooding of the Gila River" or "across the Salt River". The second form only for flood events.
    rivers = re.findall(r"(?:\.\.\.|\.)\s+([A-Z][^.]{2,70}?) affecting ", summ)
    if not rivers and "flood" in event.lower():
        rivers = re.findall(r"\b(?:of|across|along|on) the ((?:[A-Z][\w'.-]*\s){1,4}(?:River|Creek|Wash|Bayou|Fork|Slough|Canal))\b", summ)
    rivers = list(dict.fromkeys(r.strip() for r in rivers))
    m = re.search(r"\b(?:by|from) (NWS [A-Z][\w/.-]*(?: [\w/.-]+)*?)(?: on |\.|$)", title)
    office = m.group(1).strip() if m else ""
    if rivers:
        where = f"{rivers[0]}{' and other rivers' if len(rivers) > 1 else ''}" + (f" ({area})" if area else "")
    else:
        where = area
    if not where:
        return None
    status = re.search(r"has (been replaced|been cancell?ed|expired)", title)
    head = f"{event} ({office})" if office else event
    return f"{head}: {where}" + (f", {status.group(1).replace('been ', '')}" if status else "")


def read_feed(name, url, cls, timeout=20, naive_tz=timezone.utc):
    # 12/11: science.nasa.gov feeds ship '...apod/"xmlns:media=...' (no space between two attributes), which a strict XML parser
    # rejects. A space after a closing quote is always valid, so put one back before any glued-on xmlns.
    root = ET.fromstring(re.sub(rb'"(xmlns:)', rb'" \1', fetch(url, timeout=timeout)))
    out = []
    for node in root.iter():
        tag = node.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        kids = {}
        for c in node:
            kids.setdefault(c.tag.split("}")[-1], c)
        title = clean(kids["title"].text if "title" in kids else "")
        link = ""
        if "link" in kids:
            link = (kids["link"].text or "").strip() or kids["link"].attrib.get("href", "")
        if not link and "guid" in kids and (kids["guid"].text or "").startswith("http"):
            link = kids["guid"].text.strip()
        if not title or not link.startswith("http"):
            continue
        if re.search(r"nasa\.gov/.*(?:-stem|learning-resources)/", link):   # 12/11: NASA classroom pages re-dated as new, not news
            continue
        d = None
        for k in ("pubDate", "published", "updated", "date"):
            if k in kids:
                d = parse_date(kids[k].text, naive_tz)
                if d:
                    break
        cap = False   # 12/11: an NWS CAP alert (flood warnings, extreme alerts) whose title got its place added
        if "areaDesc" in kids:
            new = cap_title(title, kids)
            if new:
                title, cap = new, True
        src = name
        if "source" in kids and (kids["source"].text or "").strip():  # Google News carries the real outlet
            src = f"{kids['source'].text.strip()} via {name}"
            title = re.sub(r"\s+-\s+" + re.escape(kids["source"].text.strip()) + r"$", "", title)
        out.append({"title": title, "url": link, "source": src, "cls": cls, "pub": d, **({"cap": True} if cap else {})})
    return out


def feed_jobs(every=False):
    """Both feed lists as one list of dicts, old set first. Returns (jobs, n_waiting). To keep Google News calls near the old
    set's level (AP and Reuters come through it and must not be rate-limited), East's Google News feeds take turns: the slow
    official ones every 3 hours (00, 03 ... 21), the rest every 2 hours, half on even hours and half on odd; the 3:28 run just
    before the 3:45 writer checks all of them. Every item is still seen: the feed window is 6 hours. every=True (dry run) too."""
    jobs = [{"name": n, "url": u, "cls": c, "east": False, "tz": timezone.utc} for n, u, c in FEEDS]
    waiting, turn = 0, 0
    for ix, (n, u, c, where, lang, flags) in enumerate(FEEDS_EAST):
        fl = flags.split()
        if "news.google.com/" in u:
            due = NOW.hour % 3 == 0 if "slow" in fl else (NOW.hour + turn) % 2 == 0
            turn += "slow" not in fl
            if not (due or every or NOW.hour == 3):
                waiting += 1
                continue
        tz = timezone.utc
        for f in fl:
            m = re.match(r"tz=([+-])(\d\d):(\d\d)$", f)
            if m:
                tz = timezone((1 if m.group(1) == "+" else -1) * timedelta(hours=int(m.group(2)), minutes=int(m.group(3))))
        region, _, place = where.partition(" / ")
        jobs.append({"name": n, "url": u, "cls": c, "east": True, "tz": tz, "region": region, "place": place or region,
                     "lang": lang, "state": "state" in fl, "ix": ix})
    for j in jobs:
        j["timeout"] = GN_TIMEOUT if "news.google.com/" in j["url"] else 20
    return jobs, waiting


def fetch_all(jobs):
    """[(items or None, error or None)] in the same order as jobs. The feeds are fetched side by side (waiting on the network,
    not the CPU). Google News feeds go one at a time with GN_GAP_S between them, in list order (old set first); a 429 gets
    one retry, and after a second 429 the rest of Google News is skipped for this run instead of hammering it. One bad feed
    never stops the others."""
    res = [None] * len(jobs)

    def one(k):
        j = jobs[k]
        try:
            res[k] = (read_feed(j["name"], j["url"], j["cls"], timeout=j["timeout"], naive_tz=j["tz"]), None)
        except Exception as e:
            res[k] = (None, str(e)[:80])

    gn = [k for k, j in enumerate(jobs) if "news.google.com/" in j["url"]]

    def google_line():
        hit, t0 = None, time.time()
        for n, k in enumerate(gn):
            if not hit and time.time() - t0 > GN_LINE_BUDGET_S:
                hit = f"the Google News line ran past {GN_LINE_BUDGET_S} s"
            if hit:
                res[k] = (None, f"skipped: {hit} earlier this run")
                continue
            if n:
                time.sleep(GN_GAP_S)
            one(k)
            if res[k][1] and "429" in res[k][1]:   # one 429 can be a blip (12/2 19:28: Reuters and World got one, AP and ISW
                time.sleep(8)                      # did not): wait and try once more; a second 429 ends the line for this run
                one(k)
                if res[k][1] and "429" in res[k][1]:
                    hit = "Google News answered 429 twice"

    gs = set(gn)
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(google_line)] + [ex.submit(one, k) for k in range(len(jobs)) if k not in gs]
        for f in futs:
            f.result()
    return res


# ---- Perplexity ------------------------------------------------------------------------------------------------
PPLX_Q = ("List the most important NEW world, US and public-safety news from the last 3 hours (include any report of chemical, "
          "biological, nuclear or radiological weapons or attacks, and any terror or emergency alert, even if disputed). "
          "Answer ONLY with lines in this exact form, one story per line, up to 10 lines, newest first:\n"
          "- [HH:MM UTC] [observed|claim] [official|press|solo|social] what happened in one plain sentence - source URL - money: none\n"
          "observed = a primary source said or did it; claim = asserted but unconfirmed. Every line needs a real source URL. "
          "No intro, no summary, no headings.")
LINE = re.compile(r"^-\s*\[[^\]]*\]\s*\[(observed|claim)\]\s*\[(official|press|solo|social)\]\s*(.+?)\s+[-\u2014\u2013]\s+(https?://\S+?)\s+[-\u2014\u2013]\s+money:", re.I)


def perplexity(state, force=False):
    """Returns (items, cost, note). Respects the monthly cap and the every-3-hours rule."""
    month = NOW.strftime("%Y-%m")
    spent = sum(c["cost"] for c in state.get("pplx", []) if c["ts"].startswith(month))
    if not force:
        if NOW.hour % 3 != 0:
            return [], 0.0, "Perplexity not due this hour"
        last = state.get("pplx", [])[-1:] or [{"ts": "2000-01-01T00:00"}]
        if datetime.fromisoformat(last[0]["ts"]) > NOW - timedelta(hours=2, minutes=30):
            return [], 0.0, "Perplexity already asked within 2.5 hours"
    if spent >= PPLX_MONTH_CAP:
        return [], 0.0, f"Perplexity monthly cap reached (${spent:.2f} of ${PPLX_MONTH_CAP:.2f}); skipped"
    k = load_env("PERPLEXITY_API_KEY")
    if not k:
        return [], 0.0, "PERPLEXITY_API_KEY missing"
    body = {"model": "sonar", "search_recency_filter": "day",
            "messages": [{"role": "system", "content": "You are a wire-service news desk. Follow the output format exactly."},
                         {"role": "user", "content": f"Now is {NOW.strftime('%Y-%m-%d %H:%M')} America/Indiana/Indianapolis. " + PPLX_Q}]}
    req = urllib.request.Request("https://api.perplexity.ai/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + k, "Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=120))
    cost = ((d.get("usage") or {}).get("cost") or {}).get("total_cost")
    if cost is None:
        cost = 0.008  # conservative estimate if the API omits it
    state.setdefault("pplx", []).append({"ts": NOW.strftime("%Y-%m-%dT%H:%M"), "cost": float(cost)})
    text = d["choices"][0]["message"]["content"]
    items = []
    for ln in text.splitlines():
        m = LINE.match(ln.strip())
        if m:
            items.append({"title": clean(m.group(3)), "url": m.group(4).rstrip(").,"), "source": "Perplexity (" + urlsplit(m.group(4)).netloc.replace("www.", "") + ")",
                          "cls": m.group(2).lower(), "label": m.group(1).lower(), "pub": None, "pplx": True})
    return items, float(cost), f"Perplexity asked: {len(items)} lines, ${cost:.4f}"


# ---- storage ---------------------------------------------------------------------------------------------------
def jl_path(day):
    return os.path.join(WIRE, f"{day}.jsonl")


def load_items(day):
    p = jl_path(day)
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    return out


def render(day, items, notes, fails):
    by, east = {}, {}
    for it in items:
        if it.get("set") == "east":
            east.setdefault(it.get("region") or "Other", []).append(it)
        else:
            by.setdefault(it["domain"], []).append(it)
    n_src = len({i["source"] for i in items})
    n_east = sum(len(v) for v in east.values())
    out = [f"# wire capture — {day}",
           f"Writer: wire | Model: RSS/Atom + Perplexity Sonar, rolling (hourly feeds, Perplexity every 3h) | Time: {NOW.strftime('%H:%M')} (last update) | Window: whole local day, new stories only | Sources: {n_src} different outlets/feeds",
           "Status: " + ("substantive" if len(items) >= 12 else "thin" if items else "unavailable"),
           "Times below are when the wire FIRST SAW the story, not when it happened. Labels: press items are [claim] unless an official source; "
           "Perplexity lines keep Perplexity's own observed/claim label.",
           f"East set (added 12/2, First Light's beat: Asia, the Middle East, Russia and Central Asia, Africa, Oceania): {n_east} items today from "
           f"{len(FEEDS_EAST)} Eastern feeds, under the '## East - <region>' headings after the topic sections. Each line carries [place · language]; "
           "headlines stay in their own language (zh Chinese, ja Japanese, ar Arabic, ru Russian, fa Farsi, hi Hindi, ur Urdu, fr French, sw Swahili). "
           "[state media] = a government-run outlet: official for what that government says about itself, a claim on anything else.", ""]
    for dom in DOMAINS:
        if dom in by:
            out.append(f"## {dom}")
            for it in sorted(by[dom], key=lambda x: x["seen"]):
                out.append(f"- [{it['seen']} local] [{it['label']}] [{it['cls']}] {it['title']} — {it['source']} — {it['url']} — money: none")
            out.append("")
    for reg in EAST_REGIONS + sorted(set(east) - set(EAST_REGIONS)):
        if reg in east:
            out.append(f"## East - {reg}")
            for it in sorted(east[reg], key=lambda x: x["seen"]):
                tag = " · ".join([it.get("place") or reg, it.get("lang") or "?"] + (["state media"] if it.get("state_media") else []))
                out.append(f"- [{it['seen']} local] [{it['label']}] [{it['cls']}] [{tag}] {it['title']} — {it['source']} — {it['url']} — money: none")
            out.append("")
    out += ["## Persistence", "Rolling wire: a story already in today's or yesterday's wire is not added again.", "",
            "## Silences", "Stories no feed or Perplexity question surfaced in the window do not appear here.", "",
            "## Could not see"]
    out += [f"- {f}" for f in fails] or ["- No feed failed on the last run."]
    out += [f"- {n}" for n in notes]
    return "\n".join(out) + "\n"


def safety_hits(title):
    return [lab for lab, pat in SAFETY if re.search(pat, title, re.I)]


def mailbox(to, subject, body):
    try:
        r = subprocess.run([sys.executable, MAILBOX, "send", "--from", "wire", "--to", to, "--subject", subject[:120], "--body", body],
                           capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


SYN = {"dc": "washington", "d.c": "washington", "us": "america", "u.s": "america", "american": "america",
       "iranian": "iran", "tehran": "iran", "russian": "russia", "moscow": "russia", "chinese": "china", "beijing": "china"}


def norm(words):
    """11/17: 'plan'/'plans' and 'DC'/'Washington' must match, or follow-ups slip through as new alerts."""
    out = set()
    for w in words:
        w = SYN.get(w, w)
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return out


def is_followup(it, log):
    """Same safety words as an alert in the last FOLLOWUP_H hours AND 2+ shared content words (normalized; not the
    safety words). A match also folds the follow-up's words into that story, so the story's word set grows with it."""
    hits = set(it["alert_hits"])
    skip = {w for h in hits for w in h.split()}
    mine = norm(tokens(it["title"]) - skip)
    for a in log:
        if set(a["hits"]) == hits and len(mine & (norm(a["words"]) - skip)) >= 2:
            a["words"] = sorted(set(a["words"]) | mine)
            return a
    return None


def alert(new_items, send=True, state=None):
    state = state if state is not None else {}
    cut = (NOW - timedelta(hours=FOLLOWUP_H)).isoformat(timespec="minutes")
    log = [a for a in state.get("alert_log", []) if a["t"] >= cut]
    pending = [f for f in state.get("followups", []) if f["t"] >= cut]
    cands = []
    for it in new_items:
        hits = safety_hits(it["title"])
        if not hits:
            continue
        pub = it.get("pub_dt")
        if pub and pub < NOW - timedelta(hours=ALERT_WINDOW_H):
            continue
        it["alert_hits"] = hits
        cands.append(it)
    sent = 0
    fresh = []
    for it in cands:
        first = is_followup(it, log)
        if first:
            pending.append({"t": NOW.isoformat(timespec="minutes"), "first": first["title"][:90],
                            "line": f"- [{it['seen']}] {it['title']} - {it['source']} - {it['url']}"})
            it["alerted"] = "followup"
        else:
            fresh.append(it)
            log.append({"t": NOW.isoformat(timespec="minutes"), "hits": it["alert_hits"], "title": it["title"], "words": sorted(tokens(it["title"]))})
    cands = fresh
    last_fu = state.get("followup_sent", "")
    if pending and last_fu < (NOW - timedelta(hours=3)).isoformat(timespec="minutes"):
        body = ("Follow-up reports on stories ALREADY flagged (no new story; Satya decides the level). Grouped so each story "
                "alerts once:" + chr(10) + chr(10).join(f"{f['line']}  (follows: {f['first']})" for f in pending))
        ok = (not send) or (mailbox("satya-twin", f"WIRE follow-ups: {len(pending)} more reports on flagged stories", body) &
                            mailbox("claude", f"WIRE follow-ups: {len(pending)} more reports on flagged stories", body))
        if ok:
            state["followup_sent"], pending = NOW.isoformat(timespec="minutes"), []
    state["alert_log"], state["followups"] = log, pending
    individual, rest = cands[:ALERT_MAX_INDIVIDUAL], cands[ALERT_MAX_INDIVIDUAL:]
    for it in individual:
        subj = f"WIRE: {', '.join(it['alert_hits'])} - {it['title'][:70]}"
        body = (f"Rolling wire item first seen {it['seen']} local, {DAY}. Matched: {', '.join(it['alert_hits'])}.\n"
                f"Headline: {it['title']}\nSource: {it['source']} ({it['cls']}, labelled {it['label']})\nLink: {it['url']}\n"
                f"File: watch/wire/{DAY}.md. Keyword match only: Satya decides the level; the wire has NOT touched the safety signal.")
        ok = (not send) or (mailbox("satya-twin", subj, body) & mailbox("claude", subj, body))
        it["alerted"] = bool(ok)
        sent += 1 if ok else 0
    if rest:
        body = "More wire items matched the safety words this run (individual-note limit reached). Nothing dropped:\n" + "\n".join(
            f"- [{i['seen']}] {', '.join(i['alert_hits'])}: {i['title']} — {i['source']} — {i['url']}" for i in rest)
        ok = (not send) or (mailbox("satya-twin", f"WIRE rollup: {len(rest)} more safety-word items", body) & mailbox("claude", f"WIRE rollup: {len(rest)} more safety-word items", body))
        for i in rest:
            i["alerted"] = bool(ok)
    return len(cands), sent


def git(*a):
    """Retries while another desk holds the index lock; a timeout comes back as a failed result instead of raising (11/19)."""
    for _ in range(6):
        try:
            r = subprocess.run(["git", *a], cwd=WATCH, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(a, 124, "", f"git {a[0]} timed out after 120s")
        if r.returncode == 0 or "index.lock" not in (r.stderr or ""):
            return r
        __import__("time").sleep(10)
    return r


def push(day):
    try:
        git("pull", "--rebase", "--autostash", "-q")
        a = git("add", "--", "wire")
        if a.returncode != 0:   # 11/19: a corrupt object made add fail and this used to say "nothing new to commit" for 10 hours
            return "ADD FAILED: " + a.stderr.strip()[:200]
        if git("diff", "--cached", "--quiet", "--", "wire").returncode != 0:
            c = git("commit", "-q", "-m", f"watch: wire {day} {NOW.strftime('%H:%M')}", "-m", "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "--", "wire")
            if c.returncode != 0:
                return "COMMIT FAILED: " + ((c.stderr or c.stdout) or "").strip()[:200]
            r = git("push", "-q")
            return "pushed" if r.returncode == 0 else "PUSH FAILED: " + r.stderr.strip()[:200]
        return "nothing new to commit"
    except Exception as e:
        return f"git error: {e}"


def main():
    t0 = time.time()
    args = set(sys.argv[1:])
    dry = "--dry-run" in args   # 12/2: test mode. Reads the real wire and state, writes only to the --out folder.
    out_dir = next((a.split("=", 1)[1] for a in args if a.startswith("--out=")), os.path.join(tempfile.gettempdir(), "wire-dry-run"))
    if dry:
        args |= {"--no-perplexity", "--no-push"}
        os.makedirs(out_dir, exist_ok=True)
    else:
        os.makedirs(WIRE, exist_ok=True)
    state = {}
    try:
        state = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        pass
    today = load_items(DAY)
    known = today + load_items(YDAY)
    seen_urls = {canon_url(i["url"]) for i in known}
    title_toks = [tokens(i["title"]) for i in known]   # tokenised once (was re-tokenised for every candidate)
    first_run_today = not today

    jobs, gn_waiting = feed_jobs(every=dry)
    results = fetch_all(jobs)
    cand, fails, east_lists, east_undated, east_pages = [], [], [], 0, 0
    for j, (got, err) in zip(jobs, results):
        if err is not None:
            fails.append(f"{j['name']}: {err}")
            continue
        label = "observed" if j["cls"] == "official" else "claim"
        if not j["east"]:
            recent = [g for g in got if g["pub"] is None or g["pub"] >= NOW - timedelta(hours=FEED_WINDOW_H)]
            recent.sort(key=lambda g: g["pub"] or NOW, reverse=True)
            for g in recent[:USGS_CAPS.get(j["name"], PER_FEED_CAP)]:
                g["label"] = label
                cand.append(g)
            continue
        east_undated += sum(1 for g in got if g["pub"] is None)
        # a Google News hit on a section or author page has no headline ("- African Union" once the outlet is cut off)
        got = [g for g in got if g["title"].strip(" -|\u2013\u2014").lower() not in ("", g["source"].split(" via ")[0].strip().lower())]
        if "news.google.com/" in j["url"]:
            n0 = len(got)
            got = [g for g in got if not gn_page_name(g["title"])]
            east_pages += n0 - len(got)
        recent = [g for g in got if g["pub"] is not None and g["pub"] >= NOW - timedelta(hours=FEED_WINDOW_H)]
        recent.sort(key=lambda g: g["pub"], reverse=True)
        for g in recent[:EAST_PER_FEED_CAP]:
            g.update(label=label, east=j)
            outlet, via, rest = g["source"].partition(" via ")
            if via and not re.search(r"[A-Za-z]", outlet):   # "وكالة الأنباء السعودية via ...": add the feed's own name so the
                g["source"] = f"{outlet} ({j['name'].replace(' (via Google News)', '')}) via {rest}"   # outlet counts on the must-cover list
        east_lists.append(recent[:EAST_PER_FEED_CAP])

    # 12/11: USGS volcano alerts and NOAA river-flood gauges (JSON). usgs_extra never raises; a failure is just a line in fails.
    try:
        import usgs_extra
        for fn in (usgs_extra.volcanoes, usgs_extra.river_floods):
            got, err = fn(fetch, NOW)
            if err:
                fails.append(err)
            for g in got:
                g["label"] = "observed"
                cand.append(g)
    except Exception as e:
        fails.append(f"usgs_extra: {str(e)[:80]}")

    notes, cost = [], 0.0
    if "--no-perplexity" not in args:
        try:
            pit, cost, note = perplexity(state, force="--force-perplexity" in args)
            cand += pit
            notes.append(note)
        except Exception as e:
            notes.append(f"Perplexity failed: {str(e)[:100]}")

    def fresh(g):
        cu, tk = canon_url(g["url"]), tokens(g["title"])
        if cu in seen_urls:
            return False
        # 12/11: alerts from one NWS office share most of their words (St Johns River near Sanford vs near Deland), so the fuzzy
        # match would drop real, separate warnings. A CAP alert is a repeat only when its title is the same word for word.
        if (tk in title_toks) if g.get("cap") else any(similar_t(tk, t) for t in title_toks):
            return False
        seen_urls.add(cu)
        title_toks.append(tk)
        return True

    def item(g):
        it = {"seen": NOW.strftime("%H:%M"), "title": g["title"], "source": g["source"], "url": g["url"], "cls": g["cls"], "label": g["label"],
              # 12/11: an NWS alert is always section 14, even when a place name ("Russian River", "Chippewa") matches an earlier rule
              "domain": DOMAINS[13] if g.get("cap") else domain_of(g["title"]), "pplx": bool(g.get("pplx")), "pub": g["pub"].isoformat(timespec="minutes") if g.get("pub") else None}
        j = g.get("east")
        if j:
            it.update({"set": "east", "region": j["region"], "place": j["place"], "lang": j["lang"]})
            if j["state"]:
                it["state_media"] = True
        it["pub_dt"] = g.get("pub")
        return it

    new = [item(g) for g in cand if fresh(g)]
    # East after the old set, so nothing the old set already carries changes. Round-robin across East feeds, one item per feed
    # per round, starting at the feed after the last one served (wire_state "east_next"), so a busy wire (Xinhua, Yonhap,
    # TASS) cannot fill East's share alone and no feed waits more than a few runs. Over the cap = left for the next run
    # (still in its feed's newest few inside the 6-hour window), not written anywhere.
    east_lists = [lst for lst in east_lists if lst]
    rr = []
    if east_lists:
        nxt = state.get("east_next", 0) if isinstance(state.get("east_next"), int) else 0
        k0 = next((k for k, lst in enumerate(east_lists) if lst[0]["east"]["ix"] >= nxt), 0)
        order = east_lists[k0:] + east_lists[:k0]
        rr = [lst[r] for r in range(EAST_PER_FEED_CAP) for lst in order if r < len(lst)]
    n_east, east_held = 0, 0
    for g in rr:
        if n_east >= EAST_RUN_CAP:
            east_held += canon_url(g["url"]) not in seen_urls
            continue
        if fresh(g):
            new.append(item(g))
            n_east += 1
            state["east_next"] = (g["east"]["ix"] + 1) % len(FEEDS_EAST)
    if east_held:
        notes.append(f"East share full ({EAST_RUN_CAP} this run): about {east_held} more East items wait for the next run")
    if east_undated:
        notes.append(f"{east_undated} undated East items skipped (an undated item would come back as new every two days)")
    if east_pages:
        notes.append(f"{east_pages} East Google News hits were section or author pages, not stories, and were skipped")

    n_alert, n_sent = (0, 0)
    if new and "--no-alerts" not in args:
        if dry:   # count what WOULD alert, on a copy of the state: no mailbox note, nothing remembered
            n_alert, n_sent = alert(new, send=False, state=copy.deepcopy(state))
        else:
            n_alert, n_sent = alert(new, state=state)
    for it in new:
        it.pop("pub_dt", None)
        it.pop("alert_hits", None)

    all_today = today + new
    if dry:
        open(os.path.join(out_dir, f"{DAY}.md"), "w", encoding="utf-8").write(render(DAY, all_today, notes, fails))
        with open(os.path.join(out_dir, f"{DAY}-new.jsonl"), "w", encoding="utf-8") as f:
            for it in new:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        dry_report(jobs, results, new, all_today, fails, notes, n_alert, east_held, out_dir, time.time() - t0)
        return
    if new or not os.path.exists(os.path.join(WIRE, f"{DAY}.md")):
        with open(jl_path(DAY), "a", encoding="utf-8") as f:
            for it in new:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        open(os.path.join(WIRE, f"{DAY}.md"), "w", encoding="utf-8").write(render(DAY, all_today, notes, fails))
    state["pplx"] = [c for c in state.get("pplx", []) if c["ts"] >= (NOW - timedelta(days=62)).strftime("%Y-%m-%d")]
    json.dump(state, open(STATE, "w", encoding="utf-8"))

    t_feeds = time.time() - t0
    try:   # must-cover list (11/6): always fresh next to the wire; the hourly push below carries it
        import build_top
        build_top.build(DAY)
    except Exception as e:
        notes.append(f"build_top failed (the 3:33 task retries): {e}")
    status = "no push" if "--no-push" in args else push(DAY)
    # A failed add/commit/push used to sit in wire_runs.log where nobody looked (11/18 22:28 -> 10 silent hours). Tell Claude,
    # once per day per kind, so it can be fixed the same hour. The 3 AM source gate also catches it before the show.
    kind = status.split(":")[0]
    if kind in ("ADD FAILED", "COMMIT FAILED", "PUSH FAILED") or status.startswith("git error"):
        flag = os.path.join(WATCH, "collectors", f".wire-alert-{DAY}-{kind.split()[0].lower()}")
        if not os.path.exists(flag) and mailbox("claude", f"WIRE git problem: {kind}", f"The hourly wire run at {NOW:%H:%M} could not save to GitHub:\n{status}\n\n"
                                         "Until this is fixed, nothing new in the watch repo reaches GitHub (the 3:45 cloud news writer reads it). "
                                         "Check Projects/watch with git status / git fsck. Log: collectors/wire_runs.log"):
            with open(flag, "w", encoding="utf-8") as fh:
                fh.write(status)
    month_spend = sum(c["cost"] for c in state.get("pplx", []) if c["ts"].startswith(NOW.strftime("%Y-%m")))
    n_east_day = sum(1 for i in all_today if i.get("set") == "east")
    msg = (f"{NOW:%Y-%m-%d %H:%M} wire: {len(new)} new items (day total {len(all_today)}), east {n_east} new (day {n_east_day}, held {east_held}), "
           f"feeds failed {len(fails)}/{len(jobs)}, safety matches {n_alert} (notes sent {n_sent}), perplexity cost ${cost:.4f} "
           f"(month ${month_spend:.3f}), {status}, {t_feeds:.0f}s feeds + {time.time() - t0 - t_feeds:.0f}s top/push")
    print(msg)
    for f in fails:
        print("  feed fail:", f)
    for n in notes:
        print("  ", n)
    print(f"   {gn_waiting} East Google News feeds sat this hour out (they take turns; the 6-hour window still covers them)")
    try:
        open(os.path.join(WATCH, "collectors", "wire_runs.log"), "a", encoding="utf-8").write(msg + "\n")
    except OSError:
        pass


def dry_report(jobs, results, new, all_today, fails, notes, n_alert, east_held, out_dir, secs):
    east_new = [i for i in new if i.get("set") == "east"]
    print(f"DRY RUN {NOW:%Y-%m-%d %H:%M} ({secs:.0f}s): nothing written to wire/ or wire_state.json, no notes sent, no push.")
    print(f"  new items: {len(new)} ({len(new) - len(east_new)} old set, {len(east_new)} East); East over its share, held: about {east_held}")
    print("  (a dry run checks every East feed; a normal run lets East's Google News feeds take turns, every 2 or 3 hours)")
    print(f"  safety-word matches that WOULD alert: {n_alert}")
    print(f"  feeds fetched: {len(jobs)} ({sum(1 for j in jobs if j['east'])} East); failed: {len(fails)}")
    for f in fails:
        print("    fail:", f)
    for n in notes:
        print("   ", n)
    print("  East by feed (fetched / dated inside 6 h / new this run, newest-oldest publish time local):")
    for j, (got, err) in zip(jobs, results):
        if not j["east"] or err is not None:
            continue
        win = [g for g in got if g["pub"] and g["pub"] >= NOW - timedelta(hours=FEED_WINDOW_H)]
        mine = [i for i in east_new if i["source"] == j["name"] or i["source"].endswith(" via " + j["name"])]
        pubs = sorted(i["pub"] for i in mine if i["pub"])
        span = f"{pubs[-1][5:16]} .. {pubs[0][5:16]}" if pubs else "-"
        future = sum(1 for g in got if g["pub"] and g["pub"] > NOW + timedelta(minutes=10))
        print(f"    {j['region'][:12]:12} {j['name'][:46]:46} {len(got):4} {len(win):4} {len(mine):3}  {span}" + (f"  FUTURE-DATED {future}" if future else ""))
    print(f"  files: {os.path.join(out_dir, DAY + '.md')} and {DAY}-new.jsonl in the same folder")


if __name__ == "__main__":
    main()
