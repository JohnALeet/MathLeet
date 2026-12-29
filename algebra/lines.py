"""Works out lines of algebra with real numbers, so a lesson can't show a step that isn't true.

  truth(line, values)      whether an equation, an inequality or several of them hold: "2x+3=11", "x=2 \\text{ or } x=-1", "x+y=3 \\\\ x-y=1"
  value(expression, values)
  same(before, after, answers)      whether both lines say the same, tried at the answers and at many other values
"functions": {"f(x)": "2x+3", "f^{-1}(x)": "\\frac{x-3}{2}"} says which letters are functions. Then f(3), f(g(x)), (f \\circ g)(x) and f^{-1}(5) are worked out. Any other letter before a parenthesis is multiplied.
"given": "x > 0" says where the lines are meant to hold. Numbers are tried only there. "a = \\log_2(3)" in it names a value, so a stands for that number.
It reads the LaTeX the page shows, so the check and the page can't drift apart.
"""
import cmath
import itertools
import math
import random
import re

def log(v):
    if v == 0:
        raise ZeroDivisionError("the log of 0")
    return cmath.log(v)


FUNCTIONS = {"sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan, "ln": log, "exp": cmath.exp}
RELATIONS = {"=": "=", "<": "<", ">": ">", "\\le": "≤", "\\leq": "≤", "\\ge": "≥", "\\geq": "≥", "\\ne": "≠", "\\neq": "≠"}
TOKEN = re.compile(r"\s+|(\d+\.\d+|\d+|\\[A-Za-z]+|\\[\\{}|]|[A-Za-z]|.)", re.S)
MARK = re.compile(r"\\(?:p\{[\w:-]+\}|x)\{")


class Unreadable(ValueError):
    pass


def known(functions):
    """{"f": ("x", "2x+3")} from {"f(x)": "2x+3"}. The names go in with the values of the letters."""
    out = {}
    for name, rule in (functions or {}).items():
        m = re.fullmatch(r"([A-Za-z])(\^\{-1\})?\(([A-Za-z])\)", name.replace(" ", ""))
        if not m or m[1] == m[3]:
            raise Unreadable(f"write a function as f(x) or f^{{-1}}(x), not {name}")
        out[m[1] + (m[2] or "")] = (m[3], rule)
    return out


def bare(tex):
    """The line without our own marks, sizes and spaces, which don't change what it says."""
    tex = tex.replace("$", "")
    while m := MARK.search(tex):   # a mark has no parentheses on the page, so it gets none here
        depth, end = 1, m.end()
        while depth:
            if end >= len(tex):
                raise Unreadable(f"a mark is never closed: {tex}")
            depth += 0 if tex[end - 1] == "\\" else {"{": 1, "}": -1}.get(tex[end], 0)
            end += 1
        tex = f"{tex[:m.start()]} {tex[m.end():end - 1]} {tex[end:]}"
    tex = tex.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("&", "")
    tex = re.sub(r"\\begin\{\w+\*?\}|\\end\{\w+\*?\}", "", tex)
    return re.sub(r"\\(?:left|right|displaystyle|quad|qquad)(?![A-Za-z])|(?<!\\)\\[,;!: ]", " ", tex)


class Reader:
    def __init__(self, tex, values):
        self.t = [m[1] for m in TOKEN.finditer(tex) if m[1]]
        self.at, self.values, self.bars = 0, values, 0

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
        v = 0
        if self.peek() in ("+", "-"):
            v = self.product() if self.take() == "+" else -self.product()
        else:
            v = self.product()
        while self.peek() in ("+", "-"):
            sign = self.take()
            if self.peek() in ("+", "-"):
                raise Unreadable(f"two signs in a row need parentheses: {' '.join(self.t)}")
            v = v + self.product() if sign == "+" else v - self.product()
        return v

    def starts(self):
        t = self.peek()
        return t is not None and (re.fullmatch(r"[\d.]+|[A-Za-z]", t) or t in ("(", "[", "{", "\\{", "\\frac", "\\sqrt", "\\pi", "\\log", "\\lfloor", "\\lceil") or t[1:] in FUNCTIONS or (t == "|" and not self.bars) or t == "\\lvert")

    def product(self):
        v = self.power()
        while True:
            if self.peek() in ("\\cdot", "\\times", "*"):
                self.take()
                v = v * self.power()
            elif self.peek() in ("/", "\\div"):
                self.take()
                v = v / self.power()
            elif self.starts():
                v = v * self.power()
            else:
                return v

    def power(self):
        v = self.piece()
        if self.peek() == "^":
            self.take()
            n = self.argument()
            if v == 0 and n == 0:
                raise ZeroDivisionError("0 to the power 0")   # undefined there, like dividing by 0
            v = v ** n
        return v

    def argument(self):
        if self.peek() == "{":
            return self.group("{", "}")
        if self.peek() == "-":
            raise Unreadable("put a negative power in braces")
        return self.piece()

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
            v = Reader(bare(rule), {**{k: f for k, f in self.values.items() if isinstance(f, tuple)}, letter: v}).all()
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
        if t is not None and re.fullmatch(r"[\d.]+", t):
            return float(t) if "." in t else int(t)
        if t == "|" or t == "\\lvert":
            self.bars += 1
            v = self.sum()
            self.take("|" if t == "|" else "\\rvert")
            self.bars -= 1
            return abs(v)
        if t in ("\\lfloor", "\\lceil"):
            v = self.sum()
            self.take("\\r" + t[2:])
            return (math.floor if t == "\\lfloor" else math.ceil)(real(v) + (1e-9 if t == "\\lfloor" else -1e-9))
        if t == "\\frac":
            a, b = self.argument(), self.argument()
            return a / b
        if t == "\\sqrt":
            n = self.group("[", "]") if self.peek() == "[" else 2
            v = complex(self.argument())
            if abs(v.imag) < 1e-12 and v.real < 0 and n % 2 == 1:
                return -((-v.real) ** (1 / n))   # the real odd root
            return v ** (1 / n)
        if t == "\\pi":
            return math.pi
        if t == "\\log":
            base = 10
            if self.peek() == "_":
                self.take()
                base = self.argument()
            return log(self.power()) / log(base)
        if t[1:] in FUNCTIONS:
            return FUNCTIONS[t[1:]](self.power())
        if re.fullmatch(r"[A-Za-z]", t):
            name = t
            if self.peek() == "_":
                self.take()
                name += "_" + (self.take() if self.peek() != "{" else self.word())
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


def close(a, b):
    return abs(a - b) <= 1e-7 * max(1, abs(a), abs(b))


def holds(a, sign, b):
    if sign in "=≠":
        return close(a, b) == (sign == "=")
    a, b = real(a), real(b)
    if close(a, b):
        return sign in "≤≥"
    return a < b if sign in "<≤" else a > b


def statements(tex):
    """[[line, ...], ...]: one of the groups holds if all its lines do."""
    either = re.split(r"\\text\{\s*or\s*\}|\\lor(?![a-z])", bare(tex))
    return [[s.strip() for s in re.split(r"\\\\|\\text\{\s*and\s*\}|\\land(?![a-z])|,", part) if s.strip()] for part in either]


def is_statement(tex):
    return any(split(s)[1] for group in statements(tex) for s in group)


def truth(tex, values):
    """Whether the line holds. A side with no value there (division by 0) makes it false."""
    def one(s):
        sides, signs = split(s)
        if not signs:
            raise Unreadable(f"{s} says nothing that can be true or false")
        try:
            found = [Reader(side.replace("\\pm", "+"), values).all() for side in sides]
            return all(holds(a, sign, b) for a, sign, b in zip(found, signs, found[1:]))
        except (ZeroDivisionError, OverflowError):
            return False
    out = []
    for group in statements(tex):
        # "x = 3 ± 2" is short for two lines
        both = [[s, s.replace("\\pm", "-").replace("\\mp", "+")] if "\\pm" in s else [s] for s in group]
        out.append(all(any(one(v) for v in s) for s in both))
    return any(out)


def letters(tex):
    tex = re.sub(r"\\text\{[^}]*\}|\\[A-Za-z]+", " ", bare(tex))
    return sorted(set(re.findall(r"[A-Za-z](?:_(?:\w|\{\w+\}))?", tex)))


def points(names, answers, seed=1, n=60, functions=None, given=None):
    """Values to try: every answer (its free letters filled in at random), numbers close to each answer, then others. Only where given holds."""
    rules = known(functions)
    r = random.Random(seed)
    some = lambda: r.choice([r.randint(-9, 9), round(r.uniform(-9, 9), 3), round(r.uniform(0, 4), 3)])
    out = []
    for a, _ in itertools.product(answers, range(6)):
        p = {k: some() for k in names if k not in a}
        try:
            full = {**p, **{k: value(str(v), {**p, **rules}) for k, v in a.items()}}
        except ZeroDivisionError:
            continue
        out.append(full)
        out += [{**full, k: full[k] + d} for k in a for d in (1, -1, 0.01, -0.01)]
    grid = [{names[0]: k} for k in range(-30, 31)] if n and len(names) == 1 else []
    out += grid + [{k: some() for k in names} for _ in range(n * (5 if given else 1))]
    named = [m for part in statements(given)[0] if (m := re.fullmatch(r"([A-Za-z])\s*=(.+)", part))] if given else []
    for p in out if named else []:
        for m in named:
            p[m[1]] = value(m[2], {**p, **rules})
    return [p for p in out if truth(given, {**p, **rules})] if given else out


def same(before, after, answers=(), only=False, functions=None, given=None):
    """None if both lines say the same everywhere we look, or a sentence about where they don't. only: the second may allow more (squaring)."""
    rules = known(functions)
    names = sorted((set(letters(before)) | set(letters(after)) | (set(letters(given)) if given else set()) | {k for a in answers for k in a}) - {k[0] for k in rules})
    names = [n for n in names if not (n in ("i", "e") and not any(n in a for a in answers))]
    said, tried = is_statement(before), 0
    if said != is_statement(after):
        return "one line has an equals sign and the other doesn't"
    for p in points(names, answers, functions=functions, given=given):
        at = ", ".join(f"{k} = {v}" for k, v in p.items())
        p = {**p, **rules}
        if said:
            a, b = truth(before, p), truth(after, p)
            if a and not b or b and not a and not only:
                return f"at {at} the first line is {'true' if a else 'false'} and the next is {'true' if b else 'false'}"
            tried += 1
        else:
            try:
                a, b = value(before, p), value(after, p)
            except (ZeroDivisionError, OverflowError):
                continue
            if not close(a, b):
                return f"at {at} the first is {a:.6g} and the next is {b:.6g}"
            tried += 1
    return None if tried else "there was no value at which both could be worked out"


def vanishing(tex, values):
    """27^{-41} and 9^{-39} are both nearly 0, but not equal. True if that is all that makes an equation look right."""
    for sides, signs in (split(s) for group in statements(tex) for s in group):
        if signs == ["="]:
            a, b = (abs(Reader(side.replace("\\pm", "+"), values).all()) for side in sides)
            if 0 < a < 1e-7 and 0 < b < 1e-7 and abs(a - b) > 1e-6 * max(a, b):
                return True
    return False


def answered(problem, answers, functions=None, given=None):
    """None if the answers hold and no other simple number does, or a sentence about what is wrong."""
    rules = known(functions)
    names = [n for n in letters(problem) if n not in ("i", "e") and n not in {k[0] for k in rules}]
    if given and not all(truth(given, {k: value(str(v), {}) for k, v in a.items()}) for a in answers if not any(letters(str(v)) for v in a.values())):
        return f"an answer is outside {given}"
    for p in points(names, answers, n=0)[:: 1 + 4 * max(1, len(answers[0]) if answers else 1)]:
        if not truth(problem, {**p, **rules}):
            return f"{p} doesn't solve it"
    if len(names) == 1 and not re.search(r"[<>]|\\[lg]e", problem):
        k, right = names[0], [value(str(a[names[0]]), {}) for a in answers]
        for x in sorted({q / d for d in (1, 2, 3, 4, 5) for q in range(-40 * d, 40 * d + 1)}):
            if truth(problem, {k: x, **rules}) and not vanishing(problem, {k: x, **rules}) and (not given or truth(given, {k: x})) and not any(close(x, v) for v in right):
                return f"{k} = {x} solves it too"
    return None
