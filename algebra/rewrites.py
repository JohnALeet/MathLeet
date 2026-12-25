#!/usr/bin/env python3
"""Two lines of algebra, the second made from the first: legal, legal only if, or not legal. Made endlessly, from a seed.

  rewrites.py --list         every kind of rewrite
  rewrites.py --show KIND    a few examples of one kind

Each line is a small tree. The LaTeX is written from it and the numbers are worked out from it, so the two can't differ.
Nothing leaves make() before check() has compared the lines with numbers. "Legal" is strict: the same value everywhere
and undefined at the same places, or for equations and inequalities the same solutions.
"""
import math
import random
import re
import sys
from fractions import Fraction as F
from itertools import product
from pathlib import Path

VERDICTS = ("legal", "if", "not")
SIGNS = {"=": "=", "<": r"\lt", ">": r"\gt", "<=": r"\le", ">=": r"\ge", "!=": r"\ne"}   # \lt, because a bare < could be read as HTML
TURNED = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}


class Undefined(Exception):
    pass


# ---------- lines as trees ----------
class E:
    def __init__(self, op, *args, box=0, plus=False):
        self.op, self.args, self.box, self.plus = op, args, box, plus

    def __add__(self, o): return E("+", *(self.args if self.op == "+" else (self,)), of(o))
    def __radd__(self, o): return of(o) + self
    def __sub__(self, o): return self + -of(o)
    def __rsub__(self, o): return of(o) - self
    def __neg__(self): return E("neg", self)
    def __mul__(self, o): return E("*", *(self.args if self.op == "*" else (self,)), of(o))
    def __rmul__(self, o): return of(o) * self
    def __truediv__(self, o): return E("/", self, of(o))
    def __rtruediv__(self, o): return of(o) / self
    def __pow__(self, o): return E("^", self, of(o))


def of(v):
    return v if isinstance(v, E) else E("neg", E("num", F(-v))) if v < 0 else E("num", F(v))


def var(name): return E("var", name)
def root(e): return E("root", of(e))
def size(e): return E("abs", of(e))
def log(base, e): return E("log", F(base), of(e))
def rel(op, a, b, box=0): return E(op, of(a), of(b), box=box)
def eq(a, b): return rel("=", a, b)
def either(a, b): return E("or", a, b)
def both(a, b): return E("and", a, b)
def B(n, e, plus=False): return E("box", of(e), box=n, plus=plus)   # piece n. plus: its + sign is inside the box


def co(k, e):
    """k times e, written the way people write it: x, not 1x."""
    return e if k == 1 else -e if k == -1 else -(-k * e) if k < 0 else k * e


def plus(e, k):
    return e if k == 0 else e + k


def bare(e):
    return bare(e.args[0]) if e.op == "box" else e


def write(e):
    """The LaTeX of a line, with \\x{...} around each piece."""
    return tidy(_write(e))


def tidy(s):
    return re.sub(r" {2,}", " ", s).strip()


def _write(e, wrap=False):
    if e.op == "box":
        return r"\x{" + _write(e.args[0], wrap) + "}"
    s = _plain(e)
    return rf"\left({s}\right)" if wrap else s


def _plain(e):
    op, a = e.op, e.args
    if op == "num":
        return str(a[0]) if a[0].denominator == 1 else rf"\frac{{{a[0].numerator}}}{{{a[0].denominator}}}"
    if op == "var":
        return a[0]
    if op == "neg":
        return "-" + _write(a[0], bare(a[0]).op in ("+", "neg"))
    if op == "+":
        out = ""
        for i, t in enumerate(a):
            inner = bare(t)
            if t.op == "box" and (inner.op == "neg" or t.plus):   # the sign belongs to the piece
                out += r" \x{" + ("{}" if i else "") + ("" if inner.op == "neg" else "+") + _write(t.args[0]) + "}"
            elif i and inner.op == "+" and bare(inner.args[0]).op == "neg":
                out += r" \x{{}" + _write(inner) + "}"
            elif i and inner.op == "neg":
                out += " - " + _write(t)[1:]
            else:
                out += (" + " if i else "") + _write(t)
        return out
    if op == "*":
        out = ""
        for i, t in enumerate(a):
            inner, before = bare(t), bare(a[i - 1]) if i else None
            start = inner
            while start.op in ("^", "*"):
                start = bare(start.args[0])
            dot = i and (start.op in ("num", "/") or before.op in ("/", "log"))
            out += (r" \cdot " if dot else " " if i else "") + _write(t, inner.op == "+" or (inner.op == "neg" and i > 0))
        return out
    if op == "/":
        return rf"\frac{{{_write(a[0])}}}{{{_write(a[1])}}}"
    if op == "over":   # a division sign, with fractions on both sides
        return rf"{_write(a[0])} \div {_write(a[1])}"
    if op == "^":
        return _write(a[0], bare(a[0]).op in ("+", "neg", "*", "/", "^", "log")) + "^{" + _write(a[1]) + "}"
    if op == "root":
        return rf"\sqrt{{{_write(a[0])}}}"
    if op == "abs":
        return rf"\left|{_write(a[0])}\right|"
    if op == "log":
        return rf"\log_{{{a[0]}}} " + _write(a[1], bare(a[1]).op != "var")
    if op in SIGNS:
        sign = rf"\;\x{{{SIGNS[op]}}}\;" if e.box else SIGNS[op]
        return f"{_write(a[0])} {sign} {_write(a[1])}"
    if op == "between":
        return rf"{_write(a[0])} \lt {_write(a[1])} \lt {_write(a[2])}"
    if op in ("or", "and"):
        return rf"{_write(a[0])} \;\text{{ {op} }}\; {_write(a[1])}"
    if op == "with":
        return rf"{_write(a[0])} \quad\text{{with }} {_write(a[1])}"
    raise ValueError(op)


def pieces(e):
    """The piece numbers in the order they are written."""
    if not isinstance(e, E):
        return []
    parts = [pieces(x) for x in e.args]
    if e.op in SIGNS:
        return parts[0] + ([e.box] if e.box else []) + parts[1]
    return ([e.box] if e.op == "box" else []) + sum(parts, [])


def names(e):
    if not isinstance(e, E):
        return set()
    if e.op == "var":
        return {e.args[0]}
    if e.op == "with":   # its letter has a value already
        return (names(e.args[0]) | names(e.args[1].args[1])) - names(e.args[1].args[0])
    return set().union(*map(names, e.args))


# ---------- working lines out ----------
def same(a, b):
    return a == b if isinstance(a, F) and isinstance(b, F) else math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def value(e, at):
    """Exact when it can be, a decimal when it can't. Undefined is raised, never guessed."""
    op, a = e.op, e.args
    if op == "num":
        return a[0]
    if op == "var":
        return at[a[0]]
    if op == "box":
        return value(a[0], at)
    if op == "with":
        return value(a[0], {**at, a[1].args[0].args[0]: value(a[1].args[1], at)})
    if op == "log":
        v = value(a[1], at)
        if v <= 0:
            raise Undefined
        n = round(math.log(v, a[0]))
        return F(n) if v == a[0] ** n else math.log(v, a[0])
    v = [value(x, at) for x in a]
    if op == "+":
        return sum(v)
    if op == "neg":
        return -v[0]
    if op == "*":
        return math.prod(v)
    if op in ("/", "over"):
        if v[1] == 0:
            raise Undefined
        return v[0] / v[1]
    if op == "^":   # only whole exponents are ever made
        if v[0] == 0 and v[1] <= 0:
            raise Undefined
        return v[0] ** int(v[1])
    if op == "abs":
        return abs(v[0])
    if op == "root":
        if v[0] < 0:
            raise Undefined
        if isinstance(v[0], F):
            top, low = math.isqrt(v[0].numerator), math.isqrt(v[0].denominator)
            if F(top, low) ** 2 == v[0]:
                return F(top, low)
        return math.sqrt(v[0])
    raise ValueError(op)


def is_line(e):
    """An equation or inequality, which is true or false, and not an expression, which has a value."""
    return e.op in SIGNS or e.op in ("or", "and", "between")


def holds(e, at):
    if e.op == "or":
        return any(holds(x, at) for x in e.args)
    if e.op == "and":
        return all(holds(x, at) for x in e.args)
    try:
        v = [value(x, at) for x in e.args]
    except Undefined:
        return False
    if e.op == "between":
        return v[0] < v[1] < v[2]
    equal = same(*v)
    return {"=": equal, "!=": not equal, "<": v[0] < v[1] and not equal, ">": v[0] > v[1] and not equal, "<=": v[0] < v[1] or equal, ">=": v[0] > v[1] or equal}[e.op]


def result(e, at):
    """True or false for a line, a number or None (undefined) for an expression."""
    if is_line(e):
        return holds(e, at)
    try:
        return value(e, at)
    except Undefined:
        return None


def agree(a, b, at):
    u, v = result(a, at), result(b, at)
    return u is v if None in (u, v) or isinstance(u, bool) else same(u, v)


def crossings(e, name):
    """Where the two sides are equal, exactly, when their difference is a line or a parabola."""
    if e.op in ("or", "and"):
        return [r for x in e.args for r in crossings(x, name)]
    if e.op == "between":
        return [r for i in (0, 2) for r in crossings(eq(e.args[1], e.args[i]), name)]
    if e.op not in SIGNS:
        return []
    try:
        f = [value(e.args[0], {name: F(t)}) - value(e.args[1], {name: F(t)}) for t in (30, 31, 32, 33, 35)]   # far from the holes
    except Undefined:
        return []
    if not all(isinstance(v, F) for v in f):
        return []
    a = (f[2] - 2 * f[1] + f[0]) / 2
    b = f[1] - f[0] - a * 61
    c = f[0] - a * 900 - b * 30
    if any(a * t * t + b * t + c != v for t, v in ((33, f[3]), (35, f[4]))):
        return []
    if a == 0:
        return [-c / b] if b else []
    d = b * b - 4 * a * c
    if d < 0:
        return []
    r = value(root(E("num", d)), {})
    return [(-b - r) / (2 * a), (-b + r) / (2 * a)]


ONE = [F(n, 2) for n in range(-30, 31)] + [F(n) for n in (16, 25, 27, 32, 36, 49, 64, 81, 100, 128, 256, 512, 1000)] + [F(1, 3), F(1, 4), F(1, 8), F(1, 9), F(1, 10)]
TWO = [F(n) for n in (-9, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 8, 9, 10, 16)] + [F(1, 2)]


def places(*lines):
    """Where lines get compared: many ordinary numbers, and every exact crossing of each line."""
    letters = sorted(set().union(*map(names, lines)))
    if len(letters) != 1:
        return [dict(zip(letters, v)) for v in product(TWO, repeat=len(letters))]
    found = [r for e in lines for r in crossings(e, letters[0])]
    near = [r + d for r in found for d in (F(-1, 100), F(1, 100)) if isinstance(r, F)]
    return [{letters[0]: v} for v in dict.fromkeys(ONE + found + near)]


def neat(at, *results):
    """How awkward a number test is to do by hand. Small is good."""
    cost = 0
    for v in at.values():
        cost += 1000 if not isinstance(v, F) else abs(v - 3) + (v < 0) * 15 + (v == 0) * 25 + (v == 1) * 5 + (v.denominator > 1) * 40
    for v in results:
        cost += 60 if v is None else 0 if isinstance(v, bool) else 200 if not isinstance(v, F) else (v.denominator > 1) * 25 + min(abs(v), 2000) / 250
    return float(cost)


def edge(e, at):
    """An inequality whose two sides are equal here: true, but an odd first example."""
    return e.op in TURNED and not holds(rel("!=", *e.args), at)


def number(v):
    return v.numerator if isinstance(v, F) and v.denominator == 1 else str(v) if isinstance(v, F) else round(v, 3)


def show(v):
    return _plain(E("num", v)) if isinstance(v, F) and v >= 0 else "-" + _plain(E("num", -v)) if isinstance(v, F) else f"{v:.2f}"


def trial(before, after):
    """The easiest number that makes the two lines differ."""
    apart = [at for at in places(before, after) if not agree(before, after, at)]
    if not apart:
        return None
    line = is_line(before)
    # For lines, best is a number that works in the first and not in the second, and not right at the edge.
    at = min(apart, key=lambda p: (line and not holds(before, p), 30 * edge(before, p) + neat(p, *([] if line else [result(before, p), result(after, p)]))))
    out = {"at": {k: number(v) for k, v in at.items()}}
    where = " and ".join(f"${k} = {show(v)}$" for k, v in at.items())
    if not line:
        u, v = result(before, at), result(after, at)
        says = lambda w: "has no value" if w is None else f"gives ${show(w)}$" if isinstance(w, F) else f"gives about ${show(w)}$"
        return {**out, "left": None if u is None else number(u), "right": None if v is None else number(v),
                "text": f"{f'Try {where}' if at else 'Work out both lines'}: the first line {says(u)}, the second {says(v)}."}
    good, bad, other = ("first", "second", after) if holds(before, at) else ("second", "first", before)
    try:
        sides = [value(x, at) for x in other.args] if other.op in SIGNS else None
        end = f"the {bad} line becomes ${show(sides[0])} {SIGNS[other.op]} {show(sides[1])}$, which is false" if sides else f"it doesn’t fit the {bad} line"
        end = end if not sides or all(isinstance(s, F) for s in sides) else f"it doesn’t fit the {bad} line"
    except Undefined:
        sides, end = None, f"the {bad} line has no value there"
    return {**out, "left": number(sides[0]) if sides else None, "right": number(sides[1]) if sides else None, "fails": bad,
            "text": f"Try {where}: it {'solves' if before.op == '=' else 'fits'} the {good} line, but {end}."}


def check(d, verdict):
    """Does the item really have this verdict? Worked out with numbers."""
    b, a = d["before"], d["after"]
    spots = places(b, a, *([d["if"]] if d.get("if") else []))
    differ = [at for at in spots if not agree(b, a, at)]
    if verdict == "legal":
        return not differ
    if verdict == "not":
        return bool(differ) and all(agree(b, d["fixed"], at) for at in places(b, a, d["fixed"]))
    return bool(differ) and not any(holds(d["if"], at) for at in differ)


# ---------- the kinds ----------
KINDS, MAKERS, OTHERS, CAN = {}, {}, {}, {}


def kind(id, group, name, rule, others, can="legal not"):
    """others: rules to offer beside this one. Each is a different rule, so only one choice is ever right."""
    def add(make):
        KINDS[id], MAKERS[id], OTHERS[id], CAN[id] = {"name": name, "rule": rule, "group": group}, make, others.split(), can.split()
        return make
    return add


def unbox(e):
    return e if not isinstance(e, E) else unbox(e.args[0]) if e.op == "box" else E(e.op, *map(unbox, e.args))


def T(e):   # inside a sentence nothing is boxed
    return f"${write(unbox(e))}$" if isinstance(e, E) else f"${show(F(e))}$"


def item(before, after, why, fixed=None, cond=None):
    return {"before": before, "after": after, "why": why, "fixed": fixed, "if": cond}


def letter(r):
    return var(r.choice("xxxyt"))


def pick(r, low, high, *without):
    return r.choice([n for n in range(low, high + 1) if n not in without])


# Both sides
@kind("both-add", "Both sides", "Adding or subtracting on both sides", "Add or subtract the same thing on both sides.", "both-divide zero-product like-terms minus-parens cross-multiply")
def _(r, verdict):
    x, k, a = letter(r), pick(r, 2, 9), pick(r, 2, 9)
    if r.random() < .5:
        c = k * pick(r, 1, 9) + a
        good, bad = eq(k * x, of(c) + B(1, -a)), eq(k * x, of(c) + B(1, a, True))
        before, moved, back = eq(k * x + B(1, a, True), c), f"$+{a}$", f"$-{a}$"
        to, side = T(a), ("left", "right")
    else:
        j = pick(r, 2, 9, k)
        k, j = max(k, j) + 1, min(k, j)
        c = a + (k - j) * pick(r, 1, 6)
        before = eq(k * x + a, B(1, co(j, x)) + c)
        good, bad = eq(k * x + B(1, -co(j, x)) + a, c), eq(k * x + B(1, co(j, x), True) + a, c)
        to, side = T(co(j, x)), ("right", "left")
        moved, back = f"$+{write(co(j, x))}$", f"$-{write(co(j, x))}$"
    if verdict == "legal":
        return item(before, good, f"Subtract {to} from both sides. It disappears on the {side[0]} and shows up as {back} on the {side[1]}.")
    return item(before, bad, f"To remove {to} from the {side[0]} you subtract it on both sides, so the {side[1]} gets {back}, not {moved}.", good)


@kind("both-divide", "Both sides", "Dividing both sides by a number", "Divide every term on both sides by the same number, which is not 0.", "both-add flip-sign power-of-sum reciprocal like-terms")
def _(r, verdict):
    x, k, m = letter(r), pick(r, 2, 9), pick(r, 2, 9)
    c = m + pick(r, 1, 8)
    before = eq(B(1, k * x) + B(2, k * m), B(3, k * c))
    good, bad = eq(B(1, x) + B(2, m), B(3, c)), eq(B(1, x) + B(2, k * m), B(3, c))
    if verdict == "legal":
        return item(before, good, f"Every term was divided by {T(k)}, on both sides. That number is not 0, so the solutions stay the same.")
    return item(before, bad, f"Dividing by {T(k)} has to reach every term. Here {T(k * m)} was left as it was, but it becomes {T(m)}.", good)


@kind("divide-letter", "Both sides", "Dividing by something with a letter", "Divide every term by the same thing, and only when that thing can’t be 0.", "both-add power-of-sum root-both-sides flip-sign", "legal if not")
def _(r, verdict):
    x, c = letter(r), pick(r, 2, 9)
    if verdict == "legal":
        q = x ** 2 + pick(r, 1, 9)
        return item(eq(B(1, x) * B(2, q), B(3, c) * B(2, q)), eq(B(1, x), B(3, c)),
                    f"Both sides were divided by {T(q)}. A square is never negative, so {T(q)} is never 0 and no solution is lost.")
    if verdict == "not":
        m = pick(r, 2, 6, c)
        return item(eq(B(1, x ** 2) + B(2, m * x), B(3, c * x)), eq(B(1, x) + B(2, m * x), B(3, c)),
                    f"{T(m * x)} was not divided by {T(x)}, and {T(x)} could be 0. It is safer to subtract {T(c * x)} and keep every solution.",
                    eq(B(1, x ** 2) + B(2, m * x) + B(3, -(c * x)), 0))
    if r.random() < .5:
        return item(eq(B(1, x ** 2), B(2, c * x)), eq(B(1, x), B(2, c)),
                    f"Both sides were divided by {T(x)}, which could be 0. ${write(x)} = 0$ solves the first line and gets lost.", cond=rel("!=", x, 0))
    p, q = pick(r, 1, 9), pick(r, 1, 9)
    return item(eq(B(1, x - p) * B(2, x + q), B(3, c) * B(1, x - p)), eq(B(2, x + q), B(3, c)),
                f"Both sides were divided by {T(x - p)}, which is 0 when ${write(x)} = {p}$. That solution of the first line gets lost.", cond=rel("!=", x, p))


# Parentheses and signs
SIGN = "Parentheses and signs"


@kind("distribute", SIGN, "Multiplying into parentheses", "What stands in front multiplies every term inside: $a(b + c) = ab + ac$.", "like-terms power-of-sum both-add power-of-product")
def _(r, verdict):
    x, k, m, j, s = letter(r), pick(r, 2, 9), pick(r, 2, 9), pick(r, 1, 4), r.choice((1, -1))
    before = k * (B(1, co(j, x)) + B(2, s * m))
    good, bad = B(1, k * j * x) + B(2, s * k * m), B(1, k * j * x) + B(2, s * m)
    if verdict == "legal":
        return item(before, good, f"{T(k)} multiplies both terms inside: {T(co(j, x))} becomes {T(k * j * x)}, and {T(m)} becomes {T(k * m)}.")
    return item(before, bad, f"{T(k)} multiplied only the first term. It multiplies {T(m)} too, which gives {T(k * m)}.", good)


@kind("minus-parens", SIGN, "A minus in front of parentheses", "A minus in front of parentheses changes the sign of every term inside.", "like-terms both-add power-of-sum flip-sign factor-out")
def _(r, verdict):
    x, k, j, m, s = letter(r), pick(r, 3, 9), pick(r, 1, 6), pick(r, 2, 9), r.choice((1, -1, -1))
    before = k * x - (B(1, co(j, x)) + B(2, s * m, s > 0))
    good, bad = k * x + B(1, -co(j, x)) + B(2, -s * m, s < 0), k * x + B(1, -co(j, x)) + B(2, s * m, s > 0)
    was, now = ("+", "-")[s < 0] + str(m), ("-", "+")[s < 0] + str(m)
    if verdict == "legal":
        return item(before, good, f"The minus belongs to everything inside. Both signs change, so ${was}$ becomes ${now}$.")
    return item(before, bad, f"Only the first sign was changed. The minus belongs to everything inside, so ${was}$ becomes ${now}$.", good)


@kind("like-terms", SIGN, "Combining like terms", "Only terms with the same letter part combine: add the numbers in front, keep the letter part.", "multiply-powers distribute both-add power-of-product cancel")
def _(r, verdict):
    x, k, j, m = letter(r), pick(r, 2, 9), pick(r, 2, 9), pick(r, 2, 9)
    if verdict == "legal":
        return item(B(1, k * x) + m + B(1, j * x, True), B(1, (k + j) * x) + m, f"{T(k * x)} and {T(j * x)} have the same letter part, and ${k} + {j} = {k + j}$. The number {T(m)} has no letter and stays apart.")
    if r.random() < .5:
        return item(B(1, k * x) + B(2, m), B(1, (k + m) * x), f"{T(k * x)} counts copies of {T(x)}, and {T(m)} is a plain number. They are not like terms, so the first line stays as it is.", B(1, k * x) + B(2, m))
    before = B(1, k * x ** 2) + B(2, j * x)
    return item(before, B(1, (k + j) * x ** 3), f"{T(x ** 2)} and {T(x)} are different letter parts, so they don't combine. The first line stays as it is.", before)


@kind("substitute", SIGN, "Substituting with parentheses", "Put the whole value in parentheses wherever the letter stood.", "like-terms factor-out both-add power-of-sum multiply-powers")
def _(r, verdict):
    x, y, k, m = var("x"), var("y"), pick(r, 2, 6), pick(r, 2, 8)
    if r.random() < .5:
        v = of(-m)
        before = E("with", B(1, x) ** 2 - k * B(1, x), eq(x, B(1, v)))
        good, bad = B(1, v) ** 2 - k * B(1, v), -(B(1, m) ** 2) - k * B(1, v)
        if verdict == "legal":
            return item(before, good, f"{T(v)} went in as one whole piece, in parentheses, in both places. So the square covers the minus sign too.")
        return item(before, bad, f"Without parentheses only {T(m)} is squared, not {T(v)}. In parentheses, $({-m})^2 = {m * m}$.", good)
    j = pick(r, 2, 9, k)
    v = x - m
    before = E("with", j * x - k * B(1, y), eq(y, B(1, v)))
    good, bad = j * x - k * B(1, v), j * x + B(1, E("+", -(k * x), of(-m)))
    if verdict == "legal":
        return item(before, good, f"The whole piece {T(v)} took the place of {T(y)}. The parentheses keep {T(k)} multiplying all of it.")
    return item(before, bad, f"{T(k)} multiplies all of {T(y)}, so it multiplies all of {T(v)}. Without parentheses, {T(m)} is missed.", good)


# Fractions
@kind("clear-denominators", "Fractions", "Clearing denominators", "Multiply every term on both sides by the denominator, which must not be 0.", "add-fractions reciprocal both-add split-fraction power-of-sum", "legal if not")
def _(r, verdict):
    x = letter(r)
    if verdict == "if":
        a = pick(r, 1, 6)
        c, q = pick(r, 1, 12, 2 * a), x - a
        return item(eq(B(1, x ** 2 - a * a) / B(2, q), B(3, c)), eq(B(1, x ** 2 - a * a), B(3, c) * B(2, q)),
                    f"Both sides were multiplied by {T(q)}, which is 0 when ${write(x)} = {a}$. That value solves the second line, but the first line is undefined there.", cond=rel("!=", x, a))
    p, q = r.choice([(2, 3), (3, 4), (2, 4), (3, 6), (4, 6), (4, 8), (2, 6)])   # these have whole solutions
    m, n = pick(r, 1, 6), math.lcm(p, q)
    before = eq(B(1, x / p), B(2, x / q) + B(3, m))
    good, bad = (eq(B(1, co(n // p, x)), B(2, co(n // q, x)) + B(3, k)) for k in (n * m, m))
    if verdict == "legal":
        return item(before, good, f"Every term was multiplied by {T(n)}. The number {T(m)} has no denominator, but it is a term too, so it becomes {T(n * m)}.")
    return item(before, bad, f"The fractions were multiplied by {T(n)}, but {T(m)} was not. It is a term too, so it becomes {T(n * m)}.", good)


@kind("cross-multiply", "Fractions", "Cross multiplying", r"If $\frac{a}{b} = \frac{c}{d}$, then $a \cdot d = b \cdot c$, as long as $b$ and $d$ are not 0.", "add-fractions divide-fractions split-fraction both-add reciprocal", "legal if not")
def _(r, verdict):
    x = letter(r)
    if verdict == "if":
        a, d = pick(r, 1, 5), pick(r, 2, 5)
        c = r.choice([n for n in range(1, 10) if math.gcd(n, d) == 1])
        top, low = x ** 2 - a * a, x - a
        return item(eq(B(1, top) / B(2, low), B(2, c) / B(1, d)), eq(B(1, d) * B(1, top), B(2, c) * B(2, low)),
                    f"The denominator {T(low)} is 0 when ${write(x)} = {a}$. That value solves the second line, but the first line is undefined there.", cond=rel("!=", x, a))
    q = pick(r, 2, 5)
    p = q * pick(r, 2, 3) if verdict == "not" or r.random() < .5 else pick(r, 2, 9)   # then the solution is a whole number
    m = r.choice([n for n in range(2, 12) if math.gcd(n, q) == 1 and n != p])
    before, good = eq(B(1, x) / B(2, p), B(2, m) / B(1, q)), eq(B(1, q) * B(1, x), B(2, p) * B(2, m))
    if verdict == "legal":
        return item(before, good, f"Each top was multiplied by the other side's bottom: {T(x)} with {T(q)}, and {T(m)} with {T(p)}. Neither bottom is 0.")
    return item(before, eq(B(2, m) * B(1, x), B(2, p) * B(1, q)), f"The two tops were multiplied together, and the two bottoms. Go across the equals sign: top times the other bottom.", good)


@kind("add-fractions", "Fractions", "Adding fractions", "Give fractions the same denominator first, then add only the tops.", "cross-multiply cancel divide-fractions reciprocal power-of-product")
def _(r, verdict):
    x, y = var("x"), var("y")
    if r.random() < .3:
        k, j = pick(r, 1, 6), pick(r, 1, 6)
        before, good = B(1, k) / B(3, x) + B(2, j) / B(3, y), (B(1, co(k, y)) + B(2, co(j, x))) / B(3, x * y)
        bad, low = (B(1, k) + B(2, j)) / B(3, x + y), x * y
    else:
        p, q = r.choice([(2, 3), (3, 4), (2, 5), (3, 5), (4, 5), (2, 7), (3, 7), (5, 6), (3, 8)])
        before, good = B(1, x) / B(3, p) + B(2, y) / B(3, q), (B(1, q * x) + B(2, p * y)) / B(3, p * q)
        bad, low = (B(1, x) + B(2, y)) / B(3, p + q), of(p * q)
    if verdict == "legal":
        return item(before, good, f"Both fractions were written over {T(low)}, so each top was multiplied by the other bottom. Then only the tops add.")
    return item(before, bad, f"Tops and bottoms were added straight across. Fractions add only over the same bottom, here {T(low)}.", good)


@kind("cancel", "Fractions", "Cancelling in a fraction", "Cancel only a factor of the whole top and the whole bottom, and only when it is not 0.", "add-fractions divide-fractions like-terms root-of-sum multiply-powers", "legal if not")
def _(r, verdict):
    x, k, m = letter(r), pick(r, 2, 9), pick(r, 2, 9)
    s = r.choice((1, -1))
    rest = x + s * m
    if verdict == "legal":
        return item(B(1, k) * B(2, rest) / B(1, k), B(2, rest), f"{T(k)} multiplies the whole top and is the whole bottom, so it is a factor of both. It is never 0.")
    if verdict == "if":
        zero = 0 if r.random() < .5 else pick(r, 1, 9, -s * m)
        q = plus(x, -zero)
        return item(B(1, q) * B(2, rest) / B(1, q), B(2, rest), f"{T(q)} is a factor of the top and the bottom, but it is 0 when ${write(x)} = {zero}$. The first line has no value there and the second does.", cond=rel("!=", x, zero))
    return item((x + B(1, k * m)) / B(1, k), x + B(1, m), f"{T(k)} divides {T(k * m)}, but it is not a factor of {T(x)}. The whole top is divided by {T(k)}, so {T(x)} is too.", x / B(1, k) + B(1, m))


@kind("split-fraction", "Fractions", "Splitting a fraction", "A sum on top splits into two fractions. A sum on the bottom does not.", "cross-multiply divide-fractions reciprocal negative-exponent power-of-product")
def _(r, verdict):
    x, k = letter(r), pick(r, 2, 9)
    m = pick(r, 2, 9, k)
    if verdict == "legal":
        return item((B(1, x) + B(2, m)) / B(3, k), B(1, x) / B(3, k) + B(2, m) / B(3, k), f"The whole top is divided by {T(k)}, so each part of the top is divided by {T(k)}.")
    before = B(3, k) / (B(1, x) + B(2, m))
    return item(before, B(3, k) / B(1, x) + B(3, k) / B(2, m), f"The sum is on the bottom. Dividing by {T(x + m)} is not the same as dividing by each part, so the first line stays as it is.", before)


@kind("divide-fractions", "Fractions", "Dividing by a fraction", "To divide by a fraction, multiply by that fraction turned over.", "cross-multiply add-fractions split-fraction power-of-product both-divide", "legal if not")
def _(r, verdict):
    x, p = letter(r), pick(r, 2, 9)
    m, q = r.choice([(a, b) for a in range(2, 10) for b in range(2, 10) if math.gcd(a, b) == 1])
    if verdict == "if":
        return item(E("over", of(p), B(1, m / x)), p * B(1, x / m), f"Turning over was right, but the first line has {T(x)} on a bottom. At ${write(x)} = 0$ the first line has no value and the second does.", cond=rel("!=", x, 0))
    before, good = E("over", B(1, x / p), B(2, m / of(q))), B(1, x / p) * B(2, q / of(m))
    if verdict == "legal":
        return item(before, good, f"The first fraction stayed, and the one we divide by was turned over: {T(m / of(q))} became {T(q / of(m))}.")
    return item(before, B(1, p / x) * B(2, m / of(q)), f"The first fraction was turned over. The one to turn over is the one we divide by, {T(m / of(q))}.", good)


@kind("reciprocal", "Fractions", "Turning both sides over", "Turn over each whole side as one fraction, never term by term.", "divide-fractions both-add split-fraction root-both-sides like-terms")
def _(r, verdict):
    x = letter(r)
    if verdict == "legal":
        n, m = r.choice([(a, b) for a in range(2, 12) for b in range(2, 12) if math.gcd(a, b) == 1])
        return item(eq(B(1, 1 / x), B(2, n / of(m))), eq(B(1, x), B(2, m / of(n))), "Each side is one single fraction, and neither side is 0. If two numbers are equal, so are their reciprocals.")
    p = pick(r, 2, 9)
    q = pick(r, 2, 9, p)
    side = 1 / of(p) + 1 / of(q)
    return item(eq(B(1, 1 / x), B(2, side)), eq(B(1, x), B(2, of(p) + q)), "The right side is a sum, and its terms were turned over one by one. The reciprocal is of the whole sum.", eq(B(1, x), 1 / B(2, side)))


# Powers
@kind("power-of-sum", "Powers", "Squaring a sum", "A square of a sum has a middle term: $(a + b)^2 = a^2 + 2ab + b^2$.", "power-of-product power-of-power like-terms multiply-powers")
def _(r, verdict):
    x, m, k, s = letter(r), pick(r, 2, 9), r.choice((1, 1, 2, 3)), r.choice((1, 1, -1))
    a = co(k, x)
    before = (B(1, a) + B(2, s * m)) ** 2
    first = B(1, co(k * k, x ** 2))
    good, bad = first + B(3, s * 2 * k * m * x if s > 0 else -(2 * k * m * x), True) + B(2, m * m), first + B(2, m * m)
    middle = f"${'-' if s < 0 else ''}{2 * k * m}{write(x)}$"
    if verdict == "legal":
        return item(before, good, f"The square is the sum times itself. The two cross products {'together ' if s > 0 else ''}make the middle term {middle}.")
    return item(before, bad, f"The middle term is missing. The sum times itself also gives two cross products, which add up to {middle}.", good)


@kind("power-of-power", "Powers", "A power of a power", "For a power of a power, multiply the exponents: $(x^a)^b = x^{ab}$.", "negative-exponent power-of-product power-of-sum like-terms multiply-powers")
def _(r, verdict):
    x, a, b = letter(r), pick(r, 2, 6), pick(r, 2, 6)
    before, good, bad = (x ** B(1, a)) ** B(1, b), x ** B(1, a * b), x ** B(1, a + b)
    if verdict == "legal":
        return item(before, good, f"There are {T(b)} copies of {T(x ** a)}, and each holds {T(a)} factors. That makes ${b} \\cdot {a} = {a * b}$ factors.")
    return item(before, bad, f"The exponents were added. There are {T(b)} copies of {T(a)} factors each, so they multiply: ${b} \\cdot {a} = {a * b}$.", good)


@kind("multiply-powers", "Powers", "Multiplying powers", "When powers of the same base multiply, keep the base and add the exponents: $x^a x^b = x^{a+b}$.", "power-of-power power-of-product like-terms power-of-sum negative-exponent")
def _(r, verdict):
    x, a, b = letter(r), pick(r, 2, 7), pick(r, 2, 7)
    if verdict == "not" and r.random() < .4:
        n, a, b = pick(r, 2, 3), pick(r, 2, 4), pick(r, 2, 4)
        return item(B(1, n) ** B(2, a) * B(1, n) ** B(2, b), B(1, n * n) ** B(2, a + b), f"The base changed from {T(n)} to {T(n * n)}. The exponents count how many times {T(n)} is multiplied, so the base stays {T(n)}.", B(1, n) ** B(2, a + b))
    before, good, bad = x ** B(1, a) * x ** B(1, b), x ** B(1, a + b), x ** B(1, a * b)
    if verdict == "legal":
        return item(before, good, f"{T(a)} factors of {T(x)} and {T(b)} more make ${a} + {b} = {a + b}$ factors.")
    return item(before, bad, f"The exponents were multiplied. {T(a)} factors and {T(b)} more make ${a} + {b} = {a + b}$ factors.", good)


@kind("power-of-product", "Powers", "A power of a product", "A power of a product reaches every factor: $(ab)^n = a^n b^n$.", "power-of-power multiply-powers power-of-sum like-terms negative-exponent")
def _(r, verdict):
    x, k, n = letter(r), pick(r, 2, 5), pick(r, 2, 3)
    before, good, bad = (B(1, k) * B(2, x)) ** n, B(1, k ** n) * B(2, x ** n), B(1, k) * B(2, x ** n)
    if verdict == "legal":
        return item(before, good, f"Both factors are raised to the power {T(n)}, so {T(k)} becomes {T(k ** n)}, and {T(x)} becomes {T(x ** n)}.")
    return item(before, bad, f"{T(k)} is inside the parentheses too, so it is raised to the power {T(n)} and becomes {T(k ** n)}.", good)


@kind("negative-exponent", "Powers", "Negative exponents", r"A negative exponent means one over the power: $x^{-n} = \frac{1}{x^n}$.", "power-of-power power-of-product minus-parens flip-sign power-of-sum")
def _(r, verdict):
    x, k, n = letter(r), pick(r, 2, 9), pick(r, 1, 5)
    before, good = k * B(1, x ** -n), k / B(1, x ** n if n > 1 else x)
    low = x ** n if n > 1 else x
    if verdict == "legal":
        return item(before, good, f"Only {T(x)} has the exponent, so only {T(x)} moves to the bottom, and {T(k)} stays on top.")
    if r.random() < .5:
        return item(before, B(1, -(k * low)), f"The minus sign is in the exponent. It means one over {T(low)}, not a negative number.", good)
    return item(before, 1 / (k * B(1, low)), f"The exponent belongs to {T(x)} only. The number {T(k)} has no negative exponent, so it stays on top.", good)


# Roots
@kind("root-of-square", "Roots", "The root of a square", r"A root undoes a square, and it is never negative: $\sqrt{x^2} = |x|$.", "power-of-power power-of-product square-both-sides like-terms power-of-sum", "legal if not")
def _(r, verdict):
    x, k = letter(r), pick(r, 2, 9)
    if verdict == "not":
        out = k * k // 2 if k % 2 == 0 and r.random() < .5 else k * k
        return item(root(B(1, k * k) * B(2, x ** 2)), B(1, out) * B(2, size(x)), f"The root of {T(k * k)} is the number whose square is {T(k * k)}. That is {T(k)}.", B(1, k) * B(2, size(x)))
    shift = 0 if r.random() < .6 else pick(r, 1, 9)
    q = plus(x, -shift)
    if verdict == "legal":
        return item(root(B(1, q) ** 2), size(B(1, q)), f"{T(q)} may be negative, but a root never is. The absolute value covers both cases.")
    return item(root(B(1, q) ** 2), B(1, q), f"A root is never negative, but {T(q)} can be. When it is negative, the root is {T(-q)} and not {T(q)}. {T(size(q))} is right for every number.", cond=rel(">=", x, shift))


@kind("root-of-sum", "Roots", "Splitting a root", r"A root splits over multiplication, never over addition: $\sqrt{ab} = \sqrt{a}\sqrt{b}$ when $a$ and $b$ are not negative.", "power-of-sum cancel square-both-sides split-fraction power-of-power", "legal if not")
def _(r, verdict):
    x, y, k = var("x"), var("y"), pick(r, 2, 9)
    if verdict == "legal":
        q = r.choice((x, x + pick(r, 1, 9), x ** 2 + pick(r, 1, 9)))
        return item(root(B(1, k * k) * B(2, q)), B(1, k) * root(B(2, q)), f"{T(k * k)} multiplies the rest, so its root can come out on its own: $\\sqrt{{{k * k}}} = {k}$.")
    if verdict == "if":
        x, y = r.choice([("x", "y"), ("a", "b"), ("m", "n"), ("p", "q")])
        x, y = var(x), var(y)
        return item(root(B(1, x) * B(2, y)), root(B(1, x)) * root(B(2, y)), f"If {T(x)} and {T(y)} are both negative, {T(x * y)} is positive and has a root, but {T(x)} and {T(y)} alone don't.", cond=both(rel(">=", x, 0), rel(">=", y, 0)))
    if r.random() < .5:
        before, bad = root(B(1, x ** 2) + B(2, k * k)), B(1, x) + B(2, k)
    else:
        before, bad = root(B(1, x) + B(2, k * k)), root(B(1, x)) + B(2, k)
    return item(before, bad, "There is a plus sign inside the root, and a root doesn't split over a sum. The first line stays as it is.", before)


@kind("square-both-sides", "Roots", "Squaring both sides", "Square each whole side. A solution can appear if a side could be negative.", "both-add reciprocal power-of-product zero-product cancel", "legal if not")
def _(r, verdict):
    x, m = letter(r), pick(r, 1, 9)
    if verdict == "legal":
        n = pick(r, 2, 9)
        return item(eq(root(B(1, x + m)), B(2, n)), eq(B(1, x + m), B(2, n * n)), f"Both sides were squared. Neither side can be negative, because a root never is and {T(n)} is positive. So no new solution appears.")
    if verdict == "not":
        n = m + pick(r, 1, 6)
        return item(eq(B(1, root(x)) + B(2, m), B(3, n)), eq(B(1, x) + B(2, m * m), B(3, n * n)), "The terms on the left were squared one by one. The whole side has to be squared, and that has a middle term.", eq((B(1, root(x)) + B(2, m)) ** 2, B(3, n * n)))
    b, d = pick(r, 1, 6), pick(r, 2, 5)
    a, wrong = d * d - b - d, b + 1 - d   # the solution is b + d, and squaring adds b + 1 - d
    return item(eq(root(B(1, plus(x, a))), B(2, x - b)), eq(B(1, plus(x, a)), B(2, x - b) ** 2), f"A root is never negative, so {T(x - b)} may not be negative. Squaring hides that, and ${write(x)} = {wrong}$ appears as a false solution.", cond=rel(">=", x, b))


@kind("root-both-sides", "Roots", "Taking the root of both sides", "A square equal to a positive number has two solutions, one positive and one negative root.", "zero-product root-of-sum both-divide reciprocal cancel", "legal if not")
def _(r, verdict):
    x, k, p = letter(r), pick(r, 2, 9), r.choice((0, 0, pick(r, 1, 9)))
    q = plus(x, -p)
    before, good = eq(B(1, q) ** 2, B(2, k * k)), either(eq(B(1, q), B(2, k)), eq(B(1, q), B(2, -k)))
    if verdict == "legal":
        return item(before, good, f"Two numbers have the square {T(k * k)}: {T(k)} and {T(-k)}. Both are kept.")
    if verdict == "if":
        return item(before, eq(B(1, q), B(2, k)), f"$({-k})^2$ is {T(k * k)} too, so {T(eq(q, -k))} also solves the first line. It is lost unless we know {T(q)} is not negative.", cond=rel(">=", x, p))
    k = 2 * r.randint(2, 6)
    before, good = eq(B(1, q) ** 2, B(2, k * k)), either(eq(B(1, q), B(2, k)), eq(B(1, q), B(2, -k)))
    h = k * k // 2
    return item(before, either(eq(B(1, q), B(2, h)), eq(B(1, q), B(2, -h))), f"{T(k * k)} was cut in half. Its root is the number whose square is {T(k * k)}, and ${k}^2 = {k * k}$.", good)


# Logs
@kind("log-product", "Logs", "The log of a product", r"A log turns multiplication into addition: $\log(ab) = \log a + \log b$ for positive $a$ and $b$.", "log-form power-of-sum root-of-sum like-terms zero-product", "legal if not")
def _(r, verdict):
    base = r.choice((2, 2, 3, 10))
    x, n = letter(r), pick(r, 1, {2: 6, 3: 4, 10: 3}[base])
    if verdict == "legal":
        return item(log(base, B(1, base ** n) * B(2, x)), B(1, n) + log(base, B(2, x)), f"The log of the product is $\\log_{{{base}}} {base ** n}$ plus {T(log(base, x))}, and $\\log_{{{base}}} {base ** n} = {n}$ because ${base}^{{{n}}} = {base ** n}$.")
    a, b = map(var, r.choice([("x", "y"), ("a", "b"), ("m", "n"), ("p", "q")]))
    if verdict == "if":
        one, two = log(base, B(1, a) * B(2, b)), log(base, B(1, a)) + log(base, B(2, b))
        joined = r.random() < .5
        return item(*((two, one) if joined else (one, two)), f"If {T(a)} and {T(b)} are both negative, {T(a * b)} is positive and has a log, but {T(a)} and {T(b)} alone don't.", cond=both(rel(">", a, 0), rel(">", b, 0)))
    if r.random() < .5:
        before = log(base, B(1, a) + B(2, b))
        return item(before, log(base, B(1, a)) + log(base, B(2, b)), "There is a sum inside the log. Two logs add up to the log of a product, not of a sum. The first line stays as it is.", before)
    before = log(base, B(1, x) + B(2, base ** n))
    return item(before, log(base, B(1, x)) + B(2, n), "There is a sum inside the log, and a log doesn't split over a sum. The first line stays as it is.", before)


@kind("log-power", "Logs", "The log of a power", r"An exponent inside a log comes out in front: $\log(a^n) = n \log a$ for positive $a$.", "log-form power-of-sum like-terms root-of-square multiply-powers", "legal if not")
def _(r, verdict):
    base, x = r.choice((2, 3, 5, 10)), letter(r)
    if verdict == "legal":
        n = r.choice((3, 5, 7))
        return item(log(base, x ** B(1, n)), B(1, n) * log(base, x), f"The exponent {T(n)} comes out in front. It is odd, so both lines need the same thing: {T(x)} must be positive.")
    if verdict == "if":
        n = r.choice((2, 4, 6))
        return item(log(base, x ** B(1, n)), B(1, n) * log(base, x), f"{T(n)} is even, so {T(x ** n)} is positive even when {T(x)} is negative. Then the first line has a value and the second has none.", cond=rel(">", x, 0))
    n = pick(r, 2, 3)
    before = log(base, x) ** B(1, n)
    return item(before, B(1, n) * log(base, x), f"Here the whole log is raised to the power {T(n)}, not just {T(x)}. The exponent only comes out when it is inside the log.", E("*", *[log(base, x)] * n))


@kind("log-form", "Logs", "From a log to a power", r"A log is an exponent: $\log_b x = n$ means $x = b^n$, with $x$ positive.", "both-divide power-of-power root-both-sides zero-product power-of-product", "legal if not")
def _(r, verdict):
    base, x = r.choice((2, 3, 4, 5, 10)), letter(r)
    n = pick(r, 2, 4)
    if verdict == "if":
        p, q = r.choice([(4, 2), (8, 1), (8, 2), (8, 4), (4, 1), (16, 1), (16, 2)])
        k, a = int(math.log2(p * q)), p - q
        inside = B(1, x) * B(2, x - a)
        return item(eq(log(2, B(1, x)) + log(2, B(2, x - a)), B(3, k)), eq(inside, of(2) ** B(3, k)),
                    f"A log needs a positive number inside, so {T(x - a)} must be positive. The second line forgets that, and ${write(x)} = {-q}$ appears as a false solution.", cond=rel(">", x, a))
    before, good = eq(log(base, B(1, x)), B(2, n)), eq(B(1, x), of(base) ** B(2, n))
    if verdict == "legal":
        return item(before, good, f"The log says which power of {T(base)} gives {T(x)}. That power is {T(n)}, so {T(x)} is ${base}^{{{n}}}$.")
    return item(before, eq(B(1, x), B(2, n) ** base), f"Base and exponent changed places. The base of the log, {T(base)}, is the base of the power, and the log {T(n)} is the exponent.", good)


# Factoring
@kind("zero-product", "Factoring", "A product that is 0", "If a product is 0, one of its factors is 0. This only works for 0.", "both-divide root-both-sides both-add square-both-sides difference-of-squares like-terms")
def _(r, verdict):
    x, p = letter(r), pick(r, 1, 9)
    q = pick(r, 1, 9, p)
    if verdict == "legal" or r.random() < .5:
        before = eq(B(1, x - p) * B(2, x + q), 0)
        good = either(eq(x, B(1, p)), eq(x, B(2, -q)))
        if verdict == "legal":
            return item(before, good, f"The product is 0, so {T(x - p)} is 0 or {T(x + q)} is 0. That gives {T(p)} and {T(-q)}.")
        return item(before, either(eq(x, B(1, -p)), eq(x, B(2, q))), f"The signs are the wrong way round. {T(x - p)} is 0 when {T(x)} is {T(p)}, and {T(x + q)} is 0 when {T(x)} is {T(-q)}.", good)
    j = pick(r, 1, 3)
    c = j * (j + p + q)   # then x = p + j solves the first line
    left = plus(x ** 2 + (co(q - p, x) if q > p else -co(p - q, x)), -p * q - c)
    return item(eq(B(1, x - p) * B(2, x + q), B(3, c)), either(eq(B(1, x - p), B(3, c)), eq(B(2, x + q), B(3, c))),
                f"The product is {T(c)}, not 0. Many pairs of numbers multiply to {T(c)}, so the factors can't be read off. Bring everything to one side first.", eq(left, 0))


@kind("difference-of-squares", "Factoring", "Difference of two squares", "A difference of squares factors as $a^2 - b^2 = (a - b)(a + b)$.", "power-of-product power-of-power zero-product like-terms root-of-square")
def _(r, verdict):
    x, m, k = letter(r), pick(r, 2, 9), r.choice((1, 1, 2, 3, 5))
    a = co(k, x)
    square = B(1, co(k * k, x ** 2))
    before, good = square + B(2, -m * m), (B(1, a) - B(2, m)) * (B(1, a) + B(2, m))
    if verdict == "legal":
        return item(before, good, f"{T(bare(square))} is the square of {T(a)}, and {T(m * m)} is the square of {T(m)}. When you multiply back, the middle terms cancel.")
    if r.random() < .5:
        return item(before, (B(1, a) - B(2, m)) ** 2, f"Squaring {T(a - m)} leaves a middle term and ends in $+{m * m}$. One factor needs a minus and the other a plus.", good)
    before = square + B(2, m * m, True)
    factor = math.gcd(k, m) ** 2
    why = f"The product ends in $-{m * m}$. This sum of squares has no real linear factors."
    if factor > 1:
        fixed = factor * (B(1, co(k * k // factor, x ** 2)) + B(2, m * m // factor))
        return item(before, good, why + f" Both terms have a common factor of {T(factor)}.", fixed)
    return item(before, good, why, before)


@kind("factor-out", "Factoring", "Taking out a common factor", "To take out a common factor, divide every term by it.", "minus-parens zero-product difference-of-squares both-add multiply-powers")
def _(r, verdict):
    x, k = letter(r), pick(r, 2, 9)
    a, b = r.choice([(a, b) for a in range(1, 8) for b in range(2, 10) if math.gcd(a, b) == 1])
    if r.random() < .5:
        before, good, bad = B(1, k * a * x) + B(2, k * b), k * (B(1, co(a, x)) + B(2, b)), k * (B(1, co(a, x)) + B(2, k * b))
        if verdict == "legal":
            return item(before, good, f"Each term was divided by {T(k)}: {T(k * a * x)} leaves {T(co(a, x))}, and {T(k * b)} leaves {T(b)}.")
        return item(before, bad, f"{T(k)} was taken out of the first term only. {T(k * b)} divided by {T(k)} leaves {T(b)}.", good)
    a = max(a, 2)
    before, good, bad = B(1, k * a * x ** 2) + B(2, k * x), k * x * (B(1, a * x) + B(2, 1)), k * x * B(1, a * x)
    if verdict == "legal":
        return item(before, good, f"Each term was divided by {T(k * x)}. The second term is {T(k * x)} itself, so it leaves {T(1)}.")
    return item(before, bad, f"The second term {T(k * x)} is gone. Divided by {T(k * x)} it leaves {T(1)}, and that has to stay inside.", good)


@kind("complete-square", "Factoring", "Completing the square", "To complete a square, add the square of half the middle number to both sides.", "root-both-sides difference-of-squares zero-product multiply-powers cancel")
def _(r, verdict):
    x, m, s = letter(r), pick(r, 1, 8), r.choice((1, -1))
    c = pick(r, m + 1, m + 6) ** 2 - m * m
    middle = 2 * m * x if s > 0 else -(2 * m * x)
    before, square = eq(B(1, x ** 2 + middle), c), B(1, x + s * m) ** 2
    good = eq(square, of(c) + B(2, m * m, True))
    if verdict == "legal":
        return item(before, good, f"Half of {T(2 * m)} is {T(m)}, and ${m}^2 = {m * m}$. It was added on the left to finish the square, and on the right to keep the balance.")
    return item(before, eq(square, c), f"{T(square.args[0])} squared holds an extra {T(m * m)}. It was added on the left, so it has to be added on the right too.", good)


# Inequalities
@kind("flip-sign", "Inequalities", "Multiplying or dividing an inequality", "Multiplying or dividing an inequality by a negative number turns its sign around.", "both-add minus-parens absolute-value root-both-sides zero-product", "legal if not")
def _(r, verdict):
    x, op, k, m = letter(r), r.choice(("<", ">", "<=", ">=")), pick(r, 2, 9), pick(r, 1, 9)
    if verdict == "if":
        return item(rel(op, B(1, k * m / x), B(2, k), box=3), rel(op, B(1, k * m), B(2, k * x), box=3),
                    f"Both sides were multiplied by {T(x)}. If {T(x)} is negative, the sign has to turn around, and here it did not.", cond=rel(">", x, 0))
    s = r.choice((1, -1))
    before = rel(op, B(1, -(k * x)), B(2, s * k * m), box=3)
    good, bad = rel(TURNED[op], B(1, x), B(2, -s * m), box=3), rel(op, B(1, x), B(2, -s * m), box=3)
    if verdict == "legal":
        return item(before, good, f"Both sides were divided by {T(-k)}. That is negative, so the order turns around and the sign does too.")
    return item(before, bad, f"Both sides were divided by {T(-k)}, which is negative. That turns the order around, so the sign has to turn too.", good)


@kind("absolute-value", "Inequalities", "Opening an absolute value", r"$|a|$ is the distance from 0, so $|a| \gt k$ and $|a| \lt k$ each speak about both sides of 0.", "flip-sign minus-parens both-add zero-product square-both-sides", "legal if not")
def _(r, verdict):
    x, k, p, op = letter(r), pick(r, 2, 9), r.choice((0, 0, pick(r, 1, 9))), r.choice("<>=")
    q = plus(x, -p)
    if verdict == "if":
        op = r.choice(("<", ">", "="))
        why = {"<": f"the first line also needs {T(rel('>', q, -k))}", ">": f"{T(rel('<', q, -k))} fits the first line too", "=": f"{T(eq(q, -k))} fits the first line too"}[op]
        return item(rel(op, size(B(1, q)), B(2, k)), rel(op, B(1, q), B(2, k)), f"This is the case where {T(q)} is not negative. If it is negative, {why}.", cond=rel(">=", x, p))
    before = rel(op, size(B(1, q)), B(2, k))
    good = E("between", B(2, -k), B(1, q), B(2, k)) if op == "<" else either(rel(op, B(1, q), B(2, k)), rel(TURNED.get(op, op), B(1, q), B(2, -k)))
    far = {"<": f"less than {T(k)} from 0, so it lies between {T(-k)} and {T(k)}", ">": f"more than {T(k)} from 0, so it lies above {T(k)} or below {T(-k)}", "=": f"exactly {T(k)} from 0, so it is {T(k)} or {T(-k)}"}[op]
    if verdict == "legal":
        return item(before, good, f"{T(q)} is {far}.")
    if op == "=":
        if not p:   # |x| = k has no sign to mix up
            q = x - k - 1
            before, good = eq(size(B(1, q)), B(2, k)), either(eq(B(1, q), B(2, k)), eq(B(1, q), B(2, -k)))
            p = k + 1
        return item(before, either(eq(B(1, q), B(2, k)), eq(B(1, x + p), B(2, k))), f"The sign inside {T(q)} was changed. What can be negative is the whole of {T(q)}, so it is {T(k)} or {T(-k)}.", good)
    if op == "<":
        return item(before, either(rel("<", B(1, q), B(2, k)), rel(">", B(1, q), B(2, -k))), f"{T(q)} is {far}. Both parts have to hold at once. With “or”, every number would fit.", good)
    return item(before, either(rel(">", B(1, q), B(2, k)), rel(">", B(1, q), B(2, -k))), f"{T(q)} is {far}. The second part has the wrong sign.", good)


GROUPS = list(dict.fromkeys(k["group"] for k in KINDS.values()))


# ---------- items ----------
def conditions(d, r):
    """The right condition and three that would not be enough: each lets in a number where the lines differ."""
    right, before, after = d["if"], d["before"], d["after"]
    letters = sorted(names(right))
    spots = [at for at in places(before, after, right) if not agree(before, after, at)]
    if len(letters) == 2:
        a, b = map(var, letters)
        pool = [both(rel("!=", a, 0), rel("!=", b, 0)), both(rel("<", a, 0), rel("<", b, 0)), rel(">", a * b, 0), rel("!=", a, b)]
    else:
        x, v = var(letters[0]), value(right.args[1], {})
        pool = [rel(op, x, n) for n in dict.fromkeys((v, F(0), -v, v + 1)) for op in ("!=", ">=", "<=", ">", "<")]
        pool = pool if v else [c for c in pool if value(c.args[1], {}) == 0 or c.op == "!="]
    pool = [c for c in pool if write(c) != write(right) and any(holds(c, at) for at in spots)]
    out = [write(c) for c in [right, *r.sample(pool, 3)]]
    r.shuffle(out)
    return out


def make(kind, seed, verdict=None):
    """One item. The same kind, seed and verdict always give the same item."""
    if kind not in KINDS:
        raise ValueError(f"no such kind: {kind}")
    verdict = verdict or random.Random(f"{kind}-{seed}").choice(CAN[kind])
    if verdict not in CAN[kind]:
        raise ValueError(f"{kind} has no verdict {verdict}")
    r = random.Random(f"{kind}-{seed}-{verdict}")
    for _ in range(100):   # a wrong line can be right by luck, such as 2 + 2 for 2 times 2: then other numbers
        d = MAKERS[kind](r, verdict)
        if check(d, verdict):
            break
        if verdict == "legal":
            raise AssertionError(f"{kind} {seed}: {write(d['before'])}  to  {write(d['after'])} is not legal")
    else:
        raise AssertionError(f"{kind} {seed}: no {verdict} item found")
    lines = {k: d[k] for k in ("before", "after", "fixed") if d.get(k)}
    rules = [KINDS[k]["rule"] for k in [kind, *r.sample(OTHERS[kind], 3)]]
    r.shuffle(rules)
    return {"id": f"{kind}-{seed}-{verdict}", "kind": kind, "name": KINDS[kind]["name"], "before": write(d["before"]), "after": write(d["after"]),
            "pairs": {k: pieces(e) for k, e in lines.items()}, "verdict": verdict, "condition": write(d["if"]) if verdict == "if" else None,
            "conditions": conditions(d, r) if verdict == "if" else None, "rule": KINDS[kind]["rule"], "rules": rules, "why": d["why"].replace("'", "’"),
            "test": None if verdict == "legal" else trial(d["before"], d["after"]), "fixed": write(d["fixed"]) if verdict == "not" else None}


def batch(kinds=None, n=10, seed=None, misses=None):
    """A mixed set: missed kinds first, no two alike, and never all of one verdict."""
    r = random.Random(seed)
    pool = list(dict.fromkeys(kinds or KINDS))
    first = [k for k in dict.fromkeys(misses or []) if k in pool]
    rest = [k for k in pool if k not in first]
    r.shuffle(rest)
    order, out, seen = first + rest, [], set()
    wanted = []
    while len(wanted) < n:   # in every five: two legal, two not, one with a condition
        five = ["legal", "legal", "not", "not", "if"]
        r.shuffle(five)
        wanted += five
    for i, want in enumerate(wanted[:n]):
        kind, so_far = order[i % len(order)], [o["verdict"] for o in out]
        if want not in CAN[kind]:   # not every kind has a condition
            want = "not" if so_far.count("not") <= so_far.count("legal") else "legal"
        if i and i == n - 1 and set(so_far) == {want}:
            want = "not" if want == "legal" else "legal"
        for _ in range(60):
            new = make(kind, r.randrange(10 ** 6), want)
            if (new["before"], new["after"]) not in seen:
                break
        seen.add((new["before"], new["after"]))
        out.append(new)
    return out


def missed(saved):
    """The kinds whose latest answer was a miss, newest first, from the saved answers. Odd files count as empty."""
    answers = saved.get("answers") if isinstance(saved, dict) else None
    latest = {}
    for a in reversed(answers if isinstance(answers, list) else []):
        if isinstance(a, dict) and a.get("kind") in KINDS:
            latest.setdefault(a["kind"], bool(a.get("ok")))
    return [k for k, ok in latest.items() if not ok]


def typeset(items):
    """The same items with their math as HTML, ready for rewrites.js. Each box carries the number of its pair:
    KaTeX writes the bottom of a fraction before its top, so the order in the page can't be counted on."""
    facet = str(Path(__file__).resolve().parent.parent / "facet")
    if facet not in sys.path:
        sys.path.append(facet)
    import tex
    line = lambda s: s and rf"$\displaystyle {s}$"

    def numbered(s, pairs):
        n = iter(pairs or [])
        return line(s and re.sub(r"\\x(?=\{)", lambda _: rf"\htmlData{{box={next(n)}}}", s))

    return tex.fill([{**i, **{k: numbered(i[k], i["pairs"].get(k)) for k in ("before", "after", "fixed")}, "condition": line(i["condition"]), "conditions": i["conditions"] and [line(c) for c in i["conditions"]]} for i in items])


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        for group in GROUPS:
            print(group)
            for k, v in KINDS.items():
                if v["group"] == group:
                    print(f"  {k:22} {'/'.join(CAN[k]):13} {v['name']}")
    elif sys.argv[1:2] == ["--show"] and len(sys.argv) == 3 and sys.argv[2] in KINDS:
        for verdict in CAN[sys.argv[2]]:
            for seed in (1, 2, 3):
                i = make(sys.argv[2], seed, verdict)
                print(f"{verdict:6} {i['before']}   ->   {i['after']}")
                for k in ("condition", "conditions", "why", "fixed"):
                    if i[k]:
                        print(f"         {k}: {i[k]}")
                if i["test"]:
                    print(f"         test: {i['test']['text']}")
    else:
        raise SystemExit(__doc__)
