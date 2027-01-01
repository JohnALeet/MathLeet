#!/usr/bin/env python3
"""Make a Facet page: one problem, shown in all its facets. make_facet.py PAGE.json OUTPUT.html   or   make_facet.py --library OUTPUT.html

examples/maclaurin.json (an answer), examples/check.json (the user's own lines) and examples/by_parts.json (a mistake) show every field. All math is LaTeX between
dollar signs (see tex.py). \\p{id}{...} marks a piece of an equation as the symbol with that id: it is underlined in its own color and lights up everywhere.

  title, problem      what is being worked on
  answer {html, say, title}   or   mistake {where, html, say}
  equation            the main equation with its pieces marked, and "inwords", the same as a sentence
  symbols             [{id, tex, name, role, means, get, lean, value, as, off}]: what it is here, what job it does (roles.json), how to compute it, how Lean writes it, its value here.
                      "as": ["maclaurin:fn"] says which slot of a library equation it fills. "off" says why it isn't in the picture; without it, it must be marked there.
  relations           [{to, from: [ids], how}]: how each symbol is made from the others. Drawn as a map, and as the ladder "if you have this, you can get that", from what is given up to the goal.
  back                [{to, from, how}]: the same pieces used the other way round (you have the result, and want a piece). Optional.
  steps               [{title, math, why, say, show, rule, swap, collapse, unfold}], every step, in order. "rule" is the library equation that allows it.
                      Whenever a piece is replaced, show it (see moves.py): "swap": {kind, before, after, legal, also}, or a list of them, with the changing piece in \\\\x{...}.
                      "collapse": {logic: "(p ∧ ¬q) → r", given: {p: "T", ...}} works a logic statement out from the inside, one T or F at a time.
                      "unfold": {sign, index, from, to, infinite, term: "1/factorial(n)", show: "\\\\frac{1}{#!}", settles} opens a sum into its terms and running total.
                      On a check page each step also has "line": N (the line of theirs it is) or "skipped": true (they jumped over it). With neither, they aren't there yet.
                      From the first line to recheck on, and on every mistake page, steps stay closed until the user opens them; "open": true leaves one open.
                      What only closed steps work out (symbol values, marks, Lean lines) waits with them. The caption doesn't wait, so it must not give anything away.
  visual              {"type": "clock", mod, moves: [{a, op: + − × ^, b, sym, label}], marks: [{sym, at: a spot, "size", "p" or "q"}]} for arithmetic mod n,
                      {"type": "plot", caption, x: [a, b], y, curves: [{id, sym, label, expr}], marks: [...]}, {"type": "svg", caption, svg} with data-sym="id" on each
                      labelled part, or {"type": "none", "why"}. "geometry" says what it means; "geometry_step": N keeps it closed with step N. Marks have a sym or a label, and a kind:
                      point {x, y} · x {x, to} · y {y, to} · span {from, to} · slope {curve, x} · curve {curve, x} · area {curve, from, to}
  changes, still      on a step: [{was, now, how, then}] for pieces that change without a swap, or "still": why nothing changes in it. Every step needs a swap, collapse, unfold,
                      changes or still, so that no change is silent. "then" (also on a swap) says what the change does to the rest of the statement from here on.
  useful              {why, when, where: [[field, a concrete case]]}: what this is good for, and how to tell that it is the tool to reach for. Every page has it, right or wrong.
                      The page adds the cases in uses.json for the equations in uses. where is for cases of your own: a real situation, with what is known and what this finds.
  play                "change it yourself", beside the picture: {expr: "A*sin(B*x)", show: LaTeX, x: [a, b], y: [a, b], letters: {"A": {from, to, step, start, does}}} or {logic: "(p ∨ q) → p"}.
  quiz                [{id, kind: "choose", ask, problem, choices, right, why}]: the same idea with other numbers. The weekly quiz takes it from here if this one was missed or marked unsure.
  uses                library equations behind this problem (library.json). Those named by a rule are added by themselves.
  lean                {lines: [{code, means, paper: the same line in LaTeX, step}], blank: {line, word, also, hint}} or {"none": why}
  work                a check page: {caption, items: [{math, status: holds|recheck|open|unclear, skill, note, lesson, spot: {math, text}, useful, here, photo, lines: [{math: exactly as written, status, note, notation}], hints: [{math, text, say}]}]}.
                      "skill" is the type of problem in a few words, such as "radius of convergence": use the same words each time, because XP counts by type.
                      Each item opens lesson.html beside this page, or only says how it went if it has no lesson. "notation" says how a line could be written more carefully. Every item, right or wrong, needs a lesson to open,
                      a spot (the exact piece where it breaks down or, if it holds, that makes it work, boxed with \\x{...}, and one small hint to get started) and one line on why it is useful. A list alone (no lines) needs no other facet.
  brief               true on a quick check page: only title, problem, answer and work, with the lines, their status and the hints. A picture (visual) is optional. Nothing else is needed, so it is ready in seconds.
                      lesson, spot and useful are optional. If the lesson's page exists, "Show me why" opens it. If not, the page says how to ask for it.
  words               {"term": "meaning"} for anything not in words.json
A curve or mark whose id is in a step's "show" stays hidden until that step.
"""
import ast
import base64
import hashlib
import json
import math
import operator
import os
import re
import secrets
import subprocess
import sys
import tempfile
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from html import escape
from datetime import datetime
from pathlib import Path

import lean
import moves
import tex

HERE = Path(__file__).resolve().parent
SAMPLES = 400
SLOTS = 8   # colors that stay easy to tell apart; later symbols are gray
STATUS = {"holds": "✓", "recheck": "↻", "open": "?", "unclear": "?"}   # unclear: a symbol can't be read, so the line isn't judged
SPOT = {"holds": "What makes it work", "recheck": "It breaks down here", "open": "Start here", "unclear": "One question first"}
TAPPED = '<b class="tapped">You tapped this one</b>'
AGAIN = '<p class="lead">Changed a line? Double-tap your page. Every double tap is a new check.</p>'
SIGNS = {"pm": "±", "ne": "≠", "neq": "≠", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "approx": "≈", "to": "→", "rightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "Leftrightarrow": "⇔", "iff": "⇔",
         "int": "∫", "sum": "∑", "prod": "∏", "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "neg": "¬", "lnot": "¬", "in": "∈", "notin": "∉", "cup": "∪", "cap": "∩", "subseteq": "⊆",
         "forall": "∀", "exists": "∃", "perp": "⊥", "angle": "∠", "pi": "π", "theta": "θ", "Delta": "Δ", "epsilon": "ε", "varepsilon": "ε", "infty": "∞", "partial": "∂", "nabla": "∇",
         "R": "ℝ", "Z": "ℤ", "N": "ℕ", "Q": "ℚ", "C": "ℂ", "emptyset": "∅", "varnothing": "∅", "sqrt": "√"}
VOICE = os.environ.get("MATHLEET_VOICE", "Ava (Premium)")
FUNCTIONS = {n: getattr(math, n) for n in ("sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "exp", "log", "sqrt", "floor", "ceil")}
FUNCTIONS["abs"] = abs
FUNCTIONS["factorial"] = lambda n: math.factorial(round(n))
CONSTANTS = {"pi": math.pi, "e": math.e}
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
PIECE = re.compile(r"\\p\{([\w:-]+)\}")
NAME = re.compile(r"[\w-]+")


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def evaluate(node, x):
    """Evaluate a formula in x. Only arithmetic and the functions above are allowed."""
    if isinstance(node, ast.Expression):
        return evaluate(node.body, x)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name) and node.id == "x":
        return x
    if isinstance(node, ast.Name) and node.id in CONSTANTS:
        return CONSTANTS[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = evaluate(node.operand, x)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        return BINARY[type(node.op)](evaluate(node.left, x), evaluate(node.right, x))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS and len(node.args) == 1 and not node.keywords:
        return FUNCTIONS[node.func.id](evaluate(node.args[0], x))
    raise SystemExit(f"formula uses something unsupported: {ast.unparse(node)}")


def sample(expr, start, end):
    tree = ast.parse(expr, mode="eval")
    return [[x, value_at(tree, x)] for x in (start + (end - start) * i / SAMPLES for i in range(SAMPLES + 1))]


def value_at(tree, x):
    try:
        y = evaluate(tree, x)
        return float(y) if not isinstance(y, complex) and math.isfinite(y) else None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None   # outside the function's domain


def prepare_plot(v, slots):
    """Work out every curve and mark, so the page only has to draw them."""
    need(1 <= len(v.get("curves", [])) <= 4, "a plot needs 1 to 4 curves")
    trees = {c["id"]: ast.parse(c["expr"], mode="eval") for c in v["curves"]}
    free = [n for n in range(1, SLOTS + 1) if n not in slots.values()]
    for c in v["curves"]:
        c["points"] = sample(c["expr"], *v["x"])
        c["slot"] = slots.get(c.get("sym")) or (free.pop(0) if free else 0)
    if "y" not in v:
        ys = [y for c in v["curves"] for _, y in c["points"] if y is not None] + [0]
        pad = (max(ys) - min(ys)) * 0.1 or 1
        v["y"] = [min(ys) - pad, max(ys) + pad]
    (x0, x1), (y0, y1) = v["x"], v["y"]
    for m in v.setdefault("marks", []):
        name = m.get("sym") or m.get("label")
        need(name, f"a mark needs a sym or a label: {m}")
        m.setdefault("id", m.get("sym") or f"mark{v['marks'].index(m)}")
        m["slot"], kind, tree = slots.get(m.get("sym"), 0), m["kind"], trees.get(m.get("curve"))
        need(tree is not None or kind not in ("slope", "curve", "area"), f"the mark for {name} needs a curve")
        if kind == "point":
            m["at"] = [m["x"], m["y"]]
        elif kind == "x":
            m["at"], m["line"] = [m["x"], max(y0, min(0, y1))], [[m["x"], max(y0, min(0, y1))], [m["x"], m.get("to", 0)]]
        elif kind == "y":
            m["at"], m["line"] = [max(x0, min(0, x1)), m["y"]], [[max(x0, min(0, x1)), m["y"]], [m.get("to", 0), m["y"]]]
        elif kind == "span":
            m["line"] = [m["from"], m["to"]]
            m["at"] = [(m["from"][0] + m["to"][0]) / 2, (m["from"][1] + m["to"][1]) / 2]
        elif kind == "curve":
            m["at"] = [m["x"], value_at(tree, m["x"])]
        elif kind == "slope":
            h, x = 1e-5, m["x"]
            a, y, b = value_at(tree, x - h), value_at(tree, x), value_at(tree, x + h)
            need(None not in (a, y, b), f"the slope for {name} is where the curve is undefined")
            rise, run = (b - a) / (2 * h), m.get("run", (x1 - x0) / 5)
            m["line"] = [[x - run * 0.45, y - rise * run * 0.45], [x + run, y + rise * run]]
            m["at"] = [x + run * 0.75, y + rise * run * 0.75]
        elif kind == "area":
            m["points"] = sample(ast.unparse(tree), m["from"], m["to"])
            need(all(y is not None for _, y in m["points"]), f"the area for {name} covers a point where the curve is undefined")
            m["at"] = m.get("at") or [(m["from"] + m["to"]) / 2, (value_at(tree, (m["from"] + m["to"]) / 2) or 0) / 2]
        else:
            raise SystemExit(f"unknown kind of mark: {kind}")
        need(m["at"][1] is not None and x0 <= m["at"][0] <= x1 and y0 <= m["at"][1] <= y1, f"the label for {name} would be outside the picture, at {m['at']}")


def record(text, path):
    """Speak text into an audio file with VOICE and return it as a data URI. The same words are only ever recorded once."""
    kept = Path(os.environ.get("MATHLEET_DATA") or HERE.parent / "data") / "cache" / "voice" / f"{hashlib.sha256(f'{VOICE} 150 -2 {text}'.encode()).hexdigest()}.m4a"
    if kept.is_file():
        os.utime(kept)
        return "data:audio/mp4;base64," + base64.b64encode(kept.read_bytes()).decode()
    # Text goes in on stdin so that it can never be read as an option.
    subprocess.run(["say", "-v", VOICE, "-r", "150", "-o", str(path), "--file-format=m4af", "--data-format=aac", "-f", "-"],
                   input="[[pbas -2]] " + text, text=True, check=True, timeout=60)   # lower and slower: warmer
    kept.parent.mkdir(parents=True, exist_ok=True)
    temp = kept.with_suffix(f".{os.getpid()}-{path.stem}")
    temp.write_bytes(path.read_bytes())
    temp.replace(kept)
    return "data:audio/mp4;base64," + base64.b64encode(path.read_bytes()).decode()


def record_all(texts):
    # say silently falls back to another voice when the name is unknown, so check first.
    installed = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    if not any(line.startswith(VOICE + " ") for line in installed.splitlines()):
        raise SystemExit(f"the voice {VOICE} is not installed (System Settings > Accessibility > Spoken Content)")
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(4) as pool:
        return list(pool.map(record, texts, [Path(folder) / f"{i}.m4a" for i in range(len(texts))]))


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def key(value, extra=None):
    """Every sign and term from words.json that appears anywhere in value, with its meaning, in the order they appear."""
    texts = []

    def walk(v, name=None):
        if name in ("hints", "photo", "svg", "expr", "quiz", "play", "raw", "id", "show", "lesson", "back", "words", "status", "type", "lean", "sym", "from", "to", "rule", "uses", "as", "kind", "role", "term", "index", "logic", "given"):
            return   # a hint brings its own words, so the list doesn't give it away
        for k, item in v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ():
            walk(item, k)
        if isinstance(v, str):
            texts.append(v)

    walk(value)
    known, spelled = read("words.json"), read("lean-words.json")
    math_, plain = [], []
    for text in texts:
        parts = re.split(r"\$+", text)   # odd parts are math
        math_ += parts[1::2]
        plain += parts[::2]
    shown = " ".join(math_)
    for name, sign in SIGNS.items():
        shown = re.sub(rf"\\{name}(?![A-Za-z])", f" {sign} ", shown)
    shown, words = (shown + " " + " ".join(plain)).replace("'", "′" if "'" in shown else "'"), " ".join(plain).replace("’", "'").lower()
    found = []
    for sign, meaning in known["symbols"].items():
        at = re.search(rf"(?<![A-Za-z]){sign}(?![A-Za-z])", " ".join(math_).replace("\\", " ")) if sign.isascii() else re.search(re.escape(sign), shown)
        if at:
            found.append([sign, meaning, *spelled["signs"].get(sign, ["", ""]), known["useful"].get(sign, "")])
    taken = []
    for term, meaning in sorted(known["terms"].items(), key=lambda t: -len(t[0])):   # "tangent line" before "line"
        for at in re.finditer(rf"\b{re.escape(term)}(?:e?s)?\b", words):
            if not any(a < at.end() and at.start() < b for a, b in taken):
                taken.append(at.span())
                if [term, meaning, "", "", ""] not in found:
                    found.append([term, meaning, "", "", ""])
    mine = extra or {}
    return [row for row in found if row[0] not in mine] + [[k, v, "", "", ""] for k, v in mine.items()]


def show_changes(items):
    """Every written line gets what changed since the line above it, and the identity that allows it (REQ-125). The lines themselves stay as written."""
    library, tints = read("library.json"), {}

    def readable(*some):   # a color is never worth losing the page for
        try:
            tex.fill(list(some))
            return True
        except SystemExit:
            return False

    every = {id(line): moves.between(above["math"], line["math"]) for item in items for above, line in zip([{"math": item.get("math", "")}, *item.get("lines", [])], item.get("lines", [])) if line.get("status") != "unclear"}
    fine = readable(*every.values())
    for item in items:
        for n, line in enumerate(item.get("lines", []), 1):
            found = every.get(id(line))
            if found and (fine or readable(found)):
                line["math"], line["changed"] = found
            rule = line.get("rule")
            if not rule:
                continue
            need(line.get("status") == "holds", f"line {n} names a rule, but only a line that holds can: on any other line it would give the mistake away")
            need(rule.get("id") in library, f"line {n} names {rule.get('id')}, which is not in library.json")
            e, fit = library[rule["id"]], rule.get("fit", {})
            need(set(fit) <= set(e["pieces"]), f"{rule['id']} has no piece {', '.join(sorted(set(fit) - set(e['pieces'])))}: it has {', '.join(e['pieces'])}")
            tints.update({f"{rule['id']}:{part}": i % SLOTS + 1 for i, part in enumerate(e["pieces"])})
            rule.update(title=e["title"], equation=PIECE.sub(lambda m: f"\\p{{{rule['id']}:{m[1]}}}", e["equation"]), when=e["when"],
                        pieces=[{"id": f"{rule['id']}:{part}", "math": f"${sign}$", "what": what, "here": f"${fit[part]}$" if part in fit else ""} for part, (sign, what, *_) in e["pieces"].items()])
    return tints


def line_extras(line, n):
    """What goes under a written line: each piece that changed, in the color it has in the line, and the identity behind the step."""
    out = ""
    if line.get("changed"):
        rows = [f'<span class="was">{p["was"]}</span> → <span class="now">{p["now"]}</span>{" on the other side, with the opposite sign" if p["crossed"] else ""}' if p["was"] and p["now"] else f'<span class="now">{p["now"]}</span> is new' if p["now"]
                else f'<span class="was">{p["was"]}</span> is gone' for p in line["changed"]]
        out += '<p class="shift">' + "".join(f'<span class="k{i if p["now"] else 0}">{row}</span>' for i, (row, p) in enumerate(zip(rows, line["changed"]), 1)) + "</p>"
    if line.get("rule"):
        r = line["rule"]
        parts = "".join(f'<li><span class="chip" data-sym="{p["id"]}">{p["math"]}</span> {p["what"]}{f""". Here it is <span class="chip" data-sym="{p["id"]}">{p["here"]}</span>""" if p["here"] else ""}</li>' for p in r["pieces"])
        out += f'<details class="by"><summary>What line {n} uses: <b>{r["title"]}</b></summary>{r["equation"]}<ul>{parts}</ul><p>{r["when"]}</p></details>'
    return out


def words_html(rows):
    return "".join(f"<div><dt>{escape(row[0])}</dt><dd>{escape(row[1])}</dd></div>" for row in rows)


def cases(where):
    return "<ul>" + "".join(f"<li><b>{field}.</b> {case}</li>" for field, case in where) + "</ul>" if where else ""


def problem_card(item, steps, problem=1, brief=None):
    """One problem on a check page. Without lines, it is only a link. brief is the folder of pages when this is a quick check."""
    if brief:
        return brief_card(item, problem, brief)
    need(item["status"] in STATUS and NAME.fullmatch(item.get("lesson", "none")), f"a problem needs a status ({', '.join(STATUS)}) and a lesson name: {item}")
    note = f'<span class="note">{STATUS[item["status"]]} {item.get("note") or item["status"]}</span>'
    spot = item.get("spot") or {}
    need(item.get("lesson"), f"every problem needs a lesson to open, right or wrong: {item['math']}")
    need("\\x{" in item.get("raw", "") and spot.get("text") and item.get("useful"), f"every problem needs a spot (math with the exact piece in \\x{{...}}, and a small hint) and useful: {item['math']}")
    start = f'<div class="spot"><strong>{SPOT[item["status"]]}</strong>{spot["math"]}<p>{spot["text"]}</p></div><div class="use"><strong>Why it’s useful:</strong> {item["useful"]}{cases(item.get("where", []))}</div>'
    if not item.get("lines"):
        return (f'<a id="p{problem}" class="pick {item["status"]}{" here" if item.get("here") else ""}" href="{item["lesson"]}.html"><span class="line">{TAPPED if item.get("here") else ""}{item["math"]}</span>{note}'
                f'<span class="see">Open it: every step, with a picture →</span>{start}</a>')
    rows, holds, notation, jumped = "", 0, 0, []
    here = bool(item.get("here"))
    before = {}   # line number -> the steps they skipped just before it
    for step in steps if here else []:
        if step.get("skipped"):
            jumped.append(step["title"])
        elif step.get("line"):
            before.setdefault(step["line"], []).extend(jumped)
            jumped = []
    missing = sum(map(len, before.values()))
    for n, line in enumerate(item["lines"], 1):
        need(line["status"] in STATUS, f"a line needs a status ({', '.join(STATUS)}): {line}")
        holds, notation = holds + (line["status"] == "holds"), notation + bool(line.get("notation"))
        rows += "".join(f'<li class="gap"><b>+</b><span>Skipped here: {title}</span></li>' for title in before.get(n, []))
        better = f'<p class="tidy"><strong>Notation</strong> {line["notation"]}</p>' if line.get("notation") else ""
        rows += f'<li class="{line["status"]}" data-line="{n}"><b>{STATUS[line["status"]]}</b><em>{n}</em><span>{line["math"]}</span><i>{line.get("note", "")}</i>{line_extras(line, n)}{better}</li>'
    count = [f"{holds} of {len(item['lines'])} lines hold"]
    count += [f"{missing} skipped step{'s' * (missing > 1)}"] if missing else ["no steps skipped"] if here else []
    count += [f"{notation} note{'s' * (notation > 1)} on notation"] if notation else []
    photo = ""
    if item.get("photo"):
        data = Path(item["photo"]).read_bytes()
        photo = f'<img alt="Your page" src="data:image/jpeg;base64,{base64.b64encode(data).decode()}">'
    hints = ""
    if item.get("hints"):
        for i, hint in enumerate(item["hints"], 1):
            need(hint.get("text") and hint.get("say"), f"hint {i} needs text and say")
            hints += f'<div class="hint" hidden><strong>Hint {i}</strong>{hint.get("math", "")}<p>{hint["text"]}</p><dl class="words">{words_html(hint["key"])}</dl></div>'
        hints += f'<p class="ask"><span>Want a hint?</span> <button class="more">Show a hint</button></p>{AGAIN if here else ""}'
    see = "" if here else f'<a class="see" href="{item["lesson"]}.html">See every step, with the answer →</a>'
    return (f'<section id="p{problem}" class="pick lines {item["status"]}{" here" if here else ""}"><header><span class="wrote">{TAPPED if here else ""}What you wrote</span>{note}</header>'
            f'<p class="count">{" · ".join(count)}</p>{photo}<ol class="wrote">{rows}</ol>{start}{hints}{see}</section>')


def brief_card(item, n, folder):
    """A problem on a quick check page: the lines as written, how each one went, and the hints. The rest is there when it's asked for."""
    lesson, here, spot = item.get("lesson"), bool(item.get("here")), item.get("spot")
    need(item["status"] in STATUS and (lesson is None or NAME.fullmatch(lesson)), f"a problem needs a status ({', '.join(STATUS)}), and a lesson must be a page name: {item}")
    rows, hints = "", ""
    for k, line in enumerate(item.get("lines", []), 1):
        need(line["status"] in STATUS, f"a line needs a status ({', '.join(STATUS)}): {line}")
        better = f'<p class="tidy"><strong>Notation</strong> {line["notation"]}</p>' if line.get("notation") else ""
        rows += f'<li class="{line["status"]}" data-line="{k}"><b>{STATUS[line["status"]]}</b><em>{k}</em><span>{line["math"]}</span><i>{line.get("note", "")}</i>{line_extras(line, k)}{better}</li>'
    for k, h in enumerate(item.get("hints", []), 1):
        need(h.get("text") and h.get("say"), f"hint {k} needs text and say")
        hints += f'<div class="hint" hidden><strong>Hint {k}</strong>{h.get("math", "")}<p>{h["text"]}</p><dl class="words">{words_html(h["key"])}</dl></div>'
    if hints:
        hints += f'<p class="ask"><span>Want a hint?</span> <button class="more">Show a hint</button></p>{AGAIN if here else ""}'
    start = f'<div class="spot"><strong>{SPOT[item["status"]]}</strong>{spot["math"]}<p>{spot["text"]}</p></div>' if spot else ""
    look = f'<details class="use look"><summary>One more look, if you like</summary><p>{item["look"]}</p></details>' if item.get("look") else ""
    use = f'<div class="use"><strong>Why it’s useful:</strong> {item["useful"]}</div>' if item.get("useful") else ""
    why = (f'<a class="see" href="{lesson}.html">Show me why: every step, with a picture →</a>' if lesson and (folder / f"{lesson}.html").is_file()
           else '<p class="lead">Want every step, a picture and the rest? Say “show me why”.</p>')
    return (f'<section id="p{n}" class="pick lines {item["status"]}{" here" if here else ""}"><header><span class="wrote">{TAPPED if here else ""}{item["math"]}</span>'
            f'<span class="note">{STATUS[item["status"]]} {item.get("note") or item["status"]}</span></header>{f"""<ol class="wrote">{rows}</ol>""" if rows else ""}{start}{use}{hints}{look}{why}</section>')


def library_cards(names, library, symbols):
    """The equations behind a problem, each with its pieces explained. A piece is named EQUATION:PIECE so that a and a in two equations don't mix."""
    cards, confused = [], read("confused.json")
    for name in names:
        need(name in library, f"{name} is not in library.json: add it, with every piece")
        e = library[name]
        marked = PIECE.sub(lambda m: f"\\p{{{name}:{m[1]}}}", e["equation"])
        need({m.split(":")[1] for m in PIECE.findall(marked)} == set(e["pieces"]), f"the marked pieces of {name} don't match its list")
        here = {part: [s["id"] for s in symbols if f"{name}:{part}" in s.get("as", [])] for part in e["pieces"]}
        for link, _ in e.get("links", []):
            need(link in library, f"{name} links to {link}, which is not in library.json")
        cards.append({**e, "id": name, "equation": marked, "links": [[link, library[link]["title"], why] for link, why in e.get("links", [])],
                      "pieces": [{"id": f"{name}:{part}", "tex": f"${sign}$", "what": what, "get": get, "role": role, "here": here[part]} for part, (sign, what, get, role) in e["pieces"].items()],
                      "path": path(name, library)[:-1], "from": [[n, library[n]["title"]] for n in e["needs"]], "to": [[n, x["title"]] for n, x in library.items() if name in x["needs"]],
                      "confused": mixed_up(confused[name], library) if name in confused else None})
    return cards


def mixed_up(entry, library):
    """What a formula is easily confused with (REQ-417): another one here, or something by its own name, and how to tell them apart."""
    other, tell = entry
    return [other if other in library else None, library[other]["title"] if other in library else other, tell]


def path(name, library, above=()):
    """Every equation this one is built on, simplest first, ending with itself."""
    need(name not in above, f"these equations need each other: {' → '.join([*above, name])}")
    out = []
    for n in library[name]["needs"]:
        out += [x for x in path(n, library, (*above, name)) if x not in out]
    return [*out, name]


def value_of(expr, letter, n):
    """One term of a sum, with its counter filled in."""
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == letter:
            node.id = "x"
    return value_at(tree, n)


def basics(cards, library):
    """What the "build it up" lists need: each equation underneath these, in short."""
    under = {n for c in cards for n in c["path"]}
    return {n: {"title": library[n]["title"], "equation": PIECE.sub("", library[n]["equation"]), "say": library[n]["say"]} for n in library if n in under}


def ladder(symbols, relations, back):
    """What you start with, then what each next piece needs: rungs from the givens up to the goal."""
    ids, level, made = {s["id"] for s in symbols}, {}, {r["to"] for r in relations}
    for r in back:
        need(r["to"] in ids and set(r["from"]) <= ids and r.get("how"), f"back names a piece that isn't in symbols, or has no how: {r}")

    def height(i):
        if i not in level:
            level[i] = max([0, *(height(f) + 1 for r in relations if r["to"] == i for f in r["from"])])
        return level[i]
    rungs = {}
    for r in relations:
        rungs.setdefault(height(r["to"]), []).append(r)
    used = {f for r in relations for f in r["from"]}
    return {"start": [s["id"] for s in symbols if s["id"] not in made], "rungs": [rungs[k] for k in sorted(rungs)], "goal": [s["id"] for s in symbols if s["id"] in made and s["id"] not in used], "back": back}


def connected(relations, ids):
    """Check the map: known symbols, and nothing made from itself."""
    made = {}
    for r in relations:
        need(r.get("to") in ids and r.get("from") and set(r["from"]) <= ids and r.get("how"), f"a relation needs to, from and how, with symbols from the list: {r}")
        made.setdefault(r["to"], set()).update(r["from"])

    def visit(node, path):
        need(node not in path, f"these symbols are made from each other in a circle: {' → '.join([*path, node])}")
        for source in made.get(node, ()):
            visit(source, [*path, node])

    for node in made:
        visit(node, [])


def tree_of(expr):
    """A formula as nested lists, for the page to work out: ["+", ["x"], 2]."""
    signs = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "^"}

    def walk(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name):
            return n.id
        if isinstance(n, ast.BinOp) and type(n.op) in signs:
            return [signs[type(n.op)], walk(n.left), walk(n.right)]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return ["-", 0, walk(n.operand)]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1 and n.func.id in ("sin", "cos", "tan", "exp", "log", "sqrt", "abs"):
            return [n.func.id, walk(n.args[0])]
        raise SystemExit(f"a formula to play with can use + - * / **, sin, cos, tan, exp, log, sqrt and abs: {expr}")
    return walk(ast.parse(expr, mode="eval").body)


def prepare_play(play):
    if play.get("logic"):
        play["tree"] = moves.parse(play["logic"])
        return
    play["tree"] = tree_of(play["expr"])
    need(play.get("show") and play.get("x") and play.get("y") and play.get("letters"), "play needs expr, show, x, y and letters")
    for name, l in play["letters"].items():
        need(all(k in l for k in ("from", "to", "step", "start", "does")), f"the letter {name} needs from, to, step, start and does")
        l["tex"] = f"${l.get('tex', name)}$"


def check_look(question, status, lines):
    need(status == "holds" and lines and all(x.get("status") == "holds" for x in lines),
         "look is for a finished problem where every line holds")
    need(isinstance(question, str) and re.fullmatch(r"[^?]+\?", question.strip()),
         "look needs one question")


def prepare(lesson, library):
    """Check that every facet is there and complete, and put the pieces together."""
    work = lesson.get("work", {}).get("items", [])
    need(sum("look" in item for item in work) <= 1, "offer at most one look back on the page")
    for item in work:
        if "look" in item:
            check_look(item["look"], item.get("status"), item.get("lines"))
    tapped = [i for i in work if i.get("here")]
    need(len(tapped) < 2, "only one problem can be the one that was tapped")
    lines = tapped[0].get("lines", []) if tapped else []
    brief = bool(lesson.get("brief"))
    need(not brief or work, "a brief page is a check page, so it needs work")
    full = not brief and (not work or bool(lines))   # a list of links, or a quick check, needs no other facet
    if brief:
        lesson.setdefault("steps", [])
    need(not (lesson.get("mistake") and lesson.get("answer")) and (lesson.get("mistake") or lesson.get("answer")), "a page needs either mistake or answer")
    for part in ("title", "problem", *(() if brief else ("steps",)), *(("equation", "inwords", "symbols", "visual", "geometry", "lean") if full else ())):
        need(lesson.get(part), f"the page is missing {part}")
    symbols = lesson.setdefault("symbols", [])
    ids = {s.get("id") for s in symbols}
    need(len(ids) == len(symbols), "two symbols have the same id")
    slots, roles = {}, read("roles.json")
    for s in symbols:
        for part in ("id", "tex", "name", "role", "means", "get", "lean"):
            need(s.get(part), f"the symbol {s.get('id') or s} needs {part}")
        need(s["role"] in roles, f"{s['id']} has an unknown role; pick from {', '.join(roles)}")
        slots[s["id"]] = s["slot"] = len(slots) + 1 if len(slots) < SLOTS else 0
        s["steps"] = []
    relations = lesson.setdefault("relations", [])
    connected(relations, ids)
    if len(symbols) > 1:
        alone = ids - {i for r in relations for i in (r["to"], *r["from"])}
        need(not alone, f"nothing says how these connect to the rest (relations): {', '.join(sorted(alone))}")

    stuck = bool(lesson.get("mistake"))
    cited = set()
    for i, step in enumerate(lesson["steps"], 1):
        need(step.get("title") and step.get("say") and (not full or step.get("math")), f"step {i} needs a title, math and say")
        n = step.get("line")
        if n is not None:
            need(1 <= n <= len(lines), f"step {i} names line {n}, but there are {len(lines)} lines")
            cited.add(n)
            step["status"] = lines[n - 1]["status"]
            stuck = stuck or step["status"] == "recheck"
        step["covered"] = not step.get("open") and (stuck or (bool(lines) and n is None and not step.get("skipped")))
        if step.get("collapse"):
            step["swap"], answer = moves.collapse(step["collapse"])
            step["ends"] = "T" if answer else "F"
        step["swap"] = [moves.swap(s, f"step {i}") for s in (step["swap"] if isinstance(step.get("swap"), list) else [step["swap"]] if step.get("swap") else [])]
        step["changed"] = [{"was": was, "now": now, "how": c["verb"], "why": c["legal"], "then": c.get("then", "")} for c in step["swap"] for was, now in moves.pieces(c)]
        for c in step.pop("changes", []):
            need(c.get("was") and c.get("now") and c.get("how"), f"step {i}: a change needs was, now and how")
            step["changed"].append({"was": c["was"], "now": c["now"], "how": c["how"], "why": c.get("why", ""), "then": c.get("then", ""), "alone": True})
        need(not full or step["changed"] or step.get("unfold") or step.get("still"), f"step {i} doesn't say what changed: add a swap, a collapse, an unfold or changes, or say in still why nothing did")
        if step.get("unfold"):
            moves.unfold(step["unfold"], value_of)
        fresh = [s["id"] for s in symbols if not s["steps"]]
        shown = " ".join([step.get("math", ""), *(s["before"] + s["after"] for s in step["swap"])])
        for m in sorted(set(PIECE.findall(shown))):
            need(m in ids, f"step {i} marks {m}, which is not in symbols")
            next(s for s in symbols if s["id"] == m)["steps"].append(i)
        step["enter"] = [s["id"] for s in symbols if s["steps"] == [i] and s["id"] in fresh]
    need(not full or (lesson.get("useful", {}).get("why") and lesson["useful"].get("when")), "useful is missing: say why this is useful, and when to reach for it")
    if lesson.get("play"):
        prepare_play(lesson["play"])
    need(brief or cited == set(range(1, len(lines) + 1)), f"every line they wrote needs a step that confirms it; missing: {sorted(set(range(1, len(lines) + 1)) - cited)}")
    for m in PIECE.findall(lesson.get("equation", "")):
        need(m in ids, f"the equation marks {m}, which is not in symbols")

    for s in symbols:   # what a closed step works out stays out of the picture, the table and the Lean code until that step is opened
        named = s["steps"] or [i for i, step in enumerate(lesson["steps"], 1) if s["id"] in step.get("show", [])]
        s["wait"] = named[0] if named and all(lesson["steps"][i - 1]["covered"] for i in named) else 0

    applied = read("uses.json")
    names = list(dict.fromkeys([*lesson.get("uses", []), *(s["rule"] for s in lesson["steps"] if s.get("rule"))]))
    need(names or not full, "uses is empty: name the equations or identities behind this problem")
    for s in symbols:
        for slot in s.get("as", []):
            name, _, part = slot.partition(":")
            need(part in library.get(name, {}).get("pieces", {}), f"{s['id']} fills {slot}, which is not a piece in library.json")
    lesson["cards"] = library_cards(names, library, symbols)
    lesson["ladder"] = ladder(symbols, relations, lesson.pop("back", []))
    for name in names:
        need(len(applied.get(name, {}).get("where", [])) >= 3, f"uses.json needs at least 3 places where {name} is used, and what you would do without it")
    if lesson.get("useful"):
        lesson["useful"]["more"] = [{**applied[n], "title": library[n]["title"]} for n in names]
    lesson["rules"] = {c["id"]: c["title"] for c in lesson["cards"]}
    lesson["roles"] = roles
    lesson["basics"] = basics(lesson["cards"], library)

    visual = lesson.setdefault("visual", {"type": "none", "why": ""})
    if visual["type"] == "plot":
        prepare_plot(visual, slots)
        seen = {m.get("sym") for m in visual["marks"]} | {c.get("sym") for c in visual["curves"]}
    elif visual["type"] == "clock":
        moves.clock(visual)
        for m in [*visual["marks"], *visual["moves"]]:
            m["slot"] = slots.get(m.get("sym"), 0)
        seen = {m.get("sym") for m in [*visual["marks"], *visual["moves"]]}
    elif visual["type"] == "svg":
        seen = set(re.findall(r'''data-sym=["']([\w-]+)["']''', visual["svg"]))
    else:
        need(visual["type"] == "none" and not full, "every page needs a picture beside its steps: a plot, a clock or an svg")
        seen = ids
    for s in symbols:
        s["drawn"] = s["id"] in seen and visual["type"] != "none"
        need(s["id"] in seen or s.get("off"), f"{s['id']} is not marked in the picture: mark it, or say why it can't be (off)")
    need(seen <= ids | {None}, f"the picture marks symbols that are not in the list: {seen - ids - {None}}")
    return tapped


def prepare_lean(lesson, asked=None):
    """Link the Lean code to the symbols and the word list, and have Lean check it if it is on this Mac."""
    part = lesson.get("lean")
    if not part or part.get("none"):
        return
    known = read("lean-words.json")["words"]
    for line in part["lines"]:
        need(line.get("code") is not None and (line.get("means") or not line["code"].strip()), f"a Lean line needs code and means: {line}")
        need(line.get("step") is None or 1 <= line["step"] <= len(lesson["steps"]), f"a Lean line names a step that isn't there: {line}")
    code = "\n".join(line["code"] for line in part["lines"])
    part["raw"] = code
    part["checked"], part["message"] = asked.result() if asked else lean.check(code)
    need(part["checked"] != "error" or part.get("expect") == "error", f"Lean does not accept this:\n{part['message']}")
    spelled = {s["lean"]: ("sym", s["id"]) for s in lesson["symbols"] if s["lean"] in code}
    links = {**{w: ("lean", w) for w in known}, **spelled}
    edge = lambda w: (r"(?<![\w.])" if w[0].isalnum() else "") + re.escape(w) + (r"(?![\w'])" if w[-1].isalnum() else "")
    find = re.compile("|".join(map(edge, sorted(links, key=len, reverse=True))))
    used = {}

    def mark(line):
        out, at = "", 0
        for m in find.finditer(line):
            kind, name = links[m[0]]
            if kind == "lean":
                used[name] = known[name]
            out += escape(line[at:m.start()]) + f'<span data-{kind}="{escape(name)}">{escape(m[0])}</span>'
            at = m.end()
        return out + escape(line[at:])

    blank = part.get("blank")
    for n, line in enumerate(part["lines"], 1):
        if blank and blank["line"] == n:
            a, found, b = line["code"].partition(blank["word"])
            need(found and blank.get("hint"), "the blank needs a word that is on its line, and a hint")
            line["ask"] = mark(a) + f'<input size="{len(found) + 2}" aria-label="The missing word" autocomplete="off" autocapitalize="off" spellcheck="false">' + mark(b)
        line["html"] = mark(line["code"])
    part["words"] = {w: {"means": v[0], "type": v[1] if len(v) > 1 else ""} for w, v in used.items()}


def write(lesson, out):
    data = json.dumps(lesson, ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "template.html").read_text(encoding="utf-8")
    page = tex.dress(page.replace("/*STYLE*/", (HERE / "page.css").read_text(encoding="utf-8")))
    page = page.replace("__NONCE__", secrets.token_urlsafe(16)).replace("/*KATEX*/", tex.styles()).replace("/*JARGON*/", (HERE / "jargon.js").read_text(encoding="utf-8"))
    page = page.replace("/*SCRIPT*/", (HERE / "page.js").read_text(encoding="utf-8")).replace("__LESSON__", data)
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(f".{os.getpid()}.tmp")   # pages can be built at the same time
    temp.write_text(page, encoding="utf-8")
    temp.replace(out)


def ensure_library(every):
    sources = [HERE / name for name in ("library.json", "confused.json", "roles.json", "template.html", "uses.json", "page.css", "page.js", "jargon.js", "make_facet.py", "tex.py")] + tex.LOOK
    if not every.exists() or every.stat().st_mtime < max(s.stat().st_mtime for s in sources):
        make_library(every)


def make_library(out):
    library = read("library.json")
    cards = library_cards(list(library), library, [])
    write(tex.fill({"title": "Every equation", "library": True, "symbols": [], "cards": cards, "roles": read("roles.json"), "basics": basics(cards, library)}), out)


def solved(items, uses, data, now):
    """Remember each problem that came out right, once. home/xp.py turns these into XP."""
    sys.path.insert(0, str(HERE.parent / "home"))
    from xp import same
    store = data / "solved.json"
    saved = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    for i in items:
        if i["status"] == "holds" and same(i["math"]) not in saved:
            saved[same(i["math"])] = {"first": now, "skill": (i.get("skill") or (uses or ["other math"])[0].replace("-", " ")).strip().lower(), "math": i["math"], "lesson": i.get("lesson")}
    temp = store.with_suffix(f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(store)


def collect(items, out, uses=None):
    """Keep everything on a check page that doesn't hold yet, for the weekly quiz. quiz/weekly.py reads it."""
    data = Path(os.environ.get("MATHLEET_DATA") or HERE.parent / "data")
    if out.resolve().parent != (data / "lessons").resolve():
        return   # an example or a test page is not the user's own work
    store = data / "review.json"
    saved = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    solved(items, uses, data, now)
    for i in items:
        if i["status"] in ("unclear", "open"):
            continue   # unread or unfinished work is neither a miss nor fixed
        old = saved.get(i["math"])
        if i["status"] != "holds":
            saved[i["math"]] = {"first": now, **(old or {}), "last": now, "status": i["status"], "lesson": i.get("lesson"), "spot": i.get("spot"), "note": i.get("note", ""), "held": None}
        elif old and not old.get("held"):
            old["held"] = now   # it was fixed, and still comes back once in the weekly quiz
    temp = store.with_suffix(".tmp")
    temp.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(store)


def main():
    args = sys.argv[1:]
    if args[:1] == ["--library"] and len(args) == 2:
        make_library(Path(args[1]))
        return print(Path(args[1]).resolve())
    need(len(args) == 2, __doc__)
    lesson, out = json.loads(Path(args[0]).read_text(encoding="utf-8")), Path(args[1])
    for item in lesson.get("work", {}).get("items", []):
        spot = item.get("spot") or {}
        if spot.get("math") and "$" not in spot["math"]:
            spot["math"] = f'$${spot["math"]}$$'
    contexts = read("contexts.json")["signs"]
    rows = key(lesson, lesson.get("words"))
    for item in lesson.get("work", {}).get("items", []):
        for hint in item.get("hints", []):
            hint["key"] = [w for w in key({k: v for k, v in hint.items() if k != "words"}, hint.get("words")) if w not in rows]
    prepare(lesson, read("library.json"))
    need(not lesson.get("back") or NAME.fullmatch(lesson["back"]), "back must be the name of a page")
    # Lean and the recordings take the longest, so they run while the rest is made.
    intro, pool, part = lesson.get("mistake") or lesson["answer"], ThreadPoolExecutor(2), lesson.get("lean") or {}
    asked = pool.submit(lean.check, "\n".join(line.get("code") or "" for line in part["lines"])) if part.get("lines") else None
    spoken = pool.submit(record_all, [intro["say"], *(s["say"] for s in lesson["steps"])])
    for s in lesson["symbols"]:
        s["tex"] = f"${s['tex']}$"
    lesson["latex"] = tex.plain(lesson.get("equation", "").replace("$", ""))
    for step in lesson["steps"]:
        step["latex"] = "\n".join(tex.plain(a) for a in re.findall(r"\$\$(.+?)\$\$", step.get("math", ""), re.S))
        step["rows"] = (step.pop("unfold") if step.get("unfold") else None)
    prepare_lean(lesson, asked)
    lesson["words"] = [[*row, contexts.get(row[0], [])] for row in rows]
    for item in lesson.get("work", {}).get("items", []):
        item["raw"] = item.get("spot", {}).get("math", "")
    for i in lesson.get("work", {}).get("items", []):   # each problem shows two places where it is used, from the page it opens
        page = out.parent / f"{i.get('lesson')}.json"
        about = json.loads(page.read_text(encoding="utf-8")) if page.is_file() else {}
        found = [*about.get("useful", {}).get("where", []), *(w for n in about.get("uses", []) for w in read("uses.json").get(n, {}).get("where", []))]
        i.setdefault("where", found[:2])
    lesson.pop("quiz", None)   # only the weekly quiz reads it: the page must not hold its answers
    plain_items = json.loads(json.dumps(lesson.get("work", {}).get("items", [])))
    lesson["tints"] = show_changes(lesson.get("work", {}).get("items", []))
    lesson = tex.fill(lesson)
    v = lesson["visual"]
    if v["type"] == "plot":
        query = [("f", c["expr"].replace("**", "^").replace("log(", "ln(")) for c in v["curves"]] + [("x", f"{v['x'][0]},{v['x'][1]}")]
        query += [("area", f"{m['from']},{m['to']}") for m in v["marks"] if m["kind"] == "area"][:1]
        page = HERE.parent / "graph" / "graph.html"
        lesson["graph"] = urllib.parse.quote(os.path.relpath(page, out.resolve().parent)) + "#" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)
    if lesson.get("work"):
        items = lesson["work"].pop("items")
        collect(plain_items, out, lesson.get("uses"))
        lesson["work"]["html"] = "".join(problem_card(i, lesson["steps"], n, out.parent if lesson.get("brief") else None) for n, i in enumerate(items, 1))
        lesson["work"]["list"] = [{"math": i["math"], "status": i["status"], "mark": STATUS[i["status"]], "here": bool(i.get("here"))} for i in items]
    lesson["audio"] = spoken.result()
    setting = Path(os.environ.get("MATHLEET_DATA") or HERE.parent / "data") / "voice"
    lesson["voiceOn"] = not setting.exists() or setting.read_text().strip() != "off"
    write(lesson, out)
    every = out.with_name("library.html")   # every equation is one click away from any page
    ensure_library(every)
    print(out.resolve())


if __name__ == "__main__":
    main()
