#!/usr/bin/env python3
"""Choose a subject (REQ-418 to REQ-422): the topics of subjects/map.json, what each is built on, and how ready the student is for it.

  subjects.py check        what is missing or wrong in subjects/words, one line each
  subjects.py stations [SUBJECT ...]   the same for subjects/stations, the lessons of the road maps
  subjects.py ready ID     how ready the student is for a topic, and why

Nothing here is typed in or graded: it is all worked out from saved work, each time. The rule is in docs/03-design.md.
The answers of a quick look are kept in data/looks.json: [{topic, what, ok, unsure, at}]."""
import fcntl
import hashlib
import json
import os
import random
import re
import sys
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
HERE = Path(os.environ.get("MATHLEET_SUBJECTS") or ROOT / "subjects")   # another folder only in tests
sys.path[:0] = [str(ROOT / d) for d in ("home", "algebra", "facet", "log") if str(ROOT / d) not in sys.path]
import connect  # noqa: E402
import mistakes  # noqa: E402
import section  # noqa: E402
import tex  # noqa: E402
import xp  # noqa: E402

DAY = 864e5
WORTH = {"paper": 2, "answer": 1, "rep": 1, "link": 1, "look": .5}   # what one right thing counts for, by where it was done
ENOUGH = 3            # points that show a topic
SLIP_DAYS = 90        # an older slip says nothing about today
MOST = 6              # questions in one quick look
SLOPPY = ("arithmetic", "sign", "copying", "notation")   # slips in the log that say nothing about the topic they happened in
LEVELS = {"algebra": ("Easy", "Hard", "Super hard")}
NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
read = xp.read


# ---------- saved files that are written again as a whole ----------
@contextmanager
def locked(name):
    """One writer at a time, also from another process, from before it reads until it has written."""
    with (DATA / f"{name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def moment(at):
    """Whether this is a time in milliseconds."""
    return type(at) in (int, float) and 0 <= at < 2.5e14


def rescue(name, whole, parts):
    """(what can be read in a saved file, whether that is all of it). whole: takes the good part out of its value. parts: finds the good part of a damaged text."""
    try:
        raw = (DATA / f"{name}.json").read_bytes()
    except FileNotFoundError:
        return whole(None), True
    try:
        value = json.loads(raw.decode("utf-8"))
        good = whole(value)
        return good, good == value
    except (ValueError, RecursionError):
        return whole(parts(raw.decode("utf-8", "replace"))), False


def write(name, value, sound):
    """Replace a saved file, under its lock. One that couldn't be read whole is kept beside it first."""
    path, temp = DATA / f"{name}.json", DATA / f"{name}.tmp"
    if not sound:
        n = 1
        while (copy := DATA / f"{name}.json.damaged{n}").exists():
            n += 1
        copy.write_bytes(path.read_bytes())
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)


def quick_looks():
    """(the answers of the quick looks, whether the file could be read whole)."""
    good = lambda a: isinstance(a, dict) and isinstance(a.get("topic"), str) and isinstance(a.get("what"), str) and type(a.get("ok")) is bool and type(a.get("unsure")) is bool and moment(a.get("at"))

    def parts(text):
        out = []
        for m in re.findall(r"\{[^{}]*\}", text):
            try:
                out.append(json.loads(m))
            except ValueError:
                pass
        return out
    return rescue("looks", lambda v: [a for a in v if good(a)] if isinstance(v, list) else [], parts)


# ---------- the map ----------
def subjects():
    return read(HERE / "map.json", {}).get("subjects", [])


def topics():
    """{id: topic}, each with its subject and what is said about it. A topic nobody has written about yet still has its place."""
    out = {}
    for s in subjects():
        words = read(HERE / "words" / f"{s['id']}.json", {})
        for t in s["topics"]:
            w = words.get(t["id"]) or {}
            out[t["id"]] = {**t, "subject": s["id"], "in": s["name"], "says": w.get("says", ""), "why": w.get("why") or {}, "match": w.get("match") or [t["title"]], "check": w.get("check") or [], "opens": []}
    for i, t in out.items():
        for n in t["needs"]:
            out[n]["opens"].append(i)
    return out


def in_order(ids, all_):
    """The easy level first, and nothing before what it needs."""
    left, out = sorted(ids, key=lambda i: all_[i]["level"]), []   # sorted() keeps the order of the map inside a level
    while left:
        out.append(next(i for i in left if not set(all_[i]["needs"]) & set(left)))
        left.remove(out[-1])
    return out


def behind(topic, all_):
    """Everything a topic rests on, nearest first."""
    out, row = [], [topic]
    while row:
        row = list(dict.fromkeys(n for i in row for n in all_[i]["needs"] if n not in out))
        out += row
    return out


# ---------- which topic a name is about ----------
def named():
    """The names that don't say it themselves: {"sections": {number: topic}, "formulas": {id: topic}}."""
    return {"sections": {}, "formulas": {}, **read(HERE / "names.json", {})}


def plain(name):
    return re.sub(r"[\s\u2010-\u2015-]+", " ", str(name).lower().replace("’", "'")).strip()


def matcher(all_):
    """name -> the topic it is about, as a set of one or none. Whole words only: "rsa" is not in "universal". The longer of two phrases that overlap wins: "power series" is not "series".
    After that the topic that comes later in the map wins, because it uses the earlier one."""
    place = {i: n for n, i in enumerate(all_)}
    phrases = [(re.compile(rf"(?<!\w){re.escape(plain(p))}(?:e?s)?(?!\w)"), i) for i, t in all_.items() for p in t["match"]]

    library = connect.library()
    titles = {**{plain(t["title"]): i for i, t in all_.items()}, **{plain(library[k]["title"]): i for k, i in named()["formulas"].items() if k in library}}   # a whole name, before any phrase in it

    def find(name, among=None):
        text = plain(name)
        if text in titles and (among is None or titles[text] in among):
            return {titles[text]}
        hits = [(*m.span(), i) for rule, i in phrases if among is None or i in among for m in rule.finditer(text)]
        hits = [i for a, b, i in hits if not any(c < b and a < d and d - c > b - a for c, d, _ in hits)]
        return {max(hits, key=place.get)} if hits else set()
    return find


def lessons():
    """The sections of Algebra Reps by their skill: {skill: [(chapter, number, title)]}."""
    out = {}
    for n, s in section.book().items():
        lesson = read(DATA / "plans" / f"{s['name']}.json", None) or read(ROOT / "algebra" / "sections" / f"{s['name']}.json", {})
        out.setdefault(plain(lesson.get("skill", "")), []).append((int(n.split(".")[0]), n, s["title"]))
    out.pop("", None)
    return out


def belongs(all_):
    """skill -> [(topic, whether that is certain)], for the skill of a problem or lesson, or the topic of a logged mistake. [] when it is about none of them.
    A lesson of the book is only about topics of its own chapter. It is uncertain where the chapter has several topics and the name doesn't say which.
    "Substitution" is a lesson of algebra and a topic of calculus: that isn't certain either, unless lesson says that the name comes from the book."""
    find, book, owners, placed = matcher(all_), lessons(), {}, named()["sections"]
    for i, t in all_.items():
        for c in t.get("book", []):
            owners.setdefault(c, []).append(i)

    whole = {}   # {a name: the subjects that have a topic by it}
    for t in all_.values():
        for name in (t["title"], *t["match"]):
            whole.setdefault(plain(name), set()).add(t["subject"])

    def about(skill, lesson=False):
        found = {}
        for c, n, title in book.get(plain(skill), []):
            if n in placed:
                found[placed[n]] = True
                continue
            here = owners.get(c, [])
            hits = find(f"{skill} · {title}", here)
            for i in hits or here:
                found[i] = found.get(i) or bool(hits) or len(here) == 1
        if not found:
            return [(i, True) for i in find(skill)]
        elsewhere = not lesson and whole.get(plain(skill), set()) - {all_[i]["subject"] for i in found}
        return [(i, sure and not elsewhere) for i, sure in found.items()]
    return about


# ---------- what they have shown ----------
def logged():
    """The mistake log without the lines that can't be read (log/mistakes.py keeps those)."""
    path, out = DATA / "mistakes.jsonl", []
    for line in path.read_bytes().split(b"\n") if path.exists() else []:
        if e := mistakes.parse(line):
            out.append({"problem": "", "where": "", "detail": "", **e})
    return out


def evidence(all_, looks=True):
    """What saved work says about each topic: {id: {"right": [{at, what, kind, sure}], "slips": [{at, kind}], "unsure": at}}. sure: see belongs()."""
    find, about, out = matcher(all_), belongs(all_), {i: {"right": [], "slips": [], "unsure": None} for i in all_}
    of_day = lambda at: date.fromtimestamp(at / 1000)
    missed, log = {}, {}   # by topic and day. One problem can be a wrong check and a logged slip, and is one slip then
    for skill, rows in xp.attempts(DATA).items():
        for i, sure in about(skill):
            for r in rows:
                if not r.get("before", True):   # the answer had been shown
                    continue
                if r["ok"] and not r["method"]:
                    out[i]["right"].append({"at": r["at"], "what": r["what"], "kind": "paper" if r["paper"] else "answer", "sure": sure})
                elif not r["ok"] and sure:
                    missed.setdefault((i, of_day(r["at"])), []).append((r["at"], r["what"]))
    for e in logged():
        if e["type"] not in SLOPPY:
            at, names = xp.stamp(e["time"]), {xp.same(x) for x in (e["problem"], *e["problem"].split("$")[1::2])} - {""}   # a check keeps only the math
            for i, sure in about(e["topic"]):
                if sure:
                    log.setdefault((i, of_day(at)), []).append((at, bool(e["fixed"]), names))
    for key in {**missed, **log}:
        of_log = log.get(key, [])
        other = sorted(at for at, what in missed.get(key, []) if not any(what in names for *_, names in of_log))
        unnamed = sum(not names for *_, names in of_log)   # an entry without its problem may be about any of them
        out[key[0]]["slips"] += [{"at": at, "kind": "answer"} for at in [at for at, fixed, _ in of_log if not fixed] + other[unnamed:]]
    for page in (DATA / "drills").glob("*.json"):
        drill, saved = read(page, {}), read(DATA / "progress" / page.name, {})
        for c in drill.get("chunks", []):
            reps = [r["at"] for r in saved.get("times", {}).get(c["name"], []) if r["ok"] and not r.get("peeked")]
            for i in (find(c["name"]) or find(drill.get("title", ""))) if reps else ():
                out[i]["right"].append({"at": max(reps), "what": f"rep:{page.stem}:{c['name']}", "kind": "rep", "sure": True})
    names = connect.library()
    for key, e in read(DATA / "links.json", {}).items():
        if connect.lit(e):
            for i in {i for x in key.split("~") if x in names for i in find(names[x]["title"])}:
                out[i]["right"].append({"at": e["tries"][-1]["at"], "what": "link:" + key, "kind": "link", "sure": True})
    for a in quick_looks()[0] if looks else []:
        if a["topic"] not in out:
            continue
        mine = out[a["topic"]]
        if a["ok"]:
            mine["right"].append({"at": a["at"], "what": "look:" + a["what"], "kind": "look", "sure": True})
        elif a["unsure"]:
            mine["unsure"] = a["at"]
        else:
            mine["slips"].append({"at": a["at"], "kind": "look"})
    return out


def own(found, now):
    """What one topic's own evidence comes to: shown, look (slips still open), old, some or none."""
    fresh = lambda at: 1 if now - at <= 30 * DAY else .5 if now - at <= 180 * DAY else .25
    best, once = {}, {}
    for r in found["right"]:   # the same problem again is no new evidence, but it can be fresher
        best[r["what"]] = max(best.get(r["what"], 0), WORTH[r["kind"]] * fresh(r["at"]))
        once[r["what"]] = max(once.get(r["what"], 0), WORTH[r["kind"]])
    solved = any(r["kind"] in ("paper", "answer") and r["sure"] for r in found["right"])
    # A slip is closed by two different right answers after it. One from a quick look, which is weaker, by one.
    slips = [s for s in found["slips"] if now - s["at"] <= SLIP_DAYS * DAY and len({r["what"] for r in found["right"] if r["at"] > s["at"] and r["sure"]}) < (1 if s["kind"] == "look" else 2)]
    was = solved and sum(once.values()) >= ENOUGH
    state = "shown" if was and sum(best.values()) >= ENOUGH else "old" if was else "some" if best else "none"
    if len(slips) >= (2 if state == "shown" else 1):
        state = "look"
    return {"state": state, "n": len(best), "last": max((r["at"] for r in found["right"]), default=None), "slips": len(slips), "slipped": max((s["at"] for s in slips), default=None), "slipped_first": min((s["at"] for s in slips), default=None),
            "kinds": {r["kind"] for r in found["right"]}, "unsure": found["unsure"]}


def standing(all_, now=None, looks=True):
    """Every topic's own state. What a shown topic is built on was used in it, so that isn't unseen either. It counts as a little evidence."""
    now = now or time.time() * 1000
    out = {i: own(e, now) for i, e in evidence(all_, looks).items()}
    for i in [i for i, o in out.items() if o["state"] == "shown"]:
        for n in behind(i, all_):
            if out[n]["state"] == "none":
                out[n].update(state="some", used=i)
    for o in out.values():
        o["says"] = own_words(o, all_, now)
    return out


# ---------- in words ----------
def count(n, one):
    return f"{NUMBERS[n] if n < len(NUMBERS) else n} {one}{'' if n == 1 else 's'}"


def day(at, now):
    a, b = datetime.fromtimestamp(at / 1000), datetime.fromtimestamp(now / 1000)
    return f"{a.day} {a:%B}" + (f" {a.year}" if a.year != b.year else "")


def when(at, now):
    gone = (date.fromtimestamp(now / 1000) - date.fromtimestamp(at / 1000)).days
    return " today" if gone <= 0 else " yesterday" if gone == 1 else " in the last week" if gone < 7 else " last week" if gone < 14 else f", the last on {day(at, now)}"


def own_words(o, all_, now):
    if o["state"] == "look":
        last, first = when(o["slipped"], now), when(o["slipped_first"], now)
        return (count(o["slips"], "slip") + (last if last == first or last[0] == "," else ", the last" + last)).capitalize()
    if o["state"] == "shown":
        return f"Shown, last on {day(o['last'], now)}" + (", with one slip since" if o["slips"] else "")
    if o["state"] == "old":
        return f"Shown before, last on {day(o['last'], now)}. One problem tells whether it lasted"
    if o.get("used"):
        return f"Used in “{all_[o['used']]['title']}”, which you have shown"
    if o["state"] == "some":
        return {"look": "Right in a quick look", "link": "You explained a link to it", "rep": "Written from memory"}[next(iter(o["kinds"]))] if len(o["kinds"]) == 1 and not o["kinds"] & {"paper", "answer"} else f"Started: {count(o['n'], 'right answer')} so far"
    return "You said you don’t know it yet" if o["unsure"] else "Not seen yet"


def quoted(ids, all_):
    return ", ".join(all_[i]["title"] for i in ids)


def small(text):
    """The start of a sentence, inside another one."""
    return text[:1].lower() + text[1:]


def ready(topic, all_, stand):
    """How ready they are for a topic: {state, says, first}. It comes from what the topic needs, and from what that needs in turn. No evidence is never called weakness."""
    needs, me = all_[topic]["needs"], stand[topic]
    out = lambda state, says, first=None: {"state": state, "says": says + ".", "first": first}
    if me["state"] == "shown":
        return out("known", "You’ve shown this" + me["says"].removeprefix("Shown"))
    row, seen = list(needs), set()   # nearest first, and not behind something they have shown
    while row:
        n = row.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if stand[n]["state"] == "look":
            title = all_[n]["title"]
            return out("first", f"Look at this first: {small(title) if title.startswith('The ') else title} ({small(stand[n]['says'])})", n)
        if stand[n]["state"] != "shown":
            row += all_[n]["needs"]
    if me["state"] == "look":
        return out("look", f"Look at this again: {small(me['says'])}")
    if not needs:
        return out("ready", "Ready: nothing comes before this")
    have, little = [n for n in needs if stand[n]["state"] == "shown"], [n for n in needs if stand[n]["state"] in ("some", "old")]
    rest = [n for n in needs if n not in have and n not in little]
    whole = {1: "the one thing", 2: "both things"}.get(len(needs), f"all {len(needs)} things")
    share = f"you’ve shown {whole if len(have) == len(needs) else f'{len(have)} of the {len(needs)} things'} this rests on"
    more = [f"A little seen of: {quoted(little, all_)}"] * bool(little) + [f"Not seen yet: {quoted(rest, all_)}"] * bool(rest)
    if len(have) * 3 >= len(needs) * 2:
        return out("ready", ". ".join([f"Ready: {share}", *more]))
    if not rest:
        return out("try", f"Worth a try: {share}, and there is a little evidence for the rest" if have else f"Worth a try: there is a little evidence for {whole} this rests on")
    if have or little:
        return out("partly", ". ".join([f"Partly seen: {share}", *more] if have else ["Partly seen: " + small(more[0]), *more[1:]]))
    return out("unseen", "Not seen yet: MathLeet hasn’t seen you do any of what this rests on")


def request(topic, all_, stand):
    """What the coach is asked for, in the 200 characters a topic may have: the topic first, then what they lack and have."""
    t, text = all_[topic], f"{all_[topic]['title']} ({all_[topic]['in']})"
    first = ready(topic, all_, stand)["first"]
    near = [*t["needs"], *[i for i in (first, topic) if i and stand[i]["state"] == "look" and i not in t["needs"]]]
    for word, states in (("Slips in", ("look",)), ("Not seen yet", ("none",)), ("A little seen of", ("some", "old")), ("Has shown", ("shown",))):
        some = [n for n in near if stand[n]["state"] in states]
        while some and len(text) + len(f". {word}: {quoted(some, all_)}") > 200:
            some.pop()
        text += f". {word}: {quoted(some, all_)}" if some else ""
    return text


# ---------- the page ----------
def page(now=None):
    """Everything /subjects shows."""
    all_ = topics()
    stand, find, known, book = standing(all_, now), matcher(all_), xp.mastery(DATA), lessons()
    made = [(p.stem, read(p, {})) for p in sorted((DATA / "plans").glob("*.json")) if not p.stem.startswith("algebra-") and p.with_suffix(".html").is_file()]
    skill_of = {n: skill for skill, rows in book.items() for _, n, _ in rows}
    known = {plain(skill): m["state"] for skill, m in known.items()}
    state_of = lambda n: known.get(skill_of.get(n), "new")
    placed, from_ = named()["sections"], {s["id"]: s["from"] for s in subjects()}
    under = lambda i: {x for f in from_[i] for x in (f, *under(f))}
    near = lambda i, why: {"id": i, "title": all_[i]["title"], "in": all_[i]["in"], "subject": all_[i]["subject"], "why": why, "state": stand[i]["state"], "says": stand[i]["says"]}
    out = []
    for s in subjects():
        ids, uses, rows = in_order([t["id"] for t in s["topics"]], all_), {}, []
        for i in ids:
            t = all_[i]
            for n in t["needs"]:
                if all_[n]["subject"] != s["id"]:
                    uses.setdefault(all_[n]["subject"], {}).setdefault(all_[n]["title"], []).append(t["title"])
            parts = [(n, x["title"]) for n, x in section.book().items() if int(n.split(".")[0]) in t.get("book", [])]
            mine = [n for n, title in parts if (placed[n] == i if n in placed else i in find(f"{skill_of.get(n, '')} · {title}", [x for x in all_ if set(all_[x].get("book", [])) & set(t["book"])]))] or [n for n, _ in parts]
            rows.append({"id": i, "title": t["title"], "level": t["level"], "says": t["says"], "own": {k: stand[i][k] for k in ("state", "says")}, "ready": ready(i, all_, stand),
                         "needs": [near(n, t["why"].get(n, "")) for n in t["needs"]], "opens": [near(o, all_[o]["why"].get(i, "")) for o in t["opens"]],
                         "sections": [{"n": n, "title": title, "state": state_of(n)} for n, title in parts],
                         "start": next((n for n in mine if state_of(n) not in ("mastered", "refresh")), mine[0]) if parts else None,
                         "lesson": next((f"/data/plans/{name}.html" for name, p in made if i in find(p.get("skill") or p.get("topic", ""))), None),
                         "ask": request(i, all_, stand), "look": any(all_[n]["check"] and stand[n]["state"] != "shown" for n in t["needs"])})
        out.append({"id": s["id"], "name": s["name"], "says": s["says"], "from": s["from"], "opens": [x["id"] for x in subjects() if s["id"] in x["from"]],
                    "also": [u for u in uses if u not in under(s["id"])], "uses": [{"id": u, "topics": [[title, for_] for title, for_ in x.items()]} for u, x in uses.items()], "levels": LEVELS.get(s["id"], ("First steps", "Further on", "Hardest")),
                    "shown": sum(r["own"]["state"] == "shown" for r in rows), "topics": rows, "lines": roads().get(s["id"], {}).get("lines", []), "crossings": crossings(s["id"], all_)})
    return typeset({"subjects": out})


def typeset(value):
    try:
        return tex.fill(value)
    except (SystemExit, OSError) as e:   # one formula that can't be read must not close the page
        print(f"Subjects: {e}", file=sys.stderr)
        return value


def entries():
    """What the menu's search finds."""
    out = [{"kind": "Tool", "title": "Choose a subject", "more": "What builds on what, and where to begin", "url": "/subjects"}]
    for s in subjects():
        out.append({"kind": "Subject", "title": s["name"], "more": s["says"], "url": f"/subjects#{s['id']}"})
        out.append({"kind": "Road map", "title": f"{s['name']} road map", "more": f"{len(s['topics'])} lessons, and how they belong together", "url": f"/subjects#{s['id']}"})
        out += [{"kind": "Topic", "title": t["title"], "more": s["name"], "url": f"/subjects#{s['id']}/{t['id']}"} for t in s["topics"]]
    return out


# ---------- a quick look ----------
def name_of(q):
    return hashlib.sha256(q["q"].encode()).hexdigest()[:12]


def walk(goal, asked, all_, stand, trace=False):
    """Go over what a topic rests on, nearest first, and behind something only where it was missed. trace: begin with the topic itself.
    asked: the answers so far, [{id, q, pick}]. Gives the next topic to ask about or None, what was missed, who needed it, and whether it was cut short."""
    row, used, missed, left = [(goal, None)] if trace else [(n, goal) for n in all_[goal]["needs"]], {}, [], list(asked)
    while row:
        i, for_ = row.pop(0)
        if i in used or (stand[i]["state"] == "shown" and for_) or not all_[i]["check"]:
            continue
        if not left:
            return (None, missed, used, True) if len(asked) >= MOST else (i, missed, used, False)
        used[i], a = for_, left.pop(0)
        if a["id"] != i:
            raise ValueError("not the question that was asked")
        q = all_[i]["check"][a["q"]]
        if a["pick"] != q["answer"]:
            missed.append({"id": i, "unsure": a["pick"] == len(q["choices"]) - 1})
            row += [(n, i) for n in all_[i]["needs"]]
    if left:
        raise ValueError("more answers than questions")
    return None, missed, used, False


def look(goal, asked=(), trace=False):
    """The next question of a quick look, or where to begin. None if there is no such topic, ValueError if the answers don't fit the questions."""
    all_ = topics()
    if goal not in all_:
        return None
    stand = standing(all_, looks=False)   # its own answers must not change its way while it goes on
    i, missed, used, cut = walk(goal, asked, all_, stand, trace)
    about = lambda x: {"id": x, "title": all_[x]["title"], "in": all_[x]["in"], "subject": all_[x]["subject"]}
    if i:
        before = {a["what"]: a["at"] for a in quick_looks()[0]}
        n = min(range(len(all_[i]["check"])), key=lambda k: (before.get(name_of(all_[i]["check"][k]), 0), k))   # the one they haven't had, or not for the longest time
        q = all_[i]["check"][n]
        order = list(range(len(q["choices"]) - 1))
        random.Random(name_of(q)).shuffle(order)   # the last one, "I don't know yet", stays last
        return typeset({"goal": about(goal), "n": len(asked) + 1, "most": MOST, "about": about(i), "q": n, "ask": q["q"], "choices": [[k, q["choices"][k]] for k in [*order, len(order)]]})
    gone = {m["id"] for m in missed}
    first = next((m for m in missed if not gone & set(behind(m["id"], all_))), None)   # the one with nothing missed behind it
    begin, needs = first["id"] if first else goal, all_[goal]["needs"]
    if trace:
        held = [n for n in all_[begin]["needs"] if n in used and n not in gone]
        if not first:
            why = ["You had this one right, so there is nothing to rebuild here.", "A slip can have other reasons, such as haste. If it keeps coming back, look again."] if asked else ["There is no question about this yet."]
        else:
            why = ["This is the block to rebuild."] + [f"What it rests on held: {quoted(held, all_)}."] * bool(held)
            if begin != goal:
                why.append(f"“{all_[used[begin]]['title']}” rests on it" + (f": {all_[used[begin]]['why'][begin]}" if all_[used[begin]]["why"].get(begin) else "."))
            why += ["There may be something further back. The rebuild will show it."] * bool(cut and all_[begin]["needs"])
        return typeset({"goal": about(goal), "end": {"begin": about(begin), "why": why, "right": len(asked) - len(missed), "asked": len(asked), "holds": bool(asked) and not first}})
    if first:
        by = used[begin]
        why = ["You don’t know this one yet, and that is what a lesson is for." if first["unsure"] else "This one was missed.", f"“{all_[by]['title']}” rests on it" + (f": {all_[by]['why'][begin]}" if all_[by]["why"].get(begin) else ".")]
        why += ["There may be something further back. The lesson will show it."] * bool(cut and all_[begin]["needs"])
    elif asked:
        why = [f"You had {'it' if len(asked) == 1 else 'both' if len(asked) == 2 else f'all {len(asked)}'}, so you can begin right here."]
    else:
        why = ["You have shown what this rests on." if all(stand[n]["state"] == "shown" for n in needs) else "There are no questions yet about what this rests on. Begin here, and the lesson will show what is missing."]
    skipped = [n for n in needs if not all_[n]["check"] and stand[n]["state"] != "shown"]
    why += [f"There was no question about: {quoted(skipped, all_)}."] * bool(skipped and asked)
    return typeset({"goal": about(goal), "end": {"begin": about(begin), "why": why, "right": len(asked) - len(missed), "asked": len(asked)}})


def answer(value, now=None):
    """Keep the newest answer of a quick look, and say what comes of it. None if it can't be right."""
    v = value if isinstance(value, dict) else {}
    goal, asked, all_ = v.get("goal"), v.get("asked"), topics()
    if not (isinstance(goal, str) and goal in all_ and isinstance(asked, list) and 1 <= len(asked) <= MOST):
        return None
    for a in asked:
        if not (isinstance(a, dict) and isinstance(a.get("id"), str) and a["id"] in all_ and type(a.get("q")) is int and 0 <= a["q"] < len(all_[a["id"]]["check"])
                and type(a.get("pick")) is int and 0 <= a["pick"] < len(all_[a["id"]]["check"][a["q"]]["choices"])):
            return None
    try:
        after = look(goal, asked, v.get("trace") is True)
    except ValueError:
        return None
    a = asked[-1]
    q = all_[a["id"]]["check"][a["q"]]
    ok, unsure = a["pick"] == q["answer"], a["pick"] == len(q["choices"]) - 1
    with locked("looks"):
        rows, sound = quick_looks()
        write("looks", [*rows, {"topic": a["id"], "what": name_of(q), "ok": ok, "unsure": unsure, "at": now or time.time() * 1000}], sound)
    return {**typeset({"because": q["because"], "slip": "" if ok or unsure else (q.get("wrong") or {}).get(str(a["pick"]), "")}), "ok": ok, "unsure": unsure, "right": q["answer"], "next": after}


# ---------- the check of what was written ----------
def problems():
    """What is missing or wrong in subjects/words, one line each."""
    out, seen, good = [], {}, []
    if (HERE / "names.json").exists():
        all_, book, library, names = topics(), section.book(), connect.library(), named()
        for what, known in (("sections", book), ("formulas", library)):
            out += [f"names.json: {what} has {k}, which isn't there" for k in names[what] if k not in known]
            out += [f"names.json: {k} is under {i}, which is no topic" for k, i in names[what].items() if i not in all_]
        if not out:
            about, find = belongs(all_), matcher(all_)
            out += [f"section {rows[0][1]}: no one topic for it, so it needs a line in names.json" for skill, rows in lessons().items() if not any(sure for _, sure in about(skill, lesson=True))]
            out += [f"formula {k}: no topic for it, so it needs a line in names.json" for k, e in library.items() if not find(e["title"])]
    for s in subjects():
        path, ids = HERE / "words" / f"{s['id']}.json", {t["id"]: t for t in s["topics"]}
        try:
            words = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            out.append(f"{s['id']}: words/{path.name} can't be read ({type(e).__name__})")
            continue
        out += [f"{s['id']}: nothing about {i}" for i in ids if i not in words] + [f"{s['id']}: {i} is no topic of this subject" for i in words if i not in ids]
        for i, w in words.items():
            if i not in ids:
                continue
            at, why, say = f"{s['id']}/{i}", w.get("why") or {}, lambda text: out.append(f"{at}: {text}")
            good.append((at, w))
            if not str(w.get("says") or "").strip():
                say("says is empty")
            for n in ids[i]["needs"]:
                if not str(why.get(n) or "").strip():
                    say(f"no why for {n}")
            for n in set(why) - set(ids[i]["needs"]):
                say(f"a why for {n}, which it doesn't need")
            if not w.get("match"):
                say("no match phrases")
            for p in w.get("match") or []:
                if p != p.lower() or not p.strip():
                    say(f"match phrase {p!r} isn't lower-case text")
                if seen.setdefault(plain(p), i) != i:
                    say(f"match phrase {p!r} is also in {seen[plain(p)]}")
            if len(w.get("check") or []) != 2:
                say(f"{len(w.get('check') or [])} questions, not 2")
            for n, q in enumerate(w.get("check") or [], 1):
                c, a = q.get("choices") or [], q.get("answer")
                if not str(q.get("q") or "").strip() or not str(q.get("because") or "").strip():
                    say(f"question {n} has no q or no because")
                if len(c) < 3 or c[-1].replace("’", "'") != "I don't know yet":
                    say(f"question {n} needs two choices or more, and \"I don't know yet\" last")
                if len(set(c)) != len(c):
                    say(f"question {n} has the same choice twice")
                if type(a) is not int or not 0 <= a < len(c) - 1:
                    say(f"question {n} has a bad answer index: {a!r}")
                for k in q.get("wrong") or {}:
                    if not k.isdigit() or int(k) >= len(c) - 1 or int(k) == a:
                        say(f"question {n} has wrong[{k!r}], which is no wrong choice")
    try:   # all at once is quick. Only when that fails, one by one, to say where
        tex.fill([w for _, w in good])
    except SystemExit:
        for at, w in good:
            try:
                tex.fill(w)
            except SystemExit as e:
                out.append(f"{at}: {' '.join(str(e).split())}")
    return out


# ---------- the road maps (REQ-436) ----------
def roads():
    return read(HERE / "lines.json", {}).get("maps", {})


def crossings(subject, all_):
    """What one line hands to another: {from, to, why}. What the next station on the same line needs is the line itself."""
    lines = roads().get(subject, {}).get("lines", [])
    line = {i: n for n, x in enumerate(lines) for i in x["stations"]}
    out = [{"from": n, "to": i, "why": all_[i]["why"].get(n, "")} for i in line for n in all_[i]["needs"] if n in line and line[n] != line[i]]
    return out + roads().get(subject, {}).get("again", [])


def choosing(subject, all_, topic=None):
    """Problems that don't say where they belong, each with three stations to choose from. For one station: its own, and those of the stations it is mixed up with, so that the answer isn't always the page you are on."""
    out = []
    for i, c in (read(HERE / "stations" / f"{subject}.json", None) or {}).items():
        w = c["which"]
        if i in all_ and topic in (None, i, *w["not"]):
            others = sorted([i, *w["not"]], key=lambda x: hashlib.sha256(f"{i} {x}".encode()).digest())   # always in the same order, and not the right one first
            out.append({"id": i, "q": w["q"], "because": w["because"], "choices": [{"id": x, "title": all_[x]["title"]} for x in others]})
    return out


def rounds(subject):
    """Every problem of a subject, for a mixed round."""
    all_ = topics()
    s = next((s for s in subjects() if s["id"] == subject), None)
    return typeset({"id": s["id"], "name": s["name"], "which": choosing(subject, all_)}) if s else None


def station(topic):
    """The lesson behind one station."""
    all_ = topics()
    t = all_.get(topic)
    if not t:
        return None
    lines = roads().get(t["subject"], {}).get("lines", [])
    here = next((x for x in lines if topic in x["stations"]), {"name": "", "stations": [topic]})
    at, name = here["stations"].index(topic), lambda i: {"id": i, "title": all_[i]["title"], "in": all_[i]["in"], "subject": all_[i]["subject"]}
    cross = crossings(t["subject"], all_)
    lesson = dict(read(HERE / "stations" / f"{t['subject']}.json", {}).get(topic) or {})
    if lesson:
        lesson["which"] = choosing(t["subject"], all_, topic)
    links = lambda ids, why, again, end: [{**name(i), "why": why(i)} for i in ids] + [{**name(x[end]), "why": x["why"], "again": True} for x in again]
    again = [x for x in cross if x in roads().get(t["subject"], {}).get("again", [])]
    return typeset({**name(topic), "says": t["says"], "line": here["name"], "color": lines.index(here) if here in lines else 0, "n": at + 1, "of": len(here["stations"]),
                    "before": name(here["stations"][at - 1]) if at else None, "after": name(here["stations"][at + 1]) if at + 1 < len(here["stations"]) else None, "lesson": lesson or None,
                    "needs": links(t["needs"], lambda n: t["why"].get(n, ""), [x for x in again if x["to"] == topic], "from"),
                    "opens": links(t["opens"], lambda o: all_[o]["why"].get(topic, ""), [x for x in again if x["from"] == topic], "to")})


SIZES = {"eq": (1, 4), "steps": (3, 6), "symbols": (2, 5), "paper": (3, 3)}


def faults(only=()):
    """What is missing or wrong in subjects/stations, one line each (REQ-436)."""
    out, all_ = [], topics()
    for s in subjects():   # every topic stands on one line, and never before what it needs there
        lines = [x["stations"] for x in roads().get(s["id"], {}).get("lines", [])]
        if sorted(i for x in lines for i in x) != sorted(t["id"] for t in s["topics"]):
            out.append(f"{s['id']}: its lines in lines.json don't have every topic exactly once")
        out += [f"{s['id']}: {i} stands before {n}, which it needs" for x in lines for k, i in enumerate(x) for n in all_[i]["needs"] if n in x[k:]]
        out += [f"{s['id']}: {x['from']} to {x['to']} is not a new link between two of its topics, with a reason" for x in roads().get(s["id"], {}).get("again", []) if not x.get("why") or {x["from"], x["to"]} - {t["id"] for t in s["topics"]} or x["from"] in all_[x["to"]]["needs"]]
    for s in subjects():
        if only and s["id"] not in only:
            continue
        cards, ids = read(HERE / "stations" / f"{s['id']}.json", None), [t["id"] for t in s["topics"]]
        if not isinstance(cards, dict):
            out.append(f"{s['id']}: no file that can be read")
            continue
        out += [f"{s['id']}: {i} is not one of its topics" for i in cards if i not in ids]
        for i in ids:
            c, at, bad = cards.get(i), f"{s['id']}/{i}", []
            if not isinstance(c, dict):
                out.append(f"{at}: missing")
                continue
            bad += [f"needs {k}" for k in ("when", "say", "reason", "slip") if not (isinstance(c.get(k), str) and c[k].strip())]
            bad += [f"{k}: {low} to {high}" for k, (low, high) in SIZES.items() if not (isinstance(c.get(k), list) and low <= len(c[k]) <= high)]
            bad += ["each symbol is [symbol, what it is, when you use it]"] * any(len(x) != 3 for x in c.get("symbols") or [])
            e, w = c.get("example") or {}, c.get("which") or {}
            bad += ["the example needs q, check and 3 to 7 lines of [what is written, why]"] * (not (e.get("q") and e.get("check") and 3 <= len(e.get("lines") or []) <= 7 and all(len(x) == 2 and all(x) for x in e["lines"])))
            others = w.get("not") or []
            bad += ["which needs q, because, and not: two other topics of this subject"] * (not (w.get("q") and w.get("because") and len(set(others)) == len(others) == 2 and set(others) <= set(ids) - {i}))
            whole = json.dumps(c, ensure_ascii=False)
            bad += ["no HTML"] * bool(re.search(r"</?(b|i|em|p|br|span|strong)\b", whole)) + ["no $$"] * ("$$" in whole)
            bad += ["a control character: a backslash of LaTeX that JSON has read"] * bool(re.search(r"\\[tnrbf]|\\u00", whole.replace("\\\\", "")))
            try:
                tex.fill(c)
            except (SystemExit, OSError) as x:
                bad.append(" ".join(str(x).split()))
            out += [f"{at}: {b}" for b in bad]
    return out


def main(a):
    if a[:1] == ["stations"]:
        found = faults(a[1:])
        print("\n".join(found) or "Every station has its lesson, and every formula can be read.")
        raise SystemExit(bool(found))
    if a == ["check"]:
        found = problems()
        print("\n".join(found) or "All topics have their words, and nothing is wrong with them.")
        raise SystemExit(bool(found))
    all_ = topics()
    if a[:1] != ["ready"] or len(a) != 2 or a[1] not in all_:
        raise SystemExit(__doc__)
    print(ready(a[1], all_, standing(all_))["says"])


if __name__ == "__main__":
    main(sys.argv[1:])
