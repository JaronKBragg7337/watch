"""first_light_deepseek.py v2 - DeepSeek stands in for Kimi's First Light desk when Kimi can't run (12/2/2026, Claude Code).

Why: Kimi's plan lapsed 12/2. Jaron: "Grok can't just cover Kimi. Kimi has sources grok or any American AI doesn't have."
Then: "make sure they are current. DeepSeek might be using training data and not current news." DeepSeek's API has its own
search engine that reads Chinese and other local-language sources. It is still NOT Kimi: the file says so on line 2.

v1 (one giant call) invented 33 of 58 links. v2 rules, all done by this script, not by the model:
  1. Five smaller regional calls, run side by side, each searching in that area's languages and answering in JSON.
  2. Real-source rule: an item stays only if its link is one DeepSeek's search tool actually returned in that call
     (server_tool_calls[].calls[].sources, message.annotations url_citation). The link printed is the search engine's own.
     Links with placeholder patterns (abc123, 1234567, xxxx, runs like 12345) are dropped too.
  3. Current rule: the script opens every link. It stays only if the link or the page shows a date from the show day or the
     2 days before (the next day also counts: Asia is ahead of Fort Wayne). A blocked page (401/403/429/timeout) stays only
     if the date is in the link itself. An older date on the page or in the search engine's own record drops it.
  4. The desk is assembled in FORMAT.md's shape; line 3 says what the check found and gives the verdict.
  5. Verdict "ok" = at least 12 kept items from at least 3 regional calls, else "weak" (Status: thin). Fewer than 3 kept
     items = write nothing, exit 1, so Grok Build / the warning under the video takes over.

Called by run_kimi.ps1 only when the Kimi CLI fails. Writes kimi/<day>.md (+ <stem>.standin.json) and exits 0, or writes
nothing and exits 1.
usage: python collectors/first_light_deepseek.py YYYY-MM-DD [--out path] [--raw dir]   (--raw: save each API answer, for tests)
The key is loaded inside (AI-Shared tools/settings.py) and never printed.
"""
import ipaddress, json, re, socket, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, unquote
from email.utils import parsedate_to_datetime

WATCH = Path(r"C:\Users\lilli\Projects\watch")
sys.path.insert(0, r"C:\Users\lilli\AI-Shared\tools")
import settings as S  # noqa: E402

STANDIN = ("STAND-IN - written by DeepSeek (its own search engine, Chinese and other local-language sources) from the same task, "
           "because the Kimi plan lapsed 12/2. This is not Kimi's own view.")
API = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
CALLS_BUDGET = 14 * 60     # seconds for the regional calls (side by side); link checks + persistence fit in the rest of ~20 min
CALL_TIMEOUT = 600         # one API call
LINK_TIMEOUT = 15          # one page
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en,zh;q=0.8,*;q=0.5"}
DEAD_CODES = {404, 410}    # gone; 401/403/429/5xx = blocked or busy, not proof of anything

HEADINGS = {
    1: "crypto / on-chain / stablecoins / digital money and payment rails", 2: "stocks / macro / rates / labor",
    3: "AI / models / infra / pricing of intelligence", 4: "energy / grid / compute power / materials",
    5: "geopolitics / conflict / borders / law (incl. sanctions, export controls, sanctions-evasion)",
    6: "companies / hiring / M&A / who is shipping", 7: "demographics / migration / prices on the ground / culture",
    8: "supply chain / freight / food / housing inputs", 9: "prediction-market resolution events",
    10: "crypto / stock catalysts", 11: "major Eastern metros and regions", 12: "sports",
    13: "Politics and elections of the Eastern Hemisphere", 14: "weather, climate and disasters", 15: "health",
    16: "law, courts and regulation", 17: "outages and cyber", 18: "disclosure and anomalies", 19: "science and space",
    20: "entertainment and culture markets", 21: "uncategorised", 22: "calendars that move markets"}

# (key, name on the desk, area, languages, DESK-PLAN.md section headers, extra instruction)
REGIONS = [
    ("china", "China", "mainland China, Hong Kong, Macau and Taiwan",
     "Simplified Chinese and Traditional Chinese", ["**Greater China**"],
     "Read Chinese-language outlets and official sites first (Xinhua/news.cn, People's Daily, gov.cn, PBoC, MOFCOM, NBS, "
     "Caixin, Yicai, Cailianshe, The Paper, Jiemian, 36Kr, Eastmoney, Sina Finance, HK01, CNA Taiwan, UDN)."),
    ("east_asia", "Rest of East Asia", "Japan, South Korea, North Korea and Mongolia",
     "Japanese and Korean", ["**Japan/Korea/Taiwan**"],
     "Read Japanese and Korean outlets and official sites first (Nikkei, NHK, Kyodo, Jiji, Asahi, BOJ, METI, Yonhap, "
     "Chosun, JoongAng, Maeil, Hankyung, BOK, KCNA via NK News)."),
    ("south_se_oceania", "South Asia, Southeast Asia and Oceania",
     "India, Pakistan, Bangladesh, Sri Lanka, Nepal, Indonesia, Vietnam, Thailand, Malaysia, Singapore, the Philippines, "
     "Myanmar, Cambodia, Australia, New Zealand and the Pacific islands",
     "Hindi, Urdu, Bengali, Indonesian, Vietnamese, Thai, Malay and Tagalog", ["**South Asia**", "**Southeast Asia**", "**Oceania**"],
     "Cover all three sub-regions, not only India."),
    ("mideast_russia", "Middle East, Russia and Central Asia",
     "the Gulf states, Saudi Arabia, the UAE, Qatar, Iran, Iraq, Israel, the Palestinian territories, Lebanon, Syria, "
     "Jordan, Yemen, Turkey, Egypt, Russia (and the war in Ukraine seen from both sides), Kazakhstan, Uzbekistan, "
     "Kyrgyzstan, Tajikistan, Turkmenistan and the Caucasus",
     "Arabic, Farsi, Hebrew, Turkish, Russian, Kazakh and Uzbek", ["**Middle East**", "**Russia & Central Asia**"],
     "Cover both halves: the Middle East and Russia/Central Asia."),
    ("africa_calendars", "Africa + calendars that move markets",
     "Africa: North, West, East, Central and Southern Africa (Egypt is covered by another part)",
     "French, Arabic, Swahili, Portuguese, Amharic and Hausa", ["**Africa**"],
     "This part ALSO owns domain 22, calendars that move markets, for the WHOLE Eastern Hemisphere: dated things in the next "
     "weeks that move markets (OPEC+ meetings, central-bank meetings such as RBI, BOJ, RBA, BOK, CBR, SARB, holidays and "
     "travel peaks, Ramadan or Hajj, monsoon/typhoon/harvest seasons, elections, big launches). Give 3 to 6 of those, each "
     "from a current article that states the date, plus 8 to 12 African news items."),
]


def read(p, limit=None):
    try:
        t = Path(p).read_text(encoding="utf-8", errors="replace")
        return t[:limit] if limit else t
    except Exception:
        return ""


def plan_section(plan, header):
    """The paragraph block under one bold header of DESK-PLAN.md (Kimi's source stack), up to the next bold header."""
    i = plan.find(header)
    if i < 0:
        return ""
    j = plan.find("\n**", i + len(header))
    k = plan.find("\n### ", i + len(header))
    ends = [x for x in (j, k) if x > 0]
    return plan[i:min(ends) if ends else None].strip()


# ---------------- dates ----------------
def window(day):
    d0 = date.fromisoformat(day[:10])
    return [d0 - timedelta(days=k) for k in (2, 1, 0)] + [d0 + timedelta(days=1)]   # D+1: Asia is already tomorrow


def date_marks(day):
    """Ways a page or URL can show it is from the window (show day, the 2 days before, and the day after)."""
    ru = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
    fr = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    idn = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
    marks = []
    for d in window(day):
        y, m, dd = d.year, d.month, d.day
        mon, full = d.strftime("%b"), d.strftime("%B")
        marks += [d.isoformat(), f"{y}/{m:02d}/{dd:02d}", f"{y}{m:02d}{dd:02d}", f"{y}_{m:02d}_{dd:02d}", f"{dd:02d}.{m:02d}.{y}",
                  f"{full} {dd}, {y}", f"{mon} {dd}, {y}", f"{mon}. {dd}, {y}", f"{full} {dd:02d}, {y}", f"{dd} {full} {y}",
                  f"{dd} {mon} {y}", f"{y}年{m}月{dd}日", f"{y}年{m:02d}月{dd:02d}日", f"{y}.{m:02d}.{dd:02d}", f"{y}. {m}. {dd}.",
                  f"{y}. {m:02d}. {dd:02d}", f"{y}-{m}-{dd}", f"{y}/{m}/{dd}", f"{y}/{m:02d}{dd:02d}", f"{y}-{m:02d}/{dd:02d}",
                  f"{y}{m:02d}/{dd:02d}", f"{dd:02d}/{m:02d}/{y}", f"{m:02d}/{dd:02d}/{y}", f"{dd} {ru[m-1]} {y}",
                  f"{dd} {fr[m-1]} {y}", f"{dd} {idn[m-1]} {y}"]
    return marks


URL_DATE = re.compile(r"(?<!\d)(20[12]\d)([-/_.]?)(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])(?!\d)")
ANY_DATE = re.compile(r"(20[12]\d)[-/.](0?[1-9]|1[0-2])[-/.](0?[1-9]|[12]\d|3[01])")


def url_dates(u):
    """Dates written in the link's path (yyyy/mm/dd, yyyy-mm-dd, yyyymmdd standing alone)."""
    p = urlsplit(u)
    out = []
    for m in URL_DATE.finditer(unquote(p.path + "?" + p.query)):
        try:
            out.append(date(int(m.group(1)), int(m.group(3)), int(m.group(4))))
        except ValueError:
            pass
    return out


def first_date(s):
    m = ANY_DATE.search(s or "")
    if not m:
        try:
            return parsedate_to_datetime(s).date()      # "Tue, 02 Dec 2026 10:00:00 GMT"
        except Exception:
            return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def mark_finder(marks):
    """Finds a window date in text, not as part of a longer number ('2 Dec 2026' must not match '12 Dec 2026')."""
    rx = re.compile(r"(?<!\d)(?:" + "|".join(re.escape(m) for m in sorted(set(marks), key=len, reverse=True)) + r")(?!\d)")
    compact = [m for m in marks if re.fullmatch(r"\d{8}", m)]
    return lambda text, in_link=False: bool(rx.search(text) or (in_link and any(c in text for c in compact)))


def src_date(published_at):
    """DeepSeek's search record: published_at is midnight Beijing time written in UTC (e.g. 2026-11-30T16:00Z = 1 Dec)."""
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (dt.astimezone(timezone(timedelta(hours=8)))).date()
    except Exception:
        return None


META_TAG = re.compile(r"<meta\b[^>]*>", re.I)
META_KEYS = ("article:published_time", "og:article:published_time", "og:published_time", "datepublished", "publishdate",
             "pubdate", "publish-date", "publish_date", "parsely-pub-date", "sailthru.date", "dc.date.issued", "article.published",
             "publishtime", "published_time", "date")
LD_PUB = re.compile(r'"datePublished"\s*:\s*"([^"]+)"')


def page_pub_date(page):
    """The page's own published date from its meta tags or JSON-LD, if it states one."""
    found = {}
    for tag in META_TAG.findall(page[:200_000]):
        k = re.search(r'(?:property|name|itemprop)\s*=\s*["\']([^"\']+)["\']', tag, re.I)
        v = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.I)
        if k and v and k.group(1).strip().lower() in META_KEYS:
            found.setdefault(k.group(1).strip().lower(), v.group(1))
    for key in META_KEYS:
        if key in found and first_date(found[key]):
            return first_date(found[key])
    m = LD_PUB.search(page)
    return first_date(m.group(1)) if m else None


# ---------------- links ----------------
def norm(u):
    """Compare links without scheme, www, trailing slash or #fragment; percent-encoding undone."""
    u = (u or "").strip().rstrip(".,;:)]>'\"")
    p = urlsplit(u)
    host = p.netloc.lower().split("@")[-1]
    host = host[4:] if host.startswith("www.") else host
    host = re.sub(r":(80|443)$", "", host)
    path = unquote(p.path).rstrip("/")
    q = unquote(p.query)
    return host + path + ("?" + q if q else "")


def clean(u):
    """The link as printed: the search engine's own, minus the #fragment and utm_ tracking tags."""
    u = u.split("#", 1)[0].strip()
    if "?" in u:
        base, q = u.split("?", 1)
        q = "&".join(x for x in q.split("&") if x and not x.lower().startswith("utm_"))
        u = base + ("?" + q if q else "")
    return u


def specific_path(n):
    """True when the path alone names one article (a long number or a long slug), so a dropped ?query can't change the page."""
    path = n.split("?", 1)[0].split("/", 1)[-1] if "/" in n else ""
    return bool(re.search(r"\d{5,}", path) or re.search(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+){3,}", path))


def has_run(s, n=5):
    """A run of n sequential digits (12345, 01234, 98765): the shape of a made-up ID."""
    for m in re.finditer(r"\d{%d,}" % n, s):
        d = m.group()
        for i in range(len(d) - n + 1):
            w = [int(c) for c in d[i:i + n]]
            if all(w[j + 1] - w[j] == 1 for j in range(n - 1)) or all(w[j] - w[j + 1] == 1 for j in range(n - 1)):
                return True
    return False


PLACEHOLDER = re.compile(r"abc123|1234567|123456789|xxxx|0{7,}|example\.(?:com|org)|placeholder|lorem|your-?article", re.I)


def is_placeholder(u):
    p = urlsplit(u)
    rest = p.path + "?" + p.query
    return bool(PLACEHOLDER.search(rest) or has_run(rest) or has_run(re.sub(r"\D", "", p.path), 7))   # 0/123/456.htm


SOFT404 = re.compile(r"404|not found|page not found|no longer available|页面不存在|页面未找到|找不到|ページが見つかりません|"
                     r"페이지를 찾을 수 없|страница не найдена|الصفحة غير موجودة|page introuvable", re.I)


def points_nowhere(host):
    """True when every address the host resolves to is loopback, private or empty (0.0.0.0, 127.0.0.1, 10.x ...)."""
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(host, None)}
        return bool(addrs) and all(ipaddress.ip_address(a.split("%")[0]).is_private or ipaddress.ip_address(a.split("%")[0]).is_unspecified
                                   for a in addrs)
    except Exception:
        return False


BOTCHECK = re.compile(r"captcha|verify you are human|just a moment|cf-chl|安全验证|验证码|人机验证", re.I)


def decode(raw, resp):
    cs = resp.headers.get_content_charset()
    if not cs:
        m = re.search(rb'charset=["\']?([A-Za-z0-9_\-]+)', raw[:4000])
        cs = m.group(1).decode() if m else "utf-8"
    try:
        return raw.decode(cs, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def open_link(url, _retry=True):
    """-> dict(state='ok'|'dead'|'blocked', why, page, url). url = the address that opened (see the http:// retry)."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=LINK_TIMEOUT) as resp:
            raw = resp.read(600_000)
            final = resp.geturl()
            page = decode(raw, resp)
    except urllib.error.HTTPError as e:
        return {"state": "dead" if e.code in DEAD_CODES else "blocked", "why": f"HTTP {e.code}", "page": "", "url": url}
    except Exception as e:
        s = str(e).lower()
        if _retry and url.startswith("https://") and "certificate" in s:
            # a site with a broken https certificate (seen 12/2: chinaview.cn, Xinhua's old English address): readers
            # get a warning there, so if the plain http:// address opens, that is the link printed.
            o = open_link("http://" + url[8:], _retry=False)
            if o["state"] == "ok":
                return o
        gone = any(w in s for w in ("getaddrinfo", "name or service", "nodename", "no address", "11001"))
        if gone:
            return {"state": "dead", "why": "no such site", "page": "", "url": url}
        if points_nowhere(urlsplit(url).hostname or ""):
            # 12/2: finance.china.com.cn answers 127.0.0.1 outside China - no reader here can open it, so it counts as dead
            return {"state": "dead", "why": "site points nowhere from here", "page": "", "url": url}
        return {"state": "blocked", "why": str(e)[:80], "page": "", "url": url}
    if len(raw) < 6000 and BOTCHECK.search(page):   # a small "are you a robot" page is blocked, not opened (12/2: ccdi.gov.cn)
        return {"state": "blocked", "why": "bot-check page", "page": "", "url": url}
    t = re.search(r"<title[^>]*>(.*?)</title>", page[:60_000], re.I | re.S)
    if t and SOFT404.search(t.group(1)[:200]):
        return {"state": "dead", "why": "page says not found", "page": "", "url": url}
    if urlsplit(final).path in ("", "/") and len(urlsplit(url).path) > 5:
        return {"state": "dead", "why": "sent to the front page", "page": "", "url": url}
    return {"state": "ok", "why": "", "page": page, "url": url}


def visible_text(page):
    """The words a reader sees: no scripts, styles or tag attributes (a site header's link like ?publish_date=<today> is
    not the article's date)."""
    p = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    p = re.sub(r"<!--.*?-->|<[^>]+>", " ", p, flags=re.S)
    return re.sub(r"\s+", " ", p)


def judge(url, pub_at, day, marks):
    """Current rule. -> (keep: bool, reason, opened: dict)."""
    win = set(window(day))
    lo = min(win) - timedelta(days=1)          # the search record's day can sit one day off (time zones)
    rest = urlsplit(url)
    in_link = unquote(rest.path + "?" + rest.query)
    ud = url_dates(url)
    link_current = marks(in_link, in_link=True) or any(d in win for d in ud)   # yna AKR20261201068100001: date inside an ID
    link_old = bool(ud) and not any(d in win for d in ud)
    sd = src_date(pub_at) if pub_at else None
    o = open_link(url)
    if o["state"] == "dead":
        return False, "dead", o
    if link_old:
        return False, "old", o
    if o["state"] == "blocked":
        return (True, "kept: blocked page, date in link", o) if link_current else (False, "blocked, no date in link", o)
    if link_current:
        return True, "kept: date in link", o
    pd = page_pub_date(o["page"])
    if pd:
        return (True, "kept: page date", o) if pd in win else (False, "old", o)
    if sd and not (lo <= sd <= max(win)):
        return False, "old", o
    if marks(visible_text(o["page"])):
        return True, "kept: date on page", o
    return False, "no date found", o


# ---------------- DeepSeek ----------------
def call_deepseek(key, prompt, timeout, tools=True, max_tokens=24000):
    """prompt: the user message, or a whole message list (to continue a conversation)."""
    msgs = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
    for mt in (max_tokens, 16000, 8192):
        body = {"model": MODEL, "temperature": 0.2, "max_tokens": mt, "messages": msgs}
        if tools:
            body["tools"] = [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}]
        req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        try:
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code == 400 and "max_tokens" in msg:
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
    raise RuntimeError("refused every max_tokens size")


def parse_json(text):
    t = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", (text or "").strip())
    for cand in (t, t[t.find("{"):t.rfind("}") + 1] if "{" in t else ""):
        try:
            v = json.loads(cand)
            return {"items": v} if isinstance(v, list) else v
        except Exception:
            pass
    # One broken bracket at the end (seen 12/2: '"silences":["..."}') must not throw away good items: read each list alone.
    out = {}
    for k in ("items", "pairs", "could_not_see", "silences"):
        m = re.search(r'"%s"\s*:\s*\[' % k, t)
        if m:
            try:
                out[k] = json.JSONDecoder().raw_decode(t, m.end() - 1)[0]
            except Exception:
                pass
    return out if ("items" in out or "pairs" in out) else None


def real_sources(resp):
    """Every URL DeepSeek's search tool actually returned in this answer: norm -> (url, published_at, site_name)."""
    out = {}

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("sources"), list):
                for s in o["sources"]:
                    if isinstance(s, dict) and s.get("url"):
                        out.setdefault(norm(s["url"]), (s["url"], s.get("published_at"), s.get("site_name") or ""))
            if o.get("type") == "url_citation":
                u = (o.get("url_citation") or {}).get("url") or o.get("url")
                if u:
                    out.setdefault(norm(u), (u, None, ""))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(resp.get("choices", [{}])[0].get("message", {}))
    return out


def match(u, srcs):
    n = norm(u)
    if n in srcs:
        return srcs[n]
    base = n.split("?", 1)[0]
    if specific_path(base):
        for k, v in srcs.items():
            if k.split("?", 1)[0] == base:
                return v
    return None


def region_prompt(reg, day, plan):
    key, name, area, langs, headers, extra = reg
    d0 = date.fromisoformat(day)
    d2, dn = (d0 - timedelta(days=2)).isoformat(), (d0 + timedelta(days=1)).isoformat()
    stack = "\n\n".join(plan_section(plan, h) for h in headers)
    i = plan.find("### Per-topic specialist additions")
    j = plan.find("## 3.", i)
    special = plan[i:j].strip() if i >= 0 else ""
    doms = "\n".join(f"{k:02d} {v}" for k, v in HEADINGS.items())
    return (
        f"You are DeepSeek, filling in tonight for Kimi on the First Light desk (the Eastern Hemisphere desk of a daily news "
        f"show), because Kimi's plan lapsed. Your part: {area}.\n"
        f"Today is {day} in Fort Wayne, Indiana (US Eastern time); it is already later where you are reporting. Find the most "
        f"important news from this area published {d2} to {day} (local dates; {dn} also counts where it is already {dn}). The "
        f"last 24 hours come first. Use your web search heavily: search in {langs} as well as English, and prefer primary and "
        f"local-language sources. {extra} Start searching right away; do not reply before you have searched.\n\n"
        f"A script checks your answer and throws away every item that fails:\n"
        f"1. Every url must be copied character for character from a search result or a page you opened in THIS session. Never "
        f"write a URL from memory, never build one from a pattern, never shorten one. No real URL = leave the item out.\n"
        f"2. Every item must be news published {d2} to {dn}. The script opens every link and checks the date; background, "
        f"explainers, schedule pages, front pages and older articles are thrown away.\n"
        f"3. Say only what the source says. A claim stays a claim; say who claims it. State media is 'official' only for what a "
        f"government says about itself; say so when a claim comes only from state media.\n\n"
        f"Domains (pick the best one per item):\n{doms}\n"
        f"01 also covers money rails: CBDCs (e-CNY, e-Rupee, digital ruble), mBridge, CIPS, BRICS payment plans, Alipay/WeChat "
        f"Pay, UPI, M-Pesa. 05 includes sanctions, export controls and sanctions evasion. 09 and 10 are what the trading bots "
        f"read first: name the market, ticker or asset.\n\n"
        f"label: observed (a primary source said or did it) | claim (someone asserts it, not confirmed) | theory (a pattern or "
        f"scenario). class: official (a government/company/venue speaking for itself) | press (an outlet) | solo (an "
        f"independent journalist or researcher) | social (X, forums, Telegram). money: the ticker, asset, currency, market or "
        f"resolution rule it touches (for example '0700.HK; CNY'), or '' if none.\n\n"
        f"Aim for 12 to 18 items spread over as many domains as the news supports (two to four per domain at most). Look for "
        f"the easily missed ones too: 08 freight and food, 10 catalysts (listings, earnings, ETF flows, hacks), 12 sports, "
        f"20 entertainment. Report what you saw, not only what fits a domain. Write the text in English, one line with the "
        f"key numbers; name the outlet.\n\n"
        f"Answer with ONLY one JSON object, no markdown fence, nothing before or after it:\n"
        f'{{"items": [{{"domain": "05", "when": "2 Dec, 14:30 Beijing", "label": "observed", "class": "official", '
        f'"money": "CNY; KRW", "text": "what happened, one line", "outlet": "Xinhua", "url": "https://..."}}], '
        f'"could_not_see": ["outlets or places you could not reach, or that had nothing"], '
        f'"silences": ["what usually shows up for this area and did not"]}}\n\n'
        f"=== Kimi's source stack for this area (from Kimi's desk plan) ===\n{stack}\n\n"
        f"=== Kimi's per-topic specialist sources (whole hemisphere) ===\n{special}\n")


def run_region(reg, day, plan, key, t0, raw_dir):
    """One regional call; up to 2 more tries while time is left. If DeepSeek only says what it is about to do ("I'll
    search ...") and stops, the next try continues that same conversation with "go ahead". -> dict."""
    res = {"key": reg[0], "name": reg[1], "ok": False, "items": [], "srcs": {}, "usage": [], "error": "", "secs": 0,
           "could_not_see": [], "silences": []}
    first = region_prompt(reg, day, plan)
    prompt = first
    for attempt in (1, 2, 3):
        left = CALLS_BUDGET - (time.time() - t0)
        if left < 120:
            res["error"] = res["error"] or "out of time"
            break
        t = time.time()
        try:
            r = call_deepseek(key, prompt, timeout=min(CALL_TIMEOUT, left))
        except Exception as e:
            res["error"] = str(e)[:160]
            res["secs"] += round(time.time() - t)
            prompt = first
            continue
        res["secs"] += round(time.time() - t)
        res["usage"].append(r.get("usage", {}))
        if raw_dir:
            Path(raw_dir).mkdir(parents=True, exist_ok=True)
            (Path(raw_dir) / f"{reg[0]}-{attempt}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        found = real_sources(r)          # the real-source set: everything DeepSeek's search returned for this part tonight
        res["srcs"].update(found)
        content = r.get("choices", [{}])[0].get("message", {}).get("content") or ""
        j = parse_json(content)
        if not j or not isinstance(j.get("items"), list):
            res["error"] = "answer was not the JSON asked for"
            if not found and len(content) < 1500:     # only a preamble, no searches: tell it to go ahead
                prompt = [{"role": "user", "content": first}, {"role": "assistant", "content": content},
                          {"role": "user", "content": "Go ahead now: run the web searches (local languages and English), "
                                                      "then answer with only the JSON object described above."}]
            else:
                prompt = first
            continue
        res.update(ok=True, error="", items=[x for x in j["items"] if isinstance(x, dict)],
                   could_not_see=[str(x) for x in (j.get("could_not_see") or []) if x][:6],
                   silences=[str(x) for x in (j.get("silences") or []) if x][:4])
        break
    return res


def one_line(s, limit=700):
    s = re.sub(r"\s+", " ", str(s or "")).strip().lstrip("#").strip()
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def domain_no(v):
    m = re.match(r"\s*(\d{1,2})", str(v or ""))
    n = int(m.group(1)) if m else 21
    return n if n in HEADINGS else 21


def persistence(key, kept, yday_text, yday, usage_sink):
    """What is back from yesterday's kimi file. A small DeepSeek call (no search) matches stories and the script checks
    the item numbers it gives; if that call fails or runs out of room, a plain name/number overlap is used instead."""
    yitems, sec = [], "??"
    for line in yday_text.split("\n"):
        h = re.match(r"##\s+(\d{2})\b", line)
        if h:
            sec = h.group(1)
        elif line.startswith("- [") and sec != "??":
            t = re.sub(r"https?://\S+", "", re.sub(r"^- (\[[^\]]*\]\s*){1,3}", "", line))
            yitems.append((sec, one_line(t, 240)))
    if not yitems or not kept:
        return []
    today = "\n".join(f"T{i}: {one_line(it['text'], 200)}" for i, it in enumerate(kept))
    yest = "\n".join(f"Y{i}: {t}" for i, (s, t) in enumerate(yitems))
    prompt = ("Two lists of news items: TODAY and YESTERDAY. List the TODAY items that continue the same story as a YESTERDAY "
              "item (same event or same ongoing situation, not merely the same country or topic). Decide quickly; do not "
              'deliberate at length. Answer ONLY JSON: {"pairs": [["T3", "Y7", "what is back, 4 to 10 words"]]}. '
              "Empty list if none.\n\n"
              f"TODAY:\n{today}\n\nYESTERDAY:\n{yest}\n")
    pairs, j = [], None
    try:
        r = call_deepseek(key, prompt, timeout=240, tools=False, max_tokens=32000)
        usage_sink.append(r.get("usage") or {})
        j = parse_json(r["choices"][0]["message"].get("content"))
    except Exception:
        j = None
    if isinstance(j, dict) and isinstance(j.get("pairs"), list):
        for p in j["pairs"]:
            if isinstance(p, list) and len(p) >= 2:
                ti, yi = re.sub(r"\D", "", str(p[0])), re.sub(r"\D", "", str(p[1]))
                if ti and yi and int(ti) < len(kept) and int(yi) < len(yitems):
                    pairs.append((int(ti), int(yi), one_line(p[2] if len(p) > 2 else "", 120)))
    else:
        def toks(s):
            return {w for w in re.findall(r"\b(?:[A-Z][A-Za-z\-]{3,}|\d[\d.,]*\d)\b", s)}
        for ti, it in enumerate(kept):
            a = toks(it["text"])
            best = max(((len(a & toks(t)), yi) for yi, (_, t) in enumerate(yitems)), default=(0, 0))
            if best[0] >= 3:
                pairs.append((ti, best[1], "same names and numbers"))
    seen, out = set(), []
    for ti, yi, what in pairs:
        if ti in seen:
            continue
        seen.add(ti)
        s, t = yitems[yi]
        out.append(f"- {yday} (kimi, ## {s}): {what or one_line(t, 90)} — today: {one_line(kept[ti]['text'], 170)} "
                   f"({kept[ti]['outlet']})")
    return out


def main():
    t0 = time.time()
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else WATCH / "kimi" / f"{day}.md"
    raw_dir = sys.argv[sys.argv.index("--raw") + 1] if "--raw" in sys.argv else None
    try:
        d0 = date.fromisoformat(day[:10])
    except ValueError:
        print(f"bad day {day!r}")
        return 1
    yday = (d0 - timedelta(days=1)).isoformat()
    plan = read(WATCH / "kimi" / "DESK-PLAN.md")
    key = S._env().get("DEEPSEEK_API_KEY")
    if not key:
        print("no DEEPSEEK_API_KEY on this machine; nothing written")
        return 1

    # 1. regional calls, side by side
    with ThreadPoolExecutor(max_workers=len(REGIONS)) as ex:
        results = list(ex.map(lambda reg: run_region(reg, day, plan, key, t0, raw_dir), REGIONS))
    for r in results:
        print(f"  {r['name']}: {'ok' if r['ok'] else 'FAILED ' + r['error']} - {len(r['items'])} items, "
              f"{len(r['srcs'])} search results, {r['secs']}s")

    # 2. real-source rule (+ placeholder patterns, repeats, shape)
    drop = {"not from its own search": 0, "placeholder link": 0, "repeat": 0, "no text": 0, "dead": 0, "old": 0,
            "blocked, no date in link": 0, "no date found": 0}
    dropped, cands, seen = [], [], set()
    for r in results:
        for it in r["items"]:
            u, text = str(it.get("url") or "").strip(), one_line(it.get("text"))
            if not text or not u.startswith("http"):
                drop["no text"] += 1
                continue
            src = match(u, r["srcs"])
            if not src:
                drop["not from its own search"] += 1
                dropped.append({"region": r["key"], "why": "not from its own search", "url": u})
                continue
            real = clean(src[0])
            if is_placeholder(real) or is_placeholder(u):
                drop["placeholder link"] += 1
                dropped.append({"region": r["key"], "why": "placeholder link", "url": real})
                continue
            if norm(real) in seen:
                drop["repeat"] += 1
                continue
            seen.add(norm(real))
            label = str(it.get("label") or "").lower().strip()
            klass = str(it.get("class") or "").lower().strip()
            cands.append({"region": r["key"], "domain": domain_no(it.get("domain")), "when": one_line(it.get("when"), 80) or "date n/a",
                          "label": label if label in ("observed", "claim", "theory") else "claim",
                          "class": klass if klass in ("official", "press", "solo", "social") else "press",
                          "money": one_line(it.get("money"), 160) or "none", "text": text,
                          "outlet": one_line(it.get("outlet"), 80) or (src[2] or urlsplit(real).netloc), "url": real,
                          "pub_at": src[1]})

    # 3. current rule: open every link
    marks = mark_finder(date_marks(day))
    with ThreadPoolExecutor(max_workers=16) as ex:
        verdicts = list(ex.map(lambda c: judge(c["url"], c["pub_at"], day, marks), cands))
    kept, blocked_hosts, dead_hosts, opened, nums_hit, nums_items = [], {}, {}, 0, 0, 0
    for c, (keep, why, o) in zip(cands, verdicts):
        host = urlsplit(c["url"]).netloc.lower().removeprefix("www.")
        if o["state"] == "ok":
            opened += 1
        elif o["state"] == "blocked":
            blocked_hosts[host] = blocked_hosts.get(host, 0) + 1
        else:
            dead_hosts[host] = dead_hosts.get(host, 0) + 1
        if not keep:
            drop[why] = drop.get(why, 0) + 1
            dropped.append({"region": c["region"], "why": why + (f" ({o['why']})" if o["why"] else ""), "url": c["url"]})
            continue
        c["how"] = why
        if o.get("url") and o["url"] != c["url"]:
            c["url"] = o["url"]          # the http:// address that opened when the https certificate is broken
        # information only: do the numbers in the line appear on the page? (cross-language pages often differ)
        nums = {n for n in re.findall(r"\d+(?:\.\d+)?", c["text"].replace(",", "")) if len(n.replace(".", "")) >= 2
                and not re.fullmatch(r"20[12]\d", n)}
        if nums and o["page"]:
            nums_items += 1
            pg = o["page"].replace(",", "")
            nums_hit += sum(1 for n in nums if n in pg) >= max(1, len(nums) // 2)
        kept.append(c)

    per_region = {r["key"]: {"name": r["name"], "call": "ok" if r["ok"] else r["error"], "given": len(r["items"]),
                             "search_results": len(r["srcs"]), "kept": sum(1 for c in kept if c["region"] == r["key"]),
                             "seconds": r["secs"]} for r in results}
    regions_with = sum(1 for v in per_region.values() if v["kept"] > 0)
    given = sum(len(r["items"]) for r in results)
    verdict = "ok" if len(kept) >= 12 and regions_with >= 3 else "weak"
    usage = [u for r in results for u in r["usage"]]
    tok_in = sum(u.get("prompt_tokens", 0) for u in usage)
    tok_out = sum(u.get("completion_tokens", 0) for u in usage)
    searches = sum((u.get("server_tool_use") or {}).get("tool_search", 0) for u in usage)
    tok_cached = sum(u.get("prompt_cache_hit_tokens", 0) for u in usage)
    st = {"day": day, "writer": "DeepSeek", "model": MODEL, "verdict": verdict, "given": given, "kept": len(kept),
          "regions_with_items": regions_with, "links_checked": len(cands), "opened": opened,
          "blocked": sum(blocked_hosts.values()), "dead": sum(dead_hosts.values()), "dropped": drop,
          "numbers_on_page": f"{nums_hit} of {nums_items}", "per_region": per_region,
          "kept_how": {h: sum(1 for c in kept if c["how"] == h) for h in sorted({c["how"] for c in kept})},
          "tokens_in": tok_in, "tokens_in_cached": tok_cached, "tokens_out": tok_out, "searches": searches}
    if len(kept) < 3:
        st["seconds"] = round(time.time() - t0)
        print(f"only {len(kept)} real, current items left after the checks; nothing written (Grok Build / the warning takes "
              f"over). {json.dumps(st, ensure_ascii=False)}")
        return 1

    # 4. persistence against yesterday's kimi file
    yfile = WATCH / "kimi" / f"{yday}.md"
    pu = []
    pers = persistence(key, kept, read(yfile), yday, pu) if yfile.exists() else []
    for u in pu:   # the small persistence call counts too
        st["tokens_in"] += u.get("prompt_tokens", 0)
        st["tokens_in_cached"] += u.get("prompt_cache_hit_tokens", 0)
        st["tokens_out"] += u.get("completion_tokens", 0)
    tok_in, tok_out = st["tokens_in"], st["tokens_out"]

    # 5. assemble the desk
    d2, dn = (d0 - timedelta(days=2)).isoformat(), (d0 + timedelta(days=1)).isoformat()
    by_region = ", ".join(f"{v['name']} {v['kept']}" for v in per_region.values())
    reasons = ", ".join(f"{n} {k}" for k, n in drop.items() if n)
    check = (f"Link check (script, not the model): DeepSeek gave {given} items; {len(kept)} kept, each from its own search "
             f"results and showing a date from {d2} to {day} (or tomorrow's date in Asia) in the link or on the page. "
             f"Dropped: {reasons or 'none'}. Pages opened {opened} of {len(cands)}, blocked {st['blocked']}, dead {st['dead']}. "
             f"Kept by part: {by_region}. Verdict: {verdict}.")
    now = datetime.now().strftime("%H:%M")
    lines = [f"# kimi capture — {day}", STANDIN, check,
             f"Writer: kimi | Model: DeepSeek {MODEL} via the DeepSeek API, own web search (stand-in for Kimi) | Time: {now} local "
             f"(America/Indiana/Indianapolis)",
             f"Window: news dated {d2} to {day} ({dn} also counts where Asia is already there), dates checked by the script | Sources: web via DeepSeek's own search engine, "
             f"local-language and English; every link opened by the script",
             f"Status: {'substantive' if verdict == 'ok' else 'thin'}", ""]
    for n, title in HEADINGS.items():
        lines.append(f"## {n:02d} {title}")
        for c in kept:
            if c["domain"] == n:
                lines.append(f"- [{c['when']}] [{c['label']}] [{c['class']}] {c['text']} — {c['outlet']}, {c['url']} — "
                             f"money: {c['money']}")
        lines.append("")
    lines.append("## Persistence")
    if pers:
        lines.append(f"Items that were in kimi/{yday}.md and are back (persistence, not confirmation):")
        lines += pers
    else:
        lines.append(f"No match found with kimi/{yday}.md." if yfile.exists() else f"No kimi file for {yday} to compare.")
    lines += ["", "## Silences"]
    empty = [f"{n:02d}" for n in HEADINGS if not any(c["domain"] == n for c in kept)]
    if empty:
        lines.append(f"- No item passed the link and date check in domains {', '.join(empty)}.")
    for r in results:
        for s in r["silences"]:
            lines.append(f"- {r['name']} (DeepSeek's note): {one_line(s, 300)}")
    lines += ["", "## Could not see",
              "- Kimi itself: the plan lapsed 12/2; this desk is DeepSeek's search engine standing in, not Kimi's reading."]
    for r in results:
        v = per_region[r["key"]]
        if not r["ok"]:
            lines.append(f"- {r['name']}: the DeepSeek call failed ({one_line(r['error'], 120)}); nothing from there tonight.")
        elif v["kept"] == 0:
            lines.append(f"- {r['name']}: DeepSeek gave {v['given']} items and none passed the link and date check.")
    if blocked_hosts:
        lines.append("- Pages that would not open for the script (blocked or busy): "
                     + ", ".join(f"{h} ({n})" for h, n in sorted(blocked_hosts.items(), key=lambda x: -x[1])) + ".")
    if dead_hosts:
        lines.append("- Dead links among DeepSeek's own search results: "
                     + ", ".join(f"{h} ({n})" for h, n in sorted(dead_hosts.items(), key=lambda x: -x[1])) + ".")
    for r in results:
        for s in r["could_not_see"]:
            lines.append(f"- {r['name']} (DeepSeek's note): {one_line(s, 300)}")
    text = "\n".join(lines).rstrip() + "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    st["seconds"] = round(time.time() - t0)
    st["persistence"] = len(pers)
    st["kept_items"] = [{"region": c["region"], "how": c["how"], "url": c["url"]} for c in kept]
    st["dropped_items"] = dropped
    side = out.with_name(out.stem + ".standin.json")
    side.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out.name} ({len(text)} chars) in {st['seconds']}s; searches {searches}, tokens in {tok_in} out {tok_out}")
    print(check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
