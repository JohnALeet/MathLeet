"""The moves math is made of, worked out here so a page can't get them wrong.

  swap      one boxed piece of an expression is replaced, and everything outside the box stays the same
  collapse  a logic statement is worked out from the inside: each finished piece turns into T or F in place
  unfold    one sign such as a sum is opened into its terms, with the running total
  clock     arithmetic mod n as steps around a clock. If n is a product of two primes, also how each residue splits between them
"""
import math
import re
from html import escape, unescape

KINDS = {   # how the piece changes
    "compress": ["Compressed", "a whole chunk gets a one-letter name. Its value doesn't change"],
    "expand": ["Opened up", "the short name is swapped for what it stands for"],
    "evaluate": ["Worked out", "the piece is worked out, and its value takes its place"],
    "plug in": ["Plugged in", "a letter is swapped for its value, everywhere it appears"],
    "rewrite": ["Rewritten", "an equal thing takes its place"],
    "cancel": ["Cancelled", "the pieces undo each other, so they can go"],
}


def need(ok, why):
    if not ok:
        raise SystemExit(why)


def boxes(source):
    r"""Split off every \x{...}: what is outside, with a □ in each place, and the pieces."""
    outside, inside, at = "", [], 0
    for m in re.finditer(r"\\x\{", source):
        if m.start() < at:
            continue   # a box inside a box
        depth, end = 1, m.end()
        while depth:
            need(end < len(source), f"a \\x{{ is never closed: {source}")
            if source[end - 1] != "\\":
                depth += {"{": 1, "}": -1}.get(source[end], 0)
            end += 1
        outside += source[at:m.start()] + "□"
        inside.append(source[m.end():end - 1])
        at = end
    return outside + source[at:], inside


def swap(s, where):
    need(s.get("before") and s.get("after") and s.get("legal"), f"{where}: a swap needs before, after and legal (why it is allowed)")
    need(s.get("kind") in KINDS, f"{where}: a swap's kind is one of {', '.join(KINDS)}")
    clean = lambda t: re.sub(r"\\p\{[\w:-]+\}|[\s$]|\\[,;! ]", "", t)
    (a, old), (b, new) = boxes(clean(s["before"])), boxes(clean(s["after"]))
    need(old and new, f"{where}: box the piece that changes with \\x{{...}} in both before and after")
    need(a == b or s.get("also"), f"{where}: something outside the box changed too:\n  {a}\n  {b}\nBox it, split the swap in two, or say what else happened (also)")
    s["verb"], s["about"] = KINDS[s["kind"]]
    return s


def pieces(s):
    """What each boxed piece was and what it turned into: [(before, after), ...], each once."""
    old, new = boxes(s["before"].replace("$", ""))[1], boxes(s["after"].replace("$", ""))[1]
    strip = lambda t: "$" + t.replace("\\x{", "{").strip() + "$"
    if len(old) != len(new):
        old, new = [r" ,\ ".join(old)], [r" ,\ ".join(new)]
    return list(dict.fromkeys((strip(a), strip(b)) for a, b in zip(old, new)))


# ---------- logic ----------
RANK = {"↔": 1, "→": 2, "∨": 3, "∧": 4, "¬": 5}
SIGN = {"↔": r"\leftrightarrow", "→": r"\to", "∨": r"\lor", "∧": r"\land", "¬": r"\lnot"}
SAME = {"<->": "↔", "->": "→", "|": "∨", "&": "∧", "~": "¬"}


class Spot:
    """Where a value has just landed."""
    def __init__(self, value):
        self.value = value


def parse(text):
    for a, b in SAME.items():
        text = text.replace(a, b)
    tokens, at = re.findall(r"[↔→∨∧¬()]|[A-Za-z]\w*", text), 0
    need("".join(tokens) == re.sub(r"\s", "", text), f"logic I can't read: {text}")

    def part(level):
        nonlocal at
        need(at < len(tokens), f"the statement stops too early: {text}")
        if level == 5:
            t = tokens[at]
            at += 1
            if t == "¬":
                return ("¬", part(5))
            if t == "(":
                inside = part(1)
                need(at < len(tokens) and tokens[at] == ")", f"a ( is never closed: {text}")
                at += 1
                return inside
            need(t[0].isalpha(), f"logic I can't read near {t}: {text}")
            return {"T": True, "F": False}.get(t, t)
        left = part(level + 1)
        while at < len(tokens) and RANK.get(tokens[at]) == level:
            op = tokens[at]
            at += 1
            if op == "→":
                return (op, left, part(level))   # p → q → r means p → (q → r)
            left = (op, left, part(level + 1))
        return left

    tree = part(1)
    need(at == len(tokens), f"logic I can't read near {tokens[at] if at < len(tokens) else ''}: {text}")
    return tree


def written(n, mark=None, plug=None, inner=False):
    """The statement as LaTeX. mark boxes that one part; plug boxes every letter, as its value if plug has one."""
    if isinstance(n, Spot):
        return f"\\x{{{written(n.value)}}}"
    if isinstance(n, bool):
        return r"\mathrm{T}" if n else r"\mathrm{F}"
    if isinstance(n, str):
        return n if plug is None else f"\\x{{{written(plug.get(n, n))}}}"
    if n[0] == "¬":
        out = SIGN["¬"] + " " + written(n[1], mark, plug, True)
    else:
        out = f"{written(n[1], mark, plug, True)} {SIGN[n[0]]} {written(n[2], mark, plug, True)}"
        out = f"({out})" if inner else out
    return f"\\x{{{out}}}" if n is mark else out


def decide(op, a, b=None):
    tf = lambda v: "T" if v else "F"
    if op == "¬":
        return not a, f"“not” flips it: {tf(a)} turns into {tf(not a)}"
    if op == "∧":
        return a and b, "“and” needs both to be true, and they are" if a and b else "“and” needs both to be true, and " + ("neither is" if a == b else "one is false")
    if op == "∨":
        return a or b, "“or” needs at least one to be true, and " + ("there is one" if a or b else "there is none")
    if op == "→":
        return not a or b, "“if … then” is only false when a true start has a false end. " + (
            "This one starts false, so the promise can't be broken" if not a else "Here the end is true, so the promise is kept" if b else "That is exactly what this is")
    return a == b, "“exactly when” is true if both sides match, and " + ("they do" if a == b else "they don't")


def change(n, how):
    """The same statement with how() applied to its smallest parts."""
    return tuple([n[0], *(change(x, how) for x in n[1:])]) if isinstance(n, tuple) else how(n)


def collapse(spec):
    """Every swap from the full statement down to one T or F, innermost part first."""
    tree, given, letters = parse(spec["logic"]), {k: v in (True, "T") for k, v in spec["given"].items()}, []
    change(tree, lambda x: letters.append(x) if isinstance(x, str) else None)
    need(set(letters) <= set(given), f"no value is given for {', '.join(sorted(set(letters) - set(given)))}")
    out = [{"kind": "plug in", "before": f"$${written(tree, plug={})}$$", "after": f"$${written(tree, plug=given)}$$",
            "legal": "each letter stands for a statement, and we know whether it is true. The letter and its value are the same thing here"}] if letters else []
    tree = change(tree, lambda x: given.get(x, x) if isinstance(x, str) else x)
    while isinstance(tree, tuple):
        ready = []

        def look(n, depth):
            if isinstance(n, tuple):
                if all(isinstance(x, bool) for x in n[1:]):
                    ready.append((depth, n))
                for x in n[1:]:
                    look(x, depth + 1)

        look(tree, 0)
        target = max(ready, key=lambda r: r[0])[1]
        value, why = decide(*target)
        before = written(tree, mark=target)
        put = lambda n: Spot(value) if n is target else tuple([n[0], *map(put, n[1:])]) if isinstance(n, tuple) else n
        tree = put(tree)
        out.append({"kind": "evaluate", "before": f"$${before}$$", "after": f"$${written(tree)}$$", "legal": why})
        settle = lambda x: x.value if isinstance(x, Spot) else x
        tree = change(tree, settle) if isinstance(tree, tuple) else settle(tree)
    return out, tree


# ---------- sums ----------
def unfold(spec, value):
    """Rows of (counter, term, value, running total). value(expr, letter, n) works out one term."""
    for part in ("sign", "index", "from", "to", "term", "show"):
        need(part in spec, f"an unfold needs {part}")
    times, rows = spec.get("op") == "×", []
    need(0 <= spec["to"] - spec["from"] < 40, "unfold between 1 and 40 terms")
    total = 1.0 if times else 0.0
    for n in range(spec["from"], spec["to"] + 1):
        v = value(spec["term"], spec["index"], n)
        need(v is not None, f"term {n} is undefined")
        total = total * v if times else total + v
        rows.append({"n": n, "tex": "$" + spec["show"].replace("#", f"{{{n}}}") + "$", "value": v, "total": total})
    join = r" \cdot " if times else " + "
    first = [r["tex"].strip("$") for r in rows[:4]]
    more = [r"\cdots"] if spec.get("infinite") or len(rows) > 4 else []
    spec.update(rows=rows, written="$$" + join.join([*first, *more]) + "$$", sign=f"$${spec['sign']}$$")
    return spec


# ---------- clocks ----------
def factors(n):
    out, d = [], 2
    while d * d <= n:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1
    return out + ([n] if n > 1 else [])


def element(r, n, pair):
    """What one residue is made of: the numbers in its class, how it splits, and whether it can be undone."""
    g = math.gcd(r, n)
    about = {"r": r, "class": [r - 2 * n, r - n, r, r + n, r + 2 * n], "inverse": pow(r, -1, n) if g == 1 else None, "parts": [r % f for f in pair]}
    if r == 0:
        about["says"] = f"0 holds every factor of ${n}$. Nothing times 0 gives 1, so it can't be undone."
    elif g == 1:
        about["says"] = f"${r}$ shares no factor with ${n}$, so multiplying by it can be undone: ${r} \\cdot {about['inverse']} = {r * about['inverse']} \\equiv 1$."
    else:
        held = next((f for f in pair if r % f == 0), None)
        about["says"] = f"${r} = {r // g} \\cdot {g}$. It holds the factor ${g}$ of ${n}$, so multiplying by it can't be undone." + (f" In the mod ${held}$ part, it is just $0$." if held else "")
    return about


def clock(v):
    n = v["mod"]
    need(isinstance(n, int) and 2 <= n <= 5000, "a clock needs a mod from 2 to 5000")
    split = factors(n)
    pair = split if len(split) == 2 and split[0] != split[1] else []   # a product of two different primes
    v["pair"], v["prime"], v["factors"] = pair, len(split) == 1, split
    play = []
    for m in v.setdefault("moves", []):
        a, b, op = m["a"], m["b"], m["op"]
        need(op in ("+", "−", "×", "^") and 0 <= a < n and b >= 0, f"a clock move is a + − × ^ b, with a on the clock and b not negative: {m}")
        need(op != "^" or b <= 60, "a power this large needs repeated squaring: show it as several moves")
        whole = {"+": a + b, "−": a - b, "×": a * b, "^": a ** b}[op]
        turns, lands = divmod(whole, n)
        m.update(whole=whole, turns=turns, lands=lands)
        # Where the hand goes, in steps from 0. Multiplying takes the same hop b times.
        m["path"] = [a, whole] if op in ("+", "−") else [a * k for k in range(b + 1)] if op == "×" and b <= 12 and whole <= 6 * n else [lands]
        shown = f"{a}^{{{b}}}" if op == "^" else f"{a} {({'×': chr(92) + 'cdot', '−': '-'}).get(op, op)} {b}"
        m["math"] = f"$${shown} = {whole} = {turns if turns >= 0 else f'({turns})'} \\cdot {n} + {lands} \\equiv {lands} \\pmod{{{n}}}$$"
        around = "Past 0 " + ({1: "once", 2: "twice"}.get(abs(turns)) or f"{abs(turns)} times") + (", going backwards" if turns < 0 else "")
        m["says"] = f"{around if turns else 'It never passes 0'}, landing on {lands}."
        play += [a, *([b % n] if op == "×" else []), lands]
    for mark in v.setdefault("marks", []):
        if isinstance(mark["at"], int):
            need(0 <= mark["at"] < n, f"{mark['at']} is not on a clock of {n}")
            play.append(mark["at"])
        else:
            need(mark["at"] in ("size", *(("p", "q") if pair else ())), f"a clock mark goes at a number, at size, or at p or q if the mod is a product of two primes: {mark}")
    v["play"] = [element(r, n, pair) for r in dict.fromkeys(play)]
    if pair and pair[0] <= 12 and pair[1] <= 30:
        p, q = pair
        v["grid"] = [[next(r for r in range(n) if r % p == i and r % q == j) for j in range(q)] for i in range(p)]
    v["kinds"] = ["zero" if r == 0 else "unit" if math.gcd(r, n) == 1 else "p" if pair and r % pair[0] == 0 else "q" if pair else "shares" for r in range(n)]
    return v


# ---------- from one written line to the next ----------
TAKES = {"frac": 2, "dfrac": 2, "tfrac": 2, "binom": 2, "sqrt": 1, "mathrm": 1, "mathbf": 1, "mathbb": 1, "operatorname": 1, "overline": 1, "vec": 1, "hat": 1, "bar": 1}
RELATE = {"=", "<", ">", "\\le", "\\ge", "\\leq", "\\geq", "\\ne", "\\neq", "\\to", "\\implies", "\\Rightarrow", "\\iff", "\\equiv"}
MOST = 4   # more pieces than this isn't one step: it is a new line


class Piece(str):
    """One piece of a line. gap is the space written after it, which doesn't count when lines are compared."""
    gap = ""


def atoms(source):
    r"""The pieces of a line that can be boxed whole: a number, a letter with its powers, a fraction, \left( to \right). None when the line can't be split safely."""
    if "\\boxed" in source:
        return None   # a symbol nobody could read
    tokens = re.findall(r"\\[A-Za-z]+|\\.|\d+(?:\.\d+)?|[^\s]", source)
    at = 0

    def group():
        nonlocal at
        if at >= len(tokens):
            raise ValueError
        if tokens[at] != "{":
            if tokens[at][0].isdigit() and len(tokens[at]) > 1:   # \\frac12 is one half, and x^12 is x¹2
                tokens[at:at + 1] = [tokens[at][0], tokens[at][1:]]
            return one()
        depth, start = 0, at
        while True:
            if at >= len(tokens):
                raise ValueError
            depth += {"{": 1, "}": -1}.get(tokens[at], 0)
            at += 1
            if not depth:
                return joined(tokens[start:at])

    def one():
        nonlocal at
        t = tokens[at]
        if t in ("}", "&", "^", "_", "\\\\", "\\right", "\\begin", "\\text", ")", "\\x", "\\p", "\\boxed", "\\htmlData", "\\tag", "\\label"):
            raise ValueError
        if t == "{":
            return group()
        at += 1
        if t == "(":
            depth, start = 1, at - 1
            while depth:
                if at >= len(tokens):
                    raise ValueError
                depth += {"(": 1, ")": -1}.get(tokens[at], 0)
                at += 1
            return joined(tokens[start:at])
        if t == "\\left":
            depth, start = 1, at - 1
            while depth:
                if at >= len(tokens):
                    raise ValueError
                depth += {"\\left": 1, "\\right": -1}.get(tokens[at], 0)
                at += 1
            at += 1   # the sign after \right
            return joined(tokens[start:at])
        if t[1:] in TAKES and t[0] == "\\":
            option = ""
            if t == "\\sqrt" and at < len(tokens) and tokens[at] == "[":
                while tokens[at] != "]":
                    option += tokens[at]
                    at += 1
                option += "]"
                at += 1
            return t + option + "".join(p if p.startswith("{") else "{" + p + "}" for p in (group() for _ in range(TAKES[t[1:]])))
        return t

    def joined(some):
        return "".join(t + (" " if re.fullmatch(r"\\[A-Za-z]+", t) else "") for t in some)

    out = []
    try:
        while at < len(tokens):
            if tokens[at] in ("\\,", "\\;", "\\!", "\\:", "\\ ", "\\quad", "\\qquad", "\\displaystyle"):
                if out:
                    out[-1].gap += tokens[at] + " "
                at += 1
                continue
            piece = one()
            while at < len(tokens) and tokens[at] in ("^", "_", "'"):
                sign = tokens[at]
                at += 1
                if sign == "'":
                    piece += "'"
                else:
                    raised = group()
                    piece += sign + (raised if raised.startswith("{") else "{" + raised + "}")
            out.append(Piece(piece))
    except (ValueError, IndexError):
        return None
    return out


def terms(line):
    """The sides of a line and the relations between them. A side is a list of (sign, body): terms with their sign, or a connective by itself."""
    sides, relations = [[]], []
    show = lambda some: " ".join(f"{x} {getattr(x, 'gap', '')}".strip() for x in some)
    sign, body = "", []

    def close():
        nonlocal sign, body
        if body:
            sides[-1].append((sign, show(body)))
        elif sign:
            raise ValueError
        sign, body = "", []

    for x in line:
        if x in RELATE:
            close()
            relations.append(str(x))
            sides.append([])
        elif x in ("+", "-") and (body or not sides[-1] or sides[-1][-1][0] == "·"):
            close()
            sign = str(x)
        elif x in ("\\lor", "\\land", ","):
            close()
            sides[-1].append(("·", str(x)))
        else:
            body.append(x)
    close()
    return sides, relations


def between(before, after):
    r"""What changed from one written line to the next: (the next line with each new piece in \x{...}, [{"was", "now", "crossed"}, ...]), or None when there is nothing useful to show.
    Whole terms are compared, one side at a time. It looks only at what is written, and never says whether the change is right."""
    from difflib import SequenceMatcher
    inner = [re.fullmatch(r"\s*\$\$?([^$]+)\$\$?\s*", t) for t in (before, after)]
    if not all(inner):
        return None   # words, or math in between words
    a, b = (atoms(unescape(m[1])) for m in inner)   # written lines are escaped for the page
    if not a or not b or a == b:
        return None
    try:
        (old, joins), (new, same) = terms(a), terms(b)
    except ValueError:
        return None
    if joins != same or not all(old) or not all(new):
        return None   # another kind of statement, so there is no piece by piece
    plain = lambda side: [("" if s == "+" and not i else s or ("" if not i else "+"), x) for i, (s, x) in enumerate(side)]
    old, new = [plain(s) for s in old], [plain(s) for s in new]
    signed = lambda t: (t[0] or "+", t[1])
    write = lambda some, first: " ".join(x if s == "·" else f"{s} {x}".strip() if s != "+" or not (first and not i) else x for i, (s, x) in enumerate(some))
    changes, kept = [], 0   # side, old terms, new terms, where the new ones start
    for n, (x, y) in enumerate(zip(old, new)):
        for what, i, j, k, m in SequenceMatcher(None, [*map(signed, x)], [*map(signed, y)], autojunk=False).get_opcodes():
            if what == "equal":
                kept += j - i
            else:
                changes.append([n, x[i:j], y[k:m], k])
    if not changes or len(changes) > MOST or not kept and (not joins or max(map(len, old + new)) > 2) or any(s == "·" for c in changes for s, _ in c[1] + c[2]):
        return None
    pairs, boxed = [], {}
    empty = lambda some: [*map(signed, some)] in ([], [("+", "0")])
    for c in changes:   # a term that left one side and landed on another with the opposite sign
        if empty(c[1]) and len(c[2]) == 1:
            s, x = signed(c[2][0])
            c.append(next((g for g in changes if g[0] != c[0] and empty(g[2]) and [("+" if s == "-" else "-", x)] == [*map(signed, g[1])]), None))
    taken = [c[4] for c in changes if len(c) > 4 and c[4]]
    for c in changes:
        n, was, now, k = c[:4]
        if any(c is g for g in taken):
            continue
        crossed = c[4] if len(c) > 4 else None
        if now:
            boxed[n, k] = len(now)
        pairs.append({"was": f"${write(crossed[1] if crossed else was, not crossed)}$" if crossed or was else "", "now": f"${write(now, not crossed and k == 0)}$" if now else "", "crossed": bool(crossed)})
    pairs.sort(key=lambda p: not p["now"])   # the numbers of the boxes come first, in the order they are read
    out = []
    for n, side in enumerate(new):
        out += [same[n - 1]] if n else []
        i = 0
        while i < len(side):
            many = boxed.get((n, i), 0)
            text = write(side[i:i + (many or 1)], i == 0)
            out.append(f"\\x{{{'{}' if text[0] in '+-' else ''}{text}}}" if many else text)
            i += many or 1
    wide, safe = "$$" if after.strip().startswith("$$") else "$", lambda s: escape(s, quote=False)
    return safe(wide + " ".join(out) + wide), [{**p, "was": safe(p["was"]), "now": safe(p["now"])} for p in pairs]
