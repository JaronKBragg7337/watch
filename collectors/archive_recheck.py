"""Re-check closed stories against recent local wire and desk files."""
from __future__ import annotations

import argparse
import calendar
from collections import Counter
from dataclasses import dataclass, field
import datetime as dt
import os
import re
import subprocess
import sys
import tempfile

from update_ledger import DESKS, HEAD_RE, LEDGER, MAILBOX, NOWIN, ROOT, TODAY, archive_entries, read, to_date


REPORT = ROOT / "stories" / "RECHECK.md"
ARCHIVE = ROOT / "stories" / "ARCHIVE.md"
REPORT_LIMIT = 5999
WORD = re.compile(r"[^\W_]+(?:['’][sS]\b)?")
COMMON = set("""
    about after again against allegations also an and are as at back be before being big bill both but by
    called case change claims closed confirmed could current day days death deaths first for from get
    do does earlier et five had has have her here him his how in into is it its last latest law legal
    like made many may more most must new next news no not now of off old on one only open other our
    out over part president read recent
    report reported reports said says second seen settled since some still such than that the their
    them then there these they this those through time today told two under update upon very via
    three ticker to was watch week were what when where whether which who will with without world would year yet you
    january february march april june july august september october november december
    jan feb mar apr jun jul aug sep sept oct nov dec
    monday tuesday wednesday thursday friday saturday sunday mon tue tues wed thu thur thurs fri sat sun
    reuters ap abc afp aljazeera axios bbc bloomberg businessday cbs cctv cna cnbc cnn dw espn
    exclusif focustaiwan fox france24 geekwire guardian independent jazeera kyodo nbc nhk npr nyt
    politico press scmp seneweb standard telegraph verge washingtonpost wire wsj xinhua yonhap
""".split())
OUTLETS = re.compile(
    r"\b(?:Associated Press|Al Jazeera|AP News|Business Insider|France 24|Google News|Japan Times|"
    r"Kerr Fatou|New York Times|Times of Israel|Wall Street Journal|Washington Post)\b", re.I
)
BODY_COMMON = set("""
    al army blue congress county court defense early election ex force governor high house local long
    ministry national nothing office opened origin outlets parliament released republic secretary senate
    ship south state supreme trump white us usa uk united
""".split())
CONTEXT_WORDS = set("""
    act centre chemical dirty exit failure files flight ground impeachment incident ipo korea launch
    martial nationwide nuclear pressure push replacement research shares stop talk ticker transparency war weapons
""".split())
BACKGROUND_NAMES = set("""
    beach germany iranian israeli kim korea la nws russia russians seoul syria ukraine un washington zelensky
""".split())
COMPOUND = re.compile(r"[^\W\d_]+(?:[-‑][^\W\d_]+)+")
LINK = re.compile(r"\[([^\]\n]+)\]\(https?://[^\s)]+\)|<?https?://[^\s<>]+>?", re.I)
SOURCE = re.compile(r"\s+(?:—\s*[^—\n]{0,150}\s+—|[—·]\s*[\w.-]+|[—·])\s*<?https?://.*", re.I)
PREAMBLE = re.compile(
    r"^(?:Writer:|Window:|Status:|Note:|Sections \d|STAND-IN\b|Blind-spot check\b|Built \d|"
    r"East set\b|Times below\b|Rule:|How it was built)", re.I
)
LABEL = re.compile(r"^(?:\[[^\]\n]+\]\s*)+")
OUTLET_COUNT = re.compile(r"^\[(\d+) outlets\]\s*")
MOVED = re.compile(r"<!-- moved (\d{1,2}/\d{1,2}/\d{4}) by update_ledger\.py -->")
KIMI_RECAP = re.compile(r"^\d{4}-\d{2}-\d{2} \(kimi, ##", re.I)
META = ("not reopened", "was not opened", "not chosen", "remain yesterday", "not back")


def word_key(word):
    return re.sub(r"['’]s$", "", word.casefold())


def words(text):
    return [word_key(word) for word in WORD.findall(text)]


def distinctive(word):
    return len(word) >= 2 and word[0].isalpha() and word not in COMMON


def story_keywords(tag, title, body):
    title = OUTLETS.sub(" ", title)
    title_words = {word for word in words(title) if distinctive(word) and word not in BODY_COMMON}
    for compound in COMPOUND.findall(title):
        parts = [part for part in words(compound) if distinctive(part)]
        if len(parts) > 1:
            title_words.difference_update(parts)
            title_words.add(" ".join(parts))
    names = Counter()
    body = OUTLETS.sub(" ", LINK.sub(lambda m: m[1] or "", body))
    for line in (title, *body.splitlines()):
        run = []
        previous = 0
        for match in WORD.finditer(line):
            word = word_key(match[0])
            if not re.fullmatch(r"[\s-]*", line[previous:match.start()]):
                run.clear()
            previous = match.end()
            if not match[0][0].isupper() or not distinctive(word):
                run.clear()
                continue
            run = (run + [word])[-4:]
            for length in range(2, len(run) + 1):
                phrase = run[-length:]
                if any(part not in BODY_COMMON for part in phrase):
                    names[" ".join(phrase)] += 1
            if word not in BODY_COMMON | BACKGROUND_NAMES:
                names[word] += 1
    # Keep recurring names and full names ahead of incidental capitalized words.
    ranked = sorted(names, key=lambda name: (-names[name], -name.count(" "), name))[:24]
    tag_term = " ".join(words(tag))
    title_names = re.findall(r"[^\W\d_]+(?: [^\W\d_]+)*", title)
    anchors = {tag_term}
    for name in title_names:
        proper = []
        for token in name.split() + [""]:
            if token and token[0].isupper() and word_key(token) in title_words - CONTEXT_WORDS:
                proper.append(word_key(token))
            elif proper:
                anchors.add(" ".join(proper))
                proper.clear()
    if tag == "sudan":
        anchors.add("rsf")
    if tag == "mlb-lockout":
        anchors.add("lockout")
    return {tag_term} | title_words | set(ranked), anchors


@dataclass
class Story:
    tag: str
    title: str
    window_start: dt.date
    pattern: re.Pattern
    anchor_pattern: re.Pattern
    anchors: frozenset = frozenset()
    days: set = field(default_factory=set)
    hits: set = field(default_factory=set)
    evidence: list = field(default_factory=list)
    covered: Counter = field(default_factory=Counter)
    wire_likely: bool = False

    @property
    def likely(self):
        return (len(self.days) >= 2 and len(self.hits) >= 3) or self.wire_likely


def match_pattern(terms):
    choices = sorted(terms, key=lambda term: (-term.count(" "), -len(term), term))
    return re.compile(r"\b(?:" + "|".join(map(re.escape, choices)) + r")\b")


def load_stories(text, moved_dates=None):
    stories = []
    for entry in archive_entries(text):
        tag, title = entry["tag"], entry["title"]
        body = entry["text"].split("\n", 1)[1]
        keywords, anchors = story_keywords(tag, title, body)
        # Match the longest phrase at a position so its component words cannot count again there.
        last = entry["last"]
        if last in {"2/29", "02/29"}:
            year = TODAY.year
            while not calendar.isleap(year) or dt.date(year, 2, 29) > TODAY:
                year -= 1
            last += f"/{year}"
        start = to_date(last)
        if moved_dates and tag in moved_dates:
            start = max(start, moved_dates[tag])
        stories.append(Story(tag, title, start, match_pattern(keywords), match_pattern(anchors), frozenset(anchors)))
    return stories


def archive_move_dates(text):
    moved_dates = {}
    moved = None
    for line in text.splitlines():
        if line.startswith("<!--"):
            match = MOVED.fullmatch(line)
            moved = to_date(match[1]) if match else None
        elif moved and (header := HEAD_RE.match(line)):
            moved_dates[header[1]] = moved
    return moved_dates


def is_meta(line):
    lower = line.casefold()
    return KIMI_RECAP.match(lower) or any(phrase in lower for phrase in META)


def passages(text):
    """Scan each list item on its own and join wrapped prose within a paragraph."""
    paragraph = []
    for raw_line in text.splitlines() + [""]:
        line = raw_line.strip()
        skip = line.startswith("#") or PREAMBLE.match(line) or is_meta(line.removeprefix("- "))
        separate = not line or skip or line.startswith(("- ", "* ", "> ")) or re.match(r"\d+[.)] ", line)
        if separate and paragraph:
            yield " ".join(paragraph), 0
            paragraph.clear()
        if line and not skip:
            line = SOURCE.sub("", line)
            line = LINK.sub(lambda m: m[1] or "", line)
            line = " ".join(line.split()).removeprefix("- ")
            outlets = OUTLET_COUNT.match(line)
            line = LABEL.sub("", line)
            if separate:
                yield line, int(outlets[1]) if outlets else 0
            else:
                paragraph.append(line)


def hit_count(hits, anchors=frozenset()):
    """A phrase counts once per word only when every word in it is a name of the story on its own
    ("mlb lockout" = 2: MLB and lockout); any other phrase is one thing ("southern california" = 1).
    12/9: counting every phrase per word let one place name pass the 2-hit gate alone."""
    return sum(len(hit.split()) if all(part in anchors for part in hit.split()) else 1 for hit in hits)


def scan(stories, first, last, live):
    if not stories:
        return
    earliest = min(story.window_start for story in stories)
    if earliest >= last:
        return
    first = max(first, earliest + dt.timedelta(days=1))
    for offset in range((last - first).days + 1):
        day = last - dt.timedelta(days=offset)
        active = [story for story in stories if day > story.window_start]
        if not active:
            continue
        wire_top = f"wire/{day}-top.md"
        paths = [wire_top] + [f"{desk}/{day}.md" for desk in DESKS]
        paths += [f"grok/{day}-gaps.md", f"wire/{day}.md"]
        wire_on_counted_day = {}
        for path in paths:
            for line, outlets in passages(read(ROOT / path)):
                if is_meta(line):
                    continue
                normalized = " ".join(words(line))
                best_live = None
                for story in active:
                    if not story.anchor_pattern.search(normalized):
                        continue
                    hits = set(story.pattern.findall(normalized))
                    score = hit_count(hits, story.anchors)
                    wire_match = path == wire_top and outlets >= 2
                    if score < 2 and not wire_match:
                        continue
                    if best_live is None:
                        best_live = max(((hit_count(set(s.pattern.findall(normalized)), s.anchors), s.tag) for s in live),
                                        default=(0, ""), key=lambda item: item[0])
                    if best_live[1] and best_live[0] >= score:
                        if score >= 2:
                            story.covered[best_live[1]] += 1
                        continue
                    excerpt = shorten(line, 200)
                    candidate = (day, score, path, excerpt, outlets if path == wire_top else 0)
                    if wire_match:
                        wire_on_counted_day.setdefault(story.tag, candidate)
                    if score < 2:
                        continue
                    story.days.add(day)
                    story.hits.update(hits)
                    keep_evidence(story.evidence, candidate)
        for story in active:
            if day in story.days and story.tag in wire_on_counted_day:
                story.wire_likely = True
                keep_evidence(story.evidence, wire_on_counted_day[story.tag])


def keep_evidence(evidence, candidate):
    if any(item[3].casefold() == candidate[3].casefold() for item in evidence):
        return
    evidence.append(candidate)
    # Show wire-top evidence first and otherwise prefer different days.
    ranked = sorted(evidence, key=lambda item: (item[2].endswith("-top.md"), item[1], item[0]), reverse=True)
    best_by_day = {}
    for item in ranked:
        best_by_day.setdefault(item[0], item)
    ordered = list(best_by_day.values()) + [item for item in ranked if item != best_by_day[item[0]]]
    evidence[:] = sorted(ordered, key=lambda item: item[2].endswith("-top.md"), reverse=True)[:3]


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def coverage(story):
    if not story.covered:
        return ""
    tag, count = story.covered.most_common(1)[0]
    return f" ({count} covered by [{tag}])"


def report_text(today, first, likely, maybe, quiet):
    groups = [("Likely back", likely), ("Maybe", maybe)]
    header = f"# Archive re-check — {today}\n\nWindow: {first} through {today} (inclusive)\n"
    quiet_tags = shorten(", ".join(story.tag + coverage(story) for story in quiet) or "None", 1800)
    footer = f"\n## Checked, quiet\n{quiet_tags}\n"
    omitted = "_Additional matches omitted to fit the report._\n"
    budget = REPORT_LIMIT - len(header + footer) - sum(len(f"\n## {name}\n") for name, _ in groups)
    budget -= 2 * len(omitted)
    blocks = {}
    for name, stories in groups:
        for story in stories:
            line = (f"- [{story.tag}] {shorten(story.title, 120)} — {len(story.days)} day(s) hit, "
                    f"{len(story.hits)} keywords: {shorten(', '.join(sorted(story.hits)), 180)}{coverage(story)}\n")
            if len(line) > budget:
                break
            blocks[story.tag] = line
            budget -= len(line)
    for i in range(3):
        for story in (*likely, *maybe):
            if story.tag in blocks and i < len(story.evidence):
                _, _, path, excerpt, outlets = story.evidence[i]
                prefix = f"[{outlets} outlets] " if outlets else ""
                line = f"  - {path} — {prefix}{excerpt}\n"
                if len(line) <= budget:
                    blocks[story.tag] += line
                    budget -= len(line)
    report = header
    for name, stories in groups:
        report += f"\n## {name}\n"
        report += "".join(blocks[story.tag] for story in stories if story.tag in blocks)
        if any(story.tag not in blocks for story in stories):
            report += omitted
        elif not stories:
            report += "None\n"
    return report + footer


def write_report(report):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=REPORT.parent,
                                     prefix=".recheck-", delete=False) as file:
        path = file.name
        try:
            file.write(report)
            file.close()
            os.replace(path, REPORT)
        finally:
            if os.path.exists(path):
                os.unlink(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7, help="calendar days to scan, including today (default: 7)")
    parser.add_argument("--dry", action="store_true", help="print summary without writing the report or sending mail")
    parser.add_argument("--mailbox", action="store_true", help="notify Claude after writing a report with likely matches")
    args = parser.parse_args()
    if not 1 <= args.days <= TODAY.toordinal():
        parser.error("--days must be positive and the window must fit the calendar")

    first = TODAY - dt.timedelta(days=args.days - 1)
    archive = read(ARCHIVE)
    stories = load_stories(archive, archive_move_dates(archive))
    scan(stories, first, TODAY, load_stories(read(LEDGER)))
    matches = sorted((story for story in stories if story.hits),
                     key=lambda story: (-len(story.days), -len(story.hits), story.tag))
    likely = [story for story in matches if story.likely]
    maybe = [story for story in matches if not story.likely]
    quiet = [story for story in stories if not story.hits]
    summary = f"recheck {TODAY.month}/{TODAY.day}: {len(stories)} archived stories"
    for label, group in [("likely back", likely), ("maybe", maybe)]:
        tags = " ".join(f"[{story.tag}]" for story in group)
        summary += f", {len(group)} {label}" + (f" {tags}" if tags else "")

    if not args.dry:
        write_report(report_text(TODAY, first, likely, maybe, quiet))
    print(summary, flush=True)
    if not args.dry and args.mailbox and likely:
        try:
            result = subprocess.run([sys.executable, MAILBOX, "send", "--from", "watch", "--to", "claude",
                                     "--subject", f"Archive re-check: {len(matches)} may be back", "--body", summary],
                                    timeout=60, stdin=subprocess.DEVNULL, capture_output=True, creationflags=NOWIN)
            if result.returncode:
                print(f"warning: archive re-check mailbox exited with status {result.returncode}", file=sys.stderr)
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"warning: archive re-check mailbox failed ({type(exc).__name__})", file=sys.stderr)


if __name__ == "__main__":
    main()
