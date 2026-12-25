#!/usr/bin/env python3
"""Answer a tap in short steps. Each one shows on the live screen at once, so nobody waits for the end to see something.

  tap.py got FOLDER N            what gesture N was, with the level, the givens and the lines of the last check. The screen says that the page is being read.
  tap.py read [--keep K] <<'X'   first the problem, then every line as written, one on each row. --keep K takes over the first K lines of the last check, if they are unchanged.
                                 A row without a dollar sign is all LaTeX. Use dollar signs inside a sentence, and start a row that is only words with ".
  tap.py judge '1-2 holds NOTE' '3 recheck NOTE' '4 open'      as soon as some lines are settled. The note is optional and follows the feedback level.
                                 '2 unclear QUESTION' when a symbol on line 2 can't be read: write \\boxed{?} for it in read, never a guess, and ask which it is.
                                 Such a line stays unjudged, and the question is shown and spoken with the result.
  tap.py nothing TEXT            there is nothing to check (no new writing, or an accident): says so and ends it. The last check is kept.
  tap.py done NAME --skill S --say TEXT [--show TEXT] [--title T] [--unfinished] [--extra <<'X']
                                 speaks the result and shows it, then builds the quick check page data/lessons/NAME.html from the lines above.
                                 --extra reads JSON: {"hints": [{"text", "say"}], "spot": {"math", "text"}}. See facet/make_facet.py.
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHREPS_DATA") or ROOT / "data")
LIVE = DATA / "checking.json"
UNREAD = r"\boxed{?}"   # stands for a symbol that can't be read
sys.path.insert(0, str(ROOT / "facet"))
import tex  # noqa: E402


def load():
    try:
        return json.loads(LIVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(live):
    DATA.mkdir(parents=True, exist_ok=True)
    temp = LIVE.with_suffix(".tmp")
    temp.write_text(json.dumps(live, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(LIVE)


def math(row):
    """A row as page text: LaTeX between dollar signs, and everything else safe to put in a page."""
    row = row.strip()
    return html.escape(row[1:].strip().rstrip('"') if row.startswith('"') else row if "$" in row else f"${row}$", quote=False)


def words(text):
    return html.escape(text, quote=False)


def typeset(live):
    live["html"] = tex.fill({"problem": live["problem"], "lines": [{"math": x["math"], "note": x["note"]} for x in live["lines"]], "show": live.get("show", "")})


def speak(text):
    voice = DATA / "voice"
    if voice.exists() and voice.read_text().strip() == "off":
        return
    talk = subprocess.Popen(["say", "-v", "Ava (Premium)", "-r", "150", "-f", "-"], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    talk.stdin.write("[[pbas -2]] " + text)
    talk.stdin.close()


def judge(live, verdicts):
    for v in verdicts:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?\s+(holds|recheck|open|unclear)\b[\s:,.]*(.*)", v.strip(), re.S)
        if not m:
            raise SystemExit(f"write a verdict as '2 holds NOTE', '1-3 holds', '4 recheck', '5 open' or '6 unclear QUESTION', not {v!r}")
        first, last = int(m[1]), int(m[2] or m[1])
        if not 1 <= first <= last <= len(live["lines"]):
            raise SystemExit(f"there are {len(live['lines'])} lines, so not {v!r}")
        for n, line in enumerate(live["lines"][first - 1:last], first):
            if UNREAD in line["math"] and m[3] not in ("unclear", "open"):
                raise SystemExit(f"line {n} has a symbol that couldn't be read, so it can't be judged: ask, with '{n} unclear QUESTION'")
            if m[3] == "unclear" and not (UNREAD in line["math"] and m[4].strip().endswith("?")):
                raise SystemExit(f"for line {n}, write {UNREAD} in place of the symbol in read, and end with a question, such as 'Is that sign a plus or a minus?'")
            line.update(status=m[3], note=words(m[4].strip()))


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
commands = parser.add_subparsers(dest="command", required=True)
p = commands.add_parser("got")
p.add_argument("folder", type=Path)
p.add_argument("number", type=int)
commands.add_parser("read").add_argument("--keep", type=int, default=0)
commands.add_parser("judge").add_argument("verdicts", nargs="+")
commands.add_parser("nothing").add_argument("text")
p = commands.add_parser("done")
p.add_argument("name")
p.add_argument("--skill", required=True)
p.add_argument("--say", required=True)
p.add_argument("--show")
p.add_argument("--title", default="Check")
p.add_argument("--unfinished", action="store_true")
p.add_argument("--extra", action="store_true")
a = parser.parse_args()
live = load()

if a.command == "got":
    note = (a.folder / f"{a.number}.txt").read_text(encoding="utf-8")
    before = {k: live[k] for k in ("problem", "lines", "page") if k in live} if live.get("lines") else live.get("before", {})
    save({"shot": f"{a.folder.name}/{a.number}", "folder": str(a.folder), "stage": "reading", "at": time.time(), "before": before})
    print(note.strip())
    try:
        print("level:", (DATA / "level").read_text().strip())
    except OSError:
        print("level: 2")
    try:
        givens = json.loads((DATA / "progress" / "givens.json").read_text(encoding="utf-8")).get("givens", [])
    except (OSError, ValueError):
        givens = []
    print("givens:", "; ".join(" ".join(str(g.get(k, "")) for k in ("letter", "is", "conditions")).strip() for g in givens) or "none")
    if before:
        print(f"last check ({before.get('page', 'no page')}): {before['problem']}")
        for n, x in enumerate(before["lines"], 1):
            print(f"  {n} {x['status'] or 'not judged'}: {x['math']}")
    raise SystemExit

if not live.get("shot"):
    raise SystemExit("run tap.py got FOLDER N first")
if a.command == "nothing":
    last = live.get("before", {})
    live.update(stage="done", status=None, problem="", lines=[], show=words(a.text))
    if last.get("page") and any(x["status"] == "recheck" for x in last["lines"]):   # the open line is still open, so its hints stay in reach
        live.update(status="recheck", page=last["page"])
    typeset(live)
    save(live)
    speak(a.text)
elif a.command == "read":
    rows = [r for r in sys.stdin.read().splitlines() if r.strip()]
    if not rows:
        raise SystemExit("give the problem first, then a row for each line")
    old = live.get("before", {}).get("lines", [])
    if not 0 <= a.keep <= len(old):
        raise SystemExit(f"the last check had {len(old)} lines")
    lines = [x["math"] for x in old[:a.keep]] + [math(r) for r in rows[1:]]
    live.update(stage="checking", problem=math(rows[0]), lines=[{"math": m, "status": None, "note": ""} for m in lines])
    for key in ("show", "status", "page"):
        live.pop(key, None)
    if UNREAD in live["problem"]:
        live.update(stage="done", status="unclear", show="What did you write at the boxed question mark in the problem?")
    typeset(live)
    save(live)
    if live.get("status") == "unclear":
        speak(live["show"])
elif UNREAD in live.get("problem", ""):
    raise SystemExit("The problem has an unreadable symbol. Read it again after the question is answered.")
elif not live.get("lines"):
    raise SystemExit("run tap.py read first")
elif a.command == "judge":
    judge(live, a.verdicts)
    typeset(live)
    save(live)
    left = [str(n) for n, x in enumerate(live["lines"], 1) if not x["status"]]
    print("still to judge: " + ", ".join(left) if left else "every line is judged")
else:
    left = [str(n) for n, x in enumerate(live["lines"], 1) if not x["status"]]
    if left:
        raise SystemExit("not judged yet: line " + ", ".join(left))
    if not re.fullmatch(r"[\w-]+", a.name):
        raise SystemExit("name the page with letters, digits and dashes")
    extra = json.load(sys.stdin) if a.extra else {}
    states = {x["status"] for x in live["lines"]}
    status = next((s for s in ("recheck", "unclear") if s in states), "open" if a.unfinished or "open" in states else "holds")
    show, say = a.show or a.say, a.say
    for line in live["lines"]:   # a question is always asked, also when the result forgets it
        if line["status"] == "unclear":
            question = html.unescape(line["note"])
            show, say = (t if question in t else f"{t} {question}" for t in (show, say))
    live.update(stage="done", status=status, show=words(show))
    typeset(live)
    save(live)   # on the screen first, then aloud, then the page
    speak(say)
    page = DATA / "lessons" / f"{a.name}.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    item = {"math": live["problem"], "status": status, "skill": a.skill, "here": True, "note": {"holds": "every line holds", "recheck": "one line needs another look", "open": "holds so far, not finished", "unclear": "one symbol is hard to read, so its line isn’t judged yet"}[status],
            "lines": [{k: v for k, v in x.items() if v} for x in live["lines"]], **{k: extra[k] for k in ("hints", "spot") if extra.get(k)}}
    page.write_text(json.dumps({"brief": True, "title": a.title, "problem": live["problem"], "answer": {"title": "Check", "html": f"<p>{words(show)}</p>", "say": say},
                                "work": {"items": [item]}}, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.path.insert(0, str(ROOT / "home"))
    import xp
    key = xp.same(item["math"])
    first = status == "holds" and key not in xp.read(DATA / "solved.json", {})
    built = subprocess.run([sys.executable, str(ROOT / "facet" / "make_facet.py"), str(page), str(page.with_suffix(".html"))], capture_output=True, text=True)
    if built.returncode:
        raise SystemExit("the result is shown and spoken, but its page wasn't built: " + (built.stderr or built.stdout).strip()[-600:])
    if status in ("holds", "recheck"):
        # One dated result per finished check, even when the same page name is reused.
        with (DATA / "paper-checks.jsonl").open("a", encoding="utf-8") as checks:
            checks.write(json.dumps({"at": time.time() * 1000, "skill": a.skill.strip().lower(), "what": key,
                                     "ok": status == "holds", "first": first}) + "\n")
    live["page"] = f"data/lessons/{a.name}.html"
    save(live)
    try:   # the page is ready: the open screen offers it
        base = (DATA / "server-url").read_text().strip()
        urllib.request.urlopen(urllib.request.Request(base + "/now", json.dumps({"page": live["page"]}).encode(), {"X-MathReps": "1"}), timeout=2).close()
    except (OSError, ValueError):
        pass
    print(live["page"])
