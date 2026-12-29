#!/usr/bin/env python3
"""Answer a tap in short steps. Each one shows on the live screen at once, so nobody waits for the end to see something.

  tap.py got FOLDER N            what gesture N was, with the level, the givens and the lines of the last check. The screen says that the page is being read.
  tap.py read [--keep K] <<'X'   first the problem, then every line as written, one on each row. --keep K takes over the first K lines of the last check, if they are unchanged.
                                 A row without a dollar sign is all LaTeX. Use dollar signs inside a sentence, and start a row that is only words with ".
                                 --marks '2 ?' next: what they wrote to ask for something, before the rows. Only the NEW ones: got lists the marks that were
                                 answered. '0 ?' is a ? beside the problem, also when there is no line yet: then judge isn't needed. A hint is spoken with the
                                 result, and a new problem after it. again and help can stand here too, when there is also work to check.
  tap.py judge '1-2 holds NOTE' '3 recheck NOTE' '4 open'      as soon as some lines are settled. The note is optional and follows the feedback level.
                                 '2 unclear QUESTION' when a symbol on line 2 can't be read: write \\boxed{?} for it in read, never a guess, and ask which it is.
                                 Such a line stays unjudged, and the question is shown and spoken with the result.
  tap.py nothing TEXT            there is nothing to check (no new writing, or an accident): says so and ends it. The last check is kept.
  tap.py next                    the only new thing is a new "next": reads a new problem out.
  tap.py again                   the only new thing is "again", or nothing is new and a problem was read out that isn't copied down yet: says the last words
                                 again, slower.
  tap.py help                    they wrote "help": says what they can write on the page.
  tap.py copied TEXT             what they wrote isn't the problem that was read out. TEXT names the first difference: "I read a plus before the two.
                                 The problem has a minus there." Then the problem is read again in short pieces.
  tap.py done NAME --skill S --say TEXT [--show TEXT] [--title T] [--unfinished] [--slip] [--extra <<'X']
                                 speaks the result and shows it, then builds the quick check page data/lessons/NAME.html from the lines above.
                                 --slip: the problem that was read out practices a slip, and that same slip came up again.
                                 --extra reads JSON: {"hints": [{"line", "text", "say"}], "spot": {"math", "text"}}. See facet/make_facet.py. line is the line a hint is about
                                 (0: the problem). Without it, the first line to recheck. The hints that were given already stay in the list, first.
"""
import argparse
import html
import importlib
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
LIVE = DATA / "checking.json"
MARKS = DATA / "marks.json"   # {"answered": [{"mark", "problem", "line", "at"}], "hints": {problem: {line's math: how many were given}}, "slips": [problem], "said", ...}
DAY = 12 * 3600   # marks from an older session aren't listed: that page is put away
UNREAD = r"\boxed{?}"   # stands for a symbol that can't be read
sys.path[:0] = [str(ROOT / d) for d in ("facet", "home", "quiz")]
import tex  # noqa: E402


def load(path=LIVE):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(live, path=LIVE):
    DATA.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(live, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)


def math(row):
    """A row as page text: LaTeX between dollar signs, and everything else safe to put in a page."""
    row = row.strip()
    return html.escape(row[1:].strip().rstrip('"') if row.startswith('"') else row if "$" in row else f"${row}$", quote=False)


def words(text):
    return html.escape(text, quote=False)


def typeset(live):
    live["html"] = tex.fill({"problem": live["problem"], "lines": [{"math": x["math"], "note": x["note"]} for x in live["lines"]], "show": live.get("show", "")})


def plain(math_text):
    """Math without the spacing, so that 3x+2 and 3x + 2 are the same line."""
    text = re.sub(r"\\(?:left|right)(?![a-zA-Z])|\\[,;:!]|\\ |\\q?quad(?![a-zA-Z])|\s", "", html.unescape(math_text)).replace("$", "").rstrip(".")
    return re.sub(r"([_^])\{(\w)\}", r"\1\2", text)


def name(row, waiting=None):
    """One name for a problem: the longest piece of math in its row, or all of it if there is hardly any."""
    row = re.sub(r"^\s*\d*[a-z]?\)\s*", "", html.unescape(row).strip())
    parts = [plain(x) for x in re.findall(r"\$+(.+?)\$+", row)] or [plain(row)]
    if waiting and plain(waiting["math"]) in parts:
        return plain(waiting["math"])
    longest = max(parts, key=len)
    return longest if len(longest) > 4 or len(parts) == 1 and "$" not in row else plain(row)


def speak(text, slow=None, show="", slower=False, keep=True):
    """Says it, and keeps it for "again", with what the screen showed. slow: how to say it the second time."""
    if keep:
        kept = load(MARKS)
        kept["said"] = {"say": text, "slow": slow or text, "show": show}
        save(kept, MARKS)
    voice = DATA / "voice"
    if voice.exists() and voice.read_text().strip() == "off":
        return
    talk = subprocess.Popen(["say", "-v", "Ava (Premium)", "-r", "115" if slower else "150", "-f", "-"], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    talk.stdin.write("[[pbas -2]] " + text)
    talk.stdin.close()


# Ava's own words around a hint and a new problem. Short, warm, and never about the person.
HINT = ["Here's a nudge.", "Try this.", "Here's something to look at.", "One small clue."]
NONE = "I don't have a new problem for you right now. Pick one from your book, and I'll check it."
HELP = ("Double tap, and I check your work. For a hint, write a question mark beside a line, or beside the problem if you haven't started. For a stronger hint, add another one. Write next for a new problem, or again to hear something once more. "
        "For the answer to a line, double tap, slide along it, and hold still. Double tap after you write, so I see it.")
MORE = "If you want another one later, leave that mark and add one more."
CLEARER = "Write it again a little clearer, then double tap."
NEXT = ["Here's a fresh one.", "Here comes your next one.", "Let's try this one."]


def pick(lines):
    """One of these, and not the one from last time."""
    kept = load(MARKS)
    line = random.choice([x for x in lines if x not in kept.get("picked", [])])
    kept["picked"] = [x for x in kept.get("picked", []) if x not in lines] + [line]
    save(kept, MARKS)
    return line


def upcoming():
    """quiz/next.py, only when it is needed."""
    return importlib.import_module("next")


def answered(kept, mark, problem="", line=""):
    """Remember that a mark was answered, so that got can say so next time."""
    now = time.time()
    kept["answered"] = [x for x in kept.get("answered", []) if now - x["at"] < DAY][-39:] + [{"mark": mark, "problem": problem, "line": line, "at": now}]


def settle(kept):
    """They moved on to a new problem, so a hint still owed on the old one won't come up during the new one."""
    for problem, line in kept.pop("owed", []):
        answered(kept, "?", problem, line)


def recent(kept):
    """The answered marks in words, the same ones counted together."""
    count = {}
    for x in kept.get("answered", []):
        if time.time() - x["at"] < DAY:
            place = f"? beside {'the problem ' + x['problem'] if not x['line'] else x['line']}" if x["mark"] == "?" else x["mark"]
            count[place] = count.get(place, 0) + 1
    return [f"{place} ({n})" for place, n in count.items()]


def read_marks(rows, lines):
    marks = {"hints": {}, "next": 0, "again": 0, "help": 0}
    for row in rows:
        m, word = re.fullmatch(r"(\d+)\s*(\?+)", row.strip()), row.strip().lower()
        if m and int(m[1]) <= lines:
            marks["hints"][m[1]] = marks["hints"].get(m[1], 0) + len(m[2])
        elif word in ("next", "again", "help"):
            marks[word] += 1
        else:
            raise SystemExit(f"write a mark as '2 ?', '0 ?' for the problem, next, again or help, with a line that is there, not {row!r}")
    return marks


def hint(live, hints, given):
    """(the hint to give now or None, the line it is about, a line that holds and has a new ?). One hint for each tap, about the line as it reads now.
    Nothing is remembered here: done does that once everything is sure to work."""
    first = next((n for n, x in enumerate(live["lines"], 1) if x["status"] == "recheck"), len(live["lines"]))
    for k, h in enumerate(hints, 1):
        if not (isinstance(h, dict) and h.get("text") and h.get("say")):
            raise SystemExit(f"hint {k} needs text and say. Nothing was shown yet")
        if not (isinstance(h.setdefault("line", first), int) and 0 <= h["line"] <= len(live["lines"])):
            raise SystemExit(f"hint {k} is about line {h['line']}, which isn't there. Nothing was shown yet")
    held = None
    for n in sorted(live["marks"]["hints"], key=int):
        line = live["lines"][int(n) - 1] if int(n) else {"status": "", "math": ""}
        if line["status"] == "unclear":   # an unread line gets its question first, and the mark is still owed
            continue
        own = [(place, h) for place, h in enumerate(hints, 1) if h["line"] == int(n)]
        if line["status"] == "holds" and not own:
            held = held or n
            continue
        done = given.get(plain(line["math"]), 0)
        if done >= len(own):
            raise SystemExit(f"{'line ' + n if int(n) else 'the problem'} asks for hint {done + 1}, and hints has {len(own)} with \"line\": {n}. Add one that goes one part further than the last, and keep the earlier ones first. Nothing was shown yet")
        return {**own[done][1], "number": done + 1, "place": own[done][0]}, n, held
    return None, None, held


def give(before="", show="", again=None):
    """Read a problem out and show it, after what was already said. again: how "again" repeats what came before."""
    problem = upcoming().give()
    if not problem:   # the bank is missing or empty
        show = f"{show} {NONE}".strip()
        speak(f"{before} {NONE}".strip(), show=show)
        return None, show
    kept = load(MARKS)   # one that was given before starts clean
    kept["slips"] = [x for x in kept.get("slips", []) if x != plain(problem["math"])]
    kept.get("hints", {}).pop(plain(problem["math"]), None)
    save(kept, MARKS)
    show = f"{show} Your next problem: {words(problem['do'])} {math(problem['math'])}".strip()
    speak(" ".join(x for x in (before, pick(NEXT), problem["say"]) if x), slow=f"{again or before} Copy this down. {problem['slow']}".strip(), show=show)
    return problem, show


def quiet(live, heading):
    """A tap that ends without a check. A line that was open is still open, so its hints stay in reach."""
    last = live.get("before", {})
    live.update(stage="done", status=None, problem="", lines=[], heading=heading)
    if last.get("page") and any(x["status"] == "recheck" for x in last["lines"]):
        live.update(status="recheck", page=last["page"])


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
p = commands.add_parser("read")
p.add_argument("--keep", type=int, default=0)
p.add_argument("--marks", nargs="+", default=[])
commands.add_parser("next")
commands.add_parser("again")
commands.add_parser("copied").add_argument("text")
commands.add_parser("help")
commands.add_parser("judge").add_argument("verdicts", nargs="+")
commands.add_parser("nothing").add_argument("text")
p = commands.add_parser("done")
p.add_argument("name")
p.add_argument("--skill", required=True)
p.add_argument("--say", required=True)
p.add_argument("--show")
p.add_argument("--title", default="Check")
p.add_argument("--unfinished", action="store_true")
p.add_argument("--slip", action="store_true")
p.add_argument("--extra", action="store_true")
a = parser.parse_args()
live = load()

if a.command == "got":
    note = (a.folder / f"{a.number}.txt").read_text(encoding="utf-8")
    before = {k: live[k] for k in ("problem", "lines", "page", "key", "hints") if k in live} if live.get("lines") else live.get("before", {})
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
    waiting = load(DATA / "next.json") and upcoming().now()
    if waiting:
        print(f"read out, not finished: {waiting['do']}")
        print(f"  its row for read: {waiting['math']}")
    kept = load(MARKS)
    marks = recent(kept)
    if marks:
        print("marks answered already, so not new: " + "; ".join(marks))
    if before:
        print(f"last check ({before.get('page', 'no page')}): {before['problem']}")
        for n, x in enumerate(before["lines"], 1):
            got = kept.get("hints", {}).get(before.get("key", ""), {}).get(plain(x["math"]), 0)
            print(f"  {n} {x['status'] or 'not judged'}: {x['math']}" + (f"   hints given: {got}" if got else ""))
        if before.get("hints"):
            print("  its hints: " + json.dumps(before["hints"], ensure_ascii=False))
    raise SystemExit

if not live.get("shot"):
    raise SystemExit("run tap.py got FOLDER N first")
waiting = a.command in ("copied", "read", "done") and load(DATA / "next.json") and upcoming().now()
if a.command == "nothing":
    quiet(live, "Nothing new")
    live["show"] = words(a.text)
    typeset(live)
    save(live)
    speak(a.text, keep=False)   # "again" is about the last thing that mattered
elif a.command == "help":
    quiet(live, "What you can write")
    live["show"] = HELP
    typeset(live)
    save(live)
    kept = load(MARKS)
    answered(kept, "help")
    save(kept, MARKS)
    speak(HELP, show=HELP)
elif a.command == "again":
    kept = load(MARKS)
    said = kept.get("said") or {"slow": "There is nothing to repeat yet.", "show": "There is nothing to repeat yet."}
    quiet(live, "Once more")
    live["show"] = said.get("show") or words(said["slow"])
    typeset(live)
    save(live)
    answered(kept, "again")
    save(kept, MARKS)
    speak(said["slow"], slower=True, keep=False)
elif a.command == "next":
    quiet(live, "Your next problem")
    problem, live["show"] = give()
    kept = load(MARKS)
    answered(kept, "next")
    settle(kept)
    save(kept, MARKS)
    print(f"read out: {problem['do']} {problem['math']}" if problem else "there was no problem to give")
    typeset(live)
    save(live)
elif a.command == "copied":
    if not waiting:
        raise SystemExit("no problem was read out")
    quiet(live, "One difference")
    text = f"{a.text.strip()} Here's the problem again."
    live["show"] = f"{words(text)} {words(waiting['do'])} {math(waiting['math'])}"
    typeset(live)
    save(live)
    speak(f"{text} {waiting['slow']}", slow=waiting["slow"], show=f"{words(waiting['do'])} {math(waiting['math'])}")
elif a.command == "read":
    rows = [r for r in sys.stdin.read().splitlines() if r.strip()]
    if not rows:
        raise SystemExit("give the problem first, then a row for each line")
    old = live.get("before", {}).get("lines", [])
    if not 0 <= a.keep <= len(old):
        raise SystemExit(f"the last check had {len(old)} lines")
    lines = [x["math"] for x in old[:a.keep]] + [math(r) for r in rows[1:]]
    live.update(key=name(rows[0], waiting), marks=read_marks(a.marks, len(lines)))
    if not lines and "0" not in live["marks"]["hints"]:
        raise SystemExit("there is no line to check yet. If they ask how to start, use --marks '0 ?'. If nothing is new, use tap.py nothing")
    if waiting:
        print("this is the problem that was read out" if plain(waiting["math"]) == live["key"] else
              f"read out was {waiting['math']}. If they were copying that, stop here with tap.py copied TEXT: it isn't a mistake in their math")
    live.pop("heading", None)
    live.pop("outcome", None)
    live.update(stage="checking", problem=math(rows[0]), lines=[{"math": m, "status": None, "note": ""} for m in lines])
    typeset(live)
    save(live)
elif not live.get("lines") and not (a.command == "done" and live.get("marks", {}).get("hints", {}).get("0")):
    raise SystemExit("run tap.py read first")
elif a.command == "judge":
    judge(live, a.verdicts)
    live.pop("outcome", None)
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
    try:
        extra = json.load(sys.stdin) if a.extra else {}
    except ValueError as e:
        raise SystemExit(f"--extra isn't JSON: {e}. Nothing was shown yet")
    states = {x["status"] for x in live["lines"]}
    status = next((s for s in ("recheck", "unclear") if s in states), "open" if a.unfinished or "open" in states or not states else "holds")
    hints = extra.get("hints", [])
    if live.get("outcome"):   # the result was spoken, and only its page is missing
        show, say = live["outcome"]["show"], live["outcome"]["say"]
        for h in hints:
            isinstance(h, dict) and h.setdefault("line", next((n for n, x in enumerate(live["lines"], 1) if x["status"] == "recheck"), len(live["lines"])))
    else:
        show, say = words(a.show or a.say), a.say
        for line in live["lines"]:   # a question is always asked, also when the result forgets it
            if line["status"] == "unclear":
                question = html.unescape(line["note"])
                show, say = (show if words(question) in show else f"{show} {words(question)}"), (say if question in say else f"{say} {question}")
        if "unclear" in states:
            say += " " + CLEARER   # they are looking at paper, and nobody hears them answer
        kept, marks = load(MARKS), live["marks"]
        given = kept.setdefault("hints", {}).setdefault(live["key"], {})
        chosen, about, held = hint(live, hints, given)
        if held:
            show, say = (f"{t} You asked about line {held}. It holds as it is." for t in (show, say))
        slow = say
        left = [n for n in marks["hints"] if n not in (about, held)]
        waits = [n for n in left if live["lines"][int(n) - 1]["status"] != "unclear"]   # line 0 is always taken first
        if chosen:
            place = f"On line {about}: " if int(about) and len(live["lines"]) > 1 else ""
            more = f" Double tap again for the question mark beside line {waits[0]}." if waits and not marks["next"] else "" if kept.get("told") else f" {MORE}"
            # The first ? answered, MORE is said once. A second line with a ? waits for the next tap.
            show, slow = f"{show} {place}Hint {chosen['number']}: {words(chosen['text'])}", f"{say} {place}{chosen['say']}"
            say = f"{say} {pick(HINT)} {place}{chosen['say']}{more}"
        if marks["help"]:
            show, say = f"{show} {HELP}", f"{say} {HELP}"
        live.update(stage="done", status=status, show=show, hint=chosen["place"] if chosen else 0, hints=hints)
        typeset(live)   # stops here if something can't be typeset, before a mark is used up or a word is spoken
        kept = load(MARKS)
        given = kept.setdefault("hints", {}).setdefault(live["key"], {})
        if chosen:
            text = live["lines"][int(about) - 1]["math"] if int(about) else ""
            given[plain(text)], kept["told"] = chosen["number"], kept.get("told") or MORE in more
            for _ in range(marks["hints"][about]):
                answered(kept, "?", live["key"], plain(text))
        if held:
            for _ in range(marks["hints"][held]):
                answered(kept, "?", live["key"], plain(live["lines"][int(held) - 1]["math"]))
        for word in ("next", "again", "help"):
            for _ in range(marks[word]):
                answered(kept, word)
        kept["owed"] = [[live["key"], plain(live["lines"][int(n) - 1]["math"])] for n in left for _ in range(marks["hints"][n])]
        if marks["next"]:
            settle(kept)
        kept["hints"] = dict(list(kept["hints"].items())[-40:])
        if waiting and plain(waiting["math"]) == live["key"]:
            slips = set(kept.get("slips", []))
            if a.slip or waiting["source"] == "bank" and status == "recheck":   # a bank problem only sets the level
                slips.add(live["key"])
            kept["slips"] = sorted(slips)
            finished = status == "holds" or marks["next"] and live["key"] in slips   # they moved on from one that didn't work out
        else:
            finished = False
        save(kept, MARKS)
        if finished:
            upcoming().result(live["key"] not in kept["slips"])
        live["outcome"] = {"show": show, "say": say}
        save(live)   # on the screen first, then aloud, then the page
        if marks["next"]:
            problem, live["show"] = give(say, show, slow)
            print(f"read out: {problem['do']} {problem['math']}" if problem else "there was no problem to give")
            typeset(live)
            save(live)
        else:
            speak(say, slow=slow, show=show, slower=bool(marks["again"]))
        if left and not marks["next"]:
            print("still owed, so new again next time: a ? beside line " + ", ".join(left))
    page = DATA / "lessons" / f"{a.name}.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    item = {"math": live["problem"], "status": status, "skill": a.skill, "here": True, "note": {"holds": "every line holds", "recheck": "one line needs another look", "open": "holds so far, not finished", "unclear": "one symbol is hard to read, so its line isn’t judged yet"}[status],
            "lines": [{k: v for k, v in x.items() if v} for x in live["lines"]], **({"hints": [{k: v for k, v in h.items() if k != "line"} for h in hints]} if hints else {}), **({"spot": extra["spot"]} if extra.get("spot") else {})}
    page.write_text(json.dumps({"brief": True, "title": a.title, "problem": live["problem"], "answer": {"title": "Check", "html": f"<p>{show}</p>", "say": say},
                                "work": {"items": [item]}}, ensure_ascii=False, indent=1), encoding="utf-8")
    built = subprocess.run([sys.executable, str(ROOT / "facet" / "make_facet.py"), str(page), str(page.with_suffix(".html"))], capture_output=True, text=True)
    if built.returncode:
        raise SystemExit("the result is shown and spoken, but its page wasn't built. Send done again with this put right: only the page is made. " + (built.stderr or built.stdout).strip()[-600:])
    live["page"] = f"data/lessons/{a.name}.html"
    live.pop("outcome", None)
    save(live)
    try:   # the page is ready: the open screen offers it
        base = (DATA / "server-url").read_text().strip()
        urllib.request.urlopen(urllib.request.Request(base + "/now", json.dumps({"page": live["page"]}).encode(), {"X-MathLeet": "1"}), timeout=2).close()
    except (OSError, ValueError):
        pass
    print(live["page"])
