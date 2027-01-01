#!/usr/bin/env python3
"""Turn a quiz JSON file into a page: make_quiz.py QUIZ.json. Writes data/quizzes/<name>.html.

{"title", "items": [
  {"id", "kind": "find", "problem", "lines": [html, ...], "wrong": 2, "fix": html, "why": html}
      a worked solution with exactly one wrong step, numbered from 1; later lines follow from the wrong one
  {"id", "kind": "method", "problem", "choices": [html, ...], "right": 1, "why": html}
      which method fits? The user picks before solving
]}
  {"id", "kind": "choose", "ask": "Which row is false?", "problem", "choices", "right", "why"}
      any other question with one right choice
For find items the builder compares the solution sets of plain linear equations (optionally after "Solve").
For prose, nonlinear steps or other unsupported notation it asks the author to check the remaining lines by hand.
Always check the proposed fix and explanation by hand.
Text can hold LaTeX between dollar signs. Items can have "graph": ["x^2"] for a "Graph this" link after answering.
"""
import html
import json
import os
import re
import secrets
import sys
import urllib.parse
from pathlib import Path

import choice_key

import source_file

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "facet"))
import tex

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "algebra"))
import exact


def linear(text):
    """An affine equation, normalized up to a nonzero factor. None means ask the author."""
    text = text.strip()
    if text.startswith("$") and text.endswith("$"):
        text = text.strip("$")
    plain = re.sub(r"\\(?:frac|cdot|times)(?![a-zA-Z])", " ", text)
    if text.count("=") != 1 or not re.fullmatch(r"[0-9a-z.+*/(){}=\s-]+", plain) or re.search(r"[a-z]{2}", plain):
        return None
    world = exact.World({})
    left, right = text.split("=")
    try:
        p = (world.read(left) - world.read(right)).num
    except (ValueError, ArithmeticError):
        return None
    if world.guards or world.symbols or any(sum(e for _, e in term) > 1 for term in p):
        return None
    return {m: c / p[min(p)] for m, c in p.items()}


def check_find(item):
    before = linear(re.sub(r"^Solve\s+", "", item["problem"].strip(), flags=re.I).removesuffix("."))
    manual = False
    for n, text in enumerate(item["lines"], 1):
        after = linear(text)
        if before is None or after is None:
            if not manual:
                print(f"Item {item['id']}: check line {n} and the remaining lines by hand.", file=sys.stderr)
            manual = True
        elif (before == after and n == item["wrong"]) or (not manual and before != after and n != item["wrong"]):
            detail = "changes the solutions but isn't marked" if before != after else "keeps the same solutions"
            raise SystemExit(f"Item {item['id']}: line {n} {detail}.")
        before = after


if len(sys.argv) != 2:
    raise SystemExit(__doc__)
source = Path(sys.argv[1])
name = "quiz-" + source.stem
if not re.fullmatch(source_file.QUIZ_KEY, name):
    raise SystemExit("Use 1 to 75 letters (A–Z or a–z), digits, hyphens or underscores before .json.")
if source.stem.lower().startswith("plan-"):
    raise SystemExit("Lesson plans use this name. Choose a quiz name that does not start with plan-.")
text = source.read_text(encoding="utf-8")
quiz = json.loads(text)
items = quiz.get("items")
if not quiz.get("title") or not items:
    raise SystemExit("quiz needs a title and items")
for i in items:
    i["id"] = str(i["id"]) if type(i.get("id")) is int else i.get("id")   # an id is text everywhere else
    if not isinstance(i["id"], str) or not i["id"].strip():
        raise SystemExit("each item needs an id, such as \"sum-1\"")
if len({i["id"] for i in items}) != len(items):
    raise SystemExit("two items share an id")
for i in items:
    options, answer = (i["lines"], i["wrong"]) if i["kind"] == "find" else (i["choices"], i["right"])
    choice_key.check(options, answer, numbered_lines=i["kind"] == "find")
    if not i.get("why") or (i["kind"] == "find" and not i.get("fix")):
        raise SystemExit(f"item {i['id']} needs a valid answer and an explanation")
    if i["kind"] == "find":
        check_find(i)
    if i.get("ask"):
        i["ask"] = html.escape(i["ask"], quote=False)   # only the typeset math is markup
    if i.get("graph"):
        i["graph"] = "../../graph/graph.html#" + urllib.parse.urlencode([("f", f) for f in i["graph"]], quote_via=urllib.parse.quote)
fonts = ""
if "$" in json.dumps(items):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "facet"))
    quiz["items"], fonts = [tex.fill(i) for i in items], tex.styles()
quiz["name"] = name
page = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
page = tex.dress(page).replace("/*JARGON*/", (Path(__file__).resolve().parent.parent / "facet" / "jargon.js").read_text(encoding="utf-8")).replace("__NONCE__", secrets.token_urlsafe(16)).replace("/*KATEX*/", fonts).replace("__QUIZ__", json.dumps(quiz, ensure_ascii=False).replace("<", "\\u003c"))
out = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data") / "quizzes" / f"{source.stem}.html"
out.parent.mkdir(parents=True, exist_ok=True)
source_file.keep(source, text, out)
out.write_text(page, encoding="utf-8")
print(out)
