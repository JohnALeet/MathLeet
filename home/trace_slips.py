#!/usr/bin/env python3
"""Trace a slip back to the block that is missing (REQ-423 to REQ-426). A block is a topic of subjects/map.json.

  trace_slips.py blocks ID       the topics that logged mistake ID may rest on, nearest first, to choose from
  trace_slips.py unplaced        logged mistakes that nobody has placed yet
  trace_slips.py patterns        the blocks behind two or more slips

Only a block that was named with the slip counts (log/mistakes.py block). Nothing is guessed from its wording.
What they rebuilt is kept in data/repairs.json: {block: when, in milliseconds}."""
import html
import re
import sys
import time
from datetime import datetime

import subjects as s

MOST_ASKED = 200   # characters in a request to the coach


def log():
    return s.logged()


def home_of(e, about):
    """The topic of the problem a slip happened in, or None."""
    return next((i for i, sure in about(e["topic"]) if sure), None)


def path(start, block, all_):
    """The shortest way from a topic back to a block it rests on: [start, ..., block]. [] if it doesn't rest on it."""
    row, before = [start] if start else [], {start: None}
    while row:
        i = row.pop(0)
        if i == block:
            out = []
            while i:
                out.append(i)
                i = before[i]
            return out[::-1]
        for n in all_[i]["needs"]:
            if n not in before:
                before[n] = i
                row.append(n)
    return []


def day(at):
    d = datetime.fromtimestamp(at / 1000)
    return f"{d:%B} {d.day}"


def repairs():
    return rebuilt()[0]


def rebuilt():
    """(what repairs.json says, whether it could be read whole)."""
    return s.rescue("repairs", lambda v: {i: at for i, at in v.items() if s.moment(at)} if isinstance(v, dict) else {}, lambda text: {i: float(at) for i, at in re.findall(r'"([\w-]+)"\s*:\s*(\d+(?:\.\d+)?)(?=\s*[,}])', text)})


def patterns(all_=None, now=None):
    """The blocks behind two or more slips in different problems, at least one of them in another topic. The one that reaches into the most subjects is first.
    A slip from before a rebuild is settled, and doesn't count again."""
    now, entries = now or time.time() * 1000, log()
    if not any(e.get("block") for e in entries):
        return []
    all_ = all_ or s.topics()
    about, done = s.belongs(all_), repairs()
    recent = [(s.xp.stamp(e["time"]), e) for e in entries]
    recent = [(at, e) for at, e in recent if now - at <= s.SLIP_DAYS * s.DAY]
    found = {}
    for at, e in recent:
        if e.get("block") in all_ and at > done.get(e["block"], 0):
            found.setdefault(e["block"], []).append((at, e, home_of(e, about)))
    out = []
    for block, rows in found.items():
        latest = {}
        for at, e, home in sorted(rows, key=lambda r: r[0]):
            latest[s.xp.same(e["problem"])] = (at, e, home)   # the same problem twice is one sign, not two
        if len(latest) < 2 or all(home in (None, block) for _, _, home in latest.values()):   # a topic nobody knows is no other topic
            continue
        since = min(at for at, _, _ in latest.values())
        problems = {s.xp.same(e["problem"]) for at, e in recent if at >= since}
        out.append({"id": block, "n": len(latest), "of": len(problems), "slips": sorted(latest.values(), key=lambda r: -r[0]),
                    "reach": len({all_[home]["subject"] for _, _, home in latest.values() if home})})
    return sorted(out, key=lambda p: (-p["reach"], -p["n"], -p["slips"][0][0]))


def says(p, all_):
    whole = "both" if p["n"] == p["of"] == 2 else f"all {p['n']}" if p["n"] == p["of"] else f"{p['n']}"
    return f"{all_[p['id']]['title']}: behind {whole} of your last {p['of']} slips"


def since_repair(all_, now):
    """What happened after each rebuild, as it is. It doesn't say that the rebuild was the reason."""
    out, entries, found = [], log(), None
    for block, at in sorted(repairs().items(), key=lambda r: -r[1]):
        if block not in all_ or now - at > s.SLIP_DAYS * s.DAY:
            continue
        found = found or s.evidence(all_)
        right = {r["what"] for i, x in found.items() if i == block or block in s.behind(i, all_) for r in x["right"] if r["at"] > at and r["kind"] in ("paper", "answer") and r["sure"]}
        again = {s.xp.same(e["problem"]) for e in entries if e.get("block") == block and s.xp.stamp(e["time"]) > at}
        if not right and not again:
            text = "Nothing has used it since."
        else:
            text = f"Since then: {len(right)} right {'answer' if len(right) == 1 else 'answers'} that {'rests' if len(right) == 1 else 'rest'} on it, and {'no slip' if not again else '1 slip' if len(again) == 1 else f'{len(again)} slips'} traced to it."
        out.append({"id": block, "subject": all_[block]["subject"], "title": all_[block]["title"], "says": f"You asked for a rebuild on {day(at)}. {text}"})
    return out


def page(now=None):
    """What /subjects shows about slips."""
    now, all_ = now or time.time() * 1000, s.topics()
    out = []
    for p in patterns(all_, now):
        rows = []
        for at, e, home in p["slips"]:
            way = path(home, p["id"], all_)
            rows.append({"problem": html.escape(e["problem"]), "where": html.escape(e["where"]), "day": day(at), "in": all_[home]["title"] if home else "", "open": e["fixed"] is None,
                         "path": [{"id": i, "subject": all_[i]["subject"], "title": all_[i]["title"], "why": all_[up]["why"].get(i, "")} for up, i in zip(way, way[1:])]})
        t = all_[p["id"]]
        out.append({"id": p["id"], "subject": t["subject"], "in": t["in"], "title": t["title"], "says": says(p, all_), "slips": rows, "look": bool(t["check"])})
    return s.typeset({"trace": out, "repaired": since_repair(all_, now)})


def first():
    """For Today on the menu: the pattern to look at first, or None."""
    if not any(e.get("block") for e in log()):
        return None
    all_ = s.topics()
    return next(({"title": says(p, all_), "url": f"/subjects#trace/{p['id']}"} for p in patterns(all_)), None)


def rebuild(value, ask, now=None, back=None):
    """They want to rebuild a block: ask the coach for one small step, and keep when. False if it can't be right.
    back: the mistake to return to, if it's still open. Without it, the newest open one of the pattern."""
    v, all_ = value if isinstance(value, dict) else {}, s.topics()
    block, came = v.get("block"), v.get("from")
    if not (isinstance(block, str) and block in all_ and (came is None or isinstance(came, str) and came in all_)):
        return False
    text = f"Rebuild one block: {all_[block]['title']} ({all_[block]['in']})"
    if back is None:
        slips = [e for _, e, _ in next((p["slips"] for p in patterns(all_, now) if p["id"] == (came or block)), [])]
    else:
        slips = [e for e in log() if e["id"] == back]
    waiting = next((e for e in slips if e["fixed"] is None), None)
    if waiting:
        text += f". Then back to your problem (mistake {waiting['id']})"
    if not ask(text[:MOST_ASKED]):
        return False
    with s.locked("repairs"):
        done, sound = rebuilt()
        s.write("repairs", {**done, **{i: now or time.time() * 1000 for i in (block, came or block)}}, sound)   # the slips that led here are settled by it, also when the walk went further back
    return True


def main(a):
    all_ = s.topics()
    if a[:1] == ["patterns"]:
        found = patterns(all_)
        print("\n".join(f"{p['id']}  {says(p, all_)}" for p in found) or "no block is behind two slips")
    elif a[:1] == ["unplaced"]:
        print("\n".join(f"{e['id']}  {e['topic']}  {e['problem']}  ({e['where']}: {e['detail']})" for e in log() if "block" not in e) or "every slip has been looked at")
    elif a[:1] == ["blocks"] and len(a) == 2:
        e = next((e for e in log() if str(e["id"]) == a[1]), None) or sys.exit(f"no mistake with id {a[1]}")
        home = home_of(e, s.belongs(all_))
        if home:
            print("\n".join(f"{i}  {all_[i]['title']}" for i in [home, *s.behind(home, all_)]))
        else:
            print(f"“{e['topic']}” is no topic of the map. Any of these:\n" + "\n".join(f"{i}  {t['title']} ({t['in']})" for i, t in all_.items()))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
