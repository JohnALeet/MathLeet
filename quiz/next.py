#!/usr/bin/env python3
"""The next problem to copy down: first the student's own recent slips, then the bank in quiz/spoken.json.

  next.py give                 choose one. Asked again, it gives another one
  next.py now                  the one that is waiting to be worked on
  next.py right | again        what came of it: the whole problem holds, or something slipped
  next.py sheet OUT.html [N]   a page to print, with room to work and no answers
  next.py check [FILE]         everything that is wrong with the bank, or with a draft of it

The bank is a list of {"id": "distribute-1", "skill": "distributing", "level": 1 to 3, "math": LaTeX without dollar signs, "do": "Solve for x.",
"say": all that is read out, with the instruction in it, "slow": the same words in short pieces with commas, "check": one line of LaTeX, "answers": [{"x": "4"}]}.
For an expression or an inequality, check is [problem, answer] and there are no answers. For a function, math is "f(x)=x+4", do is "Find f of three."
and check is ["3+4", "7"].

data/next.json has the one that is waiting and what was given before: {"waiting": problem or null, "given": [{"id", "source", "skill", "level", "at", "right"}]}.
A slip is read out only if My week has a paper problem for it that is easy to follow by ear. For the others (choose, legal or not, long
lines, not written yet) there is a bank problem of the same skill. That one says nothing about the slip, so My week stays as it was.
"""
import fcntl
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("quiz", "home", "algebra", "facet") if str(ROOT / d) not in sys.path]
import lines  # noqa: E402
import myweek  # noqa: E402
import rewrites  # noqa: E402
import tex  # noqa: E402
import xp  # noqa: E402

DATA, read = myweek.DATA, myweek.read
BANK = ROOT / "quiz" / "spoken.json"
TOLD = ("id", "source", "skill", "math", "do", "say", "slow")   # all that leaves here. Never the answer
DAYS = 7      # a bank problem isn't given again this soon, unless there is no other
SKIPPED = 3   # a slip that was passed over comes back after this many others
MOST_WORDS, MOST_IN_PIECE, PER_PAGE = 26, 8, 4
CLEAR = "hkrxy"   # letters that can't be taken for a word (a, i, u), for each other (m n, b d p t v z, j k), for "double u", or in handwriting for a digit (l o q s)
# Words that show which skill a slip and a bank problem are both about. Topics are written freely, so equal names are rare.
SUBJECTS = {
    "distributing": r"distribut|expand|parenthes|bracket|multiply\w* (out|into)", "signs": r"\bsigns?\b|\bminus\b|negative (number|sign|term)", "fractions": r"fraction|denominator|numerator|cross.multipl",
    "linear": r"linear eq|(one|two|multi).step|isolat|both sides|^(solving )?equations?$", "like terms": r"like terms|collect", "factoring": r"factoring|factor (a|out|the)|common factor|difference of (two )?squares",
    "quadratics": r"quadratic|complet\w* (a |the )?square", "powers": r"exponent|\bpowers?\b", "roots": r"\broots?\b|radical", "logs": r"\blogs?\b|logarithm", "inequalities": r"inequalit",
    "absolute value": r"absolute value", "systems": r"\bsystems?\b|eliminat|simultaneous", "functions": r"\bfunctions?\b", "squaring": r"squar\w+ a (sum|binomial)|power.of.sum|middle term"}


# ---------- how it sounds ----------
SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
PARTS = {2: "half", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth"}
HEARD = {"squared": 2, "cubed": 3, "halves": 2, "second": 2, "quarter": 4, "quarters": 4, **{w: n for n, w in PARTS.items()}, **{w + "s": n for n, w in PARTS.items()}}
SIGNS = {"=": "equals", "<": "is less than", ">": "is greater than", "≤": "is less than or equal to", "≥": "is greater than or equal to"}
PHRASES = ((r"(first|second) equation", " "), (r"less than or equal to|at most", " ≤ "), (r"greater than or equal to|at least", " ≥ "), (r"less than", " < "), (r"greater than", " > "), (r"equals|equal to", " = "),
           (r"plus", " + "), (r"minus|negative", " - "), (r"open parenthesis|the quantity", " ( "), (r"close parenthesis|end quantity", " ) "), (r"cube root", " 3 "), (r"divided by", " ÷ "))


def number(text):
    """A number in words, or None if it is too long to follow."""
    whole, _, rest = text.partition(".")
    n = int(whole)
    if n > 999 or len(rest) > 2:
        return None
    tens = next((w for w, v in TENS.items() if v == n % 100 // 10 * 10), None)
    small = SMALL[n % 100] if n % 100 < 20 else tens + (f" {SMALL[n % 10]}" if n % 10 else "")
    said = small if n < 100 else f"{SMALL[n // 100]} hundred" + (f" {small}" if n % 100 else "")
    return said + (" point " + " ".join(SMALL[int(d)] for d in rest) if rest else "")


def aloud(math):
    """(say, slow) for a plain line, or None. Anything that could be heard in two ways is left alone."""
    t, at = [m[1] for m in lines.TOKEN.finditer(lines.bare(math)) if m[1]], 0
    pieces, before = [[]], None   # before: what kind of thing came last

    def part():
        """What the next braces hold, or the next piece."""
        nonlocal at
        if at < len(t) and t[at] == "{":
            end = t.index("}", at)   # one inside another ends too early, and is refused below
            out, at = t[at + 1:end], end + 1
        else:
            out, at = t[at:at + 1], at + 1
        return out

    def simple(p):
        """7, x or 7x in words."""
        if not p or len(p) > 2 or not re.fullmatch(rf"(\d[\d.]*)?[{CLEAR}]?", "".join(p)):
            return None
        said = [number(x) if x[0].isdigit() else x for x in p]
        return None if None in said else " ".join(said)

    ended = ("number", "letter", "close", "fraction", "part", "power")
    while at < len(t):
        x, new, said, kind = t[at], False, None, None
        at += 1
        if x[0].isdigit():
            said, kind = before not in ended and number(x), "number"
        elif x in CLEAR:
            said, kind = before != "fraction" and x, "letter"
        elif x in "+-":
            new, kind = before in ended, "sign"
            said = ("plus" if x == "+" else "minus") if new else "negative" if x == "-" and before != "sign" else None
        elif lines.RELATIONS.get(x) in SIGNS:
            new, said, kind = True, SIGNS[lines.RELATIONS[x]], "relation"
        elif x in ("\\cdot", "\\times"):
            new, said, kind = True, "times", "sign"
        elif x == "(" and not (before == "letter" and t[at - 2] == "h"):   # h(x) could be a function
            new, said, kind = before in ended, ("times " if before in ended else "") + "the quantity", "open"
        elif x == ")":
            new, said, kind = True, "end quantity", "close"
        elif x == "^" and before in ("letter", "close", "number"):
            p, new, kind = "".join(part()), before == "close", "power"
            said = {"2": "squared", "3": "cubed"}.get(p) or (f"to the power of {number(p)}," if re.fullmatch(r"[4-9]", p) else None)
        elif x == "\\frac":
            a, b, kind = part(), part(), "fraction"
            if all(len(p) == 1 and p[0].isdigit() for p in (a, b)) and int(b[0]) in PARTS and int(a[0]) < 20:
                n, name = int(a[0]), PARTS[int(b[0])]
                said, kind = f"{SMALL[n]} {name if n == 1 else 'halves' if name == 'half' else name + 's'}", "part"
                if at < len(t) and t[at] in CLEAR:
                    said += " times"
            elif simple(a) and simple(b):
                said = f"the fraction with {simple(a)} on top and {simple(b)} on the bottom,"
        elif x == "\\sqrt" and before not in ("letter", "close", "fraction", "part", "power"):
            said, kind = simple(part()), "fraction"
            said = said and f"{'times ' if before == 'number' else ''}the square root of {said}, end root,"
        if not said:
            return None
        if new and pieces[-1]:
            pieces.append([])
        pieces[-1].append(said)
        before = kind
    pieces = [" ".join(p) for p in pieces]
    say = " ".join(pieces).replace(" end quantity", ", end quantity").replace("end quantity ", "end quantity, ").replace("negative the", "negative of the")
    return re.sub(r",+", ",", say).rstrip(","), ", ".join(p.rstrip(",") for p in pieces).replace(" on top and ", " on top, and ").replace("negative the", "negative of the")


def words(text):
    return re.sub(r"[^\w\s]", " ", text.lower()).split()


def heard(text):
    """What somebody would write down: every number, letter, sign and parenthesis, in order. "Squared" is a 2, "two thirds" is a 2 and a 3."""
    text = text.lower().replace("-", " ")
    for found, sign in PHRASES:
        text = re.sub(rf"\b({found})\b", sign, text)
    out, now, point = [], None, None

    def finish():
        nonlocal now, point
        if point is not None or now is not None:
            out.append(float(f"{now or 0}.{point or 0}"))
        now = point = None
    for w in re.findall(r"[a-z]+|\d+(?:\.\d+)?|\S", text):
        v = SMALL.index(w) if w in SMALL else TENS.get(w)
        if point is not None and v is not None and v < 10:
            point += str(v)
        elif v is not None and point is None and now and (now >= 100 and now % 100 == 0 or 20 <= now % 100 and now % 10 == 0 and 0 < v < 10):
            now += v
        elif w == "hundred" and now and now < 10:
            now *= 100
        elif w == "point" and now is not None:
            point = ""
        elif w == "and" and now and now % 100 == 0:
            pass
        else:
            finish()
            if v is not None:
                now = v
            elif w[0].isdigit():
                out.append(float(w))
            elif w in HEARD:
                out.append(float(HEARD[w]))
            elif w in tuple("=<>≤≥+-÷()") or len(w) == 1 and w.isalpha() and w != "a":
                out.append(w)
    finish()
    return out


def written(math):
    """The same list for a line of LaTeX. f(x) = is heard as f of x, without parentheses."""
    math = re.sub(r"^\s*([a-z])\(([a-z])\)\s*=", r"\1 \2 =", lines.bare(math))
    found = [m[1] for m in lines.TOKEN.finditer(math) if m[1]]
    found = [{**lines.RELATIONS, "\\div": "÷"}.get(t, t) for t in found]
    return [float(t) if t[0].isdigit() else t for t in found if t[0].isdigit() or t in tuple("=<>≤≥+-÷()") or len(t) == 1 and t.isalpha()]


def only_math(row, key):
    """The words of say or slow without the instruction, which comes first or last. None if it isn't in there."""
    text, do = row[key], words(row["do"])
    n, all_ = len(do), words(text)
    if all_[:n] == do:
        return re.sub(rf"^\W*(?:\w+\W+){{{n - 1}}}\w+\W*", "", text)
    if all_[-n:] == do:
        return re.sub(rf"\w+(?:\W+\w+){{{n - 1}}}\W*$", "", text)


def by_ear(row):
    """What is wrong with how a problem is read out, or None. A number, letter or sign that isn't heard would be copied down wrong."""
    for k in ("do", "say", "slow"):
        if odd := re.search(r"[^A-Za-z0-9 ,.;:?'’-]", row[k]):
            return f"{k} has {odd[0]}, which can't be read out"
        if run := re.search(r"\d[A-Za-z]|[A-Za-z]\d|(?<![A-Za-z])-|-(?![A-Za-z])", row[k]):
            return f"{k} runs together at {run[0]}: write it in words"
    say, slow = only_math(row, "say"), only_math(row, "slow")
    if say is None or slow is None:
        return "say and slow have to begin or end with what is in do"
    if words(row["say"]) != words(row["slow"]):
        return "slow has other words than say"
    if len(words(say)) > MOST_WORDS:
        return f"say has {len(words(say))} words, and more than {MOST_WORDS} are hard to follow"
    if long := next((p for p in re.split(r"[,.;:?]", slow) if len(words(p)) > MOST_IN_PIECE), None):
        return f"slow needs a comma in: {long.strip()}"
    names = [x for x in written(row["math"]) if isinstance(x, str) and x.isalpha()]
    if re.match(r"\s*[fgh]\(", row["math"]):
        names = names[1:]
    if bad := next((x for x in names if x not in CLEAR), None):
        return f"the letter {bad} is easy to mishear. Use one of {', '.join(CLEAR)}"
    want, got = written(row["math"]), heard(say)
    if want != got:
        show = lambda v: " ".join(f"{x:g}" if isinstance(x, float) else x for x in v)
        return f"math has {show(want)}, but what is heard is {show(got)}"


# ---------- the bank ----------
def more_answers(line, answers):
    """A sentence about an answer that isn't in the list, or None. lines.answered tries simple numbers; this also finds roots between them, and systems that don't settle."""
    known, group = sorted(answers[0]), lines.statements(line)
    free = [n for n in lines.letters(line) if n not in known and n not in ("i", "e")]
    sides = [lines.split(s)[0] for s in group[0]]
    if len(group) != 1 or any(len(s) != 2 for s in sides):
        return "check has to be one equation, or a system of them"

    def off(s, at):
        try:
            a, b = (lines.real(lines.value(x, at)) for x in s)
            return a - b
        except (ZeroDivisionError, OverflowError):
            return None
    if len(known) == 1 and len(sides) == 1:
        k, xs = known[0], sorted({n / 2 + 0.0137 for n in range(-200, 201)} | {s * 1.37 ** n for n in range(15, 40) for s in (1, -1)})
        for fill in ({n: 1.7 + 1.2 * j for j, n in enumerate(free)}, {n: 5.3 - 2.1 * j for j, n in enumerate(free)})[:2 if free else 1]:
            right, f = [lines.real(lines.value(str(a[k]), fill)) for a in answers], lambda x: off(sides[0], {**fill, k: x})
            ys = [f(x) for x in xs]
            for a, b, fa, fb in zip(xs, xs[1:], ys, ys[1:]):
                if fa is None or fb is None or (fa > 0) == (fb > 0):
                    continue
                for _ in range(60):
                    mid = (a + b) / 2
                    fm = f(mid)
                    if fm is None:
                        break
                    a, b = (mid, b) if (fm > 0) == (fa > 0) else (a, mid)
                if fm is not None and abs(fm) < 1e-4 and not any(abs(mid - r) < 1e-5 * max(1, abs(r)) for r in right):   # beside a division by 0 it is huge
                    return f"{k} = {mid:.6g} solves it too"
    elif len(known) == len(sides) == 2 and not free:
        p = {k: lines.real(lines.value(str(v), {})) for k, v in answers[0].items()}
        slope = [[off(s, {**p, k: p[k] + 1e-4}) - off(s, {**p, k: p[k] - 1e-4}) for k in known] for s in sides]
        if abs(slope[0][0] * slope[1][1] - slope[0][1] * slope[1][0]) < 1e-12:
            return "the two equations don't settle on one answer"
        for x in range(-15, 16):
            for y in range(-15, 16):
                at = dict(zip(known, (x, y)))
                if lines.truth(line, at) and not any(all(lines.close(at[k], lines.value(str(a[k]), {})) for k in known) for a in answers):
                    return f"{at} solves it too"
    else:
        return "as many equations as letters to find, and at most two"


def fault(row):
    """What is wrong with one problem, or None."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    if not isinstance(row, dict):
        return "a problem is a JSON object"
    pair = isinstance(row.get("check"), list)
    need = {"id", "skill", "level", "math", "do", "say", "slow", "check"} | (set() if pair else {"answers"})
    if set(row) != need:
        return f"the fields have to be {', '.join(sorted(need))}. Different: {', '.join(sorted(set(row) ^ need))}"
    if empty := next((k for k in ("id", "skill", "math", "do", "say", "slow") if not text(row[k])), None):
        return f"{empty} is empty"
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", row["id"]):
        return "id is small letters, numbers and hyphens"
    if type(row["level"]) is not int or not 1 <= row["level"] <= 3:
        return "level is 1, 2 or 3"
    if "$" in row["math"] or lines.MARK.search(row["math"]):
        return "math goes without dollar signs and boxes"
    check, tight = row["check"], myweek.tight
    if not (len(check) == 2 and all(map(text, check)) if pair else text(check)):
        return "check is one line with answers, or [problem, answer]"
    try:
        first, rule = check[0] if pair else check, re.fullmatch(r"\s*([fgh])\(([a-z])\)\s*=(.+)", row["math"])
        if rule:   # f(x) = x + 4 and "Find f of three."
            asked = re.fullmatch(rf"Find {rule[1]} of ([a-z -]+)\.", row["do"])
            at = heard(asked[1]) if asked else []
            if not pair or not (len(at) == 1 or len(at) == 2 and at[0] == "-") or not isinstance(at[-1], float):
                return f'do has to say which number goes in, such as "Find {rule[1]} of three.", with check as [worked in, answer]'
            put = f"({'-' if len(at) == 2 else ''}{at[-1]:g})"
            if not lines.close(lines.value(first, {}), lines.value(f"{rule[1]}{put}", lines.known({f"{rule[1]}({rule[2]})": rule[3]}))):
                return f"check isn't {rule[1]}{put}"
        elif tight(row["math"]) != tight(first):
            return f"math and check are different problems: {row['math']} and {first}"
        unequal = bool(re.search(r"[<>]|\\[lg](e|eq|t|eqslant)(?![a-z])", first))
        if pair:
            if lines.is_statement(first) and not unequal:
                return "an equation needs one check line and answers"
            if tight(check[0]) == tight(check[1]):
                return "the answer in check is still the problem"
            wrong = lines.same(*check)
        else:
            answers = row["answers"]
            if unequal or not lines.is_statement(check):
                return "an expression or an inequality needs check as [problem, answer], without answers"
            if not isinstance(answers, list) or not answers or not all(isinstance(a, dict) and a and all(map(text, a.values())) for a in answers):
                return 'answers is a list like [{"x": "4"}]'
            if any(set(a) != set(answers[0]) for a in answers) or not set(answers[0]) <= set(lines.letters(check)):
                return "answers have to name the letters that are asked for"
            if len({json.dumps(a, sort_keys=True) for a in answers}) < len(answers):
                return "an answer is there twice"
            wrong = lines.answered(check, answers) or more_answers(check, answers)
        return wrong or by_ear(row)
    except (lines.Unreadable, ValueError, TypeError, ArithmeticError) as e:
        return f"can't be worked out: {e}"


def check_bank(rows=None):
    """Everything that is wrong with the bank, one sentence each. An empty list means it is good."""
    if rows is None:
        try:
            rows = json.loads(BANK.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return [f"quiz/spoken.json: {e}"]
    if not isinstance(rows, list) or not rows:
        return ["the bank is a list of problems"]
    out, ids, seen = [], set(), {}
    for n, row in enumerate(rows, 1):
        name = (row.get("id") if isinstance(row, dict) else None) or f"problem {n}"
        wrong = fault(row)
        if not wrong:
            same = myweek.tight(row["math"] + row["do"])
            wrong = "this id is there twice" if name in ids else f"the same problem as {seen[same]}" if same in seen else None
            ids.add(name)
            seen.setdefault(same, name)
        if not wrong:
            try:
                tex.typeset([(shape(row["math"]), False)])
            except SystemExit as e:
                wrong = str(e)
        if wrong:
            out.append(f"{name}: {wrong}")
    return out


def shape(math):
    """A system as it is written on paper: one equation above the other."""
    return f"\\begin{{cases}}{math}\\end{{cases}}" if "\\\\" in math and "\\begin" not in math else math


# ---------- what was given ----------
def load():
    saved = read(DATA / "next.json", {})
    saved = saved if isinstance(saved, dict) else {}
    return {"waiting": saved.get("waiting"), "given": saved.get("given") or []}


def change(edit):
    """Let `edit` change what is saved, one program at a time."""
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "next.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = load()
        result = edit(saved)
        saved["given"] = saved["given"][-500:]
        temp = DATA / "next.tmp"
        temp.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(DATA / "next.json")
        return result


# ---------- choosing ----------
def subjects(text):
    return {name for name, found in SUBJECTS.items() if re.search(found, text.lower())}


def likeness(skill, topic, detail=""):
    """How surely a bank skill is what a slip or earlier work was about. 0: not at all."""
    skill, topic = skill.strip().lower(), topic.strip().lower()
    if skill == topic:
        return 20
    if topic and (re.search(rf"\b{re.escape(skill)}\b", topic) or re.search(rf"\b{re.escape(topic)}\b", skill)):
        return 10
    if myweek.ELSEWHERE.search(topic):   # the same words name other rules there
        return 0
    mine = subjects(skill)
    return 3 * len(mine & subjects(topic)) + len(mine & subjects(detail))


def nearest(skills, topic, detail=""):
    """The bank skills that fit best, if any do."""
    scores = {s: likeness(s, topic, detail) for s in skills}
    best = max(scores.values(), default=0)
    return [s for s, v in scores.items() if v == best and v]


def from_slip(slip, p):
    """The paper problem a slip is at, ready to be read out, or None. Only plain ones: a guess at the wording would be copied down wrong."""
    m = re.fullmatch(r"\s*(?:(solve|simplify|expand and simplify|expand|factor|multiply out|evaluate|work out)\s*:?\s*)?\$+([^$]+)\$+(?:\s*for\s*\$?([a-z])\$?)?\s*\.?\s*", html.unescape(p["problem"]), re.I)
    if not m:
        return None
    verb, math, letter = (m[1] or "").lower(), m[2].strip().rstrip(". "), m[3]
    try:
        if lines.MARK.search(math):
            return None
        if lines.is_statement(math):
            names = lines.letters(math)
            letter = letter or (names[0] if len(names) == 1 else None)
            do = f"Solve for {letter}." if verb in ("", "solve") and letter in names else None
        else:
            do = f"{verb.capitalize()}." if verb not in ("", "solve") and not letter else None
        said = do and aloud(math)
        if not said:
            return None
        say, slow = (f"{do} {s[0].upper()}{s[1:]}." for s in said)
        row = {"id": f"slip-{slip['key']}-{p['id']}", "source": "slip", "skill": slip["topic"] or "a recent slip", "math": math, "do": do, "say": say, "slow": slow}
        answer = myweek.tight(p["answer"])
        return None if by_ear(row) or len(answer) > 2 and answer in myweek.tight(math) else row
    except (lines.Unreadable, ValueError, IndexError):
        return None


def level(rows, known):
    """1 to 3: up after two right in a row, down after a miss. It starts at 2 for a skill that is known."""
    at, streak = 2 if known in ("mastered", "refresh") else 1, 0
    for r in rows:
        if r.get("right") is True:
            streak += 1
            if streak == 2:
                at, streak = min(3, at + 1), 0
        elif r.get("right") is False:
            at, streak = max(1, at - 1), 0
    return at


def choose(given, now, n=1, printed=False):
    """The next n problems, best first, each with what has to be remembered. printed: it can be as long as it likes."""
    bank, left, out = read(BANK, []), myweek.board(now)[1], []
    days = lambda r: (now.timestamp() * 1000 - r["at"]) / 864e5
    passed = {r["id"] for r in given[-SKIPPED:]} | {r["id"] for r in given if r.get("sheet") and days(r) < DAYS}
    for s in left:
        p = myweek.current(s, make=False)
        if not p or p["kind"] != "paper" or f"slip-{s['key']}-{p['id']}" in passed:
            continue
        row = from_slip(s, p)
        if not row and printed:
            row = {"id": f"slip-{s['key']}-{p['id']}", "source": "slip", "skill": s["topic"], "text": p["problem"]}
        if row:
            out.append({**row, "key": s["key"], "problem": p["id"], "level": None})
    skills = list(dict.fromkeys(b["skill"] for b in bank))
    rank, states = {}, {}   # skill -> (0 a slip, 1 recent work, the latest first)
    for s in left:
        if s["waiting"]:
            continue   # it comes back on its own day
        kind = rewrites.KINDS.get(s.get("rewrite"), {})
        for skill in nearest(skills, s["topic"], " ".join([s["detail"], s["type"] if s["type"] == "sign" else "", kind.get("group", ""), kind.get("name", "")])):
            rank.setdefault(skill, (0, len(rank)))
    for topic, m in sorted(xp.mastery(DATA, now.timestamp() * 1000).items(), key=lambda d: -(d[1]["last"] or 0)):
        for skill in nearest(skills, topic) if m["last"] else ():
            rank.setdefault(skill, (1, len(rank)))
            states.setdefault(skill, m["state"])
    given, lately = list(given), {r["id"] for r in given if days(r) < DAYS}
    goal = {s: level([r for r in given if r["skill"] == s], states.get(s)) for s in skills}
    while len(out) < n:
        taken, last, turn = {o["id"] for o in out}, {r["id"]: i for i, r in enumerate(given)}, {r["skill"]: i for i, r in enumerate(given)}

        def order(b):   # not lately, a level that fits, slips and recent work first, and the skills take turns
            again, far = b["id"] in lately, abs(b["level"] - goal[b["skill"]])
            tier, place = rank.get(b["skill"], (2, 0))
            return again, last[b["id"]] if again else 0, far > 1, tier, turn.get(b["skill"], -1), place, far, b["level"], last.get(b["id"], -1)
        b = min((b for b in bank if b["id"] not in taken), key=order, default=None)
        if not b:
            break
        out.append({"source": "bank", **{k: b[k] for k in ("id", "skill", "math", "do", "say", "slow", "level")}})
        given.append({"id": b["id"], "skill": b["skill"]})
    return out[:n]


def kept(row, now, **more):
    return {**{k: row[k] for k in ("id", "source", "skill", "level")}, "at": now.timestamp() * 1000, "right": None, **more}


def told(row):
    return row and {k: row[k] for k in TOLD}


# ---------- for app/tap.py ----------
def give(now=None):
    """Choose a problem and keep it as the one that is waiting. Called again, it moves on to another one. None if there is nothing at all."""
    now = now or datetime.now().astimezone()

    def edit(saved):
        row = next(iter(choose(saved["given"], now)), None)
        if row:
            saved["waiting"] = row
            saved["given"].append(kept(row, now))
        return told(row)
    return change(edit)


def now():
    """The one that is waiting to be worked on, or None."""
    return told(load()["waiting"])


def result(right, now=None):
    """Keep what came of the one that is waiting, and clear it. Returns {"id", "source", "right"}, or None if none was waiting."""
    now = now or datetime.now().astimezone()

    def edit(saved):
        row = saved["waiting"]
        if not row:
            return None
        if row["source"] == "slip":   # does nothing if it was answered on the My week page meanwhile
            myweek.answer(row["key"], row["problem"], ok=bool(right), now=now)
        mine = next((r for r in reversed(saved["given"]) if r["id"] == row["id"]), None)
        if mine:
            mine["right"] = bool(right)
        saved["waiting"] = None
        return {"id": row["id"], "source": row["source"], "right": bool(right)}
    return change(edit)


# ---------- on paper ----------
STYLE = """
@page { margin: 14mm }
* { box-sizing: border-box }
body { margin: 0 auto; max-width: 190mm; background: #fff; color: #000; font: 12pt/1.4 Georgia, serif; font-variant-numeric: lining-nums }
section { display: flex; flex-direction: column; height: 245mm; break-after: page }
section:last-child { break-after: auto }
h1 { margin: 0 0 4mm; font-size: 15pt; font-weight: 600 }
.problem { flex: 1; border-top: .3mm solid #000; padding-top: 3mm }
.problem p { margin: 0 }
.problem b { display: inline-block; min-width: 9mm }
.math { margin: 0 3mm; font-size: 14pt }
footer { border-top: .3mm solid #000; padding-top: 3mm; font-size: 11pt }
@media screen { body { padding: 8mm 4mm } section { margin-bottom: 12mm } }
"""


def sheet(out, n=8, now=None):
    """Write a page to print, and return how many problems are on it. They count as given, so they aren't read out the same week."""
    now = now or datetime.now().astimezone()
    if not 1 <= n <= 40:
        raise SystemExit("a sheet has 1 to 40 problems")
    safe = lambda t: html.escape(html.unescape(t), quote=False)

    def line(r):
        if "text" in r:
            return safe(r["text"])
        math = f'<span class="math">$\\displaystyle {safe(shape(r["math"]))}$</span>'
        return f'{math} {safe(r["do"])}' if r["do"].startswith("Find ") else f'{safe(r["do"])} {math}'

    def edit(saved):
        rows = choose(saved["given"], now, n, printed=True)
        if not rows:
            raise SystemExit("there are no problems to print yet")
        parts = [f'<div class="problem"><p><b>{i}.</b>{p}</p></div>' for i, p in enumerate(tex.fill([line(r) for r in rows]), 1)]
        pages = [parts[i:i + PER_PAGE] for i in range(0, len(parts), PER_PAGE)]
        blank = '<div class="problem" style="border:0"></div>'   # the same room on the last page
        body = "".join(f'<section><h1>Practice problems</h1>{"".join(p)}{blank * (PER_PAGE - len(p))}<footer>Double tap on the page when you want your work looked at.</footer></section>' for p in pages)
        Path(out).write_text(f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Practice problems</title><style>{tex.styles()}{STYLE}</style></head><body>{body}</body></html>\n', encoding="utf-8")
        saved["given"] += [kept(r, now, sheet=True) for r in rows]
        return len(rows)
    return change(edit)


if __name__ == "__main__":
    a = sys.argv[1:]
    write = lambda v: print(json.dumps(v, ensure_ascii=False, indent=1))
    if a == ["give"]:
        row = give()
        write(row) if row else sys.exit("there are no problems yet")
    elif a == ["now"]:
        row = now()
        write(row) if row else print("nothing is waiting")
    elif a in (["right"], ["again"]):
        row = result(a == ["right"])
        write(row) if row else print("nothing is waiting")
    elif a[:1] == ["sheet"] and (len(a) == 2 or len(a) == 3 and a[2].isdigit()):
        print(f"{sheet(a[1], *map(int, a[2:]))} problems in {a[1]}")
    elif a[:1] == ["check"] and len(a) <= 2:
        try:
            found = check_bank(json.loads(Path(a[1]).read_text(encoding="utf-8")) if a[1:] else None)
        except (OSError, ValueError) as e:
            sys.exit(f"{a[1]}: {e}")
        print("\n".join(found) or "the bank is good")
        sys.exit(bool(found))
    else:
        sys.exit(__doc__.split("\n\n")[1])
