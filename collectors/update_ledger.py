"""Story ledger updater: the news show's long memory (added 12/4/2026).

Why: Jaron (12/4 6:11 AM) wants the news never to treat something already established as new, or as a "claim", just because
the writer only sees today's desks. stories/LEDGER.md keeps the ongoing stories with what is confirmed, what is still a
claim, and what was settled since (and when). The writer reads it first (heartbeat-observatory/news/WRITER.md).

Runs once a day at 10:15 AM (Windows task "Watch Story Ledger", pythonw, windowless), after the show and outside the
2:38-8:00 AM news window. It never runs inside that window, even if Windows starts it late.

One run:
  1. git pull --rebase (watch repo), so it works on the newest ledger.
  2. Reads today's desk files (claude, codex, kimi, grok, perplexity, deepseek, msi, grok gaps), today's must-cover list
     (wire/D-top.md, links stripped), today's episode (site repo news/episodes/D.json, spoken lines only), the current
     stories/LEDGER.md and stories/ARCHIVE.md.
  3. Asks ONE model for the updated ledger: Claude Sonnet 5.5 headless on Jaron's plan (claude -p, only the Read tool,
     prompt in a file fed on stdin). If that fails or its answer fails the checks, DeepSeek v4-pro over the API (no tools).
  4. Checks the answer: the entry shape, at most 25 stories, unique tags, size, every old story kept / archived / merged,
     stories quiet 21+ days archived, no "last seen" going backwards, no settled history wiped.
  5. Writes stories/LEDGER.md (+ ARCHIVE.md, SOURCES.md), commits and pushes ONLY stories/.
  Logs one line per run to collectors/ledger_runs.log. Never crashes loudly: if both models fail, the ledger stays as it
  was and one mailbox note goes to claude.

Keys come from ~/.secrets/keys.env inside the script (common.keys()) and are never printed.

Usage: update_ledger.py [--dry-run] [--check] [--date=YYYY-MM-DD] [--no-push] [--model=claude|deepseek] [--force-window]
  --dry-run       the whole run including the model call; prints the new ledger and the check result; writes nothing,
                  no git (only the prompt goes to a temp file, outside the repo).
  --check         no model: checks the current LEDGER.md and ARCHIVE.md and prints the prompt size.
  --model=...     use only that model.
  --force-window  allow a run inside the 2:38-8:00 AM news window (testing only).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, TZ, keys  # noqa: E402

WATCH = str(ROOT)
STORIES = os.path.join(WATCH, "stories")
LEDGER = os.path.join(STORIES, "LEDGER.md")
ARCHIVE = os.path.join(STORIES, "ARCHIVE.md")
RECHECK = os.path.join(STORIES, "RECHECK.md")
SOURCES = os.path.join(STORIES, "SOURCES.md")
LOG = os.path.join(WATCH, "collectors", "ledger_runs.log")
SITE = r"C:\Users\lilli\Projects\heartbeat-observatory"
MAILBOX = r"C:\Users\lilli\AI-Shared\tools\mailbox.py"
CLAUDE = os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe")
CLAUDE_MODEL = "claude-sonnet-5-6"   # 12/23 (Jaron): Sonnet 5.6; falls back to 5.5 if the CLI refuses the name
CLAUDE_FALLBACK = "claude-sonnet-5-5"
DEEPSEEK_MODEL = "deepseek-v4-pro"
DESKS = ["claude", "codex", "kimi", "grok", "perplexity", "deepseek", "msi"]
MAX_STORIES = 22        # 12/9: from 25; 25 full stories had grown past the hard byte limit (34K answers)
QUIET_DAYS = 21
SOFT_BYTES = 24000      # the target: small enough that the writer reads it every day (12/4: raised from 20K)
HARD_BYTES = 32000      # over this the answer is rejected (12/4: raised from 24K; Sonnet answers ran 24-26K)
DESK_CAP = 60000        # longest single desk file put in the prompt (characters)
NEWS_WINDOW = (dt.time(2, 38), dt.time(8, 0))
CLAUDE_TIMEOUT = 1200
DEEPSEEK_TIMEOUT = 900
NOWIN = 0x08000000 if os.name == "nt" else 0
PRIVATE_WORDS = ["Jaron", "Lillith", "Audrey"]   # news stories only: the ledger never carries the family
BULLETS = ["- Now:", "- Confirmed", "- Claims still open:", "- Settled since:", "- Watch for:"]
HEAD_RE = re.compile(r"^## \[([a-z0-9][a-z0-9-]{0,30})\] (.+?) \(since (\d{1,2}/\d{1,2}(?:/\d{2,4})?); "
                     r"last seen (\d{1,2}/\d{1,2}(?:/\d{2,4})?)\)\s*$")

ARGS = sys.argv[1:]
DRY = "--dry-run" in ARGS
CHECK = "--check" in ARGS
NO_PUSH = "--no-push" in ARGS or DRY
ONLY = next((a.split("=", 1)[1] for a in ARGS if a.startswith("--model=")), "")
NOW = dt.datetime.now(TZ)
DAY = next((a.split("=", 1)[1] for a in ARGS if a.startswith("--date=")), NOW.strftime("%Y-%m-%d"))
TODAY = dt.date.fromisoformat(DAY)
MD = f"{TODAY.month}/{TODAY.day}"


def say(*a, **kw):
    try:
        print(*a, flush=True, **kw)
    except Exception:
        pass


def log(msg):
    if DRY or CHECK:
        return
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now(TZ):%Y-%m-%d %H:%M} {msg}\n")
    except Exception:
        pass


def git(*a, timeout=120):
    """Retries while another desk holds the index lock; a timeout comes back as a failed result instead of raising."""
    r = None
    for _ in range(6):
        try:
            r = subprocess.run(["git", *a], cwd=WATCH, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(a, 124, "", f"git {a[0]} timed out")
        if r.returncode == 0 or "index.lock" not in (r.stderr or ""):
            return r
        time.sleep(10)
    return r


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return default


# ---------- dates ----------
def to_date(md):
    """'12/4' -> a date in the past year (never after today); '12/4/2025' -> that date."""
    parts = [int(x) for x in md.split("/")]
    if len(parts) == 3:
        y = parts[2] + (2000 if parts[2] < 100 else 0)
        return dt.date(y, parts[0], parts[1])
    d = dt.date(TODAY.year, parts[0], parts[1])
    return d if d <= TODAY else dt.date(TODAY.year - 1, parts[0], parts[1])


# ---------- ledger parsing ----------
def split_ledger(text):
    """(header text, [entry text...]) - the header is everything before the first '## ' line."""
    m = re.search(r"(?m)^## ", text)
    if not m:
        return text.strip(), []
    head, body = text[:m.start()].rstrip(), text[m.start():]
    entries = [e.strip() for e in re.split(r"(?m)^(?=## )", body) if e.strip()]
    return head, entries


def parse_entry(e):
    lines = [ln.rstrip() for ln in e.splitlines() if ln.strip() and ln.strip() not in ("---", "***", "```")]
    m = HEAD_RE.match(lines[0]) if lines else None
    if not m:
        raise ValueError("bad header line: " + (lines[0][:120] if lines else "(empty)"))
    if len(lines) != 6:
        raise ValueError(f"[{m.group(1)}] has {len(lines) - 1} bullet lines, needs exactly 5")
    for want, got in zip(BULLETS, lines[1:]):
        if not got.startswith(want):
            raise ValueError(f"[{m.group(1)}] line should start '{want}', got: {got[:60]}")
    return {"tag": m.group(1), "title": m.group(2), "since": m.group(3), "last": m.group(4),
            "confirmed": lines[2], "settled": lines[4], "text": "\n".join(lines)}


def parse_all(entries):
    out, errs = [], []
    for e in entries:
        try:
            out.append(parse_entry(e))
        except ValueError as x:
            errs.append(str(x))
    return out, errs


def archive_entries(text):
    _, entries = split_ledger(re.sub(r"(?s)<!--.*?-->", "", text))
    return parse_all(entries)[0]


# ---------- inputs ----------
def strip_links(text):
    text = re.sub(r"\s*·\s*[a-z0-9.-]+ https?://\S+", "", text)
    text = re.sub(r"https?://\S+", "", text)
    return text


def episode_text(day):
    raw = read(os.path.join(SITE, "news", "episodes", f"{day}.json"))
    if not raw and not (DRY or CHECK):
        try:
            subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=SITE, capture_output=True, timeout=120,
                           stdin=subprocess.DEVNULL, creationflags=NOWIN)
            r = subprocess.run(["git", "show", f"origin/main:news/episodes/{day}.json"], cwd=SITE, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL,
                               creationflags=NOWIN)
            raw = r.stdout if r.returncode == 0 else ""
        except Exception:
            raw = ""
    if not raw:
        return "(no episode file for today)"
    try:
        ep = json.loads(raw)
    except Exception:
        return "(episode file did not parse)"
    out = [f"Episode {ep.get('date', day)}: {ep.get('title', '')}"]
    for s in ep.get("segments", []):
        if s.get("kind") in ("open", "close", "wire"):
            continue
        out.append(f"\n[{s.get('id', '')}] {s.get('strap', '')} (status: {s.get('status', '')})")
        for ln in s.get("lines", []):
            out.append(f"  {ln.get('who', '')}: {ln.get('text', '')}")
    sk = ep.get("skipped") or []
    if sk:
        out.append("\nSkipped by the writer:")
        out += [f"- {x.get('item', '')} ({x.get('why', '')})" for x in sk if isinstance(x, dict)]
    return "\n".join(out)


def gather(day):
    parts, seen = [], []
    for d in DESKS:
        t = read(os.path.join(WATCH, d, f"{day}.md"))
        if t:
            seen.append(d)
            if len(t) > DESK_CAP:
                t = t[:DESK_CAP] + f"\n[... cut at {DESK_CAP} characters; full file: {d}/{day}.md ...]"
            parts.append(f"===== DESK FILE {d}/{day}.md =====\n{t}")
    t = read(os.path.join(WATCH, "grok", f"{day}-gaps.md"))
    if t:
        seen.append("grok-gaps")
        parts.append(f"===== DESK FILE grok/{day}-gaps.md (blind-spot check) =====\n{t}")
    t = read(os.path.join(WATCH, "wire", f"{day}-top.md"))
    if t:
        seen.append("wire-top")
        parts.append(f"===== MUST-COVER LIST wire/{day}-top.md (links removed; outlet counts kept) =====\n{strip_links(t)[:60000]}")
    return "\n\n".join(parts), seen


# ---------- the prompt ----------
def fresh_recheck(today):
    report = read(RECHECK)
    stamp = re.match(r"# Archive re-check — (\d{4}-\d{2}-\d{2})\n", report)
    if not stamp:
        return ""
    try:
        age = (today - dt.date.fromisoformat(stamp[1])).days
    except ValueError:
        return ""
    if not 0 <= age <= 2:
        return ""
    sections = re.search(r"(?ms)^## Likely back\n.*?^## Maybe\n.*?(?=^## Checked, quiet\n)", report)
    if not sections:
        return ""
    eligible = {entry["tag"] for entry in archive_entries(read(ARCHIVE))}
    eligible.difference_update(entry["tag"] for entry in archive_entries(read(LEDGER)))
    items = re.finditer(r"(?m)^- \[([a-z0-9-]+)\][^\n]*(?:\n[^\S\n]+[^\n]+)*", sections[0])
    return "\n".join(item[0] for item in items if item[1] in eligible)


def build_prompt(day, ledger_text, archive_text, desks, episode, must_archive, recheck="", full=True):
    # full = the ledger is at the story cap or over the size target (main() uses check()'s own early-archive test).
    # Only then may a return be paired with archiving another story; otherwise check() rejects the early archive.
    swap = (f"The ledger is at its limits (at most {MAX_STORIES} stories, about {SOFT_BYTES:,} characters), "
            "so if you bring one back you MUST archive the least-live other story in the same answer. "
            if full else
            "The ledger has room, so bring it back without archiving any other story for it. ")
    recheck_block = (
        "\n\n===== WEEKLY ARCHIVE RE-CHECK (stories/RECHECK.md) =====\n"
        "Weak keyword hints from the weekly archive re-check, not proof. Bring back AT MOST ONE of these stories, "
        "and only if today's desks or the lines below show a NEW development after it was archived "
        "(a new event or a new confirmed fact, not a repeat mention). " + swap +
        "If nothing below is clearly new, leave the === UNARCHIVED === section as the single word: none.\n\n" + recheck
    ) if recheck else ""
    return f"""You keep the STORY LEDGER for Heartbeat News, a daily news show. The ledger is the show's long memory: the writer
reads only today's desk files, so the ledger tells it which stories are ongoing, what is already CONFIRMED, what is still a
CLAIM, and what was settled since. Jaron's rule: nothing already established may be treated as new, or called a claim or
speculation, just because today's source repeats it.

Today is {day} ({MD}). Update the ledger with today's desk files and today's aired episode, below.

LABEL RULES (the desks' own):
- Confirmed = seen in a primary source (an official statement, filing, government page, company release, transcript, webcast)
  or the subject's own words. Name the source briefly in brackets or words.
- Claim = someone asserts it, unproven. Theory = speculation.
- A fact stays Confirmed once a primary source showed it. Repetition, outlet counts and confident headlines NEVER upgrade a
  claim to Confirmed.
- When a claim is later confirmed or debunked, move it to "Settled since" with the date and what settled it.
- If today's desks contradict a Confirmed fact, report the new fact and say in "Settled since" that it changes the earlier
  picture (with the date). Never silently delete history.

WHAT TO DO:
1. For each ledger story touched today: add new confirmed facts (with M/D dates), update "Now", update "last seen" to {MD},
   move settled claims, refresh "Watch for". Keep the first-confirmed dates and the "Settled since" traps (they are what
   stops the show treating old news as new). Compress older details if you need room; do not drop the anchoring facts.
2. Open a NEW story only for things that will come back: ongoing wars and crises, investigations, court cases, elections,
   outbreaks, market trends, a death with follow-ups, a big new event. Not one-day items. New stories get a new short
   lowercase tag like [sarov] (letters, digits, dashes).
3. Stories whose last seen is {QUIET_DAYS}+ days ago are closed: move them to the ARCHIVED section. Must archive today:
   {", ".join(must_archive) if must_archive else "none"} (unless today's news touched them, then update last seen instead).
4. At most {MAX_STORIES} stories in the ledger. If a new story would push it over, archive the least live story (oldest
   last seen) and say so in CHANGES.
5. If a story in the ARCHIVE came back today, bring it back into the ledger with its history (same tag) and list the tag
   under UNARCHIVED.
6. Never change an existing story's [tag]. You may reword titles. If two stories really became one, keep one tag and list
   "oldtag -> keptag" under MERGED.
7. Order the ledger by how live each story is (most active and important first).
8. Keep the whole ledger (entries only) under {SOFT_BYTES:,} characters; {HARD_BYTES:,} is the hard limit. The ledger you
   were given is about {len(ledger_text):,} characters now{(" - TOO BIG: cut it this run" if len(ledger_text) > SOFT_BYTES else "")}. To cut,
   ARCHIVE the least live stories whole (they keep every fact in the archive) and keep each line short; do NOT reword or
   drop Confirmed facts of the stories you keep (a check rejects lost Confirmed facts). At most {MAX_STORIES} stories.
9. News stories only. Nothing private, no family matters, nothing about the people who run the show.
10. Plain words, short sentences. Dates as M/D (2026 unless a year is written).

EXACT SHAPE of every story (six lines, nothing else, one blank line between stories):
## [tag] Title (since M/D; last seen M/D)
- Now: ...
- Confirmed: ...
- Claims still open: ...
- Settled since: ...
- Watch for: ...
(The Confirmed line may read "- Confirmed (that these were SAID, not that they are true): ..." for allegation stories. Use
"Nothing yet." when a line has nothing.)

You may use the Read tool to open full files under {WATCH} (for example wire/{day}.md, the full hourly wire) if you need to
check something. Do not try to write or edit anything.

ANSWER FORMAT - exactly these markers, in this order, nothing before the first marker:
=== LEDGER ===
(every story, full entries, in order; do NOT include the header lines - the script keeps the header)
=== ARCHIVED ===
(full entries of stories moved to the archive today, same shape; or the single word: none)
=== UNARCHIVED ===
(one tag per line of archive stories brought back; or none)
=== MERGED ===
(one "oldtag -> keptag" per line; or none)
=== SOURCES ===
(one line per new or changed fact: "- [tag] short fact -> deskfolder/{day}.md"; or none)
=== CHANGES ===
(one plain line per change: new story, fact added, claim settled, story archived; or none)
=== END ===

===== CURRENT LEDGER (stories/LEDGER.md) =====
{ledger_text}

===== ARCHIVE (stories/ARCHIVE.md; closed stories, for bringing one back) =====
{archive_text[-30000:]}{recheck_block}

===== TODAY'S AIRED EPISODE ({day}, spoken lines) =====
{episode[:60000]}

===== TODAY'S DESK FILES =====
{desks}
"""


# ---------- models ----------
def ask_claude(pfile):
    exe = CLAUDE if os.path.exists(CLAUDE) else "claude"
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)          # Jaron's plan, not API billing
    tok = keys().get("CLAUDE_CODE_OAUTH_TOKEN")
    if not tok:
        raise RuntimeError("CLAUDE_CODE_OAUTH_TOKEN missing from keys.env")
    env["CLAUDE_CODE_OAUTH_TOKEN"] = tok
    for model in (CLAUDE_MODEL, CLAUDE_FALLBACK):
        cmd = [exe, "-p", "--model", model, "--tools", "Read", "--allowedTools", "Read",
               "--permission-mode", "default", "--add-dir", WATCH, "--no-session-persistence", "--strict-mcp-config",
               "--output-format", "text"]
        with open(pfile, encoding="utf-8") as f:
            r = subprocess.run(cmd, stdin=f, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=CLAUDE_TIMEOUT, env=env, cwd=WATCH, creationflags=NOWIN)
        refused = re.search(r"(?i)model.{0,80}(not.found|not.available|invalid|unknown|does not exist|not supported)",
                            (r.stderr or "") + (r.stdout or "")) if r.returncode != 0 else None
        if not refused:
            break
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"claude exit {r.returncode}: {(r.stderr or r.stdout or '')[-300:].strip()}")
    return r.stdout


def ask_deepseek(pfile):
    k = keys().get("DEEPSEEK_API_KEY")
    if not k:
        raise RuntimeError("DEEPSEEK_API_KEY missing from keys.env")
    prompt = read(pfile)
    body = {"model": DEEPSEEK_MODEL, "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + k})
    with urllib.request.urlopen(req, timeout=DEEPSEEK_TIMEOUT) as r:
        return json.load(r)["choices"][0]["message"]["content"]


# ---------- answer parsing and checks ----------
SECTIONS = ["LEDGER", "ARCHIVED", "UNARCHIVED", "MERGED", "SOURCES", "CHANGES", "END"]


def sections(ans):
    ans = ans.replace("\r\n", "\n")
    out = {}
    for i, name in enumerate(SECTIONS[:-1]):
        m = re.search(rf"(?m)^=== {name} ===\s*$", ans)
        if not m:
            raise ValueError(f"marker '=== {name} ===' missing")
        nxt = re.search(rf"(?m)^=== {SECTIONS[i + 1]} ===\s*$", ans[m.end():])
        if not nxt:
            raise ValueError(f"marker '=== {SECTIONS[i + 1]} ===' missing")
        body = ans[m.end():m.end() + nxt.start()].strip()
        body = re.sub(r"^```[a-z]*\n|\n```$", "", body).strip()
        out[name] = "" if body.lower() in ("none", "none.", "(none)") else body
    return out


def tag_list(body):
    out = []
    for ln in body.splitlines():
        m = re.search(r"[a-z0-9][a-z0-9-]*", ln.lower().lstrip("-*[ "))
        if m:
            out.append(m.group(0))
    return out


def check(old, old_archive, sec):
    """Returns (new_entries, archived_entries, unarchived_tags, problems, notes)."""
    problems, notes = [], []
    new, errs = parse_all(split_ledger(sec["LEDGER"])[1])
    problems += errs
    arch, aerrs = parse_all(split_ledger(sec["ARCHIVED"])[1]) if sec["ARCHIVED"] else ([], [])
    problems += ["archived: " + e for e in aerrs]
    unarch = tag_list(sec["UNARCHIVED"]) if sec["UNARCHIVED"] else []
    merged = {}
    for ln in (sec["MERGED"].splitlines() if sec["MERGED"] else []):
        m = re.match(r"^\W*\[?([a-z0-9-]+)\]?\s*->\s*\[?([a-z0-9-]+)\]?", ln.strip())
        if m:
            merged[m.group(1)] = m.group(2)
    if not new:
        problems.append("no stories in the ledger answer")
    if len(new) > MAX_STORIES:
        problems.append(f"{len(new)} stories, the limit is {MAX_STORIES}")
    tags = [e["tag"] for e in new]
    dup = sorted({t for t in tags if tags.count(t) > 1})
    if dup:
        problems.append("duplicate tags: " + ", ".join(dup))
    body = "\n\n".join(e["text"] for e in new)
    size = len(body.encode("utf-8"))
    if size > HARD_BYTES:
        problems.append(f"ledger is {size:,} bytes, hard limit {HARD_BYTES:,}")
    elif size > SOFT_BYTES:
        notes.append(f"ledger is {size:,} bytes (target {SOFT_BYTES:,})")
    for w in PRIVATE_WORDS:
        if re.search(rf"\b{w}\b", body + sec["ARCHIVED"]):
            problems.append(f"private word '{w}' in the ledger (news stories only)")
    old_by = {e["tag"]: e for e in old}
    old_size = len("\n\n".join(e["text"] for e in old).encode("utf-8"))   # 12/9: for the early-archive rule
    new_by = {e["tag"]: e for e in new}
    arch_tags = {e["tag"] for e in arch}
    old_arch_tags = {e["tag"] for e in old_archive}
    for t in old_by:
        if t in new_by or t in arch_tags:
            continue
        if t in merged and merged[t] in new_by:
            notes.append(f"merged [{t}] into [{merged[t]}]")
            continue
        problems.append(f"story [{t}] was silently dropped (not kept, archived or merged)")
    for e in arch:
        if e["tag"] not in old_by:
            problems.append(f"archived [{e['tag']}] was not in the ledger")
            continue
        quiet = (TODAY - to_date(e["last"])).days
        if quiet < QUIET_DAYS and len(new) < MAX_STORIES and old_size <= SOFT_BYTES:   # 12/9: early archiving is fine when the old ledger was over the size target
            problems.append(f"archived [{e['tag']}] after only {quiet} quiet days while the ledger has room")
    for t in unarch:
        if t not in old_arch_tags:
            problems.append(f"unarchived [{t}] is not in the archive")
        elif t not in new_by:
            problems.append(f"unarchived [{t}] is missing from the ledger")
    # 12/4 (Jaron: never treat an established fact as new or as a claim): a kept story may not lose a Confirmed fact.
    # Each old Confirmed item (split on ';') must still appear in the new entry, judged by its date plus a few key words.
    for t, o in old_by.items():
        n = new_by.get(t)
        if not n or "confirmed" not in o:
            continue
        for item in [x.strip() for x in o["confirmed"].split(":", 1)[-1].split(";") if len(x.strip()) > 12]:
            words = [w for w in re.findall(r"[A-Za-z0-9/]{4,}", item)][:4]
            if words and sum(1 for w in words if w.lower() in n["text"].lower()) < max(1, len(words) - 1):
                problems.append(f"[{t}] lost a Confirmed fact: {item[:90]}")
    for t, e in new_by.items():
        try:
            last, since = to_date(e["last"]), to_date(e["since"])
        except Exception:
            problems.append(f"[{t}] has a bad date")
            continue
        if last > TODAY:
            problems.append(f"[{t}] last seen {e['last']} is after today")
        if since > last:
            problems.append(f"[{t}] since {e['since']} is after last seen {e['last']}")
        if t in old_by:
            try:
                if last < to_date(old_by[t]["last"]):
                    problems.append(f"[{t}] last seen went backwards ({old_by[t]['last']} -> {e['last']})")
            except Exception:
                pass
            was = old_by[t]["settled"].lower()
            now = e["settled"].lower()
            if not re.search(r"nothing yet|none\b", was) and re.search(r"^- settled since:\s*(nothing yet|none)\.?\s*$", now):
                problems.append(f"[{t}] 'Settled since' history was wiped")
        elif t in old_arch_tags and t not in unarch:
            notes.append(f"[{t}] came back from the archive (not listed under UNARCHIVED; treated as unarchived)")
            unarch.append(t)
        elif t in unarch:
            notes.append(f"[{t}] back from the archive")
        else:
            notes.append(f"new story [{t}]")
    for t, e in new_by.items():   # stories quiet 21+ days must leave the ledger unless they came back today
        try:
            if (TODAY - to_date(e["last"])).days >= QUIET_DAYS:
                problems.append(f"[{t}] is quiet {QUIET_DAYS}+ days and should be archived")
        except Exception:
            pass
    return new, arch, unarch, problems, notes


# ---------- writing ----------
def write_all(head, new, arch, unarch, sec, model):
    stamp = f"{dt.datetime.now(TZ):%a %-m/%-d/%Y %-I:%M %p}" if os.name != "nt" else \
        dt.datetime.now(TZ).strftime("%a %#m/%#d/%Y %#I:%M %p")
    head_lines = head.splitlines()
    upd = (f"Last updated: {stamp} by collectors/update_ledger.py ({model}). Updated daily 10:15 AM. "
           "Sources: SOURCES.md; closed stories: ARCHIVE.md.")
    head_lines = [upd if ln.startswith("Last updated:") else ln for ln in head_lines]
    with open(LEDGER, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(head_lines).rstrip() + "\n\n" + "\n\n".join(e["text"] for e in new) + "\n")
    if arch or unarch:
        a = read(ARCHIVE).replace("\r\n", "\n")
        m = re.search(r"(?m)^(<!--|## )", a)
        ahead, rest = (a[:m.start()].rstrip(), a[m.start():]) if m else (a.rstrip(), "")
        for t in unarch:   # a story that came back leaves the archive (its history is now in the ledger)
            rest = re.sub(rf"(?ms)^## \[{re.escape(t)}\] .*?(?=^## |^<!--|\Z)", "", rest)
        block = ""
        if arch:
            block = (f"<!-- moved {TODAY.month}/{TODAY.day}/{TODAY.year} by update_ledger.py -->\n\n"
                     + "\n\n".join(e["text"] for e in arch) + "\n\n")
        rest = re.sub(r"\n{3,}", "\n\n", rest).strip()
        with open(ARCHIVE, "w", encoding="utf-8", newline="\n") as f:
            f.write(ahead + "\n\n" + block + rest + "\n")
    src = read(SOURCES)
    mark = "<!-- daily updates go below this line, newest first -->"
    block = (f"## Update {TODAY.month}/{TODAY.day}/{TODAY.year} ({model})\n"
             + (sec["SOURCES"] or "(no new sources listed)") + "\n\nChanges:\n" + (sec["CHANGES"] or "(none listed)") + "\n")
    if mark in src:
        src = src.replace(mark, mark + "\n\n" + block, 1)
    else:
        src = src.rstrip() + "\n\n" + block
    with open(SOURCES, "w", encoding="utf-8", newline="\n") as f:
        f.write(src)


def commit_push():
    a = git("add", "--", "stories")
    if a.returncode != 0:
        return "ADD FAILED: " + (a.stderr or "").strip()[:200]
    if git("diff", "--cached", "--quiet", "--", "stories").returncode == 0:
        return "nothing new to commit"
    c = git("commit", "-q", "-m", f"watch: story ledger {DAY}", "-m",
            "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "--", "stories")
    if c.returncode != 0:
        return "COMMIT FAILED: " + ((c.stderr or c.stdout) or "").strip()[:200]
    if NO_PUSH:
        return "committed, not pushed (--no-push)"
    for i in range(4):
        r = git("push", "-q")
        if r.returncode == 0:
            return "pushed"
        git("pull", "--rebase", "--autostash", "-q")
        time.sleep(2 ** (i + 1))
    return "PUSH FAILED: " + (r.stderr or "").strip()[:200]


def mailbox(subject, body):
    try:
        subprocess.run([sys.executable, MAILBOX, "send", "--from", "story-ledger", "--to", "claude", "--subject", subject[:120],
                        "--body", body], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                       creationflags=NOWIN)
    except Exception:
        pass


# ---------- main ----------
def main():
    t0 = time.time()
    clock = dt.datetime.now(TZ).time()
    if not (CHECK or DRY or "--force-window" in ARGS) and NEWS_WINDOW[0] <= clock < NEWS_WINDOW[1]:
        log(f"{DAY} skipped: inside the 2:38-8:00 AM news window")
        return
    if not (DRY or CHECK):
        p = git("pull", "--rebase", "--autostash", "-q")
        if p.returncode != 0:
            say("pull failed:", (p.stderr or "").strip()[:200])
    ledger_text = read(LEDGER)
    archive_text = read(ARCHIVE)
    head, entries = split_ledger(ledger_text)
    old, errs = parse_all(entries)
    old_archive = archive_entries(archive_text)
    if errs:
        say("CURRENT LEDGER PROBLEMS:", *errs, sep="\n  ")
    must_archive = []
    for e in old:
        try:
            if (TODAY - to_date(e["last"])).days >= QUIET_DAYS:
                must_archive.append(f"[{e['tag']}] (last seen {e['last']})")
        except Exception:
            pass
    desks, seen = gather(DAY)
    episode = episode_text(DAY)
    recheck = fresh_recheck(TODAY)
    old_size = len("\n\n".join(e["text"] for e in old).encode("utf-8"))   # same test as check()'s early-archive rule
    full = len(old) >= MAX_STORIES or old_size > SOFT_BYTES
    prompt = build_prompt(DAY, ledger_text, archive_text, desks or "(no desk files for today)", episode, must_archive,
                          recheck, full)
    if CHECK:
        size = len("\n\n".join(e["text"] for e in old).encode("utf-8"))
        say(f"ledger: {len(old)} stories, {size:,} bytes of entries ({len(ledger_text.encode('utf-8')):,} with header), "
            f"{len(errs)} shape problems; archive: {len(old_archive)} stories")
        say("tags:", " ".join(e["tag"] for e in old))
        say(f"to archive today (quiet {QUIET_DAYS}+ days): {', '.join(must_archive) or 'none'}")
        say(f"inputs for {DAY}: {', '.join(seen) or 'no desk files'}; episode: "
            f"{'yes' if not episode.startswith('(') else episode}; prompt {len(prompt):,} characters")
        say(f"fresh RECHECK.md: {'yes' if recheck else 'no'}")
        return
    if not seen:
        log(f"{DAY} skipped: no desk files for today")
        say("no desk files for", DAY)
        return
    pfile = os.path.join(tempfile.gettempdir(), f"story-ledger-prompt-{DAY}.md")
    with open(pfile, "w", encoding="utf-8") as f:
        f.write(prompt)
    order = [ONLY] if ONLY else ["claude", "deepseek"]
    tried = []
    for name in order:
        t1 = time.time()
        # 12/4: the first live run failed both models on fixable things (a stray header, one dropped story, an early archive,
        # lost Confirmed facts). So each model gets ONE repair try: its own answer back plus the exact failed checks.
        ask_file, problems, ans = pfile, [], ""
        for attempt in (1, 2):
            try:
                ans = ask_claude(ask_file) if name == "claude" else ask_deepseek(ask_file)
                raw = os.path.join(tempfile.gettempdir(), f"story-ledger-answer-{name}-{attempt}.txt")
                with open(raw, "w", encoding="utf-8") as f:
                    f.write(ans)
                sec = sections(ans)
                new, arch, unarch, problems, notes = check(old, old_archive, sec)
            except Exception as x:
                problems = [f"{type(x).__name__}: {str(x)[:200]}"]
                say(f"{name} try {attempt} failed after {time.time() - t1:.0f}s: {x}")
                break
            if not problems or attempt == 2:
                break
            say(f"{name} try 1 failed {len(problems)} checks; asking it to repair them")
            ask_file = os.path.join(tempfile.gettempdir(), f"story-ledger-repair-{DAY}-{name}.md")
            with open(ask_file, "w", encoding="utf-8") as f:
                f.write(prompt + "\n\n=== YOUR PREVIOUS ANSWER (it FAILED the checks below) ===\n" + ans +
                        "\n\n=== FAILED CHECKS: fix exactly these, change nothing else, and return the FULL corrected answer "
                        "in the same sections and format ===\n- " + "\n- ".join(problems) +
                        "\nReminders: never drop a story (keep it, archive it only if quiet 21+ days, or merge it with a MERGED line); "
                        "never remove a Confirmed fact; never wipe 'Settled since' history; every header must be "
                        "'## [tag] Title (since M/D; last seen M/D)' with a real story.\n")
        if problems and not ans:
            tried.append(f"{name}: " + "; ".join(problems[:3]))
            continue
        if problems:
            tried.append(f"{name}: failed checks: " + "; ".join(problems[:6]))
            say(f"{name} answer failed the checks ({time.time() - t1:.0f}s):", *problems, sep="\n  ")
            continue
        model = CLAUDE_MODEL if name == "claude" else DEEPSEEK_MODEL
        size = len("\n\n".join(e["text"] for e in new).encode("utf-8"))
        summary = (f"{DAY} ok {model} {time.time() - t1:.0f}s: {len(old)} -> {len(new)} stories, {size:,} bytes, "
                   f"archived {len(arch)}, back {len(unarch)}; " + ("; ".join(notes) if notes else "no notes"))
        if DRY:
            say("=" * 70, f"DRY RUN - nothing written. Model: {model}, {time.time() - t1:.0f}s", "=" * 70, sep="\n")
            say(summary)
            say("\nCHECKS: passed" + (" (" + "; ".join(notes) + ")" if notes else ""))
            say("\n--- NEW LEDGER ---\n" + "\n".join(head.splitlines()) + "\n\n" + "\n\n".join(e["text"] for e in new))
            say("\n--- ARCHIVED ---\n" + ("\n\n".join(e["text"] for e in arch) or "none"))
            say("\n--- SOURCES ---\n" + (sec["SOURCES"] or "none"))
            say("\n--- CHANGES ---\n" + (sec["CHANGES"] or "none"))
            return
        write_all(head, new, arch, unarch, sec, model)
        status = commit_push()
        log(summary + f"; git: {status}; total {time.time() - t0:.0f}s")
        say(summary, "|", status)
        if status.startswith(("ADD FAILED", "COMMIT FAILED", "PUSH FAILED")):
            mailbox(f"Story ledger git problem {DAY}", f"update_ledger.py wrote the new ledger but git said:\n{status}\n"
                    "Check C:\\Users\\lilli\\Projects\\watch (git status). Log: collectors/ledger_runs.log")
        return
    msg = f"{DAY} FAILED, ledger unchanged: " + " | ".join(tried)
    log(msg)
    say(msg)
    if not DRY:
        mailbox(f"Story ledger not updated {DAY}", "update_ledger.py could not update stories/LEDGER.md today; the ledger "
                "stays as it was (the show still reads it).\n\n" + "\n".join(tried) + "\n\nLast answers (if any): "
                + tempfile.gettempdir() + "\\story-ledger-answer-*.txt. Log: collectors/ledger_runs.log")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"{DAY} CRASH {type(e).__name__}: {e} | {traceback.format_exc(limit=3)[-400:]}".replace("\n", " "))
        say("crash:", e)
