#!/usr/bin/env python3
"""The weekly quiz, made from what was missed or felt uncertain. Nothing here is written by hand: each question was saved with the thing that was missed.

  weekly.py          make this week's quiz from last week's misses, if it isn't there yet (the server does this by itself)
  weekly.py --now    make one today, from the last 7 days
  weekly.py --list   what has been collected in the last 7 days, and what still needs a question

It draws on four places: lines that didn't hold on a check page (data/review.json), pages marked "not sure" (data/progress/unsure.json),
the mistake log (data/mistakes.jsonl), and quiz answers that were wrong or unsure.
"""
import json
import os
import subprocess
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
MOST = 12
sys.path.insert(0, str(ROOT / "home"))
import xp  # noqa: E402


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def monday(day=None):
    day = day or date.today()
    return day - timedelta(days=day.weekday())


def slips(start, end):
    """Everything missed between two dates, the ones answered wrongly while sure first. Each has its source, what it was, the questions
    that bring it back, when it happened, and its own record: a quiz question, a log entry, a line on a check page, or a page marked "not sure"."""
    a, b = (datetime.combine(d, time()).astimezone() for d in (start, end))
    during = lambda t: a <= t < b
    out = []

    def lesson(source, what, name, when, record):
        page = read(DATA / "lessons" / f"{name}.json", {})
        out.append({"source": source, "what": what, "questions": [{**q, "id": f"{name}-{q['id']}"} for q in page.get("quiz", [])], "when": when, "record": {**record, "lesson": name}})

    quizzes = {name.removeprefix("quiz-"): items for name, items in xp.question_sets(DATA).items()}   # quizzes, and the questions in study plans
    missed = {}   # the questions that find a starting point are skipped: not knowing a new topic yet is no miss
    for name, items in quizzes.items():
        for r in read(DATA / "progress" / f"quiz-{name}.json", {}).get("answers", []):
            when = datetime.fromtimestamp(r["at"] / 1000).astimezone()
            if r["id"] in items and not (name.startswith("plan-") and r["id"].startswith("part")) and during(when) and (not r["ok"] or not r["sure"]):
                item = items[r["id"]]
                missed[item["problem"]] = (not (r["sure"] and not r["ok"]), item, name, when)
    for _, item, name, when in sorted(missed.values(), key=lambda m: m[0]):
        item = {k: v for k, v in item.items() if k != "graph"}
        out.append({"source": "quiz", "what": item["problem"], "questions": [item if name.startswith("week-") else {**item, "id": f"{name}-{item['id']}"}], "when": when, "record": item})
    log = DATA / "mistakes.jsonl"
    for e in [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()] if log.exists() else []:
        when = datetime.fromisoformat(e["time"])
        if during(when):
            out.append({"source": "log", "what": f"{e['problem']}: {e['detail']}", "questions": [{**e["quiz"], "id": f"mistake-{e['id']}"}] if e.get("quiz") else [], "when": when, "record": e})
    for math, r in read(DATA / "review.json", {}).items():
        when = datetime.fromisoformat(r["last"])
        if during(when):
            lesson("page", math, r.get("lesson"), when, {**r, "math": math})
    for name, r in read(DATA / "progress" / "unsure.json", {}).get("pages", {}).items():
        when = datetime.fromtimestamp(r["at"] / 1000).astimezone()
        if during(when):
            lesson("unsure", f"Not sure: {r['title']}", name, when, r)
    return out


def collect(start, end):
    """The same as pairs: [(what it was, its questions)]."""
    return [(s["what"], s["questions"]) for s in slips(start, end)]


def make(name, title, found):
    questions = list({q["id"]: q for _, qs in found for q in qs}.values())[:MOST]
    if not questions:
        return None
    path = DATA / "quizzes" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"title": title, "items": questions}, ensure_ascii=False, indent=1), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "quiz" / "make_quiz.py"), str(path)], capture_output=True, text=True)
    if r.returncode:
        path.unlink()
        raise SystemExit(r.stderr)
    return name


def weekly():
    """This week's quiz, made the first time anyone asks for it."""
    first = monday()
    name = f"week-{first}"
    if (DATA / "quizzes" / f"{name}.html").exists():
        return name
    return make(name, f"Weekly quiz: {first:%B} {first.day}", collect(first - timedelta(days=7), first))


if __name__ == "__main__":
    today, tomorrow = date.today(), date.today() + timedelta(days=1)
    if sys.argv[1:] == ["--list"]:
        for what, questions in collect(today - timedelta(days=6), tomorrow):
            print(("ready     " if questions else "NEEDS ONE ") + what)
    elif sys.argv[1:] == ["--now"]:
        print(make(f"week-{today}-early", f"Early quiz: {today:%B} {today.day}", collect(today - timedelta(days=6), tomorrow)) or "nothing missed in the last 7 days")
    elif not sys.argv[1:]:
        print(weekly() or "nothing was missed last week")
    else:
        raise SystemExit(__doc__)
