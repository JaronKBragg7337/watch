"""sources_notice.py - tells the news page when Kimi's Eastern Hemisphere desk (First Light) is out or covered by a stand-in.

Jaron 12/2/2026: "If we can't have Kimi ... we have a warning [under the video] that says current error only collecting things
from American sources as Kimi covering the specific side of the world it covered is out temporarily. At least the transparency."

Runs as Windows task "Watch Sources Notice" at 3:45 AM, right after "Watch Source Gate Final" (3:42, waits for a running desk until
~3:44:30). The 3:45 writer only reads what is filed by then, so this reads the same thing the show is built from:
  kimi/<day>.md written by Kimi itself                 -> level "none"
  DeepSeek stand-in, kimi/<day>.standin.json verdict ok -> level "standin" (a closed Heads up note)
  DeepSeek weak, Grok stand-in, or no file at all       -> level "out"     (an open warning under the video)
It uploads news-video/sources-<day>.json to Supabase Storage (public read), the same bucket the videos use, so it never touches
the site's git repo during the news window. The page (news/show.js) holds the words; this file only carries date, level, kept.
usage: python collectors/sources_notice.py [YYYY-MM-DD] [--dry-run]
"""
import json, sys, urllib.request
from datetime import date, datetime
from pathlib import Path

WATCH = Path(r"C:\Users\lilli\Projects\watch")
LOG = WATCH / "collectors" / "sources_notice.log"
sys.path.insert(0, r"C:\Users\lilli\AI-Shared\tools")


def decide(day):
    md, side = WATCH / "kimi" / f"{day}.md", WATCH / "kimi" / f"{day}.standin.json"
    if not md.exists() or md.stat().st_size < 3000:
        return {"date": day, "level": "out", "why": "no First Light file"}
    head = md.read_text(encoding="utf-8", errors="replace").split("\n", 3)
    if not (len(head) > 1 and head[1].startswith("STAND-IN")):
        return {"date": day, "level": "none", "why": "Kimi wrote it"}
    try:
        st = json.loads(side.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    if st.get("writer") == "DeepSeek" and st.get("verdict") == "ok":
        return {"date": day, "level": "standin", "kept": int(st.get("kept", st.get("current", 0)) or 0), "why": "DeepSeek stand-in passed the link check"}
    return {"date": day, "level": "out", "why": "stand-in was " + (f"DeepSeek, verdict {st.get('verdict')}" if st else "Grok Build or unchecked")}


def desks(day):
    """Every desk by the source gate's own rules (12/27, Jaron: the news must say when ANY AI is missing). The page reads this."""
    import source_gate as G
    out = {name: ("missing" if G.desk_problem(rel.format(d=day), low) else "ok") for name, rel, _, _, low, *_ in G.DESKS}
    if out.get("kimi") == "ok":
        md = (WATCH / "kimi" / f"{day}.md").read_text(encoding="utf-8", errors="replace").split("\n", 3)
        if len(md) > 1 and md[1].startswith("STAND-IN"): out["kimi"] = "standin"
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    day = args[0] if args else date.today().isoformat()
    note = decide(day)
    try:
        # What was filed when the show was written, not what turned up later (Grok filed at 9:25 AM on 12/27, after the show was live).
        # Run by hand later in the day: keep what the 3:45 run recorded.
        if "--dry-run" in sys.argv or (day == date.today().isoformat() and datetime.now().strftime("%H:%M") < "04:15"):
            sys.path.insert(0, str(WATCH / "collectors")); note["desks"] = desks(day)
        else:
            url = "https://ygjpnvrwhkrowkrskftk.supabase.co/storage/v1/object/public/news-video/sources-%s.json" % day
            old = json.load(urllib.request.urlopen(url, timeout=20)).get("desks")
            if old: note["desks"] = old
    except Exception as e:
        print("desk record skipped:", str(e)[:160])   # the Kimi part still goes up as before
    line = f"{datetime.now():%Y-%m-%d %H:%M} | {day} | {note['level']} | {note['why']}"
    if "--dry-run" in sys.argv:
        print("DRY", line, json.dumps(note)); return 0
    import settings as S
    env = S._env()   # service key loaded inside, never printed
    url, key = env["SUPABASE_URL"].rstrip("/"), env["SUPABASE_SERVICE_ROLE_KEY"]
    body = json.dumps({k: v for k, v in note.items() if k != "why"}).encode()
    req = urllib.request.Request(f"{url}/storage/v1/object/news-video/sources-{day}.json", data=body, method="POST",
                                 headers={"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json",
                                          "x-upsert": "true", "Cache-Control": "60"})
    try:
        urllib.request.urlopen(req, timeout=30).read()
        line += " | uploaded"
    except Exception as e:
        line += f" | UPLOAD FAILED: {str(e)[:120]}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
