"""Help with getting started: what may be asked, when, and what is counted."""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_which

ROOT = Path(__file__).resolve().parents[1]
CUBIC = r"\text{A cubic has leading coefficient } 1 \text{ and } P(1)=1, P(2)=2, P(3)=3"


class Stuck(unittest.TestCase):
    setUp, got, live = (getattr(test_which.Which, k) for k in ("setUp", "got", "live"))

    def tap(self, *args, ok=True, **kwargs):
        if ok and args[0] in ("stuck", "first"):
            topic = "I'm stuck" if args[0] == "stuck" else "Show a first move"
            request = subprocess.check_output([sys.executable, "plan/ask.py", "help", topic], cwd=ROOT, env=self.env, text=True)
            args += ("--request", request.strip())
        return test_which.Which.tap(self, *args, ok=ok, **kwargs)

    def rows(self):
        return json.loads((self.data / "stuck.json").read_text())

    def test_blank_page(self):
        """A tap on a problem with nothing under it can only be a question about how to start."""
        self.got()
        self.tap("read", rows=CUBIC)
        self.assertIn("tap.py stuck", self.tap("done", "x", "--skill", "s", "--say", "x", ok=False))
        self.tap("stuck", "What do you need to know about this cubic?", "--when", "started", ok=False)
        self.tap("stuck", "What do $P(1)$, $P(2)$ and $P(3)$ have in common?", "--when", "blank")
        live = self.live()
        self.assertEqual((live["stage"], live["status"], live["stuck"]["n"]), ("done", "stuck", 1))
        self.assertIn("katex", live["html"]["stuck"]["text"])
        self.assertIn("in common", (self.data / "speech").read_text())
        self.tap("stuck", "Is there a simpler function that does the same at $1$, $2$ and $3$?", "--when", "blank")
        self.tap("stuck", "What would the difference of the two be at $1$?", "--when", "blank")
        self.assertIn("first move", self.tap("stuck", "And at $2$?", "--when", "blank", ok=False))
        self.tap("first", "Look at $P(x)-x$.")
        self.assertIn("katex", self.live()["html"]["stuck"]["first"])
        self.assertEqual([(r["when"], r["questions"], r["first"], r["next"]) for r in self.rows()], [("blank", 3, True, None)])
        # the next tap has a new line that holds
        self.got(n=2)
        self.assertNotIn("stuck", self.live())
        self.tap("read", rows=CUBIC + "\nQ(x)=P(x)-x")
        self.tap("judge", "1 holds")
        self.tap("done", "x", "--skill", "s", "--say", "Good so far.", "--unfinished")
        self.assertEqual(self.rows()[0]["next"], "moved")

    def test_what_may_be_asked(self):
        self.got()
        self.tap("read", rows="2x+3=11\n2x=8")
        self.assertIn("judge the lines", self.tap("stuck", "What is left next to x?", "--when", "started", ok=False))
        self.tap("judge", "1 recheck")
        self.assertIn("usual feedback", self.tap("stuck", "What is left next to x?", "--when", "started", ok=False))
        self.tap("judge", "1 holds")
        self.assertIn("isn't on the page", self.tap("stuck", "Why is 4 the answer?", "--when", "started", ok=False))
        self.tap("stuck", "Divide it.", "--when", "started", ok=False)
        self.tap("stuck", "Suppose it said $x = 2$. What would you do?", "--when", "started")
        self.tap("first", "Divide both sides by $2$.")
        self.got(n=2)
        self.tap("first", "x", ok=False)

    def test_same_page_again(self):
        """The result stays, nothing new counts as nothing new, and a slide counts as nothing at all."""
        self.got()
        self.tap("read", rows="2x+3=11\n2x=8")
        self.tap("judge", "1 holds")
        self.tap("done", "x", "--skill", "s", "--say", "Good so far.", "--unfinished")
        self.tap("stuck", "What is still next to x?", "--when", "started")
        self.assertEqual((self.live()["status"], self.live()["page"]), ("open", "data/lessons/x.html"))
        for n, aim, now in ((2, "marks the piece", None), (3, "", "same")):
            self.got(aim, n)
            self.tap("read", "--keep", "1", rows="2x+3=11")
            self.tap("judge", "1 holds")
            self.tap("done", "x", "--skill", "s", "--say", "Good so far.", "--unfinished")
            self.assertEqual(self.rows()[0]["next"], now)

    def test_look_back(self):
        """One quiet question on the check page, and only when everything holds."""
        for state, ok in (("1 recheck", False), ("1 holds", True)):
            self.got()
            self.tap("read", rows="2x=8\nx=4")
            self.tap("judge", state)
            self.tap("done", "x", "--skill", "s", "--say", "x = 4.", "--extra", rows=json.dumps({"look": "What if it were $3x=8$?"}), ok=ok)
        self.assertIn("One more look", (self.data / "lessons/x.html").read_text())
        self.assertNotIn("What if it were", (self.data / "speech").read_text())

    def test_counts(self):
        now = time.time()
        row = lambda **k: {"at": now - 100, "what": "x", "when": "blank", "questions": 1, "first": False, "held": [], "next": None, "nextAt": None, **k}
        (self.data / "stuck.json").write_text(json.dumps([row(), row(next="moved"), row(next="moved", first=True), row(next="unclear"), row(at=now - 2 * 86400), row(at=now - 9 * 86400)]))
        out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'home'); import stuck, json; print(json.dumps(stuck.counts()))"], cwd=ROOT, env=self.env, capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), {"times": 5, "moved": 1, "movedAfterFirst": 1, "same": 0, "unclear": 1, "noTap": 1, "waiting": 1})

    def test_queue(self):
        """The buttons go before a topic, reach the right skill, never show in the menu, and are over with the next tap."""
        code = "import sys; sys.path.insert(0, 'plan'); import ask; "
        run = lambda c: subprocess.run([sys.executable, "-c", code + c], cwd=ROOT, env=self.env, capture_output=True, text=True, check=True).stdout.strip()
        self.got()
        self.tap("read", rows="x=1")
        import fcntl
        with (self.data / "study-listening").open("a") as waiter:
            fcntl.flock(waiter, fcntl.LOCK_EX)
            run(f"ask.add('Vectors'); ask.queue_help(\"I'm stuck\", {self.live()['at']})")
        self.assertEqual(run("print([r['topic'] for r in ask.status()['requests']])"), "['Vectors']")
        out = subprocess.run([sys.executable, "plan/ask.py", "wait"], cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=10).stdout
        self.assertIn("skills/stuck/SKILL.md", out)
        self.got()
        self.assertEqual(run("print([r['status'] for r in ask.status(None, True)['requests']])"), "['over', 'waiting']")

    def test_lesson_part(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        good = {"problem": "A cubic has leading coefficient $1$. $P(1)=1$, $P(2)=2$, $P(3)=3$. Find $P(4)$.", "level": "contest",
                "think": {k: [f"What happens to this cubic at ${n}$?", "It is zero."] for n, k in enumerate(section.THINK, 1)}}
        section.check_think(good, "paper 1")
        slogan = {k: ["What do you know so far?", "Everything."] for k in section.THINK}
        for bad in ({**good, "level": "easy"}, {**good, "think": slogan}, {**good, "think": {"plan": ["Why $1$?", "So."]}},
                    {**good, "think": {**good["think"], "look": ["Why $1$?", "word " * 40]}}, {**good, "think": {**good["think"], "look": ["Look at $1$.", "So."]}}):
            with self.assertRaises(SystemExit):
                section.check_think(bad, "paper 1")
