"""The missing piece: which idea may be behind the slips, its test, and what is kept (REQ-437 to REQ-441). Invented slips on the real map."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DAY = 864e5
sys.path.insert(0, str(ROOT / "home"))
FRACTIONS = (("factoring quadratics", "factoring", 5, "A"), ("rational expressions", "rational-expressions", 4, "B"), ("radicals", "radicals", 3, "C"))   # factoring, exponents behind it, radicals beside it
WORKER = """
import json, sys
sys.path.insert(0, sys.argv[1])
import missing
kind, now = sys.argv[2], float(sys.argv[3])
missing.typeset = lambda page: page
sys.stdin.readline()   # all of them begin together
if kind == "append":
    for n in range(100):
        with missing.locked(missing.fcntl.LOCK_EX):
            missing.append({"case": sys.argv[4], "at": n, "do": "rebuild", "idea": "factoring"})
else:
    p = missing.act({"do": "start"}, None, now)
    while p["state"] == "testing":
        p = missing.act({"do": "answer", "case": p["case"], "n": p["question"]["n"], "pick": int(sys.argv[4])}, None, now)
    print(json.dumps(p))
"""


class Missing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        import missing
        self.m, self.s, self.now, self.asked = missing, missing.s, time.time() * 1000, []
        self.real = missing.typeset
        for x in (patch.object(self.s, "DATA", self.data), patch.object(missing, "typeset", lambda page: page)):
            x.start()
            self.addCleanup(x.stop)
        self.all = self.s.topics()
        find = self.s.matcher(self.all)   # the same map every time, and slow to read
        x = patch.object(self.s, "matcher", lambda all_: find)
        x.start()
        self.addCleanup(x.stop)
        self.log = []

    # ---------- what the tests are made of ----------
    def slip(self, topic, block, ago, problem, **more):
        """block: ... for one that nobody has looked at. ago: in days."""
        e = {"id": len(self.log) + 1, "time": datetime.fromtimestamp((self.now - ago * DAY) / 1000).astimezone().isoformat(), "topic": topic, "type": "algebra", "problem": problem, "where": "line 2", "detail": "d", "mode": "check", "sure": None, "fixed": None, **more}
        self.log.append(e if block is ... else {**e, "block": block})
        (self.data / "mistakes.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.log))

    def slips(self, *rows):
        self.log = []
        for r in rows:
            self.slip(*r)
        return self.page()

    def solved(self, skill, what, ago):
        with (self.data / "paper-checks.jsonl").open("a") as f:
            f.write(json.dumps({"at": self.now - ago * DAY, "skill": skill, "what": what, "ok": True, "first": False, "check": 1}) + "\n")

    def page(self):
        return self.m.page(self.now)

    def act(self, do, **more):
        return self.m.act({"do": do, **more}, lambda text: self.asked.append(text) or True, self.now)

    def lines(self):
        return [json.loads(x) for x in (self.data / "missing.jsonl").read_text().splitlines()]

    def about(self, p):
        """The idea and the question behind what the page asks. The page itself doesn't say."""
        return next((i, q) for i, t in self.all.items() for q in t["check"] if q["q"] == p["question"]["ask"])

    def answer(self, p, ok, unsure=False):
        q = self.about(p)[1]
        return self.act("answer", case=p["case"], n=p["question"]["n"], pick=q["answer"] if ok else len(q["choices"]) - 1 if unsure else (q["answer"] + 1) % (len(q["choices"]) - 1))

    def take(self, **marks):
        """Go through a test. marks: what each idea gets ("-" is "_"), 1 for right and 0 for missed, and 1 for the others."""
        p, seen = self.act("start"), {}
        while p["state"] == "testing":
            i = self.about(p)[0]
            seen[i] = seen.get(i, -1) + 1
            p = self.answer(p, marks.get(i.replace("-", "_"), "11")[seen[i]] == "1")
        self.tested = list(seen)
        return p

    def ids(self, ideas):
        return [i["id"] for i in ideas]

    # ---------- candidates ----------
    def test_candidates(self):
        self.assertEqual(self.page()["state"], "few")
        self.assertIsNone(self.m.first())
        self.assertEqual(self.slips(FRACTIONS[0])["state"], "few", "one slip is only a slip")
        self.assertEqual(self.slips(("limits", "limits", 3, "A"), ("logic", "logic", 2, "B"))["state"], "few", "nothing would explain both")
        self.assertEqual(self.slips(FRACTIONS[0], ("radicals", "radicals", 91, "C"))["state"], "few", "too old")
        p = self.slips(*FRACTIONS, ("logic", "logic", 1, "x < $3$"))
        self.assertEqual((p["state"], p["idea"]["id"], self.ids(p["others"])), ("candidate", "factoring", ["exponents", "logic"]))
        self.assertEqual((p["test"], p["asks"], p["most"], len(p["slips"]), p["paper"]), (True, 6, 8, 3, False))
        self.assertEqual(p["against"], ["It wouldn’t explain your slip in “x &lt; $3$”."])
        ways = {x["problem"]: [b["id"] for b in x["path"]] for x in p["slips"]}
        self.assertEqual(ways, {"A": [], "B": ["factoring"], "C": ["quadratics", "factoring"]})
        self.assertEqual(self.m.first(), {"title": "One idea may be behind 3 of your slips", "url": "/missing"})

    def test_same_topic_repeated(self):
        p = self.slips(*(("quadratics", "quadratics", n, f"P{n}") for n in (1, 2, 3)))
        self.assertEqual((p["idea"]["id"], self.ids(p["others"])), ("quadratics", ["factoring", "functions"]))

    def test_across_subjects(self):
        p = self.slips(("partial fractions", "factoring", 3, "A"), ("limits", "rational-expressions", 2, "B"))
        self.assertEqual(p["idea"]["id"], "factoring")
        self.assertEqual({x["in"] for x in p["slips"]}, {self.all["partial-fractions"]["title"], self.all["limits"]["title"]})
        self.assertEqual(p["others"][0]["subject"], "algebra")

    def test_careless_and_unplaced(self):
        p = self.slips(("radicals", None, 3, "A"), ("radicals", ..., 2, "B"), ("radicals", "radicals", 1, "C"), ("radicals", ..., 200, "D"), ("radicals", "no such topic", 1, "E"))
        self.assertEqual((p["state"], p["none"], p["unplaced"], p["of"]), ("few", 1, 2, 4))

    def test_same_problem_once(self):
        self.assertEqual(self.slips(("radicals", "radicals", 3, "1) $x^2$"), ("radicals", "radicals", 2, "$x^2$"))["state"], "few")
        p = self.slips(("radicals", "logic", 3, "A"), ("radicals", "radicals", 2, "A"), ("radicals", "radicals", 1, "B"))
        self.assertEqual((p["idea"]["id"], len(p["slips"]), p["against"]), ("radicals", 2, []), "its newest slip counts")

    def test_far_ancestor_does_not_win(self):
        p = self.slips(*FRACTIONS, ("exponents", "exponents", 2, "D"))
        self.assertEqual(p["idea"]["id"], "exponents", "numbers would explain all four, too")
        rows = [("t", b, 2, b) for b in ("chain-rule", "curve-shape", "derivative-rules")]
        self.assertEqual(self.slips(*rows)["idea"]["id"], "derivative-rules")

    def test_closed_by_right_answers(self):
        self.slips(*FRACTIONS)
        self.solved("factoring quadratics", "p1", 2)
        p = self.page()
        self.assertEqual((p["idea"]["id"], p["against"]), ("factoring", ["You had a problem about it right since the last of these slips."]))
        self.solved("factoring quadratics", "p1", 1)
        self.assertEqual(self.page()["idea"]["id"], "factoring", "the same problem again")
        self.solved("factoring quadratics", "p2", 1)
        p = self.page()
        self.assertNotIn("factoring", self.ids([p["idea"], *p["others"]]))

    # ---------- the test ----------
    def test_questions_separate(self):
        self.slips(*FRACTIONS)
        p, seen = self.act("start"), []
        self.assertEqual(self.lines()[0]["ideas"], ["factoring", "exponents", "radicals"])
        while p["state"] == "testing":
            self.assertEqual((p["asks"], p["question"]["most"], p["question"]["n"]), (6, 8, len(seen) + 1))
            seen.append(self.about(p)[0])
            p = self.answer(p, seen[-1] != "factoring")
        self.assertEqual(seen, ["factoring", "exponents", "radicals"] * 2 + ["linear-equations"] * 2, "the first of each, the second of each, and what is behind the missed one")
        self.assertEqual(len({a["ask"] for a in p["answers"]}), 8)

    def test_no_answer_leaks(self):
        """Until the end, two students with different answers see exactly the same up to the end of the first round, and nobody sees what is tested."""
        p = self.slips(*FRACTIONS)
        self.assertEqual(p["state"], "candidate")
        self.closed(p)
        shown, empty = [], {"idea": None, "others": [], "against": [], "slips": [], "why": [], "answers": [], "sure": None, "day": None, "right": 0, "paper": False, "test": False}
        for ok in (True, False):
            (self.data / "missing.jsonl").unlink(missing_ok=True)
            p, mine = self.act("start"), []
            while p["state"] == "testing":
                self.assertEqual({k: p[k] for k in empty}, empty)
                self.closed(p)
                self.assertEqual(set(p["question"]), {"n", "form", "most", "ask", "choices"})
                self.assertEqual(p["question"]["choices"][-1][1].replace("’", "'"), "I don't know yet")
                self.plain(p)
                mine.append(p)
                p = self.answer(p, ok)
            shown.append(mine[:6])
            self.assertEqual([a["ok"] for a in p["answers"]], [ok] * len(p["answers"]))
            self.assertTrue(all(a["because"] and a["right"] for a in p["answers"]))
        self.assertEqual(*shown)
        (self.data / "missing.jsonl").unlink()
        p = self.take(factoring="00")
        self.assertTrue(all(b["why"] for x in p["slips"] for b in x["path"]), "after the result the way has its reasons")

    def plain(self, p):
        """The question and every choice are there word for word, with nothing added to any of them."""
        q = self.about(p)[1]
        self.assertEqual(dict(p["question"]["choices"]), dict(enumerate(q["choices"])))
        self.assertEqual(p["question"]["form"], self.m.form_of({"q": q["q"], "choices": q["choices"]}), "and the mark of the question doesn't know the right one")

    def closed(self, p):
        """No reason of the map and no explanation of an answer is anywhere in a response."""
        whole = json.dumps(p, ensure_ascii=False)
        for t in self.all.values():
            for text in [*t["why"].values(), *(q["because"] for q in t["check"]), *(x for q in t["check"] for x in (q.get("wrong") or {}).values())]:
                self.assertNotIn(json.dumps(text, ensure_ascii=False)[1:-1], whole)

    def test_seen_questions(self):
        self.slips(*FRACTIONS)
        look = lambda i, ago: (self.data / "looks.json").write_text(json.dumps([{"topic": i, "what": self.s.name_of(self.all[i]["check"][1]), "ok": True, "unsure": False, "at": self.now - ago * DAY}]))
        look("exponents", 29)
        self.assertNotIn("exponents", self.ids(self.page()["others"]))
        look("exponents", 31)
        self.assertIn("exponents", self.ids(self.page()["others"]))
        look("factoring", 29)
        p = self.page()
        self.assertEqual((p["state"], p["test"], p["asks"], p["idea"]["id"]), ("candidate", False, 0, "factoring"))
        self.assertEqual(self.act("start"), p)
        self.assertFalse((self.data / "missing.jsonl").exists())
        p = self.act("paper")
        self.assertEqual((p["state"], p["paper"], self.asked), ("candidate", False, ["Test one idea: Expanding and factoring (Algebra)"]))
        for status, waits in (("waiting", True), ("working", True), ("sorry", False)):
            (self.data / "study-requests.json").write_text(json.dumps([{"id": 1, "topic": self.asked[0], "status": status}]))
            self.assertEqual(self.page()["paper"], waits)
        (self.data / "looks.json").unlink()
        self.take()
        self.now += DAY
        self.slip("factoring quadratics", "factoring", 0, "D")
        p = self.page()
        self.assertEqual((p["state"], p["test"]), ("candidate", False), "the answers of the last test were shown a day ago")
        self.now += 31 * DAY
        self.assertTrue(self.page()["test"])

    # ---------- what comes of it ----------
    def test_named(self):
        self.slips(*FRACTIONS)
        p = self.take(factoring="00", radicals="00")
        self.assertEqual((p["state"], p["idea"]["id"], p["sure"], p["others"], len(p["slips"])), ("named", "factoring", "clear", [], 3))
        self.assertEqual(p["why"], ["You missed both questions about it, and Exponents and Linear equations held.", "You missed Radicals too, and it rests on this."])
        self.assertIsNone(self.m.first())
        self.assertEqual(self.page(), p, "it stays")
        self.slip("factoring quadratics", "factoring", 0, "D")
        self.assertEqual(self.page()["state"], "named", "one more slip of the same idea says the same")

    def test_named_leaning(self):
        self.slips(*FRACTIONS[:2], ("logic", "logic", 1, "C"))
        p = self.take(factoring="00", logic="10")
        self.assertEqual((p["state"], p["sure"], self.ids(p["others"])), ("named", "leaning", ["logic"]))

    def test_named_against(self):
        """What rests on the missing idea held, and that speaks against it: it can't be sure."""
        self.slips(*FRACTIONS)
        p = self.take(factoring="00")
        self.assertEqual((p["state"], p["idea"]["id"], p["sure"], p["others"]), ("named", "factoring", "leaning", []))
        self.assertEqual(p["against"], ["You had both questions about Radicals right, and it rests on this."])

    def test_said_unknown(self):
        self.slips(*FRACTIONS)
        p = self.act("start")
        while p["state"] == "testing":
            p = self.answer(p, self.about(p)[0] != "factoring", unsure=True)
        self.assertTrue(p["why"][0].startswith("You said you don’t know it yet, and "))

    def test_deepest_missed(self):
        self.slips(*FRACTIONS)
        p = self.take(factoring="00", exponents="00")
        self.assertEqual((p["state"], p["idea"]["id"], self.tested[-1]), ("named", "exponents", "numbers"), "factoring rests on it, and what is behind it held")
        (self.data / "missing.jsonl").unlink()
        p = self.take(factoring="00", linear_equations="00")
        self.assertEqual((p["state"], p["idea"]["id"], len(p["slips"])), ("named", "linear-equations", 3), "found by the last two questions")
        self.assertIn("There may be something further back.", p["why"])

    def test_apart(self):
        self.slips(*FRACTIONS[:2], ("logic", "logic", 1, "C"))
        p = self.take(logic="00")
        self.assertEqual((p["state"], p["idea"], self.ids(p["others"])), ("apart", None, ["logic"]))

    def test_rejected(self):
        self.slips(*FRACTIONS)
        p = self.take()
        self.assertEqual((p["state"], p["idea"]["id"], len(p["answers"])), ("rejected", "factoring", 6))
        self.slip("logic", "logic", 0, "D")
        self.assertEqual(self.page()["state"], "rejected", "a slip that doesn't fit it")
        self.slip("logic", "factoring", 0, "E")
        self.assertEqual(self.page()["state"], "candidate")

    def test_all_missed_is_open(self):
        self.slips(*FRACTIONS)
        p = self.take(**{i.replace("-", "_"): "00" for i in self.all})
        self.assertEqual((p["state"], p["idea"], p["why"]), ("open", None, ["You missed all of them, so this can’t tell one idea from another."]))
        self.act("paper")
        self.assertEqual(self.asked, ["Test one idea: Expanding and factoring (Algebra)"])

    def test_split_is_open(self):
        self.slips(*FRACTIONS)
        p = self.take(factoring="00", exponents="01")
        self.assertEqual((p["state"], p["idea"]), ("open", None), "an idea behind the missed one is split")
        self.assertIn("Exponents", p["why"][0])
        (self.data / "missing.jsonl").unlink()
        self.assertEqual(self.take(factoring="10")["state"], "open")

    # ---------- the rebuild and after ----------
    def rebuilt(self):
        self.slips(*FRACTIONS)
        p = self.take(factoring="00")
        self.assertIsNone(self.act("rebuild", case="c1"))
        p = self.act("rebuild", case=p["case"])
        self.assertEqual((p["state"], p["right"], len(self.asked)), ("rebuilding", 0, 1))
        self.assertEqual(self.asked[0], "Rebuild one block: Expanding and factoring (Algebra). Then back to your problem (mistake 3)")
        self.assertEqual((self.act("rebuild", case=p["case"]), len(self.asked)), (p, 1), "a second click asks for nothing")
        self.now += 5 * DAY
        return p

    def test_repaired(self):
        self.rebuilt()
        self.solved("factoring quadratics", "p1", 3)
        self.solved("radicals", "p2", 2)
        p = self.page()
        self.assertEqual((p["state"], p["right"], p["day"]), ("repaired", 2, self.m.trace.day(self.now - 5 * DAY)))
        self.assertIsNone(self.m.first())

    def test_one_right_is_not_repaired(self):
        self.rebuilt()
        self.solved("radicals", "p0", 6)
        self.solved("radicals", "p1", 3)
        self.solved("radicals", "p1", 2)
        self.solved("logic", "p2", 2)
        self.assertEqual((self.page()["state"], self.page()["right"]), ("rebuilding", 1), "before it, the same one again, and something else")

    def test_came_back(self):
        self.rebuilt()
        self.solved("factoring quadratics", "p1", 3)
        self.solved("radicals", "p2", 2)
        self.slip("radicals", "radicals", 2, "D")
        self.assertEqual(self.page()["state"], "repaired", "a slip from something else")
        self.slip("limits", "factoring", 1, "E")
        p = self.page()
        self.assertEqual((p["state"], p["idea"]["id"], p["day"], [x["problem"] for x in p["slips"]]), ("back", "factoring", self.m.trace.day(self.now - DAY), ["E"]))
        with patch.object(self.m.time, "time", lambda: self.now / 1000):
            self.assertEqual(self.m.first(), {"title": "Expanding and factoring came back", "url": "/missing"})
        p = self.act("rebuild", case=p["case"])
        self.assertEqual((p["state"], len(self.asked)), ("rebuilding", 2))
        self.assertIn("mistake 5", self.asked[1])

    # ---------- what is kept ----------
    def test_resume(self):
        self.slips(*FRACTIONS)
        p = self.answer(self.act("start"), True)
        self.assertEqual(self.page(), p)
        self.assertEqual(self.act("start"), p, "a test that has begun goes on")
        self.now += 6 * DAY
        self.assertFalse(self.page()["test"])
        self.now += DAY
        self.assertEqual((self.page()["question"], self.page()["test"]), (p["question"], True), "it can go on or begin again")
        again = self.act("start")
        self.assertNotEqual(again["case"], p["case"])
        self.assertEqual(again["question"]["n"], 1)
        self.assertEqual(self.act("answer", case=p["case"], n=2, pick=0), again, "an old tab")
        changed = self.about(self.answer(again, True))
        with patch.object(self.s, "name_of", lambda q: "another"):
            p = self.page()
        self.assertTrue(changed)
        self.assertEqual((p["state"], p["idea"]), ("open", None))
        self.assertIn("has changed", p["why"][0])

    def test_same_answer_twice(self):
        self.slips(*FRACTIONS)
        p = self.act("start")
        after = self.answer(p, True)
        before = (self.data / "missing.jsonl").read_bytes()
        self.assertEqual(self.answer(p, False), after)
        good = {"do": "answer", "case": p["case"], "n": 2, "pick": 0}
        for bad in (None, [], {}, {"do": "x"}, {"do": ["start"]}, {"do": "answer"}, *({**good, **x} for x in ({"case": "c1"}, {"case": 1}, {"n": 3}, {"n": 0}, {"n": True}, {"n": "2"}, {"pick": -1}, {"pick": 9}, {"pick": True}, {"pick": None}))):
            self.assertIsNone(self.m.act(bad, None, self.now), bad)
        self.assertEqual((self.data / "missing.jsonl").read_bytes(), before)

    def workers(self, kind, *each):
        env = dict(os.environ, MATHLEET_DATA=str(self.data), PYTHONDONTWRITEBYTECODE="1")
        found = [subprocess.Popen([sys.executable, "-c", WORKER, str(ROOT / "home"), kind, str(self.now), x], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for x in each]
        for w in found:
            w.stdin.write("go\n")
            w.stdin.flush()
        out = [w.communicate(timeout=60)[0] for w in found]
        self.assertEqual([w.returncode for w in found], [0] * len(found))
        return out

    def test_two_writers(self):
        """Real processes at once."""
        self.workers("append", "a", "b", "c", "d")
        self.assertEqual(sorted((e["case"], e["at"]) for e in self.lines()), [(c, n) for c in "abcd" for n in range(100)])
        (self.data / "missing.jsonl").unlink()
        self.slips(*FRACTIONS)
        out = self.workers("test", "0", "1", "2", "0")
        self.assertEqual(len(set(out)), 1, "all of them end at the same page")
        done = [(e["do"], e.get("n")) for e in self.lines()]
        n = max(k for _, k in done if k)
        self.assertEqual(done, [("start", None), *(("answer", k) for k in range(1, n + 1)), ("end", None)])

    def test_damaged_line(self):
        self.slips(*FRACTIONS)
        p = self.act("start")
        for _ in range(3):
            p = self.answer(p, True)
        path = self.data / "missing.jsonl"
        rows = path.read_bytes().split(b"\n")
        rows[2] = b'{"v":1,"case\xff'
        rows[1:1] = [b"[]", b"7", b'{"v":1,"case":"c1","at":NaN,"do":"rebuild","idea":"x"}']
        path.write_bytes(b"\n".join(rows))
        p = self.page()
        self.assertEqual((p["state"], p["damaged"], p["question"]["n"]), ("testing", 4, 2), "only the lost answer is asked for again")
        p = self.answer(p, True)
        self.assertEqual(p["question"]["n"], 4)
        while p["state"] == "testing":
            p = self.answer(p, True)
        self.assertEqual((p["state"], p["damaged"], len(p["answers"])), ("rejected", 4, 6))
        self.assertTrue(path.read_bytes().startswith(b"\n".join(rows)), "nothing that was there is rewritten")

    def test_damaged_after_the_end(self):
        """The result stays what it was, although an answer behind it is lost."""
        for marks in ({"factoring": "10"}, {"factoring": "00"}, {}):
            for lost in range(1, 7):
                self.slips(*FRACTIONS)
                (self.data / "missing.jsonl").unlink(missing_ok=True)
                p, path = self.take(**marks), self.data / "missing.jsonl"
                rows = path.read_bytes().split(b"\n")
                rows[lost] = rows[lost][:-4]
                path.write_bytes(b"\n".join(rows))
                after = self.page()
                self.assertEqual([after[k] for k in ("state", "idea", "sure", "case", "damaged")], [*[p[k] for k in ("state", "idea", "sure", "case")], 1])

    def test_cut_off_last_line(self):
        self.slips(*FRACTIONS)
        p = self.answer(self.act("start"), True)
        path = self.data / "missing.jsonl"
        path.write_bytes(path.read_bytes()[:-9])
        cut = path.read_bytes()
        p = self.page()
        self.assertEqual((p["question"]["n"], p["damaged"]), (1, 1))
        p = self.answer(p, True)
        self.assertEqual((p["question"]["n"], p["damaged"]), (2, 1))
        self.assertTrue(path.read_bytes().startswith(cut + b"\n"))
        while p["state"] == "testing":
            p = self.answer(p, True)
        path.write_bytes(path.read_bytes().rstrip(b"\n").rpartition(b"\n")[0] + b"\n")
        self.assertEqual({**self.page(), "damaged": 0}, {**p, "damaged": 0}, "the end can be worked out again from the answers")

    def test_typeset(self):
        """A formula in the log that can't be read stays as it is, and the others are still typeset."""
        page = {"slips": [{"problem": "$\\frac{1$"}, {"problem": "$x^2$"}], "state": "candidate", "question": None, "answers": [{"right": "$y$"}]}
        out = self.real(page)
        self.assertEqual(out["slips"][0]["problem"], "$\\frac{1$")
        self.assertIn("katex", out["slips"][1]["problem"])
        self.assertIn("katex", out["answers"][0]["right"])
        self.assertIn("katex", self.real({**page, "slips": []})["answers"][0]["right"])

    def test_anything(self):
        self.anything(5, 1)

    def anything(self, runs, seed):
        """Random slips, answers, clicks, damage and days. Whatever happens, nothing leaks, and an idea is only named beside one that held."""
        r, ids, states = random.Random(seed), list(self.all), {}
        for run in range(runs):
            for f in self.data.iterdir():
                f.unlink()
            self.log, start = [], self.now
            area = r.choice(ids)
            near = [i for i in ids if self.all[i]["subject"] == self.all[area]["subject"]] + self.s.behind(area, self.all)[:6]
            for n in range(r.randint(2, 7)):
                self.slip(self.all[r.choice(near)]["title"], r.choice([*[r.choice(near)] * 6, None, ...]), r.uniform(0, 95), f"P{r.randint(1, 9)}")
            luck, weak = r.choice((0, .3, .5, .8, 1)), r.choice(near) if r.random() < .6 else None
            for step in range(r.randint(8, 24)):
                p = self.page()
                states[p["state"]] = states.get(p["state"], 0) + 1
                self.check(p)
                self.assertEqual(self.page(), p, "the same files, the same page")
                do = r.random()
                if do < .06:
                    self.now += r.uniform(0, 12) * DAY
                elif do < .12:
                    self.slip("x", r.choice([r.choice(near), p["idea"]["id"] if p["idea"] else r.choice(near)]), 0, f"Q{step}")
                elif do < .16 and (self.data / "missing.jsonl").exists():
                    path = self.data / "missing.jsonl"
                    raw = path.read_bytes()
                    path.write_bytes(raw[:-r.randint(1, 30)] if r.random() < .5 else raw.replace(b'"ok"', b'"o', 1))
                elif do < .18:
                    self.solved(self.all[r.choice(near)]["title"], f"p{step}", 0)
                elif do < .2:
                    (self.data / r.choice(("looks.json", "repairs.json"))).write_text(r.choice(("", "[{}]", "{", '{"factoring": 1000, "x', "null")))
                elif p["state"] == "testing":
                    i, q = self.about(p)
                    good = i != weak if weak and r.random() < .95 else r.random() < luck
                    after = self.act("answer", case=p["case"], n=p["question"]["n"], pick=q["answer"] if good else r.choice([k for k, _ in p["question"]["choices"] if k != q["answer"]]))
                    self.check(after)
                    self.assertEqual(self.page(), after)
                else:
                    after = self.act(r.choice(("start", "paper", "rebuild", *["next"] * 3 * bool(p["next"])) if p["case"] else ("start", "start", "paper")), case=p["case"])
                    self.check(after)
                    self.assertEqual(self.page(), after)
            self.now = start
        return states

    KEYS = {"next", "most", "state", "case", "unplaced", "none", "of", "damaged", "idea", "others", "against", "slips", "test", "asks", "paper", "question", "sure", "why", "day", "right", "answers"}

    def check(self, p):
        self.assertEqual(set(p), self.KEYS)
        json.dumps(p)
        if p["state"] == "testing":
            self.assertEqual([p[k] for k in ("idea", "others", "against", "slips", "paper", "sure", "why", "day", "right", "answers")], [None, [], [], [], False, None, [], None, 0, []])
            self.assertEqual(set(p["question"]), {"n", "form", "most", "ask", "choices"})
            self.assertLessEqual(p["question"]["n"], p["question"]["most"])
            self.assertLessEqual(p["question"]["most"], 8)
            self.assertEqual(p["most"], p["question"]["most"])
            i, q = self.about(p)
            self.plain(p)
            for word in (f'"{i}"', q["because"], "answer\":"):
                self.assertNotIn(word, json.dumps(p, ensure_ascii=False))
        else:
            self.assertIsNone(p["question"])
        if p["next"]:   # it waits behind a result, and doesn't say which idea it is unless that one was named before
            self.assertIn(p["state"], ("named", "apart", "rejected", "open"))
            self.assertRegex(p["next"], r"^Another idea may be behind \d of your slips$| came back$")
        if p["state"] in ("few", "candidate", "testing"):
            self.closed(p)
            self.assertEqual(p["answers"], [])
        if p["state"] == "candidate":
            self.assertGreaterEqual(len(p["slips"]), 2)
            self.assertEqual(p["test"], p["asks"] > 0)
        if p["state"] in ("named", "rebuilding", "repaired", "back") and not p["damaged"]:   # a lost line takes its answer from the list, not from the result
            by = {}
            for a in p["answers"]:
                by.setdefault(a["idea"]["id"], []).append(a["ok"])
            self.assertEqual(by.pop(p["idea"]["id"]), [False, False])
            self.assertIn([True, True], by.values())
            self.assertIn(p["sure"], ("clear", "leaning"))


if __name__ == "__main__":
    unittest.main()
