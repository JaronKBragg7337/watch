"""The local desk: weather, local news and events for the local desk's towns, plus a short good-news list from the wire.

Registered as Windows task "Watch Local Desk", daily 3:20 AM. Free feeds only, no keys, no logins.
Writes local/YYYY-MM-DD.md (to read) and local/YYYY-MM-DD.json (for the writer), dated America/Indiana/Indianapolis.
Every item keeps title, source, link, time, town and a school label: "ok" or "not-for-school" with the reason.
The label is deliberately strict: a news item is "ok" only when no blocked word matches AND a plainly safe topic does.
Anything unsure is "not-for-school". Nothing is dropped for its label; only exact duplicate headlines and items older
than the news window are left out, and both are counted per feed.
"about_town" is separate from the label: false means the headline does not clearly concern that town.

Usage: local_desk.py [--no-push]
"""
import html, json, os, re, subprocess, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

WATCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(WATCH, "local")
WIRE = os.path.join(WATCH, "wire")
TZ = ZoneInfo("America/Indiana/Indianapolis")
UA = "heartbeat-local-desk"
NOW = datetime.now(TZ)
DAY = NOW.strftime("%Y-%m-%d")
NEWS_DAYS = 7          # small towns publish rarely; the writer can see each item's time
EVENT_DAYS = 2         # events from today through today + 2
FORECAST_DAYS = 2      # forecast from today through today + 2


def gn(q):
    return "https://news.google.com/rss/search?q=" + quote(q + " when:7d") + "&hl=en-US&gl=US&ceid=US:en"


# about: a headline/summary must match this to count as clearly about the town. near: always about the town.
TOWNS = [
    {"town": "Fort Wayne, Indiana", "point": (41.0793, -85.1394), "tz": "America/Indiana/Indianapolis",
     "about": r"Fort Wayne|Allen County",
     "news": [("WANE 15", "https://www.wane.com/news/local-news/feed/"),
              ("21Alive News", "https://www.21alivenews.com/arc/outboundfeeds/rss/?outputType=xml"),
              ("The Journal Gazette", "https://www.journalgazette.net/search/?f=rss&t=article&c=local&l=25"),
              ("Input Fort Wayne", "https://www.inputfortwayne.com/feed/"),
              ("WBOI", "https://www.wboi.org/news.rss"),
              ("WOWO", "https://www.wowo.com/feed/"),
              ("City of Fort Wayne news", "https://www.cityoffortwayne.in.gov/RSSFeed.aspx?ModID=1&CID=All-newsflash.xml"),
              ("Google News", gn('"Fort Wayne, Indiana"'))],
     "events": [("City of Fort Wayne calendar", "https://www.cityoffortwayne.in.gov/RSSFeed.aspx?ModID=58&CID=All-calendar.xml")]},
    {"town": "Wabash, Indiana", "point": (40.7978, -85.8206), "tz": "America/Indiana/Indianapolis",
     "about": r"Wabash, Ind|Wabash, IN\b|Wabash County(?!, Ill)|\bin Wabash\b(?! (College|River|Valley))|Wabash City|North Manchester",
     "news": [("Wabash Plain Dealer", "https://www.wabashplaindealer.com/search/?f=rss&t=article&l=50"),
              ("Visit Wabash County", "https://www.visitwabashcounty.com/feed/"),
              ("Google News", gn('"Wabash, Indiana"')),
              ("Google News", gn('"Wabash County" Indiana'))],
     "events": [("Visit Wabash County events", "https://visitwabashcounty.com/event/rss/")]},
    {"town": "Clinton, Indiana", "point": (39.6567, -87.3981), "tz": "America/Indiana/Indianapolis",
     "about": r"Clinton, Ind|Clinton, IN\b|Vermillion County|South Vermillion",
     # 12/27/2026: the 12/23 show aired a Clinton, IOWA library item for Clinton, Indiana. Same-name towns elsewhere never count.
     "not": r"\bIowa\b|Clinton County|Clinton, (IA|IL|Ill|Illinois|MI|Mich|Michigan|MS|Miss|Mississippi|NC|N\.C|NJ|N\.J|OK|Okla|Oklahoma|TN|Tenn|Tennessee|MA|Mass|Massachusetts|CT|Conn|Connecticut|MD|Md|Maryland|MO|Mo|Missouri|SC|S\.C|UT|Utah|AR|Ark|Arkansas|WA|Wash|Washington|NY|N\.Y|KY|Ky|Kentucky|Ohio)\b",
     "news": [("Tribune-Star", "https://www.tribstar.com/search/?f=rss&t=article&l=50&s=start_time&sd=desc&q=%22Vermillion+County%22"),
              ("Tribune-Star", "https://www.tribstar.com/search/?f=rss&t=article&l=50&s=start_time&sd=desc&q=%22Clinton%2C+Ind%22"),
              ("MyWabashValley", "https://www.mywabashvalley.com/news/local-news/feed/"),
              ("Google News", gn('"Clinton, Indiana"')),
              ("Google News", gn('"Vermillion County" Indiana')),
              ("Google News", gn('"South Vermillion"'))],
     "events": []},   # no free public event feed found
    {"town": "Austin, Texas", "point": (30.2672, -97.7431), "tz": "America/Chicago",
     "about": r"\bAustin\b(?!,? (Minn|Peay|Butler))|Travis County",
     "news": [("KUT", "https://www.kut.org/austin.rss"),
              ("KXAN", "https://www.kxan.com/news/local/austin/feed/"),
              ("KVUE", "https://www.kvue.com/feeds/syndication/rss/news/local"),
              ("FOX 7 Austin", "https://www.fox7austin.com/rss/category/local-news"),
              ("Google News", gn('"Austin, Texas"'))],
     "events": [("University of Texas calendar", "https://calendar.utexas.edu/calendar.xml")]},
]

# ---- school label ----------------------------------------------------------------------------------------------
# Checked against headline + summary + link. First match wins. Stems are anchored at a word start.
BLOCK = [
    ("violent", r"shoot|shot\b|shots\b|gun|firearm|stab|knife|assault|attack|beat(en|ing)\b|fight|brawl|violen|abus|bomb|explos|explod|blast|"
                r"war\b|wars\b|warfare|militar|missile|drone strike|airstrike|troops|soldier|terror|hostage|kidnap|abduct|swat\b|riot|clash|"
                r"strangl|weapon|ammunition|hunting|slaughter|battle"),
    ("death", r"dead\b|deadly|death|die[sd]?\b|dying|kill|fatal|homicide|murder|manslaughter|obituar|funeral|memorial|passed away|"
              r"in memory|coroner|suicide|drown|body found|remains|victim|mourn|tribute archive|legacy \| obit|legacy\.com|cemetery|mortuary|cremation|hospice"),
    ("crime", r"crim(e|inal)|arrest|police|sheriff|deputy|deputies|officer|suspect|charge[ds]?\b|jail|prison|inmate|court|judge|jury|"
              r"trial|sentenc|convict|indict|plead|felony|theft|steal|stole|robb|burgla|fraud|scam|lawsuit|sues?\b|sued|warrant|"
              r"misconduct|incident|allowed to teach|custody|probation|trafficking|prosecut|attorney|fbi\b|ice (agent|raid)|deport|detain|detention|wanted|missing|vandal|arson|allege|accus|investigat"),
    ("injury or disaster", r"crash|collision|wreck|injur|hurt\b|hospitali|fire\b|fires\b|blaze|burn|flames|rescue|evacuat|emergency|"
                           r"bereaved|tsunami|surgery|defect|outbreak|recall|hazard|toxic|poison|collapse|tragic|tragedy|overdose|disease|cancer|virus|flu\b|covid|measles|rabies"),
    ("adult topic", r"smart recovery|recovery circle|sex|porn|nude|abortion|miscarriage|rape|molest|csam|predator|drug|cannabis|marijuana|hemp|thc\b|cocaine|meth\b|"
                    r"fentanyl|opioid|vap(e|ing)|tobacco|cigar|alcohol|beer|wine|winery|brew|liquor|bar\b|bars\b|cocktail|distill|"
                    r"casino|gambl|betting|sportsbook|lottery|lotto|jackpot|strip club|dating|lgbt|transgender|drag\b|glp-1|weight[- ]loss"),
    ("political or heated topic", r"elect|campaign|ballot|governor|gov\.|senat|congress|republican|democrat|gop\b|trump|biden|legislat|"
                                  r"lawmaker|bill\b|inaugurat|impeach|far[- ]right|state intervention|condemn|protest|rally|tariff|immigra|border|israel|gaza|ukrain|russia|iran\b|layoff|evict|homeless|"
                                  r"shut ?down|clos(es|ing|ure) (its )?doors|controvers|outrage|slam"),
    ("advertising or listing", r"how much (does|is|do)|cost in\b|best .{0,30}\bin\b|top \d+|sponsored|coupon|deals?\b|for sale|real estate|"
                               r"homes? sold|hiring|jobs? (in|near)|stacker|apply:|sells? for"),
]
BLOCK = [(why, re.compile(r"(?<![A-Za-z])(?:" + rx + ")", re.I)) for why, rx in BLOCK]
SAFE = re.compile(r"(?<![A-Za-z])(?:school|student|teacher|class(room)?\b|university|college|scholar|librar|book|reading|museum|art\b|arts\b|"
                  r"artist|music|concert|theat|choir|band\b|dance|festival|fair\b|parade|holiday|christmas|santa|lights|winter|snow|weather|"
                  r"forecast|cold\b|warm|park\b|parks\b|trail|garden|tree|nature|wildlife|bird|animal|pet\b|pets\b|dog|cat\b|cats\b|zoo|"
                  r"shelter|adopt|volunteer|donat|charit|food drive|toy drive|community|neighbo|award|honor|celebrat|anniversary|history|"
                  r"historic|science|stem\b|robot|space|invent|technology|recycl|trash|road ?work|construction|bridge|airport|transit|bus\b|"
                  r"open(s|ing)\b|grand opening|new (playground|program|center)|basketball|football|soccer|wrestling|volleyball|swim|"
                  r"hockey|baseball|softball|athlet|team|champion|lego|craft|story ?time|camp\b)", re.I)


def label(text, need_safe=True):
    for why, rx in BLOCK:
        m = rx.search(text)
        if m:
            return "not-for-school", f"{why} (matched '{m.group(0).strip().lower()}')"
    if need_safe and not SAFE.search(text):
        return "not-for-school", "unsure: no clearly safe topic in the headline or summary"
    return "ok", ""


# ---- fetching ---------------------------------------------------------------------------------------------------
def get(url, timeout=25, accept="application/rss+xml, application/atom+xml, application/xml, text/xml, */*"):
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept}), timeout=timeout) as r:
                return r.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3)


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or "")))
    return re.sub(r"\s+", " ", s).strip()


def when(s):
    """Feed date -> aware datetime in local desk time, or None."""
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s.strip())
    except Exception:
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    return d.astimezone(TZ) if d.tzinfo else d.replace(tzinfo=TZ)


def entries(url):
    root = ET.fromstring(get(url).lstrip())
    for e in root.iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        d = {}
        for c in e:
            k = c.tag.split("}")[-1]
            v = (c.text or "").strip() or c.get("href", "")
            if v and k not in d:
                d[k] = v
        yield d


def norm(t):
    return re.sub(r"[^a-z0-9]+", "", t.lower())[:90]


def news(town, feeds, report):
    items, seen = [], set()
    cutoff = NOW - timedelta(days=NEWS_DAYS)
    about = re.compile(town["about"], re.I)
    other = re.compile(town["not"], re.I) if town.get("not") else None   # a same-name town in another state: drop it
    for name, url in feeds:
        rec = {"town": town["town"], "kind": "news", "feed": name, "url": url, "ok": False, "found": 0, "kept": 0, "old_or_undated": 0, "duplicate": 0}
        report.append(rec)
        try:
            got = list(entries(url))
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"[:120]
            continue
        rec["ok"], rec["found"] = True, len(got)
        google = name == "Google News"
        for d in got:
            title, link = clean(d.get("title")), d.get("link", "")
            source = name
            if google:
                source = clean(d.get("source")) or name
                title = title.rsplit(" - ", 1)[0] if " - " in title else title
            t = when(d.get("pubDate") or d.get("published") or d.get("updated"))
            if not title or not link.startswith("http") or not t or t < cutoff:
                rec["old_or_undated"] += 1
                continue
            if norm(title) in seen:
                rec["duplicate"] += 1
                continue
            seen.add(norm(title))
            summary = "" if google else clean(d.get("description") or d.get("summary"))
            if other and other.search(f"{title} . {summary} . {source} . {link}"):
                rec["other_place"] = rec.get("other_place", 0) + 1   # e.g. Clinton, Iowa: never aired as Clinton, Indiana
                continue
            school, why = label(f"{title} . {summary} . {source} . {'' if google else link}")
            items.append({"town": town["town"], "title": title, "source": source, "link": link, "time": t.isoformat(timespec="minutes"),
                          "about_town": bool(about.search(f"{title} . {summary}")), "school": school, "reason": why})
            rec["kept"] += 1
        if google:
            time.sleep(1.5)
    return sorted(items, key=lambda i: i["time"], reverse=True)


def events(town, feeds, report):
    items, seen = [], set()
    first, last = NOW.date(), NOW.date() + timedelta(days=EVENT_DAYS)
    for name, url in feeds:
        rec = {"town": town["town"], "kind": "events", "feed": name, "url": url, "ok": False, "found": 0, "kept": 0, "other_dates": 0, "duplicate": 0}
        report.append(rec)
        try:
            got = list(entries(url))
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"[:120]
            continue
        rec["ok"], rec["found"] = True, len(got)
        for d in got:
            title, link = clean(d.get("title")), d.get("link", "")
            title = re.sub(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}: ", "", title)
            start = end = shown = None
            if d.get("EventDates"):      # city calendar: its pubDate is when it was typed in, not the event day
                try:
                    parts = [datetime.strptime(p.strip(), "%B %d, %Y").date() for p in d["EventDates"].split(" - ")]
                    start, end = parts[0], parts[-1]
                    shown = f"{d['EventDates'].strip()}, {d.get('EventTimes', '').strip()}".strip(", ")
                except ValueError:
                    pass
            else:
                t = when(d.get("date") or d.get("pubDate"))
                if t:
                    local = t.astimezone(ZoneInfo(town["tz"]))
                    start = end = local.date()
                    shown = local.isoformat(timespec="minutes")
            if not title or not link.startswith("http") or not start or end < first or start > last:
                rec["other_dates"] += 1
                continue
            key = norm(title)
            if key in seen:              # repeating events: keep the first day in the window
                rec["duplicate"] += 1
                continue
            seen.add(key)
            school, why = label(f"{title} . {clean(d.get('description'))}", need_safe=False)
            items.append({"town": town["town"], "title": title, "source": name, "link": link, "time": shown,
                          "date": max(start, first).isoformat(), "about_town": True, "school": school, "reason": why})
            rec["kept"] += 1
    return sorted(items, key=lambda i: (i["date"], i["time"]))


def weather(town, report):
    lat, lon = town["point"]
    name, last = town["town"], (NOW.date() + timedelta(days=FORECAST_DAYS)).isoformat()
    out = {"source": "National Weather Service", "link": f"https://forecast.weather.gov/MapClick.php?lat={lat}&lon={lon}",
           "updated": None, "forecast": [], "alerts": []}
    rec = {"town": name, "kind": "forecast", "feed": "api.weather.gov forecast", "url": f"https://api.weather.gov/points/{lat},{lon}", "ok": False, "kept": 0}
    report.append(rec)
    try:
        point = json.loads(get(rec["url"], accept="application/geo+json"))
        fc = json.loads(get(point["properties"]["forecast"], accept="application/geo+json"))["properties"]
        out["updated"] = fc.get("updateTime")
        out["forecast"] = [{"name": p["name"], "start": p["startTime"], "temperature": p["temperature"], "unit": p["temperatureUnit"],
                            "short": p["shortForecast"], "detail": p["detailedForecast"]}
                           for p in fc["periods"] if p["startTime"][:10] <= last]
        rec["ok"], rec["kept"] = bool(out["forecast"]), len(out["forecast"])
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:120]
    arec = {"town": name, "kind": "alerts", "feed": "api.weather.gov alerts", "url": f"https://api.weather.gov/alerts/active?point={lat},{lon}", "ok": False, "kept": 0}
    report.append(arec)
    try:
        for f in json.loads(get(arec["url"], accept="application/geo+json"))["features"]:
            p = f["properties"]
            # weather alerts are safety information; only the non-weather kinds (child abduction, civil danger...) are held back
            held = re.search(r"abduction|amber|law enforcement|civil danger|shooter|evacuation|hazardous material", p.get("event", ""), re.I)
            out["alerts"].append({"town": name, "title": p.get("headline") or p.get("event"), "event": p.get("event"), "source": "National Weather Service",
                                  "link": p.get("@id") or f.get("id"), "time": p.get("sent"), "ends": p.get("ends") or p.get("expires"),
                                  "severity": p.get("severity"), "school": "not-for-school" if held else "ok",
                                  "reason": "non-weather emergency alert" if held else ""})
        arec["ok"], arec["kept"] = True, len(out["alerts"])
    except Exception as e:
        arec["error"] = f"{type(e).__name__}: {e}"[:120]
    return out


# ---- good news from the rolling wire ----------------------------------------------------------------------------
GOOD = [
    ("space", r"nasa|telescope|webb\b|hubble|voyager|astronaut|spacecraft|space station|mars\b|moon\b|lunar|planet|galax|asteroid|comet|meteor shower|rover\b|orbit|solstice|astronom"),
    ("animals", r"wildlife|species|zoo\b|puppy|puppies|kitten|whale|dolphin|turtle|panda|penguin|elephant|otter|owl|bird|bees?\b|butterfl|coral|dinosaur|fossil|reindeer|animal rescue"),
    ("kindness", r"volunteers?\b|donat(es|ed|ion)|kindness|good samaritan|raises? money|fundrais|reunite[sd]|gift[sd]? to|toy drive|food drive"),
    ("inventions", r"invent(s|ed|ion|or)|prototype|breakthrough|engineers? (build|built|design|create|develop)|researchers (build|built|design|create|develop)|first[- ]of[- ]its[- ]kind|3d[- ]print"),
    ("science", r"scientists?|researchers?|study finds|new study|discover(s|ed|y|ies)|archaeolog|ancient|physics|physicists|microscope|ocean floor|quantum"),
    ("community", r"(librar(y|ies)|museum|students?|schools?|teachers?|community garden|national park)\b(?=.*\b(opens?|new|free|wins?|award|celebrat|help|build|grow))|"
                  r"waives? (admission|fees)|free admission|community garden"),
]
GOOD = [(c, re.compile(r"(?<![A-Za-z])(?:" + rx + ")", re.I)) for c, rx in GOOD]
# extra words that keep a wire story off the good-news list even without a blocked word
NOT_GOOD = re.compile(r"(?<![A-Za-z])(?:cuts?\b|fear|warn|threat|risk|crisis|disaster|quake|storm|flood|wildfire|hack|breach|leak|ban(s|ned)?\b|"
                      r"sanction|china|chinese|taiwan|korea|nuclear|stock|shares|market|price|bitcoin|crypto|economy|bank|profit|billion|"
                      r"minister|president|parliament|government|policy|strike|fail|delay|loses?\b|lost\b|concern|harm|decline|extinct|"
                      r"burial|tomb|angers?\b|angry|cuts? ties|clos(e|es|ing)\b|costs?\b|expense|problem|scheme|ministry|bereaved|health|patient|drugmaker|vaccine|pandemic|ai\b|openai|chatbot|review|opinion|live\b|how to|deal|lay(s)? off|horoscope)", re.I)


def good_news(report):
    found, seen, per, told = [], set(), {}, []
    days = [(NOW - timedelta(days=1)).strftime("%Y-%m-%d"), DAY]
    pool = []
    for day in days:
        path = os.path.join(WIRE, f"{day}.jsonl")
        rec = {"town": "-", "kind": "good-news", "feed": f"wire {day}", "url": f"wire/{day}.jsonl", "ok": os.path.exists(path), "found": 0, "kept": 0}
        report.append(rec)
        if not rec["ok"]:
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    pool.append((day, rec, json.loads(line)))
                    rec["found"] += 1
                except ValueError:
                    pass
    for day, rec, x in reversed(pool):      # newest first
        title, url, source = clean(x.get("title")), x.get("url", ""), x.get("source", "")
        title = re.sub(r"^[^\w\"'(]+", "", title)          # leading emoji / bullets
        ascii_share = sum(c.isascii() for c in title) / max(len(title), 1)
        if x.get("pplx") or ascii_share < 0.95 or x.get("lang", "en") != "en" or "state media" in source.lower() or not url.startswith("http"):
            continue
        cat = next((c for c, rx in GOOD if rx.search(title)), None)
        if not cat or per.get(cat, 0) >= 12 or norm(title) in seen or label(f"{title} . {url}", need_safe=False)[0] != "ok" or NOT_GOOD.search(title):
            continue
        words = {w for w in re.findall(r"[a-z]{5,}", title.lower())}
        if any(len(words & other) >= 3 for other in told):    # same story from another outlet
            continue
        told.append(words)
        seen.add(norm(title))
        per[cat] = per.get(cat, 0) + 1
        found.append({"category": cat, "title": title, "source": source, "link": url, "time": f"{day} {x.get('seen', '')} (first seen by the wire)",
                      "school": "ok", "reason": ""})
        rec["kept"] += 1
    order = [c for c, _ in GOOD]
    return sorted(found, key=lambda i: order.index(i["category"]))


# ---- output -----------------------------------------------------------------------------------------------------
def line(i):
    return f"- {i['title']} — {i['source']} — {i.get('time') or ''} — {i['link']}"


def markdown(data):
    md = [f"# local desk — {DAY}", f"Made {data['made']}. Labels: \"ok\" or \"not-for-school\" (strict; unsure counts as not-for-school). "
          "Labels are word matching, so the writer still reads each story before using it.", ""]
    for t in data["towns"]:
        w = t["weather"]
        md += [f"## {t['town']}", "", f"### Weather (National Weather Service, {w['link']})"]
        md += [f"- {p['name']} ({p['start'][:10]}): {p['temperature']}°{p['unit']}, {p['short']}. {p['detail']}" for p in w["forecast"]] or ["- forecast unavailable"]
        md += ["", "### Active alerts"]
        md += [f"- [{a['school']}] {a['title']} — {a['link']}" for a in w["alerts"]] or ["- none"]
        groups = [("News about the town — ok", [i for i in t["news"] if i["school"] == "ok" and i["about_town"]]),
                  ("Events — ok", [i for i in t["events"] if i["school"] == "ok"]),
                  ("Nearby or passing mention — ok, check it belongs to the town", [i for i in t["news"] if i["school"] == "ok" and not i["about_town"]])]
        for head, rows in groups:
            md += ["", f"### {head} ({len(rows)})"] + ([line(i) for i in rows] or ["- none"])
        held = [i for i in t["news"] + t["events"] if i["school"] != "ok"]
        md += ["", f"### NOT FOR SCHOOL — do not air ({len(held)})"] + [f"{line(i)} — {i['reason']}" for i in held] + [""]
    md += [f"## Good news from the wire ({len(data['good_news'])})", ""]
    md += [f"- [{i['category']}] {i['title']} — {i['source']} — {i['link']}" for i in data["good_news"]] or ["- none"]
    md += ["", "## Feeds this run", ""]
    for r in data["feeds"]:
        md.append(f"- {r['town']} | {r['kind']} | {r['feed']} | " + (f"ok, kept {r['kept']}" if r["ok"] else f"FAILED {r.get('error', 'missing')}"))
    return "\n".join(md) + "\n"


def git(*args):
    return subprocess.run(["git", "-C", WATCH, *args], capture_output=True, text=True, timeout=120,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def publish():
    try:
        git("add", "--", "local")
        if git("diff", "--cached", "--quiet", "--", "local").returncode == 0:
            return "nothing new to commit"
        c = git("commit", "-q", "-m", f"watch: local desk {DAY}", "-m", "Co-Authored-By: Claude Sonnet <noreply@anthropic.com>", "--", "local")
        if c.returncode != 0:
            return "COMMIT FAILED: " + (c.stderr or c.stdout).strip()[:200]
        r = git("push", "-q")
        return "pushed" if r.returncode == 0 else "PUSH FAILED: " + r.stderr.strip()[:200]
    except Exception as e:
        return f"git error: {e}"


def main():
    os.makedirs(OUT, exist_ok=True)
    report, towns = [], []
    for town in TOWNS:
        towns.append({"town": town["town"], "weather": weather(town, report),
                      "news": news(town, town["news"], report), "events": events(town, town["events"], report)})
    data = {"date": DAY, "made": NOW.strftime("%Y-%m-%d %H:%M %Z"),
            "how_to_use": "Air only items with school == 'ok'. For town segments also require about_town == true, or read the story first.",
            "towns": towns, "good_news": good_news(report), "feeds": report}
    with open(os.path.join(OUT, f"{DAY}.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, f"{DAY}.md"), "w", encoding="utf-8") as f:
        f.write(markdown(data))
    everything = [i for t in towns for i in t["news"] + t["events"]]
    failed = [f"{r['town']}: {r['feed']}" for r in report if not r["ok"]]
    summary = (f"{DAY} {NOW.strftime('%H:%M')} | items {len(everything)}, not-for-school {sum(i['school'] != 'ok' for i in everything)}, "
               f"good news {len(data['good_news'])} | failed feeds: {', '.join(failed) or 'none'}")
    with open(os.path.join(OUT, "runs.log"), "a", encoding="utf-8") as f:
        f.write(summary + "\n")
    if sys.stdout:                       # pythonw has no console
        print(summary)
    if "--no-push" not in sys.argv:
        result = publish()
        if sys.stdout:
            print(result)


if __name__ == "__main__":
    main()
