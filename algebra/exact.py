"""Exact algebra for lines.py, for what trying numbers can't settle.

  gaps(texts, names, rules)     inputs where a denominator, a log or a power in these lines may have no value, irrational ones too
  complete(problem, answers)    None if the answers are proved to be all of them, a sentence with one that is missing, or an Unverified
  nothing(problem, letter)      the same for a line with one letter and no answer

A line becomes polynomials with fractions as coefficients. A root, a size, a log or a power with a letter in its
exponent becomes a new letter (#1), with the equation it satisfies if it has one. The answers are complete if, for each way
to pick one equation out of every answer, the product of those equations follows from the problem (a Gröbner basis decides
that). All letters are real here. A proof that needs more than that, or takes too long, gives an Unverified, never a yes.
"""
import cmath
import itertools
import math
import random
import re
from fractions import Fraction

import lines


class Unsupported(ValueError):
    pass


# A polynomial is {monomial: coefficient}, a monomial is (("x", 2), ("y", 1)).
def add(p, q, k=1):
    out = dict(p)
    for m, c in q.items():
        out[m] = out.get(m, 0) + k * c
        if not out[m]:
            del out[m]
    return out


def mul(p, q):
    if len(p) * len(q) > 40000:
        raise Unsupported("the line is too long to expand")
    out = {}
    for (m, a), (n, b) in itertools.product(p.items(), q.items()):
        e = dict(m)
        for k, d in n:
            e[k] = e.get(k, 0) + d
        t = tuple(sorted(e.items()))
        out[t] = out.get(t, 0) + a * b
    return {m: c for m, c in out.items() if c}


def number(p):
    """The value of a polynomial without letters, or None."""
    return p.get((), Fraction(0)) if set(p) <= {()} else None


class Ratio:
    """One polynomial over another. Dividing tells the world what may not be 0."""
    def __init__(self, world, num, den=None):
        self.world, self.num, self.den = world, num, den or {(): Fraction(1)}
        if (c := number(self.den)) and c != 1:
            self.num, self.den = {m: a / c for m, a in num.items()}, {(): Fraction(1)}

    def other(self, v):
        return v if isinstance(v, Ratio) else Ratio(self.world, {(): Fraction(v)} if v else {})

    def constant(self):
        return number(self.num) if number(self.den) is not None else None

    def __add__(self, v):
        v = self.other(v)
        if self.den == v.den:
            return Ratio(self.world, add(self.num, v.num), self.den)
        return Ratio(self.world, add(mul(self.num, v.den), mul(v.num, self.den)), mul(self.den, v.den))

    def __neg__(self):
        return Ratio(self.world, {m: -c for m, c in self.num.items()}, self.den)

    def __sub__(self, v):
        return self + -self.other(v)

    def __rsub__(self, v):
        return -self + v

    def __mul__(self, v):
        v = self.other(v)
        return Ratio(self.world, mul(self.num, v.num), mul(self.den, v.den))

    __radd__, __rmul__ = __add__, __mul__

    def __truediv__(self, v):
        v = self.other(v)
        self.world.nonzero(v)
        return Ratio(self.world, mul(self.num, v.den), mul(self.den, v.num))

    def __pow__(self, n):
        k = n.constant()
        if k is None or k.denominator != 1:
            return self.world.symbol("power", (self, n), lambda a, b: a ** b)
        if k <= 0:
            self.world.nonzero(self)
        if k < 0:
            return Ratio(self.world, self.den, self.num) ** -n
        if k > 60 and max(len(self.num), len(self.den)) > 1:
            raise Unsupported("the power is too large to expand")
        if len(self.num) <= 1 and len(self.den) == 1:   # x^{51} needs no 51 steps
            raised = lambda p: {tuple((v, e * int(k)) for v, e in m if k): c ** int(k) for m, c in p.items()} if p or k else {(): Fraction(1)}
            return Ratio(self.world, raised(self.num), raised(self.den))
        out = Ratio(self.world, {(): Fraction(1)})
        for _ in range(int(k)):
            out = out * self
        return out


class World:
    """What was met while reading: the new letters, and what has to be nonzero."""
    def __init__(self, rules):
        self.rules = {k: v for k, v in rules.items() if isinstance(v, tuple)}
        self.symbols, self.known, self.relations, self.guards = {}, {}, [], []
        self.any_size = False   # whether |z| may stand for a size that can't be read, as for a complex z

    def nonzero(self, v):
        c = number(v.num)
        if c == 0:
            raise ZeroDivisionError("division by 0")
        if c is None and v.num not in self.guards:
            self.guards.append(v.num)

    def symbol(self, kind, args, work, relation=None):
        key = (kind, *((frozenset(a.num.items()), frozenset(a.den.items())) for a in args))
        if key not in self.known:
            name = f"#{len(self.known) + 1}"
            self.known[key], self.symbols[name] = name, (args, work)
            if relation:
                self.relations.append(relation(Ratio(self, {((name, 1),): Fraction(1)})).num)
        return Ratio(self, {((self.known[key], 1),): Fraction(1)})

    def letters(self, p):
        """The letters a polynomial depends on, also inside a root or a log."""
        out = set()
        for v in {v for m in p for v, _ in m}:
            out |= set().union(*(self.letters(a.num) | self.letters(a.den) for a in self.symbols[v][0])) if v in self.symbols else {v}
        return out

    def at(self, p, point):
        """The polynomial worked out in decimals."""
        found = {}
        for v in {v for m in p for v, _ in m}:
            if v in self.symbols:
                args, work = self.symbols[v]
                found[v] = work(*(self.at(a.num, point) / self.at(a.den, point) for a in args))
            else:
                found[v] = point[v]
        total = 0.0
        for m, c in p.items():
            term = float(c)
            for v, e in m:
                term *= found[v] ** e
            total += term
        return lines.real(total)

    def read(self, tex):
        return Reader(tex, self, self.rules).all()


class Reader(lines.Reader):
    """The same reading as lines.Reader, with Ratios in place of numbers."""
    def __init__(self, tex, world, values):
        super().__init__(lines.bare(tex), values)
        self.world = world

    def raised(self, v, n):
        return v ** n

    def apply(self, names):
        arg = self.group("(", ")")
        for name in reversed(names):
            letter, rule = self.values[name]
            if isinstance(rule, list):
                if arg.constant() is None:
                    raise Unsupported("which rule applies depends on the input")
                rule = lines.branch(letter, rule, arg.constant())
            arg = Reader(rule, self.world, {**self.world.rules, letter: arg}).all()
        return arg

    def piece(self):
        t = self.peek() or ""
        w = self.world
        if t[:1].isdigit() or t[:1] == "." and len(t) > 1:
            self.take()
            return Ratio(w, {(): Fraction(t)} if Fraction(t) else {})
        if t in ("\\Re", "\\Im", "\\overline") or t == "i" and t not in self.values:
            raise Unsupported("complex numbers")
        if t in ("|", "\\lvert"):
            self.take()
            self.bars += 1
            end, start = "|" if t == "|" else "\\rvert", self.at
            try:
                v = self.sum()
            except Unsupported:
                if not w.any_size or end not in self.t[start:]:
                    raise
                self.at = self.t.index(end, start) + 1
                self.bars -= 1
                return w.symbol("size " + " ".join(self.t[start:self.at]), (), None)
            self.take(end)
            self.bars -= 1
            c = v.constant()
            return v.other(abs(c)) if c is not None else w.symbol("size", (v,), abs, lambda s: s * s - v * v)
        if t == "\\sqrt":
            self.take()
            n = self.group("[", "]").constant() if self.peek() == "[" else 2
            v = self.argument()
            if n is None or n < 2 or n != int(n):
                raise Unsupported("this root")
            n = int(n)
            c = v.constant()
            if c is not None and c < 0 and n % 2 == 0:
                raise ZeroDivisionError("the root is not real")
            if c is not None:
                near = Fraction(round(abs(c.numerator) ** (1 / n)), round(c.denominator ** (1 / n))) * (1 if c >= 0 else -1)
                if near ** n == c:
                    return v.other(near)
            def root(x):
                if x < 0 and n % 2 == 0:
                    raise ZeroDivisionError("the root is not real")
                return math.copysign(abs(x) ** (1 / n), x)
            return w.symbol(f"root{n}", (v,), root, lambda s: s ** v.other(n) - v)
        if t in ("\\lfloor", "\\lceil"):
            self.take()
            v = self.sum()
            self.take("\\r" + t[2:])
            if (c := v.constant()) is not None:
                return v.other(math.floor(c) if t == "\\lfloor" else math.ceil(c))
            return w.symbol(t, (v,), math.floor if t == "\\lfloor" else math.ceil)
        if t == "\\pi" or t == "e" and t not in self.values:
            self.take()
            return w.symbol(t, (), lambda: math.pi if t == "\\pi" else math.e)
        if t in ("\\log", "\\ln"):
            self.take()
            base = Ratio(w, {(): Fraction(10)})
            if t == "\\log" and self.peek() == "_":
                self.take()
                base = self.argument()
            v = self.input()
            args = (v,) if t == "\\ln" else (v, base)
            return w.symbol(t, args, lambda a, b=math.e: lines.real(lines.log(a) / lines.log(b)))
        if t[1:] in lines.FUNCTIONS:
            self.take()
            return w.symbol(t, (self.input(),), lambda a: lines.real(lines.FUNCTIONS[t[1:]](a)))
        if t.isalpha() and len(t) == 1 and not any(k[0] == t for k in self.world.rules):
            self.take()
            if self.peek() == "_":
                self.take()
                t += "_" + self.index()
            return self.values[t] if t in self.values else Ratio(w, {((t, 1),): Fraction(1)})
        return super().piece()


# ---- where a line may have no value ----

def coefficients(p, k):
    """{power of k: the polynomial in front of it}"""
    out = {}
    for m, c in p.items():
        rest = tuple((v, e) for v, e in m if v != k)
        out.setdefault(dict(m).get(k, 0), {})[rest] = c
    return out


def simple(c):
    """The same roots, each once: c over its common part with its slope. Highest power last."""
    def trim(a):
        while len(a) > 1 and not a[-1]:
            a = a[:-1]
        return a
    def divide(a, b):
        a, q = list(a), []
        while len(a) >= len(b):
            f = a[-1] / b[-1]
            q.append(f)
            a = [x - f * y for x, y in zip(a, [0] * (len(a) - len(b)) + b)][:-1]
        return q[::-1], trim(a or [Fraction(0)])
    a, b = c, trim([i * v for i, v in enumerate(c)][1:] or [Fraction(0)])
    while any(b):
        a, b = b, divide(a, b)[1]
    return divide(c, a)[0]


def gaps(texts, names, rules, complex_names=()):
    """Points where something that has to be nonzero is 0. The other letters get a few values."""
    world = World(rules)
    for tex in filter(None, texts):
        for side in (s for group in lines.statements(tex) for line in group for s in lines.split(line)[0]):
            for sign in ("+", "-") if "\\pm" in side or "\\mp" in side else ("+",):
                try:
                    world.read(side.replace("\\pm", sign).replace("\\mp", "-" if sign == "+" else "+"))
                except (ArithmeticError, ValueError, TypeError):
                    continue   # what was met before that point still counts
    for args, _ in list(world.symbols.values()):   # a log has no value at 0
        for a in args:
            if number(a.num) is None and a.num not in world.guards:
                world.guards.append(a.num)
    r, out = random.Random(3), []
    for guard in world.guards:
        inside = world.letters(guard)
        for k in sorted(inside & set(names)):
            for _ in range(3 if len(names) > 1 else 1):
                others = {n: Fraction(r.randint(-9, 9)) + Fraction(r.randint(0, 3), 4) for n in names if n != k}
                for x in zeros(world, guard, k, others, k in complex_names):
                    out.append({**others, k: x})
    return out


def roots(c, complex_ok=False):
    """Every root once, exact where it is a simple fraction. c: the coefficients, highest power last."""
    if len(c) < 2:
        return
    c = simple(c)
    while len(c) > 1:
        x = complex(lines.one_root([complex(a) for a in c]) if len(c) > 2 else -c[0] / c[1])
        near = Fraction(x.real).limit_denominator(1000)
        if abs(x.imag) <= 1e-10 * max(1, abs(x)):
            x = near if sum(a * near ** i for i, a in enumerate(c)) == 0 and all(isinstance(a, Fraction) for a in c) else x.real
        c = lines.divide_root(c, x)[0]
        if not isinstance(x, complex) or complex_ok:
            yield x


def zeros(world, p, k, others, complex_ok):
    if not any(v in world.symbols for m in p for v, _ in m):
        c = {}
        for power, front in coefficients(p, k).items():
            c[power] = sum((a * math.prod((others[v] ** e for v, e in m), start=Fraction(1)) for m, a in front.items()), Fraction(0))
        c = [c.get(i, Fraction(0)) for i in range(max(c) + 1)]
        while len(c) > 1 and not c[-1]:
            c.pop()
        out = []
        try:
            for x in roots(c, complex_ok):
                out.append(x)
        except (lines.Unreadable, ArithmeticError):
            pass
        return out
    def f(x):
        try:
            return world.at(p, {**{n: float(v) for n, v in others.items()}, k: x})
        except (ArithmeticError, ValueError):
            return None
    out, grid = [], [i / 4 + .013 for i in range(-160, 161)]
    for a, b in zip(grid, grid[1:]):
        u, v = f(a), f(b)
        if u is None or v is None or u * v > 0:
            continue
        for _ in range(80):
            mid = (a + b) / 2
            w = f(mid)
            if w is None:
                break
            a, b, u = (mid, b, w) if u * w > 0 else (a, mid, u)
        if (w := f(a)) is not None and abs(w) < 1e-9:
            near = Fraction(a).limit_denominator(1000)
            out.append(near if abs(near - a) < 1e-12 else a)
    return out


# ---- whether the answers are all of them ----

def order(m):
    return sum(m), tuple(-e for e in reversed(m))


def reduce(p, basis):
    p, out = dict(p), {}
    while p:
        m = max(p, key=order)
        for lead, g in basis:
            if all(a >= b for a, b in zip(m, lead)):
                shift, c = tuple(a - b for a, b in zip(m, lead)), p[m]
                for n, d in g.items():
                    t = tuple(a + b for a, b in zip(n, shift))
                    p[t] = p.get(t, 0) - c * d
                    if not p[t]:
                        del p[t]
                break
        else:
            out[m] = p.pop(m)
    return out


def groebner(polys):
    """Buchberger's method. Each entry is (leading monomial, polynomial with 1 in front of it)."""
    basis, pairs, work = [], [], 0
    def put(p):
        lead = max(p, key=order)
        p = {m: c / p[lead] for m, c in p.items()}
        for i, (other, _) in enumerate(basis):
            if any(a and b for a, b in zip(lead, other)):   # nothing in common: this pair gives nothing new
                pairs.append((order(tuple(map(max, lead, other))), i, len(basis)))
        basis.append((lead, p))
    for p in sorted(polys, key=lambda p: (max(map(sum, p)), len(p))):
        if p := reduce(p, basis):
            put(p)
    while pairs:
        pairs.sort(reverse=True)
        _, i, j = pairs.pop()
        work += len(basis[i][1]) + len(basis[j][1])
        if work > 6000 or len(basis) > 60:
            raise Unsupported("the proof takes too long")
        (a, p), (b, q) = basis[i], basis[j]
        top = tuple(map(max, a, b))
        s = {tuple(x + y - z for x, y, z in zip(m, top, a)): c for m, c in p.items()}
        for m, c in q.items():
            t = tuple(x + y - z for x, y, z in zip(m, top, b))
            s[t] = s.get(t, 0) - c
        if s := reduce({m: c for m, c in s.items() if c}, basis):
            put(s)
            if not any(basis[-1][0]):
                return basis[-1:]
    return basis


def squares(p):
    """[L, ...] if p is a sum of squares of these straight-line pieces, all with one sign. For real letters p = 0 makes each of them 0."""
    if max((sum(e for _, e in m) for m in p), default=0) != 2:
        return None
    names = ["", *sorted({v for m in p for v, _ in m})]
    a = {(u, v): Fraction(0) for u in names for v in names}
    for m, c in p.items():
        u, v = ([v for v, e in m for _ in range(e)] + ["", ""])[:2]
        a[u, v] += c / 2
        a[v, u] += c / 2
    signs, out = set(), []
    for v in reversed(names):
        d = a[v, v]
        if not d:
            if any(a[v, u] for u in names):
                return None
            continue
        signs.add(d > 0)
        row = {u: a[v, u] / d for u in names}
        out.append({((u, 1),) if u else (): c for u, c in row.items() if c})
        for s, t in list(a):
            a[s, t] -= d * row[s] * row[t]
    return out if len(signs) == 1 else None


def systems(problem, given):
    """Every choice of one alternative from the problem and one from what is given, as lists of single lines."""
    for group in itertools.product(lines.statements(problem), lines.statements(given) if given else [[]]):
        both = [[s, s.replace("\\pm", "-").replace("\\mp", "+")] if "\\pm" in s else [s] for s in sum(group, [])]
        for choice in itertools.product(*both):
            yield [s.replace("\\pm", "+").replace("\\mp", "-") for s in choice]


class System:
    """One list of lines that hold together, as polynomials. every: letters it has to hold for all values of."""
    def __init__(self, texts, rules, every):
        self.world, self.zero, self.orders, self.empty, self.open = World(rules), [], [], False, None
        for s in texts:
            if "\\mathbb" in s:
                continue
            sides, signs = lines.split(s)
            try:
                found = [self.world.read(side) for side in sides]
                for a, sign, b in zip(found, signs, found[1:]):
                    gap = a - b
                    if sign == "=":
                        self.zero.append(gap.num)
                    elif sign == "≠":
                        self.world.nonzero(gap)
                    elif number(gap.den) is not None:
                        self.orders.append((gap.num, sign))
            except ZeroDivisionError:
                self.empty = True   # no value there, so the line never holds
        for k in every:
            if any(k in self.world.letters(a.num) | self.world.letters(a.den) for args, _ in self.world.symbols.values() for a in args):
                raise Unsupported(f"it has to hold for every {k}")
            self.zero = [front for p in self.zero for front in coefficients(p, k).values()]
            self.world.guards = [g for g in self.world.guards if k not in self.world.letters(g)]
            self.orders = [o for o in self.orders if k not in self.world.letters(o[0])]
        self.zero = [p for p in self.zero if p]

    def proved(self, answers):
        """Whether every solution is one of the answers. An answer covers nothing where it divides by 0, so that case has to be empty by itself."""
        if self.empty:
            return True
        w, whole, known, read = self.world, self.world.guards, dict(self.world.known), []
        for a in answers:
            w.guards, old = list(whole), len(w.relations)
            picks = []
            for k, v in a.items():
                value = w.read(str(v))
                picks.append(add(mul({((k, 1),): Fraction(1)}, value.den), value.num, -1))
            read.append((picks, w.guards[len(whole):], w.relations[old:]))
            w.relations = w.relations[:old]
        w.guards, w.known = whole, known
        cases = list(itertools.islice(itertools.product(*([None, *guards] for _, guards, _ in read)), 65))
        if len(cases) > 64:
            return False
        for case in cases:   # for each answer: it has a value, or this guard of it is 0
            there = [r for r, zero in zip(read, case) if zero is None]
            guards = whole + [g for _, own, _ in there for g in own]
            zeros = [g for g in case if g is not None]
            if any(g in guards for g in zeros):
                continue
            if not self.covered([picks for picks, _, _ in there], self.zero + w.relations + [p for _, _, own in there for p in own] + zeros, guards):
                self.open = zeros and sorted(w.letters(zeros[0]))
                return False
        self.open = None
        return True

    def covered(self, picks, equal, guards):
        """Whether no point makes all of these 0, none of the guards, and misses every answer."""
        polys = []
        for p in equal:
            polys += squares(p) or [p]
        if guards:
            whole = {(("~", 1),): Fraction(1)}
            for g in guards:
                whole = mul(whole, g)
            polys.append(add(whole, {(): Fraction(1)}, -1))
        names = sorted({v for p in [*polys, *(q for pick in picks for q in pick), *(o for o, _ in self.orders)] for m in p for v, _ in m} | {"~~"})
        flat = lambda p: {tuple(dict(m).get(v, 0) for v in names): c for m, c in p.items()}
        polys = [flat(p) for p in polys if p]
        basis = groebner(polys)
        nothing = lambda b: any(not any(lead) for lead, _ in b)
        if nothing(basis):
            return True
        for p, sign in self.orders:
            left = reduce(flat(p), basis)
            if not any(any(m) for m in left) and not lines.holds(sum(left.values()), sign, 0):
                return True
        if not picks or math.prod(map(len, picks)) > 300:
            return False
        for pick in itertools.product(*picks):
            whole = {(): Fraction(1)}
            for p in pick:
                whole = mul(whole, p)
            if not reduce(flat(whole), basis):
                continue
            tail = flat(add(mul(whole, {(("~~", 1),): Fraction(1)}), {(): Fraction(1)}, -1))
            if not nothing(groebner([g for _, g in basis] + [tail])):
                return False
        return True

    def fading(self, point):
        """2^x is nearly 0 far to the left, but never 0. Near such a point decimals prove nothing."""
        for key, name in self.world.known.items():
            if key[0] in ("power", "\\exp") and not 1e-6 < abs(self.world.at({((name, 1),): Fraction(1)}, point)) < 1e6:
                return True
        return False

    def search(self, names):
        """Solutions found by going downhill from many places, in decimals or exact where that fits."""
        if self.empty or not names:
            return
        r, seen = random.Random(7), []
        def off(x):
            point = dict(zip(names, x))
            return [self.world.at(p, point) for p in self.zero]
        for n in range(60):
            far = (2, 6, 12, 40)[n % 4]
            x = [r.uniform(-far, far) for _ in names]
            try:
                now, damp = off(x), 1e-3
                for _ in range(60):
                    size = sum(v * v for v in now)
                    if size < 1e-26:
                        break
                    steps = [1e-6 * max(1, abs(v)) for v in x]
                    moved = [off([v + (h if i == j else 0) for i, v in enumerate(x)]) for j, h in enumerate(steps)]
                    slope = [[(a - b) / h for a, b in zip(m, now)] for m, h in zip(moved, steps)]
                    for _ in range(12):
                        a = [[sum(u * v for u, v in zip(p, q)) + (damp if i == j else 0) for j, q in enumerate(slope)] + [-sum(u * v for u, v in zip(p, now))] for i, p in enumerate(slope)]
                        there = [v + d for v, d in zip(x, solve(a))]
                        try:
                            new = off(there)
                        except (ArithmeticError, ValueError):
                            new = None
                        if new and sum(v * v for v in new) < size:
                            x, now, damp = there, new, damp / 10
                            break
                        damp = max(damp, 1e-12) * 10
                    else:
                        break
            except (ArithmeticError, ValueError, TypeError):
                continue
            if sum(v * v for v in now) > 1e-20 or max(map(abs, x)) > 1e4 or any(all(abs(a - b) < 1e-3 for a, b in zip(x, y)) for y in seen):
                continue
            seen.append(x)
            if self.fading(dict(zip(names, x))):
                continue
            near = [Fraction(v).limit_denominator(100) for v in x]
            near = [a if abs(a - v) < 1e-5 else v for a, v in zip(near, x)]
            try:
                x = near if all(abs(v) < 1e-11 for v in off(near)) else x
            except (ArithmeticError, ValueError):
                pass
            yield dict(zip(names, x))


def solve(a):
    n = len(a)
    for i in range(n):
        k = max(range(i, n), key=lambda j: abs(a[j][i]))
        a[i], a[k] = a[k], a[i]
        for j in range(n):
            if j != i:
                f = a[j][i] / a[i][i]
                a[j] = [u - f * v for u, v in zip(a[j], a[i])]
    return [row[n] / row[i] for i, row in enumerate(a)]


def listed(point, answers, rules):
    """Whether one of the answers gives this point. None if it isn't given because an answer divides by 0 there."""
    found = False
    for a in answers:
        try:
            if all(abs(lines.real(lines.value(str(v), {**point, **rules})) - point[k]) <= 1e-3 * max(1, abs(point[k])) for k, v in a.items()):
                return True
        except ZeroDivisionError as e:
            if not str(e).startswith(("the root", "a real log", "not a real")):
                found = None
    return found


def complete(problem, answers, rules, given=None, every=()):
    names = [n for n in lines.letters(problem + (f" \\\\ {given}" if given else "")) if n != "e" and n not in {k[0] for k in rules}]
    shown = {k for a in answers for k in a} | {n for a in answers for v in a.values() for n in lines.letters(str(v))}
    every = [k for k in every if k in names and k not in shown]
    loose = [k for k in names if k not in shown and k not in every] if answers else []
    why = "I could not prove that there are no others"
    try:
        found = [System(s, rules, every) for s in systems(problem, given)]
        fine = all([s.proved(answers) for s in found])
        fresh = any(number(a.num) is None for s in found for args, _ in s.world.symbols.values() for a in args)   # the root in an answer may not be real everywhere
    except (Unsupported, lines.Unreadable, TypeError, ArithmeticError) as e:
        fine, why, found = None, f"{why}: {e}", []
    if fine and not fresh:
        return None
    if loose:   # x is in the problem but in no answer: 6x+1 = A(x-2)+B is meant for every x
        try:
            found = [System(s, rules, every + loose) for s in systems(problem, given)]
            if fine is not True and all([s.proved(answers) for s in found]):
                return lines.Unverified(f"the list is complete only if the line is meant for every {', '.join(loose)}")
        except (Unsupported, lines.Unreadable, TypeError, ArithmeticError) as e:
            why = f"{why}: {e}" if ":" not in why else why
            found = []
    fixed = {*every, *loose}
    unknown = [n for n in names if n not in fixed]
    outside, silent = [], None
    for s in found:
        for p in s.search(unknown):
            if there := listed(p, answers, rules):
                continue
            if fixed:
                right = not s.orders and not any(abs(s.world.at(g, p)) < 1e-6 for g in s.world.guards)
            else:
                right = lines.truth(problem, {**p, **rules}) and (not given or lines.truth(given, {**p, **rules}))
            at = ", ".join(f"{k} = {v if isinstance(v, Fraction) else f'{v:.6g}'}" for k, v in p.items())
            if right and there is None:
                silent = at
                continue
            if right:
                return f"{at} solves it too"
            if all(isinstance(v, Fraction) for v in p.values()):
                outside.append(p)
    if fine:
        return None
    if 0 < len(outside) <= 4:   # solutions of the equations that a condition rules out
        try:
            if all([s.proved([*answers, *outside]) for s in found]):
                return None
        except (Unsupported, ArithmeticError):
            pass
    divides = next((s.open for s in found if s.open), None)
    if silent or divides:
        why = (f"{silent} solves it too, where an answer divides by 0" if silent else f"an answer divides by 0 for some {', '.join(divides)}, and the line may hold there too") + ". Add to the line that it isn't 0, or give that case as well"
    return lines.Unverified(why)


# ---- whether nothing solves it ----

def places(world, p, k):
    """Every number k can be where p is 0, and maybe a few more."""
    if not any(v in world.symbols for m in p for v, _ in m):
        front = {e: number(c) for e, c in coefficients(p, k).items()}
        return list(roots([front.get(i, Fraction(0)) for i in range(max(front) + 1)]))
    names = sorted({v for q in [p, *world.relations] for m in q for v, _ in m} | {k})
    flat = lambda q: {tuple(dict(m).get(v, 0) for v in names): c for m, c in q.items()}
    basis, rows = groebner([flat(q) for q in [p, *world.relations]]), []
    for n in range(17):   # the first power of k that the lower ones make up gives an equation in k alone
        row, mix = reduce(flat({((k, n),) if n else (): Fraction(1)}), basis), [Fraction(0)] * n + [Fraction(1)]
        for lead, other, its in rows:
            if c := row.get(lead):
                row = add(row, other, -c)
                mix = [a - c * b for a, b in itertools.zip_longest(mix, its, fillvalue=Fraction(0))]
        if not row:
            return list(roots(mix))
        lead = next(iter(row))
        c = row[lead]
        rows.append((lead, {m: a / c for m, a in row.items()}, [a / c for a in mix]))
    raise Unsupported("its solutions aren't single numbers")


def turns(problem, k, rules, given):
    """Every place where a line with one letter can change from false to true: a side meets the other, or something in it is 0."""
    out = set()
    for texts in systems(problem, given):
        world, gaps_ = World(rules), []
        try:
            for s in texts:
                if "\\mathbb" in s:
                    continue
                found = [world.read(side) for side in lines.split(s)[0]]
                gaps_ += [a - b for a, b in zip(found, found[1:])]
        except ZeroDivisionError:
            continue   # no value anywhere, so this choice never holds
        if any(not key[0].startswith(("root", "size")) for key in world.known):
            raise Unsupported("more than powers, roots and sizes")
        for p in [*world.guards, *(q for a in [*gaps_, *(a for args, _ in world.symbols.values() for a in args)] for q in (a.num, a.den))]:
            if number(p) is None:
                out |= set(places(world, p, k))
    return sorted(out)


def signed(p, above, least, real):
    """">" if p is more than 0 wherever it has a value, "≥" if it is at least 0, otherwise None. above and least: the letters known to be so."""
    if not p or any(c < 0 or any(v not in above and v not in least and (e % 2 or not real) for v, e in m) for m, c in p.items()):
        return None
    return ">" if any(all(v in above for v, _ in m) for m in p) else "≥"


def never(problem, rules, given, real=True):
    """Whether the signs alone rule it out: 2^x is never 0, and no size is less than 0."""
    for texts in systems(problem, given):
        world, out = World(rules), False
        world.any_size = not real
        for s in texts:
            if "\\mathbb" in s:
                continue
            sides, signs = lines.split(s)
            try:
                found = [world.read(side) for side in sides]
            except ZeroDivisionError:
                if not real:
                    raise
                out = True
                break
            above, least = set(), set()
            for key, name in world.known.items():
                args = world.symbols[name][0]
                if key[0] in ("e", "\\pi") or real and (key[0] == "\\exp" or key[0] == "power" and signed(args[0].num, above, least, real) == ">" and number(args[0].den)):
                    above.add(name)
                elif key[0].startswith("size") or real and re.fullmatch(r"root\d*[02468]", key[0]):
                    least.add(name)
            for a, sign, b in zip(found, signs, found[1:]):
                for gap, less, also in ((a - b, "<", "=≤"), (b - a, ">", "=≥")):
                    here = signed(gap.num, above, least, real) if number(gap.den) is not None else None
                    out |= bool(here) and sign == less or here == ">" and sign in also
        if not out:
            return False
    return True


def nothing(problem, k, rules, given=None, complex_ok=False):
    """None if no number solves this line with one letter, a sentence with one that does, or an Unverified."""
    if [n for n in lines.letters(problem + (f" \\\\ {given}" if given else "")) if n not in ("i", "e") and n not in {f[0] for f in rules}] != [k]:
        return lines.Unverified("complex numbers: I could not prove that nothing solves it") if complex_ok else complete(problem, [], rules, given)
    try:
        if never(problem, rules, given, not complex_ok):
            return None
    except (Unsupported, lines.Unreadable, TypeError, ArithmeticError):
        pass
    if complex_ok:
        return lines.Unverified("complex numbers: I could not prove that nothing solves it")
    try:
        at = turns(problem, k, rules, given)
    except (Unsupported, lines.Unreadable, TypeError, ArithmeticError):
        return complete(problem, [], rules, given)
    exact = [Fraction(x) for x in at] or [Fraction(0)]
    for x in [*at, *((a + b) / 2 for a, b in zip(exact, exact[1:])), exact[0] - 1, exact[-1] + 1]:
        here = {**rules, k: x, "_root": isinstance(x, float)}
        if lines.truth(problem, here) and (not given or lines.truth(given, here)):
            return f"{k} = {lines.label(x)} solves it too"
    return None
