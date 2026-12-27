#!/usr/bin/env python3
"""What came of asking for help with getting started. app/tap.py writes it, and My week shows the counts. No photo, no speech, no XP.

One row for each time the student was stuck on a problem, in data/stuck.json:
  {"at", "what": the problem, "when": "blank" | "restated" | "started", "questions": 1 to 3, "first": the first move was shown,
   "held": the lines that held already, "next": "moved" | "same" | "unclear" or null, "nextAt"}
"next" is about the next tap on the same problem. Without one after a day it counts as no tap, which says nothing about how it went.
"""
import fcntl
import json
import os
import re
import shutil
import time
from pathlib import Path

import xp

DATA = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data")
MOST, DAY = 3, 24 * 3600


def rows(backup=False):
    path = DATA / "stuck.json"
    raw = xp.read(path, None)
    valid = [r for r in raw if isinstance(r, dict) and isinstance(r.get("at"), (int, float))
             and isinstance(r.get("what"), str) and type(r.get("questions")) is int
             and isinstance(r.get("first"), bool) and isinstance(r.get("held"), list)
             and all(isinstance(line, str) for line in r["held"])
             and (r.get("nextAt") is None or isinstance(r["nextAt"], (float, int)))
             and "next" in r and r["next"] in (None, "same", "unclear", "moved")] if isinstance(raw, list) else []
    if backup and raw != valid and path.exists():
        shutil.copyfile(path, DATA / f"stuck-{time.time_ns()}.bak")
    return valid


def key(problem):
    # Ignore braces on a single exponent or subscript, not parentheses or signs.
    return re.sub(r"([_^])\{([a-zA-Z0-9])\}", r"\1\2", xp.same(problem))


def change(edit):
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "stuck.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        kept = rows(backup=True)
        result = edit(kept)
        temp = DATA / "stuck.tmp"
        temp.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(DATA / "stuck.json")
        return result


def pending(kept, problem, at=None):
    what, now = key(problem), time.time() if at is None else at
    return next((r for r in reversed(kept) if key(r["what"]) == what and 0 <= now - r["at"] < DAY
                 and (not r["next"] or at is not None and (r.get("nextAt") or 0) > at)), None)


def record(problem, when, lines, previous, first=False):
    """Keep a shown question or move. The live receipt can restore a lost row."""
    def edit(kept):
        start = previous.get("at")
        row = (next((r for r in reversed(kept) if r["at"] == start and key(r["what"]) == key(problem)), None)
               if start is not None else pending(kept, problem))
        if not row:
            row = {"at": start or time.time(), "what": key(problem), "when": when, "questions": previous.get("n", 0),
                   "first": False, "held": held(lines), "next": None, "nextAt": None}
            kept.append(row)
        if first:
            row["first"] = True
        elif row["questions"] >= MOST or row["first"]:
            return None
        else:
            row["questions"] += 1
        return row
    return change(edit)


def held(lines):
    return [key(x["math"]) for x in lines if x["status"] == "holds"]


def tapped(problem, lines, at):
    """The next check of that problem is done: is there a line that holds and wasn't there before?"""
    def edit(kept):
        row = pending(kept, problem, at)
        if row:
            new = set(held(lines)) - {key(x) for x in row["held"]}
            row.update(next="moved" if new else "unclear" if any(x["status"] == "unclear" for x in lines) else "same", nextAt=at)
    if pending(rows(), problem, at):
        change(edit)


def counts(days=7):
    now = time.time()
    mine = [r for r in rows() if now - r["at"] < days * DAY]
    out = {"times": len(mine), "moved": 0, "movedAfterFirst": 0, "same": 0, "unclear": 0, "noTap": 0, "waiting": 0}
    for r in mine:
        name = r["next"] or ("noTap" if now - r["at"] >= DAY else "waiting")
        out["movedAfterFirst" if name == "moved" and r["first"] else name] += 1
    return out
