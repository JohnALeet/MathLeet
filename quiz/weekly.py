#!/usr/bin/env python3
"""The weekly quiz, made from what was missed or felt uncertain. Nothing here is written by hand: each question was saved with the thing that was missed.

  weekly.py          make this week's quiz from last week's misses, if it isn't there yet (the server does this by itself)
  weekly.py --now    make one today, from the last 7 days
  weekly.py --list   what has been collected in the last 7 days, and what still needs a question

It draws on lines that didn't hold on a check page (data/review.json), pages marked "not sure" (data/progress/unsure.json),
the mistake log (data/mistakes.jsonl), quiz answers that were wrong or unsure, and missed legal rewrites.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
MOST = 12
sys.path.insert(0, str(ROOT / "home"))
sys.path.insert(0, str(ROOT / "algebra"))
import rewrites  # noqa: E402
import xp  # noqa: E402


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def monday(day=None):
    day = day or date.today()
    return day - timedelta(days=day.weekday())


@lru_cache(maxsize=128)
def rewrite_question(kind, seed, verdict, missed_rule):
    item = rewrites.make(kind, seed, verdict)
    if not missed_rule:
        ask, choices = "Is the second line allowed?", ["Legal", "Legal only with a condition", "Not legal"]
        right = rewrites.VERDICTS.index(verdict) + 1
    elif verdict == "if":
        ask, choices = "What has to be true?", [f"${c}$" for c in item["conditions"]]
        right = item["conditions"].index(item["condition"]) + 1
    else:
        ask, choices = "Which rule applies?", item["rules"]
        right = choices.index(item["rule"]) + 1
    return dict(id="rewrite-" + item["id"], kind="choose", ask=ask, problem=f"${item['before']}$<br>${item['after']}$", choices=choices, right=right, why=item["why"])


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
                qid = item["id"] if name.startswith("week-") else f"{name}-{item['id']}"
                missed[qid] = (not (r["sure"] and not r["ok"]), item, when)
    for qid, (_, item, when) in sorted(missed.items(), key=lambda m: m[1][0]):
        item = {k: v for k, v in item.items() if k != "graph"}
        out.append({"source": "quiz", "what": item.get("problem", ""), "questions": [{**item, "id": qid}], "when": when, "record": item})
    log = DATA / "mistakes.jsonl"
    for e in [json.loads(l) for l in log.read_text(encoding="utf-8").split("\n") if l.strip()] if log.exists() else []:
        when = datetime.fromisoformat(e["time"])
        if during(when):
            out.append({"source": "log", "what": f"{e['problem']}: {e['detail']}", "questions": [{**e["quiz"], "id": f"mistake-{e['id']}"}] if e.get("quiz") else [], "when": when, "record": e})
    for math, r in read(DATA / "review.json", {}).items():
        if r.get("status") == "open":   # unfinished work saved by older builds
            continue
        when = datetime.fromisoformat(r["last"])
        if during(when):
            lesson("page", math, r.get("lesson"), when, {**r, "math": math})
    for name, r in read(DATA / "progress" / "unsure.json", {}).get("pages", {}).items():
        when = datetime.fromtimestamp(r["at"] / 1000).astimezone()
        if during(when):
            lesson("unsure", f"Not sure: {r['title']}", name, when, r)
    misses = {}
    history = read(DATA / "progress" / "algebra-rewrites.json", {})
    for r in history.get("answers", []) if isinstance(history, dict) else []:
        if not isinstance(r, dict) or r.get("ok") is not False or r.get("kind") not in rewrites.KINDS or not isinstance(r.get("at"), (int, float)):
            continue
        when = datetime.fromtimestamp(r["at"] / 1000).astimezone()
        if during(when):
            misses[r.get("id") or r["kind"]] = (r, when)
    for r, when in misses.values():
        kind, questions = r["kind"], []
        match = re.fullmatch(re.escape(kind) + r"-(\d{1,6})-(legal|if|not)", r.get("id") or "")
        if match and match[2] in rewrites.CAN[kind]:
            questions.append(rewrite_question(kind, int(match[1]), match[2], r.get("chose") == match[2]))
        out.append({"source": "rewrites", "what": rewrites.KINDS[kind]["name"], "when": when, "record": r, "questions": questions})
    return out


def collect(start, end):
    """The same as pairs: [(what it was, its questions)]."""
    return [(s["what"], s["questions"]) for s in slips(start, end)]


def make(name, title, found):
    questions = {}
    for _, qs in found:
        for q in qs:
            if not isinstance(q, dict) or not isinstance(q.get("id"), str):
                continue
            key = "wrong" if q.get("kind") == "find" else "right"
            answer = q.get(key)
            if isinstance(answer, float) and answer.is_integer():
                q = {**q, key: int(answer)}  # normalize the copy, never the saved question
            questions[q["id"]] = q
    if not questions:
        return None
    items = list(questions.values())
    path = DATA / "quizzes" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        staged = Path(folder) / "quizzes" / path.name
        staged.parent.mkdir()

        def build(batch):
            staged.write_text(json.dumps({"title": title, "items": batch}, ensure_ascii=False, indent=1), encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "quiz" / "make_quiz.py"), str(staged)],
                                  env={**os.environ, "MATHLEET_DATA": folder}, capture_output=True, text=True)

        result = build(items[:MOST])
        if result.returncode:
            # Isolate old questions the current builder refuses, then build the rest together.
            usable = []
            for item in items:
                if build([item]).returncode == 0:
                    usable.append(item)
                    if len(usable) == MOST:
                        break
            if not usable:
                raise SystemExit(result.stderr)
            result = build(usable)
            if result.returncode:
                raise SystemExit(result.stderr)
        staged.replace(path)
        staged.with_suffix(".html").replace(path.with_suffix(".html"))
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
        base = name = f"week-{today}-early"
        attempt = 1
        while (DATA / "progress" / f"quiz-{name}.json").exists():
            attempt += 1
            name = f"{base}-{attempt}"
        print(make(name, f"Early quiz: {today:%B} {today.day}", collect(today - timedelta(days=6), tomorrow)) or "nothing missed in the last 7 days")
    elif not sys.argv[1:]:
        print(weekly() or "nothing was missed last week")
    else:
        raise SystemExit(__doc__)
