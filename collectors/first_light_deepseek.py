"""first_light_deepseek.py - DeepSeek stands in for Kimi's First Light desk when Kimi can't run (12/2/2026, Claude Code).

Why: Kimi's plan lapsed 12/2. Jaron: "Grok can't just cover Kimi. Kimi has sources grok or any American AI doesn't have."
First Light adds 28-47 links a day that no other desk has (collectors/first_light_adds.log). DeepSeek's API has its own
in-house search engine that reads Chinese and other local-language sources (tested 12/2 7:35 PM: 36 searches, 132 sites incl.
news.cn, sina, eastmoney, fmprc.gov.cn, kremlin.ru, naver, Sky News Arabia). It is still NOT Kimi: the file says so on line 2.

Called by run_kimi.ps1 only when the Kimi CLI fails. Writes kimi/<day>.md and exits 0, or writes nothing and exits 1.
usage: python collectors/first_light_deepseek.py YYYY-MM-DD [--out path]
The key is loaded inside (AI-Shared tools/settings.py) and never printed.
"""
import json, re, sys, urllib.request, urllib.error
from datetime import date, timedelta
from pathlib import Path

WATCH = Path(r"C:\Users\lilli\Projects\watch")
sys.path.insert(0, r"C:\Users\lilli\AI-Shared\tools")
import settings as S  # noqa: E402

STANDIN = ("STAND-IN - written by DeepSeek (its own search engine, Chinese and other local-language sources) from the same task, "
           "because the Kimi plan lapsed 12/2. This is not Kimi's own view.")


def read(p, limit=None):
    try:
        t = Path(p).read_text(encoding="utf-8", errors="replace")
        return t[:limit] if limit else t
    except Exception:
        return ""


DEAD_CODES = {404, 410}          # gone = most likely a made-up link; 401/403/429/5xx = blocked or busy, not proof of anything
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}


def date_marks(day):
    """Ways a page or URL can show it is from `day` or the 2 days before (Jaron 12/2: 'make sure they are current')."""
    d0 = date.fromisoformat(day[:10])
    marks = []
    for k in range(3):
        d = d0 - timedelta(days=k)
        mon, full = d.strftime("%b"), d.strftime("%B")
        marks += [d.isoformat(), d.strftime("%Y/%m/%d"), d.strftime("%Y%m%d"), d.strftime("%Y_%m_%d"), d.strftime("%d.%m.%Y"),
                  f"{full} {d.day}, {d.year}", f"{mon} {d.day}, {d.year}", f"{d.day} {full} {d.year}", f"{d.day} {mon} {d.year}",
                  f"{d.year}年{d.month}月{d.day}日", f"{d.year}.{d.month:02d}.{d.day:02d}", f"{d.year}-{d.month}-{d.day}"]
    return marks


def check_link(url, marks):
    """-> (state, current): state is 'ok', 'dead' or 'blocked'; current = a date from the last 2 days is in the URL or page."""
    cur = any(m in url for m in marks)
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as resp:
            page = resp.read(400_000).decode("utf-8", errors="replace")
        return "ok", cur or any(m in page for m in marks)
    except urllib.error.HTTPError as e:
        return ("dead" if e.code in DEAD_CODES else "blocked"), cur
    except Exception as e:
        s = str(e).lower()
        gone = any(w in s for w in ("getaddrinfo", "name or service", "nodename", "no address", "11001"))
        return ("dead" if gone else "blocked"), cur


def verify(text, day):
    """Open every link, drop items whose links are all dead, and say how many were current. -> (text, stats)."""
    from concurrent.futures import ThreadPoolExecutor
    urls = sorted({u.rstrip(".,;:)]>'\"") for u in re.findall(r"https?://[^\s\)\]>\"'<]+", text)})
    marks = date_marks(day)
    with ThreadPoolExecutor(max_workers=12) as ex:
        res = dict(zip(urls, ex.map(lambda u: check_link(u, marks), urls)))
    dead = {u for u, (st, _) in res.items() if st == "dead"}
    kept, removed = [], 0
    for line in text.split("\n"):
        lu = [u.rstrip(".,;:)]>'\"") for u in re.findall(r"https?://[^\s\)\]>\"'<]+", line)]
        if line.lstrip().startswith("- ") and lu and all(u in dead for u in lu):
            removed += 1
            continue
        kept.append(line)
    st = {"links": len(urls), "opened": sum(1 for s, _ in res.values() if s == "ok"),
          "blocked": sum(1 for s, _ in res.values() if s == "blocked"), "dead": len(dead),
          "current": sum(1 for _, c in res.values() if c), "items_removed": removed}
    # "Fails by a wide margin" (Jaron 12/2): fewer than 12 links shown current, or under half the links open at all.
    st["verdict"] = "ok" if st["current"] >= 12 and st["opened"] >= 0.5 * max(1, st["links"]) else "weak"
    return "\n".join(kept), st


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else WATCH / "kimi" / f"{day}.md"
    try:
        yday = (date.fromisoformat(day[:10]) - timedelta(days=1)).isoformat()
    except ValueError:
        yday = ""
    prompt = (
        f"You are DeepSeek, standing in tonight for Kimi, the writer of the First Light desk (the Eastern Hemisphere desk), because "
        f"Kimi's subscription lapsed. Today is {day} (America/Indiana/Indianapolis). Do exactly what TASK.txt says, in the exact "
        f"shape FORMAT.md shows, using your web search heavily for the last 24 hours. Search in Chinese, Japanese, Korean, Hindi, "
        f"Russian, Arabic and other local languages as well as English, and prefer primary and local-language sources (the source "
        f"stack in DESK-PLAN.md). Name the outlet and the URL for every item.\n\n"
        f"Output ONLY the finished markdown file, nothing before or after it. Line 1: '# kimi capture — {day}'. Line 2 exactly: "
        f"'{STANDIN}'. Line 3: 'Writer: kimi | Model: DeepSeek V4.1 Flash (stand-in for Kimi) | Time: <local time>'. Then the "
        f"Window, Sources and 'Status:' lines, then every domain heading 01-22, then Persistence, Silences, Could not see.\n\n"
        f"=== TASK.txt ===\n{read(WATCH / 'kimi' / 'TASK.txt')}\n\n=== README.md ===\n{read(WATCH / 'README.md')}\n\n"
        f"=== FORMAT.md ===\n{read(WATCH / 'FORMAT.md')}\n\n=== DESK-PLAN.md (Kimi's source stack) ===\n{read(WATCH / 'kimi' / 'DESK-PLAN.md')}\n\n"
        f"=== Yesterday's First Light file ({yday}), for Persistence ===\n{read(WATCH / 'kimi' / f'{yday}.md', 30000)}\n"
    )
    key = S._env()["DEEPSEEK_API_KEY"]
    for max_tokens in (32000, 16000, 8192):
        body = {"model": "deepseek-flash", "temperature": 0.2, "max_tokens": max_tokens,
                "tools": [{"type": "deepseek_web_search"}, {"type": "deepseek_read_url"}],
                "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=1200))
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code == 400 and "max_tokens" in msg:
                continue
            print(f"DeepSeek HTTP {e.code}: {msg}")
            return 1
        except Exception as e:
            print(f"DeepSeek call failed: {str(e)[:200]}")
            return 1
    else:
        print("DeepSeek refused every max_tokens size")
        return 1
    text = (r["choices"][0]["message"].get("content") or "").strip()
    text = re.sub(r"^```(?:markdown|md)?\s*\n|\n```\s*$", "", text).strip()
    if not text.startswith("# kimi capture"):
        i = text.find("# kimi capture")
        text = text[i:] if i >= 0 else text
    if STANDIN not in text[:600]:   # the label must be there, whatever the model did
        lines = text.split("\n", 1)
        text = lines[0] + "\n" + STANDIN + "\n" + (lines[1] if len(lines) > 1 else "")
    if len(text) < 3000 or "## " not in text:
        print(f"DeepSeek answer too short or not in shape ({len(text)} chars); not written")
        return 1
    text, st = verify(text, day)
    check = (f"Link check (script, not the model): {st['opened']} of {st['links']} links opened, {st['current']} showed a date from "
             f"the last 2 days, {st['blocked']} were blocked or busy, {st['dead']} were dead and their {st['items_removed']} items removed. "
             f"Verdict: {st['verdict']}.")
    text = text.replace(STANDIN, STANDIN + "\n" + check, 1)
    if st["verdict"] == "weak":
        text = re.sub(r"(?im)^Status:\s*\w+", "Status: thin", text, count=1)
    out.write_text(text + "\n", encoding="utf-8")
    u = r.get("usage", {})
    side = out.with_name(out.stem + ".standin.json")   # read by collectors/sources_notice.py for the Heads up note
    side.write_text(json.dumps({"day": day, "writer": "DeepSeek", **st}, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out.name} ({len(text)} chars; searches {u.get('server_tool_use', {}).get('tool_search')}, "
          f"tokens in {u.get('prompt_tokens')} out {u.get('completion_tokens')}); {check}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
