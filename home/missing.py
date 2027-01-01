#!/usr/bin/env python3
"""The missing piece (REQ-437 to REQ-441): one idea that may be behind slips in different topics, and a short test that can also say no.

Only slips that the coach has placed count (log/mistakes.py block). What each idea rests on comes from subjects/map.json.
Every step is one line in data/missing.jsonl, and the state is worked out again from those lines each time:
  start    {slips: [mistake ids], ideas: [topics]}
  answer   {n, id, q, what, form, pick, ok, unsure}, and "more" on the one that finishes the first round: the idea to ask 2 more about, or null
  end      {result, idea, sure}
  rebuild  {idea}
  next     {}: they have read the result and went on to what was waiting behind it
each with v, case, at and do. A line that can't be read is counted and left as it is."""
import fcntl
import hashlib
import html
import json
import math
import os
import random
import time
from contextlib import contextmanager

import subjects as s
import trace_slips as trace

STEPS = 2                # how far back from a slip's block an idea is looked for
WEIGHT = (4, 2, 1)       # by the steps between them. Only for the order, and never shown
IDEAS = 3                # tested in one go
MOST = 8                 # questions in one test
SEEN = 30 * s.DAY        # a question whose answer was shown is not asked again for so long
STALE = 7 * s.DAY        # a test left alone for so long can be started again
RESULTS = ("named", "apart", "rejected", "open")


# ---------- the file ----------
def file():
    return s.DATA / "missing.jsonl"


@contextmanager
def locked(how):
    with (s.DATA / "missing.lock").open("a") as lock:
        fcntl.flock(lock, how)
        yield


def good(e):
    """Whether a line is one of ours."""
    whole = lambda *names: all(type(e.get(k)) is int for k in names)
    text = lambda *names: all(isinstance(e.get(k), str) for k in names)
    if not (isinstance(e, dict) and e.get("v") == 1 and text("case", "do") and type(e.get("at")) in (int, float) and math.isfinite(e["at"])):
        return False
    if e["do"] == "start":
        return isinstance(e.get("slips"), list) and all(type(i) is int for i in e["slips"]) and isinstance(e.get("ideas"), list) and bool(e["ideas"]) and all(isinstance(i, str) for i in e["ideas"])
    if e["do"] == "answer":
        return whole("n", "q", "pick") and min(e["n"], e["q"], e["pick"]) >= 0 and text("id", "what") and type(e.get("ok")) is bool and type(e.get("unsure")) is bool and all(isinstance(e.get(k), (str, type(None))) for k in ("more", "form"))
    if e["do"] == "end":
        return e.get("result") in RESULTS and (text("idea") if e["result"] in ("named", "rejected") else e.get("idea") is None) and e.get("sure") in ("clear", "leaning", None)
    return e["do"] == "next" or e["do"] == "rebuild" and text("idea")


def replay():
    """Every case in the order they began, and how many lines can't be read. Of two lines that say the same thing, the first counts."""
    cases, damaged = {}, 0
    for line in file().read_bytes().split(b"\n") if file().exists() else []:
        if not line.strip():
            continue
        try:
            e = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            e = None
        if not good(e):
            damaged += 1
        elif e["do"] == "start":
            cases.setdefault(e["case"], {"id": e["case"], "at": e["at"], "slips": e["slips"], "ideas": list(dict.fromkeys(e["ideas"])), "answers": [], "end": None, "rebuilt": None, "read": False})
        elif e["case"] in cases:   # without its start, a line says nothing
            case = cases[e["case"]]
            if e["do"] == "answer":
                case["answers"].append(e)
            elif e["do"] == "end":
                case["end"] = case["end"] or e
            elif e["do"] == "next":
                case["read"] = True
            else:
                case["rebuilt"] = e
    return list(cases.values()), damaged


def append(*events):
    """Add lines in one write, so that all of them are there or the last one is cut off. A line that was cut off before is closed first."""
    data = "".join(json.dumps({"v": 1, **e}, ensure_ascii=False) + "\n" for e in events).encode()
    with file().open("a+b", buffering=0) as f:
        if f.seek(0, os.SEEK_END):
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                data = b"\n" + data
        if f.write(data) != len(data):
            raise OSError("missing.jsonl could not be written whole")
        os.fsync(f.fileno())


def form_of(q):
    """A question with its choices in their order, and nothing about which one is right: the page gets this during a test."""
    return hashlib.sha256(json.dumps([q["q"], q["choices"]]).encode()).hexdigest()[:12]


def both(names):
    """A, B and C"""
    return " and ".join(filter(None, [", ".join(names[:-1]), *names[-1:]]))


class View:
    """Everything as it is now: the log, the map and the file."""
    def __init__(self, now):
        self.now, self.all = now, s.topics()
        self.place, self.near = {i: n for n, i in enumerate(self.all)}, {}
        self.about = self.found = None   # worked out only when they are needed
        self.cases, self.damaged = replay()
        self.case = self.cases[-1] if self.cases else None
        self.rows = sorted(((s.xp.stamp(e["time"]), e) for e in trace.log()), key=lambda r: r[0])
        self.recent = [(at, e) for at, e in self.rows if now - at <= s.SLIP_DAYS * s.DAY]

    # ---------- the map ----------
    def idea(self, i):
        return {"id": i, "title": self.all[i]["title"], "in": self.all[i]["in"], "subject": self.all[i]["subject"]}

    def titles(self, ids):
        return both([self.all[i]["title"] for i in ids])

    def reach(self, block):
        """What a slip with this block may come from: {idea: steps back}."""
        if block not in self.near:
            out, row = {block: 0}, [block]
            for n in range(1, STEPS + 1):
                row = [x for i in row for x in self.all[i]["needs"] if x not in out]
                out.update(dict.fromkeys(row, n))
            self.near[block] = out
        return self.near[block]

    def right(self, i, since):
        """The different problems on a topic that were right after a time. Only sure ones."""
        self.found = self.found or s.evidence(self.all, looks=False)
        return {r["what"] for r in self.found[i]["right"] if r["kind"] in ("paper", "answer") and r["sure"] and r["at"] > since}

    def home(self, e):
        self.about = self.about or s.belongs(self.all)
        return trace.home_of(e, self.about)

    # ---------- the slips ----------
    def placed(self, rows):
        return [(at, e) for at, e in rows if isinstance(e.get("block"), str) and e["block"] in self.all]

    @staticmethod
    def once(rows):
        """The same problem is one sign, by its newest slip."""
        return list({s.xp.same(e["problem"]): (at, e) for at, e in rows}.values())

    def counted(self):
        """Placed slips that no rebuild has settled."""
        done, settled = trace.repairs(), set()
        for c in self.cases:
            if c["rebuilt"] and c["rebuilt"]["idea"] in self.all:
                settled |= {e["id"] for _, e in self.explained(c, c["rebuilt"]["idea"])}
        return [(at, e) for at, e in self.placed(self.recent) if at > done.get(e["block"], 0) and e["id"] not in settled]

    def of(self, case):
        """The slips a case began with, as far as they are still in the log."""
        return self.once(self.placed([(at, e) for at, e in self.rows if e["id"] in case["slips"]]))

    def explained(self, case, i):
        """The slips of a case that an idea would explain. The idea asked about last explains what the missed one that led to it does."""
        also = {i}
        if i not in case["ideas"]:
            low = self.deepest({x: m for x, m in self.marks(self.run(case)[1]).items() if x in case["ideas"]})
            also |= {x for x in low[:1] if i in self.all[x]["needs"]}
        return [(at, e) for at, e in self.of(case) if also & set(self.reach(e["block"]))]

    def closed(self, i, rows):
        """Whether two different problems about an idea were right after the newest of these slips."""
        return len(self.right(i, max(at for at, *_ in rows))) >= 2

    def ranked(self, rows):
        """[(idea, its slips)], the likeliest first. An idea with two different right answers after its newest slip is closed, as in subjects.own()."""
        found = {}
        for at, e in rows:
            for i, n in self.reach(e["block"]).items():
                found.setdefault(i, []).append((at, e, n))
        order = sorted(found, key=lambda i: (-sum(WEIGHT[n] for *_, n in found[i]), sum(n for *_, n in found[i]), self.place[i]))
        return [(i, [(at, e) for at, e, _ in found[i]]) for i in order if not self.closed(i, found[i])]

    # ---------- the questions ----------
    def fresh(self):
        """Whether both questions of an idea can be asked: their answers weren't shown lately."""
        shown = {a["what"] for a in s.quick_looks()[0] if self.now - a["at"] <= SEEN}
        for c in self.cases:
            if self.finished(c):   # a test that was left has shown no answers
                shown |= {a["what"] for a in c["answers"] if self.now - (c["end"] or a)["at"] <= SEEN}
        return lambda i: len(self.all[i]["check"]) >= 2 and not shown & {s.name_of(q) for q in self.all[i]["check"][:2]}

    def run(self, case):
        """The questions of a test in their order, and the answers that fit them: [(idea, q)], {n: answer}. A lost answer is asked for again."""
        order, given, more = [(i, q) for q in (0, 1) for i in case["ideas"]], {}, None
        first = len(order)
        for a in case["answers"]:
            if 1 <= a["n"] <= first and a["n"] not in given and order[a["n"] - 1] == (a["id"], a["q"]):
                given[a["n"]] = a
                more = a.get("more", more)
        if len(given) == first and more:
            order += [(more, 0), (more, 1)]
            for a in case["answers"]:
                if first < a["n"] <= first + 2 and order[a["n"] - 1] == (a["id"], a["q"]):
                    given.setdefault(a["n"], a)
        return order, given

    def same(self, a):
        """Whether an answer's question and its choices still read as they did. An older line has no form, but what it says must still fit."""
        check = self.all[a["id"]]["check"] if a["id"] in self.all else []
        if a["q"] >= len(check):
            return False
        q = check[a["q"]]
        return s.name_of(q) == a["what"] and a.get("form") in (None, form_of(q)) and a["ok"] == (a["pick"] == q["answer"]) and a["unsure"] == (a["pick"] == len(q["choices"]) - 1) and a["pick"] < len(q["choices"])

    def changed(self, case):
        order, given = self.run(case)
        return any(i not in self.all or q >= len(self.all[i]["check"]) for i, q in order) or not all(self.same(a) for a in given.values())

    def finished(self, case):
        order, given = self.run(case)
        return bool(case["end"]) or len(given) == len(order) or self.changed(case)

    def most(self, ideas):
        """The most questions a test of these ideas can have, whatever the answers."""
        n, fresh = 2 * len(ideas), self.fresh()
        return n + 2 if 0 < n <= MOST - 2 and any(x not in ideas and fresh(x) for i in ideas for x in self.all[i]["needs"]) else n

    # ---------- what the answers say ----------
    def marks(self, given):
        """{idea: holds, missed or split}, for each idea with both answers."""
        by = {}
        for _, a in sorted(given.items()):
            if self.same(a):
                by.setdefault(a["id"], []).append(a["ok"])
        return {i: "holds" if all(x) else "split" if any(x) else "missed" for i, x in by.items() if len(x) == 2}

    def deepest(self, marks):
        """The missed ideas with nothing missed behind them."""
        gone = [i for i in marks if marks[i] == "missed"]
        return [i for i in gone if not set(gone) & set(s.behind(i, self.all))]

    def next_need(self, case, given):
        """After the first round: the need of the deepest missed idea that is worth 2 more questions, or None."""
        low = self.deepest(self.marks(given))
        if not low or 2 * len(case["ideas"]) + 2 > MOST:
            return None
        fresh, rows = self.fresh(), self.of(case)
        reaches = [self.reach(e["block"]) for _, e in rows]
        led = lambda i: [r for r, x in zip(rows, reaches) if {i, low[0]} & set(x)]   # the slips it would be named for
        needs = [i for i in self.all[low[0]]["needs"] if i not in case["ideas"] and fresh(i) and not (led(i) and self.closed(i, led(i)))]
        return max(needs, key=lambda i: sum(WEIGHT[r[i]] for r in reaches if i in r), default=None)

    def since(self, case, i):
        """The problems about an idea that were right after the slips it would explain."""
        rows = self.explained(case, i)
        return self.right(i, max(at for at, _ in rows)) if rows else set()

    def judge(self, case, given):
        """What the answers come to: {result, idea, sure}, and the reason when it stays open."""
        end = lambda result, idea=None, sure=None: {"result": result, "idea": idea, "sure": sure}
        if self.changed(case):
            return end("open"), "A question has changed since you began, so these answers can’t be put together."
        marks = self.marks(given)
        having = lambda mark: [i for i in marks if marks[i] == mark]
        low, held, split, missed = self.deepest(marks), having("holds"), having("split"), having("missed")
        if len(low) == 1 and held and len(self.explained(case, low[0])) >= 2 and not set(split) & set(s.behind(low[0], self.all)):
            on = [i for i in marks if low[0] in s.behind(i, self.all)]   # what rests on it: missed or split fits, but holding speaks against it
            return end("named", low[0], "leaning" if set(split) - set(on) or set(held) & set(on) or self.since(case, low[0]) else "clear"), ""
        shared = [i for i in case["ideas"] if len(self.explained(case, i)) >= 2]
        if low and shared and not split and all(marks.get(i) == "holds" for i in shared):
            return end("apart"), ""
        if len(held) == len(marks):
            return end("rejected", case["ideas"][0]), ""
        if len(missed) == len(marks):
            return end("open"), "You missed all of them, so this can’t tell one idea from another."
        if split:
            return end("open"), f"You had one of the two questions about {self.titles(split)} right, so that could go either way." if len(split) == 1 else f"You had one of the two questions right about each of these: {self.titles(split)}. That could go either way."
        if len(low) > 1:
            return end("open"), f"You missed {self.titles(low)}, and " + ("neither rests on the other." if len(low) == 2 else "none of them rests on another.")
        return end("open"), "Your answers don’t point to one idea."

    def why(self, given, end, reason):
        """The sentences under a result, the ideas that are still open, and what speaks against it."""
        marks, i = self.marks(given), end["idea"]
        held = [x for x in marks if marks[x] == "holds"]
        if end["result"] != "named":
            return {"open": [reason or "Your answers don’t point to one idea."], "apart": [f"You had both questions about {self.titles(held)} right."] * bool(held), "rejected": ["You had every question right."]}[end["result"]], self.deepest(marks) if end["result"] == "apart" else [], []
        on = lambda x: i in s.behind(x, self.all)
        unsure = sum(a["unsure"] for a in given.values() if a["id"] == i)
        said = ("You missed both questions about it", "You missed one question about it and said you don’t know the other yet", "You said you don’t know it yet")[min(unsure, 2)]
        out = [said + (f", and {self.titles(held)} held." if held else ".")]
        out += [f"You missed {self.all[x]['title']} too, and it rests on this." for x in marks if marks[x] == "missed" and on(x)]
        out += ["There may be something further back."] * any(x not in marks for x in self.all[i]["needs"])
        return out, [x for x in marks if marks[x] == "split" and not on(x)], [f"You had both questions about {self.all[x]['title']} right, and it rests on this." for x in held if on(x)]

    # ---------- what there is to show ----------
    def candidate(self):
        """The idea to look at now, its slips, its rivals, and the ideas of its test ([] if there can be none). None if nothing would explain two problems.
        After a finished case it takes a slip that none of the tested ideas would explain or that wasn't there yet, and an idea that wasn't the likeliest then has to be near two of them: a far one, such as numbers, would explain almost anything."""
        rows = self.once(self.counted())
        if len(rows) < 2:
            return None
        old = {e["id"] for c in self.cases if self.finished(c) for _, e in self.of(c) if {i for i, _ in self.run(c)[0]} & set(self.reach(e["block"]))}
        ranked = self.ranked(rows)
        many = [(i, x) for i, x in ranked if len(x) >= 2]
        close = lambda i, x: i == many[0][0] or sum(self.reach(e["block"])[i] < STEPS for _, e in x) >= 2
        top, mine = next(((i, x) for i, x in many if not {e["id"] for _, e in x} <= old and close(i, x)), (None, None))
        if not top:
            return None
        back, blocks, fresh = set(s.behind(top, self.all)), {e["block"] for _, e in rows}, self.fresh()

        def three(fits):
            """The idea, the best one behind it, the best block beside it (rather one that doesn't rest on it), and then by rank."""
            ids, out = [i for i, _ in ranked if i != top and fits(i)], [top]
            beside = sorted((i for i in ids if i in blocks and i not in back), key=lambda i: top in s.behind(i, self.all))
            for some in ([i for i in ids if i in back], beside, ids, ids):
                out += [i for i in some if i not in out][:len(out) < IDEAS]
            return out
        test = three(fresh) if fresh(top) else []
        test = test if len(test) > 1 else []   # one idea alone can't be told from anything
        newest, known = max(at for at, _ in mine), {e["id"] for _, e in mine}
        against = [f"It wouldn’t explain your slip in “{html.escape(e['problem'])}”." for _, e in rows if e["id"] not in known]
        against += ["You had a problem about it right since the last of these slips."] * bool(self.right(top, newest))
        return {"idea": top, "slips": mine, "others": (test or three(lambda i: True))[1:], "test": test, "against": against}

    def slips(self, rows, i, reasons=True):
        """Slips for the page, each with its way back to an idea. Before a result it goes without the reasons: some of them hold the answer to a question."""
        out = []
        for at, e in sorted(rows, key=lambda r: -r[0]):
            home = self.home(e)
            way = trace.path(home, i, self.all) or trace.path(e["block"], i, self.all)
            out.append({"problem": html.escape(e["problem"]), "where": html.escape(e["where"]), "day": trace.day(at), "in": self.all[home]["title"] if home else "",
                        "path": [{"id": b, "subject": self.all[b]["subject"], "title": self.all[b]["title"], "why": self.all[a]["why"].get(b, "") if reasons else ""} for a, b in zip(way, way[1:])]})
        return out

    def request(self, i):
        return f"Test one idea: {self.all[i]['title']} ({self.all[i]['in']})"[:trace.MOST_ASKED]

    def waiting(self, i):
        """Whether two problems on paper about an idea are with the coach already."""
        rows = s.read(s.DATA / "study-requests.json", [])
        return isinstance(rows, list) and any(isinstance(r, dict) and r.get("topic") == self.request(i) and r.get("status") in ("waiting", "working") for r in rows)

    def question(self):
        order, given = self.run(self.case)
        n = next(k for k in range(1, len(order) + 1) if k not in given)
        i, k = order[n - 1]
        q = self.all[i]["check"][k]
        choices = list(range(len(q["choices"]) - 1))
        random.Random(s.name_of(q)).shuffle(choices)   # the last one, "I don't know yet", stays last
        return {"n": n, "form": form_of(q), "most": max(self.most(self.case["ideas"]), len(order)), "ask": q["q"], "choices": [[c, q["choices"][c]] for c in [*choices, len(choices)]]}

    def answers(self, given):
        out = []
        for _, a in sorted(given.items()):
            if self.same(a):
                q = self.all[a["id"]]["check"][a["q"]]
                out.append({"ask": q["q"], "pick": q["choices"][a["pick"]], "right": q["choices"][q["answer"]], "ok": a["ok"], "unsure": a["unsure"], "because": q["because"], "idea": self.idea(a["id"])})
        return out

    def after(self, case, i, since):
        """Since a rebuild: slips traced to the idea again, how many different problems were right, and whether that is enough: two, one of them where it had slipped."""
        where = {self.home(e) or e["block"] for _, e in self.explained(case, i)}
        right = {t: self.right(t, since) for t in {i, *where}}
        n = len(set().union(*right.values()))
        return [(at, e) for at, e in self.placed(self.recent) if at > since and e["block"] == i], n, n >= 2 and any(right[t] for t in where)

    def page(self):
        """The state, before its math is typeset."""
        looked = lambda e: "block" in e and (e["block"] is None or e["block"] in self.all)
        out = {"state": "few", "case": None, "unplaced": sum(not looked(e) for _, e in self.recent), "none": sum(looked(e) and e["block"] is None for _, e in self.recent), "of": len(self.recent), "damaged": self.damaged,
               "idea": None, "others": [], "against": [], "slips": [], "test": False, "asks": 0, "most": 0, "paper": False, "question": None, "sure": None, "why": [], "day": None, "right": 0, "answers": [], "next": None}
        case = self.case
        if case and not self.finished(case):   # nothing here may say what is being tested, or how it goes
            left = self.now - max([case["at"], *(a["at"] for a in case["answers"])]) >= STALE
            asked = self.question()
            return {**out, "state": "testing", "case": case["id"], "test": bool(left and (self.candidate() or {}).get("test")), "asks": 2 * len(case["ideas"]), "most": asked["most"], "question": asked}
        new, back, shown = self.candidate(), self.returned(out), self.shown()
        waits = back[0] if back else new and {**out, "state": "candidate", "idea": self.idea(new["idea"]), "others": [self.idea(i) for i in new["others"]], "against": new["against"], "slips": self.slips(new["slips"], new["idea"], reasons=False),
                                 "test": bool(new["test"]), "asks": 2 * len(new["test"]), "most": self.most(new["test"]), "paper": self.waiting(new["idea"])}
        old = self.result(shown, out) if shown else None
        if not (old and waits):
            return old or waits or out
        if not back and old["state"] == "named" and old["idea"] == waits["idea"]:   # the same idea again: the result says it already
            return old
        later = (back[1] if back else max(at for at, _ in new["slips"])) >= (shown["end"] or {"at": self.last(shown)})["at"]
        if shown["rebuilt"] or shown["read"] or later and not (back and old["state"] == "named"):
            return waits
        return {**old, "next": f"{waits['idea']['title']} came back" if back else f"Another idea may be behind {len(new['slips'])} of your slips"}   # what was waiting before the end must not take the place of a result nobody has read

    def last(self, case):
        """When something last happened in a case."""
        return max(e["at"] for e in (case, *case["answers"], case["end"], case["rebuilt"]) if e)

    def shown(self):
        """The finished case where something happened last: a test, or a rebuild of an earlier one."""
        return max((c for c in reversed(self.cases) if self.finished(c)), key=self.last, default=None)

    def returned(self, out):
        """(the page, when it slipped) for an idea that was rebuilt and slipped again, whatever was tested since. The newest one, or None."""
        last, found, done = {}, [], trace.repairs()
        for c in sorted((c for c in self.cases if c["rebuilt"]), key=lambda c: c["rebuilt"]["at"]):
            last[c["rebuilt"]["idea"]] = c
        for i, c in last.items():
            page = self.result(c, out)
            rows, right, _ = self.after(c, i, max(c["rebuilt"]["at"], done.get(i, 0))) if page and page["state"] in ("rebuilding", "repaired") and page["idea"]["id"] == i else ([], 0, None)
            if rows:
                found.append(({**page, "state": "back", "day": trace.day(rows[-1][0]), "right": right, "slips": self.slips(rows, i)}, rows[-1][0]))
        return max(found, key=lambda f: f[1], default=None)

    def beside(self, case, ids):
        """The slips behind separate ideas, each once and under the nearest of them, with that idea at the end of its way."""
        out, mine = [], {i: [e["id"] for _, e in self.explained(case, i)] for i in ids}
        for at, e in sorted(self.of(case), key=lambda r: -r[0]):
            fits = sorted((i for i in ids if e["id"] in mine[i]), key=lambda i: self.reach(e["block"]).get(i, STEPS + 1))
            for x in self.slips([(at, e)], fits[0]) if fits else []:
                out.append({**x, "path": x["path"] or [{"id": fits[0], "subject": self.all[fits[0]]["subject"], "title": self.all[fits[0]]["title"], "why": ""}]})
        return out

    def result(self, case, out):
        """What a finished case shows, or None when it is over."""
        order, given = self.run(case)
        judged, reason = self.judge(case, given)
        end, top = case["end"] or judged, case["ideas"][0]
        i, at = end["idea"], (case["rebuilt"] or case["end"] or {"at": self.last(case)})["at"]
        if self.now - at > s.SLIP_DAYS * s.DAY or not {top, i or top} <= set(self.all):
            return None
        why, others, against = self.why(given, end, reason if len(given) == len(order) or not case["end"] else "")   # with a lost answer the reason can't be told any more
        if end["result"] == "named" and not case["rebuilt"] and (n := len(self.since(case, i))):
            against.append(f"You had {'a problem' if n == 1 else f'{n} different problems'} about it right since the last of these slips.")
        out = {**out, "state": end["result"], "case": case["id"], "idea": self.idea(i) if i else None, "others": [self.idea(x) for x in others], "against": against, "sure": end["sure"], "why": why, "answers": self.answers(given),
               "slips": self.beside(case, others) if end["result"] == "apart" else self.slips(self.explained(case, i or top), i or top)}
        if end["result"] == "named" and case["rebuilt"]:
            _, right, holds = self.after(case, i, max(at, trace.repairs().get(i, 0)))
            return {**out, "state": "repaired" if holds else "rebuilding", "day": trace.day(at), "right": right}
        return {**out, "paper": end["result"] == "open" and self.waiting(top)}


def typeset(page):
    """One formula in the log that can't be read must not take the others with it. tex.fill() leaves anything called "answers" alone, so that list goes by itself."""
    try:
        return {**s.tex.fill(page), "answers": s.tex.fill(page["answers"])}
    except (SystemExit, OSError):
        return {k: [s.typeset(x) for x in v] if isinstance(v, list) else s.typeset(v) for k, v in page.items()}


# ---------- for the server ----------
def state(now):
    if not file().exists():
        return View(now).page()
    with locked(fcntl.LOCK_SH):
        return View(now).page()


def page(now=None):
    """What /missing shows."""
    return typeset(state(now or time.time() * 1000))


def first():
    """For Today on the menu: only what waits for them, or None."""
    if not file().exists() and not any(e.get("block") for e in trace.log()):
        return None
    p = state(time.time() * 1000)
    if p["state"] == "candidate":
        title = f"One idea may be behind {len(p['slips'])} of your slips"
    elif p["state"] == "testing":
        title = f"Your test is waiting at question {p['question']['n']}"
    elif p["state"] == "back":
        title = f"{p['idea']['title']} came back"
    elif p["next"]:
        title = p["next"]
    else:
        return None
    return {"title": title, "url": "/missing"}


def act(value, ask, now=None):
    """Start a test, answer a question, go on from a result, or ask the coach for a rebuild or for problems on paper. Gives the page as it is then, or None if it can't be right.
    A request that comes too late, from a second click or an old tab, changes nothing."""
    now, v = now or time.time() * 1000, value if isinstance(value, dict) else {}
    do, id_ = v.get("do"), v.get("case")
    if not isinstance(do, str) or do not in DO or do in ("answer", "rebuild", "next") and not isinstance(id_, str):
        return None
    s.DATA.mkdir(parents=True, exist_ok=True)
    with locked(fcntl.LOCK_EX):
        view = View(now)
        if do in ("answer", "rebuild", "next") and id_ not in {c["id"] for c in view.cases} or not DO[do](view, view.page(), v, ask):
            return None
        out = View(now).page()
    return typeset(out)


def start(view, was, v, ask):
    if was["test"]:   # a new idea, or a test that was left for a week
        n = int(view.now)
        while f"c{n}" in {c["id"] for c in view.cases}:
            n += 1
        append({"case": f"c{n}", "at": int(view.now), "do": "start", "slips": [e["id"] for _, e in view.counted()], "ideas": view.candidate()["test"]})
    return True


def answer(view, was, v, ask):
    n, pick, case = v.get("n"), v.get("pick"), view.case
    if type(n) is not int or type(pick) is not int or n < 1 or pick < 0:
        return False
    if case["id"] != v["case"] or was["state"] != "testing":
        return True
    order, given = view.run(case)
    if n in given:
        return True
    if n == was["question"]["n"] and v.get("form") not in (None, was["question"]["form"]):   # it was changed while they looked at it: show it as it is now
        return True
    if n != was["question"]["n"] or pick >= len(was["question"]["choices"]):
        return False
    i, k = order[n - 1]
    q = view.all[i]["check"][k]
    e = {"case": case["id"], "at": int(view.now), "do": "answer", "n": n, "id": i, "q": k, "what": s.name_of(q), "form": form_of(q), "pick": pick, "ok": pick == q["answer"], "unsure": pick == len(q["choices"]) - 1}
    case["answers"].append(e)
    given = {**given, n: e}
    if len(given) == len(order) == 2 * len(case["ideas"]):
        e["more"] = view.next_need(case, given)
    if len(given) < len(order) or e.get("more"):
        append(e)
    else:
        append(e, {"case": case["id"], "at": int(view.now), "do": "end", **view.judge(case, given)[0]})
    return True


def rebuild(view, was, v, ask):
    if was["case"] != v["case"] or was["state"] not in ("named", "back"):
        return True
    i, case = was["idea"]["id"], next(c for c in view.cases if c["id"] == v["case"])
    rows = view.after(case, i, case["rebuilt"]["at"])[0] if was["state"] == "back" else view.explained(case, i)
    back = next((e["id"] for _, e in sorted(rows, key=lambda r: -r[0]) if e.get("fixed") is None), None)
    if not trace.rebuild({"block": i}, ask, view.now, back):
        return False
    append({"case": case["id"], "at": int(view.now), "do": "rebuild", "idea": i})
    return True


def paper(view, was, v, ask):
    if was["state"] not in ("candidate", "open") or was["paper"]:
        return True
    return bool(ask(view.request(was["idea"]["id"] if was["idea"] else view.shown()["ideas"][0])))


def go_on(view, was, v, ask):
    if was["case"] == v["case"] and was["next"]:
        append({"case": v["case"], "at": int(view.now), "do": "next"})
    return True


DO = {"start": start, "answer": answer, "rebuild": rebuild, "paper": paper, "next": go_on}
