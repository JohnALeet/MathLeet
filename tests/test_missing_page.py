"""The page for the missing piece, and what the server does with it (REQ-437 to REQ-441). make test runs these too: tests/test.py takes them in.
The engine is a stand-in here, with invented slips: tests/test_missing.py is about the real one."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "home" / "missing.html"
# It gives the pages of stand-in.json one after the other, and writes down what it was asked.
STAND_IN = r"""
import json, os, runpy, sys, types
from pathlib import Path
data = Path(os.environ["MATHLEET_DATA"])
pages = lambda: json.loads((data / "stand-in.json").read_text())
def act(value, ask):
    if not isinstance(value, dict) or value.get("do") not in ("start", "answer", "rebuild", "paper"):
        return None
    now = pages()
    if value["do"] == "answer" and value.get("n") != (now[0]["question"] or {}).get("n"):
        return now[0]
    if value["do"] in ("rebuild", "paper"):
        ask("Test one idea: an invented one")
    with open(data / "asked.jsonl", "a") as f:
        f.write(json.dumps(value) + "\n")
    (data / "stand-in.json").write_text(json.dumps(now[1:] or now))
    return pages()[0]
def first():
    p = pages()[0]
    return {"title": "One idea may be behind 3 of your slips", "url": "/missing"} if p["state"] == "candidate" else None
sys.modules["missing"] = types.SimpleNamespace(page=lambda now=None: pages()[0], first=first, act=act)
sys.argv = ["app/server.py", *sys.argv[1:]]
sys.path.insert(0, "app")
runpy.run_path("app/server.py", run_name="__main__")
"""
EMPTY = {"state": "few", "case": None, "unplaced": 0, "none": 0, "of": 0, "damaged": 0, "idea": None, "others": [], "against": [], "slips": [], "test": False, "asks": 0, "question": None, "sure": None, "why": [], "day": None, "right": 0, "answers": [], "paper": False}


def idea(id_, title, in_="Algebra", subject="algebra"):
    return {"id": id_, "title": title, "in": in_, "subject": subject}


def step(id_, title, why):
    return {"id": id_, "subject": "algebra", "title": title, "why": why}


FACTORING, EXPONENTS = idea("factoring", "Expanding and factoring"), idea("exponents", "Exponents")
SLIPS = [
    {"problem": "Split 2/(x²−1)", "where": "line 2", "day": "December 28", "in": "Partial fractions", "path": [step("rational-expressions", "Rational expressions", "It is adding fractions read backward."), step("factoring", "Expanding and factoring", "Only a factor cancels.")]},
    {"problem": "Simplify (x²−9)/(x−3)", "where": "line 1", "day": "December 21", "in": "Rational expressions", "path": [step("factoring", "Expanding and factoring", "Only a factor cancels.")]},
    {"problem": "Factor x²−5x+6", "where": "line 1", "day": "December 19", "in": "Expanding and factoring", "path": []},
]
CANDIDATE = {**EMPTY, "state": "candidate", "idea": FACTORING, "others": [EXPONENTS], "slips": SLIPS, "test": True, "asks": 6, "most": 8}


def question(n):
    return {**EMPTY, "state": "testing", "case": "c1", "question": {"n": n, "most": 8, "ask": f"Question {n}", "choices": [[2, "a"], [0, "b"], [1, "I don't know yet"]]}}


class MissingPage(unittest.TestCase):
    def serve(self, *pages):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        (self.data / "stand-in.json").write_text(json.dumps(pages))
        s = subprocess.Popen([sys.executable, "-c", STAND_IN], cwd=ROOT, env={**os.environ, "MATHLEET_DATA": folder.name})
        self.addCleanup(s.wait)
        self.addCleanup(s.terminate)
        for _ in range(100):
            time.sleep(0.1)
            if (self.data / "server-url").exists():
                break
        url = (self.data / "server-url").read_text()

        def ask(path, value=None, header=True):
            body = None if value is None else value if isinstance(value, bytes) else json.dumps(value).encode()
            try:
                with urllib.request.urlopen(urllib.request.Request(url + path, body, {"X-MathLeet": "1"} if header else {}), timeout=20) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, e.read()
        return ask

    def asked(self):
        file = self.data / "asked.jsonl"
        return [json.loads(x) for x in file.read_text().splitlines()] if file.exists() else []

    def test_routes(self):
        ask = self.serve(CANDIDATE, question(1), question(2), {**EMPTY, "state": "rejected", "idea": FACTORING})
        code, page = ask("/missing")
        self.assertEqual(code, 200)
        self.assertIn(b"--pen:", page)
        self.assertNotRegex(page, rb"/\*(THEME|KATEX)\*/|<!--(MARK|NAV)|__NONCE__")
        self.assertEqual(json.loads(ask("/missing.json")[1]), CANDIDATE)
        self.assertEqual(ask("/missing", {"do": "start"}, header=False)[0], 403, "another website can't answer")
        for bad in (b"{", {"do": "fish"}, [], 7):
            self.assertEqual(ask("/missing", bad)[0], 400, bad)
        self.assertEqual(self.asked(), [])
        self.assertEqual(json.loads(ask("/missing", {"do": "start"})[1])["question"]["n"], 1)
        answer = {"do": "answer", "case": "c1", "n": 1, "pick": 2}
        self.assertEqual([json.loads(ask("/missing", answer)[1])["question"]["n"] for _ in range(2)], [2, 2])
        self.assertEqual(self.asked(), [{"do": "start"}, answer])
        self.assertIn("/missing", [x["url"] for x in json.loads(ask("/find.json")[1])])

    def test_links(self):
        ask = self.serve(CANDIDATE, EMPTY)
        first = {"title": "One idea may be behind 3 of your slips", "url": "/missing"}
        self.assertEqual(json.loads(ask("/subjects.json")[1])["missing"], first)
        self.assertEqual(json.loads(ask("/state")[1])["trace"], first)
        ask("/missing", {"do": "start"})
        self.assertIsNone(json.loads(ask("/subjects.json")[1])["missing"])
        self.assertIsNone(json.loads(ask("/state")[1])["trace"], "then the menu shows what it showed before")
        self.assertIn('href="/missing"', (ROOT / "home/subjects.html").read_text(encoding="utf-8"))

    def test_damaged_requests(self):
        """The coach's list can't be read: say so, and leave it alone."""
        ask = self.serve(CANDIDATE)
        (self.data / "study-requests.json").write_text("{cut off")
        code, why = ask("/missing", {"do": "paper"})
        self.assertEqual(code, 503)
        self.assertIn(b"can't be read", why)
        self.assertEqual((self.data / "study-requests.json").read_text(), "{cut off")

    def test_wording(self):
        page = PAGE.read_text(encoding="utf-8")
        for text in ("Not enough to tell yet.", "It takes slips in two different problems that your coach has looked at.", "You’ll see what was right at the end, so that one answer doesn’t give away the next.", "The answers point one way. A few questions can still be wrong.",
                     "No single idea explains these.", "These slips may be separate, or haste.", "Ask your coach for two problems on paper", "Your coach has been asked for two problems. They’ll appear in your coach’s window.", "Nothing has shown yet whether it holds.", "Try it another way this time.", "Nothing yet, but nothing has been tested."):
            self.assertIn(text, page)
        self.assertNotRegex(page, r"because of the rebuild|\d ?%[^);]*(sure|likely)")
        test = page[page.index("function question("):page.index("async function send(")]
        self.assertNotRegex(test, r"idea|because|\.right|\.ok\b", "nothing during the test says what it asks about or what was right")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_lines(self):
        """The picture: a shared station is drawn once, below everything that leads to it, and every line ends where its slip does."""
        code = re.search(r"function tracks\(.*?\n}\n", PAGE.read_text(encoding="utf-8"), re.S)[0]
        beside = {"problem": "P", "in": "Limits", "path": [step("functions", "Functions", "w")]}
        cases = json.dumps([[SLIPS, FACTORING], [SLIPS[::-1], FACTORING], [[*SLIPS, beside], None], [[*SLIPS, beside], FACTORING], [[], FACTORING], [SLIPS * 3, FACTORING]])
        r = subprocess.run(["node", "-e", code + r"""
        const assert = require('assert/strict'), cases = JSON.parse(process.argv[1]);
        for (const [slips, idea] of cases) { const t = tracks(slips, idea), ids = t.rows.map(r => r.id); assert.equal(new Set(ids).size, ids.length); assert.equal(ids.filter(i => i.startsWith('slip ')).length, slips.length);
          if (idea) assert.equal(ids.at(-1), idea.id);
          for (const w of t.wires) { assert.ok(w.from < w.to && w.slips.length && w.lane < t.lanes);
            for (const [i, r] of t.rows.entries()) if (i > w.from && i < w.to) assert.notEqual(r.lane, w.lane, 'a line runs through a station that is not its own'); }
          slips.forEach((s, i) => { const way = ['slip ' + i]; for (let at = 0; ; ) { const w = t.wires.filter(w => w.from === ids.indexOf(way.at(-1)) && w.slips.includes(i)); assert.ok(w.length < 2); if (!w.length || ++at > 9) break; way.push(ids[w[0].to]); }
            const ends = s.path.map(p => p.id); if (idea && !ends.length) ends.push(idea.id); assert.deepEqual(way.slice(1), ends); });
        }
        const t = tracks(...cases[0]); assert.deepEqual(t.rows.find(r => r.id === 'rational-expressions').slips, [0]); assert.deepEqual(t.rows.at(-1).slips, [0, 1, 2]); assert.equal(t.rows.at(-1).whys.length, 1);""", cases], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless((ROOT / "home" / "missing.py").exists(), "needs the engine")
    def test_with_the_engine(self):
        """What the page reads is there, also before there is any slip."""
        with tempfile.TemporaryDirectory() as folder:
            r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path[:0] = ['home']; import missing; print(json.dumps([missing.page(), missing.first()]))"], cwd=ROOT, env={**os.environ, "MATHLEET_DATA": folder}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        page, first = json.loads(r.stdout)
        self.assertEqual((page["state"], first), ("few", None))
        self.assertLessEqual(set(EMPTY), set(page))


if __name__ == "__main__":
    unittest.main()
