"""One section of Algebra Reps: checks a lesson before plan/make_plan.py turns it into a page. algebra/book.json lists the sections.

  {"kind": "section", "section": "1.1", "topic", "skill", "goal": what they will be able to do,
   "useful": {"why", "when": how to tell it is the tool to reach for, "where": [[field, a concrete case], ...] at least 3, "without": what you'd be stuck on},
   "idea": the main line with its pieces marked \\\\p{id}{...}, "inwords": the same as a sentence,
   "pieces": [{"id", "tex", "name", "means"}],
   "ladder": [{"to", "from": [ids], "how"}],             if you have these pieces, do this, and you get that one. "back": the same, the other way round
   "links": [{"to": "1.2", "why"}],                      other sections, and how this one is related to them
   "examples": [{"title", "problem": text, "answers": [{"x": "4"}, ...] all of them, or [] for an expression or a line that is true for every value (and with "none": true for an equation that nothing solves),
                 "steps": [{"do", "kind", "before", "after", "legal", "op", "then", "also"}], "end": one sentence}],     at least 3
   "starts": [{"problem": text, "lines": [the problem written as math, the first move, the next, ..., the end], "move": what the first move is and why, "answers",
              "end": one sentence with the answer, if the last line of math isn't the whole answer}],   at least 6
   "rewrites": [kinds from algebra/rewrites.py that belong here],   at least 3 if there are any (rewrites.py --list), otherwise []
   "paper": [{"problem": text, "level": easy | medium | exam | contest, "hints": [two, mildest first], "answer": text, "check": the problem as one line, "answers"}],
             a problem without an unknown has "check": [the problem, its answer], two lines that say the same, and no "answers"
               at least 6
   "final": [question, ...]}                             as in make_plan.py: at least 4, one of them "kind": "method"

A worked example may instead use division steps with "answers": []. For example, its first step could be
  {"kind":"synthetic division", "dividend":[1,-2,5,-3], "divisor":[1,-2], "through":1,
   "do":"Bring down the first coefficient.", "legal":"There is no earlier product to add"}
Use the same kind and polynomials in each step. List coefficients in descending powers of x, including zeros
(x³ − 1 is [1,0,0,-1]); use integers or fraction strings such as "-2/3". Increase through by one until done.
Synthetic division (only by x − c): bring down, then multiply and add once per remaining column (7 steps above).
Long division ("kind":"long division"): enter one quotient coefficient, its product row, then the difference row
(9 steps above). If the dividend has smaller degree, enter zero for the quotient, then copy the remainder.
The checker builds every row. Optional "values" checks the new entries, e.g. [7] at synthetic step 7 above.

Optional "think" on one exam or contest paper problem, for getting started and looking back:
  "think": {"understand": [question, one way to answer it], "plan": [...], "carry": [...], "look": [...]}
Each text has fewer than 40 words. The questions are about this very problem: they name its numbers, letters or quantities. Never a slogan
such as "What do you know?" Understand asks what is wanted or what a condition says. Plan asks for the useful idea without naming it. Carry asks why the
step that matters is allowed. Look changes a condition or checks the result another way. Give one only where finding a way in is the hard part.

Optional Lean reading: "lean": {"lines": [{"code", "means", "paper"}], "blank": {"line", "word", "hint"}}.
Give one to six short lines and number the blank from one. Use dollar signs for the math on paper;
use an empty paper cell for a line with no paper counterpart. Include every hypothesis.
Write a short example with single-letter variables and basic algebra tactics; import Mathlib if needed.

Optional Cartesian section graph (plain text, not LaTeX):
  "graph": {"rule": "y^2 = 4*x", "x": [-2, 6], "y": [-4, 4], "equal": true,
            "caption": "The parabola opens to the right. Each point is as far from the focus as it is from the directrix.",
            "points": [{"name": "Vertex", "x": 0, "y": 0}, {"name": "Focus", "x": 1, "y": 0, "off": true}],
            "guides": [{"name": "Directrix", "rule": "x = -1"}]}
Give a window and describe the shape in the caption. Write multiplication with * and powers with ^.
Use y = f(x) or a conic equation of degree at most two. In a function use +, -, *, /, whole powers (0 to 12),
abs, sin, cos, exp, log or sqrt. Denominators and log/sqrt arguments must be polynomials of degree at most two.
The graph splits at their domain boundaries. Optional "breaks": [1] excludes x = 1 even if the rule is defined there.
Points, straight dashed guides, and equal scales are optional. Use exact coordinates, not rounded approximations.
Set off to true only for a point that is not on the curve.

Alternatively, a complex plane needs no rule. Both axes use the same scale. Include the origin in the window.
  "graph": {"plane": "complex", "complex": "z", "x": [-4, 5], "y": [-3, 4],
            "caption": "Follow the arrows through $A$ to $B$. The hatched disk leaves out its dashed edge.",
            "relations": {"Disk": "|z+2+i|<1", "Circle": "|z-2|=1"},
            "points": [{"name": "A", "value": "2+i", "belongs": ["Circle"]}, {"name": "B", "value": "1+3i"}],
            "arrows": [{"to": "A", "add": "2+i"}, {"from": "A", "to": "B", "add": "-1+2i"}]}
Points, arrows and relations are optional. Use distinct single-letter point names (at most twelve; i, e and z are reserved).
Write values, displacements and relations in lines.py LaTeX without dollar signs. Use rational parts,
including decimals or fractions with real denominators. Relations and displacements may use the point names. An arrow starts at the origin unless given a point name.
Its displacement must equal the difference of its endpoints. A point must satisfy every relation in its belongs list.
Use |z-c| compared to a positive radius or to |z-b|, or compare \\operatorname{Re}(z) or \\operatorname{Im}(z)
to a real constant. Use =, <, >, \\le or \\ge. Describe what to notice in the caption, including the shaded side.

before, after, lines, idea and check are LaTeX without dollar signs. Other text puts math between dollar signs.
In a step, \\\\x{...} marks the piece that changes, in both lines. It keeps its color from one line to the next. Kinds: those in facet/moves.py, or
"both sides": the same thing is done to both sides, and op says what in LaTeX ("- 7"); only the new line has boxes.
Every step starts from exactly the line the step before ended on, so nothing changes silently. Every line is worked out with numbers (lines.py).
Two equations that hold together are written with \\\\ between them, and the page puts them under each other. Keep both in every line. "also" says what else changed, when it is more than the box.
"gains": true on a step (or "gains": [2] on a start, counting lines) for a move that can add solutions, such as squaring: a later step must sort them out.
"functions": {"f(x)": "2x+3"} and "given": "x > 0" on an example, a start or a paper problem (see lines.py). The problem must show each rule as the student needs it, $f(x) = 2x+3$, except an inverse. The page adds what is given by itself, so it has to name a letter: never a fact about numbers such as 3 > 0. A paper problem that nothing solves has "none": true.
"complex": "z w" on an example, start or paper problem lets those letters take complex values. Other free letters, such as a and b in a+bi, stay real. See lines.py for conjugates, real and imaginary parts, and comparisons.
A function with two or more rules: say in the problem which inputs each is for, "For $x<3$, $f(x)=2x$. For $x\\ge 3$, $f(x)=x+5$.", or with \\begin{cases}. The
checker then picks the rule for each input itself. "functions" still gives the one rule the lesson uses.
"Not checked: ..." while a lesson is built names what holds but isn't proved, such as that a list of answers is complete. Work that out by hand.
"unchecked": why, on a step, a start or a paper problem that numbers can't check: then work it out twice by hand.
"""
import json
import re
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "facet")]
import division  # noqa: E402
import graph  # noqa: E402
import lines  # noqa: E402
import moves  # noqa: E402
import rewrites  # noqa: E402

THINK = {"understand": "Understand it", "plan": "Make a plan", "carry": "Carry it out", "look": "Look back"}   # the four stages in How to Solve It by George Pólya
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


def unsure(where, why):
    """Something the numbers don't settle. The lesson still builds, but whoever builds it is told to work it out by hand."""
    print(f"Not checked: {where}: {why}", file=sys.stderr)


def world(item):
    options = {k: item[k] for k in ("functions", "given") if item.get(k)}
    if "functions" in options:   # every rule the problem shows, not only the one the lesson picked
        options["functions"] = lines.pieces(item.get("problem", ""), options["functions"])[0]
    if "complex" in item:
        names = item["complex"]
        need(isinstance(names, str) and names.split() and all(re.fullmatch("[A-Za-z]", k) for k in names.split()), 'List complex letters with spaces, such as "complex": "z w".')
        options["complex_names"] = names.split()
    return options


def shown(item, where):
    need(not item.get("given") or lines.letters(item["given"]), f"{where}: given has no letter in it, so it tells the student nothing: {item.get('given')}")
    for name in lines.pieces(item.get("problem", ""), item.get("functions"))[1]:
        unsure(where, f"the problem shows more than one rule for {name}, and I can't read which inputs each one is for")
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
        prompt_as_written = item.get("problem", "")
        prompt = prompt_as_written.lower()
        real_only = bool(re.search(r"\breal\b", prompt) and not re.search(r"\b(nonreal|complex|imaginary)\b", prompt))
        every = re.findall(r"\bfor (?:every|all|any)(?: \w+){0,2} \$([A-Za-z])\$", prompt_as_written)
        wrong = lines.answered(line, answers, real_only=real_only, every=every, **world(item))
    except lines.Unreadable as e:
        raise SystemExit(f"{where}: {e}\nWrite it so it can be checked, or say why it can't be: \"unchecked\"")
    if answers and isinstance(wrong, lines.Unverified):   # "no solution" needs a proof, a list of answers that hold gets a warning
        return unsure(where, f"the answers hold, but {wrong}\n  {line}")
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


# Model-written lessons are data. Only send ordinary algebra to Lean, not commands or metaprograms.
READ_TOKEN = re.compile(r"(?:example|by|calc|exact|rfl|decide|ring|norm_num|linarith|nlinarith|linear_combination|simp|rw|have|show|from|"
                        r"sq_nonneg|mul_add|add_mul|Real\.sqrt|abs|[a-zℕℤℚℝℂ]|[0-9]+)\b|[ \t_():=+*/^<>≤≥≠→↔∀∃∧∨∈⟨⟩,\[\]|-]")


def check_reading(part):
    need(isinstance(part, dict) and set(part) == {"lines", "blank"}, "a Lean reading needs lines and one blank")
    rows, blank = part["lines"], part["blank"]
    need(isinstance(rows, list) and 1 <= len(rows) <= 6, "give one to six Lean lines")
    for i, row in enumerate(rows):
        need(isinstance(row, dict) and set(row) == {"code", "means", "paper"} and all(isinstance(v, str) for v in row.values()), "each Lean line needs code, means and paper")
        code = row["code"]
        need(code.strip() and code.splitlines() == [code] and row["means"].strip(), "give one line of Lean and its meaning")
        need(not row["paper"] or re.fullmatch(r"\$[^$]+\$", row["paper"]), "put the paper math between dollar signs")
        if i == 0 and code == "import Mathlib":
            continue
        need(not READ_TOKEN.sub("", code) and "--" not in code and "/-" not in code, "use a short algebra example with no holes or extra commands")
    claim = rows[1:] if rows[0]["code"] == "import Mathlib" else rows
    need(claim and re.match(r"example\b", claim[0]["code"]), "begin the claim with example")
    need(isinstance(blank, dict) and set(blank) == {"line", "word", "hint"} and type(blank["line"]) is int and 1 <= blank["line"] <= len(rows), "the blank needs a line number, word and hint")
    word = blank["word"]
    need(isinstance(word, str) and re.fullmatch(r"\S+", word) and isinstance(blank["hint"], str) and blank["hint"].strip(), "give one missing word and a hint")
    code = rows[blank["line"] - 1]["code"]
    match = re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", code)
    need(match and match.start() == code.find(word), "blank one whole word on its line")


def check_think(x, where):
    think = x["think"]
    need(isinstance(think, dict) and set(think) == set(THINK) and all(isinstance(v, list) and len(v) == 2 and all(isinstance(t, str) and t.strip() for t in v) for v in think.values()), f"{where}: think needs {', '.join(THINK)}, each with a question and one way to answer it")
    need(x["level"] in ("exam", "contest"), f"{where}: think belongs on an exam or contest problem, not on a routine one")
    need(all(len(t.split()) < 40 for v in think.values() for t in v), f"{where}: keep every text in think under 40 words")
    need(all(q.rstrip().endswith(("?", "?$")) for q, _ in think.values()), f"{where}: each part of think starts with a question")
    parts = lambda t: set(re.findall(r"\d+|(?<![A-Za-z\\\\])[A-Za-z](?![A-Za-z])", " ".join(re.findall(r"\$([^$]+)\$", t)))) | set(re.findall(r"\d+", t)) | {w.lower() for w in re.findall(r"[A-Za-z]{5,}", re.sub(r"\$[^$]+\$", " ", t))} - {"which", "where", "there", "would", "could", "value", "values", "problem", "equation", "answer"}
    problem = parts(x["problem"] + (f" ${x['given']}$" if x.get("given") else ""))
    for stage, (question, _) in think.items():
        here = problem if stage in ("understand", "plan") else problem | parts(x.get("answer", ""))   # further on, what was worked out so far may be named
        need(here & parts(question), f"{where}: the {stage} question must name something in this problem")


def check(p):
    if "lean" in p:
        check_reading(p["lean"])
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
        dividing = any(s.get("kind") in division.KINDS for s in e.get("steps", []))
        need(e.get("title") and e.get("problem") and e.get("end") and "answers" in e, f"{where} needs title, problem, answers and end")
        need(dividing or len(e.get("steps", [])) >= 2, f"{where} needs at least 2 steps")
        shown(e, where)
        if dividing:
            division.check(e, where)
            continue
        for i, s in enumerate(e["steps"], 1):
            check_step(s, e["answers"], f"{where}, step {i}", e)
            if i > 1:
                last = e["steps"][i - 2]["after"]
                need(tight(last) == tight(s["before"]), f"{where}, step {i} doesn't start where step {i - 1} ended, so something changes silently:\n  {last}\n  {s['before']}")
        first = e["steps"][0]["before"]
        plain = lines.is_statement(first) and not lines.letters(first) and lines.truth(first, {})   # a true line about numbers, such as 6^3 = 216
        always = lambda: lines.same(first, "0=0", **world(e)) is None   # an identity or a square that is never negative: there is nothing to solve
        need(e["answers"] or not lines.is_statement(first) or plain or e.get("none") or e["steps"][0].get("unchecked") or always(), f"{where}: give every answer, or \"none\": true")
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
        if "think" in x:
            check_think(x, f"paper problem {n}")
        if same:
            honest(*x["check"], [], False, f"paper problem {n}", x)
        elif not x.get("unchecked"):
            solved(x["check"], x.get("answers", []), f"paper problem {n}", x)
    need(sum("think" in x for x in p["paper"]) <= 1, "think goes on one paper problem at most")
    need(len(p.get("final", [])) >= 4 and any(q.get("kind") == "method" for q in p["final"]), "the final check needs at least 4 questions, one of them a method question")
    if "graph" in p:
        p["graph"] = graph.prepare(p["graph"])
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
        solved(x["check"], x["answers"], where, {"problem": x["problem"]})
        for k, c in enumerate(x["solve"].get("choices", []), 1):   # the right choice holds for the answers, and no other does
            wrong = lines.answered(x["check"], [dict(part.split("=") for part in c.replace("$", "").replace(" ", "").split(","))])
            holds = not wrong or isinstance(wrong, lines.Unverified)   # solved() has just said so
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
        {k: s[k] for k in ("kind", "do", "legal", "table")} if s["kind"] in division.KINDS else
        {**{k: s[k] for k in ("do", "kind", "legal", "then", "also", "verb", "about", "pairs", "gains") if k in s}, "before": big(s["before"]), "after": big(s["after"]), **({"op": f"${s['op']}$"} if s.get("op") else {})} for s in e["steps"]]} for e in p["examples"]]
    out["starts"] = [{"problem": text(s), "move": s["move"], "lines": [big(x) for x in s["lines"]], **({"end": s["end"]} if s.get("end") else {})} for s in p["starts"]]
    out["paper"] = [{**{k: x[k] for k in ("level", "hints", "answer")}, "problem": text(x), **({"think": [[name, *(escape(t, quote=False) for t in x["think"][k])] for k, name in THINK.items()]} if "think" in x else {})} for x in p["paper"]]
    return out
