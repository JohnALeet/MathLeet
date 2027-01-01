#!/usr/bin/env python3
"""My week: the slips of the last 7 days, by kind, with new problems for each. The page is /myweek.

  myweek.py list              the slips, most frequent kind first, and where each one stands
  myweek.py needs             the slips that need problems, as JSON, with how many
  myweek.py add FILE          check new problems and keep them. Nothing is kept if one of them is refused
  myweek.py now               the problem each slip is at, for when one is handed in on paper
  myweek.py answer KEY ID right|again     what came of it

Each slip gets three problems: one with the spot marked, one alone, and one 3 days later. Then it counts as fixed, in the mistake log too.
A miss goes back one stage, with a fresh problem. Slips that clearly match a kind in algebra/rewrites.py are served from there. The rest are written by Claude:

  {"slips": [{"key": from needs, "problems": [{
     "kind": "choose" | "paper", "problem": text,
     "choices": [text, ...], "right": counted from 1,       only for choose. "ask" is the question, if it isn't "Which one is right?"
     "hint": text,                                          only for paper
     "answer": text,                                        for choose: the right choice, word for word
     "why": text, "turn": {"before", "after", "also"},      the step where the slip lives: LaTeX, the piece that changes in \\\\x{...} in both lines.
                                                            also: what else changed, if anything outside the boxes did
     "check": one line of LaTeX, "answers": [{"x": "4"}, ...]     all the solutions. Or
     "check": [line, line]                                  two lines that say the same: the problem and its answer. Use this for expressions and inequalities. Or
     "unchecked": why numbers can't check it,
     "watch": {"line": LaTeX with \\\\x{...} around the spot, "text": one sentence that doesn't give the answer}}]}]}      at least one for each new slip

Text can hold LaTeX between dollar signs. Slips and answers are kept in data/myweek.json.
"""
import fcntl
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("quiz", "home", "plan", "algebra", "facet") if str(ROOT / d) not in sys.path]
import ask  # noqa: E402
import lines  # noqa: E402
import moves  # noqa: E402
import rewrites  # noqa: E402
import stuck  # noqa: E402
import tex  # noqa: E402
import weekly  # noqa: E402
import xp  # noqa: E402

DATA, read = weekly.DATA, weekly.read
STORE = DATA / "myweek.json"
TOPIC = "My week: new problems"   # what the page asks for. .claude/skills/myweek answers it
WAIT = 3                          # days before the third problem
# The types of log/mistakes.py in words for the page, and the slips that come from somewhere else.
KINDS = {
    "sign": "Plus and minus signs", "arithmetic": "Working out numbers", "algebra": "Moves that aren’t allowed", "concept": "Which rule fits", "setup": "Turning words into math",
    "logic": "Steps in an argument", "notation": "How it is written", "copying": "Copying a line", "incomplete": "A case or condition left out", "other": "Other slips",
    "page": "Lines to look at again", "quiz": "Quiz questions to look at again", "unsure": "Pages you marked “not sure”"}
# Words that must all be in a logged slip before it gets rewrites of that kind. Two kinds that fit mean none does: better nothing than something unrelated.
FITS = {
    "flip-sign": (r"inequalit", r"negative|minus", r"flip|turn|revers|direction"),
    "minus-parens": (r"minus|negative", r"parenthes|bracket", r"distribut|every term|each term|both terms|second term|last term|only the first"),
    "distribute": (r"^(?!.*(minus|negative|\bsign))", r"distribut|multiplied only", r"only|every term|each term|both terms|second term|last term"),
    "power-of-sum": (r"squar", r"middle term|cross term|each term separately|term by term", r"^(?!.*(complet|root))"),
    "cancel": (r"cancel", r"fraction|numerator|denominator|the top|the bottom", r"\bterms?\b|\bsum\b|not a factor|instead of a factor"),
    "add-fractions": (r"add", r"fractions", r"common denominator|same denominator|added the denominators|tops and bottoms"),
    "split-fraction": (r"split", r"fraction", r"denominator|bottom"),
    "multiply-powers": (r"exponents|powers", r"same base", r"multiplied (the )?(exponents|powers)|add(ed|ing)? (the )?exponents"),
    "power-of-power": (r"power of a power",),
    "negative-exponent": (r"negative (exponent|power)", r"^(?!.*(inequalit))"),
    "root-of-square": (r"root", r"absolute value", r"square"),
    "root-of-sum": (r"root", r"\bsum\b|over addition|across addition", r"split|separate|each term|term by term|over addition|across addition"),
    "root-both-sides": (r"root", r"both sides", r"negative (root|solution)|plus or minus|±|\\pm"),
    "log-product": (r"\blogs?\b|logarithm", r"product", r"split|sum|add"),
    "log-power": (r"\blogs?\b|logarithm", r"exponent|power", r"in front|bring|brought"),
    "divide-letter": (r"divid", r"both sides", r"by (a |the )?(\$?[a-z]\$?(?![a-z])|variable|letter|unknown)", r"lost|zero|(?<!\d)0"),
    "both-divide": (r"divid", r"both sides", r"only (one|the first)|every term|each term"),
    "complete-square": (r"complet\w* the square", r"both sides|other side"),
    "absolute-value": (r"absolute value", r"two cases|second case|both cases|negative case"),
}
# In these subjects the same words name other rules.
ELSEWHERE = re.compile(r"matri|vector|modul|congruen|\bmod\b|logic|quantif|\bsets?\b|\bgroups?\b|complex|derivativ|integral|limit")


def need(ok, why):
    if not ok:
        raise SystemExit(why)


# ---------- the same problem, however it was written ----------
def short(text):
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def flat(text):
    """Without dollar signs and extra spaces, so two ways to write one line look alike. A space between two words stays."""
    text = re.sub(r"\$|\\[,;! ]", " ", re.sub(r"^\s*\d*[a-z]?\)\s*", "", html.unescape(text)))
    return re.sub(r"\s+(?!\w)|(?<!\w)\s+", "", text)


def told(text):
    """The math in a text that is long enough to know a problem by: x = 3 could be anywhere."""
    found = [flat(m).rstrip(".,;:?") for m in re.findall(r"\$+(.+?)\$+", text, re.S)] or [flat(text).rstrip(".,;:?")]
    return [m for m in found if len(m) >= 5 and re.search(r"\d", m) and re.search(r"[-=<>+*/^]", m)]


def alike(a, b):
    inside = lambda m, t: re.search(rf"(?<![\w^.+\-*/\\(]){re.escape(m)}(?![\w^+\-*/]|\.\d)", flat(t))
    return xp.same(a) == xp.same(b) or any(inside(m, b) for m in told(a)) or any(inside(m, a) for m in told(b))


# ---------- what was saved ----------
class Damaged(SystemExit):
    """The slips can't be read. The file is left alone, so that it can be mended."""
    def __init__(self):
        super().__init__(f"{STORE} can't be read, so nothing was changed. Mend it, or move it away to start again.")


def load(needed=False):
    """needed: say so when it can't be read. The pages go on without it, but nothing may be saved over it."""
    try:
        text = STORE.read_text(encoding="utf-8")
        saved = json.loads(text) if text.strip() else {}
        if isinstance(saved, dict) and isinstance(saved.setdefault("slips", {}), dict):
            return saved
    except FileNotFoundError:
        return {"slips": {}}
    except (OSError, ValueError):
        pass
    if needed:
        raise Damaged
    return {"slips": {}}


def change(edit):
    """Let `edit` change what is saved. None from it means that nothing was. The page and Claude may both do this at once."""
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "myweek.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = load(needed=True)
        result = edit(saved)
        if result is None:
            return None
        temp = STORE.with_suffix(".tmp")
        temp.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(STORE)
        return result


def log():
    return xp.mistakes(DATA)


# ---------- the slips ----------
def fits(entry):
    """The one kind of rewrite that a logged slip clearly is, or None."""
    text = f"{entry['topic']} {entry['detail']}".lower()
    if entry["type"] not in ("algebra", "sign", "concept", "incomplete") or ELSEWHERE.search(text):
        return None
    found = [k for k, words in FITS.items() if all(re.search(w, text) for w in words)]
    return found[0] if len(found) == 1 else None


def gather(saved, now):
    """The slips of the last 7 days, each once, wherever it was seen."""
    entries, out, mine = log(), {}, [p["problem"] for st in saved["slips"].values() for p in st.get("problems", [])]
    named = {f"mistake-{e['id']}": e for e in entries}

    def key(entry):   # one problem can hold two kinds of slip. The one logged first has the plain name, which a check page would give it too
        first = next(e for e in entries if xp.same(e["problem"]) == xp.same(entry["problem"]))
        return short(xp.same(entry["problem"]) + ("" if first["type"] == entry["type"] else "|" + entry["type"]))

    def put(k, row, at, sure=False, **slip):
        s = out.setdefault(k, {"key": k, "at": 0, "sure": False, "mistakes": [], **slip})
        s["at"], s["sure"] = max(s["at"], at), s["sure"] or bool(sure)
        if row and row["id"] not in s["mistakes"]:
            s["mistakes"].append(row["id"])
        return s

    def logged(e, at, sure):
        return put(key(e), e, at, sure, source="log", type=e["type"], topic=e["topic"], problem=e["problem"], where=e["where"], detail=e["detail"], rewrite=fits(e))

    today = now.date()
    rows = weekly.slips(today - timedelta(days=6), today + timedelta(days=1))
    for r in sorted(rows, key=lambda r: ("log", "page", "unsure", "quiz", "rewrites").index(r["source"])):   # a log entry says the most, so the others join it
        rec, at = r["record"], r["when"].timestamp() * 1000
        if r["source"] == "rewrites":
            kind, name = rec["kind"], r["what"]
            put(short("rewrite:" + kind), None, at, source="rewrites", type="algebra", topic=name[0].lower() + name[1:], problem="", where="", detail="missed in Legal rewrites", rewrite=kind)
            continue
        if r["source"] == "log":
            if f"mistake-{rec['id']}" in named and not any(alike(rec["problem"], p) for p in mine):   # one of the problems given here, checked on paper, is not a new slip
                logged(rec, at, rec.get("sure"))
            continue
        entry = named.get(rec.get("id")) if r["source"] == "quiz" else None
        if entry:   # the question that brought a logged slip back
            logged(entry, at, False)
            continue
        page = read(DATA / "lessons" / f"{rec.get('lesson')}.json", {}) if r["source"] != "quiz" else {}
        items = page.get("work", {}).get("items", [])
        if r["source"] == "unsure":
            item = next((i for i in items if i.get("here")), {})
            problem, skill = item.get("math") or page.get("problem") or rec["title"], item.get("skill")
        elif r["source"] == "page":
            problem, skill = rec["math"], next((i.get("skill") for i in items if i.get("math") == rec["math"]), None)
        else:
            problem, skill = rec["problem"], rec.get("skill")
        if any(alike(problem, p) for p in mine):
            continue
        seen = [s for s in out.values() if xp.same(s["problem"]) == xp.same(problem) or (r["source"] != "quiz" and s["source"] == "log" and alike(s["problem"], problem))]
        for s in seen:
            s["at"] = max(s["at"], at)
        if not seen:
            put(short(xp.same(problem)), None, at, r["source"] == "quiz" and rec.get("sure"), source=r["source"], type=r["source"], topic=(skill or "").strip().lower(), problem=problem,
                where=rec.get("note") or "", detail=(rec.get("spot") or {}).get("text", "") if r["source"] == "page" else rec.get("why", ""), rewrite=None)
    free = {k: st["slip"]["problem"] for k, st in saved["slips"].items() if k not in out and st.get("slip", {}).get("source") in ("page", "unsure")}
    for s in out.values():   # seen on a check page first, and logged later: it keeps the name it was practiced under
        if s["source"] == "log" and s["key"] not in saved["slips"]:
            old = next((k for k, problem in free.items() if alike(problem, s["problem"])), None)
            if old:
                s["key"] = old
                free.pop(old)
    return list(out.values())


def board(now, saved=None):
    """(the groups, most frequent first, and every slip still being practiced, in order). A slip has its state in "st"."""
    saved = saved or load()
    slips, week = gather(saved, now), Counter()
    for s in slips:
        s["week"] = True
        week[s["type"]] += 1
    keys = {s["key"] for s in slips}   # one that was begun stays until it is fixed, also after its week is over
    slips += [{**st["slip"], "week": False} for k, st in saved["slips"].items() if k not in keys and st.get("answers") and not st.get("done")]
    for s in slips:
        st = {"stage": 1, "due": None, "done": None, "problems": [], "answers": [], **saved["slips"].get(s["key"], {})}
        if st["done"] and s["at"] > st["done"]:   # it came back after it was fixed
            st.update(stage=1, due=None, done=None)
        s["st"], s["waiting"] = st, bool(st["due"] and st["due"] > now.date().isoformat())
    slips.sort(key=lambda s: (-week[s["type"]], s["type"], not s["sure"], -s["at"]))
    groups = []
    for kind in dict.fromkeys(s["type"] for s in slips if s["week"]):
        here = [s for s in slips if s["week"] and s["type"] == kind]
        groups.append({"type": kind, "name": KINDS.get(kind, KINDS["other"]), "count": len(here), "fixed": sum(bool(s["st"]["done"]) for s in here), "topics": Counter(s["topic"] for s in here if s["topic"]).most_common(4)})
    left = [s for s in slips if not s["st"]["done"]]
    last = lambda s: s["st"]["answers"][-1]["at"] if s["st"]["answers"] else 0
    # First what has come back, then the one being worked on, then the most frequent kind.
    left.sort(key=lambda s: (not s["st"]["due"], -last(s)))
    return groups, left


# ---------- the problems ----------
def unused(st):
    done = {a["id"] for a in st["answers"]}
    return [p for p in st["problems"] if p["id"] not in done]


def current(slip, make=True):
    """The problem this slip is at, or None: it is waiting for its day, or nothing is written yet."""
    st = slip["st"]
    if slip["waiting"] or st["done"]:
        return None
    left = unused(st)
    fitting = [p for p in left if p.get("watch")] if st["stage"] == 1 else sorted(left, key=lambda p: bool(p.get("watch")))
    if fitting or not slip.get("rewrite"):
        return fitting[0] if fitting else None
    if not make:
        return {"kind": "rewrite"}
    ids = [a["id"] for a in st["answers"]]
    old = [rewrites.make(*re.fullmatch(r"([a-z-]+)-(\d+)-(\w+)", i).groups()) for i in ids if i.startswith(slip["rewrite"] + "-")]
    for n in range(60):   # the same one until it is answered, and then one with other lines
        item = rewrites.make(slip["rewrite"], int(short(f"{slip['key']}{len(ids)}.{n}"), 16) % 10 ** 6)
        if all((item["before"], item["after"]) != (o["before"], o["after"]) for o in old):
            break
    return {"kind": "rewrite", **{k: v for k, v in item.items() if k != "kind"}, "item": item}


def wants(slip):
    """What still has to be written before this slip can go all the way, or None."""
    if slip.get("rewrite"):
        return None
    st, left = slip["st"], unused(slip["st"])
    watch, more = int(st["stage"] == 1 and not any(p.get("watch") for p in left)), 4 - st["stage"] - len(left)
    return {"problems": max(more, watch), "watch": watch} if more > 0 or watch else None


def fix(ids):
    """Mark them corrected the way it is always done, so XP and the counts agree."""
    for i in ids:
        r = subprocess.run([sys.executable, str(ROOT / "log" / "mistakes.py"), "fixed", str(i)], env={**os.environ, "MATHLEET_LOG": str(DATA / "mistakes.jsonl")}, capture_output=True, text=True)
        if r.returncode:   # it was removed from the log meanwhile
            print(r.stderr.strip(), file=sys.stderr)


def answer(key, id_, ok=None, pick=None, now=None):
    """Keep an answer. None if that isn't the problem this slip is at, such as in a second window."""
    now = now or datetime.now().astimezone()

    def edit(saved):
        slip = next((s for s in board(now, saved)[1] if s["key"] == key), None)
        p = slip and current(slip)
        if not p or p["id"] != id_:
            return None
        right = pick == p["right"] if pick is not None and p["kind"] == "choose" else ok is True
        st = slip["st"]
        st["answers"] = [*st["answers"], {"id": id_, "at": now.timestamp() * 1000, "ok": right, "stage": st["stage"]}]
        if not right:
            st.update(stage=max(1, st["stage"] - 1), due=None)
        elif st["stage"] < 3:
            st["stage"] += 1
            st["due"] = (now.date() + timedelta(days=WAIT)).isoformat() if st["stage"] == 3 else None
        else:
            st["done"], st["due"] = now.timestamp() * 1000, None
        st["slip"] = {k: v for k, v in slip.items() if k not in ("st", "waiting", "week")}
        saved["slips"][key] = st
        for k, old in list(saved["slips"].items()):
            if old.get("done") and old["done"] < (now - timedelta(days=60)).timestamp() * 1000:
                del saved["slips"][k]
        if st["done"]:
            given = [q["problem"] for q in st["problems"]]
            fix([e["id"] for e in log() if e["fixed"] is None and (e["id"] in slip["mistakes"] or any(alike(e["problem"], g) for g in given))])
        return {"ok": right, "stage": st["stage"], "due": st["due"], "done": bool(st["done"]), "more": bool(current({**slip, "waiting": bool(st["due"])}, make=False))}
    return change(edit)


# ---------- for the page ----------
def summary(now=None):
    """The card on the home page."""
    _, left = board(now or datetime.now().astimezone())
    waiting = [s["st"]["due"] for s in left if s["waiting"]]
    return {"slips": len(left), "ready": sum(bool(current(s, make=False)) for s in left), "waiting": len(waiting), "back": min(waiting, default=None)}


def asked():
    """Whether problems were asked for, and what became of it."""
    rows = [r for r in ask.usable() if r["topic"].lower() == TOPIC.lower()]
    return {"topic": TOPIC, "listening": ask.status()["listening"], "going": any(r["status"] in ("waiting", "working") for r in rows), "sorry": rows[-1].get("why") if rows and rows[-1]["status"] == "sorry" else None}


def shown(p, stage):
    """A problem with its math typeset. What only the checker needs stays behind."""
    if p["kind"] == "rewrite":
        return {"id": p["id"], "kind": "rewrite", "item": rewrites.typeset([p["item"]])[0]}
    safe = lambda t: html.escape(t, quote=False)   # a bare < is not a tag, and inside math it is read back
    big = lambda t: f"$${safe(t)}$$"
    out = {"id": p["id"], "kind": p["kind"], **{k: safe(p[k]) for k in ("problem", "ask", "hint", "answer", "why") if p.get(k)},
           "turn": {**{k: big(p["turn"][k]) for k in ("before", "after")}, "also": safe(p["turn"].get("also", ""))}}
    if p["kind"] == "choose":
        out.update(choices=[safe(c) for c in p["choices"]], right=p["right"])
    if stage == 1 and p.get("watch"):
        out["watch"] = {"line": big(p["watch"]["line"]), "text": safe(p["watch"]["text"])}
    return tex.fill(out)


def page(skip=(), now=None):
    """Everything /myweek shows. skip: slips left for later, which come last."""
    saved = load()
    groups, left = board(now or datetime.now().astimezone(), saved)
    ready = sorted([s for s in left if current(s, make=False)], key=lambda s: s["key"] in skip)
    name = lambda s: {"key": s["key"], "name": KINDS.get(s["type"], KINDS["other"]), "topic": s["topic"], "stage": s["st"]["stage"], "due": s["st"]["due"]}
    here = ready[0] if ready else None
    done = max(((st["answers"][-1], k, st) for k, st in saved["slips"].items() if st.get("answers")), key=lambda d: d[0]["at"], default=None)
    last = done and {"key": done[1], "id": done[0]["id"], "ok": done[0]["ok"], "stage": done[2]["stage"], "due": done[2]["due"], "done": bool(done[2]["done"]), "more": any(s["key"] == done[1] for s in ready)}   # so the page notices a double tap
    return {"groups": groups, "last": last, "now": here and {**name(here), "problem": shown(current(here), here["st"]["stage"])}, "ready": len(ready), "waiting": sorted([name(s) for s in left if s["waiting"]], key=lambda s: s["due"]),
            "unwritten": sum(bool(wants(s)) for s in left), "asked": asked(), "stuck": stuck.counts()}


# ---------- taking new problems ----------
def tight(text):
    return re.sub(r"\s|\\(?:left|right)(?![a-z])", "", lines.bare(text)).rstrip(".")


def agrees(given, check):
    """Whether an answer or a choice says the same as the end of the check. None when it is words, which can't be compared."""
    end, known = check[1], set(lines.letters(check[0])) | set(lines.letters(check[1]))
    try:
        if not lines.is_statement(end):
            given = re.sub(r"^\s*[A-Za-z]\s*=(?!.*=)", "", lines.bare(given))   # x = 4 for 4
        elif not lines.is_statement(given) and len(known) == 1:
            given = f"{min(known)}={given}"
        if lines.is_statement(given) != lines.is_statement(end) or not set(lines.letters(given)) <= known:
            return None
        return not lines.same(end, given)
    except (lines.Unreadable, ZeroDivisionError):
        return None


def numbers(p, where):
    """Works the problem out with numbers."""
    if p.get("unchecked"):
        return need(isinstance(p["unchecked"], str), f"{where}: unchecked has to say why")
    check, answers = p.get("check"), p.get("answers")
    advice = '\nWrite it so it can be checked, or say why it can\'t be: "unchecked"'
    try:
        if isinstance(check, list):
            need(len(check) == 2 and all(isinstance(c, str) for c in check), f"{where}: check is one line with answers, or two lines that say the same")
            wrong = lines.same(*check)
            need(not wrong, f"{where}: the two lines in check don't say the same: {wrong}")
            right = agrees(p["answer"], check)
            need(right is not False, f"{where}: the answer {p['answer']} differs from the verified one in check, {check[1]}")
            for n, c in enumerate(p["choices"] if right and p["kind"] == "choose" else [], 1):
                need(n == p["right"] or not agrees(c, check), f"{where}: choice {n} is right too")
        else:
            need(isinstance(check, str) and isinstance(answers, list) and all(isinstance(a, dict) and a for a in answers), f"{where} needs check and answers, or why it is unchecked")
            one = [k for k in lines.letters(check) if k not in ("i", "e")]
            need(not re.search(r"[<>]|\\[lg](e|eq|t)(?![a-z])", check), f"{where}: for an inequality give check as two lines, the problem and its answer")
            need(answers or len(one) == 1, f"{where}: give the answers that solve it")
            wrong = lines.answered(check, answers)
            need(not wrong, f"{where}: {wrong}")
            shown = p["answer"]
            if len(one) == 1 and not lines.letters(shown):
                shown = f"{one[0]}={shown}"
            if lines.is_statement(shown) and set(lines.letters(shown)) <= set(lines.letters(check)):
                wrong = lines.same(check, shown, answers)
                need(not wrong, f"{where}: the answer differs from the verified solution: {wrong}")
        wrong = lines.same(p["turn"]["before"], p["turn"]["after"], answers or [])
        need(not wrong, f"{where}: the step in turn doesn't hold: {wrong}")
    except (lines.Unreadable, KeyError, ZeroDivisionError) as e:
        raise SystemExit(f"{where}: {e}{advice}")


def check(p, slip, others, where):
    text = lambda v: isinstance(v, str) and bool(v.strip())
    need(isinstance(p, dict) and p.get("kind") in ("choose", "paper"), f"{where} needs kind choose or paper")
    for k in ("problem", "answer", "why", *(["hint"] if p["kind"] == "paper" else [])):
        need(text(p.get(k)), f"{where} needs {k}")
    told_ = [p["problem"], p["answer"], p["why"], p.get("hint", ""), p.get("ask", "")]
    if p["kind"] == "choose":
        c = p.get("choices")
        need(isinstance(c, list) and len(c) >= 2 and all(map(text, c)), f"{where} needs at least 2 choices")
        need(type(p.get("right")) is int and 1 <= p["right"] <= len(c), f"{where}: right is counted from 1 to {len(c)}")
        need(len({tight(x) for x in c}) == len(c), f"{where}: two choices are alike")
        need(tight(c[p["right"] - 1]) == tight(p["answer"]), f"{where}: the answer is {p['answer']}, but right points at {c[p['right'] - 1]}")
        told_ += c
    turn, watch = p.get("turn"), p.get("watch")
    need(isinstance(turn, dict) and text(turn.get("before")) and text(turn.get("after")), f"{where} needs turn, with before and after")
    (a, old), (b, new) = moves.boxes(turn["before"]), moves.boxes(turn["after"])
    need(old and new, f"{where}: box the piece that changes with \\x{{...}} in both lines of turn")
    need(tight(a) == tight(b) or text(turn.get("also")), f"{where}: something outside the box changed too:\n  {a}\n  {b}\nBox it, or say what else happened (also)")
    told_.append(turn.get("also", ""))
    given = tight(p["answer"])
    if watch is not None:
        need(isinstance(watch, dict) and text(watch.get("line")) and text(watch.get("text")) and moves.boxes(watch["line"])[1], f"{where}: watch needs line, with \\x{{...}} around the spot, and text")
        need(len(given) < 3 or (given not in tight(watch["line"]) and given not in tight(watch["text"])), f"{where}: watch gives the answer away")
        told_.append(watch["text"])
    need(p["kind"] == "choose" or len(given) < 3 or given not in tight(p["hint"]), f"{where}: the hint gives the answer away")
    need(all(isinstance(t, str) for t in told_), f"{where}: every text has to be words")
    loud = re.search(r"[–—!]", re.sub(r"\$.+?\$", "", " ".join(told_), flags=re.S))
    need(not loud, f"{where}: write it without {loud and loud[0]}")
    need(not slip["problem"] or not alike(p["problem"], slip["problem"]), f"{where} is the old problem again. Use other numbers")
    need(not any(xp.same(p["problem"]) == xp.same(o) for o in others), f"{where} is there twice")
    numbers(p, where)


def add(new, now=None):
    need(isinstance(new, dict) and isinstance(new.get("slips"), list) and new["slips"], 'the file needs {"slips": [{"key", "problems"}]}')

    def edit(saved):
        slips, taken = {s["key"]: s for s in board(now or datetime.now().astimezone(), saved)[1]}, []
        for row in new["slips"]:
            slip = slips.get(row.get("key")) if isinstance(row, dict) and isinstance(row.get("key"), str) else None
            need(slip, f"no slip with the key {row.get('key') if isinstance(row, dict) else row}: run myweek.py needs")
            problems, st = row.get("problems"), slip["st"]
            need(isinstance(problems, list) and problems, f"{slip['key']} needs problems")
            for n, p in enumerate(problems, 1):
                where = f"{slip['key']}, problem {n}"
                check(p, slip, [o["problem"] for o in st["problems"]], where)
                st["problems"] = [*st["problems"], {**p, "id": f"p{len(st['problems']) + 1}"}]
            still = wants(slip)
            need(not still, f"{slip['key']} needs {still and still['problems']} more{', one of them with watch' if still and still['watch'] else ''}")
            st["slip"] = {k: v for k, v in slip.items() if k not in ("st", "waiting", "week")}
            saved["slips"][slip["key"]] = st
            taken += st["problems"][-len(problems):]
        for p in taken:   # math that can't be typeset stops here, not on the page
            shown(p, 1)
        return len(taken)
    return change(edit)


def needs(now=None):
    out = []
    for s in board(now or datetime.now().astimezone())[1]:
        if want := wants(s):
            out.append({"key": s["key"], "write": want["problems"], "with watch": want["watch"], "stage": s["st"]["stage"], **{k: s[k] for k in ("type", "topic", "problem", "where", "detail")},
                        **({"used": [p["problem"] for p in s["st"]["problems"]]} if s["st"]["problems"] else {})})
    return out


if __name__ == "__main__":
    a, today = sys.argv[1:], datetime.now().astimezone()
    if a == ["needs"]:
        print(json.dumps(needs(), ensure_ascii=False, indent=1))
    elif a[:1] == ["add"] and len(a) == 2:
        try:
            print(f"{add(json.loads(Path(a[1]).read_text(encoding='utf-8')))} problems kept")
        except (OSError, ValueError) as e:
            raise SystemExit(f"{a[1]}: {e}")
        print(f"{len(needs())} slips still need some")
    elif a == ["list"]:
        groups, left = board(today)
        for g in groups:
            print(f"{g['count']} {g['type']}, {g['fixed']} fixed" + "".join(f"; {t} {n}" for t, n in g["topics"]))
        for s in left:
            print(f"{s['key']}  {s['type']}, {s['topic'] or 'no topic'}: " + (f"back on {s['st']['due']}" if s["waiting"] else f"problem {s['st']['stage']} of 3" + ("" if current(s, make=False) else ", not written yet")))
        if not left:
            print("nothing to practice")
    elif a == ["now"]:
        for s in board(today)[1]:
            if p := current(s):
                print(f"{s['key']} {p['id']}  " + (p["problem"] if p["kind"] != "rewrite" else f"{p['item']['before']}  to  {p['item']['after']}"))
    elif a[:1] == ["answer"] and len(a) == 4 and a[3] in ("right", "again"):
        done = answer(a[1], a[2], ok=a[3] == "right")
        need(done, "that isn't the problem this slip is at: run myweek.py now")
        print("fixed" if done["done"] else f"back on {done['due']}" if done["due"] else f"now at problem {done['stage']} of 3")
    else:
        raise SystemExit(__doc__)
