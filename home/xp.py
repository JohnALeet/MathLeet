#!/usr/bin/env python3
"""XP and levels, worked out from what was really done. Nothing here is typed in by hand, so the same work always gives the same XP.

  xp.py            print the level, the counts and the latest XP

A problem marked right on a check page (data/solved.json):
    first of its type 100, second 70, third 50, then 40. The same problem again: 0.
A logged mistake that gets corrected: 30.
A quiz question answered right: 20 the first time, then 5, once a day.
A rep written from memory, without peeking: 2, up to 30 a day.
"""
import html
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

DATA = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data")
BY_TYPE = (100, 70, 50, 40)
# The same ten steps as the hands on the main menu.
RANKS = ("Counter", "Earth Measurer", "Planet Pacer", "Apple Watcher", "Comet Caller", "Planet Finder", "Light Reader", "Space Bender", "Galaxy Chaser", "Wave Listener")


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def rows(file, **needed):
    """The lines of a .jsonl file that can be read and hold what is needed, by field and type. A damaged line doesn't take the others away, and stays on disk."""
    out = []
    for line in file.read_bytes().split(b"\n") if file.exists() else []:
        try:
            row = json.loads(line.decode("utf-8"))
            if isinstance(row, dict) and all(k in row and isinstance(row[k], t) for k, t in needed.items()):
                for k in ("time", "fixed"):
                    if row.get(k):
                        stamp(row[k])
                out.append(row)
        except (ValueError, TypeError, OverflowError, OSError, RecursionError):
            pass
    return out


def mistakes(data=DATA):
    """The mistake log, as far as it can be read."""
    return [{"problem": "", "where": "", "detail": "", **e} for e in rows(data / "mistakes.jsonl", id=int, time=str, topic=str, type=str, fixed=(str, type(None)))]


def same(problem):
    """One name for a problem, however it was numbered or spaced: "7) $x^2$" and "$x^2$" are the same one."""
    problem = html.unescape(problem)   # a page may write < as &lt;
    return re.sub(r"[\s$]|\\[,;! ]", "", re.sub(r"^\s*\d*[a-z]?\)\s*", "", problem))


def stamp(text):
    return datetime.fromisoformat(text).timestamp() * 1000


def plan_items(plan):
    """Every question in a study plan, each with its id and the skill it is about."""
    out = []
    for n, p in enumerate(plan.get("parts", []), 1):
        p["check"].update(id=f"part{n}", skill=p["skill"])
        out.append(p["check"])
    for n, s in enumerate(plan.get("steps", []), 1):
        for i, q in enumerate(s["check"], 1):
            q.update(id=f"step{n}-{i}", skill=plan["skill"])
            out.append(q)
    for i, x in enumerate(plan.get("items", []), 1) if plan.get("kind") == "mixed" else ():   # first which way to go, then the answer
        x["method"].update(id=f"mix{i}-method", skill=x["skill"], kind="method", problem=x["problem"])
        x["solve"].update(id=f"mix{i}", skill=x["skill"], kind="choose", problem=x["problem"])
        out += [x["method"], x["solve"]]
    for i, q in enumerate(plan.get("final", []), 1):
        q.update(id=f"final{i}", skill=plan["skill"])
        out.append(q)
    return out


def question_sets(data=DATA):
    """Every saved question by the name its answers are kept under: {"quiz-NAME": {id: question}}."""
    sets = {f"quiz-{p.stem}": {str(i["id"]): i for i in read(p, {}).get("items", [])} for p in (data / "quizzes").glob("*.json")}
    sets.update({f"quiz-plan-{p.stem}": {i["id"]: i for i in plan_items(read(p, {}))} for p in (data / "plans").glob("*.json")})
    return sets


def answers(saved):
    """The answers in one saved file, oldest first. Older quizzes could have a number for an id, so each id is made text."""
    return sorted(({**a, "id": str(a["id"])} for a in saved.get("answers", [])), key=lambda a: a["at"])


def early(name, saved):
    """The answers in one saved file, oldest first, each with whether it came before the right answer was shown.
    Lesson and mixed pages save that with a method pick, as "seen". Older picks don't have it. In a lesson only the first one for a question counts then.
    A mixed set shows one problem at a time, so a pick there was a second try if the answer before it was for the same problem. A quiz has no second try."""
    asked, last = set(), None
    for a in answers(saved):
        item = a["id"].removesuffix("-method")
        if "seen" in a:
            yield a, not a["seen"]
        elif not name.startswith("quiz-plan-"):
            yield a, True
        else:
            yield a, item != last if item.startswith("mix") else a["id"] not in asked
        asked.add(a["id"])
        last = item


def attempts(data=DATA):
    """Every saved try at a problem, by its type: {skill: [{at, ok, what, paper, method, before}]}. before: it came before the right answer was shown."""
    tries, first_on_paper = {}, set()
    for r in rows(data / "paper-checks.jsonl", at=(int, float), skill=str, what=str, ok=bool, first=bool):
        tries.setdefault(r["skill"], []).append({**r, "paper": True, "method": False})
        if r["first"]:
            first_on_paper.add(r["what"])
    for key, s in read(data / "solved.json", {}).items():
        if key in first_on_paper:   # the same first solve also earns XP; count the attempt only once
            continue
        tries.setdefault(s["skill"], []).append({"at": stamp(s["first"]), "ok": True, "what": key, "paper": True, "method": False})
    for name, items in question_sets(data).items():
        for a, before in early(name, read(data / "progress" / f"{name}.json", {})):
            q = items.get(a["id"], {})
            if q.get("skill"):
                tries.setdefault(q["skill"].strip().lower(), []).append({"at": a["at"], "ok": a["ok"], "what": same(q["problem"]), "paper": False, "method": q["kind"] == "method", "before": before})
    return tries


def mastery(data=DATA, now=None):
    """How well each type of problem is known, from five things that can be seen in saved work:
    three different problems right, one of them on paper, one solved at least 3 days after the first,
    the right method picked before solving, and the last three answers right. After 30 days without a right answer it is time to refresh."""
    now, out = now or datetime.now().timestamp() * 1000, {}
    for skill, tries in attempts(data).items():
        tries.sort(key=lambda r: r["at"])
        right = [r for r in tries if r["ok"]]
        solved_ = {r["what"] for r in right if not r["method"]}
        times = [r["at"] for r in right if not r["method"]]   # only choosing a way to go is not solving
        checks = [("Three different problems right", len(solved_) >= 3), ("At least one of them on paper", any(r["paper"] for r in right)),
                  ("Right again, 3 or more days after the first time", bool(times) and times[-1] - times[0] >= 3 * 864e5),
                  ("Picked the right method before solving", any(r["method"] and r["before"] for r in right)), ("Your last three answers were right", len(tries) >= 3 and all(r["ok"] for r in tries[-3:]))]
        done = all(ok for _, ok in checks)
        out[skill] = {"state": "new" if not right else "learning" if not done else "refresh" if now - right[-1]["at"] > 30 * 864e5 else "mastered",
                      "checks": checks, "first": right[0]["at"] if right else None, "last": right[-1]["at"] if right else None}
    return out


def events(data=DATA):
    """Everything that earned XP, oldest first."""
    out, types, asked, reps = [], Counter(), {}, Counter()
    for key, s in sorted(read(data / "solved.json", {}).items(), key=lambda s: stamp(s[1]["first"])):
        n, kind = types[s["skill"]], s["skill"]
        types[kind] += 1
        out.append({"key": "solved:" + key, "at": stamp(s["first"]), "xp": BY_TYPE[min(n, 3)], "kind": "solved", "what": f"New type: {kind}" if n == 0 else f"Right again: {kind}"})
    for e in rows(data / "mistakes.jsonl", id=int, topic=str, fixed=(str, type(None))):
        if e["fixed"]:
            out.append({"key": f"fixed:{e['id']}", "at": stamp(e["fixed"]), "xp": 30, "kind": "fixed", "what": f"Fixed a mistake: {e['topic']}"})
    for file in sorted((data / "progress").glob("*.json")):
        saved = read(file, {})
        if not isinstance(saved, dict):
            continue
        if file.stem.startswith("quiz-"):
            for a in answers(saved):
                name, day = f"{file.stem}:{a['id']}", date.fromtimestamp(a["at"] / 1000)
                if a["ok"] and asked.get(name) != day:
                    out.append({"key": f"{name}:{a['at']}", "at": a["at"], "xp": 5 if name in asked else 20, "kind": "quiz", "what": "Quiz question right"})
                    asked[name] = day
        elif isinstance(saved.get("times"), dict):
            for r in sorted((r for reps_ in saved["times"].values() for r in reps_), key=lambda r: r["at"]):
                day = date.fromtimestamp(r["at"] / 1000)
                if r["ok"] and not r.get("peeked") and reps[day] < 15:
                    reps[day] += 1
                    out.append({"key": f"rep:{file.stem}:{r['at']}", "at": r["at"], "xp": 2, "kind": "rep", "what": "Rep from memory"})
    return sorted(out, key=lambda e: e["at"])


def floor(level):
    """The XP a level starts at: 0, 100, 300, 600, 1000 …"""
    return 50 * level * (level - 1)


def summary(data=DATA, today=None):
    today, all_ = today or date.today(), events(data)
    total, level = sum(e["xp"] for e in all_), 1
    while total >= floor(level + 1):
        level += 1
    monday = today - timedelta(today.weekday())

    def right(first, last):
        found = Counter(e["kind"] for e in all_ if first <= date.fromtimestamp(e["at"] / 1000) <= last)
        return {"problems": found["solved"], "quiz": found["quiz"], "total": found["solved"] + found["quiz"]}

    return {"total": total, "level": level, "rank": RANKS[min(level, 10) - 1], "from": floor(level), "to": floor(level + 1),
            "right": {"week": right(monday, today), "before": right(monday - timedelta(7), monday - timedelta(1)), "month": right(today - timedelta(29), today)},
            "latest": all_[-4:][::-1], "finds": [{"key": e["key"], "at": e["at"]} for e in all_ if e["kind"] != "rep"][-80:]}


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in summary().items() if k != "finds"}, ensure_ascii=False, indent=1))
