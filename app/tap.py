#!/usr/bin/env python3
"""Answer a tap in short steps. Each one shows on the live screen at once, so nobody waits for the end to see something.

  tap.py got FOLDER N            what gesture N was, with the level, the givens and the lines of the last check. The screen says that the page is being read.
  tap.py ahead FOLDER K <<'X'     the camera's --ahead picture K, read before anybody asked: the problem, then every line, as for read. Nothing is said or shown.
                                 got lists it afterwards, and read --ahead --keep K takes over its first K lines. It removes that picture.
  --gesture FOLDER/N             goes with every command below that has no FOLDER N: the gesture it is about. If a newer one has the screen, nothing is changed.
                                 Needed as soon as app/quick.py has taken a gesture. stuck and first are tied to their request instead.
  tap.py which ['4 a or 4 b?']    ask which problem, naming the likely ones; keep this photo until the student answers.
  tap.py wrong                   stop the current check and ask for the intended problem. got doesn't open that gesture again.
  tap.py read [--name LABEL] [--keep K] <<'X'   first the problem, then every line as written, one on each row. --keep K takes over the first K lines of the last check, if they are unchanged.
                                 --name speaks a short known problem label while checking starts.
                                 Inspect the photo and its listed close-up before read.
                                 A row without a dollar sign is all LaTeX. Use dollar signs inside a sentence, and start a row that is only words with ".
  tap.py judge '1-2 holds NOTE' '3 recheck NOTE' '4 open'      as soon as some lines are settled. The note is optional and follows the feedback level.
                                 '2 unclear QUESTION' when a symbol on line 2 can't be read: write \\boxed{?} for it in read, never a guess, and ask which it is.
                                 Such a line stays unjudged, and the question is shown and spoken with the result.
  tap.py judge ... --say TEXT [--show TEXT] [--unfinished]      with the last verdicts: the result is shown and spoken at once. done then only adds the hints and the page.
  tap.py ask QUESTION             after read puts \\boxed{?} in the problem itself, show the boxed problem, speak the question, and end the wait. Read again after the answer.
  tap.py stuck QUESTION --request ID --when blank|restated|started    the student asked for help with getting on, or tapped a problem with nothing under it: one question
                                 about this very problem, on the screen and spoken. Three at most. Not when a line needs another look: that gets the usual feedback.
  tap.py first TEXT --request ID               they asked for the first move: show it and say it.
  tap.py times                    show the last ten finished checks in seconds, with the middle time for each part.
  tap.py next FOLDER N            after check N, remove its inspected photos and wait for N+1.
  tap.py clean FOLDER N           the same without waiting, when app/quick.py watches the desk.
  tap.py nothing TEXT [--read-photos]   nothing to check (no new writing, or an accident): says so and ends it. The last check is kept.
                                 Use --read-photos only after inspecting the photo and its close-up, if present.
  tap.py done NAME --skill S --say TEXT [--show TEXT] [--title T] [--unfinished] [--extra <<'X']
                                 adds a short spoken opening when the judged lines support it, shows the result, then builds the quick check page data/lessons/NAME.html from the lines above.
                                 --extra reads JSON: {"hints": [{"text", "say"}], "spot": {"math", "text"}, "look": one question for looking back, only when every line holds}. See facet/make_facet.py.
"""
import argparse
import fcntl
import html
import json
import os
import re
import stat
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
LIVE = DATA / "checking.json"
AHEAD = DATA / "ahead.json"  # what was read before anybody asked
TIMES = DATA / "tap-times.json"  # rows of Unix seconds; zero means missing
TAP, GOT, READ, JUDGED, DONE, SAVED, BEGAN, WATCHER = range(8)   # SAVED: the photo was there. BEGAN: the watcher's Claude wrote its first row. WATCHER: no time, a place in WHO.
# checking.json has the first five in "times", whose last one others read as "is it done", and the rest in "stages".
WHO = ("coach", "watcher", "coach, after the watcher")   # the watcher is app/quick.py
UNREAD = r"\boxed{?}"   # stands for a symbol that can't be read
sys.path.insert(0, str(ROOT / "facet"))
import tex  # noqa: E402
sys.path[:0] = [str(ROOT / "home"), str(ROOT / "plan")]
import ask as requests  # noqa: E402
import stuck  # noqa: E402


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


def read_ahead(folder):
    """What was read from this camera folder before the tap, or None."""
    try:
        early = json.loads(AHEAD.read_text(encoding="utf-8"))
        return early if early["folder"] == str(folder.resolve()) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def same_gesture(live, name):
    """A verdict for one gesture must never land on another that came meanwhile."""
    shot = live["shot"]
    if name and "/".join(Path(name).parts[-2:]) != shot:
        raise SystemExit(f"{name} doesn't have the screen any more: {shot} does, so nothing was changed. Leave {name}, and go on with the next report")
    if not name and live.get("stages", [0])[-1] == 1:
        raise SystemExit(f"app/quick.py has taken {shot}, so nothing was changed. Say which gesture this is about, the one you got: --gesture FOLDER/N")


def overtaken(live, page):
    """(a newer check has this page, a newer check has this problem): its page was ready sooner."""
    import xp
    try:
        newest = json.loads(page.read_text(encoding="utf-8")).get("check", 0)
    except (OSError, ValueError, AttributeError):
        newest = 0
    kept, key = DATA / "paper-checks.jsonl", xp.same(live["problem"])
    def later(row):
        try:
            r = json.loads(row)
            return r["what"] == key and r["check"] > live["at"]
        except (ValueError, KeyError, TypeError):   # an old row, or a damaged one
            return False
    return newest > live["at"], kept.exists() and any(map(later, kept.read_text(encoding="utf-8", errors="replace").splitlines()))


def count_next_tap(live):
    if not live.get("drag"):   # a slide asked for an answer
        at = (live.get("times") or [0])[TAP]
        stuck.tapped(live["problem"], live["lines"], at if 0 < at <= live["at"] else live["at"])


def deliver(request, at, topic, text, publish):
    """Either a new gesture retires the claim first, or this reply finishes first."""
    def edit(rows):
        row = requests.pending(rows, requests.checking(), requests.listening())
        if not (row and row["id"] == request and row["status"] == "working" and
                row["checkAt"] == at and row["topic"].lower() == topic):
            raise SystemExit("no current request for this reply")
        publish()
        speak(text)
        row["status"] = "over"
    requests.change(edit)


def history():
    rows = json.loads(TIMES.read_text()) if TIMES.exists() else []
    return [row + [0] * (WATCHER + 1 - len(row)) for row in rows]   # older rows have five numbers


def finished(live):
    if "times" in live:
        row = live["times"]
        row[DONE] = time.time()
        rows = [old for old in history() if old[GOT] != row[GOT]]  # same gesture read again after a question
        temp = TIMES.with_suffix(".tmp")
        temp.write_text(json.dumps(rows + [row + live.get("stages", [0, 0, 0])]))
        temp.replace(TIMES)
    if load().get("at") in (None, live["at"]):   # a newer tap keeps the screen
        save(live)


def report():
    rows = history()[-10:]
    if not rows:
        print("No finished checks yet.")
        return
    heads = ("Check (seconds)", "tap to photo", "photo to got", "tap to got", "got to first word", "got to read", "read to first judged line", "first judged line to done", "got to done", "tap to done", "by")
    def show(values):
        print(" | ".join(f"{v:>{len(h)}}" for h, v in zip(heads, values)))
    show(heads)
    columns = [[] for _ in heads[1:-1]]
    for n, row in enumerate(rows, 1):
        values = [n]
        for col, (a, b) in zip(columns, ((TAP, SAVED), (SAVED, GOT), (TAP, GOT), (GOT, BEGAN), (GOT, READ), (READ, JUDGED), (JUDGED, DONE), (GOT, DONE), (TAP, DONE))):
            if 0 < row[a] <= row[b]:
                col.append(row[b] - row[a])
                values.append(f"{col[-1]:.2f}")
            else:
                values.append("—")
        show([*values, WHO[row[WATCHER]] if row[SAVED] else "—"])
    show(["Middle"] + [f"{statistics.median(col):.2f}" if col else "—" for col in columns])


def identity(file):
    try:
        s = file.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISREG(s.st_mode):  # don't follow links or remove a replacement photo on retry
        return [s.st_dev, s.st_ino, s.st_ctime_ns]


def camera_files(folder, n, note):
    pid = folder / "pid"  # deskshot --tap --stay writes this, even if it has since stopped
    marker = identity(pid)
    if not marker or not re.fullmatch(r"[1-9][0-9]*", pid.read_text().strip()):
        return {}
    lines = note.splitlines()
    photo = folder / f"{n}.jpg"
    if not lines or Path(lines[0]).resolve() != photo or not identity(folder / f"{n}.txt"):
        return {}
    files = {"pid": marker, ".jpg": identity(photo)}
    if any(line.startswith("close-up: ") and Path(line[10:]).resolve() == folder / f"{n}.close.jpg" for line in lines):
        files[".close.jpg"] = identity(folder / f"{n}.close.jpg")
    return files


def clean(live, folder, n):
    """The check is over, so its photos go."""
    folder = folder.resolve()
    if live.get("saving") and not live.get("unbuilt"):
        raise SystemExit("that result isn't saved yet: run the same tap.py done again first")
    if (n < 1 or str(folder) != live.get("folder") or live.get("number") != n or
            live.get("stage") != "done" or not live.get("times") or not live["times"][DONE]):
        raise SystemExit("finish that gesture in that folder first")
    files = live.get("camera", {})
    if not files or files["pid"] != identity(folder / "pid"):
        raise SystemExit("not the camera folder for that gesture")
    if live["times"][READ]:  # read (or nothing --read-photos) confirms inspection
        for suffix in (".jpg", ".close.jpg"):
            photo = folder / f"{n}{suffix}"
            if files.get(suffix) and identity(photo) == files[suffix]:
                photo.unlink(missing_ok=True)


def wait_next(live, folder, n):
    clean(live, folder, n)
    folder, camera = folder.resolve(), ROOT / "bin/deskshot"
    os.execv(camera, [str(camera), "--next", str(folder), str(n + 1)])


def retire(live):
    """A newer tap took the place of this check, so nobody will ask for its photos again. Only the files that the camera made for it."""
    for suffix in (".jpg", ".close.jpg"):
        photo = Path(live["folder"]) / f"{live['number']}{suffix}"
        if live.get("camera", {}).get(suffix) and identity(photo) == live["camera"][suffix]:
            photo.unlink(missing_ok=True)


def tell(**what):
    """Tell the page server, if it is running."""
    try:
        base = (DATA / "server-url").read_text().strip()
        urllib.request.urlopen(urllib.request.Request(base + "/now", json.dumps(what).encode(), {"X-MathLeet": "1"}), timeout=2).close()
    except (OSError, ValueError):
        pass


def math(row):
    """A row as page text: LaTeX between dollar signs, and everything else safe to put in a page."""
    row = row.strip()
    return html.escape(row[1:].strip().rstrip('"') if row.startswith('"') else row if "$" in row else f"${row}$", quote=False)


def words(text):
    return html.escape(text, quote=False)


def typeset(live):
    live["html"] = tex.fill({"problem": live["problem"], "lines": [{"math": x["math"], "note": x["note"]} for x in live["lines"]], "show": live.get("show", ""), "stuck": live.get("stuck")})


def speak(text, preview=None):
    voice = DATA / "voice"
    if voice.exists() and voice.read_text().strip() == "off":
        return
    # say holds the lock until speech ends. Skip a preview rather than queue it.
    with (DATA / "tap-voice.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if preview else 0))
        except BlockingIOError:
            return
        def checking():
            current = load()
            return current.get("at") == preview and current.get("stage") == "checking"
        if preview and not checking():
            return
        talk = subprocess.Popen(["say", "-v", "Ava (Premium)", "-r", "150", "-f", "-"], stdin=subprocess.PIPE, pass_fds=(lock.fileno(),),
                                stdout=subprocess.DEVNULL if preview else None, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    talk.stdin.write("[[pbas -2]] " + text)
    talk.stdin.close()
    if preview:
        while talk.poll() is None and checking():
            time.sleep(.025)
        if talk.poll() is None:
            talk.terminate()  # only our own say; the result has priority
            talk.wait()


OPENINGS = {
    "holds": ("Every line holds.", "I went looking for trouble and found none.", "Each step follows.", "It all checks out. Very satisfying."),
    "recheck": ("One line needs another look.", "There’s one line to recheck."),
    "now": ("A step that was open now holds.", "This time, a previously open line checks out."),
}


def lead(kind, text):
    if not kind:
        return text
    choices = OPENINGS[kind]
    memory = DATA / "last-result-opening"
    last = memory.read_text() if memory.exists() else ""
    start = text.lstrip().casefold().replace("’", "'")
    opening = next((o for phrases in OPENINGS.values() for o in phrases if start.startswith(o[:-1].casefold().replace("’", "'"))), None)
    if not opening:
        # Leave an existing greeting or verdict in the coach's own words.
        first = re.split(r"[.!?;:]", start, maxsplit=1)[0]
        if (re.match(r"(?:okay|ok|yes|yep|right|nice|good|well done|looks good|look at|check|recheck|nothing|no change|no new|that works)\b", first)
                or re.search(r"\b(?:holds?|follows?|checks? out|correct|right|on track|another look|recheck|unchanged|same as before)\b", first)):
            return text
        opening = choices[(choices.index(last) + 1) % len(choices)] if last in choices else choices[0]
        text = opening + " " + text
    memory.write_text(opening)
    return text


def result_kind(live, status):
    lines = live["lines"]
    if any(x["status"] == "unclear" for x in lines):
        return None
    if status == "recheck":
        return "recheck" if sum(x["status"] == "recheck" for x in lines) == 1 else None
    before = live.get("before", {})
    old = before.get("lines", [])
    if before.get("problem") == live["problem"]  :
        for a, b in zip(old, lines):
            if a["math"] != b["math"]:  # a replacement may be a different step
                break
            if a["status"] in ("open", "recheck") and b["status"] == "holds":
                return "now"
    return "holds" if status == "holds" else None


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
            if m[3] != "holds":
                line.pop("rule", None)   # it would say what went wrong


def outcome(live, say, show, unfinished, aloud=True):
    """The result goes on the screen and is spoken before the hints and the page exist. done finishes the rest without saying it again."""
    states = {x["status"] for x in live["lines"]}
    status = next((s for s in ("recheck", "unclear") if s in states), "open" if unfinished or "open" in states else "holds")
    show, say = show or say, lead(result_kind(live, status), say)
    for line in live["lines"]:   # a question is always asked, also when the result forgets it
        if line["status"] == "unclear":
            question = html.unescape(line["note"])
            show, say = (t if question in t else f"{t} {question}" for t in (show, say))
    live.update(stage="done", status=status, show=words(show), saving={"say": say, "heard": False})
    typeset(live)
    if aloud:
        save(live)
        speak(say)
        live["saving"]["heard"] = True
    return live["saving"]


def name_rules(live, rules):
    """'3 power-rule n=3': the identity a line uses, and which of their pieces plays which part."""
    library = json.loads((ROOT / "facet" / "library.json").read_text(encoding="utf-8"))
    for r in rules or []:
        m = re.fullmatch(r"(\d+)\s+([\w-]+)((?:\s+\w+=\S+)*)", r.strip())
        if not m or not 1 <= int(m[1]) <= len(live["lines"]):
            raise SystemExit(f"write a rule as '3 power-rule n=3': the line, its name in library.json and the pieces, not {r!r}")
        line, fit = live["lines"][int(m[1]) - 1], dict(x.split("=", 1) for x in m[3].split())
        if m[2] not in library:
            raise SystemExit(f"{m[2]} is not in library.json. Leave it out, or add it there first")
        if line["status"] != "holds":
            raise SystemExit(f"line {m[1]} doesn't hold, so its rule would give the mistake away. Put it in a hint")
        if unknown := set(fit) - set(library[m[2]]["pieces"]):
            raise SystemExit(f"{m[2]} has no piece {', '.join(sorted(unknown))}: it has {', '.join(library[m[2]]['pieces'])}")
        line["rule"] = {"id": m[2], "fit": {k: words(v) for k, v in fit.items()}}


if sys.argv[1:2] == ["--preview"]:  # detached so read returns while the label is spoken
    speak(sys.argv[3], preview=float(sys.argv[2]))
    raise SystemExit

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
commands = parser.add_subparsers(dest="command", required=True)
commands.add_parser("times")
for cmd in ("got", "next", "clean", "ahead"):
    p = commands.add_parser(cmd)
    p.add_argument("folder", type=Path)
    p.add_argument("number", type=int)
    if cmd == "got":
        p.add_argument("--watcher", action="store_true", help="app/quick.py takes this one: only noted beside the times")
commands.add_parser("which").add_argument("question", nargs="?", default="Which problem should I check?")
commands.add_parser("wrong")
p = commands.add_parser("read")
p.add_argument("--name")
p.add_argument("--keep", type=int, default=0)
p.add_argument("--ahead", action="store_true", help="--keep counts lines that were read ahead")
p.add_argument("--began", type=float, default=0, help="when the answer began, in Unix seconds, for the times")
commands.add_parser("ask", help="ask about the boxed symbol in the problem").add_argument("question")
p = commands.add_parser("judge")
p.add_argument("verdicts", nargs="+")
p.add_argument("--say", help="every line is judged: show and speak the result now, before the hints and the page are written")
p.add_argument("--show")
p.add_argument("--unfinished", action="store_true")
p.add_argument("--rule", action="append", help="the identity a line that holds uses, such as '3 power-rule n=3'")
p = commands.add_parser("stuck")
p.add_argument("question")
p.add_argument("--when", required=True, choices=("blank", "restated", "started"))
p.add_argument("--request", type=int)
p = commands.add_parser("first")
p.add_argument("text")
p.add_argument("--request", type=int)
p = commands.add_parser("nothing")
p.add_argument("text")
p.add_argument("--read-photos", action="store_true")
p = commands.add_parser("done")
p.add_argument("name")
p.add_argument("--skill", required=True)
p.add_argument("--say")
p.add_argument("--show")
p.add_argument("--title", default="Check")
p.add_argument("--unfinished", action="store_true")
p.add_argument("--extra", action="store_true")
for cmd in ("which", "wrong", "read", "ask", "judge", "nothing", "done"):
    commands.choices[cmd].add_argument("--gesture", help="FOLDER/N, the gesture this is about")
a = parser.parse_args()
if a.command == "times":
    report()
    raise SystemExit
asked_for = load().get("at")   # the check this command is about: another tap may come while its text is still being written
typed = sys.stdin.read() if a.command in ("read", "ahead") or getattr(a, "extra", False) else ""   # before the lock, or a slow writer blocks "wrong"
# A wrong-problem report during typesetting must not be overwritten by that read.
DATA.mkdir(parents=True, exist_ok=True)
if a.command == "ahead":   # never touches the check on the screen
    rows, folder = [r for r in typed.splitlines() if r.strip()], a.folder.resolve()
    if not rows:
        raise SystemExit("give the problem first, then a row for each line")
    temp = AHEAD.with_suffix(".tmp")
    temp.write_text(json.dumps({"folder": str(folder), "number": a.number, "at": time.time(), "problem": math(rows[0]), "lines": [math(r) for r in rows[1:]]}, ensure_ascii=False), encoding="utf-8")
    temp.replace(AHEAD)
    (folder / "ahead" / f"{a.number}.jpg").unlink(missing_ok=True)
    raise SystemExit

state_lock = (DATA / "tap-state.lock").open("a")
fcntl.flock(state_lock, fcntl.LOCK_EX)  # released at exit or exec of --next
live = load()
if live.get("shot") and hasattr(a, "gesture"):
    same_gesture(live, a.gesture)
if hasattr(a, "gesture") and live.get("at") != asked_for:
    raise SystemExit("a newer tap has replaced that check, so nothing was saved: run tap.py got for the new one")
if live.get("awaiting") and a.command in ("next", "clean", "got"):   # a new double tap is an answer too
    newer = a.number > live["number"] or str(a.folder.resolve()) != live["folder"] if a.command == "got" else (a.folder / f"{a.number + 1}.txt").exists()
    if not newer:
        raise SystemExit("keep this photo until the student answers or taps again")
if a.command == "next":
    wait_next(live, a.folder, a.number)
if a.command == "clean":
    clean(live, a.folder, a.number)
    raise SystemExit

if a.command == "got":
    a.folder = a.folder.resolve()
    now = time.time()
    try:
        file = a.folder / f"{a.number}.txt"   # the camera writes it last
        note, saved = file.read_text(encoding="utf-8"), file.stat().st_mtime
    except FileNotFoundError:
        if not identity(a.folder / f"{a.number}.jpg"):
            raise SystemExit("no gesture with that number in that folder")
        note, saved = "", 0
    here = f"{a.folder}/{a.number}"
    wrong = f"{live['folder']}/{live['number']}" if live.get("cancelled") else live.get("wrong")
    if wrong == here:
        raise SystemExit("they said that this was the wrong problem, so it stays closed: wait for the next tap")
    stamp = re.search(r"^tapped at: ([0-9]+(?:\.[0-9]+)?)$", note, re.M)
    tried = (live.get("folder"), live.get("number")) == (str(a.folder), a.number) and live.get("stages", [0])[-1] > 0   # it handed this photo over
    before = {k: live[k] for k in ("problem", "lines", "page") if k in live} if live.get("lines") else live.get("before", {})
    save({"shot": f"{a.folder.name}/{a.number}", "folder": str(a.folder), "stage": "reading", "at": now, "before": before, "stopped": live["at"] if live.get("cancelled") else live.get("stopped"), "wrong": wrong,
          "number": a.number, "drag": bool(re.search(r"marks the (?:piece|steps)", note)), "camera": camera_files(a.folder, a.number, note), "times": [float(stamp[1]) if stamp else 0, now, 0, 0, 0], "stages": [saved, 0, 1 if a.watcher else 2 if tried else 0]})
    if (live.get("folder"), live.get("number")) != (str(a.folder), a.number) and (live.get("awaiting") or live.get("cancelled")):
        retire(live)
    requests.helped()
    print(note.strip())
    if not a.watcher:
        print(f"Add to every which, read, ask, judge, done, nothing and wrong about it: --gesture {a.folder.name}/{a.number}")
    if "small pink ring" in note:
        print("Check the problem the ring's center is on. If it lies between two problems, don't guess: tap.py which 'NAME or NAME?'")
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
    early = read_ahead(a.folder)
    if early:
        print(f"read ahead {now - early['at']:.0f} seconds ago: {early['problem']}")
        for n, x in enumerate(early["lines"], 1):
            print(f"  {n} compare with the photo: {x}")
    raise SystemExit

if not live.get("shot"):
    raise SystemExit("run tap.py got FOLDER N first")
if live.get("cancelled"):
    raise SystemExit("this check was stopped; wait for the next tap")
if a.command != "done":   # anything else changes the check, so its result is new again
    live.pop("saving", None)
if a.command == "which":
    if live.get("stage") != "reading":
        raise SystemExit("use which for an unresolved tap before read")
    question = a.question.strip()
    if not question.endswith("?"):
        raise SystemExit("end the question with ?")
    live.update(stage="done", awaiting=True, status="unclear", show=words(question), problem="", lines=[])
    typeset(live)
    finished(live)
    speak(question)
elif a.command in ("nothing", "wrong"):
    if a.command == "wrong":
        if live.get("page"):
            raise SystemExit("that check has already finished")
        live.update(cancelled=True)
        a.text = "Could you double-tap the problem you want me to check?"
    live.pop("awaiting", None)
    last = live.get("before", {})
    live.update(stage="done", status="unclear" if a.command == "wrong" else None, problem="", lines=[], show=words(a.text))
    if a.command == "nothing" and last.get("page") and any(x["status"] == "recheck" for x in last["lines"]):   # the open line is still open, so its hints stay in reach
        live.update(status="recheck", page=last["page"])
    typeset(live)
    if a.command == "nothing" and a.read_photos and "times" in live and not live["times"][READ]:
        live["times"][READ] = time.time()
    finished(live)
    tell(read=live["shot"])
    speak(a.text)
elif a.command == "read":
    rows = [r for r in typed.splitlines() if r.strip()]
    if not rows:
        raise SystemExit("give the problem first, then a row for each line")
    old = [{"math": x} for x in (read_ahead(Path(live["folder"])) or {}).get("lines", [])] if a.ahead else live.get("before", {}).get("lines", [])
    if not 0 <= a.keep <= len(old):
        raise SystemExit(f"{'the reading ahead' if a.ahead else 'the last check'} had {len(old)} lines")
    lines = [x["math"] for x in old[:a.keep]] + [math(r) for r in rows[1:]]
    live.update(stage="checking", problem=math(rows[0]), lines=[{"math": m, "status": None, "note": ""} for m in lines])
    requests.helped()
    for key in ("show", "status", "page", "stuck", "unbuilt"):
        live.pop(key, None)
    live.pop("awaiting", None)
    label = (a.name or "").strip().rstrip(".")
    typeset(live)
    if "times" in live:
        live["times"][READ] = live["times"][READ] or time.time()
        live["times"][DONE] = 0
        if "stages" in live:
            live["stages"][1] = live["stages"][1] or a.began
    save(live)
    tell(read=live["shot"])   # the open screen keeps the picture it has; the server lets go of it
    if label and len(label) <= 40 and len(label.split()) <= 5 and "[[" not in label and UNREAD not in live["problem"]:
        subprocess.Popen([sys.executable, __file__, "--preview", str(live["at"]), "Checking " + label + "."],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
elif a.command == "ask":
    question = a.question.strip()
    if UNREAD not in live.get("problem", "") or not question.endswith("?") or len(question) < 2:
        raise SystemExit(f"put {UNREAD} in the problem in read, then ask a question ending in ?")
    live.update(stage="done", awaiting=True, status="unclear", show=live["problem"] + " · " + words(question))
    typeset(live)
    finished(live)
    speak(question)
elif UNREAD in live.get("problem", ""):
    raise SystemExit("The problem has an unreadable symbol. Use tap.py ask QUESTION, then read it again after the answer.")
elif a.command == "stuck":
    question, lines = a.question.strip(), live.get("lines", [])
    if not live.get("problem") or live.get("stage") not in ("checking", "done"):
        raise SystemExit("run tap.py read first, with the problem")
    if any(x["status"] in ("recheck", "unclear") for x in lines):
        raise SystemExit("a line needs another look or can't be read, so that comes first: give the usual feedback")
    if any(not x["status"] for x in lines):
        raise SystemExit("judge the lines first: a mistake gets the usual feedback, and no question about a plan")
    if (a.when == "blank") != (not lines):
        raise SystemExit("blank means that nothing is written under the problem")
    if not re.fullmatch(r"[^?]+\?", question) or len(question.split()) >= 40:
        raise SystemExit("ask one question, under 40 words, ending in ?")
    page = html.unescape(live["problem"] + " ".join(x["math"] for x in lines))
    new = set(re.findall(r"\d+(?:\.\d+)?", question)) - set(re.findall(r"\d+(?:\.\d+)?", page))
    suppose = re.match(r"Suppose\b", question, re.I)
    if new and not suppose:
        raise SystemExit(f"{', '.join(sorted(new))} isn't on the page. Leave it out, or make it a smaller case that begins with Suppose")
    formulas = re.findall(r"\$([^$]+)\$", question)
    prose = re.sub(r"\$[^$]+\$", "", question)
    if re.search(r"[\d^_=\\$]", prose):
        raise SystemExit("put the math between dollar signs")
    if re.search(r"\b(?:quadratic formula|complet(?:e|ing) the square|synthetic division|use substitution|use elimination)\b", prose, re.I):
        raise SystemExit("ask about the problem without naming the method")
    if not suppose and any("=" in f and stuck.key(f) not in stuck.key(page) for f in formulas):
        raise SystemExit("leave the next line for the student")
    previous = live.get("stuck", {})
    if previous.get("n", 0) >= stuck.MOST:
        raise SystemExit("offer the first move, and show it only on request")
    fresh = live["stage"] != "done"
    live.update(stage="done", stuck={"most": stuck.MOST, "text": words(question)})
    if fresh:
        live.update(status="stuck", show="")
    typeset(live)
    def publish_question():
        if fresh:
            count_next_tap(live)
        row = stuck.record(live["problem"], a.when, lines, previous)
        if not row:
            raise SystemExit("offer the first move, and show it only on request")
        live["stuck"].update(n=row["questions"], at=row["at"], when=row["when"])
        finished(live) if fresh else save(live)
    deliver(a.request, live["at"], requests.HELP[0], question, publish_question)
elif a.command == "first":
    if not live.get("stuck") or not a.text.strip():
        raise SystemExit("the first move comes after a question, and only when they ask for it")
    live["stuck"]["first"] = words(a.text.strip())
    typeset(live)
    def publish_move():
        when = live["stuck"].get("when", "started" if live["lines"] else "blank")
        stuck.record(live["problem"], when, live["lines"], live["stuck"], first=True)
        save(live)
    deliver(a.request, live["at"], requests.HELP[1], a.text, publish_move)
elif not live.get("lines"):
    raise SystemExit("run tap.py read first. If nothing is written under the problem, ask how to start: tap.py stuck")
elif a.command == "judge":
    judge(live, a.verdicts)
    name_rules(live, a.rule)
    typeset(live)
    if "times" in live and not live["times"][JUDGED] and any(x["status"] in ("holds", "recheck") for x in live["lines"]):
        live["times"][JUDGED] = time.time()
    left = [str(n) for n, x in enumerate(live["lines"], 1) if not x["status"]]
    if a.say and left:
        raise SystemExit("not judged yet: line " + ", ".join(left))
    if a.say:
        outcome(live, a.say, a.show, a.unfinished)
    save(live)
    print("still to judge: " + ", ".join(left) if left else "every line is judged")
else:
    saving = live.get("saving")   # set until everything is saved, so an interrupted done can be run again
    again = live.get("unbuilt", False) or bool(saving)
    if live["stage"] == "done" and not again:
        raise SystemExit("that check has already finished")
    left = [str(n) for n, x in enumerate(live["lines"], 1) if not x["status"]]
    if left:
        raise SystemExit("not judged yet: line " + ", ".join(left))
    if not re.fullmatch(r"[\w-]+", a.name):
        raise SystemExit("name the page with letters, digits and dashes")
    extra = json.loads(typed) if a.extra else {}
    about = extra.get("about") or []   # the formulas this problem is about, for the question after it holds (REQ-414)
    known = json.loads((ROOT / "facet" / "library.json").read_text(encoding="utf-8")) if about else {}
    if not isinstance(about, list) or any(x not in known for x in about):
        raise SystemExit(f"about must be a list of names from facet/library.json: {', '.join(known)}")
    if not saving:
        if not a.say:
            raise SystemExit("give the result with --say, here or with judge")
        saving = outcome(live, a.say, a.show, a.unfinished, aloud=False)
    status, show, say = live["status"], html.unescape(live["show"]), saving["say"]
    if "look" in extra:
        from make_facet import check_look
        check_look(extra["look"], status, live["lines"])
    save(live)   # on the screen first, then aloud, then the page
    if not saving["heard"]:
        speak(say)
        saving["heard"] = True
        save(live)
    page = DATA / "lessons" / f"{a.name}.json"
    page.parent.mkdir(parents=True, exist_ok=True)
    item = {"math": live["problem"], "status": status, "skill": a.skill, "here": True, "note": {"holds": "every line holds", "recheck": "one line needs another look", "open": "holds so far, not finished", "unclear": "one symbol is hard to read, so its line isn’t judged yet"}[status],
            "lines": [{k: v for k, v in x.items() if v} for x in live["lines"]], **{k: extra[k] for k in ("hints", "spot") if extra.get(k)}, **({"look": words(extra["look"])} if extra.get("look") else {})}
    # Building in a sibling folder defers progress and publication until the check is still current.
    with tempfile.TemporaryDirectory(dir=DATA) as staging:
        draft = Path(staging) / page.name
        library = page.with_name("library.html")
        if library.is_file():
            os.link(library, draft.with_name(library.name))
        fcntl.flock(state_lock, fcntl.LOCK_UN)
        draft.write_text(json.dumps({"brief": True, "check": live["at"], "title": a.title, "problem": live["problem"], "answer": {"title": "Check", "html": f"<p>{words(show)}</p>", "say": say},
                                    "work": {"items": [item]}, **({"about": about} if about else {})}, ensure_ascii=False, indent=1), encoding="utf-8")
        built = subprocess.run([sys.executable, str(ROOT / "facet" / "make_facet.py"), str(draft), str(draft.with_suffix(".html"))], capture_output=True, text=True)
        fcntl.flock(state_lock, fcntl.LOCK_EX)
        current = load()
        if live["at"] == current.get("stopped") or current.get("cancelled") and current.get("at") == live["at"]:
            raise SystemExit("check stopped before its page was published")
        if built.returncode:
            live["unbuilt"] = True
            finished(live)   # the check itself is over, so the next tap can come in
            raise SystemExit("the result is shown and spoken, but its page wasn't built: " + (built.stderr or built.stdout).strip()[-600:])
        newer_page, newer = overtaken(live, page)
        for ready in Path(staging).iterdir() if not newer_page else ():
            ready.replace(page.parent / ready.name)
    import make_facet
    import xp
    key = xp.same(item["math"])
    # Kept for a second try, which would find this problem among the solved ones already.
    first = saving.setdefault("first", status == "holds" and key not in xp.read(DATA / "solved.json", {}))
    live["page"] = f"data/lessons/{a.name}.html"
    live.pop("unbuilt", None)
    finished(live)   # before anything is counted: from here on it can't be stopped any more
    if newer:   # whether it is still open was settled by that one
        make_facet.solved([item], None, DATA, datetime.now().astimezone().isoformat(timespec="seconds"))
    else:
        make_facet.collect([item], page)
    count_next_tap(live)
    if status in ("holds", "recheck"):
        # One dated result per finished check, even when the same page name is reused, or done had to be run twice.
        kept = DATA / "paper-checks.jsonl"
        rows = kept.read_text(encoding="utf-8", errors="replace") if kept.exists() else ""
        if f'"check": {json.dumps(live["at"])}}}' not in rows:
            with kept.open("a", encoding="utf-8") as checks:
                # A last line that was cut off gets its end first.
                checks.write(("\n" if rows and not rows.endswith("\n") else "") + json.dumps({"at": (live["at"] if newer else time.time()) * 1000, "skill": a.skill.strip().lower(), "what": key,
                                         "ok": status == "holds", "first": first, "check": live["at"]}) + "\n")
    live.pop("saving")
    if load().get("at") == live["at"]:
        save(live)
    tell(page=live["page"], shot=live["shot"])   # the page is ready: the open screen offers it
    print(live["page"])
