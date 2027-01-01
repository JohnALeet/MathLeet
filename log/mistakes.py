#!/usr/bin/env python3
"""Mistake log for MathLeet. One JSON object per line in data/mistakes.jsonl.

  mistakes.py add --topic T --type TYPE --problem P --where W --detail D [--mode check|continuous] [--sure yes|no] [--block TOPIC|none]
  mistakes.py block ID TOPIC    the topic of subjects/map.json that the slip really belongs to, or none if that can't be told. home/trace_slips.py blocks ID lists them
  mistakes.py quiz ID JSON      the question that brings this mistake back in the weekly quiz: {kind: "choose", ask, problem, choices, right, why}, with new numbers
  mistakes.py open              the ones not corrected yet, one short line each
  mistakes.py fixed ID          mark a mistake as corrected
  mistakes.py remove ID         delete an entry that wasn't really a mistake
  mistakes.py list [--days N]   entries as JSON lines, oldest first
  mistakes.py summary [--days N]

A line that can't be read is left out, and every save keeps it as it is.
"""
import argparse
import fcntl
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

LOG = Path(os.environ.get("MATHLEET_LOG") or Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data") / "mistakes.jsonl")

# A fixed list, so the same kind of mistake is always counted together.
TYPES = {
    "sign": "lost or flipped a sign",
    "arithmetic": "calculated a number wrong",
    "algebra": "invalid manipulation (distributing, cancelling, exponents)",
    "concept": "wrong rule, theorem or definition",
    "setup": "translated the problem into math wrongly",
    "logic": "gap or invalid step in a proof or argument",
    "notation": "notation that changes or obscures the meaning",
    "copying": "miscopied the problem or an earlier line",
    "incomplete": "missing case, solution, constant or condition",
    "other": "none of the above",
}


def parse(line):
    """The entry in a line, or None if it can't be read. home/subjects.py reads the log with this, too."""
    try:
        e = json.loads(line.decode("utf-8"))
        datetime.fromisoformat(e["time"]).astimezone().timestamp()
        text = all(isinstance(e[k], str) for k in ("topic", "type")) and all(isinstance(e.get(k, ""), str) for k in ("problem", "where", "detail"))
        if type(e["id"]) is int and "fixed" in e and text and isinstance(e.get("block"), (str, type(None))):
            return e
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError, RecursionError):
        pass


def rows():
    """The log in order: entries, and the bytes of each line that can't be read."""
    lines = [line for line in LOG.read_bytes().split(b"\n") if line.strip()] if LOG.exists() else []
    found = [parse(line) or line for line in lines]
    if damaged := sum(isinstance(r, bytes) for r in found):
        print(f"{damaged} saved {'line' if damaged == 1 else 'lines'} in {LOG.name} can't be read, and stay as they are", file=sys.stderr)
    return found


def readable(found):
    return [r for r in found if isinstance(r, dict)]


def load():
    return readable(rows())


def save(found):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    temp = LOG.with_suffix(".tmp")
    temp.write_bytes(b"".join((r if isinstance(r, bytes) else json.dumps(r, ensure_ascii=False).encode("utf-8")) + b"\n" for r in found))
    temp.replace(LOG)


def last():
    """The highest number that was ever removed. What was kept about it elsewhere must not become about another mistake."""
    file = LOG.with_suffix(".last")
    return max(map(int, re.findall(rb"\d{1,9}", file.read_bytes())), default=0) if file.exists() else 0


def topic_id(text):
    """A topic of the map, or None when the slip belongs to none."""
    if text == "none":
        return None
    known = {t["id"] for s in json.loads((Path(__file__).resolve().parent.parent / "subjects" / "map.json").read_text(encoding="utf-8"))["subjects"] for t in s["topics"]}
    return text if text in known else sys.exit(f"{text} is no topic of the map. home/trace_slips.py blocks ID lists them, and none is fine")


def recent(entries, days):
    if days is None:
        return entries
    cutoff = datetime.now().astimezone() - timedelta(days=days)
    return [e for e in entries if datetime.fromisoformat(e["time"]).astimezone() >= cutoff]


def add(a):
    found = rows()
    entries, damaged = readable(found), [r for r in found if isinstance(r, bytes)]
    key = (a.problem, a.type, a.where)
    for e in entries:
        # Continuous mode sees the same uncorrected line many times: log it once.
        if e["fixed"] is None and (e.get("problem"), e["type"], e.get("where")) == key:
            print(f"already logged as {e['id']}")
            return
    lost = [int(n) for r in damaged for n in re.findall(rb'"id": ?(\d{1,9})\b', r)]   # a damaged line keeps its number
    entry = {
        "id": max([e["id"] for e in entries] + lost + [last()]) + 1,
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "topic": a.topic.strip().lower(),
        "type": a.type,
        "problem": a.problem,
        "where": a.where,
        "detail": a.detail,
        "mode": a.mode,
        "sure": {"yes": True, "no": False, None: None}[a.sure],
        "fixed": None,
    }
    if a.block:
        entry["block"] = topic_id(a.block)
    save(found + [entry])
    print(f"logged {entry['id']}")


def fixed(a):
    found = rows()
    for e in readable(found):
        if e["id"] == a.id:
            e["fixed"] = e["fixed"] or datetime.now().astimezone().isoformat(timespec="seconds")
            save(found)
            print(f"marked {a.id} fixed")
            return
    sys.exit(f"no mistake with id {a.id}")


def block(a):
    found, topic = rows(), topic_id(a.topic)
    for e in readable(found):
        if e["id"] == a.id:
            e["block"] = topic
            save(found)
            print(f"{a.id} belongs to {topic}" if topic else f"{a.id} belongs to no block")
            return
    sys.exit(f"no mistake with id {a.id}")


def quiz(a):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "quiz"))
    import choice_key
    question, found = json.loads(a.json), rows()
    if question.get("kind") != "choose" or not all(question.get(k) for k in ("ask", "problem", "choices", "right", "why")):
        sys.exit("a question needs kind choose, ask, problem, choices, right (counted from 1) and why")
    choice_key.check(question["choices"], question["right"])
    for e in readable(found):
        if e["id"] == a.id:
            e["quiz"] = question
            save(found)
            print(f"question saved for {a.id}")
            return
    sys.exit(f"no mistake with id {a.id}")


def remove(a):
    found = rows()
    kept = [r for r in found if isinstance(r, bytes) or r["id"] != a.id]
    if len(kept) == len(found):
        sys.exit(f"no mistake with id {a.id}")
    if a.id > last():
        temp = LOG.with_suffix(".last.tmp")
        temp.write_text(f"{a.id}\n")
        temp.replace(LOG.with_suffix(".last"))
    save(kept)
    print(f"removed {a.id}")


def list_(a):
    for e in recent(load(), a.days):
        print(json.dumps(e, ensure_ascii=False))


def open_(a):
    left = [e for e in load() if e["fixed"] is None]
    print("\n".join(f"{e['id']}  {e.get('problem', '')}  ({e.get('where', '')})" for e in left) or "nothing open")


def summary(a):
    entries = recent(load(), a.days)
    period = f"last {a.days} days" if a.days is not None else "all time"
    print(f"{len(entries)} mistakes ({period}), {sum(e['fixed'] is not None for e in entries)} fixed")
    sure = sum(e.get("sure") is True for e in entries)
    if sure:
        print(f"{sure} made while feeling sure: review these first")
    for field in ("type", "topic"):
        if entries:
            print(f"by {field}: " + ", ".join(f"{k} {n}" for k, n in Counter(e[field] for e in entries).most_common()))


def main():
    parser = argparse.ArgumentParser(description="MathLeet mistake log")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("add", epilog="types: " + "; ".join(f"{k} = {v}" for k, v in TYPES.items()))
    for name in ("topic", "problem", "where", "detail"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--type", required=True, choices=TYPES)
    p.add_argument("--mode", default="check", choices=["check", "continuous"])
    p.add_argument("--sure", choices=["yes", "no"], help="was the user sure of the answer before it was checked?")
    p.add_argument("--block", help="the topic the slip really belongs to, or none")
    p.set_defaults(run=add)
    for name, run in (("fixed", fixed), ("remove", remove)):
        p = commands.add_parser(name)
        p.add_argument("id", type=int)
        p.set_defaults(run=run)
    commands.add_parser("open").set_defaults(run=open_)
    p = commands.add_parser("block")
    p.add_argument("id", type=int)
    p.add_argument("topic")
    p.set_defaults(run=block)
    p = commands.add_parser("quiz")
    p.add_argument("id", type=int)
    p.add_argument("json")
    p.set_defaults(run=quiz)
    for name, run in (("list", list_), ("summary", summary)):
        p = commands.add_parser(name)
        p.add_argument("--days", type=int)
        p.set_defaults(run=run)
    args = parser.parse_args()
    if args.run in (add, block, fixed, quiz, remove):
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            args.run(args)
    else:
        args.run(args)


if __name__ == "__main__":
    main()
