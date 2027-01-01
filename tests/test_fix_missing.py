"""What the review of the missing piece found (REQ-437 to REQ-441), one test for each. Invented slips on the real map."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "home"), str(ROOT / "tests")]
import test_missing  # noqa: E402
from test_missing import DAY, FRACTIONS  # noqa: E402

AT_ONCE = """
import sys, threading
sys.path.insert(0, sys.argv[1])
import subjects as s, trace_slips as t
kind, n = sys.argv[2], int(sys.argv[3])
all_ = s.topics()
ids = [i for i in all_ if all_[i]["needs"] and all_[all_[i]["needs"][0]]["check"]]
s.topics, s.look, s.typeset = (lambda: all_), (lambda *a, **k: None), (lambda x: x)
sys.stdin.readline()
for k in range(25):
    i = ids[4 * k + n]
    if kind == "looks":
        assert s.answer({"goal": i, "asked": [{"id": all_[i]["needs"][0], "q": 0, "pick": 0}]}, now=1000 * (n + 1) + k)
    else:
        assert t.rebuild({"block": i}, lambda text: True, now=1000 * (n + 1) + k, back=0)
"""


class FixMissing(unittest.TestCase):
    for name in ("setUp", "slip", "slips", "solved", "page", "act", "lines", "about", "answer", "take", "ids", "rebuilt"):
        locals()[name] = getattr(test_missing.Missing, name)
    del name

    def log_cli(self, *args):
        env = {**os.environ, "MATHLEET_DATA": str(self.data)}
        env.pop("MATHLEET_LOG", None)
        r = subprocess.run([sys.executable, "log/mistakes.py", *args], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def wrong(self, skill, what, ago):
        with (self.data / "paper-checks.jsonl").open("a") as f:
            f.write(json.dumps({"at": self.now - ago * DAY, "skill": skill, "what": what, "ok": False, "first": False, "check": 1}) + "\n")

    def write(self, name, text):
        (self.data / name).write_bytes(text if isinstance(text, bytes) else text.encode())

    # ---------- 1: the choices were changed ----------
    def swapped(self, i, k=0):
        """The same question with its first two choices in the other order, and the right one still right."""
        all_ = copy.deepcopy(self.all)
        q = all_[i]["check"][k]
        q["choices"][:2] = q["choices"][1::-1]
        q["answer"] = {0: 1, 1: 0}.get(q["answer"], q["answer"])
        return all_

    def test_changed_choices(self):
        for old in (False, True):
            for right in (True, False):
                self.slips(*FRACTIONS)
                (self.data / "missing.jsonl").unlink(missing_ok=True)
                p = self.act("start")
                i = self.about(p)[0]
                p = self.answer(p, right)
                if old:   # a file of the version before this one
                    if not right:
                        continue
                    self.write("missing.jsonl", "".join(json.dumps({k: v for k, v in e.items() if k != "form"}) + "\n" for e in self.lines()))
                    self.assertEqual(self.page(), p, "it still loads")
                with patch.object(self.s, "topics", lambda: self.swapped(i)):
                    p = self.page()
                self.assertEqual((p["state"], p["answers"]), ("open", []))
                self.assertIn("has changed", p["why"][0])

    def test_changed_while_looking(self):
        """They see one order and it changes before they click: the click is not taken, and they see the question as it is now."""
        self.slips(*FRACTIONS)
        p = self.act("start")
        q = p["question"]
        with patch.object(self.s, "topics", lambda: self.swapped(self.about(p)[0])):
            now = self.act("answer", case=p["case"], n=1, pick=0, form=q["form"])
            self.assertEqual((now["question"]["n"], len(self.lines())), (1, 1))
            self.assertNotEqual(now["question"]["choices"], q["choices"])
            self.assertEqual(self.act("answer", case=p["case"], n=1, pick=0, form=now["question"]["form"])["question"]["n"], 2)

    # ---------- 2 and 3: looks.json and repairs.json ----------
    def test_two_processes(self):
        for kind in ("looks", "repairs"):
            found = [subprocess.Popen([sys.executable, "-c", AT_ONCE, str(ROOT / "home"), kind, str(n)], env={**os.environ, "MATHLEET_DATA": str(self.data)}, stdin=subprocess.PIPE, text=True) for n in range(4)]
            for w in found:
                w.stdin.write("go\n")
                w.stdin.flush()
            for w in found:
                w.communicate(timeout=90)
            self.assertEqual([w.returncode for w in found], [0] * 4)
            value = json.loads((self.data / f"{kind}.json").read_text())
            self.assertEqual(sorted(a["at"] for a in value) if kind == "looks" else sorted(value.values()), [1000 * (n + 1) + k for n in range(4) for k in range(25)])

    def look(self):
        need = self.all["factoring"]["needs"][0]
        return self.s.answer({"goal": "factoring", "asked": [{"id": need, "q": 0, "pick": 0}]}, self.now)

    def test_damaged_looks(self):
        good = {"topic": "logic", "what": "abc", "ok": True, "unsure": False, "at": self.now - DAY}
        whole = json.dumps([good, {**good, "what": "def"}])
        self.slips(*FRACTIONS)
        for n, (text, left) in enumerate(((whole[:-9], 1), (json.dumps([{}, 7, good, {**good, "at": "x"}, {**good, "at": 1e300}, {**good, "topic": ["logic"]}]), 1), ('{"a": 1}', 0), ("", 0), (whole.encode().replace(b"def", b"d\xff"), 2), ("null", 0)), 1):
            self.write("looks.json", text)
            before = (self.data / "looks.json").read_bytes()
            self.assertEqual(len(self.s.quick_looks()[0]), left, text)
            self.assertEqual(self.page()["state"], "candidate")
            self.s.standing(self.all)
            self.assertEqual((self.data / "looks.json").read_bytes(), before, "only reading changes nothing")
            self.assertTrue(self.look())
            self.assertTrue(self.look())
            self.assertEqual(len(json.loads((self.data / "looks.json").read_text())), left + 2)
            kept = list(self.data.glob("looks.json.damaged*"))
            self.assertEqual((len(kept), before in [x.read_bytes() for x in kept]), (n, True), "once, and byte for byte")

    def test_damaged_repairs(self):
        self.slips(*FRACTIONS)
        for n, (text, left) in enumerate((('{"factoring":1000,"logic":', {"factoring"}), ('{"factoring":1000,"logic":20', {"factoring"}), ('{"factoring": 1000, "logic": "x", "sets": null, "radicals": 1e300}', {"factoring"}), ("[1]", set()), ("null", set())), 1):
            self.write("repairs.json", text)
            self.assertEqual(set(self.m.trace.repairs()), left)
            self.page()
            self.m.trace.page(self.now)
            self.assertTrue(self.m.trace.rebuild({"block": "numbers"}, lambda text: True, 2000, back=0))
            self.assertEqual(set(json.loads((self.data / "repairs.json").read_text())), left | {"numbers"})
            kept = list(self.data.glob("repairs.json.damaged*"))
            self.assertEqual((len(kept), text in [x.read_text() for x in kept]), (n, True))
        self.assertTrue(self.m.trace.rebuild({"block": "logic"}, lambda text: True, 3000, back=0))
        self.assertEqual(len(list(self.data.glob("repairs.json.damaged*"))), n, "a sound file needs no copy")

    # ---------- 5: a name of two subjects ----------
    def test_substitution(self):
        self.slips(("systems of equations", "systems", 4, "A"), ("systems of equations", "systems", 3, "B"))
        self.assertEqual(self.page()["idea"]["id"], "systems")
        for n in (1, 2):
            self.solved("substitution", f"integral{n}", n)
        about = self.s.belongs(self.all)
        self.assertEqual((about("Substitution"), about("Substitution", lesson=True)), ([("systems", False)], [("systems", True)]))
        self.assertEqual(self.page()["idea"]["id"], "systems", "two integrals say nothing about systems")
        self.assertEqual(self.s.standing(self.all, self.now)["systems"]["state"], "look", "nor on the page of the subject")
        self.solved("elimination", "e1", 2)
        self.solved("elimination", "e2", 1)
        self.assertNotIn("systems", [(self.page()["idea"] or {}).get("id")])

    # ---------- 6: the follow-up round ----------
    def test_follow_up_is_not_closed(self):
        self.slips(*FRACTIONS)
        for n in (1, 2):
            self.solved("linear equations", f"L{n}", n)
        p = self.take(factoring="00", linear_equations="00")
        self.assertNotIn("linear-equations", self.tested)
        self.assertNotEqual((p["idea"] or {}).get("id"), "linear-equations")

    def test_right_since_is_said(self):
        """Solved while the test was open: it can still be named, but less sure, and the page says so."""
        for solved in (0, 1, 2):
            self.slips(*FRACTIONS)
            for name in ("missing.jsonl", "paper-checks.jsonl"):
                (self.data / name).unlink(missing_ok=True)
            self.act("start")
            for n in range(solved):
                self.solved("factoring quadratics", f"p{n}", 1)
            p = self.take(factoring="00", radicals="00")
            self.assertEqual((p["state"], p["idea"]["id"], p["sure"]), ("named", "factoring", "leaning" if solved else "clear"))
            self.assertEqual(p["against"], [[], ["You had a problem about it right since the last of these slips."], ["You had 2 different problems about it right since the last of these slips."]][solved])

    # ---------- 7 and 13: the log ----------
    def add(self, problem):
        return self.log_cli("add", "--topic", "limits", "--type", "algebra", "--problem", problem, "--where", "w", "--detail", "d")

    def test_number_is_not_used_again(self):
        self.assertEqual([self.add(x) for x in "ABC"], ["logged 1", "logged 2", "logged 3"])
        self.log_cli("remove", "3")
        self.assertEqual(self.add("D"), "logged 4")
        for n in ("4", "1", "2"):
            self.log_cli("remove", n)
        self.assertEqual(self.add("E"), "logged 5", "also when the log is empty")

    def test_one_idea_of_a_readable_line(self):
        good = {"id": 9, "time": "2026-12-30T10:00:00+01:00", "topic": "limits", "type": "algebra", "problem": "p", "where": "w", "detail": "d", "fixed": None}
        less = lambda *names: {k: v for k, v in good.items() if k not in names}
        rows = [good, less("topic", "time"), less("time"), less("topic"), less("problem"), less("where", "detail"), less("fixed"), less("type"), {**good, "topic": 3}, {**good, "block": 7}, {**good, "block": None}, {**good, "problem": None}, {**good, "time": 5}, {**good, "id": True}, {**good, "time": "0001-01-01T00:00:00"}]
        for n, e in enumerate(rows):
            raw = b"  " + json.dumps(e).encode()   # two spaces: a line that is written again loses them
            self.write("mistakes.jsonl", raw + b"\n")
            readable = bool(self.s.logged())
            self.assertEqual(bool(self.log_cli("list")), readable, e)
            self.log_cli("summary")
            self.log_cli("summary", "--days", "9999")
            self.log_cli("open")
            self.add("new")
            self.assertEqual((self.data / "mistakes.jsonl").read_bytes().startswith(raw + b"\n"), not readable, e)

    # ---------- 8 and 9: what a later test must not hide ----------
    def test_untested_slips_stay(self):
        """Five, three and two: the two in geometry are behind none of the ideas that were tested."""
        rows = [*(("factoring quadratics", "factoring", 9, f"F{n}") for n in range(5)), *(("logic", "logic", 8, f"L{n}") for n in range(3)), ("circles", "circles", 7, "C1"), ("circles", "circles", 7, "C2")]
        self.slips(*rows)
        p = self.take()
        self.assertEqual((p["state"], len(p["answers"]), p["next"]), ("rejected", 6, "Another idea may be behind 2 of your slips"), "the result comes first")
        self.assertNotIn("circles", self.tested)
        with patch.object(self.m.time, "time", lambda: self.now / 1000):
            self.assertEqual(self.m.first(), {"title": p["next"], "url": "/missing"})
        self.assertIsNone(self.m.act({"do": "next"}, None, self.now))
        p = self.act("next", case=p["case"])
        self.assertEqual((p["state"], p["idea"]["id"], [x["problem"] for x in p["slips"]], p["next"]), ("candidate", "circles", ["C1", "C2"], None))
        self.assertEqual(self.page(), p)
        p = self.take()
        self.assertEqual((p["state"], p["idea"]["id"]), ("rejected", "circles"))

    def test_nothing_waits(self):
        self.slips(*FRACTIONS)
        p = self.take()
        self.assertEqual((p["state"], p["next"]), ("rejected", None))
        before = self.lines()
        self.assertEqual(self.act("next", case=p["case"]), p)
        self.assertEqual(self.lines(), before)

    def circles(self):
        """Factoring is rebuilt, and then another idea is tested."""
        first = self.rebuilt()
        self.slip("circles", "circles", 3, "C1")
        self.slip("circles", "circles", 2, "C2")
        self.assertEqual(self.page()["idea"]["id"], "circles")
        return first["case"]

    def test_came_back_after_another_test(self):
        case = self.circles()
        p = self.take()
        self.assertEqual((p["state"], p["idea"]["id"]), ("rejected", "circles"))
        self.now += DAY
        self.slip("limits", "factoring", 0, "E")
        p = self.page()
        self.assertEqual((p["state"], p["idea"]["id"], p["case"], [x["problem"] for x in p["slips"]]), ("back", "factoring", case, ["E"]))
        with patch.object(self.m.time, "time", lambda: self.now / 1000):
            self.assertEqual(self.m.first()["title"], "Expanding and factoring came back")
        self.now += DAY
        p = self.act("rebuild", case=case)
        self.assertEqual((p["state"], p["idea"]["id"], len(self.asked)), ("rebuilding", "factoring", 2))
        self.assertIn(f"mistake {len(self.log)}", self.asked[1])

    def test_came_back_during_a_test(self):
        self.circles()
        self.act("start")
        self.slip("limits", "factoring", 1, "E")
        p = self.take()
        self.assertEqual((p["state"], p["idea"]["id"], p["next"]), ("rejected", "circles", "Expanding and factoring came back"), "the answers of the test come first")
        self.assertEqual(self.act("next", case=p["case"])["state"], "back")

    def test_came_back_beside_a_named_idea(self):
        """A result that asks for something is not pushed away either."""
        self.circles()
        p = self.take(circles="00")
        self.assertEqual((p["state"], p["idea"]["id"]), ("named", "circles"))
        self.now += DAY
        self.slip("limits", "factoring", 0, "E")
        p = self.page()
        self.assertEqual((p["state"], p["next"]), ("named", "Expanding and factoring came back"))

    # ---------- 10 and 11 ----------
    def test_same_day_other_problem(self):
        slips = lambda: len(self.s.evidence(self.all)["limits"]["slips"])
        self.slip("limits", "limits", 1, "Find $\\lim_{x\\to 2} x^2$.", fixed="2026-12-30T10:00:00+01:00")
        self.wrong("limits", "Otherproblem", 1)
        self.assertEqual(slips(), 1, "only the logged one is corrected")
        self.wrong("limits", self.s.xp.same("$\\lim_{x\\to 2} x^2$"), 1)
        self.assertEqual(slips(), 1, "the check and the log are about one problem")

    def test_patterns(self):
        found = lambda *rows: (self.slips(*rows), [p["id"] for p in self.m.trace.patterns(self.all, self.now)])[1]
        self.assertEqual(found(("partial fractions", "factoring", 3, "1) $x^2$"), ("partial fractions", "factoring", 2, "$x^2$")), [], "one problem")
        self.assertEqual(found(("fishing", "factoring", 3, "A"), ("factoring quadratics", "factoring", 2, "B")), [], "nobody knows where fishing is")
        self.assertEqual(found(("fishing", "factoring", 3, "A"), ("fishing", "factoring", 2, "B")), [])
        self.assertEqual(found(("fishing", "factoring", 3, "A"), ("limits", "factoring", 2, "B")), ["factoring"])

    # ---------- 14 ----------
    def test_apart_draws_its_own_slips(self):
        self.slips(*FRACTIONS[:2], ("logic", "logic", 1, "C"))
        p = self.take(logic="00")
        self.assertEqual((p["state"], self.ids(p["others"])), ("apart", ["logic"]))
        self.assertEqual([(x["problem"], [b["id"] for b in x["path"]]) for x in p["slips"]], [("C", ["logic"])])
        (self.data / "missing.jsonl").unlink()
        self.slips(*FRACTIONS[:2], ("limits", "logic", 1, "C"))
        p = self.take(logic="00")
        self.assertEqual([x["path"][-1]["id"] for x in p["slips"]], ["logic"])


if __name__ == "__main__":
    unittest.main()
