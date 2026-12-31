#!/usr/bin/env python3
"""Study plan for MathLeet. The home page shows changes within a few seconds.

  study.py left-off --topic T --problem HTML --warmup HTML [--stopped TEXT] [--graph FUNCTION] [--similar QUIZ]
                                   record the last problem, with a similar one to restart on
  study.py warmup HTML             swap in a different restart problem
  study.py add --course C --title T [--method M] [--why W] [--reps TEXT] [--drill NAME] [--first]
  study.py edit ID [--course C] [--title T] [--method M] [--why W] [--reps TEXT] [--drill NAME]
  study.py move ID POSITION        1 makes it the next module
  study.py done ID | undo ID | remove ID
  study.py exam --name N --date YYYY-MM-DD     start a countdown
  study.py day YYYY-MM-DD TEXT     set the plan for one day before the exam ("" clears it)
  study.py day-done YYYY-MM-DD
  study.py exam-clear
  study.py working-on --topic T --problem HTML [--status TEXT] [--similar QUIZ]   the unfinished problem; left-off clears it
  study.py remember TEXT           keep a note about the learner for future sessions
  study.py forget N                drop note N
  study.py brief                   everything a new session needs to pick up where things stopped
  study.py show                    print everything as JSON

reps says what to drill for a module; drill names its page in data/drills, without .html.
Problems are HTML so they can hold MathML. All other fields are plain text.
"""
import argparse
import fcntl
import json
import subprocess
import shutil
import os
from datetime import date, datetime
from pathlib import Path

DATA = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data")
FIELDS = ("course", "title", "method", "why", "reps", "drill")


def load():
    path = DATA / "study.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"last": None, "modules": []}


def write(path, text):
    DATA.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def find(state, id_):
    for m in state["modules"]:
        if m["id"] == id_:
            return m
    raise SystemExit(f"no module with id {id_}")


def helper():
    """True in a helper's copy of the code: app/helper.sh leaves a note where git keeps that copy's own settings."""
    return (git_folder() / "helper").is_file()


def git_folder():
    """Where git keeps what belongs to this folder. In a second folder of the same project .git is a file that says where."""
    git = Path(__file__).resolve().parent.parent / ".git"
    return Path(git.read_text().split(":", 1)[1].strip()) if git.is_file() else git


def beads():
    """Whether the app's tasks are here. A student has no .beads folder."""
    root = Path(__file__).resolve().parent.parent
    tasks = git_folder().parents[2] if (root / ".git").is_file() else root   # every folder of the project shares the main one's list
    return (tasks / ".beads").is_dir() and shutil.which("bd") and not os.environ.get("MATHLEET_DATA")


def app_tasks():
    """For whoever works on the app itself: what is next in Beads."""
    if not beads():
        return
    root = Path(__file__).resolve().parent.parent
    try:
        rows = lambda *a: json.loads(subprocess.run(["bd", *a, "--json", "--readonly"], cwd=root, capture_output=True, text=True, timeout=5, check=True).stdout) or []
        doing, ready = rows("list", "--status=in_progress"), rows("ready", "--exclude-label=needs-john", "--limit=3")
    except (OSError, ValueError, subprocess.SubprocessError):
        return
    print("- Work on the app is tracked in Beads. Only when the user wants to work on the app: `bd ready` for what is next, `bd update ID --claim` before starting (if it says somebody has it, take another), `bd close ID --reason ...` once tested, `bd create` for anything found and left for later. needs-john means it waits for the user. Never put math work, page contents or personal notes in it.")
    for word, some in (("In progress", doing), ("Next", ready)):
        for r in some:
            print(f"  {word}: {r['id']} {r['title']}")


parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
commands = parser.add_subparsers(dest="command", required=True)
p = commands.add_parser("left-off")
for name in ("topic", "problem", "warmup"):
    p.add_argument(f"--{name}", required=True)
p.add_argument("--similar", default="", help="a quiz in data/quizzes with more problems like it")
p.add_argument("--stopped", default="")
p.add_argument("--graph", default="", help="the warm-up's function, such as x*cos(x)")
commands.add_parser("warmup").add_argument("html")
p = commands.add_parser("add")
for name in FIELDS:
    p.add_argument(f"--{name}", required=name in ("course", "title"), default="")
p.add_argument("--first", action="store_true")
p = commands.add_parser("edit")
p.add_argument("id", type=int)
for name in FIELDS:
    p.add_argument(f"--{name}")
p = commands.add_parser("move")
p.add_argument("id", type=int)
p.add_argument("position", type=int)
for name in ("done", "undo", "remove"):
    commands.add_parser(name).add_argument("id", type=int)
commands.add_parser("show")
commands.add_parser("brief")
p = commands.add_parser("working-on")
p.add_argument("--topic", required=True)
p.add_argument("--problem", required=True)
p.add_argument("--status", default="")
p.add_argument("--similar", default="", help="a quiz in data/quizzes with more problems like it")
commands.add_parser("remember").add_argument("text")
commands.add_parser("forget").add_argument("number", type=int)
p = commands.add_parser("exam")
p.add_argument("--name", required=True)
p.add_argument("--date", required=True, type=date.fromisoformat)
p = commands.add_parser("day")
p.add_argument("date", type=date.fromisoformat)
p.add_argument("text")
commands.add_parser("day-done").add_argument("date", type=date.fromisoformat)
commands.add_parser("exam-clear")
a = parser.parse_args()

# Hold a separate lock until the command exits; write() replaces the data file.
if a.command not in ("show", "brief"):
    DATA.mkdir(parents=True, exist_ok=True)
    lock = (DATA / "study.json.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX)
state = load()
modules = state["modules"]
notes = state.setdefault("notes", [])
role = os.environ.get("MATHLEET_ROLE")   # set by app/org.sh
if a.command == "brief" and role:
    print(f"You work on the MathLeet app as: {role}. Your job is in docs/roles/{role}.md, and docs/roles/README.md says who does the rest.")
    print("- This replaces COACH.md's rules for starting: do NOT start the desk camera, `deskshot --next` or `plan/ask.py wait`, and never stop the ones that are running. Another Claude coaches the user.")
    print("- data/ is the user's private work: leave it alone.")
    app_tasks()
    raise SystemExit
if a.command == "brief" and helper():
    print("You are a MathLeet helper: you work on the app, in your own copy of the code and on your own branch. Another Claude coaches the user from the main folder.")
    print("- This replaces COACH.md's rules for starting: do NOT start the desk camera, `deskshot --next` or `plan/ask.py wait`, and never stop the ones that are running.")
    print("- Change files only in this folder. data/ is empty here on purpose: the user's own work stays in the main folder. Try things out with MATHLEET_DATA set to a temporary folder.")
    print("- Commit to this branch when the tests pass. Don't merge it, push it or switch branches: when a task is ready, tell the user to ask the Claude in the main folder to merge this branch.")
    app_tasks()
    raise SystemExit
if a.command == "brief":
    now, last, todo, exam = state.get("working_on"), state["last"], [m for m in modules if not m["done"]], state.get("exam")
    if os.environ.get("MATHLEET_COACH"):   # set by app/run.sh
        print("You are the MathLeet coach (follow COACH.md). This session only coaches, so that a double tap never waits for other work. You are not the lead.")
        print("- Desk camera: read COACH.md and start it on the user's first message, without being asked.")
        print("- Topics from the main menu: at the same time, run `python3 plan/ask.py wait` in the background (see the study skill).")
        print("- If the user asks for work on the app itself, don't do it here. " + ("Note it with `bd create \"...\" -t bug|task -p 2`, without math work, page contents or personal notes, and say that you did. " if beads() else "")
              + "Another session can build it: they open a second Terminal window in this folder and type `claude`.")
    else:
        from coach import is_open
        print("You are not the MathLeet coach: that is the session that `make` opens, and it only coaches. " + ("A coach session is open right now." if is_open() else "No coach session is open right now."))
        print("- This replaces COACH.md's rules for starting: leave the desk camera, `deskshot --next`, the check commands (`app/tap.py`) and `plan/ask.py wait` alone, also when none is running, and never stop the ones that are.")
        print("- If the user wants to work on paper, point them to \"Work on paper\" in the menu, or `make` in a second Terminal window. Only if they ask this very session to sit with them (`/desk`), do it, and only when `python3 home/coach.py` says that no coach session is open.")
        print("- Other help with math: follow COACH.md.")
        app_tasks()
    print("Memory from earlier sessions:")
    if now:
        print(f"- Unfinished problem ({now['topic']}, {now['time'][:10]}): {now['problem']}\n  Status: {now['status'] or 'just started'}")
    if last:
        print(f"- Last finished: {last['topic']}, {last['time'][:10]}. {last['stopped']} Warm-up waiting: {last['warmup']}")
    if todo:
        print(f"- Next module: {todo[0]['title']} ({todo[0]['course']}). {len(modules) - len(todo)} of {len(modules)} done.")
    if exam:
        print(f"- Exam: {exam['name']} on {exam['date']}")
    for i, note in enumerate(notes, 1):
        print(f"- Note {i}: {note['text']} ({note['time'][:10]})")
    if not (now or last or todo or exam or notes):
        print("- Nothing yet: this is a fresh start.")
    raise SystemExit
if a.command == "left-off":
    state.pop("working_on", None)
    state["last"] = {"time": datetime.now().astimezone().isoformat(timespec="seconds"),
                     "topic": a.topic, "problem": a.problem, "warmup": a.warmup, "stopped": a.stopped, "graph": a.graph, "similar": a.similar}
elif a.command == "working-on":
    state["working_on"] = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "topic": a.topic, "problem": a.problem, "status": a.status,
                           "similar": a.similar or (state.get("working_on") or {}).get("similar", "") * ((state.get("working_on") or {}).get("problem") == a.problem)}
elif a.command == "remember":
    notes.append({"time": datetime.now().astimezone().isoformat(timespec="seconds"), "text": a.text})
elif a.command == "forget":
    if not 1 <= a.number <= len(notes):
        raise SystemExit(f"no note {a.number}")
    notes.pop(a.number - 1)
elif a.command == "warmup":
    if not state["last"]:
        raise SystemExit("no last problem recorded yet; use left-off")
    state["last"].update(warmup=a.html, graph="")
elif a.command == "add":
    m = {"id": state.get("next_id", 1), **{f: getattr(a, f) for f in FIELDS}, "done": False}
    state["next_id"] = m["id"] + 1
    modules.insert(0 if a.first else len(modules), m)
    print(f"added {m['id']}")
elif a.command == "edit":
    find(state, a.id).update({f: getattr(a, f) for f in FIELDS if getattr(a, f) is not None})
elif a.command == "move":
    # Position counts only modules still to do, which is the order the page shows.
    m = find(state, a.id)
    if m["done"]:
        raise SystemExit(f"module {a.id} is done; undo it first")
    modules.remove(m)
    todo = [x for x in modules if not x["done"]]
    position = max(1, a.position)
    modules.insert(modules.index(todo[position - 1]) if position <= len(todo) else len(modules), m)
elif a.command in ("done", "undo"):
    find(state, a.id)["done"] = a.command == "done"
elif a.command == "exam":
    state["exam"] = {"name": a.name, "date": a.date.isoformat(), "days": (state.get("exam") or {}).get("days", {})}
elif a.command in ("day", "day-done"):
    if not state.get("exam"):
        raise SystemExit("no exam set; use exam first")
    days, key = state["exam"]["days"], a.date.isoformat()
    if a.command == "day-done":
        if key not in days:
            raise SystemExit(f"nothing planned for {key}")
        days[key]["done"] = True
    elif a.text:
        days[key] = {"text": a.text, "done": False}
    else:
        days.pop(key, None)
elif a.command == "exam-clear":
    state["exam"] = None
elif a.command == "remove":
    modules.remove(find(state, a.id))
if a.command == "show":
    print(json.dumps(state, ensure_ascii=False, indent=1))
else:
    write(DATA / "study.json", json.dumps(state, ensure_ascii=False, indent=1))
    lock.close()
