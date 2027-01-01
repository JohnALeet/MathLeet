#!/usr/bin/env python3
"""Serves the MathLeet pages to this Mac only, and saves practice results in data/progress.

  server.py                run until stopped
  server.py --home         run, and open the home page
  server.py --app PID      run for the MathLeet app: print the address, and stop once that program and the last session have ended
  server.py --running      print the address if it runs already, for this data folder
  server.py --open PAGE    open a page such as data/drills/NAME.html, through the server if it is running
                           (a lesson appears in the window that already shows one)
  server.py --busy tap|drag|palm|key     a check was requested: bring up the Facet window, which says the page is being read
  server.py --open "modes#collapse=..."   show an expression in one of the modes; modes/modes.html lists the links
"""
import base64
import fcntl
import hashlib
import json
import os
import plistlib
import re
import secrets
import shlex
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
URL = DATA / "server-url"
WHO = hashlib.sha256(str(DATA.resolve()).encode()).hexdigest()[:20]   # an old address may lead to the server of another copy
APP = DATA / "app-pid"   # the MathLeet app
HOME = {"/": "home/home.html", "/cathedral": "home/cathedral.html", "/modes": "modes/modes.html", "/symbols": "home/symbols.html", "/minds": "home/minds.html", "/rewrites": "algebra/rewrites.html", "/move": "algebra/move.html", "/myweek": "quiz/myweek.html", "/connect": "home/connect.html", "/cards": "home/cards.html", "/subjects": "home/subjects.html", "/station": "home/station.html", "/missing": "home/missing.html"}
# Only finished pages are served: never photos, logs or anything else in the project.
PAGES = re.compile(r"/(data/(?:lessons|drills|quizzes|plans)/[\w-]+|graph/graph)\.html")

# Separate game and drill addresses share the old file so existing work stays in place.
MINDS_GAME = "team lead done met fight healed restDay hero xp on bag opened seen run record".split()
MINDS_DRILL = "cards times day reps repIds chunk".split()

SAVING = threading.Lock()
LESSON = re.compile(r"data/lessons/[\w-]+\.html(#(hint|step)=\d{1,2})?")
showing = {"turn": 0, "page": None, "seen": -9.0, "busy": None, "busyTurn": 0, "since": 0.0, "kind": None, "shot": None, "photo": None}   # the page to show, when an open one last asked, and the gesture being answered
GESTURES = ("tap", "drag", "palm", "key")
WINDOW = ROOT / "bin" / "Facet.app"
PAGE_LOG = DATA / "pages.json"   # the check pages shown lately, newest first
sys.path.insert(0, str(ROOT / "quiz"))
sys.path[:0] = [str(ROOT / "home"), str(ROOT / "plan"), str(ROOT / "algebra")]
sys.path.insert(0, str(ROOT / "facet"))
sys.path[2:2] = [str(ROOT / "cards")]
sys.path.append(str(ROOT / "algebra"))
import make_facet  # noqa: E402
import tex  # noqa: E402
import rewrites  # noqa: E402
import ask as study_requests  # noqa: E402
import section  # noqa: E402
import source_file  # noqa: E402
import weekly  # noqa: E402
import myweek  # noqa: E402
import xp  # noqa: E402
import ideas  # noqa: E402
import coach  # noqa: E402
import connect  # noqa: E402
import subjects  # noqa: E402
import trace_slips as trace  # noqa: E402
import missing  # noqa: E402
import deck  # noqa: E402
import duck  # noqa: E402
import sheet  # noqa: E402

PROGRESS = re.compile(rf"/progress/({source_file.QUIZ_KEY}|[a-z0-9-]{{1,80}})")
SCRIPTS = ("/music.js", "/people.js", "/gear.js", "/duck.js", "/map.js", "/web.js", "/plates.js", "/pictures.js", "/roadmap.js", "/follow.js", "/jargon.js", "/questions.js")
WINGS = {"Derivatives": "calc", "Integrals": "calc", "Series and sequences": "calc", "Algebra and trig": "alg", "Number theory": "num", "Logic and sets": "log"}


def live():
    """The check being worked on, written by app/tap.py, if it answers the gesture on the screen."""
    now = read(DATA / "checking.json", {})
    if showing["shot"] and now.get("shot") == showing["shot"]:
        return {"level": setting("level", "2"), **{k: now.get(k) for k in ("at", "stage", "lines", "html", "page", "status", "stuck")}, **study_requests.live_help(now.get("at")), "connect": connection(now)}


def connection(now):
    """The one question that is offered once a problem holds (REQ-414). Never while something is still to fix."""
    page = now.get("page") or ""
    if now.get("status") != "holds" or not re.fullmatch(r"data/lessons/[\w-]+\.html", page):
        return None
    if offered["at"] != now.get("at"):   # the screen asks several times a second, and the question must not change while it is read
        offered.update(at=now.get("at"), link=connect.after(read(DATA / "lessons" / f"{Path(page).stem}.json", {})))
    return offered["link"]


offered = {"at": None, "link": None}


SHEET = re.compile(r"/cards/([\w-]{16})/mathleet-cards-[\d-]{10}\.pdf")
sheets = {}   # the last files with cards to print, by a name nobody can guess. They stay in memory until they are fetched or the server stops


def print_cards(value):
    """Make the PDF that /cards asked for. (code, what the page is told)"""
    v = value if isinstance(value, dict) else {}
    ids = v.get("ids")
    if not (isinstance(ids, list) and 0 < len(ids) <= 1000 and all(isinstance(i, str) for i in ids)) or v.get("size") not in sheet.SIZES or v.get("paper") not in sheet.PAPERS or v.get("flip") not in sheet.FLIPS:
        return 400, {}
    want = set(ids)
    cards = [c for c in deck.page()["cards"] if c["id"] in want]
    if not cards:
        return 409, {"why": "These cards have changed. Load the page again."}
    try:
        body, plan = sheet.pdf(cards, v["size"], v["paper"], v["flip"])
    except sheet.Failed as e:
        return 503, {"why": str(e)}
    name = secrets.token_urlsafe(12)
    with SAVING:
        sheets[name] = body
        for old in list(sheets)[:-3]:
            del sheets[old]
    return 200, {"url": f"/cards/{name}/mathleet-cards-{date.today().isoformat()}.pdf", **plan}


def formulas():
    """The formulas of their own latest pages, newest first."""
    lib = connect.library()
    return list(dict.fromkeys(k for name in recent() for k in connect.touched(read(DATA / "lessons" / f"{name}.json", {}), lib)))


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def merge_rows(old, incoming):
    rows = old.copy()
    # Count occurrences: two identical entries in a legacy file are still two reps.
    seen = Counter(json.dumps(row, sort_keys=True) for row in rows)
    for row in incoming:
        key = json.dumps(row, sort_keys=True)
        if seen[key]:
            seen[key] -= 1
        else:
            rows.append(row)
    return sorted(rows, key=lambda row: row.get("at", 0))


def merge_progress(old, incoming):
    """Quiz and lesson tabs send snapshots. Keep the union of their attempt histories."""
    merged = {**old, **incoming}
    if old.get("from", 0) > incoming.get("from", 0):
        merged.update({k: old[k] for k in ("round", "from")})
    for field in ("answers", "starts"):
        if field not in incoming or field not in old:
            continue
        merged[field] = merge_rows(old[field], incoming[field])
    return merged


def merge_rewrites(old, incoming):
    """One new answer, or the whole list as a lesson read it. Every answer stays, each once, and the last 500 are kept."""
    rows = lambda v: v["answers"] if isinstance(v.get("answers"), list) else []
    when = lambda a: a["at"] if isinstance(a, dict) and isinstance(a.get("at"), (int, float)) else 0
    return {**old, **incoming, "answers": sorted(rows(old) + [a for a in rows(incoming) if a not in rows(old)], key=when)[-500:]}


def merge_unsure(old, mark):
    """One page that is marked “not sure”, or isn't any more."""
    pages = dict(old.get("pages") or {})
    pages.pop(mark["page"], None)
    return {**old, "pages": {**pages, mark["page"]: {"title": mark["title"], "at": time.time() * 1000}} if mark["on"] else pages}


def merge_drill(old, incoming):
    """Timings are history, cards are schedules, and each day's rep counts only grow."""
    merged = {**old, **incoming}
    merged["cards"] = {**old.get("cards", {}), **incoming.get("cards", {})}
    times = old.get("times", {}).copy()
    for chunk, rows in incoming.get("times", {}).items():
        times[chunk] = merge_rows(times.get(chunk, []), rows)
    merged["times"] = times
    if old.get("day") and incoming.get("day"):
        if old["day"] == incoming["day"]:
            reps = old.get("reps", {}).copy()
            ids = old.get("repIds", {}).copy()
            for chunk, count in incoming.get("reps", {}).items():
                before = set(ids.get(chunk, []))
                after = set(incoming.get("repIds", {}).get(chunk, []))
                previous = reps.get(chunk, 0)
                reps[chunk] = max(previous, count)   # older pages send counts alone
                if after:
                    ids[chunk] = sorted(before | after)
                    legacy = max(previous - len(before), count - len(after), 0)
                    reps[chunk] = max(reps[chunk], min(6, legacy + len(ids[chunk])))
            merged.update(reps=reps, repIds=ids)
        elif datetime.strptime(old["day"], "%a %b %d %Y") > datetime.strptime(incoming["day"], "%a %b %d %Y"):
            merged.update(day=old["day"], reps=old["reps"], repIds=old.get("repIds", {}))
        else:
            merged["repIds"] = incoming.get("repIds", {})
    return merged


def recent():
    """The user's own pages, newest first: each is a check page that still exists."""
    saved = read(PAGE_LOG, [])
    return [n for n in saved if isinstance(n, str) and re.fullmatch(r"[\w-]+", n) and (DATA / "lessons" / f"{n}.html").is_file()] if isinstance(saved, list) else []


def keep_page(address):
    """Remember a page of the user's own work, so that every other page can lead back to it."""
    name = Path(address.split("#")[0]).stem
    if read(DATA / "lessons" / f"{name}.json", {}).get("work"):
        temp = PAGE_LOG.with_suffix(".tmp")
        temp.write_text(json.dumps([name, *(n for n in recent() if n != name)][:5]), encoding="utf-8")
        temp.replace(PAGE_LOG)


def my_pages():
    library, out = read(ROOT / "facet" / "library.json", {}), []
    for name in recent():
        lesson = read(DATA / "lessons" / f"{name}.json", {})
        items = lesson.get("work", {}).get("items", [])
        subject = next((library[u]["subject"] for u in lesson.get("uses", []) if u in library), None)
        out.append({"name": name, "title": lesson.get("title", name), "problems": len(items), "recheck": sum(i.get("status") == "recheck" for i in items),
                    "wing": WINGS.get(subject), "links": bool(lesson.get("relations"))})
    return out


tried = {"day": None}


def week():
    """The weekly quiz: made by itself once a week, from what was missed the week before."""
    today = date.today()
    if tried["day"] != today:
        tried["day"] = today
        try:
            weekly.weekly()
        except SystemExit as e:
            print(f"The weekly quiz wasn't made: {e}", file=sys.stderr)
    names = sorted(p.stem for p in (DATA / "quizzes").glob("week-*.html") if p.stem[5:15] >= weekly.monday().isoformat())
    waiting = []
    for name in names:
        saved = read(DATA / "progress" / f"quiz-{name}.json", {})
        answered = {a["id"] for a in xp.answers(saved) if a.get("from", 0) == saved.get("from", 0)}
        ids = {str(q["id"]) for q in read(DATA / "quizzes" / f"{name}.json", {}).get("items", [])}
        if not answered or ids - answered:
            waiting.append((not bool(answered), name))
    ready = min(waiting) if waiting else None
    found = weekly.collect(weekly.monday(), today + timedelta(1))
    return {"ready": ready[1] if ready else None, "resume": bool(ready and not ready[0]), "collected": len(found), "questions": len({q["id"] for _, qs in found for q in qs}), "next": (weekly.monday() + timedelta(7)).isoformat()}


def glossary():
    words, places = read(ROOT / "facet" / "words.json", {}), read(ROOT / "facet" / "contexts.json", {})
    rows = [{"sign": s, "means": m, "use": words["useful"].get(s, ""), "places": places["signs"].get(s, [])} for s, m in words["symbols"].items()]
    more = [{"sign": s, "means": m, "use": u, "places": p} for s, (m, u, p) in places["more"].items()]
    extra = [{"sign": "=", "means": "both sides are the same", "use": "what you do to one side, you may do to the other", "places": places["signs"]["="]}]
    return {"signs": extra + more + sorted(rows, key=lambda r: -len(r["places"])), "terms": words["terms"]}


def with_menu(body):
    """Pages made before the menu existed, and the graph, get a way back to it."""
    if b'id="menu"' in body:
        return body
    look = "color:inherit;text-decoration:none;padding:8px 14px"
    links = ("" if "← Home<".encode() in body else f'<a href="/" style="{look}">☰ Menu</a>') + (f'<a href="/mypage" style="{look}">My page</a>' if recent() else "")
    bar = f'<div id="wayback" style="position:fixed;z-index:40;right:16px;bottom:16px;background:var(--ink,#191919);color:var(--bg,#fff);border-radius:9px;display:flex;font:600 15px system-ui,sans-serif">{links}</div>' if links else ""
    head, end, tail = body.rpartition(b"</body>")
    return head + bar.encode() + end + tail if end else body


def with_duck(body, nonce=None):
    """Dr. QuackEvoy lives on every page (REQ-442). Each page only runs scripts that carry its own nonce. The graph has none, so it gets a word for him."""
    found = re.search(rb"script-src 'nonce-([\w-]+)'", body)
    nonce = nonce.encode() if nonce else found[1] if found else b""
    body = body.replace(b"script-src 'unsafe-inline'", b"connect-src 'self'; script-src 'self' 'unsafe-inline'", 1)
    head, end, tail = body.rpartition(b"</body>")
    script = b'<script nonce="' + nonce + b'" src="/duck.js"></script>'
    return head + script + end + tail if end else body + script


def rewrite_set(query):
    """A typeset set for the legal rewrites page, with what was missed lately first. None when the address asks for something else."""
    asked = urllib.parse.parse_qs(query, keep_blank_values=True)
    kinds, n = [k for k in asked.get("kinds", [""])[0].split(",") if k], asked.get("n", ["10"])[0]
    if not set(kinds) <= set(rewrites.KINDS) or not re.fullmatch(r"[0-9]{1,2}", n) or not 1 <= int(n) <= 20:
        return None
    misses = rewrites.missed(read(DATA / "progress" / "algebra-rewrites.json", {}))
    return {"items": rewrites.typeset(rewrites.batch(kinds, int(n), misses=misses)), "kinds": tex.fill(rewrites.KINDS)}


def my_week(query):
    """What /myweek shows. skip: the slips left for later. None when the address asks for something else."""
    skip = urllib.parse.parse_qs(query).get("skip", [""])[0]
    if not re.fullmatch(r"[0-9a-f,]{0,2000}", skip):
        return None
    try:
        return myweek.page(skip.split(","))
    except SystemExit as e:   # math that can't be typeset
        print(f"My week: {e}", file=sys.stderr)


def my_answer(value):
    """Keep an answer to a problem of My week: the number of a choice, or whether it came out right. (code, what came of it)"""
    v = value if isinstance(value, dict) else {}
    key, id_, ok, pick = (v.get(k) for k in ("key", "id", "ok", "pick"))
    if not (isinstance(key, str) and isinstance(id_, str) and ((type(ok) is bool and pick is None) or (type(pick) is int and ok is None))):
        return 400, None
    with SAVING:
        done = myweek.answer(key, id_, ok, pick)
    return (200, done) if done else (409, None)   # it was answered in another window


def similar(study):
    """The practice made for the last problem, if there is some."""
    name = (study.get("working_on") or study.get("last") or {}).get("similar", "")
    return f"/data/quizzes/{name}.html" if re.fullmatch(r"[\w-]+", name or "") and (DATA / "quizzes" / f"{name}.html").is_file() else None


def picture(id_):
    """The menu works without a picture, so one that can't be made only leaves a line in the log."""
    try:
        return ideas.shown(id_)
    except (SystemExit, OSError, subprocess.SubprocessError) as e:
        print(f"No picture for {id_}: {e}", file=sys.stderr)


def finder():
    """Everything the menu's search can open: equations, signs, words, lessons and practice (REQ-409)."""
    library, words = read(ROOT / "facet" / "library.json", {}), glossary()
    out = [{"kind": "Equation", "title": e["title"], "more": e["subject"], "url": f"/data/lessons/library.html#{name}"} for name, e in library.items()]
    out += [{"kind": "Sign", "title": s["sign"], "more": s["means"], "url": "/symbols"} for s in words["signs"]]
    out += [{"kind": "Word", "title": word, "more": means, "url": "/symbols"} for word, means in words["terms"].items()]
    out += [{"kind": "Algebra lesson", "title": s["title"], "more": f"Section {n}", "url": f"/algebra/{n}"} for n, s in section.book().items() if (ROOT / "algebra" / "sections" / f"{s['name']}.json").is_file()]
    out += [{"kind": "Tool", "title": "The missing piece", "more": "One idea that may be behind several slips", "url": "/missing"}, *subjects.entries()]
    for folder, kind in (("plans", "Your lesson"), ("drills", "Reps"), ("quizzes", "Quiz")):
        for page in sorted((DATA / folder).glob("*.html")):
            if not page.stem.startswith("algebra-"):
                saved = read(page.with_suffix(".json"), {})
                out.append({"kind": kind, "title": saved.get("title") or saved.get("topic") or page.stem, "more": "", "url": f"/data/{folder}/{page.name}"})
    return out


def last_problem():
    """The pieces of the newest page that explains them, so the menu can light up a piece, its word and its place in the picture together. None without one."""
    library = make_facet.read("library.json")
    for name in recent():
        lesson = read(DATA / "lessons" / f"{name}.json", {})
        if not (lesson.get("equation") and lesson.get("symbols")):
            continue
        try:
            make_facet.prepare(lesson, library)
            v = lesson["visual"]
            # What a closed step works out stays out of the menu too.
            shown = [s for s in lesson["symbols"] if not s.get("wait")]
            ids = {s["id"] for s in shown}
            plot = {"x": v["x"], "y": v["y"], "curves": [{k: c.get(k) for k in ("sym", "slot", "points")} for c in v["curves"] if c.get("sym") is None or c["sym"] in ids],
                    "marks": [{k: m.get(k) for k in ("sym", "slot", "kind", "at", "line", "points")} for m in v["marks"] if m.get("sym") in ids]} if v["type"] == "plot" else None
            return {"name": name, "url": f"/data/lessons/{name}.html", "plot": plot, **tex.fill({"title": lesson["title"], "equation": lesson["equation"],
                    "symbols": [{"id": s["id"], "slot": s["slot"], "sign": f"${s['tex']}$", "name": s["name"], "means": s["means"], "get": s["get"]} for s in shown]})}
        except (SystemExit, KeyError, TypeError, ValueError) as e:   # an older page that no longer passes the builder's checks
            print(f"No live problem from {name}: {e}", file=sys.stderr)
    return None


def suggest(modules, due, mistakes, known):
    """What to study next, most useful first: the plan, what keeps going wrong, a new idea next to a familiar one, then review."""
    out = [{"title": m["title"], "why": m.get("why") or f"Next in {m['course']}", "url": f"/data/drills/{m['drill']}.html" if m.get("drill") and (DATA / "drills" / f"{m['drill']}.html").is_file() else None,
            "say": f"Give me a first problem on {m['title']}", "do": "Start"} for m in [m for m in modules if not m["done"]][:1]]
    topics = {}
    for e in mistakes:
        if e["fixed"] is None:
            topics[e["topic"]] = topics.get(e["topic"], 0) + 1
    for topic, n in sorted(topics.items(), key=lambda t: -t[1])[:1]:
        out.append({"title": topic.capitalize(), "why": f"{n} {'mistake' if n == 1 else 'mistakes'} here still to fix. Fixing one earns 30 XP.", "url": None, "say": f"/practice {topic}", "do": "Practice"})
    # A skill that only needs time to prove itself, or that has been left alone too long.
    now = time.time() * 1000
    ripe = [(m["state"] != "refresh", m["last"], s) for s, m in known.items() if m["state"] == "refresh" or (m["state"] == "learning" and sum(ok for _, ok in m["checks"]) >= 3 and not m["checks"][2][1] and now - m["first"] >= 3 * 864e5)]
    for fresh, last, skill in sorted(ripe)[:1]:
        days = int((now - last) / 864e5)
        plan = next((p.stem for p in (DATA / "plans").glob("*.json") if read(p, {}).get("skill", "").strip().lower() == skill and p.with_suffix(".html").is_file()), None)
        out.append({"title": skill.capitalize(), "why": f"It has been {days} days. Getting one right now {'shows it stuck' if fresh else 'keeps it mastered'}.", "url": f"/data/plans/{plan}.html#final" if plan else None, "say": f"/practice {skill}", "do": "Prove it"})
    library = read(ROOT / "facet" / "library.json", {})
    pages = sorted((DATA / "lessons").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    used = [u for p in pages for u in read(p, {}).get("uses", []) if u in library]
    for near in dict.fromkeys(used):
        new = next(((i, why) for i, why in library[near]["links"] if i in library and i not in used), None)
        if new:
            out.append({"title": library[new[0]]["title"], "why": f"New for you, and next to “{library[near]['title']}”, which you have used.", "url": f"/data/lessons/library.html#{new[0]}", "say": None, "do": "Look", "about": new[0]})
            break
    for x in out:   # an equation and a picture of the idea, with numbers of its own
        x["idea"] = picture(x.pop("about", None) or ideas.find(x["title"]))
    if due:
        out.append({"cards": due, "title": "Flashcards", "why": f"{due} {'card is' if due == 1 else 'cards are'} due today.", "url": "#practice", "say": None, "do": "Review"})
    return out


def did():
    """What was done today, worked out from saved answers only (REQ-413)."""
    midnight, now = datetime.combine(date.today(), datetime.min.time()).timestamp() * 1000, time.time() * 1000
    here = lambda at: midnight <= at <= now
    answers = lambda plans: any(here(a["at"]) for f in (DATA / "progress").glob("quiz-*.json") if f.stem.startswith("quiz-plan-") == plans for a in read(f, {}).get("answers", []))
    # A card keeps only when it comes back. A right answer moved it on by the gap of its old box, so that says when it was given.
    gaps, cards = (1, 3, 7, 16, 35), [c for f in (DATA / "progress").glob("*.json") if not f.stem.startswith("quiz-") for c in (read(f, {}).get("cards") or {}).values() if isinstance(c, dict)]
    moved = any(here(c["due"] - gap * 864e5) for c in cards if c.get("box") in (1, 2, 3, 4) for gap in ((16, 35) if c["box"] == 4 else gaps[c["box"] - 1:c["box"]]))
    return {"fix": any(here(a["at"]) for s in myweek.load()["slips"].values() for a in s.get("answers", [])), "learn": answers(True), "remember": answers(False) or moved}


def state():
    """Everything the home page shows."""
    study = read(DATA / "study.json", {})
    now = datetime.now().timestamp() * 1000
    activity, drills, quizzes = {}, [], []

    def count(at):
        day = datetime.fromtimestamp(at / 1000).date().isoformat()
        activity[day] = activity.get(day, 0) + 1

    for page in sorted((DATA / "drills").glob("*.html")):
        drill, saved = read(page.with_suffix(".json"), {}), read(DATA / "progress" / f"{page.stem}.json", {})
        # A chunk is mastered after three matching reps from memory, without peeking.
        mastered = sum(sum(bool(r["ok"]) and not r.get("peeked") for r in saved.get("times", {}).get(c["name"], [])) >= 3 for c in drill.get("chunks", []))
        for reps in saved.get("times", {}).values():
            for rep in reps:
                count(rep["at"])
        boxes = saved.get("cards", {})
        due = [c for c in drill.get("cards", []) if boxes.get(str(c["id"]), {}).get("due", 0) <= now]
        due.sort(key=lambda c: ({"mistake": 0, "work": 1}.get(c["from"], 2), not c.get("sure")))
        today = saved.get("reps", {}) if saved.get("day") == datetime.now().strftime("%a %b %d %Y") else {}
        drills.append({"name": page.stem, "title": drill.get("title", page.stem), "chunks": len(drill.get("chunks", [])),
                       "mastered": mastered, "finished": sum(n >= 6 for n in today.values()), "due": len(due),
                       "card": next(iter(deck.typeset([{**{k: due[0].get(k) for k in ("id", "from")}, **{k: f"<div data-nojargon>{due[0].get(k)}</div>" for k in ("front", "back")}}])), None) if due else None})
    for page in sorted((DATA / "quizzes").glob("*.html")):
        answers = read(DATA / "progress" / f"quiz-{page.stem}.json", {}).get("answers", [])
        for answer in answers:
            count(answer["at"])
        quiz = read(page.with_suffix(".json"), {})
        quizzes.append({"name": page.stem, "title": quiz.get("title", page.stem), "items": len(quiz.get("items", [])),
                        "answered": len(answers), "solved": len({str(a["id"]) for a in answers if a["ok"]} & {str(i["id"]) for i in quiz.get("items", [])}), "right": sum(a["ok"] for a in answers)})

    for page in (DATA / "plans").glob("*.html"):
        saved = read(DATA / "progress" / f"quiz-plan-{page.stem}.json", {})
        for field in ("answers", "starts"):
            for rep in saved.get(field, []):
                count(rep["at"])
    known = xp.mastery(DATA)

    kinds, unfixed, mistakes = {}, 0, subjects.logged()
    for entry in mistakes:
        if xp.stamp(entry["time"]) >= now - 30 * 864e5:
            kinds[entry["type"]] = kinds.get(entry["type"], 0) + 1
            unfixed += entry["fixed"] is None
    today = date.today()
    streak, day = 0, today if today.isoformat() in activity else today - timedelta(1)
    while day.isoformat() in activity:
        streak, day = streak + 1, day - timedelta(1)
    level = DATA / "level"
    used = [f for f in (DATA / "progress").glob("*.json") if (DATA / ("quizzes" if f.stem.startswith("quiz-") else "drills") / f"{f.stem.removeprefix('quiz-')}.html").exists()]
    latest = max(used, key=lambda f: f.stat().st_mtime, default=None)
    resume = None
    if latest:
        kind = "quizzes" if latest.stem.startswith("quiz-") else "drills"
        name = latest.stem.removeprefix("quiz-")
        page = next(p for p in (quizzes if kind == "quizzes" else drills) if p["name"] == name)
        resume = {"title": page["title"], "url": f"/data/{kind}/{name}.html", "chunk": read(latest, {}).get("chunk") if kind == "drills" else None}
    return {"did": did(), "trace": missing.first() or trace.first(), "connect": connect.summary(formulas()), "session": session(), "last": study.get("last"), "modules": study.get("modules", []), "exam": study.get("exam"), "working": study.get("working_on"), "resume": resume, "similar": similar(study), "xp": xp.summary(DATA), "suggest": suggest(study.get("modules", []), sum(d["due"] for d in drills), mistakes, known), "mastery": known, "algebra": algebra(known), "study": study_requests.status(), "pages": my_pages(), "week": week(), "myweek": myweek.summary(), "today": today.isoformat(),
            "drills": drills, "quizzes": quizzes, "streak": streak, "total": sum(activity.values()), "unfixed": unfixed,
            "mistakes": sorted(kinds.items(), key=lambda k: -k[1]), "level": level.read_text().strip() if level.exists() else "2",
            "activity": [[d.isoformat(), activity.get(d.isoformat(), 0)] for d in (today - timedelta(n) for n in range(13, -1, -1))]}


def ask(*command):
    """What one of the built tools says about the cameras or microphones. Neither is turned on."""
    try:
        found = json.loads(subprocess.run([str(ROOT / "bin" / command[0]), *command[1:]], capture_output=True, text=True, timeout=10).stdout)
        return found if isinstance(found, list) else []
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def algebra(known):
    """The chapters of Algebra Reps: which sections have a lesson, and how well each is known."""
    asked = {r["topic"] for r in study_requests.usable() if r["status"] in ("waiting", "working")}
    chapters = []
    for n, s in section.book().items():
        chapter = int(n.split(".")[0])
        if not chapters or chapters[-1]["n"] != chapter:
            chapters.append({"n": chapter, "title": s["chapter"], "sections": [], "mixed": (ROOT / "algebra" / "sections" / f"algebra-mixed-{chapter}.json").is_file()})
        lesson = read(DATA / "plans" / f"{s['name']}.json", None) or read(ROOT / "algebra" / "sections" / f"{s['name']}.json", {})
        ask = f"Algebra Reps {n}: {s['title']}"
        chapters[-1]["sections"].append({"n": n, "title": s["title"], "ask": ask, "ready": bool(lesson), "asked": ask in asked, "state": known.get(lesson.get("skill", "").strip().lower(), {}).get("state", "new")})
    return chapters


def section_page(n):
    """The lesson for one section. One that comes with the program is built the first time it is opened, and again when it has changed."""
    s = {"name": f"algebra-{n}"} if re.fullmatch(r"mixed-\d{1,2}", n) and (ROOT / "algebra" / "sections" / f"algebra-{n}.json").is_file() else section.book().get(n)
    if not s:
        return None
    ours, page = ROOT / "algebra" / "sections" / f"{s['name']}.json", DATA / "plans" / f"{s['name']}.html"
    with SAVING:
        if ours.is_file() and not (page.is_file() and page.stat().st_mtime >= max(p.stat().st_mtime for p in (ours, *tex.LOOK, *(ROOT / "plan").glob("*.*"), *(ROOT / "algebra").glob("*.*")))):
            made = subprocess.run([sys.executable, str(ROOT / "plan" / "make_plan.py"), str(ours)], capture_output=True, text=True)
            if made.returncode:
                print(f"Section {n} wasn't built: {made.stderr.strip()}", file=sys.stderr)
    return f"/data/plans/{s['name']}.html" if page.is_file() else f"/?section={n}#algebra"   # not written yet: the menu can ask for it


def cameras():
    return ask("deskshot", "--camera", "--json")


def microphones():
    return ask("Listen.app/Contents/MacOS/Listen", "--mics")


def setting(name, default=""):
    try:
        return (DATA / name).read_text(encoding="utf-8").strip()
    except OSError:
        return default


def settings():
    trigger = setting("trigger")
    return {"trigger": trigger if trigger in ("palm", "key") else "tap", "voice": "off" if setting("voice") == "off" else "on",
            "palm": "on" if setting("palm") == "on" else "off", "level": setting("level", "2")}


def devices():
    def device(name, found):
        chosen = setting(name).split("\n")
        chosen = {"id": chosen[0], "name": chosen[1]} if len(chosen) == 2 else None
        return {"found": found, "chosen": chosen, "missing": bool(chosen) and all(d["id"] != chosen["id"] for d in found)}
    with ThreadPoolExecutor(2) as pool:
        cams, mics = pool.submit(cameras), pool.submit(microphones)
        return {"camera": device("camera", cams.result()), "mic": device("mic", mics.result())}


def choose(value):
    """Change one setting. A camera or microphone must be one that is connected."""
    name, to = (value.get("set"), value.get("to")) if isinstance(value, dict) else (None, None)
    allowed = {"trigger": ("tap", "palm", "key"), "voice": ("on", "off"), "palm": ("on", "off"), "level": ("1", "2", "3", "4")}
    if not isinstance(name, str) or not isinstance(to, str):
        return False
    if name in ("camera", "mic"):
        device = None if to == "auto" else next((d for d in (cameras() if name == "camera" else microphones()) if d["id"] == to), None)
        if to != "auto" and not device:
            return False
        text = f"{device['id']}\n{device['name']}\n" if device else None
    elif to in allowed.get(name, ()):
        text = to + "\n"
    else:
        return False
    with SAVING:
        if text is None:
            (DATA / name).unlink(missing_ok=True)
        else:
            temp = DATA / f"{name}.tmp"
            temp.write_text(text, encoding="utf-8")
            temp.replace(DATA / name)
    return True


asked_at = -99.0   # when the menu last asked for a session


def session():
    """on: Claude is open. starting: its window was just asked for. off: neither."""
    return "on" if coach.is_open() else "starting" if time.monotonic() - asked_at < 45 else "off"


def start_session():
    """Open a terminal window with Claude in it, which turns the desk camera on. Only the student's own click does this."""
    global asked_at
    with SAVING:
        if session() != "off":
            return True
        asked_at = time.monotonic()
    # A program that was opened from the Dock knows few folders, so the new window gets the ones this server has.
    keep = {k: v for k, v in os.environ.items() if k == "PATH" or k.startswith("MATHLEET_")}
    script = DATA / "session.command"
    script.write_text("#!/bin/sh\n" + "".join(f"export {k}={shlex.quote(v)}\n" for k, v in keep.items()) + f"cd {shlex.quote(str(ROOT))} && exec make -s run\n", encoding="utf-8")
    script.chmod(0o700)
    ghostty = Path("/Applications/Ghostty.app").exists()
    opened = subprocess.run(["open", "-na", "Ghostty", "--args", "-e", str(script)] if ghostty else ["open", str(script)], capture_output=True).returncode == 0
    if not opened:
        asked_at = -99.0
    return opened


def act(value):
    """The few changes the home page may make to the study plan, and starting a session."""
    do, on = (value.get("do"), value.get("on")) if isinstance(value, dict) else (None, None)
    if do == "session":
        return start_session()
    if do in ("done", "undo", "next") and type(on) is int:
        command = ["move", str(on), "1"] if do == "next" else [do, str(on)]
    elif do == "day-done" and isinstance(on, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", on):
        command = [do, on]
    elif do == "quiz-now":
        with SAVING:
            return subprocess.run([sys.executable, str(ROOT / "quiz" / "weekly.py"), "--now"], capture_output=True).returncode == 0
    else:
        return False
    with SAVING:
        return subprocess.run([sys.executable, str(ROOT / "home" / "study.py"), *command], capture_output=True).returncode == 0


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="text/plain", policy=None, download=None):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if kind == "text/html":   # no other page may hold one of these in a frame
            policy = policy or "frame-ancestors 'none'"
        if policy:
            self.send_header("Content-Security-Policy", policy)
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # Refuses other websites that point their own name at this address.
        port = self.server.server_address[1]
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.reply(403)
        return False

    def do_GET(self):
        if not self.local():
            return
        path = urllib.parse.unquote(self.path.split("?")[0])
        if path in HOME:
            nonce = secrets.token_urlsafe(16)
            page = (ROOT / HOME[path]).read_text(encoding="utf-8").replace("__NONCE__", nonce)
            if path == "/rewrites":
                page = page.replace("__DATA_ID__", WHO)
            page = tex.dress(page)
            policy = f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'"
            if "/*KATEX*/" in page:   # a page with typeset math carries the fonts in it
                page, policy = page.replace("/*KATEX*/", tex.styles()), policy + "; font-src data:"
            return self.reply(200, with_duck(page.encode(), nonce), "text/html", policy)
        if path == "/now":
            showing["seen"] = time.monotonic()
            if time.monotonic() - showing["since"] > 240:   # nobody is answering
                showing.update(busy=None, photo=None)
            return self.reply(200, json.dumps({**{k: showing[k] for k in ("turn", "page", "busy", "busyTurn", "kind")}, "photo": bool(showing["photo"]), "age": time.monotonic() - showing["since"], "live": live()}).encode(), "application/json")
        if path == "/photo":   # the page being checked. It is only kept in memory, until it has been read
            return self.reply(200, showing["photo"], "image/jpeg") if showing["photo"] else self.reply(404)
        if path == "/facet":
            nonce = secrets.token_urlsafe(16)
            return self.reply(200, with_duck(tex.dress((ROOT / "facet" / "waiting.html").read_text(encoding="utf-8")).replace("__NONCE__", nonce).replace("/*KATEX*/", tex.styles()).encode(), nonce), "text/html",
                              f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; img-src 'self'; font-src data:; frame-ancestors 'none'")
        if path == "/whoami":
            return self.reply(200, WHO.encode())
        if path == "/state":
            return self.reply(200, json.dumps(state(), ensure_ascii=False).encode(), "application/json")
        if path == "/study":
            return self.reply(200, json.dumps(study_requests.status(), ensure_ascii=False).encode(), "application/json")
        if path == "/devices":
            return self.reply(200, json.dumps(devices(), ensure_ascii=False).encode(), "application/json")
        if path == "/settings":
            return self.reply(200, json.dumps(settings(), ensure_ascii=False).encode(), "application/json")
        if path == "/mypage":   # whatever page of theirs was checked last
            mine = recent()
            self.send_response(302)
            self.send_header("Location", f"/data/lessons/{urllib.parse.quote(mine[0])}.html" if mine else "/")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            return self.end_headers()
        if path.startswith("/algebra/"):
            to = section_page(path[len("/algebra/"):])
            if not to:
                return self.reply(404, b"No such section")
            self.send_response(302)
            self.send_header("Location", to)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            return self.end_headers()
        if path == "/symbols.json":
            return self.reply(200, json.dumps(glossary(), ensure_ascii=False).encode(), "application/json")
        if path == "/find.json":
            return self.reply(200, json.dumps(finder(), ensure_ascii=False).encode(), "application/json")
        if path == "/guide.json":
            return self.reply(200, (ROOT / "home/guide.json").read_bytes(), "application/json")
        if path == "/last.json":
            return self.reply(200, json.dumps(last_problem(), ensure_ascii=False).encode(), "application/json")
        if path in ("/rewrites.js", "/move.js"):
            return self.reply(200, (ROOT / "algebra" / path[1:]).read_bytes(), "text/javascript")
        if path == "/rewrites.json":
            body = rewrite_set(urllib.parse.urlsplit(self.path).query)
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if path == "/connect.json":
            key = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("link", [None])[0]
            body = connect.page(key, formulas())
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if path == "/subjects.json":
            return self.reply(200, json.dumps({**subjects.page(), **trace.page(), "missing": missing.first()}, ensure_ascii=False).encode(), "application/json")
        if path == "/missing.json":
            return self.reply(200, json.dumps(missing.page(), ensure_ascii=False).encode(), "application/json")
        if path == "/station.json":
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = subjects.rounds(query["which"][0]) if "which" in query else subjects.station(query.get("topic", [""])[0])
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if path == "/look.json":
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = subjects.look(query.get("topic", [""])[0], trace=query.get("trace") == ["1"])
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if path == "/cards.json":
            return self.reply(200, json.dumps(deck.page(), ensure_ascii=False).encode(), "application/json")
        if printed := SHEET.fullmatch(path):
            body = sheets.get(printed[1])
            return self.reply(200, body, "application/pdf", download=path.rpartition("/")[2]) if body else self.reply(404, b"Make the file again")
        if path == "/web.json":
            return self.reply(200, json.dumps({"svg": connect.web(), "names": {k: e["title"] for k, e in connect.library().items()}}, ensure_ascii=False).encode(), "application/json")
        if path == "/myweek.json":
            body = my_week(urllib.parse.urlsplit(self.path).query)
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if path in SCRIPTS:
            return self.reply(200, (ROOT / ("facet" if path == "/jargon.js" else "home") / path[1:]).read_bytes(), "text/javascript")
        if PAGES.fullmatch(path):
            file = DATA / path[len("/data/"):] if path.startswith("/data/") else ROOT / path[1:]
            if path == "/data/lessons/library.html":
                with SAVING:
                    make_facet.ensure_library(file)
            body = file.read_bytes() if file.is_file() else b""
            if path == "/graph/graph.html":   # it is also opened as a file, so it is dressed only here
                body = tex.dress(body.decode()).encode()
            if path.startswith("/data/lessons/"):   # use today's setting even for pages built before it changed
                voice = b"false" if settings()["voice"] == "off" else b"true"
                body = re.sub(rb'(?<!\\)"voiceOn": (?:true|false)(?=[,}])', b'"voiceOn": ' + voice, body, count=1)
            if path.startswith("/data/quizzes/") and b'$("retry").onclick = start; start();' in body:
                # Keep the saved questions and page nonce. Older built quizzes need today's resume and save code too.
                script = re.compile(rb'<script type="module" nonce="[\w-]+">(\s*// Served quizzes use the data folder\..*?)</script>', re.S)
                if old := script.search(body):
                    current = script.search((ROOT / "quiz/template.html").read_bytes())
                    body = body[:old.start(1)] + current[1] + body[old.end(1):]
            if path.startswith(("/data/drills/", "/data/quizzes/")):   # practice that waits in the browser has to know whose it is
                body = body.replace(b"<title>", f'<meta name="mathleet-data" content="{WHO}"><title>'.encode(), 1)
            return self.reply(200, with_duck(with_menu(body)), "text/html") if body else self.reply(404, b"No such page")
        match = PROGRESS.fullmatch("/progress/minds" if path == "/game/minds" else path)
        if match:
            file = DATA / "progress" / f"{match[1]}.json"
            if match[1] == "minds" and self.minds_drill() and file.is_file():
                old = json.loads(file.read_bytes())
                drill = {k: old[k] for k in MINDS_DRILL if k in old}
                if "reps" not in drill:
                    drill.pop("day", None)  # a game-only save used day for healing
                return self.reply(200, json.dumps(drill).encode(), "application/json")
            return self.reply(200, file.read_bytes() if file.is_file() else b"{}", "application/json")
        self.reply(404, b"No such page")

    def minds_drill(self):
        return urllib.parse.urlsplit(self.headers.get("Referer", "")).path == "/data/drills/minds.html"

    def do_POST(self):
        if not self.local():
            return
        action, turn, change, topic, mine, link, look, cards, block, piece, quack, rewrite, unsure = (self.path == p for p in ("/action", "/now", "/settings", "/study", "/myweek", "/connect", "/look", "/cards", "/trace", "/missing", "/duck", "/rewrites", "/unsure"))
        match, size = PROGRESS.fullmatch("/progress/minds" if self.path == "/game/minds" else self.path), self.headers.get("Content-Length", "")
        # Other websites can't send this header without permission, which is never given.
        if not (match or action or turn or change or topic or mine or link or look or cards or block or piece or quack or rewrite or unsure) or "1" not in (self.headers.get("X-MathLeet"), self.headers.get("X-MathReps")):   # the second is the old name: pages built before the change still send it
            return self.reply(403)
        if not size.isdigit() or int(size) > (12_000_000 if turn else 2_000_000):
            return self.reply(413)
        try:
            value = json.loads(self.rfile.read(int(size)))
        except ValueError:
            return self.reply(400)
        if turn:   # says whether a lesson is open to show it in
            page, busy = (value.get("page"), value.get("busy")) if isinstance(value, dict) else (None, None)
            try:
                photo, shot = base64.b64decode(value.get("photo") or "", validate=True), value.get("shot")
            except (AttributeError, TypeError, ValueError):
                photo, shot = b"", None
            if not photo.startswith(b"\xff\xd8"):   # only a JPEG
                photo = None
            with SAVING:
                if isinstance(value, dict) and isinstance(value.get("read"), str):   # read, or given up: the full photo isn't needed any more
                    if value["read"] == showing["shot"]:
                        showing["photo"] = None
                elif isinstance(page, str) and LESSON.fullmatch(page) and showing["busy"] and shot and showing["shot"] and shot != showing["shot"]:
                    keep_page(page)   # a newer tap is on the screen already
                elif isinstance(page, str) and LESSON.fullmatch(page):
                    showing.update(turn=showing["turn"] + 1, page=page, busy=None, photo=None)
                    keep_page(page)
                elif busy in GESTURES:
                    study_requests.new_gesture(shot)
                    showing.update(busy=busy, kind=busy, busyTurn=showing["busyTurn"] + 1, since=time.monotonic(), photo=photo, shot=shot if isinstance(shot, str) else None)
                else:
                    return self.reply(400)
            return self.reply(200, json.dumps({"open": time.monotonic() - showing["seen"] < 3}).encode(), "application/json")
        if quack:
            code, said = duck.answer(value)
            return self.reply(code, json.dumps(said, ensure_ascii=False).encode(), "application/json")
        if cards:
            code, made = print_cards(value)
            return self.reply(code, json.dumps(made).encode(), "application/json")
        if link:
            with SAVING:
                return self.reply(204 if connect.answer(value) else 400)
        if look:
            with SAVING:
                body = subjects.answer(value)
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if block:
            try:
                with SAVING:
                    return self.reply(204 if trace.rebuild(value, study_requests.add) else 400)
            except study_requests.Damaged as e:
                return self.reply(503, str(e).encode())
        if piece:
            try:
                with SAVING:
                    body = missing.act(value, study_requests.add)
            except study_requests.Damaged as e:
                return self.reply(503, str(e).encode())
            return self.reply(200, json.dumps(body, ensure_ascii=False).encode(), "application/json") if body else self.reply(400)
        if mine:
            try:
                code, done = my_answer(value)
            except myweek.Damaged as e:
                return self.reply(503, str(e).encode())
            return self.reply(code, json.dumps(done).encode(), "application/json")
        if topic:
            name = value.get("topic") if isinstance(value, dict) else None
            try:
                if isinstance(name, str) and name.lower() in study_requests.HELP:
                    with SAVING:
                        check = read(DATA / "checking.json", {})
                        if not showing["shot"] or check.get("shot") != showing["shot"] or not study_requests.queue_help(name, value.get("at"), value.get("n")):
                            return self.reply(409)
                    return self.reply(204)
                return self.reply(204 if isinstance(value, dict) and study_requests.add(value.get("topic")) else 400)
            except study_requests.Damaged as e:
                return self.reply(503, str(e).encode())
        if action or change:
            return self.reply(204 if (act if action else choose)(value) else 400)
        if self.headers.get("X-MathLeet-Data", WHO) != WHO:   # practice from another data folder, which once had this address
            return self.reply(409)
        v = value if isinstance(value, dict) else {}
        if rewrite:   # one answer. The page for it has an address of its own, because an older server would put it in the place of all the others
            if not (isinstance(v.get("id"), str) and v.get("kind") in rewrites.KINDS and type(v.get("ok")) is bool and type(v.get("at")) in (int, float)):
                return self.reply(400)
            value = {"answers": [value]}
        if unsure and not (isinstance(v.get("page"), str) and re.fullmatch(r"[\w%-]{1,400}", v["page"]) and isinstance(v.get("title"), str) and type(v.get("on")) is bool):
            return self.reply(400)
        name = "algebra-rewrites" if rewrite else "unsure" if unsure else match[1]
        file = DATA / "progress" / f"{name}.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        with SAVING:
            if name == "minds":
                if not isinstance(value, dict):
                    return self.reply(400)
                try:
                    old = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
                    revision = old.get("revision", 0)
                except (ValueError, AttributeError):
                    return self.reply(400)
                expected = self.headers.get("X-Minds-Revision")
                if self.path == "/progress/minds" and expected is None and (
                    self.minds_drill() or ("team" not in value and "reps" in value)
                ):
                    if "day" in old and "team" in old:
                        old.setdefault("restDay", old["day"])
                    value = {**old, **{k: value[k] for k in MINDS_DRILL if k in value}}
                elif expected == str(revision):
                    value = {**old, **{k: value[k] for k in MINDS_GAME if k in value}, "revision": revision + 1}
                else:
                    return self.reply(409)
            is_drill = isinstance(value, dict) and "cards" in value
            merge = merge_unsure if unsure else merge_rewrites if name == "algebra-rewrites" else merge_drill if is_drill else merge_progress if name.startswith("quiz-") else None
            if unsure and not file.exists():
                value = merge_unsure({}, value)
            elif merge and file.exists():
                try:
                    value = merge(json.loads(file.read_text(encoding="utf-8")), value)
                except (ValueError, TypeError, AttributeError, KeyError):
                    return self.reply(400)
            temp = file.with_suffix(".tmp")
            temp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
            temp.replace(file)
        self.reply(204)

    def log_message(self, *_):
        pass


def running():
    try:
        url = URL.read_text().strip()
        with urllib.request.urlopen(url + "/whoami", timeout=1) as r:
            return url if r.read(64) == WHO.encode() else None
    except (OSError, ValueError):
        return None


def shown(base, **what):
    """Tell the window that is already open what to show. False when there is none, None when the server doesn't understand."""
    request = urllib.request.Request(base + "/now", json.dumps(what).encode(), {"X-MathLeet": "1"})
    try:
        with urllib.request.urlopen(request, timeout=2) as r:
            return json.load(r)["open"]
    except (OSError, ValueError):
        return None


def stop_with_the_app(server):
    """The app may be opened again, or a session may go on without it, so look at both."""
    while coach.alive(APP, "MathLeet") or coach.is_open():
        time.sleep(2)
    server.shutdown()


def own_app():
    """The MathLeet app, when it is installed and opens this folder with this folder's data."""
    if os.environ.get("MATHLEET_DATA"):
        return None
    for app in (Path.home() / "Applications/MathLeet.app", Path("/Applications/MathLeet.app")):
        try:
            if Path(plistlib.loads((app / "Contents/Info.plist").read_bytes())["MathLeetRoot"]) == ROOT:
                return app
        except (OSError, ValueError, KeyError, plistlib.InvalidFileException):
            continue
    return None


def show(address, facet):
    """Open an address: Facet pages in their own window, everything else in the browser."""
    if facet and address.rstrip("/").count("/") == 2 and "#" not in address and (app := own_app()):   # the main menu
        subprocess.run(["open", str(app)], check=True)
        return
    window = facet and WINDOW.exists()
    subprocess.run(["open", "-n", "-a", str(WINDOW), "--args", address] if window else ["open", address], check=True)


if sys.argv[1:2] == ["--busy"] and len(sys.argv) in (3, 4) and sys.argv[2] in GESTURES:
    base, what = running(), {"busy": sys.argv[2]}
    if len(sys.argv) == 4:   # the photo, and which one it is: FOLDER/N.jpg
        photo = Path(sys.argv[3])
        what["shot"] = f"{photo.parent.name}/{photo.stem}"
        try:
            what["photo"] = base64.b64encode(photo.read_bytes()).decode()
        except OSError:
            pass
    if base and shown(base, **what) is False:
        show(f"{base}/facet", True)
elif sys.argv[1:2] == ["--open"] and len(sys.argv) == 3:
    page, _, after = sys.argv[2].partition("#")
    base = running()
    if page in ("home", "modes", "myweek", "cards"):
        if not base:
            raise SystemExit("MathLeet isn't running. Start it with make, or make home for the pages alone.")
        page = "" if page == "home" else page
    after = urllib.parse.quote(after, safe="%=&,*()/+-~!|:;@?'$")   # macOS refuses addresses with raw symbols
    if base and LESSON.fullmatch(sys.argv[2]) and shown(base, page=sys.argv[2]):
        raise SystemExit
    address = f"{base}/{urllib.parse.quote(page)}" if base else (ROOT / page).as_uri()
    show(address + ("#" + after if after else ""), page.startswith("data/lessons/") or not page)   # the main menu lives in the Facet window too
elif sys.argv[1:] == ["--running"]:
    print(running() or sys.exit(1))
elif sys.argv[1:] in ([], ["--home"]) or sys.argv[1:2] == ["--app"] and len(sys.argv) == 3 and sys.argv[2].isdigit():
    for_app = sys.argv[1:2] == ["--app"]
    DATA.mkdir(parents=True, exist_ok=True)
    if for_app:
        APP.write_text(sys.argv[2])
        if base := running():
            print(base)
            raise SystemExit
    # Keep the descriptor open until exit. Removing the lock file could give a second writer its own lock.
    writer = (DATA / "server.lock").open("a")
    for _ in range(20):   # a server that is just closing lets go in a moment, and one that is just starting can soon be shared
        try:
            fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if for_app and (base := running()):
                print(base)
                raise SystemExit
            time.sleep(0.25)
    else:
        raise SystemExit("MathLeet is already running for this data folder.")
    for port in [*range(8765, 8775), 0]:
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    mine = f"http://127.0.0.1:{server.server_address[1]}"
    URL.write_text(mine)
    if for_app:
        print(mine, flush=True)
        threading.Thread(target=stop_with_the_app, args=(server,), daemon=True).start()
    elif sys.argv[1:]:
        print(f"MathLeet is at {mine}. Press Control-C to stop.")
        threading.Timer(0.3, show, [mine, True]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    if for_app and URL.exists() and URL.read_text() == mine:
        URL.unlink()
else:
    raise SystemExit(__doc__)
