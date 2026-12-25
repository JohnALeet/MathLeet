"""One section of Algebra Reps: checks a lesson before plan/make_plan.py turns it into a page. algebra/book.json lists the sections.

  {"kind": "section", "section": "1.1", "topic", "skill", "goal": what they will be able to do,
   "useful": {"why", "when": how to tell it is the tool to reach for, "where": [[field, a concrete case], ...] at least 3, "without": what you'd be stuck on},
   "idea": the main line with its pieces marked \\\\p{id}{...}, "inwords": the same as a sentence,
   "pieces": [{"id", "tex", "name", "means"}],
   "ladder": [{"to", "from": [ids], "how"}],             if you have these pieces, do this, and you get that one. "back": the same, the other way round
   "links": [{"to": "1.2", "why"}],                      other sections, and how this one is related to them
   "examples": [{"title", "problem": text, "answers": [{"x": "4"}, ...] all of them, or [] for an expression (and with "none": true for an equation that nothing solves),
                 "steps": [{"do", "kind", "before", "after", "legal", "op", "then", "also"}], "end": one sentence}],     at least 3
   "starts": [{"problem": text, "lines": [the problem written as math, the first move, the next, ..., the end], "move": what the first move is and why, "answers"}],   at least 6
   "rewrites": [kinds from algebra/rewrites.py that belong here],   at least 3 if there are any (rewrites.py --list), otherwise []
   "paper": [{"problem": text, "level": easy | medium | exam | contest, "hints": [two, mildest first], "answer": text, "check": the problem as one line, "answers"}],
             a problem without an unknown has "check": [the problem, its answer], two lines that say the same, and no "answers"
               at least 6
   "final": [question, ...]}                             as in make_plan.py: at least 4, one of them "kind": "method"

before, after, lines, idea and check are LaTeX without dollar signs. Other text puts math between dollar signs.
In a step, \\\\x{...} marks the piece that changes, in both lines. It keeps its color from one line to the next. Kinds: those in facet/moves.py, or
"both sides": the same thing is done to both sides, and op says what in LaTeX ("- 7"); only the new line has boxes.
Every step starts from exactly the line the step before ended on, so nothing changes silently. Every line is worked out with numbers (lines.py).
Two equations that hold together are written with \\\\ between them, and the page puts them under each other. Keep both in every line. "also" says what else changed, when it is more than the box.
"gains": true on a step (or "gains": [2] on a start, counting lines) for a move that can add solutions, such as squaring: a later step must sort them out.
"functions": {"f(x)": "2x+3"} and "given": "x > 0" on an example, a start or a paper problem (see lines.py). The problem must show each rule as the student needs it, $f(x) = 2x+3$, except an inverse. The page adds what is given by itself, so it has to name a letter: never a fact about numbers such as 3 > 0. A paper problem that nothing solves has "none": true.
"unchecked": why, on a step, a start or a paper problem that numbers can't check: then work it out twice by hand.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "facet")]
import lines  # noqa: E402
import moves  # noqa: E402
import rewrites  # noqa: E402

LEVELS = ("easy", "medium", "exam", "contest")
BOTH = ["Both sides", "the same thing is done to each side, so they stay equal"]


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def book():
    """{"1.1": {"title", "chapter", "name"}}, in order."""
    chapters = json.loads((HERE / "book.json").read_text(encoding="utf-8"))["chapters"]
    return {f"{c['n']}.{i}": {"title": t, "chapter": c["title"], "name": f"algebra-{c['n']}-{i}"} for c in chapters for i, t in enumerate(c["sections"], 1)}


def one_row(tex, where):
    """The page puts each equation of a system on its own row, so a box can't reach over two of them."""
    for m in re.finditer(r"\\x\{", tex):
        depth, at = 1, m.end()
        while depth and at < len(tex):
            need(tex[at:at + 2] != "\\\\", f"{where}: a box reaches over two rows. Give each row its own box:\n  {tex}")
            depth += {"{": 1, "}": -1}.get(tex[at], 0)
            at += 1


def tight(tex):
    return re.sub(r"\s", "", lines.bare(tex))


def world(item):
    return {k: item[k] for k in ("functions", "given") if item.get(k)}


def shown(item, where):
    need(not item.get("given") or lines.letters(item["given"]), f"{where}: given has no letter in it, so it tells the student nothing: {item.get('given')}")
    """A function's rule has to stand in the problem. An inverse is usually what they look for, so it needn't."""
    for name, rule in item.get("functions", {}).items():
        need("^" in name or tight(f"{name}={rule}") in tight(item["problem"]), f"{where}: the problem doesn't say that {name} = {rule}")
        if "^" in name:
            domain = ", ".join(filter(None, [item.get("given"), f"{name}={name}"]))
            honest(f"{name[0]}({name})", name[-2], [], False, f"{where}, the rule for {name}", {**item, "given": domain})


def honest(before, after, answers, gains, where, item={}, original=None):
    try:
        wrong = lines.same(before, after, answers, only=gains, none=item.get("none", False), **world(item))
        if wrong and original is not None and not gains:
            # A later check may discard candidates, but no original solution.
            wrong = lines.same(after, before, answers, only=True, none=item.get("none", False), **world(item)) or lines.same(original, after, answers, only=True, none=item.get("none", False), **world(item))
    except lines.Unreadable as e:
        raise SystemExit(f"{where}: {e}\nWrite it so it can be checked, or say why it can't be: \"unchecked\"")
    need(not wrong, f"{where} doesn't hold: {wrong}\n  {before}\n  {after}")


def solved(line, answers, where, item={}):
    try:
        prompt = item.get("problem", "").lower()
        real_only = bool(re.search(r"\breal\b", prompt) and not re.search(r"\b(nonreal|complex|imaginary)\b", prompt))
        wrong = lines.answered(line, answers, real_only=real_only, **world(item))
    except lines.Unreadable as e:
        raise SystemExit(f"{where}: {e}\nWrite it so it can be checked, or say why it can't be: \"unchecked\"")
    need(not wrong, f"{where}: {wrong}")


def check_step(s, answers, where, item={}):
    need(all(s.get(k) for k in ("do", "kind", "before", "after", "legal")), f"{where} needs do, kind, before, after and legal")
    for line in (s["before"], s["after"]):
        one_row(line, where)
    old, new = moves.boxes(s["before"]), moves.boxes(s["after"])
    if s["kind"] == "both sides":
        need(s.get("op") and new[1], f"{where}: say what is done to both sides (op), and box it in the new line")
        s["verb"], s["about"] = BOTH
    elif s["kind"] == "cancel" and old[1] and not new[1]:   # the piece is gone, and nothing takes its place
        need(tight(old[0].replace("□", "")) == tight(new[0]) or s.get("also"), f"{where}: something outside the box changed too")
        s["verb"], s["about"] = moves.KINDS["cancel"]
    else:
        moves.swap(s, where)
        s["pairs"] = [list(p) for p in moves.pieces(s)]
    if not s.get("unchecked"):
        honest(s["before"], s["after"], answers, s.get("gains", False), where, item)


def check(p):
    sections = book()
    need(p.get("section") in sections, f"there is no section {p.get('section')} in book.json")
    here = sections[p["section"]]
    need(all(p.get(k) for k in ("topic", "skill", "goal", "idea", "inwords")), "a section needs topic, skill, goal, idea and inwords")
    u = p.get("useful", {})
    need(all(u.get(k) for k in ("why", "when", "without")) and len(u.get("where", [])) >= 3 and all(len(w) == 2 for w in u["where"]), "useful needs why, when, without, and at least 3 cases")
    ids = [x["id"] for x in p.get("pieces", [])]
    need(len(ids) >= 2 and len(ids) == len(set(ids)) and all(x.get("tex") and x.get("name") and x.get("means") for x in p["pieces"]), "give at least 2 pieces, each with its own id, tex, name and means")
    need(set(re.findall(r"\\p\{([\w:-]+)\}", json.dumps(p).replace("\\\\", "\\"))) <= set(ids), "a \\p{...} names a piece that isn't in pieces")
    need(len(p.get("ladder", [])) >= 2, "the ladder needs at least 2 rungs")
    for r in [*p["ladder"], *p.get("back", [])]:
        need(r.get("to") in ids and r.get("from") and set(r["from"]) <= set(ids) and r.get("how"), f"a rung needs to, from and how, with pieces that exist: {r}")
    need(len(p.get("links", [])) >= 2, "link at least 2 other sections")
    for link in p["links"]:
        need(link.get("to") in sections and link["to"] != p["section"] and link.get("why"), f"a link needs another section and why: {link}")
        link.update(title=sections[link["to"]]["title"], earlier=list(sections).index(link["to"]) < list(sections).index(p["section"]))
    need(len(p.get("examples", [])) >= 3, "give at least 3 worked examples")
    for n, e in enumerate(p["examples"], 1):
        where = f"example {n}"
        need(e.get("title") and e.get("problem") and e.get("end") and len(e.get("steps", [])) >= 2 and "answers" in e, f"{where} needs title, problem, answers, end, and at least 2 steps")
        shown(e, where)
        for i, s in enumerate(e["steps"], 1):
            check_step(s, e["answers"], f"{where}, step {i}", e)
            if i > 1:
                last = e["steps"][i - 2]["after"]
                need(tight(last) == tight(s["before"]), f"{where}, step {i} doesn't start where step {i - 1} ended, so something changes silently:\n  {last}\n  {s['before']}")
        first = e["steps"][0]["before"]
        plain = lines.is_statement(first) and not lines.letters(first) and lines.truth(first, {})   # a true line about numbers, such as 6^3 = 216
        need(e["answers"] or not lines.is_statement(first) or plain or e.get("none") or e["steps"][0].get("unchecked"), f"{where}: give every answer, or \"none\": true")
        if (e["answers"] or e.get("none")) and not e["steps"][0].get("unchecked"):
            solved(first, e["answers"], where, e)
    need(len(p.get("starts", [])) >= 6, "give at least 6 problems for the starting reps")
    for n, s in enumerate(p["starts"], 1):
        need(s.get("problem") and s.get("move") and len(s.get("lines", [])) >= 3, f"start {n} needs problem, move, and at least 3 lines")
        shown(s, f"start {n}")
        for line in s["lines"]:
            one_row(line, f"start {n}")
        original = None
        for i, (a, b) in enumerate(zip(s["lines"], s["lines"][1:]), 2):
            if not s.get("unchecked"):
                honest(a, b, s.get("answers", []), i in s.get("gains", []), f"start {n}, line {i}", s, original)
                if i in s.get("gains", []):
                    original = s["lines"][0]
        if original is not None:
            last = s["lines"][-1]
            candidates = list(s.get("answers", []))
            for group in lines.statements(last):
                for statement in group:
                    sides, signs = lines.split(statement)
                    if signs == ["="]:
                        for name, expr in (sides, sides[::-1]):
                            if re.fullmatch(r"[A-Za-z]", name.strip()) and not set(lines.letters(expr)) - {"i", "e"}:
                                candidates.extend({name.strip(): v} for v in {expr.replace(r"\pm", "+"), expr.replace(r"\pm", "-")})
            honest(original, last, candidates, False, f"start {n}, last line", s)
    need(isinstance(p.get("rewrites"), list) and set(p["rewrites"]) <= set(rewrites.KINDS) and len(p["rewrites"]) != 1, f"rewrites names kinds from rewrites.py: {p.get('rewrites')}")
    need(len(p.get("paper", [])) >= 6 and p["paper"][0].get("level") == "easy", "give at least 6 problems for paper, the first one easy")
    for n, x in enumerate(p["paper"], 1):
        need(x.get("problem") and x.get("answer") and x.get("level") in LEVELS and len(x.get("hints", [])) == 2, f"paper problem {n} needs problem, level, two hints and answer")
        same = isinstance(x.get("check"), list) and len(x["check"]) == 2
        need(x.get("unchecked") or same or x.get("check") and (x.get("answers") or x.get("none")), f"paper problem {n} needs check and answers (or \"none\": true), or why it is unchecked")
        shown(x, f"paper problem {n}")
        if same:
            honest(*x["check"], [], False, f"paper problem {n}", x)
        elif not x.get("unchecked"):
            solved(x["check"], x.get("answers", []), f"paper problem {n}", x)
    need(len(p.get("final", [])) >= 4 and any(q.get("kind") == "method" for q in p["final"]), "the final check needs at least 4 questions, one of them a method question")
    p.update(chapter=here["chapter"])


def check_mixed(p):
    """The mixed set at the end of a chapter: {"kind": "mixed", "chapter": 1, "topic", "items": [{"section": "1.1", "skill": the same words as that lesson, "problem": text, "check", "answers": as for paper,
    "method": {"choices": the same ways to go for every problem, "right", "why"}, "solve": {"ask", "choices": ["$x = 3$", ...], "right", "why"}}]}. The page shuffles them."""
    sections, items = book(), p.get("items", [])
    need(len(items) >= 6 and len({x.get("section") for x in items}) >= 2, "a mixed set needs at least 6 problems, from 2 or more sections")
    for n, x in enumerate(items, 1):
        where = f"problem {n}"
        need(x.get("section") in sections and x["section"].split(".")[0] == str(p.get("chapter")), f"{where}: section {x.get('section')} isn't in this chapter")
        ours = HERE / "sections" / f"{sections[x['section']]['name']}.json"
        need(ours.is_file() and x.get("skill") == json.loads(ours.read_text(encoding="utf-8"))["skill"], f"{where}: use the same words for the skill as lesson {x['section']}")
        need(x.get("problem") and x.get("check") and x.get("answers") and x.get("method") and x.get("solve"), f"{where} needs problem, check, answers, method and solve")
        solved(x["check"], x["answers"], where)
        for k, c in enumerate(x["solve"].get("choices", []), 1):   # the right choice holds for the answers, and no other does
            holds = not lines.answered(x["check"], [dict(part.split("=") for part in c.replace("$", "").replace(" ", "").split(","))])
            need(holds == (k == x["solve"].get("right")), f"{where}: choice {k} {'solves it too' if holds else 'does not solve it'}")
    need(all(x["method"]["choices"] == items[0]["method"]["choices"] for x in items) and len({x["method"]["right"] for x in items}) >= 3, "every problem offers the same ways to go, and at least 3 of them are right somewhere")


def page(p):
    """The section with every line of math between dollar signs, ready to typeset. What only the checker needs stays behind."""
    def big(t):   # equations that hold together stand under each other, joined by a brace
        t = re.sub(r"\\text\{\s*or\s*\}", lambda m: rf"\allowbreak\htmlData{{or=1}}{{{m[0]}}}\allowbreak ", t)   # a phone puts "or" on a line of its own
        rows = [rf"\displaystyle {r.strip()}" for r in re.split(r"\\\\", t)]
        return f"$${t}$$" if len(rows) == 1 else r"$$\left\{\begin{array}{l}" + (r"\\[22pt]" if "frac" in t else r"\\[7pt]").join(rows) + r"\end{array}\right.$$"

    def text(x):
        """The problem, with its condition unless it says that already."""
        parts = [g for g in lines.statements(x["given"])[0] if tight(g) not in tight(x["problem"])] if x.get("given") else []
        return x["problem"] + (f" Here {' and '.join(f'${g}$' for g in parts)}." if parts else "")

    out = {k: v for k, v in p.items() if k != "rewrites"}
    out["idea"] = big(p["idea"])
    out["pieces"] = [{**x, "tex": f"${x['tex']}$"} for x in p["pieces"]]
    out["examples"] = [{"title": e["title"], "problem": text(e), "end": e["end"], "steps": [
        {**{k: s[k] for k in ("do", "kind", "legal", "then", "also", "verb", "about", "pairs", "gains") if k in s}, "before": big(s["before"]), "after": big(s["after"]), **({"op": f"${s['op']}$"} if s.get("op") else {})} for s in e["steps"]]} for e in p["examples"]]
    out["starts"] = [{"problem": text(s), "move": s["move"], "lines": [big(x) for x in s["lines"]]} for s in p["starts"]]
    out["paper"] = [{**{k: x[k] for k in ("level", "hints", "answer")}, "problem": text(x)} for x in p["paper"]]
    return out
