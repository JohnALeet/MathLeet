"""Works out lines of algebra with numbers, so a lesson can't show a step that isn't true.

  truth(line, values)      whether an equation, an inequality or several of them hold: "2x+3=11", "x=2 \\text{ or } x=-1", "x+y=3 \\\\ x-y=1"
  value(expression, values)
  same(before, after, answers)      whether both lines say the same, tried at the answers and at many other values
"functions": {"f(x)": "2x+3", "f^{-1}(x)": "\\frac{x-3}{2}"} says which letters are functions. Then f(3), f(g(x)), (f \\circ g)(x) and f^{-1}(5) are worked out. Any other letter before a parenthesis is multiplied.
"given": "x > 0" says where the lines are meant to hold. Numbers are tried only there. "a = \\log_2(3)" in it names a value, so a stands for that number.
"complex": "z w" on a problem tries z and w at complex numbers too. Other free letters stay real. Use \\overline{z}, \\operatorname{Re}(z) and \\operatorname{Im}(z) for the conjugate, real part and imaginary part. Compare sizes such as |z-2| < 3; only real numbers can be ordered.
\\sin(x)^2 is the square of \\sin(x), as on the page. \\sin x^2 is the sine of x^2.
It reads the LaTeX the page shows, so the check and the page can't drift apart.
"""
import cmath
import itertools
import math
import random
import re
from fractions import Fraction
from numbers import Number

def quotient(a, b):
    if isinstance(a, (int, Fraction)) and isinstance(b, (int, Fraction)):
        return Fraction(a, b)
    return a / b


def log(v, complex_ok=False):
    if v == 0:
        raise ZeroDivisionError("the log of 0")
    if not complex_ok and (complex(v).imag or v.real < 0):
        raise ZeroDivisionError("a real log needs a positive argument")
    return cmath.log(v)


FUNCTIONS = {"sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan, "ln": log, "exp": cmath.exp}
RELATIONS = {"\\lt": "<", "\\gt": ">", "=": "=", "<": "<", ">": ">", "\\le": "≤", "\\leq": "≤", "\\ge": "≥", "\\geq": "≥", "\\ne": "≠", "\\neq": "≠"}
TOKEN = re.compile(r"\s+|(\d*\.\d+|\d+|\\[A-Za-z]+|\\[\\{}|]|[A-Za-z]|.)", re.S)
MARK = re.compile(r"\\(?:p\{[\w:-]+\}|x)\{")
GROUP = r"\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}"
OPEN = re.compile(rf"(?:[\^_]|\\sqrt\s*(?:\[[^\]]*\])?|\\[dt]?frac\s*(?:{GROUP}|[^{{}}\s\\])?)\s*$")   # what comes next is an argument


class Unreadable(ValueError):
    pass


class Unverified(str):
    """What answered() gives if every answer holds, but nothing proves that there are no others. It counts as wrong for whoever doesn't look."""


def known(functions, complex_names=()):
    """{"f": ("x", "2x+3")} from {"f(x)": "2x+3"}. The names go in with the values of the letters."""
    out = {"_complex_domain": True} if complex_names else {}
    for name, rule in (functions or {}).items():
        m = re.fullmatch(r"([A-Za-z])(\^\{-1\})?\(([A-Za-z])\)", name.replace(" ", ""))
        if not m or m[1] == m[3]:
            raise Unreadable(f"write a function as f(x) or f^{{-1}}(x), not {name}")
        out[m[1] + (m[2] or "")] = (m[3], rule)
    return out


def branch(letter, rules, x):
    """The rule for this input, from [(rule, condition), ...]. Rules that overlap have to agree, or there is no value."""
    if isinstance(x, Polynomial):
        raise TypeError("which rule applies depends on the input")
    fits = [rule for rule, when in rules if truth(when, {letter: x})]
    if not fits or len(fits) > 1 and not all(close(value(fits[0], {letter: x}), value(rule, {letter: x})) for rule in fits[1:]):
        raise ZeroDivisionError("no single rule covers this input")
    return fits[0]


def pieces(text, functions):
    """What the problem's own words say about a function with more than one rule, such as "For $x<3$, $f(x)=2x$. For $x\\ge 3$, $f(x)=x+5$."
    Gives (functions, unclear): there the function has [(rule, condition), ...] in place of the one rule the lesson picked, so an input can't use the
    wrong one. unclear: the names with a second rule whose condition I can't read."""
    out, unclear = dict(functions or {}), []
    tight = lambda t: re.sub(r"\s", "", bare(t))
    for name, own in (functions or {}).items():
        m = re.fullmatch(r"([A-Za-z])\(([A-Za-z])\)", name.replace(" ", ""))
        if not m:
            continue
        letter = m[2]
        head = rf"\s*{m[1]}\s*\(\s*{letter}\s*\)\s*="
        def usable(tex, statement):
            try:
                return letters(tex) in ([letter], []) and is_statement(tex) == statement
            except Unreadable:
                return False
        rules = {}
        if cases := re.search(rf"{head}\s*\\begin\{{cases\}}(.+?)\\end\{{cases\}}", text, re.S):
            for row in filter(str.strip, re.split(r"\\\\(?:\[[^\]]*\])?", cases[1])):
                rule, _, when = row.partition("&")
                rules.setdefault(tight(rule), set()).add(re.sub(r"\\text\{\s*(?:if|for|when)?\s*\}|,\s*$", "", when).strip())
        else:
            for rule in re.findall(rf"\$(?:[^$]*?,)?{head}([^$=]+)\$", text):
                if usable(rule, False):
                    rules.setdefault(tight(rule), set())
            for when, rule in re.findall(rf"\b(?:[Ff]or|[Ii]f|[Ww]hen)\s+\$([^$]+)\$,?\s+(?:let\s+|then\s+)?\${head}([^$=]+)\$", text):
                rules.setdefault(tight(rule), set()).add(when)
            for rule, when in re.findall(rf"\${head}([^$=]+)\$,?\s+(?:for|if|when)\s+\$([^$]+)\$", text):
                rules.setdefault(tight(rule), set()).add(when)
        rules = {rule: whens for rule, whens in rules.items() if whens or letter in letters(rule)}   # "for which $t(x)=11$" is a question
        other = [rule for rule in rules if rule != tight(own) and (rules[rule] or letter in letters(rule) and same(own, rule, given=None))]
        if not other and not rules.get(tight(own)):
            continue   # one rule for every input, or the same one in another form
        found = [(rule, when) for rule, whens in rules.items() for when in whens]
        if all(len(whens) == 1 for whens in rules.values()) and all(usable(when, True) for _, when in found):
            out[name] = found
        else:
            unclear.append(name)
    return out, unclear


def bare(tex):
    """The line without our own marks, sizes and spaces, which don't change what it says."""
    tex = tex.replace("$", "")
    tex = re.sub(r"\\operatorname\s*\{(Re|Im)\}", r"\\\1 ", tex)
    while m := MARK.search(tex):   # a mark has no parentheses on the page, so it gets none here
        depth, end = 1, m.end()
        while depth:
            if end >= len(tex):
                raise Unreadable(f"a mark is never closed: {tex}")
            depth += 0 if tex[end - 1] == "\\" else {"{": 1, "}": -1}.get(tex[end], 0)
            end += 1
        inside = tex[m.end():end - 1]
        if OPEN.search(tex[:m.start()]):   # x^\x{12} shows the whole 12 as the power
            inside = f"{{{inside}}}"
        tex = f"{tex[:m.start()]} {inside} {tex[end:]}"
    tex = tex.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("&", "")
    tex = re.sub(r"\\begin\{\w+\*?\}|\\end\{\w+\*?\}", "", tex)
    tex = re.sub(r"(?<![\d.])\d{1,3}(?:(?:\\,|\{,\})\d{3})+(?!\d)", lambda m: re.sub(r"\D", "", m[0]), tex)   # 10\,000 is one number
    return re.sub(r"\\(?:left|right|displaystyle|quad|qquad)(?![A-Za-z])|(?<!\\)\\[,;!: ]", " ", tex)


class Reader:
    def __init__(self, tex, values):
        self.t = [m[1] for m in TOKEN.finditer(tex) if m[1]]
        self.at, self.values, self.bars = 0, values, 0
        self.complex_ok = values.get("_complex") or values.get("_complex_domain") or "i" in self.t or any(isinstance(v, complex) and v.imag for v in values.values())

    def peek(self):
        return self.t[self.at] if self.at < len(self.t) else None

    def take(self, want=None):
        t = self.peek()
        if t is None or (want and t != want):
            raise Unreadable(f"expected {want or 'more'} but found {t or 'the end'} in {' '.join(self.t)}")
        self.at += 1
        return t

    def all(self):
        v = self.sum()
        if self.peek() is not None:
            raise Unreadable(f"I can't read {self.peek()} in {' '.join(self.t)}")
        return v

    def sum(self):
        if self.peek() in ("+", "-"):
            v = self.product() if self.take() == "+" else -self.product()
        else:
            v = self.product()
        while self.peek() in ("+", "-"):
            sign = self.take()
            if self.peek() in ("+", "-"):
                raise Unreadable(f"two signs in a row need parentheses: {' '.join(self.t)}")
            a, b = v, self.product()
            v = a + b if sign == "+" else a - b
            if self.values.get("_root") and not isinstance(v, (int, Fraction)) and abs(v) <= 1e-9 * max(abs(a), abs(b)):
                v = 0   # at the decimals of a root, x^2-2 is 0 and not 4e-16
        return v

    def starts(self):
        t = self.peek()
        return t is not None and (re.fullmatch(r"[\d.]+|[A-Za-z]", t) or t in ("(", "[", "{", "\\{", "\\frac", "\\sqrt", "\\pi", "\\log", "\\lfloor", "\\lceil", "\\overline", "\\Re", "\\Im") or t[1:] in FUNCTIONS or (t == "|" and not self.bars) or t == "\\lvert")

    def product(self):
        v = self.power()
        while True:
            if self.peek() in ("\\cdot", "\\times", "*"):
                self.take()
                v = v * self.power()
            elif self.peek() in ("/", "\\div"):
                self.take()
                v = quotient(v, self.power())
            elif self.starts():
                v = v * self.power()
            else:
                return v

    def power(self):
        v = self.piece()
        if self.peek() == "^":
            self.take()
            v = self.raised(v, self.argument())
        return v

    def raised(self, v, n):
        if v == 0 and n == 0:
            raise ZeroDivisionError("0 to the power 0")   # undefined there, like dividing by 0
        if not self.complex_ok and isinstance(v, Number) and isinstance(n, Number) and not v.imag and v.real < 0:
            if n.imag or (power := Fraction(n.real)).denominator % 2 == 0:
                raise ZeroDivisionError("the power is not real")
            if power.denominator != 1:
                return (-1 if power.numerator % 2 else 1) * (-v.real) ** power
        return v ** n

    def input(self):
        """What a function such as sin or log works on. Parentheses close it: \\sin(x)^2 squares the sine, \\sin x^2 squares x."""
        return self.piece() if self.peek() in ("(", "[") else self.power()

    def argument(self):
        if self.peek() == "{":
            return self.group("{", "}")
        if self.peek() == "-":
            raise Unreadable("put a negative power in braces")
        t = self.peek() or "{"
        letter = t.isalpha() and len(t) == 1 and not any(k[0] == t and isinstance(v, tuple) for k, v in self.values.items())
        if not (t[0].isdigit() or letter or t in ("{", "\\pi", "\\frac")):
            raise Unreadable(f"I can't read {t} in a power, a root or a fraction without braces: {' '.join(self.t)}")
        self.digit()
        if letter and self.t[self.at + 1:self.at + 2] == ["_"]:
            raise Unreadable(f"put a letter with an index in braces there: {' '.join(self.t)}")   # x^a_1 shows the 1 under the x
        return self.piece()

    def digit(self):
        """Without braces TeX takes one token: \\frac12x is half of x, and x^12 is x^1 times 2."""
        t = self.peek() or ""
        if len(t) > 1 and t[0].isdigit():
            if t[1] == ".":
                raise Unreadable(f"put {t} in braces")
            self.t[self.at:self.at + 1] = [t[0], t[1:]]

    def index(self):
        if self.peek() == "{":
            return self.word()
        self.digit()
        return self.take()

    def function(self):
        """The name of the function that comes next, or None. f^{-1} is the inverse, not 1 over f."""
        t = self.peek()
        if t is None or not any(k[0] == t and isinstance(v, tuple) for k, v in self.values.items()):
            return None
        name = self.take()
        if self.t[self.at:self.at + 5] == ["^", "{", "-", "1", "}"]:
            self.at += 5
            name += "^{-1}"
        if name not in self.values:
            raise Unreadable(f"no rule is given for {name}")
        return name

    def apply(self, names):
        if self.peek() != "(":
            raise Unreadable(f"{names[-1]} is a function, so it needs parentheses after it: {' '.join(self.t)}")
        v = self.group("(", ")")
        for name in reversed(names):   # the one written last works first
            letter, rule = self.values[name]
            if isinstance(rule, list):
                rule = branch(letter, rule, v)
            v = Reader(bare(rule), {**{k: f for k, f in self.values.items() if isinstance(f, tuple)}, letter: v, "_complex": self.complex_ok, "_root": self.values.get("_root")}).all()
        return v

    def chain(self):
        """The functions in (f \\circ g), or None if that isn't what comes next."""
        start, names = self.at, []
        self.take("(")
        while name := self.function():
            names.append(name)
            if self.peek() != "\\circ":
                break
            self.take()
        if len(names) > 1 and self.peek() == ")":
            self.take()
            return names
        self.at = start

    def group(self, a, b):
        self.take(a)
        bars, self.bars = self.bars, 0
        v = self.sum()
        self.take(b)
        self.bars = bars
        return v

    def piece(self):
        t = self.peek()
        pairs = {"(": ")", "[": "]", "{": "}", "\\{": "\\}"}
        if name := self.function():
            return self.apply([name])
        if t == "(" and "\\circ" in self.t and (names := self.chain()):
            return self.apply(names)
        if t in pairs:
            return self.group(t, pairs[t])
        self.take()
        if t is not None and re.fullmatch(r"\d*\.\d+|\d+", t):
            return Fraction(t) if "." in t else int(t)
        if t == "|" or t == "\\lvert":
            self.bars += 1
            v = self.sum()
            self.take("|" if t == "|" else "\\rvert")
            self.bars -= 1
            return abs(v)
        if t in ("\\lfloor", "\\lceil"):
            v = real(self.sum())
            self.take("\\r" + t[2:])
            slack = 0 if isinstance(v, (int, Fraction)) else 1e-9 if t == "\\lfloor" else -1e-9   # log_2(8) can come out just below 3
            return (math.floor if t == "\\lfloor" else math.ceil)(v + slack)
        if t in ("\\overline", "\\Re", "\\Im"):
            v = self.group("{", "}") if t == "\\overline" else self.group("(", ")")
            if isinstance(v, Polynomial):
                raise TypeError("complex parts need a numeric value")
            return v.conjugate() if t == "\\overline" else v.real if t == "\\Re" else v.imag
        if t == "\\frac":
            a, b = self.argument(), self.argument()
            return quotient(a, b)
        if t == "\\sqrt":
            n = self.group("[", "]") if self.peek() == "[" else 2
            v = complex(self.argument())
            if abs(v.imag) < 1e-12 and v.real < 0 and n % 2 == 1:
                return -((-v.real) ** (1 / n))   # the real odd root
            if not self.complex_ok and (v.imag or v.real < 0):
                raise ZeroDivisionError("the root is not real")
            return v ** (1 / n)
        if t == "\\pi":
            return math.pi
        if t == "\\log":
            base = 10
            if self.peek() == "_":
                self.take()
                base = self.argument()
            return log(self.input(), self.complex_ok) / log(base, self.complex_ok)
        if t == "\\ln":
            return log(self.input(), self.complex_ok)
        if t[1:] in FUNCTIONS:
            return FUNCTIONS[t[1:]](self.input())
        if re.fullmatch(r"[A-Za-z]", t):
            name = t
            if self.peek() == "_":
                self.take()
                name += "_" + self.index()
            if name in self.values:
                return self.values[name]
            if name in ("i", "e"):
                return 1j if name == "i" else math.e
            raise Unreadable(f"no value for {name}")
        raise Unreadable(f"I can't read {t}")

    def word(self):
        self.take("{")
        out = ""
        while self.peek() != "}":
            out += self.take()
        self.take("}")
        return out


def real(v):
    if isinstance(v, (int, float, Fraction)):
        return v
    v = complex(v)
    if abs(v.imag) > 1e-7 * max(1, abs(v)):
        raise ZeroDivisionError("not a real number")
    return v.real


def value(tex, values):
    return Reader(bare(tex), values).all()


def split(tex):
    """[side, relation, side, ...] of one line, only at the signs outside every brace."""
    parts, signs, depth, start = [], [], 0, 0
    for m in TOKEN.finditer(tex):
        t = m[1]
        if t in ("{", "}"):
            depth += 1 if t == "{" else -1
        elif t in RELATIONS and not depth:
            parts.append(tex[start:m.start()])
            signs.append(RELATIONS[t])
            start = m.end()
    return [*parts, tex[start:]], signs


def label(v):
    if isinstance(v, Fraction) and v.denominator > 1000:
        v = float(v)
    return str(v).replace("j", "i").strip("()") if isinstance(v, complex) else str(v)


def close(a, b):
    if isinstance(a, (int, Fraction)) and isinstance(b, (int, Fraction)):
        return a == b
    return abs(a - b) <= 1e-9 * max(1, abs(a), abs(b))   # powers and logs lose a few digits, and a right step must not fail for that


def holds(a, sign, b, complex_domain=False):
    if sign in "=≠":
        return close(a, b) == (sign == "=")
    if complex_domain and (a.imag or b.imag):
        raise Unreadable("Only real numbers can be ordered. Compare their sizes instead.")
    a, b = real(a), real(b)
    if close(a, b):
        return sign in "≤≥"
    return a < b if sign in "<≤" else a > b


def statements(tex):
    """[[line, ...], ...]: one of the groups holds if all its lines do. Rows under each other all hold, so an "or" reaches no further than its own row."""
    rows = [[[s.strip() for s in re.split(r"\\text\{\s*and\s*\}|\\land(?![a-z])|,", part) if s.strip()] for part in re.split(r"\\text\{\s*or\s*\}|\\lor(?![a-z])", row)]
            for row in re.split(r"\\\\", bare(tex)) if row.strip()]
    return [sum(choice, []) for choice in itertools.product(*rows)] if rows else [[]]


def is_statement(tex):
    return any(split(s)[1] for group in statements(tex) for s in group)


def truth(tex, values):
    """Whether the line holds. A side with no value there (division by 0) makes it false."""
    if "i" in tex and "i" in letters(tex):
        values = {**values, "_complex": True}
    def one(s):
        if m := re.fullmatch(r"([A-Za-z])\s*\\in\s*\\mathbb\{R\}", s):
            return not complex(values[m[1]]).imag
        sides, signs = split(s)
        if not signs:
            raise Unreadable(f"{s} says nothing that can be true or false")
        try:
            found = [Reader(side.replace("\\pm", "+"), values).all() for side in sides]
            return all(holds(a, sign, b, values.get("_complex_domain")) for a, sign, b in zip(found, signs, found[1:]))
        except (ZeroDivisionError, OverflowError):
            return False
    out = []
    for group in statements(tex):
        # "x = 3 ± 2" is short for two lines
        both = [[s, s.replace("\\pm", "-").replace("\\mp", "+")] if "\\pm" in s else [s] for s in group]
        out.append(all(any(one(v) for v in s) for s in both))
    return any(out)


def letters(tex):
    tex = re.sub(r"\\text\{[^}]*\}|\\\\|\\[A-Za-z]+", " ", bare(tex).replace(r"\mathbb{R}", ""))   # \\ first: in "\\y" the y is a letter, not part of a command
    return sorted(set(re.findall(r"[A-Za-z](?:_(?:\w|\{\w+\}))?", tex)))


def points(names, answers, seed=1, n=60, functions=None, given=None, extra=(), complex_names=()):
    """Values to try: every answer (its free letters filled in at random), numbers close to each answer, then others. Only where given holds."""
    rules = known(functions, complex_names)
    r = random.Random(seed)
    far = 1 if seed < 11 else 5   # later seeds look further out: an answer may have no value near zero
    number = lambda: r.choice([r.randint(-9*far, 9*far), round(r.uniform(-9*far, 9*far), 3), round(r.uniform(0, 4), 3)])
    def some(k):
        return complex(number(), number()) if k in complex_names else number()

    out = []
    for a, _ in itertools.product(answers, range(6)):
        p = {k: some(k) for k in names if k not in a}
        try:
            full = {**p, **{k: value(str(v), {**p, **rules}) for k, v in a.items()}}
        except ZeroDivisionError:
            continue
        out.append(full)
        out += [{**full, k: full[k] + d} for k in a for d in (1, -1, 0.01, -0.01)]
    grid = [{names[0]: k} for k in range(-30, 31)] if n and len(names) == 1 else []
    if grid and names[0] in complex_names:
        grid += [{names[0]: k*1j} for k in range(-30, 31) if k]
    out += list(extra) + grid + [{k: some(k) for k in names} for _ in range(n * (5 if given else 1))]
    named = [[m for part in group if (m := re.fullmatch(r"([A-Za-z])\s*=(.+)", part))] for group in statements(given)] if given else []
    if any(named):   # "x = 0 or x = 2": each alternative names its own values
        tries, out = out, []
        for group, p in itertools.product(named, tries):
            p = dict(p)
            try:
                for m in group:
                    p[m[1]] = value(m[2], {**p, **rules})
            except ZeroDivisionError:
                continue
            out.append(p)
    return [p for p in out if truth(given, {**p, **rules})] if given else out


def inequality_points(texs, name, rules):
    """For linear comparisons the change in the gap gives the exact boundary.
    For other comparisons it only suggests extra places to try."""
    cuts = set()
    for tex in filter(None, texs):
        for group in statements(tex):
            for s in group:
                sides, signs = split(s)
                for a, sign, b in zip(sides, signs, sides[1:]):
                    if sign not in "<>≤≥":
                        continue
                    try:
                        gaps = [real(value(a, {**rules, name: x}) - value(b, {**rules, name: x})) for x in (0, 1)]
                        cuts.add(gaps[0] / (gaps[0] - gaps[1]))
                    except (ArithmeticError, Unreadable):
                        continue
    cuts = sorted(x for x in cuts if math.isfinite(x))
    if cuts:
        return [{name: x} for x in [*cuts, cuts[0]-1, cuts[-1]+1, *((a+b)/2 for a, b in zip(cuts, cuts[1:]))]]
    return []


def number_points(texs, name):
    """A gap or a turn far from 0 is near a number in the line: (x-100)/(x-100) at 100, and 2x-100 at 50."""
    big = {float(c) for tex in filter(None, texs) for c in re.findall(r"\d+(?:\.\d+)?", bare(tex)) if 30 < float(c) <= 1e6}
    return [{name: sign * (c / k + d)} for c in sorted(big) for k in (1, 2, 3, 4, 5) for d in (0, .5, -.5, 1.5, -1.5) for sign in (1, -1)]


def curve_points(texs, names, rules):
    """Slice each curve in both directions. Fit a quadratic to each slice;
    same() checks the candidate points on the actual equations."""
    for tex in texs:
        for group in statements(tex):
            for line in group:
                sides, signs = split(line)
                if signs != ["="]:
                    continue
                for x, y in (names, names[::-1]):
                    def coefficients(t):
                        gaps = []
                        for u in (-1, 0, 1):
                            p = {**rules, x: t, y: u}
                            gaps.append(real(value(sides[0], p) - value(sides[1], p)))
                        lo, c, hi = gaps
                        return (hi + lo) / 2 - c, (hi - lo) / 2, c

                    ts = [0, 1, -1, 2, -2, .5, -.5, 5, -5]
                    try:
                        # The discriminant reaches its peak inside an ellipse,
                        # even if none of the ordinary slices cross it.
                        ds = [b*b - 4*a*c for a,b,c in map(coefficients, (-1, 0, 1))]
                        curvature = (ds[0]+ds[2])/2 - ds[1]
                        center = (ds[0]-ds[2]) / (4*curvature)
                        ts.append(center)
                        a, b, c = coefficients(center)
                        if curvature < 0 and (peak := b*b - 4*a*c) > 0:
                            radius = math.sqrt(peak / -curvature)
                            ts.extend([center-radius/2, center+radius/2])
                    except (ArithmeticError, Unreadable):
                        pass
                    for t in ts:
                        try:
                            a, b, c = coefficients(t)
                            if a and (d := b*b - 4*a*c) >= 0:
                                for sign in (-1, 1):
                                    yield {x: t, y: (-b + sign*math.sqrt(d))/(2*a)}
                            elif not a and b:
                                yield {x: t, y: -c/b}
                        except (ArithmeticError, Unreadable):
                            continue


def same(before, after, answers=(), only=False, functions=None, given=None, none=False, complex_names=()):
    """None if both lines say the same everywhere we look, or a sentence about where they don't. only: the second may allow more (squaring)."""
    import exact   # it reads with this file
    rules = known(functions, complex_names)
    names = sorted((set(letters(before)) | set(letters(after)) | (set(letters(given)) if given else set()) | {k for a in answers for k in a}) - {k[0] for k in rules})
    names = [n for n in names if not (n in ("i", "e") and not any(n in a for a in answers))]
    said, tried = is_statement(before), 0
    if said != is_statement(after):
        return "one line has an equals sign and the other doesn't"
    extra = inequality_points((before, after, given), names[0], rules) if said and len(names) == 1 else []
    if len(names) == 1:
        extra += number_points((before, after, given), names[0])
    curve = said and len(names) == 2 and any("=" in split(line)[1] for group in statements(before) for line in group)
    complex_ok = "i" in letters(before) or "i" in letters(after)
    witnessed = False
    if curve and (not answers or given):   # a condition can rule out every value filled in for a free letter
        extra = curve_points((before, after), names, rules)
    tries = points(names, answers, functions=functions, given=given, extra=extra, complex_names=complex_names)
    roots = exact.gaps((before, after), names, rules, complex_names)
    for p in tries + [{**p, "_root": True} for p in roots if not given or truth(given, {**p, **rules, "_root": True})]:
        at = ", ".join(f"{k} = {label(v)}" for k, v in p.items() if k != "_root")
        p = {**p, **rules}
        if complex_ok:
            p["_complex"] = True
        if said:
            a, b = truth(before, p), truth(after, p)
            witnessed |= a
            if a and not b or b and not a and not only:
                return f"at {at} the first line is {'true' if a else 'false'} and the next is {'true' if b else 'false'}"
            tried += 1
        else:
            try:
                def side(tex):
                    try:
                        return value(tex, p)
                    except ZeroDivisionError:
                        return None
                a, b = side(before), side(after)
            except OverflowError:
                continue
            if a is None or b is None:
                if a is not b:
                    return f"at {at} only the {'second' if a is None else 'first'} line has a value"
                continue
            if not close(a, b):
                return f"at {at} the first is {a:.6g} and the next is {b:.6g}"
            tried += 1
    if curve and not witnessed and not none:
        return "No point tried satisfies the first equation."
    return None if tried else "there was no value at which both could be worked out"


def vanishing(tex, values):
    """27^{-41} and 9^{-39} are both nearly 0, but not equal. True if that is all that makes an equation look right."""
    for sides, signs in (split(s) for group in statements(tex) for s in group):
        if signs == ["="]:
            a, b = (abs(Reader(side.replace("\\pm", "+"), values).all()) for side in sides)
            if 0 < a < 1e-7 and 0 < b < 1e-7 and abs(a - b) > 1e-6 * max(a, b):
                return True
    return False


class Polynomial:
    """Coefficients in ascending powers. Let Reader do the same arithmetic on
    coefficients that it does on numbers; other expressions keep the grid check."""
    def __init__(self, *coeffs):
        c = list(coeffs)
        while len(c) > 1 and not c[-1]:
            c.pop()
        self.c = c

    def __add__(self, other):
        b = other.c if isinstance(other, Polynomial) else [other]
        return Polynomial(*(a+b for a, b in itertools.zip_longest(self.c, b, fillvalue=0)))

    __radd__ = __add__

    def __neg__(self):
        return Polynomial(*(-a for a in self.c))

    def __sub__(self, other):
        return self + -other

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        b = other.c if isinstance(other, Polynomial) else [other]
        out = [0] * (len(self.c) + len(b) - 1)
        for i, a in enumerate(self.c):
            for j, v in enumerate(b):
                out[i+j] += a*v
        return Polynomial(*out)

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, Polynomial):
            return NotImplemented
        return Polynomial(*(a/other for a in self.c))

    def __pow__(self, n):
        if not isinstance(n, int) or n < 0:
            return NotImplemented
        if len(self.c) == 1:
            return Polynomial(self.c[0] ** n)
        if n * (len(self.c)-1) > 256:
            raise Unreadable("The polynomial degree is too large to check.")
        result = Polynomial(1)
        for _ in range(n):
            result *= self
        return result


def divide_root(c, x):
    """Synthetic division by (X-x), with its remainder."""
    q = [c[-1]]
    for a in reversed(c[1:-1]):
        q.append(a + x*q[-1])
    return q[::-1], c[0] + x*q[-1]


def one_root(c):
    """Laguerre iteration on the polynomial and its first two derivatives."""
    n = len(c)-1
    if n == 1:
        return -c[0]/c[1]
    x = 0j
    for step in range(120):
        p, dp, half_ddp = c[-1], 0, 0
        for a in reversed(c[:-1]):
            half_ddp = x*half_ddp + dp
            dp = x*dp + p
            p = x*p + a
        if not p:
            return x
        delta = cmath.sqrt((n-1)*((n-1)*dp**2 - 2*n*p*half_ddp))
        divisor = max((dp+delta, dp-delta), key=abs)
        if not divisor:  # a symmetric starting point, as in x^4 = 1
            x += 1 + .5j
            continue
        change = n*p/divisor
        x -= change
        if abs(change) <= 1e-13 * max(1, abs(x)):
            return x
    raise Unreadable("The roots could not be separated accurately.")


def polynomial_answers(problem, k, rules, right, given, real_only, whole=None):
    sides, signs = split(bare(problem))
    if signs != ["="]:
        return False, None
    p = {**rules, k: Polynomial(0, 1)}
    try:
        poly = value(sides[0], p) - value(sides[1], p)
    except (TypeError, ZeroDivisionError):  # not a polynomial in k
        return False, None
    if not isinstance(poly, Polynomial) or len(poly.c) == 1:
        return False, None
    c = poly.c
    # Remove the stated roots first, including repetitions. This avoids
    # asking a numerical solver to separate copies of the same root.
    for root in right:
        while len(c) > 1:
            q, remainder = divide_root(c, root)
            scale = sum(abs(a)*abs(root)**j for j, a in enumerate(c))
            if abs(remainder) > 1e-14*scale:
                break
            c = q
    while len(c) > 1:
        x = complex(one_root(c))
        c, _ = divide_root(c, x)
        if abs(x.imag) <= 1e-12 * abs(x):
            x = x.real
        elif real_only:
            continue
        try:
            for side in sides:  # x^0 still excludes zero in the original line
                value(side, {**rules, k: x})
        except ZeroDivisionError:
            continue
        if whole and not truth(problem, {**whole, k: x}):
            continue
        if (not given or truth(given, {**rules, k: x})) and not any(close(x, v) for v in right):
            label = f"{x:.8g}".replace("j", "i").strip("()")
            return True, f"{k} = {label} solves it too"
    return True, None


def answered(problem, answers, functions=None, given=None, real_only=False, complex_names=(), every=()):
    """None if the answers hold and are complete, or a sentence about what is wrong. An unproved list gives an Unverified. The answers to a problem with only < or > are examples, not a list. every: the letters
    a line has to hold for all values of, as in "find A so that 2x = Ax for every x"."""
    rules = known(functions, complex_names)
    names = [n for n in letters(problem) if n not in ("i", "e") and n not in {k[0] for k in rules}]
    if given:
        constants = {"i", "e"} if complex_names else set()
        for a in answers:
            if not any(set(letters(str(v))) - constants for v in a.values()):
                p = {k: value(str(v), rules) for k, v in a.items()}
                if set(letters(given)) <= {*p, *constants} and not truth(given, {**rules, **p}):   # a condition on another letter is tried below
                    return f"an answer is outside {given}"
    tried, stride = False, 1 + 4 * max(1, len(answers[0]) if answers else 1)
    for seed in range(1, 21):   # a root such as sqrt(x^2 - 64) has no value for most of what is tried first
        for p in points(names, answers, seed=seed, n=0, complex_names=complex_names)[::stride]:
            if given and set(letters(given)) <= {*p, *rules} and not truth(given, {**p, **rules}):
                continue   # a free letter fell outside the stated condition
            tried = True
            if not truth(problem, {**p, **rules}):
                return f"{p} doesn't solve it"
        if tried:
            break
    if not names and not answers and truth(problem, rules):
        return "it has no letter and it is true, so it isn't without a solution"
    if answers and names and not tried:
        return "no answer could be tried" + (f" where {given} holds" if given else "")
    signs = {sign for group in statements(problem) for s in group for sign in split(s)[1]}
    if len(names) == 1 and (names[0] in complex_names or not answers or "=" in signs):
        k, right = names[0], [value(str(a[names[0]]), rules) for a in answers]
        if real_only and any(complex(v).imag for v in right):
            return "An answer is not real."
        # A function with several rules: take each rule by itself, and keep the roots that hold for the whole function.
        several = [name for name, f in rules.items() if isinstance(f, tuple) and isinstance(f[1], list)]
        checks = [polynomial_answers(problem, k, {**rules, **{n: (rules[n][0], rule) for n, (rule, _) in zip(several, choice)}}, right, given, real_only, rules if several else None)
                  for choice in itertools.product(*(rules[n][1] for n in several))]
        if wrong := next((w for _, w in checks if w), None):
            return wrong
        if all(checked for checked, _ in checks):
            return None
        if not answers:
            import exact   # it reads with this file
            if not isinstance(none := exact.nothing(problem, k, rules, given, k in complex_names), Unverified):
                return none
        samples = sorted({q / d for d in (1, 2, 3, 4, 5) for q in range(-40 * d, 40 * d + 1)})
        if k in complex_names:
            samples.extend(p[k] for p in points(names, [], complex_names=complex_names))
        for x in samples:
            if truth(problem, {k: x, **rules}) and not vanishing(problem, {k: x, **rules}) and (not given or truth(given, {k: x, **rules})) and not any(close(x, v) for v in right):
                return f"{k} = {label(x)} solves it too"
        if not answers:
            return none   # no number we tried solves it, and that proves nothing
        # A^(x+c) / B^(x+d) is strictly monotone for distinct positive bases.
        power = rf"([1-9]\d*)\s*\^\s*\{{\s*{re.escape(k)}\s*(?:[+-]\s*\d+)?\s*\}}"
        if not complex_names and (m := re.fullmatch(rf"\s*{power}\s*=\s*{power}\s*", bare(problem))) and m[1] != m[2]:
            sides, _ = split(bare(problem))
            if any(isinstance(x, int) and isinstance(a := value(sides[0], {k: x}), int) and a == value(sides[1], {k: x}) for x in right):
                return None
        return Unverified("I could not prove that there are no others")
    if len(names) > 1 and (not answers or "=" in signs):
        import exact   # it reads with this file
        return Unverified("complex numbers: I could not prove that there are no others") if complex_names else exact.complete(problem, answers, rules, given, every)
    return None
