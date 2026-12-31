#!/usr/bin/env python3
"""Turn a study plan into a page: make_plan.py data/plans/NAME.json. Writes data/plans/NAME.html.

A broad topic gets an overview: the lay of the land, in the order to learn it.
  {"kind": "overview", "topic", "big": the whole subject in two or three sentences,
   "parts": [{"title", "skill", "what", "why", "ask": the narrow topic to send when they choose it,
              "check": one question that shows whether they know this part already}]}      3 to 9 parts, in learning order

A narrow topic gets directed steps:
  {"kind": "steps", "topic", "skill", "goal": what they will be able to do,
   "needs": [{"title", "why"}],                         what to know first, if anything
   "steps": [{"title", "idea", "example": [line, ...], "check": [question, ...]}],   2 to 8 steps, one idea each
   "paper": [problem, ...],                             at least 3 to write out by hand, no answers
   "final": [question, ...]}                            at least 3, mixed, one of them "kind": "method"

A question is {"kind": "choose", "ask", "problem", "choices", "right": counted from 1, "why"}, or kind "method" without "ask": which method fits?
A section of Algebra Reps has its own format: {"kind": "section", ...}, see algebra/section.py. Its file is called algebra-CHAPTER-SECTION.json.
The mixed set at the end of a chapter is {"kind": "mixed", ...}, in algebra-mixed-CHAPTER.json: see check_mixed there.

"skill" is the type of problem in a few plain words, the same words as in data/solved.json. Text can hold LaTeX between dollar signs.
"""
import json
import os
import re
import secrets
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "facet"), str(HERE.parent / "home"), str(HERE.parent / "algebra")]
import rewrites  # noqa: E402
import section  # noqa: E402
import tex  # noqa: E402
import xp  # noqa: E402


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def check(plan):
    kind = plan.get("kind")
    need(kind in ("overview", "steps", "section", "mixed") and plan.get("topic"), "a plan needs a topic, and kind overview, steps or section")
    if kind == "section":
        section.check(plan)
        if "lean" in plan:
            from make_facet import prepare_lean
            part = plan["lean"]
            prepare_lean({"lean": part, "symbols": []})
            for line in part["lines"]:
                line["means"] = escape(line["means"])
            part["blank"]["hint"] = escape(part["blank"]["hint"])
    elif kind == "mixed":
        section.check_mixed(plan)
    elif kind == "overview":
        need(plan.get("big") and 3 <= len(plan.get("parts", [])) <= 9, "an overview needs big, and 3 to 9 parts")
        for p in plan["parts"]:
            need(all(p.get(k) for k in ("title", "skill", "what", "why", "ask", "check")), f"part {p.get('title')} needs title, skill, what, why, ask and check")
    else:
        need(plan.get("skill") and plan.get("goal") and 2 <= len(plan.get("steps", [])) <= 8, "directed steps need a skill, a goal, and 2 to 8 steps")
        for s in plan["steps"]:
            need(all(s.get(k) for k in ("title", "idea", "example", "check")), f"step {s.get('title')} needs title, idea, example and check")
        need(len(plan.get("paper", [])) >= 3, "give at least 3 problems to do on paper")
        need(len(plan.get("final", [])) >= 3 and any(q.get("kind") == "method" for q in plan["final"]), "the final check needs at least 3 questions, one of them a method question")
    for q in xp.plan_items(plan):
        need(q.get("kind") in ("choose", "method") and q.get("problem") and q.get("why") and len(q.get("choices", [])) >= 2, f"question {q['id']} needs kind, problem, choices and why")
        need(type(q.get("right")) is int and 1 <= q["right"] <= len(q["choices"]) and len(set(q["choices"])) == len(q["choices"]), f"question {q['id']} needs one right choice, and no two alike")
        need(q["kind"] == "method" or q.get("ask"), f"question {q['id']} needs ask")


if __name__ == "__main__":
    need(len(sys.argv) == 2, __doc__)
    source = Path(sys.argv[1])
    need(re.fullmatch(r"[a-z0-9-]{1,60}", source.stem), "name the file in small letters, digits and dashes")
    plan = json.loads(source.read_text(encoding="utf-8"))
    out = Path(os.environ.get("MATHLEET_DATA") or HERE.parent / "data") / "plans" / f"{source.stem}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(plan, ensure_ascii=False, indent=1)
    check(plan)
    if plan["kind"] == "section":
        need(source.stem == section.book()[plan["section"]]["name"], f"name this file {section.book()[plan['section']]['name']}.json")
        kinds = plan["rewrites"]
        plan = section.page(plan)
    if plan["kind"] == "mixed":
        need(source.stem == f"algebra-mixed-{plan['chapter']}", f"name this file algebra-mixed-{plan['chapter']}.json")
        titles = section.book()
        plan["items"] = [{**{k: x[k] for k in ("section", "skill", "problem", "method", "solve")}, "title": titles[x["section"]]["title"]} for x in plan["items"]]
    xp.plan_items(plan)   # gives every question its id
    fonts = tex.styles() if "$" in json.dumps(plan) else ""
    page = {**tex.fill({k: v for k, v in plan.items() if k not in ("topic", "skill", "section", "chapter")}), **{k: plan[k] for k in ("section", "chapter") if k in plan}, "topic": plan["topic"], "skill": plan.get("skill"), "name": "quiz-plan-" + source.stem}
    if plan["kind"] == "section" and kinds:   # already typeset, with a number on every pair
        page["rewrites"] = {"kinds": kinds, "items": rewrites.typeset(rewrites.batch(kinds, 8, seed=plan["section"]))}
    if plan["kind"] == "overview":   # these are sent back as plain text
        for shown, p in zip(page["parts"], plan["parts"]):
            shown.update(skill=p["skill"], ask=p["ask"])
    for shown, n in zip(page.get("needs") or [], plan.get("needs") or []):   # so is this: read off the page, "$n$" would arrive as "nnn"
        shown["ask"] = re.sub(r"<[^>]+>", "", n["title"]).replace("$", "")
    html = (HERE / "template.html").read_text(encoding="utf-8").replace("/*JARGON*/", (HERE.parent / "facet" / "jargon.js").read_text(encoding="utf-8"))
    # Keep complex drawing code out of all other lessons.
    if (page.get("graph") or {}).get("plane") != "complex":
        html = re.sub(r"/\*COMPLEX\*/.*?/\*END_COMPLEX\*/", "", html, flags=re.S)
    extra = page.get("kind") == "section" and page.get("lean")
    for marker, file in (("/*LEAN_STYLE*/", "lean.css"), ("/*LEAN_READING*/", "lean.js")):
        html = html.replace(marker, (HERE / file).read_text(encoding="utf-8") if extra else "")
    html = tex.dress(html).replace("__NONCE__", secrets.token_urlsafe(16)).replace("/*KATEX*/", fonts).replace("/*REWRITES*/", (HERE.parent / "algebra" / "rewrites.js").read_text(encoding="utf-8") if page.get("rewrites") else "").replace("__PLAN__", json.dumps(page, ensure_ascii=False).replace("<", "\\u003c"))
    if source.resolve() != out.with_suffix(".json").resolve():   # a lesson that comes with the program: its questions count from data/plans too
        out.with_suffix(".json").write_text(raw, encoding="utf-8")
    out.write_text(html, encoding="utf-8")
    print(out)
