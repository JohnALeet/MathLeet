"""Run with `make test`. Uses temporary folders, never your data, camera or microphone."""
import base64
import contextlib
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.env = {**os.environ, "MATHLEET_DATA": folder.name, "MATHLEET_LOG": folder.name + "/m.jsonl"}

    def run_(self, *args, ok=True):
        r = subprocess.run([sys.executable, *args], cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr)
        return r.stdout

    def show(self):
        return json.loads(self.run_("home/study.py", "show"))


class LessonGraphs(Case):
    def test_rule_in_latex(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import graph
        for rule, want in (("y = abs(x)-4", "y = |x| - 4"), ("y = x-(1-x)", "y = x - (1 - x)"), ("y = -(x-3)^2/8 + 2", r"y = \frac{-(x - 3)^{2}}{8} + 2"),
                           ("y = 2*3^2*x", r"y = 2 \cdot 3^{2}x"), ("y = exp(x)^2", r"y = \left(e^{x}\right)^{2}"), ("y = sqrt(x+1) - -2", r"y = \sqrt{x + 1} - (-2)")):
            self.assertEqual(graph.latex(rule), want)

    def test_small_and_large_numbers_in_labels(self):
        """Never 1e-05, which reads as e minus 5, and no digit is rounded away."""
        sys.path.insert(0, str(ROOT / "algebra"))
        import graph
        for rule, want in (("y = 0.00001*x", "y = 0.00001x"), ("y = 1.2345678*x", "y = 1.2345678x"), ("y = 2.0*x", "y = 2x"), ("y = 1000000.0*x", "y = 1000000x"),
                           ("y = 0.00000000025*x", r"y = 2.5 \cdot 10^{-10}x"), ("y = 3*0.00000001*x", r"y = 3 \cdot 10^{-8}x"), ("y = 0.00000001^2*x", r"y = (10^{-8})^{2}x")):
            self.assertEqual(graph.latex(rule), want)
        points = self.plot("y = 0.00001*x", x=[-2, 2], y=[-1, 1], points=[dict(name="P", x=1, y=0.00001), dict(name="Q", x=-0.5, y=-0.000005), dict(name="O", x=-0.0, y=0)])["points"]
        self.assertEqual([p["at"] for p in points], ["$(1, 0.00001)$", "$(-0.5, -0.000005)$", "$(0, 0)$"])

    def plot(self, rule, **options):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        p = json.loads((ROOT / "algebra/sections/algebra-0-1.json").read_text())
        p["graph"] = {"rule": rule, "x": [-5, 5], "y": [-4, 4], "caption": "Read the curve from left to right.", **options}
        section.check(p)
        return section.page(p)["graph"]

    def plane(self, **options):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        return section.graph.prepare(dict(plane="complex", complex="z", x=[-4, 4], y=[-3, 3],
                                          caption="The arrows meet at the first dot.", **options))

    def test_complex_sum(self):
        points = [dict(name="A", value=r"\frac{1}{3}+i"), dict(name="B", value="1+2i")]
        arrows = [{"to": "A", "add": "1/3+i"}, {"from": "A", "to": "B", "add": "2/3+i"}]
        g = self.plane(points=points, arrows=arrows)
        self.assertTrue(g["equal"])
        self.assertEqual(g["arrows"][0]["ends"], [[0, 0], [1/3, 1]])
        self.assertEqual(g["arrows"][1]["ends"], [[1/3, 1], [1, 2]])
        arrows[1]["add"] += "+0.0000000000000000001"
        with self.assertRaises(SystemExit):
            self.plane(points=points, arrows=arrows)

    def test_complex_loci(self):
        for rule, inside, outside, edge in [(r"|z-(1+i)| SIGN 1/3", "1+i", "0", "4/3+i"),
                (r"\operatorname{Re}(z) SIGN 2", "1", "3", "2+i"),
                (r"|z-i| SIGN |z-1|", "i", "1", "1+i")]:
            for sign in ["<", r"\le", ">", r"\ge", "="]:
                relation = rule.replace("SIGN", sign)
                for value, ok in [(inside, sign in ("<", r"\le")), (outside, sign in (">", r"\ge")),
                                  (edge, sign in (r"\le", r"\ge", "="))]:
                    args = dict(relations={"Set": relation}, points=[dict(name="A", value=value, belongs=["Set"])])
                    with self.subTest(relation=relation, value=value):
                        if ok:
                            s, = self.plane(**args)["shapes"]
                            self.assertEqual(s["dashed"], sign in "<>")
                        else:
                            with self.assertRaisesRegex(SystemExit, "A"):
                                self.plane(**args)
        with self.assertRaisesRegex(SystemExit, "A"):
            self.plane(relations={"Ring": "|z|=1"}, points=[dict(name="A", value="1+0.000000000000000001i", belongs=["Ring"])])

    def test_named_centers(self):
        points = [dict(name="A", value="1+i"), dict(name="B", value="1-i"),
                  dict(name="M", value="1", belongs=["Bisector", "Ring"])]
        v = self.plane(points=points, relations={"Bisector":"|z-A|=|z-B|", "Ring":"|z-A|=1"})
        self.assertCountEqual(v["shapes"][0]["edge"], [[-4,0],[4,0]])
        self.assertEqual(v["shapes"][1]["center"], [1,1])

    def test_complex_boundaries(self):
        disk, outer, half, bisector = self.plane(relations={
            "Disk": r"\left|z-(1-i)\right| \leq \frac{3}{2}", "Exterior": r"|z|>2",
            "Lower half": r"\operatorname{Im}(z)<1/3", "Equal distance": "|z-i|=|z-1|"})["shapes"]
        self.assertEqual((disk["center"], disk["radius"], disk["exterior"], disk["dashed"]), ([1,-1], 1.5, False, False))
        self.assertTrue(outer["exterior"] and outer["dashed"])
        self.assertCountEqual(half["polygon"], [[-4,-3],[4,-3],[4,1/3],[-4,1/3]])
        self.assertCountEqual(half["edge"], [[-4,1/3],[4,1/3]])
        self.assertCountEqual(bisector["edge"], [[-3,-3],[3,3]])
        self.assertFalse(bisector["region"])

    def test_complex_in_browser(self):
        pw = Path.home() / "pw/node_modules/playwright"
        if not (shutil.which("node") and pw.is_dir() and os.environ.get("PLAYWRIGHT_BROWSERS_PATH")):
            self.skipTest("no local Playwright browser")
        source = self.data / "algebra-0-1.json"
        p = json.loads((ROOT / "algebra/sections" / source.name).read_text())
        p["graph"] = dict(plane="complex", complex="z", x=[-4,5], y=[-3,4],
                          caption="Follow the arrows through $A$ to $B$. The disk leaves out its dashed edge.",
                          points=[dict(name="A", value="2+i"), dict(name="B", value="1+3i"),
                                  dict(name="C", value="-2-i"), dict(name="D", value="-1.99-i")],
                          arrows=[dict(to="A", add="2+i"), {"from":"A", "to":"B", "add":"-1+2i"}],
                          relations={"Circle":"|z-2|=1", "Disk":"|z+2+i|<1", "Outer":"|z+2+i|>2"})
        source.write_text(json.dumps(p))
        url = Path(self.run_("plan/make_plan.py", str(source)).strip()).as_uri()
        script = """
        const { chromium } = require(process.argv[1]), assert = require('node:assert/strict');
        (async () => { const browser = await chromium.launch(); try {
          const page = await browser.newPage();
          for (const width of [390,1200]) {
            await page.setViewportSize({width,height:820}); await page.goto(process.argv[2]);
            const svg = page.getByRole('img',{name:/Follow the arrows/});
            assert.equal(await svg.locator('path[marker-end]').count(), 2);
            assert.equal(await svg.locator('path[fill="url(#plane-shade)"]').count(), 1);
            const hatches = await svg.locator('pattern').evaluateAll(ns=>ns.map(n=>n.getAttribute('patternTransform')));
            assert.equal(new Set(hatches).size,2);
            assert.equal(await page.locator('#plane-key rect[fill="url(#plane-shade-1)"]').count(),1);
            const disk = await svg.locator('path[stroke-dasharray="5 4"]').first().boundingBox();
            assert(Math.abs(disk.width-disk.height)<0.1);
            const plot = await svg.boundingBox();
            const labels = await svg.locator('foreignObject').evaluateAll(ns=>ns.map(n=>n.getBoundingClientRect().toJSON()));
            assert.equal(labels.length,6);
            labels.forEach((a,i)=>{
              assert(a.left>=plot.x && a.top>=plot.y && a.right<=plot.x+plot.width && a.bottom<=plot.y+plot.height);
              assert(labels.slice(i+1).every(b=>a.right<=b.left || b.right<=a.left || a.bottom<=b.top || b.bottom<=a.top));
            });
            assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
          }
        } finally { await browser.close(); } })().catch(e=>{console.error(e);process.exit(1)});
        """
        result = subprocess.run(["node", "-e", script, str(pw), url], capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_parabola_and_gap(self):
        v = self.plot("y = x^2", points=[dict(name="Vertex", x=0, y=0)])
        self.assertIn([0, 0], v["paths"][0])
        v = self.plot("y = 1/(x-2.013)", guides=[dict(name="Asymptote", rule="x = 2.013")])
        self.assertEqual(v["guides"][0]["ends"], [(2.013, -4), (2.013, 4)])
        self.assertEqual(len(v["paths"]), 2)
        for path in v["paths"]:
            self.assertTrue(all(x < 2.013 for x, y in path) or all(x > 2.013 for x, y in path))
            for x, y in path:
                self.assertAlmostEqual(y * (x - 2.013), 1)

    def test_conics(self):
        for rule, a, b, c in [("x^2+y^2=4", 1, 1, 4), ("x^2+4*y^2=4", 1, 4, 4), ("x^2-y^2=1", 1, -1, 1)]:
            v = self.plot(rule, equal=True, points=[dict(name="Center", x=0, y=0, off=True)])
            pts = [p for path in v["paths"] for p in path]
            for x, y in pts:
                self.assertAlmostEqual(a*x*x + b*y*y, c)
            for i in [0, 1]:
                self.assertLess(min(p[i] for p in pts), 0)
                self.assertGreater(max(p[i] for p in pts), 0)
            if b < 0:
                for path in v["paths"]:
                    self.assertTrue(all(x >= 1 for x, y in path) or all(x <= -1 for x, y in path))
        v = self.plot("y^2=x", points=[dict(name="Focus", x=.25, y=0, off=True)])
        self.assertTrue(any(y < 0 for path in v["paths"] for x, y in path))

    def test_circle_in_browser(self):
        # Optional visual regression. The rest of the suite needs no browser or Node modules.
        pw = Path.home() / "pw/node_modules/playwright"
        if not (shutil.which("node") and pw.is_dir() and os.environ.get("PLAYWRIGHT_BROWSERS_PATH")):
            self.skipTest("no local Playwright browser")
        source = self.data / "algebra-0-1.json"
        p = json.loads((ROOT / "algebra/sections" / source.name).read_text())
        p["graph"] = dict(rule="x^2+y^2=4", caption="The circle has radius 2.", equal=True,
                          x=[-5, 5], y=[-3, 3], points=[dict(name="Center", x=0, y=0, off=True)])
        source.write_text(json.dumps(p))
        url = Path(self.run_("plan/make_plan.py", str(source)).strip()).as_uri()
        script = """
        const { chromium } = require(process.argv[1]), assert = require('node:assert/strict');
        (async () => { const browser = await chromium.launch(); try {
          const page = await browser.newPage();
          for (const width of [390, 1200]) {
            await page.setViewportSize({width,height:820}); await page.goto(process.argv[2]);
            const svg = page.getByRole('img', {name:/circle has radius 2/});
            const box = await svg.locator('.curve').evaluateAll(ps => ps.map(p => p.getBoundingClientRect().toJSON()));
            assert(box.length >= 2);
            const span = (a,b) => Math.max(...box.map(p=>p[b])) - Math.min(...box.map(p=>p[a]));
            assert(Math.abs(span('left','right') - span('top','bottom')) < 0.1);
            assert.equal(await svg.locator('.tag-point').textContent(), 'Center');
            assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth), width);
          }
        } finally { await browser.close(); } })().catch(e=>{console.error(e);process.exit(1)});
        """
        result = subprocess.run(["node", "-e", script, str(pw), url], capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_domain_boundaries(self):
        v = self.plot("y=1/(x-2)", y=[-10000, 10000])
        self.assertLessEqual(min(y for x,y in v["paths"][0]), -10000)
        self.assertGreaterEqual(max(y for x,y in v["paths"][1]), 10000)
        v = self.plot("y=sqrt((x-1.001)*(x-1.002))")
        for path in v["paths"]:
            self.assertFalse(path[0][0] < 1.001 and path[-1][0] > 1.002)
        v = self.plot("y=x+1", breaks=[1])
        self.assertEqual(v["open"], [[1, 2]])
        self.assertEqual(len(v["paths"]), 2)

    def test_refused_points(self):
        for x, y, off in [(1, 2, False), (1, 1, True), (3, 9, False), (6, 0, True)]:
            with self.subTest(x=x, y=y), self.assertRaisesRegex(SystemExit, "Marked point"):
                self.plot("y=x^2", points=[dict(name="Marked point", x=x, y=y, off=off)])
        with self.assertRaisesRegex(SystemExit, "Wrong height"):
            self.plot("y = x^2", points=[dict(name="Wrong height", x=1, y=1.0000000000000004)])
        with self.assertRaisesRegex(SystemExit, "cannot read"):
            self.plot("y = 1) + (x")
        with self.assertRaisesRegex(SystemExit, "Hole"):
            self.plot("y=x+1", breaks=[1], points=[dict(name="Hole", x=1, y=2)])


class Log(Case):
    def test_concurrent_mistakes(self):
        args = ["log/mistakes.py", "add", "--topic", "demo", "--type", "sign", "--where", "row", "--detail", "demo", "--problem"]
        seed = [{"id": i, "problem": "seed", "where": "row", "fixed": None, "type": "sign"} for i in range(1, 501)]
        path = Path(self.env["MATHLEET_LOG"])
        path.write_text("".join(json.dumps(row) + "\n" for row in seed))
        problems = [f"p{i}" for i in range(6)]
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda problem: self.run_(*args, problem).strip(), problems))
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual(rows[:500], seed)
        self.assertCountEqual([r["id"] for r in rows[500:]], range(501, 507))
        self.assertEqual({r["problem"]: f"logged {r['id']}" for r in rows[500:]}, dict(zip(problems, results)))

    def test_unicode_detail(self):
        self.env["MATHLEET_LOG"] = str(self.data / "mistakes.jsonl")
        detail = "first\u2028second\u2029third"
        self.run_("log/mistakes.py", "add", "--topic", "demo", "--type", "sign", "--problem", "p", "--where", "row", "--detail", detail)
        self.assertEqual(json.loads(self.run_("log/mistakes.py", "list"))["detail"], detail)
        self.run_("log/mistakes.py", "fixed", "1")
        self.assertEqual(json.loads(self.run_("home/xp.py"))["total"], 30)

    def test_selected_data_folder(self):
        self.env["MATHLEET_LOG"] = str(self.data / "mistakes.jsonl")
        self.run_("log/mistakes.py", "add", "--topic", "demo", "--type", "copying", "--problem", "demo", "--where", "row", "--detail", "fixture")
        del self.env["MATHLEET_LOG"]
        self.assertIn("1 mistakes (all time)", self.run_("log/mistakes.py", "summary"))
        self.env["MATHLEET_LOG"] = str(self.data / "other.jsonl")
        self.assertIn("0 mistakes (all time)", self.run_("log/mistakes.py", "summary"))

    def test_log(self):
        add = ["log/mistakes.py", "add", "--topic", "t", "--type", "sign", "--problem", "p", "--where", "2", "--detail", "d", "--sure", "yes"]
        self.assertIn("logged 1", self.run_(*add))
        self.assertIn("already", self.run_(*add))
        self.run_("log/mistakes.py", "fixed", "1")
        self.assertIn("logged 2", self.run_(*add))
        self.assertIn("2 made while feeling sure", self.run_("log/mistakes.py", "summary", "--days", "7"))
        self.run_("log/mistakes.py", "remove", "9", ok=False)


class Study(Case):
    def test_exam(self):
        S = "home/study.py"
        self.run_(S, "day", "2030-01-01", "x", ok=False)
        today = date.today()
        self.run_(S, "exam", "--name", "Midterm", "--date", (today + timedelta(3)).isoformat())
        self.run_(S, "day", today.isoformat(), "Truth tables")
        self.run_(S, "day-done", today.isoformat())
        self.assertTrue(self.show()["exam"]["days"][today.isoformat()]["done"])
        self.run_(S, "exam-clear")
        self.assertIsNone(self.show()["exam"])

    def test_modules(self):
        S = "home/study.py"
        self.run_(S, "add", "--course", "c", "--title", "One")
        self.run_(S, "add", "--course", "c", "--title", "Two", "--reps", "drill me")
        self.run_(S, "move", "2", "1")
        self.assertEqual([m["title"] for m in self.show()["modules"]], ["Two", "One"])
        self.assertEqual(self.show()["modules"][0]["reps"], "drill me")


class Memory(Case):
    def test_concurrent_notes(self):
        seed = [{"time": "2026-01-01", "text": "fixture" * 30}] * 1500
        path = self.data / "study.json"
        path.write_text(json.dumps({"last": None, "modules": [], "notes": seed}))
        notes = [f"note {n}" for n in range(6)]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda note: self.run_("home/study.py", "remember", note), notes))
        saved = json.loads(path.read_text())["notes"]
        self.assertEqual(saved[:1500], seed)
        self.assertCountEqual([r["text"] for r in saved[1500:]], notes)

    def test_memory(self):
        S = str(self.data / "study.py")   # a copy on its own, so it passes in a helper's folder too
        self.data.mkdir(parents=True, exist_ok=True)
        for name in ("study.py", "coach.py"):
            shutil.copy(ROOT / "home" / name, self.data)
        self.assertIn("fresh start", self.run_(S, "brief"))
        self.run_(S, "working-on", "--topic", "Logic", "--problem", "p", "--status", "row 2")
        self.run_(S, "remember", "likes pictures")
        self.assertIn("row 2", self.run_(S, "brief"))
        self.assertIn("likes pictures", self.run_(S, "brief"))
        self.run_(S, "left-off", "--topic", "Logic", "--problem", "p", "--warmup", "w")
        self.assertNotIn("Unfinished", self.run_(S, "brief"))
        self.run_(S, "forget", "1")
        self.run_(S, "forget", "1", ok=False)


class TuneTaps(Case):
    @unittest.skipUnless((ROOT / "bin/deskshot").is_file(), "build deskshot on macOS for frame-by-frame parity")
    def test_swift_recordings(self):
        import tune_taps as tune
        for name, label, frames in tune.recordings():
            with self.subTest(recording=name, cue=label):
                rows = [" ".join(map(str, [t] + [v for x, y, r, palm in tips for v in (x, y, r, int(palm))])) for t, tips in frames]
                swift = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input="\n".join(rows),
                                       capture_output=True, text=True, env=self.env, check=True)
                events = tune.replay(frames)
                self.assertEqual([e[0] for e in events], list(map(float, swift.stderr.splitlines())))
                lines = [line.split() for line in swift.stdout.splitlines()]
                self.assertEqual([e[1] for e in events], [line[0] for line in lines])
                for (_, _, start, stop, _), line in zip(events, lines):
                    self.assertEqual(list((start or ()) + (stop or ())), list(map(float, line[1:])))

    def test_session(self):
        # Repeat the same low-notebook tap in two parts. The second is a false
        # gesture during writing. The last cue has only a low-confidence tip.
        source = (ROOT / "tests/t2.txt").read_text().splitlines()
        key, lines, expected = [], [], []
        for part, base in ((1, 100), (2, 200)):
            for line in source:
                sec, *tips = map(float, line.split())
                if not 29 <= sec <= 35: continue
                t = base + sec
                hands = [tips[i:i + 4] for i in range(0, len(tips), 4)]
                lines.append(" ".join(map(str, [t] + [v for x, y, r, _ in hands for v in (x, y, 0.9, r)])))
                expected.append([t] + [v for x, y, r, _ in hands for v in (x, y, r, 0)])
            key.append(dict(part=part, start=base + 1029, end=base + 1035,
                            tests="tap" if part == 1 else "writing", asked="Desk tap", photos=[]))
        lines += ["240 0.4 0.2 0.35 1.3", "# gesture 240 0 0 0 0 0 none none refused"]
        expected.append([240])
        key.append(dict(part=2, start=1240, end=1245, tests="tap", asked="Again", photos=[]))
        (self.data / "clock.txt").write_text("1000")
        (self.data / "key.json").write_text(json.dumps(key))
        (self.data / "fingers-1.txt").write_text("\n".join(lines))
        out = self.data / "export.txt"
        report = self.run_("tests/tune_taps.py", self.data, "--export", out)
        rows = [list(map(float, line.split())) for line in out.read_text().splitlines()]
        self.assertEqual(len(rows), len(expected))
        for row, want in zip(rows, expected):
            self.assertEqual(row[1:], want[1:])
            self.assertAlmostEqual(row[0], want[0] - expected[0][0])
        for text in ("Recording checks passed", "Desk tap: hit", "Desk tap: 1 false", "Again: missed",
                     "confidence 0.35", "Camera only at 240", "Replay only at 132", "Nothing beats today's settings"):
            self.assertIn(text, report)

        self.assertRegex(report, r"tap at 232\.\d+s: bob height [\d.]+ > 0.015, sideways drift [\d.]+ < 0.05")

    def test_two_fresh_taps(self):
        import tune_taps as tune
        def gestures(second_bobs):
            frames = []
            for i in range(7 * 24):
                t = i / 24
                y = .4 + sum(.03 * abs(math.sin(math.pi * (t - start) / .3))
                             for start, bobs in [(1, 2), (2.8, second_bobs)] if start < t < start + .3 * bobs)
                frames.append((t, [(.5, y, 1, False)]))
            return [e[1] for e in tune.replay(frames, up=None)]
        self.assertEqual(gestures(0), ["tap"])
        self.assertEqual(gestures(1), ["tap"])
        self.assertEqual(gestures(2), ["tap", "tap"])

    def test_gap(self):
        import tune_taps as tune
        frames = [tune.parse(line, "posture") for line in (ROOT / "tests/t2.txt").read_text().splitlines()]
        # The bobs are complete but the finger hasn't lifted away yet. A blank
        # frame would finish the tap. A photo gap clears that pending tap first.
        rows = [f for f in frames if 30 < f[0] <= 32.4841] + [(33.4841, [])]
        self.assertEqual([g[1] for g in tune.replay(rows)], ["tap"])
        trace = tune.Trace()
        self.assertEqual(tune.replay(rows, live=True, trace=trace), [])
        self.assertIn((32.4841, 33.4841), trace.gaps)

    def test_search_and_holdout(self):
        # Make a real tap just fail the pointing rule in both parts. Lowering
        # reach helps in part 1, but would misread the writing in part 2.
        import tune_taps as tune
        frames = [tune.parse(line, "posture") for line in (ROOT / "tests/t2.txt").read_text().splitlines()]
        weak = [(t, [(x, y, min(r, 0.94), palm) for x, y, r, palm in tips])
                for t, tips in frames if 29 <= t <= 35]
        self.assertEqual(tune.replay(weak, live=True), [])
        detected = tune.replay(weak, tune.replace(tune.TODAY, reach=0.92), live=True)
        self.assertEqual([(t, k) for t, k, *_ in detected], [(32.6185, "tap")])
        key = []
        for part in (1, 2):
            lines = [" ".join(map(str, [100 * part + t] + [v for x, y, r, _ in tips for v in (x, y, 1, r)])) for t, tips in weak]
            (self.data / f"fingers-{part}.txt").write_text("\n".join(lines))
            key.append(dict(part=part, start=100 * part + 29, end=100 * part + 35,
                            tests="tap" if part == 1 else "moving", asked="Weak tap"))
        (self.data / "clock.txt").write_text("0")
        (self.data / "key.json").write_text(json.dumps(key))
        report = self.run_("tests/tune_taps.py", self.data)
        self.assertIn("median reach 0.94; need > 0.95", report)
        self.assertRegex(report, r"reach=0.92\s+0 / 0\s+0 / 1")
        self.assertIn("Nothing beats today's settings", report)
        self.assertIn("Ruled out", report)
        key[1]["tests"] = "tap"
        (self.data / "key.json").write_text(json.dumps(key))
        positive = self.run_("tests/tune_taps.py", self.data)
        finalists = lambda text: re.findall(r"^([a-z_]+=[^\n]*?)\s+\d+ / ", text, re.M)
        self.assertEqual(len(finalists(report)), 3)
        self.assertEqual(finalists(report), finalists(positive), "part 2 must not affect the shortlist")
        self.assertIn("Fewer errors on part 1, no more on part 2: reach=0.92", positive)


class EdgeTap(unittest.TestCase):
    @staticmethod
    def edge_frames(lift):
        # Two contacts just below the visible strip, then the hand leaves.
        heights = [.06, .04, .02, .001, -.005, .001, lift/2, lift, lift/2, .002, -.004, .002] + [-.004] * 15
        return [(1+i/30, [(.5, y, 1.2, False)]) for i, y in enumerate(heights)] + [(1+i/30, []) for i in range(len(heights), 60)]

    def test_clipped_double_touch(self):
        from tune_taps import replay
        for lift, want in ((.028, [('tap', (.5, .004))]), (0, [])):
            self.assertEqual([(e[1], e[2]) for e in replay(self.edge_frames(lift), live=True)], want)

    def test_project_only_near_bottom(self):
        from tune_taps import joint_tip
        h = [(.5, .2, .8)] * 21
        h[5:9] = [(.5, .15, .8), (.5, .08, .7), (.5, .03, .7), (.5, .002, .1)]
        self.assertAlmostEqual(joint_tip(h)[1], -.01)
        h[8] = (.51, .12, .75)
        self.assertEqual(joint_tip(h)[:2], (.51, .12))
        h[8] = (.5, .002, .1)
        h[5] = (.5, .15, .2)
        self.assertIsNone(joint_tip(h))

    def test_knuckle_only(self):
        from tune_taps import joint_tip, replay
        heights = [.19, .18, .16, .14, .14, .155, .17, .19, .19, .17, .15, .14, .14]
        def seen(ys, drift=0, gap=0):
            frames = []
            for i, y in enumerate(ys):
                x = .5 + i * drift
                h = [(x, .2, .8)] * 21
                h[5:9] = [(x, y, .7), (x, .06, .55), (x, .001, .2), (0, 0, 0)]
                tip = joint_tip(h)
                self.assertTrue(tip[-1], 'no measured fingertip')
                frames.append((1 + i/30 + (gap if i >= 7 else 0), [tip]))
            return [e[1] for e in replay(frames, live=True, up=None)]
        self.assertEqual(seen(heights), ['tap'])
        self.assertEqual(seen(heights[:8]), [], 'single dip')
        self.assertEqual(seen(heights, drift=.01), [], 'sideways sweep')
        self.assertEqual(seen(heights, gap=.4), [], 'two disconnected tracks')


class Tap(Case):
    def gestures(self, move, seconds=2.4, fps=24):
        lines = "".join(" ".join(map(str, (t / fps, *(move(t / fps) or ())))) + "\n" for t in range(int(seconds * fps)))   # no place: no hand in view
        r = subprocess.run([ROOT / "bin/deskshot", "--tap-test"], input=lines, capture_output=True, text=True, env=self.env)
        return [(w[0], *map(float, w[1:])) for w in map(str.split, r.stdout.splitlines())]

    def taps(self, move):
        found = self.gestures(move)
        self.assertNotIn("drag", [g[0] for g in found])
        return len(found)

    def test_tap(self):
        rng = random.Random(4)
        noise = lambda: rng.gauss(0, 0.0015)
        double = lambda t: (0.5 + noise(), 0.4 + noise() + (0.03 * abs(math.sin(math.pi * (t - 0.8) / 0.3)) if 0.8 < t < 1.4 else 0))
        self.assertEqual(self.taps(double), 1)
        self.assertEqual(self.taps(lambda t: (0.5 + noise(), 0.4 + noise())), 0, "resting")
        self.assertEqual(self.taps(lambda t: (0.3 + 0.12 * t + noise(), 0.4 + 0.012 * math.sin(22 * t) + noise())), 0, "writing")
        self.assertEqual(self.taps(lambda t: (0.5 + noise(), 0.4 + noise() + (0.03 * math.sin(math.pi * (t - 0.8) / 0.3) if 0.8 < t < 1.1 else 0))), 0, "single tap")
        self.assertEqual(self.taps(lambda t: (0.2 + 0.25 * t, 0.2 + 0.2 * t)), 0, "moving across")
        # Small, slow, uneven writing stays in one place long enough to look like tapping. It may slip through now and then, not often.
        found = 0
        for seed in range(12):
            r = random.Random(seed)
            a, b, c = (r.uniform(0, 6) for _ in range(3))
            found += len(self.gestures(lambda t: (0.2 + 0.03 * t + 0.006 * math.sin(12 * t + a), 0.4 + 0.01 * math.sin(14 * t + b) * (0.6 + 0.4 * math.sin(1.7 * t + c))), 20))
        self.assertLessEqual(found, 4, "4 minutes of small writing")
        arriving = lambda t: (0.5 + noise() + 0.8 * max(0, 0.6 - t), 0.4 + noise() - 0.6 * max(0, 0.6 - t) + (0.03 * abs(math.sin(math.pi * (t - 0.75) / 0.3)) if 0.75 < t < 1.35 else 0))
        self.assertEqual(self.taps(arriving), 1, "tapping as soon as the hand arrives")

    def test_clipped_touch(self):
        for lift, want in ((.028, ['tap', '0.5', '0.004']), (0, [])):
            rows = ''.join(' '.join(map(str, [t] + [v for tip in tips for v in tip[:2]])) + '\n'
                           for t, tips in EdgeTap.edge_frames(lift))
            r = subprocess.run([ROOT / 'bin/deskshot', '--tap-test', 'up'], input=rows, text=True, capture_output=True, check=True)
            self.assertEqual(r.stdout.split(), want)

    def test_drag(self):
        rng = random.Random(7)
        def slide(dx, dy, long=1.0, hold=1.0, bend=0.0, x=0.4, y=0.6):
            def at(t):
                n = lambda: rng.gauss(0, 0.0015)
                k = min(1, max(0, (t - 1.45) / long))
                if t > 1.45 + long + hold:
                    return None   # the hand is gone
                bob = 0.03 * abs(math.sin(math.pi * (t - 0.8) / 0.3)) if 0.8 < t < 1.4 else 0
                return x + dx * k + n(), y + dy * k + bob + bend * math.sin(math.pi * k) + n()
            return at
        for name, dx, dy in (("sideways", 0.25, 0.0), ("short", 0.09, 0.0), ("down", 0.0, -0.3), ("leftward", -0.2, 0.01)):
            for fps in (15, 24, 30):
                with self.subTest(name, fps=fps):
                    found = self.gestures(slide(dx, dy), 4.5, fps)
                    self.assertEqual([g[0] for g in found], ["drag"])
                    for got, want in zip(found[0][1:], (0.4, 0.6, 0.4 + dx, 0.6 + dy)):
                        self.assertAlmostEqual(got, want, delta=0.025)
        for name, move in (("pulled away fast", slide(0.1, -0.5, long=0.3, hold=0.0)), ("left without a pause", slide(0.1, -0.3, hold=0.1)),
                           ("curved", slide(0.2, 0.0, bend=0.12)), ("hand stays put", slide(0, 0))):
            with self.subTest(name):   # each still counts as a double tap, so everything gets checked
                self.assertEqual([g[0] for g in self.gestures(move, 4.5)], ["tap"])

    def test_recorded_drags(self):
        """Two minutes of a real hand: short, light drags along one line, and a lot of typing beside the page."""
        r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up"], input=(ROOT / "tests/drags.txt").read_text(), capture_output=True, text=True, env=self.env)
        found = [line.split() for line in r.stdout.splitlines()]
        drags = [g for g in found if g[0] == "drag"]
        self.assertEqual(len(drags), 5)
        self.assertLessEqual(len(found) - 5, 2, "false taps")   # gentle taps count now, so a settling hand slips through now and then
        for _, x0, y0, x1, y1 in drags:
            self.assertGreater(float(x1) - float(x0), 0.03)
            self.assertLess(abs(float(y1) - float(y0)), 0.015)

    def test_recorded_taps(self):
        """The user's own double taps: swing in, touch, lift clear, touch the same spot, then rest or slide."""
        rows = [line.split() for line in (ROOT / "tests/taps.txt").read_text().splitlines()]
        def found(start, end):
            part = "".join(" ".join(row) + "\n" for row in rows if start <= float(row[0]) < end)
            r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up"], input=part, capture_output=True, text=True, env=self.env)
            return [line.split()[0] for line in r.stdout.splitlines()]
        self.assertEqual(found(0, 31), ["drag"] * 3 + ["tap"] * 2)
        self.assertEqual(found(101, 114), ["tap"] * 4)
        self.assertLessEqual(len(found(31, 101)), 2, "writing a line, then typing")   # beside the page; the camera also checks for paper

    def test_recorded_desk_taps(self):
        """REQ-101/102: all taps on the low notebook, including two below y=0.03; nothing extra."""
        for name, times in (("taps1", [7.1, 37.6, 44.5, 50.1]), ("t2", [32.7]),
                            ("t3", [4.5, 33.1]), ("t4", [11.7, 48.2, 87.2, 110.3])):
            with self.subTest(recording=name):
                rows = (ROOT / "tests" / f"{name}.txt").read_text()
                r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input=rows,
                                   capture_output=True, text=True, env=self.env, check=True, timeout=30)
                self.assertEqual([line.split()[0] for line in r.stdout.splitlines()], ["tap"] * len(times))
                found = [float(t) for t in r.stderr.splitlines()]
                self.assertEqual(len(found), len(times))
                for got, want in zip(found, times):
                    self.assertAlmostEqual(got, want, delta=1.0)

    def test_recorded_writing(self):
        """REQ-101: eight minutes of writing with taps in between. Every tap counts, and few strokes of the pen pass for one: there were 8 before."""
        r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input=(ROOT / "tests/t5.txt").read_text(), capture_output=True, text=True, env=self.env, check=True)
        found = [float(t) for t in r.stderr.splitlines()]
        kinds = [line.split()[0] for line in r.stdout.splitlines()]
        self.assertEqual(len(kinds), len(found))
        for want in (50.1, 113.7, 409.8, 421.6, 432.0, 477.8, 494.6):
            self.assertEqual([kind for kind, t in zip(kinds, found) if abs(t - want) < 1], ["tap"], want)
        for stroke in (72.5, 228.0):
            self.assertFalse(any(abs(t - stroke) <= 1 for t in found), stroke)
        self.assertLessEqual(len(found) - 7, 4, found)

    def test_recorded_hands(self):
        """The user's own gestures and everyday movement from three practice films, kept only as fingertip numbers."""
        windows = [part.split("\n", 1) for part in (ROOT / "tests/hands.txt").read_text().split("# ")[1:]]
        def found(rows):
            r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up"], input=rows, capture_output=True, text=True, env=self.env)
            return [line.split()[0] for line in r.stdout.splitlines()]
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda w: found(w[1]), windows))
        wrong = 0
        for (name, _), got in zip(windows, results):
            kind, asked = name.split(" ", 1)
            if kind == "none": wrong += len(got)
            else:
                with self.subTest(asked):
                    self.assertIn(kind, got)
        self.assertLessEqual(wrong, 11, "false alarms in two and a half minutes of writing, pointing and typing, before the check for paper")

    def test_recorded_posture(self):
        """The fourth practice film, with how far the index finger reaches past the others: a hand holding a pen never taps."""
        windows = [part.split("\n", 1) for part in (ROOT / "tests/posture.txt").read_text().split("# ")[1:]]
        def found(rows):
            r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input=rows, capture_output=True, text=True, env=self.env)
            return [line.split()[0] for line in r.stdout.splitlines()]
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda w: found(w[1]), windows))
        wrong = 0
        for (name, _), got in zip(windows, results):
            kind, asked = name.split(" ", 1)
            if kind == "none": wrong += len(got)
            else:
                with self.subTest(asked):
                    self.assertIn(kind, got)
        self.assertGreater(sum(name.startswith("palm") for name, _ in windows), 1)
        self.assertLessEqual(wrong, 2, "false alarms in almost four minutes of writing, pointing, reading and typing")

    def test_palm(self):
        """A raised palm counts after two seconds. Arms reaching over the page to the laptop don't."""
        def found(hands, long):
            rows = "".join(f"{t / 24} " + " ".join(f"{x} {y} 0 1" for x, y in hands) + "\n" for t in range(int(long * 24)))
            r = subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input=rows, capture_output=True, text=True, env=self.env)
            return r.stdout.split()
        self.assertEqual(found([(0.45, 0.64)], 4), ["palm"])
        self.assertEqual(found([(0.45, 0.64)], 1.5), [], "too short")
        self.assertEqual(found([(0.45, 0.9)], 6), [], "reaching to the laptop")
        self.assertEqual(found([(0.3, 0.64), (0.7, 0.64)], 6), [], "both hands")

    def test_trigger(self):
        """REQ-118. Replay the same tap and raised palm with each saved setting."""
        def desk(*args, rows=""):
            return subprocess.run([ROOT / "bin/deskshot", *args], input=rows, capture_output=True, text=True, env=self.env)

        rows = ""
        for frame in range(168):
            t = frame / 24
            bob = 0.03 * abs(math.sin(math.pi * (t - 0.8) / 0.3)) if 0.8 < t < 1.4 else 0
            rows += f"{t} 0.5 {0.3 + bob if t < 4 else 0.64} 1 {int(t >= 4)}\n"
        def seen():
            return [line.split()[0] for line in desk("--tap-test", "up", "posture", "settings", rows=rows).stdout.splitlines()]

        self.assertEqual(seen(), ["tap"])
        self.assertEqual(desk("--palm", "on").returncode, 0)
        self.assertEqual(seen(), ["tap", "palm"])
        for mode, expected in (("key", []), ("tap", ["tap", "palm"]), ("palm", ["palm"])):
            self.assertEqual(desk("--trigger", mode).returncode, 0)
            self.assertEqual((self.data / "trigger").read_text(), mode + "\n")
            self.assertEqual(seen(), expected)
        self.assertEqual(desk("--palm", "off").returncode, 0)
        self.assertEqual(seen(), ["palm"])
        self.assertEqual(desk("--trigger", "other").returncode, 2)

    def test_open_hand(self):
        """A flat, open hand that bobs is on its way to the laptop. The same bob with one finger out is a double tap."""
        def found(palm):
            bob = lambda t: 0.3 + (0.03 * abs(math.sin(math.pi * (t - 0.8) / 0.3)) if 0.8 < t < 1.4 else 0)
            rows = "".join(f"{t / 24} 0.5 {bob(t / 24)} 1 {palm}\n" for t in range(72))
            return subprocess.run([ROOT / "bin/deskshot", "--tap-test", "up", "posture"], input=rows, capture_output=True, text=True, env=self.env).stdout.split()
        self.assertIn("tap", found(0))
        self.assertNotIn("tap", found(1))

    def test_two_hands(self):
        """One hand resting beside the page must not hide the one that taps, whichever comes first."""
        def bob(t): return 0.4 + (0.03 * abs(math.sin(math.pi * (t - 0.8) / 0.3)) if 0.8 < t < 1.4 else 0)
        for name, move in (("resting first", lambda t: (0.24, 0.17, 0.6, bob(t))), ("resting second", lambda t: (0.6, bob(t), 0.24, 0.17)),
                           ("order changes", lambda t: (0.24, 0.17, 0.6, bob(t)) if int(t * 24) % 3 else (0.6, bob(t), 0.24, 0.17))):
            with self.subTest(name):
                found = self.gestures(move)
                self.assertEqual([g[0] for g in found], ["tap"])
                self.assertAlmostEqual(found[0][1], 0.6, delta=0.03)
        self.assertEqual(self.gestures(lambda t: (0.24, 0.17, 0.6, 0.4)), [], "both resting")

    def test_tap_receipt(self):
        """The camera posts the receipt at the detector edge, before starting the page check."""
        source = (ROOT / "camera/Director.swift").read_text()
        watch = source.split("private func watchForTap(")[1].split("private func findPage(")[0]
        self.assertIn('NSSound(named: "Tink")', source)
        self.assertLess(watch.index("self.receivedTap("), watch.index("startCheck("))
        self.assertRegex(watch, r"practice == nil, !before, .*taps.undecided")

    def test_second_tap_during_check(self):
        """Two taps on cloth, spaced past the detector cooldown but inside the five-second page check."""
        (self.data / "voice").write_text("off\n")
        folder, log = self.data / "desk", self.data / "events"
        folder.mkdir()
        def frame(t):
            for start in (1, 4.3):
                if start - 0.6 < t < start + 1.4:
                    y = 0.4 + (0.03 * abs(math.sin(math.pi * (t - start) / 0.3)) if start < t < start + 0.6 else 0)
                    return f"{t} 0.45 {y}\n"
            return f"{t}\n"
        run = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--tap-log", log, "--rehearse",
                              ROOT / "tests/cloth.png", folder], input="".join(frame(i / 30) for i in range(15 * 30)),
                             capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        events = log.read_text().splitlines()
        receipts = [float(line.split()[3]) for line in events if line.startswith("# received tap ")]
        decisions = [line.split() for line in events if line.startswith("# gesture ")]
        self.assertEqual(len(receipts), 2)
        self.assertEqual([d[-1] for d in decisions], ["refused", "refused"])
        self.assertLess(receipts[1], float(decisions[0][4]), "second receipt before first decision")
        for receipt, decision in zip(receipts, decisions):
            self.assertLess(receipt, float(decision[2]), "receipt before waiting for a slide to finish")
        self.assertEqual(len((folder / "refused.txt").read_text().splitlines()), 2)
        self.assertEqual(list(folder.glob("*.jpg")), [])

    def test_always_checks(self):
        """A double tap is always a new check. A corrected digit can go unnoticed, so the camera never answers with a hint about the old line."""
        (self.data / "voice").write_text("off\n")
        stub = self.data / "programs"
        stub.mkdir()
        (stub / "open").write_text(f'#!/bin/sh\necho "$*" >> "{self.data}/opened"\n')   # so a test never opens a real window
        (stub / "open").chmod(0o755)
        env = {**self.env, "PATH": f"{stub}:{os.environ['PATH']}"}
        # The same page with one digit changed: the 6 of the last line in place of the 2 in the third.
        fixed, bmp = self.data / "fixed.png", self.data / "page.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", ROOT / "tests/page.png", "--out", bmp], capture_output=True, check=True)
        raw = bytearray(bmp.read_bytes())
        at, wide, high, bits = (int.from_bytes(raw[a:b], "little", signed=True) for a, b in ((10, 14), (18, 22), (22, 26), (28, 30)))
        step, row = bits // 8, (wide * bits + 31) // 32 * 4
        place = lambda x, y: at + (high - 1 - y if high > 0 else y) * row + x * step
        for y in range(44):
            old, new = place(456, 345 + y), place(430, 669 + y)
            raw[old:old + 38 * step] = raw[new:new + 38 * step]
        bmp.write_bytes(raw)
        subprocess.run(["sips", "-s", "format", "png", bmp, "--out", fixed], capture_output=True, check=True)
        self.assertNotEqual(fixed.read_bytes(), (ROOT / "tests/page.png").read_bytes())
        def tap(t, at): return 0.4 + (0.03 * abs(math.sin(math.pi * (t - at) / 0.3)) if at < t < at + 0.6 else 0)
        starts = {1: 0.3, 9: 0.3, 17: 0.3, 25: 0.55}   # one spot, again with a digit changed, again with nothing changed, then another problem
        lines = "".join((f"page {fixed}\n" if t == 6 * 30 else "") + next((f"{t / 30} {x} {tap(t / 30, s)}\n" for s, x in starts.items() if s - 0.8 < t / 30 < s + 1.6), f"{t / 30}\n") for t in range(32 * 30))
        folder = self.data / "desk"
        folder.mkdir()
        r = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--rehearse", ROOT / "tests/page.png", folder], input=lines, capture_output=True, text=True, env=env, timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        notes = [(folder / f"{n}.txt").read_text() for n in range(1, 5)]
        for n, before in ((1, 1), (2, 2)):
            self.assertRegex(notes[n], f"same spot as gesture {before}.*check it again")
        self.assertNotIn("same spot", notes[0] + notes[3])
        for note in notes:
            self.assertIn("check every step so far", note)
            self.assertNotIn("hint", note)
        self.assertFalse((self.data / "opened").exists(), "no page opens by itself")
        self.assertIn("close-up: ", notes[0])
        self.assertTrue((folder / "1.close.jpg").exists())

    def test_faint_page_upright(self):
        """Desk View sees the page from across the desk. A few letters misread the wrong way up don't turn it, and a page that really lies the other way round is still saved upright (REQ-101)."""
        (self.data / "voice").write_text("off\n")
        def tap(t): return 0.4 + (0.03 * abs(math.sin(math.pi * (t - 2) / 0.3)) if 2 < t < 2.6 else 0)
        lines = "".join(f"{t / 30} 0.5 {tap(t / 30)}\n" if 1.2 < t / 30 < 3.6 else f"{t / 30}\n" for t in range(9 * 30))
        for name in ("faint-page-misread", "page-turned-around"):
            with self.subTest(name):
                folder = self.data / name
                folder.mkdir()
                subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--rehearse", ROOT / f"tests/{name}.png", folder], input=lines, text=True, capture_output=True, env=self.env, timeout=60)
                self.assertTrue((folder / "1.jpg").exists(), "a photo was saved")
                small = self.data / "small.bmp"   # the drawing has one dark square, in the upper right corner of the page
                subprocess.run(["sips", "-s", "format", "bmp", "-z", "60", "60", folder / "1.jpg", "--out", small], capture_output=True, check=True)
                raw = small.read_bytes()
                start, wide, high, bits = int.from_bytes(raw[10:14], "little"), int.from_bytes(raw[18:22], "little"), int.from_bytes(raw[22:26], "little", signed=True), int.from_bytes(raw[28:30], "little")
                row = (wide * bits // 8 + 3) // 4 * 4
                def dark(xs, ys): return min(raw[start + (abs(high) - 1 - y if high > 0 else y) * row + x * bits // 8 + 1] for x in xs for y in ys)
                self.assertLess(dark(range(44, 58), range(3, 15)), 150)
                self.assertGreater(dark(range(2, 16), range(45, 57)), 200)

    def test_turned_page(self):
        """The same spot on another page is another problem, and the coach is told."""
        (self.data / "voice").write_text("off\n")
        stub = self.data / "programs"
        stub.mkdir()
        (stub / "open").write_text(f'#!/bin/sh\necho "$*" >> "{self.data}/opened"\n')
        (stub / "open").chmod(0o755)
        env = {**self.env, "PATH": f"{stub}:{os.environ['PATH']}"}
        def tap(t, at): return 0.4 + (0.03 * abs(math.sin(math.pi * (t - at) / 0.3)) if at < t < at + 0.6 else 0)
        lines = "".join(next((f"{t / 30} 0.3 {tap(t / 30, s)}\n" for s in (1, 11) if s - 0.8 < t / 30 < s + 1.6), f"{t / 30}\n") for t in range(18 * 30))
        folder = self.data / "desk"
        folder.mkdir()
        run = subprocess.Popen([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--rehearse", ROOT / "tests/page.png", folder], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        with ThreadPoolExecutor(1) as pool:
            end = pool.submit(run.communicate, lines, 60)
            until = time.monotonic() + 9
            while not (folder / "1.txt").exists() and time.monotonic() < until: time.sleep(0.05)
            subprocess.run(["sips", "--flip", "horizontal", self.data / "current-page.jpg"], capture_output=True, check=True)   # now the last page read is another one
            end.result()
        note = (folder / "2.txt").read_text()
        self.assertIn("same spot as gesture 1, but the page looks different", note)
        self.assertNotIn("hint", note)
        self.assertFalse((self.data / "opened").exists())

    def test_gray_copy_goes(self):
        """The gray copy of the page goes when the camera ends, also when its task is stopped (REQ-109)."""
        (self.data / "voice").write_text("off\n")
        copy = self.data / "current-page.jpg"
        for n, stop in enumerate((None, "terminate")):
            folder = self.data / f"desk{n}"
            folder.mkdir()
            copy.write_text("the last page")
            run = subprocess.Popen([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--rehearse", ROOT / "tests/page.png", folder], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env)
            until = time.monotonic() + 10
            while not (folder / "pid").exists() and time.monotonic() < until: time.sleep(0.05)
            time.sleep(0.5)
            self.assertTrue(copy.exists(), "it is needed while the camera is on")
            if stop: run.terminate()
            run.stdin.close()
            run.wait(20)
            self.assertFalse(copy.exists(), stop or "closed")

    def test_stay(self):
        """One camera run answers one gesture after another, even when the page isn't framed well."""
        (self.data / "voice").write_text("off\n")
        cut = self.data / "cut.png"   # the left edge goes through the writing
        size = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", ROOT / "tests/page.png"], capture_output=True, text=True).stdout.split()
        width, height = int(size[-3]), int(size[-1])
        subprocess.run(["sips", "-c", str(height), str(int(width * 0.7)), "--cropOffset", "0", str(int(width * 0.3)), ROOT / "tests/page.png", "--out", cut], capture_output=True, check=True)
        def tap(t, at):
            return 0.4 + (0.03 * abs(math.sin(math.pi * (t - at) / 0.3)) if at < t < at + 0.6 else 0)
        def lines(starts, long):
            return "".join(f"{t / 30} 0.3 {max(tap(t / 30, s) for s in starts)}\n" if any(s - 0.8 < t / 30 < s + 1.6 for s in starts) else f"{t / 30}\n" for t in range(int(long * 30)))
        runs = {}
        for name, photo, starts, long in (("twice", ROOT / "tests/page.png", (1, 9), 16), ("cut", cut, (1,), 11), ("beside", ROOT / "tests/page.png", (), 9)):
            folder = self.data / name
            folder.mkdir()
            if name == "beside":   # clear taps in the corner, away from the paper, after the page has been found
                text = "".join(f"{t / 30} 0.995 {tap(t / 30, 6) - 0.395}\n" if t > 150 else f"{t / 30}\n" for t in range(270))
            else: text = lines(starts, long)
            runs[name] = (folder, len(starts), subprocess.Popen([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--rehearse", photo, folder],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env), text)
        with ThreadPoolExecutor() as pool:
            ends = {name: pool.submit(run[2].communicate, run[3], 60) for name, run in runs.items()}
        for name, (folder, count, run, _) in runs.items():
            with self.subTest(name):
                self.assertEqual(run.returncode, 0, ends[name].result()[1])
                self.assertEqual(sorted(p.name for p in folder.glob("[0-9]*.txt")), [f"{n}.txt" for n in range(1, count + 1)])
                for n in range(1, count + 1):
                    r = subprocess.run([ROOT / "bin/deskshot", "--next", folder, str(n)], capture_output=True, text=True, env=self.env)
                    self.assertIn("taken by: a double tap", r.stdout)
                    self.assertTrue((folder / f"{n}.jpg").exists())
                r = subprocess.run([ROOT / "bin/deskshot", "--next", folder, str(count + 1)], capture_output=True, text=True, env=self.env)
                self.assertEqual(r.returncode, 6, "the camera has gone")
        self.assertIn("warning:", (runs["cut"][0] / "1.txt").read_text())
        view, = (runs["cut"][0] / "view.txt").read_text().splitlines()
        self.assertRegex(view.lower(), r"cut|edge|side|slide|move|whole page", "REQ-105: say how to fit the page in view")

    def test_no_paper(self):
        """REQ-117: a recognized tap on printed or plain cloth asks for paper and saves nothing."""
        (self.data / "voice").write_text("off\n")
        bob = lambda t: 0.4 + (0.03 * abs(math.sin(math.pi * (t - 5) / 0.3)) if 5 < t < 5.6 else 0)
        lines = "".join(f"{t / 30} 0.45 {bob(t / 30)}\n" if 4.2 < t / 30 < 6.6 else f"{t / 30}\n" for t in range(12 * 30))
        def tapped(photo):
            folder, log = self.data / f"{photo}-desk", self.data / f"{photo}.txt"
            folder.mkdir()
            r = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--tap-log", log, "--rehearse", ROOT / "tests" / photo, folder], input=lines, capture_output=True, text=True, env=self.env, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            return folder
        photos = ("cloth.png", "plain-cloth.png", "page.png")
        with ThreadPoolExecutor(3) as pool: done = dict(zip(photos, pool.map(tapped, photos)))
        for photo in photos[:2]:
            with self.subTest(photo):
                folder = done[photo]
                self.assertEqual({p.name for p in folder.iterdir()}, {"pid", "view.txt", "refused.txt"})
                refusal, = (folder / "refused.txt").read_text().splitlines()
                self.assertRegex(refusal, r"(?i)^\d+(?:\.\d+)?\t[^\t]*(page|paper|sheet|notebook)")
                view, = (folder / "view.txt").read_text().splitlines()
                self.assertRegex(view.lower(), r"\b(page|paper|sheet|notebook)\b")
                log = (self.data / f"{photo}.txt").read_text()
                self.assertEqual(len(re.findall(r"^# .*\b(?:refused?|reject(?:ed)?|no_photo)\b", log, re.I | re.M)), 1, log)
        self.assertTrue((done["page.png"] / "1.jpg").exists(), "the same tap on a page")

    def test_practice(self):
        """Ava's practice session goes through every request in order, 50 times as fast and without a camera."""
        (self.data / "voice").write_text("off\n")
        script = (ROOT / "camera/Practice.swift").read_text(encoding="utf-8")
        found = lambda text: re.findall(r'\("(tap|drag|none|palm|two|point|thumb|light|laptop)", "([^"]*)", \d+\)', text)
        before, rest = script.split("static let stress: [")
        hard, rest = rest.split("static let round: [")
        steps, short = found(rest.split("everything: [")[1]), found(before + rest.split("everything: [")[0])
        for part, count, *more in ((1, len(steps)), (8, 11), (1, 0, "--taps-only"), (1, 0, "--stress")):
            name = f"p{part}{''.join(more)}"
            folder, log = self.data / name, self.data / f"{name}.txt"
            folder.mkdir()
            r = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--tap-log", log, "--rehearse", ROOT / "tests/page.png", "--practice", self.data / "none.mov",
                                "--part", str(part), *more, folder], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=self.env, timeout=90)
            self.assertEqual(r.returncode, 0, r.stderr)
            asked = [tuple(line.split(" ", 4)[3:]) for line in log.read_text().splitlines() if line.startswith("# prompt")]
            if more == ["--stress"]:
                self.assertEqual(asked, found(hard))
                self.assertGreater(len([w for w, _ in asked if w == "laptop"]), 8, "the trackpad fooled the camera, and no recording had it")
            elif more:
                self.assertEqual(set(asked), set(short))
                self.assertEqual([len([w for w, _ in asked if w == k]) for k in ("tap", "none")], [30, 8])
            else: self.assertEqual(asked, steps[-count:])
            self.assertFalse((self.data / "none.mov").exists())

    def test_dark(self):
        """A page in a nearly dark room, or half in shadow, is still read, because its light is evened out first."""
        plain = self.data / "page.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", ROOT / "tests/page.png", "--out", plain], capture_output=True, check=True)
        raw = plain.read_bytes()
        start, width, depth = int.from_bytes(raw[10:14], "little"), int.from_bytes(raw[18:22], "little", signed=True), int.from_bytes(raw[28:30], "little") // 8
        row = (width * depth + 3) // 4 * 4
        def lit(name, light):
            table = [bytes(int(v * light(c / 63)) for v in range(256)) for c in range(64)]   # 64 upright strips, each with its own light
            pixels, edges = bytearray(raw[start:]), [c * width // 64 * depth for c in range(65)]
            for y in range(0, len(pixels) - row + 1, row):
                for c in range(64):
                    a, b = y + edges[c], y + edges[c + 1]
                    pixels[a:b] = pixels[a:b].translate(table[c])
            (self.data / f"{name}.bmp").write_bytes(raw[:start] + pixels)
            self.run_env = {**self.env, "MATHLEET_DATA": str(self.data / name)}
            return subprocess.run([ROOT / "bin/deskshot", "--file", self.data / f"{name}.bmp", self.data / f"{name}.jpg"], capture_output=True, text=True, env=self.run_env)
        for name, light in (("dark", lambda c: 0.22), ("shadow", lambda c: 0.25 + 0.75 * c)):
            with self.subTest(name):
                r = lit(name, light)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("whole page", r.stdout)

    def test_same_color(self):
        """A page on a desk of its own color is read from around its writing. A page that is cut off is still refused, and so is an empty desk."""
        plain = self.data / "page.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", ROOT / "tests/page.png", "--out", plain], capture_output=True, check=True)
        raw = plain.read_bytes()
        start, width, height, depth = int.from_bytes(raw[10:14], "little"), int.from_bytes(raw[18:22], "little", signed=True), int.from_bytes(raw[22:26], "little", signed=True), int.from_bytes(raw[28:30], "little") // 8
        row = (width * depth + 3) // 4 * 4
        rows = [raw[start + y * row:start + (y + 1) * row] for y in range(abs(height))]
        if height > 0: rows.reverse()   # top row first
        white, brown, dark = (250, 251, 252), (98, 138, 176), (40, 52, 70)   # blue, green, red
        def photo(name, paper, desk, up=0, left=0, fade=0.0, blank=False):
            """The sample page in other colors, moved up or left. fade: how much light is lost by the right side."""
            tint = [bytes(v * paper[c] // 252 if v < 252 else paper[c] for v in range(256)) for c in range(3)]
            shade = [bytes(int(v * (1 - fade * i / 63)) for v in range(256)) for i in range(64)]
            out = []
            for y in range(abs(height)):
                line = bytearray((bytes(desk) + b"\xff" * (depth - 3)) * width)
                if not blank and 70 <= y + up < 1010:
                    piece = bytearray(rows[y + up][260 * depth:1180 * depth])
                    for c in range(3): piece[c::depth] = piece[c::depth].translate(tint[c])
                    at = 260 - left
                    line[max(0, at) * depth:(at + 920) * depth] = piece[max(0, -at) * depth:]
                if fade:
                    for i in range(64):
                        a, b = i * width // 64 * depth, (i + 1) * width // 64 * depth
                        line[a:b] = line[a:b].translate(shade[i])
                out.append(bytes(line).ljust(row, b"\0"))
            if height > 0: out.reverse()
            (self.data / f"{name}.bmp").write_bytes(raw[:start] + b"".join(out))
            return subprocess.run([ROOT / "bin/deskshot", "--file", self.data / f"{name}.bmp", self.data / f"{name}.jpg"], capture_output=True, text=True, env={**self.env, "MATHLEET_DATA": str(self.data / name)})
        near = tuple(v * 95 // 100 for v in white)
        cases = {"white": (white, near), "brown": (brown, brown), "fading": (white, near, 0, 0, 0.5),
                 "cut": (white, dark, 100), "cut corner": (white, dark, 100, 300), "cut line": (white, white, 150), "line missing": (white, near, 190), "empty": (white, white, 0, 0, 0, True)}
        with ThreadPoolExecutor(3) as pool: done = dict(zip(cases, pool.map(lambda name: photo(name, *cases[name]), cases)))
        for name, r in done.items():
            with self.subTest(name):
                if name in ("white", "brown", "fading"):
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertLess(self.shape(self.data / f"{name}.jpg"), 0.95)   # around the writing, which is taller than wide, not the whole desk
                else:
                    self.assertEqual(r.returncode, 7, r.stdout)
                    self.assertIn("any clear writing" if name == "empty" else "cut off", r.stderr)
                    self.assertFalse((self.data / f"{name}.jpg").exists())
        for name in ("cut corner", "line missing"): self.assertIn("something darker", done[name].stderr)   # it could also be a desk of the same color

    def test_picture(self):
        def sent(name, *spots):
            r = subprocess.run([ROOT / "bin/deskshot", "--file", ROOT / "tests/page.png", self.data / f"{name}.jpg", *map(str, spots)], capture_output=True, text=True, env=self.env)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout
        self.assertIn("whole page", sent("first"))
        self.assertIn("nothing new", sent("again"))
        tap = sent("tap", 0.3, 0.6)
        self.assertIn("check every step so far", tap)
        self.assertIn("sent: whole page", tap)   # even though all of it was read before
        size = (self.data / "tap.jpg").stat().st_size
        self.assertIn("marks the piece", sent("side", 0.25, 0.632, 0.335, 0.634))
        self.assertIn("marks the steps", sent("down", 0.25, 0.75, 0.25, 0.56))
        for name in ("side", "down"):   # the band goes over the page instead of replacing it
            self.assertGreater((self.data / f"{name}.jpg").stat().st_size, size * 0.8)
        self.assertIn("check every step so far", sent("off", 0.25, 0.632, 0.02, 0.6), "a drag that leaves the page")

    def bitmap(self, picture):
        """The header, the bytes of each row from the bottom up, and the bytes of a pixel."""
        bmp = self.data / "bitmap.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", picture, "--out", bmp], capture_output=True, check=True)
        raw = bmp.read_bytes()
        at, w, h, bits = (int.from_bytes(raw[a:b], "little", signed=True) for a, b in ((10, 14), (18, 22), (22, 26), (28, 30)))
        stride = (w * bits + 31) // 32 * 4
        rows = [raw[at + y * stride:at + (y + 1) * stride] for y in range(abs(h))]
        return raw[:at], rows if h > 0 else rows[::-1], w, bits // 8

    def close_up(self, page, x, y):
        """Taps a photo. Returns how wide each line in its close-up is, from the top down, and the size of the close-up."""
        out = self.data / f"tap{y}.jpg"
        r = subprocess.run([ROOT / "bin/deskshot", "--file", page, out, x, y], capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        _, rows, w, size = self.bitmap(out.with_suffix(".close.jpg"))
        widths, span = [], 0
        for row in rows[::-1]:
            ink = [x for x, v in enumerate(row[:w * size:size]) if v > 225 and x > w / 20]   # the edge of the page can show at the side
            if ink: span = max(span, ink[-1] - ink[0])
            elif span:
                widths.append(span)
                span = 0
        return widths, w, len(rows)

    def test_close_up(self):
        """On a distant page the lines of the tapped problem fill the close-up, not the blank paper beside them."""
        page = self.data / "small.png"
        subprocess.run(["sips", "-Z", "960", ROOT / "tests/page.png", "--out", page], capture_output=True, check=True)
        widths, w, h = self.close_up(page, "0.3", "0.45")
        self.assertLessEqual(max(w, h), 2400)
        self.assertEqual(len(widths), 6, "every line of the problem (REQ-127)")
        long, tapped, short = widths[2], widths[3], widths[4]
        self.assertGreater(tapped, 165 * (960 / 1440) * 3, "more than 3x the source line")
        self.assertGreater(max(widths), w / 2, "crop to writing")
        self.assertAlmostEqual(short / long, 115 / 203, delta=0.05, msg="keep both ends of the lines")

    def test_close_up_stops_at_a_free_line(self):
        """REQ-127: with a free line between two problems, the close-up shows the one that was tapped."""
        small, page = self.data / "small.png", self.data / "two.bmp"
        subprocess.run(["sips", "-Z", "960", ROOT / "tests/page.png", "--out", small], capture_output=True, check=True)
        head, rows, _, _ = self.bitmap(small)
        between = 434   # blank paper above the fourth line, counted from the bottom
        rows[between:between] = [rows[between]] * 62
        page.write_bytes(head[:22] + len(rows).to_bytes(4, "little") + head[26:] + b"".join(rows))
        upper, lower = self.close_up(page, "0.3", "0.774")[0], self.close_up(page, "0.3", "0.42")[0]
        self.assertEqual((len(upper), len(lower)), (3, 3))
        self.assertGreater(min(upper) / max(upper), 0.75, "three lines that are about as long")
        self.assertLess(min(lower) / max(lower), 0.65, "and three that get shorter")

    def shape(self, picture):
        size = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", picture], capture_output=True, text=True).stdout.split()
        return int(size[-3]) / int(size[-1])

    def test_any_side(self):
        """A webcam or a phone can be on any side of the page, and a phone's photo can be large. It is saved the right way up."""
        def sent(turn):
            photo, out = self.data / f"in{turn}.png", self.data / f"out{turn}.jpg"
            subprocess.run(["sips", "-r", str(turn), *(["-Z", "4000"] if turn == 270 else []), ROOT / "tests/page.png", "--out", photo], capture_output=True, check=True)
            r = subprocess.run([ROOT / "bin/deskshot", "--webcam", "--file", photo, out], capture_output=True, text=True, env={**self.env, "MATHLEET_DATA": str(self.data / str(turn))})
            self.assertEqual(r.returncode, 0, r.stderr)
            # The page is taller than wide, so any other shape means it's on its side or part of it is missing.
            return self.shape(out)
        with ThreadPoolExecutor(4) as pool:
            for turn, shape in zip((0, 90, 180, 270), pool.map(sent, (0, 90, 180, 270))):
                with self.subTest(turn): self.assertLess(shape, 0.95)

    def test_webcam_sees_the_room(self):
        """REQ-128: a webcam also sees a printed shirt, a chair with a logo and a face, and the light washes out the writing. The notebook is saved and nothing else."""
        def sent(photo, *face):
            out = self.data / f"{photo}{len(face) and face[1]}.jpg"
            r = subprocess.run([ROOT / "bin/deskshot", "--webcam", *(("--face", *map(str, face)) if face else ()), "--file", ROOT / f"tests/webcam-{photo}.png", out],
                               capture_output=True, text=True, env={**self.env, "MATHLEET_DATA": str(out.with_suffix(""))}, timeout=60)
            return out, r
        for name, face in (("no face", ()), ("a face above the page", (0.38, 0.75, 0.14, 0.25))):
            with self.subTest(name):
                out, r = sent("faint", *face)
                self.assertEqual(r.returncode, 0, r.stderr)
                _, rows, w, size = self.bitmap(out)
                pixels = [row[x:x + 3] for row in rows[::8] for x in range(0, w * size, 8 * size)]
                self.assertGreater(sum(min(p) > 200 for p in pixels) / len(pixels), 0.6, "mostly the notebook")
                self.assertFalse([p for p in pixels if p[2] > 110 and p[1] < 60], "nothing of the red chair")
        with self.subTest("a face over the page"):
            out, r = sent("faint", 0.35, 0.3, 0.14, 0.2)
            self.assertEqual((r.returncode, out.exists()), (7, False), r.stdout)
        with self.subTest("no page"):
            out, r = sent("no-page")
            self.assertEqual((r.returncode, out.exists()), (7, False), r.stdout)
            self.assertIn("page", r.stderr)

    def test_webcam(self):
        """A double tap is answered when a webcam sees the page sideways, even in the half of the picture where Desk View would see a shirt."""
        (self.data / "voice").write_text("off\n")
        photo, folder = self.data / "side.png", self.data / "desk"
        subprocess.run(["sips", "-r", "90", ROOT / "tests/page.png", "--out", photo], capture_output=True, check=True)
        folder.mkdir()
        lines = "".join(f"{t / 30} 0.4 {0.62 + (0.03 * abs(math.sin(math.pi * (t / 30 - 8) / 0.3)) if 8 < t / 30 < 8.6 else 0)}\n" if 7 < t / 30 < 9.6 else f"{t / 30}\n" for t in range(15 * 30))
        r = subprocess.run([ROOT / "bin/deskshot", "--webcam", "--tap", "--stay", "--again", "--rehearse", photo, folder], input=lines, capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("taken by: a double tap", (folder / "1.txt").read_text())
        self.assertLess(self.shape(folder / "1.jpg"), 1)   # upright: the page itself is 920 by 940

    def test_choose_camera(self):
        """A camera that isn't connected is never swapped for another one, and a wrong name changes nothing."""
        r = subprocess.run([ROOT / "bin/deskshot", "--camera", "No Such Camera"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.data / "camera").exists())
        (self.data / "camera").write_text("gone-id\nMy Phone\n")
        r = subprocess.run([ROOT / "bin/deskshot", "--camera"], capture_output=True, text=True, env=self.env)
        self.assertNotIn("in use", r.stdout)
        subprocess.run([ROOT / "bin/deskshot", "--camera", "auto"], capture_output=True, env=self.env, check=True)
        self.assertFalse((self.data / "camera").exists())


class FilmLog(Case):
    """Tuning: finger logs from a film, and comparing the taps that two cameras saw. The films are drawn and the hands are made up."""
    def film(self, seconds, fingers, *, rows=None):
        """Left half of the picture is paper, right half is a dark desk."""
        bmp, wide, high = self.data / "desk.bmp", 640, 360
        line = b"\xe6\xe6\xe6" * (wide // 2) + b"\x28\x28\x28" * (wide // 2)
        bmp.write_bytes(b"BM" + (54 + len(line) * high).to_bytes(4, "little") + bytes(4) + (54).to_bytes(4, "little") + (40).to_bytes(4, "little")
                        + wide.to_bytes(4, "little") + high.to_bytes(4, "little") + (1).to_bytes(2, "little") + (24).to_bytes(2, "little") + bytes(24) + line * high)
        subprocess.run(["swiftc", ROOT / "tests/draw_film.swift", "-o", self.data / "draw"], check=True, capture_output=True, timeout=120)
        subprocess.run([self.data / "draw", bmp, self.data / "desk.mp4", str(seconds), str(wide), str(high)], check=True, capture_output=True, timeout=60)
        clock = self.data / "frames.txt"
        if rows: clock.write_text("".join(clock.read_text().splitlines(True)[:rows]))
        (self.data / "fingers").write_text("".join(f"{t / 60} " + " ".join(map(str, fingers(t / 60) or ())) + "\n" for t in range(seconds * 60)))
        r = subprocess.run([ROOT / "bin/deskshot", "--film", self.data / "desk.mp4", self.data / "film.txt", "--fingers", self.data / "fingers"],
                           env=self.env, capture_output=True, text=True, timeout=90)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout, (self.data / "film.txt").read_text().splitlines()

    @staticmethod
    def taps(*starts):
        """Double taps at (seconds, x)."""
        def at(t):
            for start, x in starts:
                if start - 0.8 < t < start + 1.6: return x, 0.3 + (0.03 * abs(math.sin(math.pi * (t - start) / 0.3)) if start < t < start + 0.6 else 0)
        return at

    def test_film(self):
        """Every frame gets a row in clock time, taps count on paper only, and tune_taps.py reads the log and finds the same taps."""
        import tune_taps
        said, log = self.film(14, self.taps((2, 0.25), (6, 0.75), (10, 0.25)))
        clock = [float(line.split()[1]) for line in (self.data / "frames.txt").read_text().splitlines()]
        frames = [tune_taps.parse(line, "live") for line in log if not line.startswith("#")]
        self.assertEqual(len(frames), len(clock))
        self.assertTrue(all(abs(t - want) < 0.001 for (t, _), want in zip(frames, clock)))
        self.assertNotIn("warning", said)
        seen = [line.split() for line in log if line.startswith("# gesture ")]
        self.assertEqual([g[3] for g in seen], ["tap", "tap"])
        for g, start in zip(seen, (2, 10)):
            self.assertTrue(start < float(g[2]) - clock[0] < start + 2.5, g)
            self.assertAlmostEqual(float(g[4]), 0.25, delta=0.01)
        replayed = [e[0] for e in tune_taps.replay(frames, up=None) if e[0] - clock[0] < 5 or e[0] - clock[0] > 9]
        self.assertEqual(replayed, [float(g[2]) for g in seen])

    def test_stopped_film(self):
        """Filming that was stopped leaves fewer clock rows than frames. Every frame is still read, and it says so."""
        said, log = self.film(3, lambda t: None, rows=60)
        times = [float(line) for line in log if not line.startswith("#")]
        self.assertGreater(len(times), 85)
        self.assertIn("warning: frames.txt has 60 rows", said)
        self.assertAlmostEqual(times[-1], 1_800_000_000 + 3, delta=0.05)

    def test_film_needs(self):
        (self.data / "none.mkv").write_text("no film")
        def run(*args): return subprocess.run([ROOT / "bin/deskshot", "--film", *args], env=self.env, capture_output=True, text=True, timeout=30)
        r = run(self.data / "none.mkv", self.data / "out.txt")
        self.assertEqual(r.returncode, 2)
        self.assertIn("04-qa.md", r.stderr)
        self.assertIn("already exists", run(self.data / "none.mkv", self.data / "none.mkv").stderr)
        self.assertNotIn("NSApplication", (ROOT / "camera/Film.swift").read_text(), "no window opens")

    def test_compare(self):
        """One tap seen by both, one by each alone, one by neither, one false, and one while the Mac wasn't looking. The clocks differ by 1.2 s."""
        def log(name, start, gestures, gap=(0, 0)):
            rows = [(t / 30, f"{start + t / 30}") for t in range(60 * 30) if not gap[0] < t / 30 < gap[1]]
            rows += [(t + 0.01, f"# received tap {start + t}\n# gesture {start + t + 1.1} {end}") for t, end in gestures]
            path = self.data / name
            path.write_text("".join(row + "\n" for _, row in sorted(rows)))
            return path
        mac = log("mac.txt", 5000, [(10, "saved"), (20, "refused"), (40, "saved")], gap=(48, 53))
        film = log("film.txt", 1_800_000_001.2, [(10, "tap 0.5 0.5"), (30, "tap 0.5 0.5"), (50, "tap 0.5 0.5")])
        meant = self.data / "meant.txt"
        meant.write_text("".join(f"{1_800_000_000 + t} number {n}\n" for n, t in enumerate((10, 20, 30, 35, 50), 1)))
        out = self.run_("tests/compare_taps.py", mac, film, "--meant", meant, "--mac-clock", str(1_800_000_000 - 5000))
        self.assertIn("Mac: 2 of 5 meant taps seen, 2 missed, 1 while not looking, 1 false", out)
        self.assertIn("Film: 3 of 5 meant taps seen, 2 missed, 0 while not looking, 0 false", out)
        self.assertIn("seen (refused)", out)
        self.assertIn("Seen by both: 1. Only the Mac: 2. Only the film: 2. Neither: 1.", out)
        self.assertIn("+1.20 s", out)
        # Without a list, and with the clock worked out from when the log was last written.
        end = 1_800_000_000 + 1799 / 30
        os.utime(mac, (end, end))
        out = self.run_("tests/compare_taps.py", mac, film)
        self.assertIn("Seen by both: 1. Only the Mac: 2. Only the film: 2. Neither: 0.", out)
        self.assertIn("the log's last change", out)
        self.assertIn("don't overlap", subprocess.run([sys.executable, ROOT / "tests/compare_taps.py", mac, film, "--mac-clock", "0"], capture_output=True, text=True).stderr)

    def test_decode_times(self):
        """Frames that are stored out of order keep their display times in the .mp4."""
        with patch.dict(sys.modules, {"av": types.ModuleType("av")}):
            from mkv_to_mp4 import decode_times
        shown = [0, 133, 66, 33, 100, 200, 166]
        times = decode_times(shown)
        self.assertTrue(all(d <= s for d, s in zip(times, shown)))
        self.assertTrue(all(a < b for a, b in zip(times, times[1:])))
        self.assertEqual(decode_times([0, 33, 67]), [0, 33, 67])


class RealDesk(Case):
    """REQ-101/117. Drawn Desk View scene: two leaves low in the raw frame, no person."""
    def setUp(self):
        super().setUp()
        (self.data / "voice").write_text("off\n")
        self.folder = self.data / "desk"
        self.folder.mkdir()
        self.log = self.data / "tap.log"

    def tapping(self, x, y, start=1):
        # Stop sending tips after the second touch. The detector waits 0.3 s for a departing hand.
        rows = []
        for i in range(50):
            t = (i - 30) / 30
            bob = 0.03 * abs(math.sin(math.pi * t / 0.3)) if 0 < t < 0.6 else 0
            rows.append(f"{start + t:.4f} {x} {y + bob:.4f}\n")
        return "".join(rows)

    def frames(self, start, stop):
        return "".join(f"{i / 30:.4f}\n" for i in range(round(30 * start), round(30 * stop)))

    def working(self, start, stop):
        """A hand lying still on the page."""
        return "".join(f"{i / 30:.4f} 0.45 0.30\n" for i in range(round(30 * start), round(30 * stop)))

    def rehearse(self, photo, rows, *more):
        r = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", *more, "--rehearse", ROOT / "tests" / photo,
                            "--tap-log", self.log, self.folder], input=rows, env=self.env, text=True, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def decisions(self, *expected):
        # Frame rows contain only numbers. The final comment for a gesture has two times, scores and a decision code.
        decision = re.compile(r"\b(save(?:d)?|take|taken|refuse(?:d)?|reject(?:ed)?|no_photo)\b", re.I)
        lines = [s for s in self.log.read_text().splitlines() if s.startswith("#") and decision.search(s)]
        self.assertEqual(len(lines), len(expected), lines)
        for line, want in zip(lines, expected):
            self.assertRegex(decision.search(line)[0].lower(), r"^(sav|tak)" if want == "save" else r"^(refus|reject|no_photo)")
            self.assertRegex(line, r"^#[-+\w\s.:=,]*$", "no paths or student messages in a gesture record")
            self.assertGreaterEqual(len(re.findall(r"(?<!\w)[-+]?\d+(?:\.\d+)?(?!\w)", line)), 3, line)

    def saved_page(self, left):
        self.assertEqual([p.name for p in self.folder.glob("[0-9]*.txt")], ["1.txt"])
        self.assertIn("taken by: a double tap", (self.folder / "1.txt").read_text())
        refused = self.folder / "refused.txt"
        self.assertFalse(refused.exists() and refused.read_text(), "a saved gesture was also refused")
        # Read actual JPEG pixels, not just the crop dimensions. The room is violet, the desk ochre,
        # and only the left leaf has green equations. Allow JPEG bleed at the outline, not a corner of desk.
        bmp = self.data / "saved.bmp"
        subprocess.run(["sips", "-Z", "640", "-s", "format", "bmp", self.folder / "1.jpg", "--out", bmp], capture_output=True, check=True)
        raw = bmp.read_bytes()
        at, w, h, bits = (int.from_bytes(raw[a:b], "little", signed=True) for a, b in ((10, 14), (18, 22), (22, 26), (28, 30)))
        self.assertIn(bits, (24, 32))
        stride = (w * bits + 31) // 32 * 4
        outside = ink = 0
        for y in range(abs(h)):
            for x in range(w):
                i = at + y * stride + x * (bits // 8)
                b, g, r = raw[i:i + 3]
                outside += (b > r + 42 and b > g + 42) or (r > b + 48 and g > b + 24)
                ink += (g > r + 17 and g > b + 12) if left else (r < 150 and abs(r - g) < 4 and 15 < b - r < 40)
        self.assertLess(outside, w * abs(h) * 0.005, "room or bare desk in the saved page")
        self.assertGreater(ink, 20, "writing on the tapped leaf must survive")
        self.decisions("save")

    def bitmap(self, photo, *options):
        bmp = self.data / "pixels.bmp"
        subprocess.run(["sips", *options, "-s", "format", "bmp", photo, "--out", bmp], check=True, capture_output=True)
        raw = bmp.read_bytes()
        at, w, h, bits = (int.from_bytes(raw[a:b], "little", signed=True) for a, b in ((10, 14), (18, 22), (22, 26), (28, 30)))
        self.assertIn(bits, (24, 32))
        stride = (w * bits + 31) // 32 * 4
        rows = [raw[at+i*stride:at+(i+1)*stride] for i in range(abs(h))]
        return raw[:at], rows[::-1] if h > 0 else rows, bits // 8, h > 0

    def drawn_scene(self, sheets, desk=(175, 82, 38), pen=False, writing=True, faded_edge=False):
        # Paste the public fixture's equations on sheets of different colors and positions.
        # Sheet coordinates are top-down; colors are BMP's blue, green, red.
        header, source, depth, bottom_up = self.bitmap(ROOT / "tests/page.png")
        def pixel(bgr): return bytes(bgr) + b"\xff" * (depth - 3)
        rows = [bytearray(pixel(desk) * 1440) for _ in source]
        for x, y, w, h, shear, paper in sheets:
            tint = [bytes(min(255, v * c // 250) for v in range(256)) for c in paper]
            for j in range(h):
                # Keep the size of the writing relative to the width, even on a short sheet.
                src = source[70 + min(939, j * 920 // w)]
                gray = bytes(src[(260 + i * 920 // w) * depth] for i in range(w))
                strip = bytearray(pixel(paper) * w)
                if writing:
                    for c in range(3): strip[c::depth] = gray.translate(tint[c])
                if faded_edge and j >= 570:   # the last equation is beyond the visible paper edge
                    strip = b"".join(pixel((22, 92, 26) if v < 155 else desk) for v in gray)
                left = x + j * shear // h
                rows[y+j][left*depth:(left+w)*depth] = strip
        if pen:   # a dark vertical stroke covers the gutter except for a short bridge at the bottom
            for row in rows[864:1030]: row[674*depth:691*depth] = pixel((35, 30, 29)) * 17
        photo = self.data / "scene.bmp"
        photo.write_bytes(header + b"".join(rows[::-1] if bottom_up else rows))
        return photo

    def captured_pixels(self, photo, x, y, webcam=False):
        rows = self.tapping(x, y) + self.frames(1.67, 10)
        if webcam:
            r = subprocess.run([ROOT / "bin/deskshot", "--webcam", "--tap", "--stay", "--again", "--rehearse", photo,
                                self.folder], input=rows, env=self.env, text=True, capture_output=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
        else: self.rehearse(photo, rows)
        self.assertTrue((self.folder / "1.jpg").exists(), (self.folder / "view.txt").read_text())
        _, rows, depth, _ = self.bitmap(self.folder / "1.jpg", "-Z", "400")
        return [tuple(row[i:i+3]) for row in rows[::2] for i in range(0, len(row)-depth+1, 2*depth)]

    def test_lines(self):
        out = subprocess.run([ROOT / "bin/deskshot", "--lines"], capture_output=True, text=True, check=True).stdout
        kinds = {}
        for row in out.splitlines():
            kind, line = row.split("\t")
            kinds.setdefault(kind, []).append(line)
        self.assertEqual(set(kinds), {"check", "part", "beside", "unseen", "wait", "hello", "found"})
        self.assertGreaterEqual(len(set(kinds["check"])), 10)
        for kind, lines in kinds.items():
            half = len(lines) // 2
            self.assertEqual(len(set(lines[:half])), half, "all are heard before one comes back")
            self.assertEqual(set(lines[:half]), set(lines[half:]))
            self.assertTrue(all(a != b for a, b in zip(lines, lines[1:])), kind)
            for line in lines:
                self.assertLessEqual(len(line.split()), 17, line)
                self.assertNotRegex(line.lower(), r"\b(right answer|correct|wrong|mistake|messy|handwriting)\b", "nothing is judged yet, and nobody is teased")
        source = (ROOT / "camera/Director.swift").read_text()
        self.assertIn('lastWhy == "beside" ? Talk.beside.next()', source, "a refused tap is answered out loud")

    def test_touch_on_the_laptop(self):
        # Typing lands below the picture. With desk showing between the page and the laptop, that is no tap.
        ys = [.15, .10, .05, -.02] + [-.05] * 4 + [-.02, .01, .01, -.02] + [-.05] * 5 + [0, .05, .15]
        rows = self.frames(0, 5) + "".join(f"{5 + k / 30:.4f} 0.5 {y}\n" for k, y in enumerate(ys)) + self.frames(5.8, 12)
        self.rehearse("low-notebook.png", rows)
        self.assertNotIn("# received", self.log.read_text())
        self.assertEqual((self.folder / "refused.txt").read_text(), "")
        # The same touch counts when the page itself runs out of the picture there.
        cut = self.data / "cut.png"
        subprocess.run(["sips", "-c", "1260", "1920", "--cropOffset", "0", "0", ROOT / "tests/low-notebook.png",
                        "--out", cut], check=True, capture_output=True)
        self.folder = self.data / "again"
        self.folder.mkdir()
        self.rehearse(cut, rows)
        self.assertEqual(self.log.read_text().count("# received"), 1)

    def test_framing_words(self):
        # One short spoken correction, in the physical direction that reveals more paper.
        source = (ROOT / "camera/Director.swift").read_text()
        self.assertIn('"Tilt the screen down a little, or slide your page toward you."', source)
        self.assertIn("That's good, I can see your page now.", source)

    def test_bottom_cut_without_a_hand(self):
        # Remove the near edge of the drawn notebook. Ava should not need a tap to notice.
        cut = self.data / "cut.png"
        subprocess.run(["sips", "-c", "1260", "1920", "--cropOffset", "0", "0", ROOT / "tests/low-notebook.png",
                        "--out", cut], check=True, capture_output=True)
        self.rehearse(cut, self.frames(0, 10))
        self.assertEqual((self.folder / "view.txt").read_text().strip(),
                         "Bottom edge cut off. Tilt the screen down a little, or slide your page toward you.")
        self.assertEqual(re.findall(r"^# framing \S+ (\d+)$", self.log.read_text(), re.M), ["1"])

    def test_waiting_at_bottom_edge(self):
        # A visible notebook, then repeated low tips without a gesture, then hands away.
        rows = self.frames(0, 4)
        rows += "".join(f"{i / 30:.4f} 0.45 0.003\n" for i in range(120, 300))
        self.rehearse("low-notebook.png", rows + self.frames(10, 18))
        events = re.findall(r"^# framing \S+ (\d+)$", self.log.read_text(), re.M)
        self.assertEqual(events, ["2", "0"], "one edge warning and one recovery")
        self.assertEqual((self.folder / "view.txt").read_text().strip(), "whole")
        self.assertFalse(list(self.folder.glob("*.jpg")))

    def test_no_page_advice_while_working(self):
        # Hands come and go at the bottom while writing. The window may show advice, but Ava says nothing.
        rows = self.frames(0, 4)
        for start in (4, 14, 24):
            rows += "".join(f"{i / 30:.4f} 0.45 0.003\n" for i in range(start * 30, start * 30 + 90)) + self.frames(start + 3, start + 10)
        self.rehearse("low-notebook.png", rows)
        self.assertIn("# framing", self.log.read_text())
        self.assertNotIn("said framing", self.log.read_text())
        self.assertEqual((self.folder / "view.txt").read_text().strip(), "whole")

    def test_read_ahead(self):
        # A pause with new writing keeps one picture, without a word. The same page again keeps none, and a hand on the page means wait.
        self.rehearse("low-notebook.png", self.working(0, 1) + self.frames(1, 8) + self.working(8, 9) + self.frames(9, 17), "--ahead", "2")
        early = self.folder / "ahead"
        self.assertEqual(sorted(p.name for p in early.glob("[0-9]*")), ["1.jpg", "1.txt"])
        self.assertEqual((early / "1.jpg").stat().st_mode & 0o777, 0o600)
        self.assertIn("nobody asked", (early / "1.txt").read_text())
        self.assertFalse(list(self.folder.glob("[0-9]*")), "nobody tapped")
        self.assertNotIn("said framing", self.log.read_text())

    def test_read_ahead_needs_paper(self):
        """REQ-123: a dark shirt with light printing has an outline and words, but it is no page. Dim light and a shadow across the page don't matter."""
        rows, ahead = self.working(0, 1) + self.frames(1, 17), self.folder / "ahead"
        self.rehearse("printed-cloth.png", rows, "--ahead", "2")
        self.assertIn("# read ahead refused", self.log.read_text(), "the picture has to get as far as this check")
        self.assertFalse(list(ahead.glob("[0-9]*")))
        bmp = self.data / "page.bmp"
        subprocess.run(["sips", "-s", "format", "bmp", ROOT / "tests/low-notebook.png", "--out", bmp], check=True, capture_output=True)
        raw = bmp.read_bytes()
        at, wide, high, bits = (abs(int.from_bytes(raw[a:b], "little", signed=True)) for a, b in ((10, 14), (18, 22), (22, 26), (28, 30)))
        stride, middle = (wide * bits + 31) // 32 * 4, wide // 2 * (bits // 8)
        def darker(light, start):
            table, rows = bytes(int(v * light) for v in range(256)), (raw[at + y * stride:at + (y + 1) * stride] for y in range(high))
            return raw[:at] + b"".join(r[:start] + r[start:].translate(table) for r in rows)
        for name, photo in (("dim", darker(0.2, 0)), ("shadow", darker(0.3, middle))):
            with self.subTest(name):
                self.folder = self.data / name
                self.folder.mkdir()
                (self.data / f"{name}.bmp").write_bytes(photo)
                self.rehearse(self.data / f"{name}.bmp", rows, "--ahead", "2")
                self.assertTrue((self.folder / "ahead/1.jpg").exists(), self.log.read_text())

    def test_read_ahead_sees_another_page(self):
        other = self.data / "other.png"
        subprocess.run(["sips", "-f", "horizontal", ROOT / "tests/low-notebook.png", "--out", other], check=True, capture_output=True)
        self.rehearse("low-notebook.png", self.working(0, 1) + self.frames(1, 8) + f"page {other}\n" + self.working(8, 9) + self.frames(9, 18), "--ahead", "2")
        self.assertEqual(sorted(p.name for p in (self.folder / "ahead").glob("[0-9]*.jpg")), ["1.jpg", "2.jpg"])

    def test_no_picture_without_writing(self):
        # The page looks different, but no hand was on it: the notebook only shifted.
        other = self.data / "other.png"
        subprocess.run(["sips", "-f", "horizontal", ROOT / "tests/low-notebook.png", "--out", other], check=True, capture_output=True)
        self.rehearse("low-notebook.png", self.working(0, 1) + self.frames(1, 8) + f"page {other}\n" + self.frames(8, 17), "--ahead", "2")
        self.assertEqual([p.name for p in (self.folder / "ahead").glob("[0-9]*.jpg")], ["1.jpg"])

    def test_no_picture_after_the_keyboard(self):
        self.rehearse("low-notebook.png", "".join(r + "pointer\n" for r in self.working(0, 1).splitlines(True)) + self.frames(1, 10), "--ahead", "2")
        self.assertFalse(list((self.folder / "ahead").glob("[0-9]*")))

    def test_read_ahead_waits_for_the_hand(self):
        self.rehearse("low-notebook.png", "".join(f"{i / 30:.4f} 0.45 0.30\n" for i in range(12 * 30)), "--ahead", "2")
        self.assertFalse(list((self.folder / "ahead").glob("[0-9]*")))

    def test_trackpad_is_no_tap(self):
        # The same two touches, near the laptop: with the trackpad in use nothing happens, without it they count as before.
        taps = self.tapping(0.32, 0.08)
        self.rehearse("low-notebook.png", "".join(r + "pointer\n" for r in taps.splitlines(True)) + self.frames(1.67, 8))
        self.assertNotIn("# received tap", self.log.read_text())
        self.assertIn("# laptop", self.log.read_text())
        self.assertFalse(list(self.folder.glob("[0-9]*")))
        self.assertEqual((self.folder / "refused.txt").read_text(), "")

    def test_same_touch_without_trackpad(self):
        self.rehearse("low-notebook.png", self.tapping(0.32, 0.08) + self.frames(1.67, 8))
        self.assertIn("# received tap", self.log.read_text())

    def test_tap_right_after_the_trackpad(self):
        # Higher up on the page a tap counts, also when the pointer moved a moment ago.
        self.rehearse("low-notebook.png", "".join(r + "pointer\n" for r in self.tapping(0.32, 0.18).splitlines(True)) + self.frames(1.67, 8))
        self.decisions("save")

    def test_no_reading_ahead_unless_asked(self):
        self.rehearse("low-notebook.png", self.frames(0, 10))
        self.assertFalse((self.folder / "ahead").exists())

    def test_quiet_while_checking(self):
        # After capture the camera is waiting again, but the coach is still reading.
        (self.data / "checking.json").write_text(json.dumps({"shot": "desk/1", "stage": "checking"}))
        rows = self.tapping(0.32, 0.18) + self.frames(1.67, 9)
        rows += "".join(f"{i / 30:.4f} 0.45 0.003\n" for i in range(270, 450))
        self.rehearse("low-notebook.png", rows)
        self.decisions("save")
        self.assertNotIn("# framing", self.log.read_text())

    def test_working_without_visible_paper(self):
        rows = self.frames(0, 4) + "".join(f"{i / 30:.4f} 0.45 0.40\n" for i in range(120, 330))
        self.rehearse("bare-desk.png", rows)
        self.assertEqual(re.findall(r"^# framing \S+ (\d+)$", self.log.read_text(), re.M), ["1"])
        self.assertIn("Tilt the screen down a little, or slide your page toward you.", (self.folder / "view.txt").read_text())

    def test_tilted_webcam(self):
        photo = self.drawn_scene([(160, 70, 920, 940, 220, (250, 250, 250))])
        pixels = self.captured_pixels(photo, 0.45, 0.45, webcam=True)
        desk = sum(b > r + 55 and b > g + 40 for b, g, r in pixels)
        self.assertLess(desk, len(pixels) * 0.02, "blue desk in the corners of the saved page")
        self.assertGreater(sum(max(p) < 130 for p in pixels), 50, "writing missing")

    def test_webcam_writing_beyond_edge(self):
        photo = self.drawn_scene([(160, 70, 920, 940, 160, (250, 250, 250))], desk=(231, 200, 163), faded_edge=True)
        pixels = self.captured_pixels(photo, 0.42, 0.58, webcam=True)
        self.assertGreater(sum(g > b + 22 and g > r + 22 for b, g, r in pixels), 10,
                           "green steps beyond the detected edge were clipped")

    def test_webcam_tap_with_a_shirt_in_view(self):
        """REQ-128: a double tap on the faint notebook saves it, and a gesture with only the shirt and the chair in view saves nothing."""
        pixels = self.captured_pixels(ROOT / "tests/webcam-faint.png", 0.5, 0.2, webcam=True)
        self.assertGreater(sum(min(p) > 200 for p in pixels) / len(pixels), 0.6, "mostly the notebook")
        self.assertFalse([p for p in pixels if p[2] > 110 and p[1] < 60], "nothing of the red chair")
        self.folder = self.data / "no-page"
        self.folder.mkdir()
        with self.assertRaises(AssertionError): self.captured_pixels(ROOT / "tests/webcam-no-page.png", 0.45, 0.55, webcam=True)
        self.assertFalse(list(self.folder.glob("[0-9]*.jpg")))

    def test_offset_neighbor(self):
        photo = self.drawn_scene([(224, 864, 460, 200, 0, (250, 250, 250)),
                                  (684, 696, 460, 200, 0, (135, 235, 245))])
        pixels = self.captured_pixels(photo, 0.32, 0.11)
        self.assertLess(sum(g > b + 45 and r > b + 45 for b, g, r in pixels), len(pixels) * 0.01,
                        "yellow neighbor retained across the short contact")
        self.assertGreater(sum(max(p) < 130 for p in pixels), 50)

    def test_tap_across_offset_seam(self):
        # Half-height contact between two neutral sheets. The only seam cue is brightness.
        photo = self.drawn_scene([(224, 864, 464, 200, 0, (250, 250, 250)),
                                  (688, 760, 460, 200, 0, (180, 180, 180))])
        pixels = self.captured_pixels(photo, 0.65, 0.21)
        self.assertGreater(sum(140 < min(p) and max(p) < 215 for p in pixels), len(pixels) * 0.85)

    def test_pen_across_gutter(self):
        photo = self.drawn_scene([(224, 864, 460, 200, 0, (250, 250, 250)),
                                  (684, 864, 460, 200, 0, (135, 235, 245))], pen=True)
        pixels = self.captured_pixels(photo, 0.32, 0.11)
        self.assertGreater(sum(g > b + 45 and r > b + 45 for b, g, r in pixels), len(pixels) * 0.2,
                           "a dark pen in an aligned spread discarded the far leaf")

    def test_blue_page_on_gray(self):
        photo = self.drawn_scene([(300, 716, 660, 324, 0, (250, 194, 158))], desk=(195, 195, 195))
        pixels = self.captured_pixels(photo, 0.40, 0.18)
        self.assertGreater(sum(b > r + 45 for b, g, r in pixels), len(pixels) * 0.7)
        self.assertGreater(sum(max(p) < 130 for p in pixels), 50)

    def test_pink_page_on_white(self):
        photo = self.drawn_scene([(300, 716, 660, 324, 0, (187, 162, 250))], desk=(248, 248, 248))
        pixels = self.captured_pixels(photo, 0.40, 0.18)
        self.assertGreater(sum(r > g + 45 for b, g, r in pixels), len(pixels) * 0.7)
        self.assertGreater(sum(max(p) < 130 for p in pixels), 50)

    def test_unmarked_blue_rectangle(self):
        # The same corners and colors as the written page, without the corroborating lines.
        photo = self.drawn_scene([(300, 716, 660, 324, 0, (250, 194, 158))], desk=(195, 195, 195), writing=False)
        self.rehearse(photo, self.tapping(0.40, 0.18) + self.frames(1.67, 10))
        self.assertFalse(list(self.folder.glob("*.jpg")))
        self.decisions("refuse")

    def test_photo_by_the_clock(self):
        """A recording session gets a photo without a tap, and one that finds no page doesn't stop the camera from seeing the next tap."""
        def run(scene, x, y, *mode):
            folder = self.data / scene.stem
            folder.mkdir()
            (folder / "take").touch()
            later = [line.split(" ", 1) for line in self.tapping(x, y).splitlines()]
            rows = self.frames(0, 7) + "".join(f"{7 + float(t):.4f} {p}\n" for t, p in later) + self.frames(8.67, 16)
            r = subprocess.run([ROOT / "bin/deskshot", *mode, "--tap", "--stay", "--again", "--rehearse", scene, folder],
                               input=rows, env=self.env, text=True, capture_output=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse((folder / "take").exists())
            return [re.search("taken by: (.*)", p.read_text())[1] for p in sorted(folder.glob("[0-9].txt"))], len((folder / "refused.txt").read_text().splitlines())
        page = self.drawn_scene([(160, 70, 920, 940, 0, (250, 250, 250))])
        self.assertEqual(run(page, 0.42, 0.58, "--webcam"), (["the Space bar", "a double tap"], 0))
        self.assertEqual(run(ROOT / "tests/bare-desk.png", 0.42, 0.15), ([], 1))

    def test_open_notebook(self):
        self.rehearse("low-notebook.png", self.tapping(0.32, 0.18) + self.frames(1.67, 9))
        self.saved_page(left=True)
        self.assertEqual((self.folder / "view.txt").read_text().splitlines(), ["whole"])

    def test_shaded_top_edge(self):
        # The writing faces the student, so the top of the right leaf is near the bottom of the raw frame.
        self.rehearse("low-notebook.png", self.tapping(0.67, 0.073) + self.frames(1.67, 9))
        self.saved_page(left=False)

    def test_low_touch_with_live_paper_check(self):
        # --tap-test bypasses looksLikePaper. Put the left leaf under t4's real y=0.017 touch.
        low = self.data / "low.png"
        subprocess.run(["sips", "-c", "1360", "1920", "--cropOffset", "0", "0", ROOT / "tests/low-notebook.png", "--out", low],
                       check=True, capture_output=True)
        rows = self.frames(0, 1.33)
        for line in (ROOT / "tests/t4.txt").read_text().splitlines():
            t, *tips = map(float, line.split())
            if 109.35 <= t <= 110.31:
                # Rehearsal accepts one hand; the pointing index reaches farther than the resting one.
                i = max(range(0, len(tips), 4), key=lambda k: tips[k + 2])
                rows += f"{t - 108:.4f} {tips[i]} {tips[i + 1]}\n"
        self.rehearse(low, rows + self.frames(2.33, 10))
        self.saved_page(left=True)

    def test_bad_frame_after_good(self):
        # Shift the notebook sideways between reads so a hand-free drawing doesn't settle for
        # 0.35 s and finish early. Each pose lasts long enough for a fresh page analysis.
        def crop(name, source, offset):
            dest = self.data / name
            subprocess.run(["sips", "-c", "1440", "1780", "--cropOffset", "0", str(offset), ROOT / "tests" / source,
                            "--out", dest], check=True, capture_output=True)
            return dest
        poses = [crop(f"pose{i}.png", "low-notebook.png", i * 140) for i in range(2)]
        bare = crop("empty.png", "bare-desk.png", 0)
        rows = self.tapping(0.32, 0.18) + "2.0000\n"  # the hand is gone; the double tap is complete
        for i in range(12):
            first = 2 + (1 + i * 8) / 30
            rows += f"page {poses[i % 2]}\n" + self.frames(first, first + 8 / 30)
        # First frame after the old deadline is bare desk. It also overwrites the lighting buffer.
        self.rehearse(poses[0], rows + f"page {bare}\n" + self.frames(5.4, 9))
        self.saved_page(left=True)

    def test_bare_desk(self):
        # First let the finder see a page. Once it is removed, a stale outline must not authorize either tap.
        rows = self.frames(0, 3) + f"page {ROOT / 'tests/bare-desk.png'}\n"
        rows += self.tapping(0.45, 0.19, 4) + self.frames(4.67, 11) + self.tapping(0.45, 0.19, 12) + self.frames(12.67, 20)
        self.rehearse("low-notebook.png", rows)
        self.assertFalse(list(self.folder.glob("*.jpg")) + list(self.folder.glob("[0-9]*.txt")))
        self.assertFalse((self.data / "current-page.jpg").exists())
        messages = (self.folder / "refused.txt").read_text().splitlines()
        self.assertEqual(len(messages), 2, "append once per refused gesture")
        times = []
        for row in messages:
            seconds, advice = row.split("\t")
            times.append(float(seconds))
            self.assertRegex(advice.lower(), r"\b(page|sheet|paper|notebook)\b")
        self.assertLess(times[0], times[1])
        view, = (self.folder / "view.txt").read_text().splitlines()
        self.assertRegex(view.lower(), r"\b(page|sheet|paper|notebook)\b")
        self.decisions("refuse", "refuse")


class Pages(Case):
    def page_js(self, code):
        done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_graph_odd_roots(self):
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('graph/graph.html','utf8');
        eval(src.slice(src.indexOf('const FN'), src.indexOf('const hash')) + `
          for (const [expr,y] of [['x^(1/3)',-2],['x^(2/3)',4],['x^(2/6)',-2],['x^(-1/3)',-.5]])
            assert.ok(Math.abs(parse(expr).f({x:-8})-y) < 1e-12,expr);
          assert.deepEqual(parse('x^(2/3)',true).f({x:[-1,1]}),[0,1]);
          assert.throws(()=>parse('x^(-1/3)',true).f({x:[-1,1]}));
          for (const expr of ['x^0.5','x^(2/4)','a^x','a^(x/3)'])
            assert.ok(Number.isNaN(parse(expr).f({a:-8,x:expr.startsWith('a')?1/3:-8})),expr);
          assert.equal(parse('a^x').f({a:4,x:.5}),2);`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_graph_area(self):
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('graph/graph.html','utf8');
        const $ = value => ({value}), P = {};
        eval(src.slice(src.indexOf('const FN'), src.indexOf('const hash')) +
             src.slice(src.indexOf('const at ='), src.indexOf('function reset')) + `
          assert.equal(bound('x'), null); assert.equal(bound('x^0'), null);
          assert.equal(bound('pi/2'), Math.PI/2);
          for (const [expr,a,b,ok] of [['1/x',-1,2,false],['1/(x-.731)^2',0,1,false],
              ['tan(x)',1,2,false],['1/x',1,2,true],['x^2',2,-1,true]])
            assert.equal(safeRange(expr,a,b), ok, expr);`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_graph_tangent(self):
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('graph/graph.html','utf8');
        const P = {};
        eval(src.slice(src.indexOf('const FN'), src.indexOf('const hash')) +
             src.slice(src.indexOf('const at ='), src.indexOf('function reset')) + `
          const look = (expr, x, width = 12) => tangent(parse(expr).f, x, width);
          for (const [expr,x,m,width] of [['100*x^2',0,0],['100*x^2',.5,100],['x^2',3,6],['10000*x^2',0,0],
              ['x^3',0,0],['x^2+1000000',1,2],['sin(50*x)',0,50],['cos(1000*x)',0,0],['exp(x)',2,Math.exp(2)],['1/x',.001,-1e6],
              ['ln(x)',.001,1000],['sqrt(x)',.0001,50],['x*abs(x)',0,0],['abs(x)^1.5',0,0],['abs(x-2)',2.001,1],['abs(x-2)',1.999,-1],
              ['x^(1/3)',1,1/3],['floor(x)',.3,0],['7',0,0],['x/1000',0,.001],['(x+100000000)-100000000',0,1],
              ['tan(x)',1.57,1/Math.cos(1.57)**2],['x^2',0,0,100000],['100*x^2',1e-16,0]]) {
            const t = look(expr, x, width);
            assert.ok(t && Math.abs(t.slope-m) <= .0005+.001*Math.abs(m), expr+' at '+x+': '+JSON.stringify(t));
          }
          for (const [expr,x] of [['abs(x)/1000',0],['abs(x)/1000',1e-16],['abs(x)/1000+100*x^2',0],['abs(x)',0],['abs(x-2)',2],['abs(x)+x',0],
              ['abs(x)/1000+1000',0],['abs(sin(x))',Math.PI],['sqrt(x^2)',0],['x^(2/3)',0],['sqrt(abs(x))',0],['floor(x)',1],['floor(x)',0]])
            assert.match(look(expr,x)?.why || '', /^No single slope/, expr+' at '+x+': '+JSON.stringify(look(expr,x)));
          for (const [expr,x] of [['x^(1/3)',0],['x^(3/5)',0],['(x-1)^(1/3)',1],['0-x^(1/3)',0]])
            assert.match(look(expr,x)?.why || '', /vertical tangent/, expr+': '+JSON.stringify(look(expr,x)));
          for (const [expr,x] of [['sqrt(x)',0],['asin(x)',1],['sqrt(1-x^2)',-1],['ln(x)',0],['1/x',0]])
            assert.equal(look(expr,x), null, expr);
          assert.match(look('abs(x)^1.02',0)?.why || '', /unclear/);
          assert.match(look('x^2',50000,.001)?.why || '', /unclear/);   // rounding hides the slope at this zoom`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_graph_area_confirmation(self):
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('graph/graph.html','utf8');
        const P={}, $=id=>({checked:true,value:id==='a'?'0':'2'}), X=x=>x,Y=y=>y,css=()=>'';
        const g=new Proxy({}, {get:()=>()=>{}});
        eval(src.slice(src.indexOf('const FN'),src.indexOf('const hash')) +
             src.slice(src.indexOf('const at ='),src.indexOf('function reset')) + `
          function area(expr) {
            const texts=[expr], first=parse(expr).f, out=[];
            ${src.slice(src.indexOf('  if (first && $("areaOn")'),src.indexOf('  fs.forEach((f, i)'))}
            return out[0];
          }
          assert.doesNotMatch(area('cos(1000*pi*x)'),/≈/);
          assert.equal(area('x^2'),'Signed area ≈ 2.667');`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_collapse_values(self):
        self.page_js('''const assert = require('assert/strict');
        const src = require('fs').readFileSync('modes/modes.html','utf8');
        eval(src.slice(src.indexOf('let st='), src.indexOf('const EX=')) + `
          st.val={x:fr(3),y:fr(4),p:false};
          for (const [expr,logic,result] of [['x',false,'3'],['xy',false,'12'],['p',true,'F']]) {
            const tree=parse(expr,st.val); assert.equal(tree.logic,logic,expr);
            collapse(tree,st.val); assert.equal(show(tree.v),result);
          }`);''')

    def collapse_check(self, checks):
        self.page_js('''const assert=require('assert/strict'), nodes={}, $=id=>nodes[id]??={setAttribute(){}};
        const keep=()=>{}, esc=x=>x, src=require('fs').readFileSync('modes/modes.html','utf8');
        eval(src.slice(src.indexOf('let st='), src.indexOf('/* ---------- substitute')) + `
          st.ask=true;
          function open(expr){st.ex=expr;st.i=0;drawC()}
          ''' + checks + '`);')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_collapse_large_products(self):
        self.collapse_check('''for(const expr of ['100000001/100000000-100000000/99999999',
              '6004799503160663/3-4003199668773775/2']) {
            open(expr);assert.match($('msg').textContent,/too big/);assert.equal($('gform').hidden,true);
          }
          open('101/100-100/99');assert.equal(show(lines.at(-2).v),'−1/9900');''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_collapse_zero_power(self):
        self.collapse_check('''for(const expr of ['0^0','(1-1)^(2-2)']) {
            open(expr);assert.match($('msg').textContent,/no value/);assert.equal($('gform').hidden,true);
          }
          for(const [expr,want] of [['0^2','0'],['2^0','1']]) {
            open(expr);assert.equal($('gform').hidden,false);assert.equal(show(lines[0].v),want);
          }''')

    def test_series_equality_condition(self):
        cards = json.loads((ROOT / "facet/library.json").read_text())
        for name, center in [("taylor", "at a"), ("maclaurin", "at 0")]:
            when = cards[name]["when"].lower()
            self.assertIn("derivatives " + center, when)
            self.assertIn("remainder", when)
            self.assertIn("at x", when)
            self.assertIn("tends to zero", when)

    def test_chain_rule_guidance(self):
        useful = self.made(self.example("check"))["useful"]
        self.assertIn("chain rule", useful["why"].lower())
        self.assertIn("inside", useful["when"].lower())

    def test_graph_trace_control(self):
        graph = (ROOT / "graph/graph.html").read_text()
        canvas = re.search(r'<canvas\b[^>]*>', graph)[0]
        self.assertIn('tabindex="0"', canvas)
        self.assertIn('role="slider"', canvas)
        self.assertIn('aria-describedby="hint"', canvas)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_flashcard_review_target(self):
        self.page_js(r'''const assert=require('assert/strict');
        const src=require('fs').readFileSync('home/home.html','utf8');
        const link=(_,href)=>({href,setAttribute(){}}), location={};
        let view, target;
        const show=name=>view=name, $=id=>({scrollIntoView(){target=id}}), scrollTo=()=>{};
        eval(src.slice(src.indexOf('function suggested()'),src.indexOf('  const words = (x, first)')) +
          `return go({cards:1,do:'Review',url:'#practice'},'').href;} location.hash=suggested();` +
          src.slice(src.indexOf('const PLACES'),src.indexOf('function show(name)')) +
          src.slice(src.indexOf('function fromHash()'),src.indexOf('addEventListener("hashchange"')) +
          `fromHash(); assert.equal(view,'practice'); assert.equal(target,'quick');`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_modes_tab_address(self):
        self.page_js('''const assert = require('assert/strict');
        const src = require('fs').readFileSync('modes/modes.html','utf8');
        const location = {hash:'#collapse=x&x=3'}, history = {replaceState:(_,__,hash)=>location.hash=hash};
        const $ = () => ({querySelectorAll:()=>[]}), keep = () => {}, st = {m:'collapse'};
        eval(src.slice(src.indexOf('function mode('), src.indexOf("$('tabs').onclick")) + `
          mode(); assert.equal(location.hash,'#collapse=x&x=3');
          st.m='sym'; mode(true); assert.equal(location.hash,'#symbols');
          st.m='map'; mode(true); assert.equal(location.hash,'#map');`);''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_facet_graph_link(self):
        page = self.made(self.example("check"))
        self.page_js('''const assert = require('assert/strict'), fs = require('fs');
        const src = fs.readFileSync('facet/page.js','utf8'), a = {}, $ = () => a;
        const L = {graph: %s};
        for (const protocol of ['http:', 'file:']) {
          const location = new URL(protocol === 'http:' ? 'http://localhost/data/lessons/p.html' : %s);
          eval(src.slice(src.indexOf('if (L.graph) {'),src.indexOf('$(' + '"geometry").innerHTML')));
          const link = new URL(a.href,location);
          assert.equal(link.pathname, protocol === 'http:' ? '/graph/graph.html' : %s);
          assert.deepEqual(new URLSearchParams(link.hash.slice(1)).getAll('f'), ['(3*x+1)^2','3*x+1']);
        }''' % (json.dumps(page["graph"]), json.dumps((self.data.resolve() / "lessons/p.html").as_uri()),
                 json.dumps((ROOT / "graph/graph.html").as_uri().split("file://")[1])))

    def test_builders(self):
        quiz = {"title": "Q", "items": [{"id": "a", "kind": "find", "problem": "</script>", "lines": ["1", "2"], "wrong": 2, "fix": "f", "why": "w"}]}
        path = self.data / "q.json"
        path.write_text(json.dumps(quiz))
        self.run_("quiz/make_quiz.py", str(path))
        self.assertEqual((self.data / "quizzes/q.html").read_text().count("</script>"), 3)   # the page's own three, and none from the quiz
        quiz["items"][0]["wrong"] = 3
        path.write_text(json.dumps(quiz))
        self.run_("quiz/make_quiz.py", str(path), ok=False)

    def test_quiz_progress_names(self):
        base = self.quiz_server()
        for name, ok in [("Unit_1", True), ("A" * 75, True), ("a" * 76, False), ("two words", False), ("name.part", False)]:
            path = self.data / (name + ".json")
            q = dict(id="sum", kind="choose", problem="1+1", choices=["2", "3"], right=1, why="Two.")
            path.write_text(json.dumps(dict(title="Sum", items=[q])))
            self.run_("quiz/make_quiz.py", str(path), ok=ok)
            if ok:
                with urllib.request.urlopen(f"{base}/data/quizzes/{name}.html") as r:
                    self.assertIn(f'"quiz-{name}"'.encode(), r.read())
                url = f"{base}/progress/quiz-{name}"
                saved = {"answers": [dict(id="sum", at=123, ok=True, sure=True, pick=1)]}
                with urllib.request.urlopen(urllib.request.Request(url, json.dumps(saved).encode(), {"X-MathLeet":"1"})) as r:
                    self.assertEqual(r.status, 204)
                with urllib.request.urlopen(url) as r:
                    self.assertEqual(json.load(r), saved)
            else:
                self.assertFalse((self.data / "quizzes" / path.with_suffix(".html").name).exists())

    def test_reserved_progress_names(self):
        quiz = dict(title="Sum", items=[dict(id="step1-1", kind="choose", ask="Which sum?", problem="1+2",
                                            choices=["3", "4"], right=1, why="Three.")])
        drill = dict(title="Copy", definitions=[dict(term="sum", html="Add")], chunks=[dict(name="sum", cue="Add", html="3")],
                     cards=[{"id": "s", "from": "key", "front": "1+2", "back": "3"}])
        for builder, folder, doc, names in [
            ("quiz/make_quiz.py", "quizzes", quiz, ["plan-chain-rule"]),
            ("drill/make_drill.py", "drills", drill, ["quiz-sums", "minds", "algebra-rewrites", "givens", "modes", "unsure",
                                                      "camera", "flip", "duckfly", "music", "cards"]),
        ]:
            (self.data / folder).mkdir()
            for name in names:
                with self.subTest(name=name):
                    source = self.data / folder / f"{name}.json"
                    source.write_text(json.dumps(doc))
                    page = source.with_suffix(".html")
                    page.write_text("Previously built page")
                    self.run_(builder, str(source), ok=False)
                    self.assertEqual(page.read_text(), "Previously built page")
                    self.assertEqual(json.loads(source.read_text()), doc)

    def test_drill_chunk_names(self):
        chunks = [dict(name="double", cue=f"Double {n}.", html=str(2*n)) for n in (2, 9)]
        path = self.data / "double.json"
        path.write_text(json.dumps(dict(title="Copy", definitions=[dict(term="double", html="Multiply by two")], chunks=chunks,
                                        cards=[{"id": "d", "from": "key", "front": "Double three?", "back": "Six."}])))
        self.run_("drill/make_drill.py", str(path), ok=False)
        self.assertFalse((self.data / "drills/double.html").exists())

    def test_external_builder_sources(self):
        q = dict(id="a", kind="choose", ask="Which sum?", problem="$1+2$", choices=["3", "4"], right=1, why="Three.")
        drill = dict(title="Copy", definitions=[dict(term="d", html="Double")], chunks=[dict(name="d", cue="Double two", html="4")], cards=[{"id": "d", "from": "key", "front": "Double two?", "back": "4"}])
        for builder, folder, doc in [("quiz/make_quiz.py", "quizzes", dict(title="Sum", items=[q])), ("drill/make_drill.py", "drills", drill)]:
            with self.subTest(builder=builder):
                path = self.data / "external.json"
                path.write_text(json.dumps(doc))
                self.run_(builder, str(path))
                kept = self.data / folder / path.name
                self.assertEqual(json.loads(kept.read_text()), doc)
                html = kept.with_suffix(".html").read_bytes()
                path.write_text(json.dumps({**doc, "title": "Other"}))
                self.run_(builder, str(path), ok=False)
                self.assertEqual(json.loads(kept.read_text()), doc)
                self.assertEqual(kept.with_suffix(".html").read_bytes(), html)
        (self.data / "progress").mkdir()
        (self.data / "progress/quiz-external.json").write_text(json.dumps({"answers": [dict(id="a", ok=False, sure=True, at=time.time()*1000)]}))
        self.assertIn("ready     $1+2$", self.run_("quiz/weekly.py", "--list"))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_quiz_retries_unsaved_answer(self):
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('quiz/template.html', 'utf8').match(/<script type="module"[^>]*>([\s\S]*?)<\/script>/)[1];
        const elements = {}, element = () => ({children:[], dataset:{}, setAttribute(){}, focus(){},
          replaceChildren(...kids){this.children=kids;}});
        global.document = {getElementById:id=>elements[id] ||= element(), createElement:element, querySelector:()=>({content:"my-folder"})};
        document.getElementById('data').textContent = JSON.stringify({name:'quiz-q',title:'Sum',items:[
          {id:'q',kind:'choose',problem:'1+2',choices:['3','4'],right:1,why:'Three.'}]});
        global.location = {protocol:'http:'};
        global.localStorage = {getItem:()=>JSON.stringify({answers:[{id:'stale'}]})};
        const listeners = {}, posts = []; let retry, online = false;
        global.addEventListener = (name, fn) => listeners[name] = fn;
        global.removeEventListener = name => delete listeners[name];
        global.setTimeout = fn => { retry = fn; };
        global.fetch = async (_, opts) => {
          if (!opts) return {ok:true,json:async()=>({answers:[{id:'previous'}]})};
          posts.push(JSON.parse(opts.body)); return {ok:online};
        };
        (async()=>{
          await new (Object.getPrototypeOf(async()=>{}).constructor)(src)();
          elements.options.children[0].onclick(); elements.sure.onclick({target:{dataset:{sure:'yes'}}});
          const tick = () => new Promise(resolve=>setImmediate(resolve)); await tick();
          assert.match(Object.values(elements).map(e=>e.textContent).join(' '), /keep this tab open/i);
          assert.equal(typeof listeners.beforeunload,'function');
          online = true; retry(); await tick();
          assert.equal(posts.length,2); assert.deepEqual(posts[0],posts[1]);
          assert.deepEqual(posts[1].answers.map(a=>a.id),['q']);
          assert.equal(listeners.beforeunload,undefined);
        })().catch(e=>{console.error(e);process.exitCode=1;});''')

    def test_open_quiz_keeps_its_folder(self):
        pw = Path.home() / "pw/node_modules/playwright"
        if not (shutil.which("node") and pw.is_dir() and os.environ.get("PLAYWRIGHT_BROWSERS_PATH")):
            self.skipTest("no local Playwright browser")
        path = self.data / "sum.json"
        path.write_text(json.dumps(dict(title="Sum", items=[dict(id="s", kind="choose", problem="1+2", choices=["3","4"], right=1, why="Three.")])))
        self.run_("quiz/make_quiz.py", str(path))
        other = self.data / "other"
        other.mkdir()
        script = r"""const [pw, mine, other] = process.argv.slice(1), assert = require('assert/strict');
        (async () => { const browser = await require(pw).chromium.launch(); try {
          const p = await browser.newPage(), key = '/progress/quiz-sum';
          await p.goto(mine+'/data/quizzes/sum.html'); let server = other;
          await p.route('**'+key, async r => r.fulfill({response:await r.fetch({url:server+key})}));
          await p.locator('#options button').first().click(); const response = p.waitForResponse(r=>r.url().endsWith(key));
          await p.click('[data-sure=yes]'); assert.equal((await response).status(),409);
          assert.deepEqual(await (await fetch(other+key)).json(),{}); server = mine;
          await p.waitForFunction(()=>!document.querySelector('#saveStatus').textContent);
          assert.deepEqual((await (await fetch(mine+key)).json()).answers.map(a=>a.id),['s']);
        } finally { await browser.close(); } })().catch(e=>{console.error(e);process.exitCode=1});"""
        r = subprocess.run(["node", "-e", script, str(pw), self.quiz_server(), self.quiz_server(other)], capture_output=True, text=True, timeout=50)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_method_pick_says_if_the_answer_was_seen(self):
        """REQ-209: the mixed set and the lesson save whether the right way to go was shown before it was picked."""
        self.page_js(r"""const assert = require('assert/strict');
        const src = require('fs').readFileSync('plan/template.html', 'utf8').match(/<script type="module"[^>]*>([\s\S]*?)<\/script>/)[1];
        let ids, made, server = {}, page;
        const element = () => { const e = {children:[], dataset:{}, style:{}, setAttribute(){}, focus(){}, scrollIntoView(){}, getBoundingClientRect:()=>({top:0}),
          querySelectorAll:()=>[], classList:{add(){},toggle(){}}, append(...kids){this.children.push(...kids);}, replaceChildren(...kids){this.children=kids;}}; made.push(e); return e; };
        global.document = {getElementById:id=>ids[id] ||= element(), createElement:element, querySelector:element};
        global.location = {protocol:'http:', hash:''}; global.addEventListener = global.removeEventListener = () => {};
        global.fetch = async (url, opts) => { if (opts) server[url] = JSON.parse(opts.body); return {ok:true, json:async()=>structuredClone(server[url] || {})}; };
        const tick = () => new Promise(r=>setTimeout(r, 5));
        const open = async p => { page = p; ids = {}; made = []; document.body = element(); document.getElementById('data').textContent = JSON.stringify(p);
          await new (Object.getPrototypeOf(async()=>{}).constructor)(src)(); await tick(); };
        const press = async text => { made.findLast(e=>e.innerHTML === text || e.children[0] === text).onclick(); await tick(); };
        const picks = () => server['/progress/' + page.name].answers.filter(a=>a.id === 'm').map(a=>[a.ok, a.seen]);
        const q = (id, kind) => ({id, kind, ask:'Which?', problem:'1+2', choices:[id+' yes',id+' no'], right:1, why:'Three.'});
        const mixed = {name:'quiz-plan-mix', kind:'mixed', chapter:1, topic:'Mixed', items:[{section:'1.1', title:'Sums', skill:'sum', problem:'1+2', method:q('m','method'), solve:q('s','choose')}]};
        const lesson = {name:'quiz-plan-sum', kind:'steps', topic:'Sum', skill:'sum', goal:'add', steps:[{title:'One',idea:'Add',example:['3'],check:[q('step1-1','choose')]}], paper:['1'], final:[q('m','method')]};
        (async()=>{
          await open(mixed); await press('m no'); await press('s yes'); await press('Try it again'); await press('m yes');
          assert.deepEqual(picks(), [[false,false],[true,true]]);
          await press('See how it went'); await press('Another round, in a new order'); await press('m yes');
          assert.deepEqual(picks().at(-1), [true,false]);
          server = {}; await open(mixed); await press('m no'); await open(mixed); await press('Try it again'); await press('m yes');   // loaded again in between
          assert.deepEqual(picks(), [[false,false],[true,true]]);
          assert.ok(!('seen' in {...server['/progress/quiz-plan-mix'].answers.find(a=>a.id === 's')}));
          await open(lesson); await press('m no'); await open(lesson); await press('Try it again'); await press('m yes');
          assert.deepEqual(picks(), [[false,false],[true,true]]);
        })().catch(e=>{console.error(e);process.exitCode=1;});""")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_quiz_asks_method_first(self):
        """REQ-209: a weekly quiz can hold the way to go and the answer for one problem. The way to go comes first, however they are shuffled."""
        self.page_js(r"""const assert = require('assert/strict');
        const src = require('fs').readFileSync('quiz/template.html', 'utf8').match(/<script type="module"[^>]*>([\s\S]*?)<\/script>/)[1];
        const body = src.slice(src.indexOf('function start() {'), src.indexOf('function show() {'));
        const item = (id, kind, problem) => ({id, kind, problem}), Q = {items:[item('s','choose','1+2'), item('m','method','1+2'), item('o','find','5'), item('p','choose','6')]};
        const deal = new Function('Q', '$', 'show', 'let order, at, round;' + body + 'start(); return order;'), seen = new Set();
        for (let i = 0; i < 300; i++) { const ids = deal(Q, () => ({}), () => {}).map(q => q.id); seen.add(ids.join(''));
          assert.equal(new Set(ids).size, 4); assert.ok(ids.indexOf('m') < ids.indexOf('s'), ids.join()); }
        assert.ok(seen.size > 6);""")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_drill_keeps_unsaved_reps(self):
        """REQ-403: what was marked while the server was away is sent when it is back, also after a reload."""
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('drill/template.html', 'utf8').match(/<script type="module"[^>]*>([\s\S]*?)<\/script>/)[1];
        let elements, retry, online = true, server = {}; const kept = {};
        const element = () => ({children:[], dataset:{}, style:{}, setAttribute(){}, append(){}, replaceChildren(...kids){this.children=kids;}});
        global.document = {getElementById:id=>elements[id] ||= element(), createElement:element, querySelector:element, querySelectorAll:()=>[]};
        global.location = {protocol:'http:', hash:''};
        global.localStorage = new Proxy(kept, {get:(o,k)=>({getItem:n=>o[n] ?? null, setItem:(n,v)=>{o[n]=v;}, removeItem:n=>{delete o[n];}})[k]});
        global.addEventListener = () => {}; global.clearTimeout = () => {}; global.setTimeout = fn => { retry = fn; };
        global.fetch = async (_, opts) => {
          if (!online) throw new TypeError('no server');
          if (opts) { const v = JSON.parse(opts.body), reps = {...server.reps};
            for (const k in v.reps) reps[k] = Math.max(reps[k] || 0, v.reps[k]);
            server = {...server, ...v, reps, cards:{...server.cards, ...v.cards}}; }
          return {ok:true, json:async()=>structuredClone(server)};
        };
        const tick = () => new Promise(resolve=>setImmediate(resolve));
        const open = async () => { elements = {}; retry = null; document.getElementById('data').textContent = JSON.stringify({name:'adding',title:'Adding',definitions:[],
          chunks:[{name:'sum',cue:'Add',html:'3'}], cards:[{id:'a',from:'key',front:'1',back:'1'},{id:'b',from:'key',front:'2',back:'2'}]});
          await new (Object.getPrototypeOf(async()=>{}).constructor)(src)(); await tick(); };
        const dots = () => elements.dots.children.filter(e=>e.className === 'on').length, unsent = () => Object.keys(kept).filter(k=>k.startsWith('mathleet:pending:'));
        (async()=>{
          await open(); elements.rep.onclick(); await tick();
          assert.equal(server.reps.sum, 1); assert.equal(elements.saveStatus.textContent, ''); assert.deepEqual(unsent(), []);
          online = false; elements.rep.onclick(); elements.got.onclick(); await tick();
          assert.equal(dots(), 2); assert.match(elements.saveStatus.textContent, /not saved yet/i);
          server.cards.b = {box:3, due:9};   // reviewed in another window
          online = true; await open();       // the server is back, and the page is loaded again
          assert.equal(dots(), 2); assert.equal(server.reps.sum, 2); assert.equal(server.cards.a.box, 1);
          assert.deepEqual(server.cards.b, {box:3, due:9}); assert.deepEqual(unsent(), []);
          online = false; elements.rep.onclick(); await tick(); await open();   // loaded again too early
          assert.equal(dots(), 3); assert.match(elements.saveStatus.textContent, /not saved yet/i);
          online = true; retry(); await tick();
          assert.equal(server.reps.sum, 3); assert.equal(elements.saveStatus.textContent, ''); assert.deepEqual(unsent(), []);
        })().catch(e=>{console.error(e);process.exitCode=1;});''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_rewrites_retry_unsaved_answers(self):
        status = Server.start_server(self)
        src = re.search(rb'<script type="module"[^>]*>(.*?)</script>', status("/rewrites")[1], re.S)[1].decode()
        owner = status("/whoami")[1].decode()
        self.page_js('const src = ' + json.dumps(src) + ', owner = ' + json.dumps(owner) + r''';
          const assert = require('node:assert/strict'), ids = {}, posts = [], listeners = {};
          let retry, fail = true;
          global.document = {getElementById:id=>ids[id] ||= {replaceChildren(){}}};
          global.setTimeout = fn => { retry = fn; };
          global.addEventListener = (name, fn) => listeners[name] = fn;
          global.removeEventListener = name => delete listeners[name];
          global.fetch = async (url, opts) => {
            if (!opts) return {ok:true, json:async()=>({kinds:{}})};
            posts.push(opts); return {ok:!fail};
          };
          (async()=>{
            const save = await new (Object.getPrototypeOf(async()=>{}).constructor)(src + ';return save;')();
            const tick = () => new Promise(resolve=>setImmediate(resolve));
            save({id:'a', at:1}); save({id:'b', at:2}); await tick();
            assert.match(ids.note.textContent, /keep this tab open/i);
            assert.equal(typeof listeners.beforeunload, 'function');
            retry(); await tick(); fail = false; retry(); await tick();
            assert.deepEqual(posts.map(p=>JSON.parse(p.body)), [{id:'a',at:1},{id:'a',at:1},{id:'a',at:1},{id:'b',at:2}]);
            assert.ok(posts.every(p=>p.headers['X-MathLeet-Data'] === owner));
            assert.equal(listeners.beforeunload, undefined); assert.equal(ids.note.textContent, '');
          })().catch(e=>{console.error(e); process.exitCode=1;});''')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_lesson_retries_unsaved_answer(self):
        """REQ-403: a lesson says when an answer isn't saved, and sends it when the server is back."""
        self.page_js(r'''const assert = require('assert/strict');
        const src = require('fs').readFileSync('plan/template.html', 'utf8').match(/<script type="module"[^>]*>([\s\S]*?)<\/script>/)[1];
        const made = [], ids = {}, listeners = {}, server = {}; let online = true, broken = false, lost = false, retry;
        const element = () => { const e = {children:[], dataset:{}, style:{}, setAttribute(){}, focus(){}, scrollIntoView(){}, getBoundingClientRect:()=>({top:0}),
          querySelectorAll:()=>[], classList:{add(){},toggle(){}}, append(...kids){this.children.push(...kids);}, replaceChildren(...kids){this.children=kids;}}; made.push(e); return e; };
        global.document = {getElementById:id=>ids[id] ||= element(), createElement:element, body:element(), querySelector:element};
        const q = (id, right) => ({id, kind:'choose', ask:'Which?', problem:'1+2', choices:[id+' three',id+' four'], right, why:'Three.'});
        document.getElementById('data').textContent = JSON.stringify({name:'quiz-plan-sum', kind:'steps', topic:'Sum', skill:'sum', goal:'add',
          steps:[{title:'One',idea:'Add',example:['3'],check:[q('step1-1',1)]}], paper:['1'], final:[q('final1',1)]});
        global.location = {protocol:'http:', hash:''};
        global.addEventListener = (name, fn) => listeners[name] = fn; global.removeEventListener = name => delete listeners[name];
        global.clearTimeout = () => {}; global.setTimeout = fn => { retry = fn; };
        global.fetch = async (url, opts) => {
          if (!online) throw new TypeError('no server');
          if (opts && broken) return {ok:false, status:500};
          if (opts) server[url] = JSON.parse(opts.body);
          if (opts && lost) throw new TypeError('the reply was lost');
          return {ok:true, json:async()=>structuredClone(server[url] || {})};
        };
        const tick = () => new Promise(resolve=>setTimeout_(resolve, 5)), press = text => made.find(e=>e.innerHTML === text).onclick();
        const said = () => ids.saveStatus?.textContent || '', kept = () => (server['/progress/quiz-plan-sum']?.answers || []).map(a=>a.id);
        (async()=>{
          const rewrites = src.split('\n').find(l=>l.includes('const keep = ')).replace('const keep = ', 'globalThis.keep = ');
          await new (Object.getPrototypeOf(async()=>{}).constructor)(src + rewrites)(); await tick();
          press('step1-1 three'); await tick();
          assert.deepEqual(kept(), ['step1-1']); assert.equal(said(), ''); assert.equal(listeners.beforeunload, undefined);
          for (const fail of [()=>{online=false;}, ()=>{online=true;broken=true;}]) {
            fail(); press('final1 three'); await tick();
            assert.match(said(), /not saved yet/i); assert.equal(typeof listeners.beforeunload, 'function'); assert.deepEqual(kept(), ['step1-1']);
          }
          broken = false; retry(); await tick();
          assert.deepEqual(kept(), ['step1-1','final1','final1']); assert.equal(said(), ''); assert.equal(listeners.beforeunload, undefined);
          // An answer about a rewrite is added to a shared list: once, also when only the reply was lost.
          lost = true; keep({id:'cancel-1', at:1, ok:false}); await tick(); assert.match(said(), /not saved yet/i);
          lost = false; retry(); await tick(); assert.equal(said(), '');
          keep({id:'cancel-1', at:2, ok:true}); await tick();
          assert.deepEqual(server['/progress/algebra-rewrites'].answers.map(a=>a.at), [1,2]);
        })().catch(e=>{console.error(e);process.exitCode=1;});'''.replace("const assert", "const setTimeout_ = setTimeout, assert", 1))

    def test_quiz_question_math(self):
        q = dict(id="sum", kind="choose", ask="What is $1+2$? Use <b> here.", problem="Add.", choices=["3", "4"], right=1, why="Three.")
        path = self.data / "sum.json"
        path.write_text(json.dumps({"title": "Sum", "items": [q]}))
        self.run_("quiz/make_quiz.py", str(path))
        html = (self.data / "quizzes/sum.html").read_text()
        ask = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])["items"][0]["ask"]
        self.assertIn('class="katex"', ask)
        self.assertIn("Use &lt;b&gt; here.", ask)

    def test_find_first_mistake(self):
        q = dict(id="halve", kind="find", problem="Solve 2x + 2 = 10.", lines=["2x = 8", "x = 3", "x + 1 = 4"], fix="x = 4", why="Half of eight is four.")
        for n, (key, lines, ok) in enumerate([(3, q["lines"], False), (2, q["lines"], True),
                (2, ["$2x=8$", "$x=4$"], False), (2, ["2x=8", "x=3", "x+1=5"], False),
                (1, ["2x=7.99999999999999999", "4x=15.99999999999999998"], True)]):
            path = self.data / f"linear-{n}.json"
            path.write_text(json.dumps(dict(title="Find the mistake", items=[dict(q, wrong=key, lines=lines)])))
            self.run_("quiz/make_quiz.py", str(path), ok=ok)
            self.assertEqual((self.data / "quizzes" / path.with_suffix(".html").name).exists(), ok)

    def test_quiz_keys(self):
        path = self.data / "pair.json"
        for choices, right in [(["3", "3"], 1), (["2", "3"], True), (["2", "3"], 1.0)]:
            with self.subTest(choices=choices, right=right):
                q = dict(id="sum", kind="choose", ask="Which sum?", problem="1+1", choices=choices, right=right, why="Add them.")
                path.write_text(json.dumps({"title": "Sum", "items": [q]}))
                self.run_("quiz/make_quiz.py", str(path), ok=False)
                self.assertFalse((self.data / "quizzes/pair.html").exists())

    def made(self, page, name="p", ok=True, *more):
        """Build a Facet page and return what is in it."""
        path = self.data / f"{name}.json"
        path.write_text(json.dumps(page), encoding="utf-8")
        self.run_("facet/make_facet.py", str(path), str(self.data / f"lessons/{name}.html"), *more, ok=ok)
        return self.inside(name) if ok else None

    def inside(self, name):
        return json.loads(re.search(r'id="data">(.*?)</script>', (self.data / f"lessons/{name}.html").read_text(encoding="utf-8"), re.S)[1])

    @staticmethod
    def example(name):
        return json.loads((ROOT / f"facet/examples/{name}.json").read_text(encoding="utf-8"))

    def test_facet_examples(self):
        def build(name):
            self.run_("facet/make_facet.py", f"facet/examples/{name}.json", str(self.data / f"lessons/{name}.html"))
            return self.inside(name)
        names = sorted(p.stem for p in (ROOT / "facet/examples").glob("*.json"))
        with ThreadPoolExecutor(3) as pool:
            pages = dict(zip(names, pool.map(build, names)))
        for name, page in pages.items():
            seen = {**page, "graph": None, "symbols": [{**s, "lean": ""} for s in page["symbols"]], "steps": [{**s, "say": "", "latex": ""} for s in page["steps"]]}
            seen["lean"] = [[line.get("paper"), line.get("means")] for line in page["lean"]["lines"]]
            seen.pop("audio", None)
            self.assertNotRegex(json.dumps(seen), r"\$[^$]*\$", f"{name} shows LaTeX that isn't typeset")
            self.assertIn("katex", page["equation"], name)
            self.assertIn(page["lean"]["checked"], ("ok", "off"), name)
            self.assertTrue(all(s["means"] and s["get"] and s["lean"] for s in page["symbols"]), name)
        self.assertTrue((self.data / "lessons/library.html").exists())
        # Logic is worked out from the inside, and the picture of mod 15 knows it is 3 times 5.
        self.assertEqual([s["verb"] for s in pages["logic"]["steps"][0]["swap"]][:2], ["Plugged in", "Worked out"])
        self.assertEqual(pages["logic"]["steps"][0]["ends"], "F")
        self.assertEqual(sorted(pages["clock"]["visual"]["factors"]), [3, 5])

    def test_served_lesson_voice(self):
        status = Server.start_server(self)
        built = self.made(self.example("tangent"), "tangent")
        self.assertTrue(built["voiceOn"])
        for voice in ("off", "on"):
            self.assertEqual(status("/settings", json.dumps({"set": "voice", "to": voice}).encode(), X_MathLeet="1")[0], 204)
            code, body = status("/data/lessons/tangent.html")
            self.assertEqual(code, 200)
            lesson = json.loads(re.search(rb'id="data">(.*?)</script>', body, re.S)[1])
            self.assertEqual(lesson["voiceOn"], voice == "on")
            self.assertTrue(self.inside("tangent")["voiceOn"])   # the standalone file hasn't changed

    def test_facet_refuses(self):
        page = self.example("factor")
        page["lean"] = {"none": "not needed here"}   # so these don't wait for Lean
        self.made(page, "good")
        def broken(change):
            bad = json.loads(json.dumps(page))
            change(bad)
            self.made(bad, "bad" + str(len(list(self.data.glob("bad*.json")))), ok=False)
        broken(lambda p: p.update(problem="$$\\nonsense{x}$$"))
        broken(lambda p: p["symbols"][0].pop("get"))                                       # how to compute it
        broken(lambda p: p.pop("relations"))
        broken(lambda p: p["visual"]["marks"].pop(0))                                      # a symbol that isn't in the picture, with no reason
        broken(lambda p: p["steps"][3]["swap"].pop("legal"))
        broken(lambda p: p["steps"][3]["swap"].update(after="$$p\\,\\x{(-1-p)} = 2$$"))      # something changed outside the box
        broken(lambda p: p["steps"][1].update(rule="made-up"))

    def test_everything_explained(self):
        # Every equation says where it is used, and a page that hides a change, a use or a stuck point isn't built.
        library, uses = (json.loads((ROOT / f"facet/{n}.json").read_text(encoding="utf-8")) for n in ("library", "uses"))
        self.assertEqual(set(library), set(uses))
        self.assertTrue(all(len(u["where"]) >= 3 and u["big"] and u["without"] for u in uses.values()))
        page = self.example("tangent")
        page["lean"] = {"none": "not needed here"}
        made = self.made(page, "line")
        self.assertEqual((made["ladder"]["start"], made["ladder"]["goal"]), (["f", "a", "x"], ["y"]))
        self.assertEqual([[r["to"] for r in rung] for rung in made["ladder"]["rungs"]], [["fa", "fp"], ["m"], ["y"]])
        self.assertEqual(made["steps"][0]["enter"], ["fa"])
        self.assertEqual(len(made["steps"][3]["changed"]), 3)
        self.assertIn("const TERMS", (self.data / "lessons/line.html").read_text(encoding="utf-8"))   # the colors of jargon
        for n, change in enumerate((lambda p: p.pop("useful"), lambda p: p["steps"][1].pop("swap"), lambda p: p.update(visual={"type": "none", "why": "x"}))):
            bad = json.loads(json.dumps(page))
            change(bad)
            self.made(bad, f"silent{n}", ok=False)
        for n, part in enumerate(("spot", "useful", "lesson")):
            bad = self.example("check")
            bad["lean"] = {"none": "not needed here"}
            bad["work"]["items"][1].pop(part)   # one that holds needs them too
            self.made(bad, f"item{n}", ok=False)

    def test_partial_work_is_not_a_miss(self):
        item = {"math": "$2x+4=12$", "status": "open", "here": True, "lines": [{"math": "$2x=8$", "status": "holds"}]}
        page = {"brief": True, "title": "Check", "problem": item["math"], "answer": {"title": "Check", "html": "This line holds.", "say": "This line holds."}, "work": {"items": [item]}}
        self.made(page, "partial")
        self.assertEqual(json.loads((self.data / "review.json").read_text()), {})
        # Earlier builds kept unfinished work here. Leave the file readable.
        (self.data / "review.json").write_text(json.dumps({item["math"]: {"last": datetime.now().astimezone().isoformat(), "status": "open"}}))
        self.assertEqual(self.run_("quiz/weekly.py", "--list"), "")
        self.assertNotIn("problem 1", self.run_("quiz/myweek.py", "list"))

    def test_weekly_rewrite(self):
        now = int(time.time() * 1000)
        miss = dict(id="cancel-4-if", kind="cancel", ok=False, at=now, verdict="if", chose="if", named=False)
        path = self.data / "progress/algebra-rewrites.json"
        path.parent.mkdir()
        path.write_text(json.dumps({"answers": [miss, miss, dict(miss, id="cancel-7-not", chose="legal"),
                                                dict(miss, id="cancel-6-if", ok=True), dict(miss, id="cancel-5-if", at=now-8*86400000)]}))
        self.assertEqual(self.run_("quiz/weekly.py", "--list").count("ready"), 2)
        name = self.run_("quiz/weekly.py", "--now").strip()
        qs = {q["id"]: q for q in json.loads((self.data / f"quizzes/{name}.json").read_text())["items"]}
        for id_, answer in [("cancel-4-if", r"$x \ne 7$"), ("cancel-7-not", "Not legal")]:
            q = qs["rewrite-" + id_]
            self.assertEqual(q["choices"][q["right"] - 1], answer)

    def test_weekly_question_ids(self):
        items = [dict(id=i, kind="choose", problem="Use 2 and 3.", ask=a, choices=["5", "6", "8"], right=n, why="Use both numbers.")
                 for i, a, n in [("add", "What is their sum?", 1), ("multiply", "What is their product?", 2)]]
        path = self.data / "quizzes/pair.json"
        path.parent.mkdir()
        path.write_text(json.dumps({"title": "Pair", "items": items}))
        progress = self.data / "progress/quiz-pair.json"
        progress.parent.mkdir()
        miss = dict(ok=False, sure=True, pick=3, at=int(time.time() * 1000))
        progress.write_text(json.dumps({"answers": [dict(miss, id=i) for i in ("add", "multiply", "add")]}))
        name = self.run_("quiz/weekly.py", "--now").strip()
        made = json.loads((path.parent / f"{name}.json").read_text())["items"]
        self.assertCountEqual([i["id"] for i in made], ["pair-add", "pair-multiply"])
        (progress.parent / f"quiz-{name}.json").write_text(json.dumps({"answers": [dict(miss, id="pair-add")]}))
        self.assertEqual(self.run_("quiz/weekly.py", "--list").count("ready"), 2)

    def test_weekly_legacy_questions(self):
        path = self.data / "quizzes/atlas.json"
        path.parent.mkdir()
        base = dict(kind="choose", problem="2+3", choices=["5", "6"], why="Two plus three is five.")
        items = [dict(base, id=str(i), right=key) for i, key in enumerate([1.0, True, 1.5, 2])]
        items.append(dict(base, id="empty", right=2, why=""))
        source = json.dumps(dict(title="Atlas", items=items))
        path.write_text(source)
        progress = self.data / "progress/quiz-atlas.json"
        progress.parent.mkdir()
        progress.write_text(json.dumps({"answers": [dict(id=q["id"], ok=False, sure=True,
            at=(time.time()-7*86400)*1000) for q in items]}))
        name = self.run_("quiz/weekly.py").strip()
        made = json.loads((path.parent / f"{name}.json").read_text())["items"]
        self.assertEqual([(q["id"], q["right"]) for q in made], [("atlas-0", 1), ("atlas-3", 2)])
        self.assertIs(type(made[0]["right"]), int)
        self.assertEqual(path.read_text(), source)
        self.assertTrue((path.parent / f"{name}.html").exists())

    def test_weekly_refused_rebuild_keeps_quiz(self):
        path = self.data / "mistakes.jsonl"
        q = dict(kind="choose", ask="Which sum?", problem="1+1", choices=["2", "3"], right=1, why="Two.")
        row = dict(id=1, time=datetime.now().astimezone().isoformat(), problem="Add.", detail="Sum", quiz=q)
        path.write_text(json.dumps(row) + "\n")
        name = self.run_("quiz/weekly.py", "--now").strip()
        pages = [self.data / "quizzes" / (name + ext) for ext in (".json", ".html")]
        before = [p.read_bytes() for p in pages]
        # An earlier version allowed a Boolean key into the log.
        path.write_text(json.dumps({**row, "quiz": {**q, "right": True}}) + "\n")
        self.run_("quiz/weekly.py", "--now", ok=False)
        self.assertEqual([p.read_bytes() for p in pages], before)

    def quiz_server(self, data=None):
        data = data or self.data
        server = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env={**self.env, "MATHLEET_DATA": str(data)})
        self.addCleanup(lambda: (server.terminate(), server.wait()))
        url = data / "server-url"
        for _ in range(100):
            if url.exists() and url.read_text(): return url.read_text()
            time.sleep(.05)
        self.fail("The quiz server did not start")

    def test_resume_weekly_quiz(self):
        pw = Path.home() / "pw/node_modules/playwright"
        if not (shutil.which("node") and pw.is_dir() and os.environ.get("PLAYWRIGHT_BROWSERS_PATH")):
            self.skipTest("no local Playwright browser")
        name = f"week-{date.today()}-early"
        source = self.data / (name + ".json")
        items = [dict(id=str(i), kind="choose", problem=f"{i}+0", choices=[str(i), "10"], right=1, why="Adding zero.") for i in range(3)]
        source.write_text(json.dumps(dict(title="Weekly quiz", items=items)))
        self.run_("quiz/make_quiz.py", str(source))
        script = r"""const [pw, base, name] = process.argv.slice(1), assert = require('assert/strict');
        (async () => { const browser = await require(pw).chromium.launch(); try {
          const page = await browser.newPage({viewport:{width:390,height:800}}), url = base+'/data/quizzes/'+name+'.html';
          const state = async () => (await (await fetch(base+'/state')).json()).week;
          const answer = async () => { await page.locator('#options button').first().click();
            await page.click('[data-sure=yes]'); await page.waitForFunction(()=>!document.querySelector('#saveStatus').textContent); await page.click('#next'); };
          await page.goto(url); await answer(); const second = await page.textContent('#problem');
          assert.equal((await state()).ready,name); await page.goto(base+'/#practice');
          await page.getByRole('link',{name:'Resume the quiz'}).click();
          await page.waitForFunction(()=>document.querySelector('#count')?.textContent); assert.equal(await page.textContent('#count'),'2 of 3');
          assert.equal(await page.textContent('#problem'),second); await answer(); await answer();
          assert.equal((await state()).ready,null); await page.goto(url); await page.locator('#score').waitFor();
          assert.equal(await page.textContent('#score'),'3 of 3 right'); await page.click('#retry');
          await answer(); assert.equal((await state()).ready,name);
        } finally { await browser.close(); } })().catch(e=>{console.error(e);process.exitCode=1});"""
        r = subprocess.run(["node", "-e", script, str(pw), self.quiz_server(), name], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_weekly_quiz(self):
        page = self.example("check")
        page["lean"] = {"none": "not needed here"}
        self.made(page, "check")   # its open line is kept for the quiz
        self.assertEqual([r["status"] for r in json.loads((self.data / "review.json").read_text(encoding="utf-8")).values()], ["recheck"])
        self.assertIn("nothing missed", self.run_("quiz/weekly.py", "--now"))   # nobody wrote a question yet
        self.env["MATHLEET_LOG"] = str(self.data / "mistakes.jsonl")
        self.run_("log/mistakes.py", "add", "--topic", "t", "--problem", "p", "--where", "w", "--detail", "d", "--type", "sign")
        question = {"kind": "choose", "ask": "Which?", "problem": "$x^2$", "choices": ["1", "2"], "right": 2, "why": "w"}
        self.run_("log/mistakes.py", "quiz", "1", json.dumps({**question, "right": 3}), ok=False)
        self.run_("log/mistakes.py", "quiz", "1", json.dumps({**question, "right": True}), ok=False)
        self.run_("log/mistakes.py", "quiz", "1", json.dumps(question))
        self.assertIn("ready", self.run_("quiz/weekly.py", "--list"))
        name = f"week-{date.today()}-early"
        self.assertIn(name, self.run_("quiz/weekly.py", "--now"))
        self.assertIn("katex", (self.data / f"quizzes/{name}.html").read_text(encoding="utf-8"))
        # An answer that was right but unsure comes back too.
        (self.data / "progress").mkdir(exist_ok=True)
        (self.data / f"progress/quiz-{name}.json").write_text(json.dumps({"answers": [{"id": "mistake-1", "ok": True, "sure": False, "at": time.time() * 1000}]}))
        self.assertEqual(self.run_("quiz/weekly.py", "--list").count("ready"), 2)

        # Practice asks for /state. Last Sunday's miss belongs in the automatic quiz, today's does not.
        monday = date.today() - timedelta(days=date.today().weekday())
        sunday = datetime.combine(monday - timedelta(days=1), datetime.min.time()).replace(hour=12).astimezone()
        log = self.data / "mistakes.jsonl"
        previous = {**json.loads(log.read_text()), "id": 2, "time": sunday.isoformat(), "quiz": {**question, "ask": "Last week's question?"}}
        with log.open("a") as f:
            f.write(json.dumps(previous) + "\n")
        server = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(lambda: (server.terminate(), server.wait()))
        url = self.data / "server-url"
        for _ in range(100):
            if url.exists() and url.read_text(): break
            time.sleep(.05)
        with urllib.request.urlopen(url.read_text() + "/state", timeout=10) as response:
            self.assertEqual(json.load(response)["week"]["ready"], f"week-{monday}")
        quiz = self.data / "quizzes" / f"week-{monday}.json"
        self.assertTrue(quiz.with_suffix(".html").is_file())
        self.assertEqual(json.loads(quiz.read_text())["items"], [{**previous["quiz"], "id": "mistake-2"}])

    def test_brief_check(self):
        """A quick check page needs only the lines and hints. The full page is linked once it exists."""
        item = {"math": "$2x = 6$", "status": "recheck", "here": True, "lesson": "whole", "lines": [{"math": "$2x = 6$", "status": "holds"}, {"math": "$x = 4$", "status": "recheck"}],
                "hints": [{"text": "Look at line 2.", "say": "Look at line two."}]}
        page = {"brief": True, "title": "T", "problem": "$2x = 6$", "answer": {"title": "Check", "html": "<p>Line 2</p>", "say": "Line two."}, "work": {"items": [item]}}
        card = self.made(page, "quick")["work"]["html"]
        self.assertIn("show me why", card)
        self.assertNotIn("whole.html", card)
        self.assertIn("Show a hint", card)
        self.assertIn("Every double tap is a new check", card)
        self.assertEqual(len(list((self.data / "cache/voice").glob("*.m4a"))), 1 if self.inside("quick")["audio"] else 0)
        (self.data / "lessons/whole.html").write_text("x")
        self.assertIn('href="whole.html"', self.made(page, "quick")["work"]["html"])
        item["lines"][1]["status"] = "wrong"
        self.made(page, "quick", ok=False)

    def test_open_mistakes(self):
        add = ("log/mistakes.py", "add", "--topic", "t", "--where", "line 2", "--detail", "d", "--type", "sign", "--problem")
        self.run_(*add, "one")
        self.run_(*add, "two")
        self.run_("log/mistakes.py", "fixed", "1")
        self.assertEqual(self.run_("log/mistakes.py", "open"), "2  two  (line 2)\n")

    def test_facet_spot_without_dollars(self):
        page = self.example("check")
        spot = page["work"]["items"][0]["spot"]
        spot["math"] = spot["math"].strip("$")
        card = self.made(page)["work"]["html"]
        formula = re.search(r'class="spot"><strong>It breaks down here</strong>(.*?)<p>', card)[1]
        self.assertIn('class="katex-display"', formula)
        self.assertIn('data-box="1"', formula)
        spot["math"] = r"\unknowncommand{\x{1}}"
        self.made(page, ok=False)

    def test_facet_check(self):
        # A check page shows the lines as written, keeps the fix closed, and explains every symbol and term it uses.
        page = self.example("check")
        page["lean"] = {"none": "not needed here"}
        page["words"] = {"zorn": "a made-up word"}
        made = self.made(page, "p")
        card = made["work"]["html"]
        self.assertEqual(re.findall(r'id="(p\d+)" class="pick [^"]*?(recheck|holds)', card), [("p1", "recheck"), ("p2", "holds")])
        self.assertIn("look here", card)
        self.assertEqual([s.get("status") for s in made["steps"]], ["holds", "recheck"])
        self.assertEqual([bool(s["covered"]) for s in made["steps"]], [False, True])
        self.assertEqual({s["id"]: s["wait"] for s in made["symbols"]}, {"g": 0, "fp": 2, "gp": 2, "dy": 2}, "what a closed step works out waits with it")
        self.assertIn("a made-up word", json.dumps(made["words"]))
        self.assertEqual(card.count('class="hint"'), 2)
        page["steps"].pop()   # a line of theirs that no step confirms
        self.made(page, "q", ok=False)
        page = self.example("check")
        page["work"]["items"][0]["lesson"] = "../f"
        self.made(page, "r", ok=False)


class Duck(Case):
    def test_commands(self):
        # Dr. QuackEvoy must know every command, and only real ones.
        skills = {p.parent.name for p in (ROOT / ".claude/skills").glob("*/SKILL.md")}
        listed = (ROOT / "home/duck.js").read_text(encoding="utf-8").split("const GESTURES")[0]
        self.assertEqual(set(re.findall(r'\["/([a-z-]+)"', listed)), skills)
        made = re.search(r"^COMMANDS := (.*)$", (ROOT / "Makefile").read_text(), re.M)[1].split()
        self.assertEqual(skills - set(made), {"level"})   # level only changes a setting

    # Where the parts of each page are written. The reps and lessons are built from a template and a script.
    SOURCES = {"/": "home/home.html", "/cathedral": "home/cathedral.html", "/modes": "modes/modes.html", "/symbols": "home/symbols.html", "/rewrites": "algebra/rewrites.html", "/move": "algebra/move.html",
               "/myweek": "quiz/myweek.html", "/connect": "home/connect.html", "/cards": "home/cards.html", "/subjects": "home/subjects.html", "/station": "home/station.html", "/missing": "home/missing.html", "/minds": "home/minds.html", "/facet": "facet/waiting.html",
               "/data/lessons/library.html": "facet/template.html", "/data/lessons/*": "facet/template.html", "/data/plans/*": "plan/template.html", "/data/drills/*": "drill/template.html", "/data/quizzes/*": "quiz/template.html", "/graph/graph.html": "graph/graph.html"}

    def test_guide(self):
        """He can explain every page, and every part that he points at is on it (REQ-443, REQ-444)."""
        guide = json.loads((ROOT / "home/guide.json").read_text(encoding="utf-8"))
        server = (ROOT / "app/server.py").read_text(encoding="utf-8")
        for path in json.loads(re.search(r"^HOME = (\{.*\})$", server, re.M)[1]):
            self.assertIn(path, {p["path"] for p in guide["pages"]}, "a page without an explanation in home/guide.json")
        plain = set()
        for p in guide["pages"]:
            self.assertNotIn(p["path"], plain, f"{p['name']} never shows: the one before it takes every case")
            if not {"when", "view", "hash"} & set(p):
                plain.add(p["path"])
            self.assertTrue(p["steps"], p["name"])
        views = {p["view"] for p in guide["pages"] if "view" in p}
        self.assertEqual(views, set(re.findall(r'data-view="(\w+)"', (ROOT / "home/home.html").read_text(encoding="utf-8"))))
        self.assertEqual({p["path"] for p in guide["pages"]}, set(self.SOURCES))
        for where, steps in [*((p["path"], [p, *p["steps"]]) for p in guide["pages"]), ("/", guide["tour"])]:
            page = (ROOT / self.SOURCES[where]).read_text(encoding="utf-8")
            for s in steps:
                for part in ("say", "why"):
                    self.assertRegex(s[part], r"^[A-Z“].*[.!?]$", where)
                at = s.get("at") or s.get("when") or ""
                if at.startswith("#") and at != "#duckhome":
                    name = at[1:]
                    self.assertTrue(re.search(rf'id="{name}"|\.id = "{name}"|card\("{name}"', page), f"{where} has no {at}")
                elif at.startswith("="):
                    self.assertIn(at[1:].removesuffix(" 1"), page, where)
        for s in guide["tour"]:
            self.assertRegex(s["go"], r"^/#(home|learn|practice|lookup|me)$")

    def test_on_every_page(self):
        """One duck on each page, and the page's own rules let him in (REQ-442)."""
        status = Server.start_server(self, 20)
        for kind, name in (("lessons", "tangent"),):
            self.run_("facet/make_facet.py", f"facet/examples/{name}.json", str(self.data / kind / f"{name}.html"))
        server = (ROOT / "app/server.py").read_text(encoding="utf-8")
        for path in [*json.loads(re.search(r"^HOME = (\{.*\})$", server, re.M)[1]), "/facet", "/graph/graph.html", "/data/lessons/tangent.html", "/algebra/1.1"]:
            code, page = status(path)
            self.assertEqual(code, 200, path)
            self.assertEqual(page.count(b'src="/duck.js"'), 1, path)
            nonce = re.search(rb'<script nonce="([^"]*)" src="/duck.js">', page)[1]
            if path == "/graph/graph.html":
                self.assertIn(b"connect-src 'self'; script-src 'self' 'unsafe-inline'", page)
            else:
                self.assertGreater(len(nonce), 8, path)
                self.assertGreater(page.count(b'nonce="' + nonce + b'"'), 1, f"{path}: the page's own scripts carry another nonce")
        self.assertEqual(status("/guide.json")[1], (ROOT / "home/guide.json").read_bytes())

    def test_question(self):
        """A typed question goes to a Claude without tools, with the words on the page and nothing from data/ (REQ-445)."""
        Server.stand_ins(self, claude=f'cat > "{self.data}/asked"; [ -e "{self.data}/broken" ] && exit 1; echo " A sign is a promise. "')
        status = Server.start_server(self, 20)
        ask = lambda **v: status("/duck", json.dumps(v).encode(), X_MathLeet="1")
        self.assertEqual(status("/duck", b'{"question":"hi"}')[0], 403)
        for bad in ({}, {"question": "  "}, {"question": 3}):
            self.assertEqual(ask(**bad)[0], 400, bad)
        self.assertEqual(status("/duck", b"[]", X_MathLeet="1")[0], 400)
        self.assertFalse((self.data / "claude-called").exists())
        code, said = ask(question="What is a sign?", words="x" * 9000, before=[["Who are you?", "A duck."], 7], talk="last", about="signs")
        self.assertEqual((code, json.loads(said)), (200, {"answer": "A sign is a promise."}))
        asked, called = (self.data / "asked").read_text(), (self.data / "claude-called").read_text()
        for part in ("What is a sign?", "Who are you?", "A duck."):
            self.assertIn(part, asked)
        self.assertNotIn("x" * 6001, asked)
        self.assertIn("--tools  --strict-mcp-config --setting-sources  --no-session-persistence", called)
        for part in ("Solve a problem that is on the page", "Say the reasons first", "/stuck", "double tap"):
            self.assertIn(part, called)
        self.assertNotRegex(called, r"\{(ORDER|KNOWN)\}")
        (self.data / "broken").touch()
        code, _ = ask(question="And now?")
        self.assertEqual(code, 503)


class Progress(Case):
    def test_unopened_finds(self):
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        solved = {str(i): {"skill": "linear equations", "first": "2026-01-01T12:00:00"} for i in range(81)}
        (self.data / "solved.json").write_text(json.dumps(solved))
        study = xp.summary(self.data)
        self.assertEqual((study["total"], study["level"]), (3340, 8))
        self.assertCountEqual([f["key"] for f in study["finds"]], ["solved:" + k for k in solved])
        self.assertEqual(len(study["finds"]) + study["level"] - 1, 88)

    def test_xp_repeated_hour(self):
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        solved = {"b": {"first": "2026-11-01T01:05:00-05:00", "skill": "sums"},
                  "a": {"first": "2026-11-01T01:55:00-04:00", "skill": "sums"}}
        (self.data / "solved.json").write_text(json.dumps(solved))
        self.assertEqual([(r["key"], r["xp"], r["what"]) for r in xp.events(self.data)],
                         [("solved:a", 100, "New type: sums"), ("solved:b", 70, "Right again: sums")])

    def test_xp(self):
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        self.assertEqual(xp.same("7) $x^2 + 1$"), xp.same("$x^2+1$"))
        self.assertNotEqual(xp.same("$x^2$"), xp.same("$x^3$"))
        day = lambda n, hour=12: (datetime(2030, 1, 9, hour) - timedelta(n)).astimezone()   # a Wednesday
        ms = lambda n, hour=12: day(n, hour).timestamp() * 1000
        (self.data / "progress").mkdir(parents=True, exist_ok=True)
        rows = [("a", 9, "limits"), ("b", 1, "limits"), ("c", 0, "limits"), ("d", 0, "area")]
        (self.data / "solved.json").write_text(json.dumps({k: {"first": day(n).isoformat(), "skill": s, "math": k, "lesson": None} for k, n, s in rows}))
        (self.data / "mistakes.jsonl").write_text(json.dumps({"id": 1, "topic": "limits", "fixed": day(0).isoformat()}) + "\n" + json.dumps({"id": 2, "topic": "limits", "fixed": None}) + "\n")
        answer = lambda n, hour, ok: {"id": "q", "at": ms(n, hour), "ok": ok, "sure": True}
        (self.data / "progress/quiz-one.json").write_text(json.dumps({"answers": [answer(2, 9, False), answer(2, 10, True), answer(2, 11, True), answer(0, 9, True)]}))
        (self.data / "progress/drill.json").write_text(json.dumps({"times": {"x": [{"at": ms(0, 8) + i, "ok": True, "peeked": i == 0} for i in range(40)]}}))
        (self.data / "progress/minds.json").write_text(json.dumps({"team": []}))   # the game never earns XP
        found = xp.summary(self.data, date(2030, 1, 9))
        self.assertEqual(found["total"], 100 + 70 + 50 + 100 + 30 + 20 + 5 + 30)
        self.assertEqual((found["level"], found["from"], found["to"]), (3, 300, 600))
        self.assertEqual([found["right"][k]["total"] for k in ("week", "before", "month")], [5, 1, 6])

    def test_helper(self):
        """A helper gets its own copy and is told to leave the camera alone; its work and the main folder stay apart."""
        main, stub = self.data / "main", self.data / "stub"
        stub.mkdir(parents=True)
        (main / "app").mkdir(parents=True)
        (main / "home").mkdir()
        shutil.copy(ROOT / "app/helper.sh", main / "app")
        for name in ("study.py", "coach.py"):
            shutil.copy(ROOT / "home" / name, main / "home")
        (main / "Makefile").write_text("build:\n\t@true\n")
        (stub / "claude").write_text('#!/bin/sh\necho "in $PWD as $BEADS_ACTOR"\n')
        (stub / "claude").chmod(0o755)
        env = {**self.env, "PATH": f"{stub}:{os.environ['PATH']}", "MATHLEET_DATA": str(self.data / "none")}
        def do(*args, cwd=main, code=0):
            r = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout
        git = ("git", "-c", "user.name=T", "-c", "user.email=t@example.com")
        do("git", "init", "-q", "-b", "main")
        do("git", "add", ".")
        do(*git, "commit", "-qm", "one")
        copy = main.parent / "main-helper"
        out = do("app/helper.sh")
        self.assertIn("main-helper as helper", out)
        brief = do(sys.executable, "home/study.py", "brief", cwd=copy)
        self.assertIn("do NOT start the desk camera", brief)
        self.assertNotIn("Desk camera: read", brief)
        self.assertIn("You are not the MathLeet coach", do(sys.executable, "home/study.py", "brief"))
        do("git", "worktree", "add", "-q", "-b", "study", "../main-study")       # another version of the program is no helper
        self.assertIn("You are not the MathLeet coach", do(sys.executable, "home/study.py", "brief", cwd=main.parent / "main-study"))
        env["MATHLEET_COACH"] = "1"   # a helper that the coach's own window started is still a helper
        self.assertIn("You are a MathLeet helper", do(sys.executable, "home/study.py", "brief", cwd=copy))
        self.assertIn("You are the MathLeet coach", do(sys.executable, "home/study.py", "brief", cwd=main.parent / "main-study"))
        del env["MATHLEET_COACH"]
        (main / "new").write_text("x")
        do("git", "add", ".")
        do(*git, "commit", "-qm", "two")
        self.assertIn("up to date", do("app/helper.sh"))
        self.assertTrue((copy / "new").exists())
        (copy / "mine").write_text("not saved yet")
        self.assertIn("work of its own", do("app/helper.sh"))
        self.assertTrue((copy / "mine").exists())
        self.assertFalse((main / "mine").exists())
        do("app/helper.sh", cwd=copy, code=1)
        do("app/helper.sh", "../bad", code=1)
        (main.parent / "main-notes").mkdir()
        do("app/helper.sh", "notes", code=1)          # somebody else's folder is left alone

    def test_who_coaches(self):
        """The session of app/run.sh is told to coach and nothing else. Any other one leaves the camera alone, and keeps the app's tasks."""
        main, stub = self.data / "main", self.data / "stub"
        for folder in (stub, main / "home", main / ".beads"):
            folder.mkdir(parents=True)
        for name in ("study.py", "coach.py"):
            shutil.copy(ROOT / "home" / name, main / "home")
        (stub / "bd").write_text("""#!/bin/sh\necho '[{"id": "t-1", "title": "Build a thing"}]'\n""")
        (stub / "bd").chmod(0o755)
        plain = {k: v for k, v in os.environ.items() if k not in ("MATHLEET_DATA", "MATHLEET_COACH", "MATHLEET_ROLE")}   # main has its own data folder
        def do(*args, bd=True, **more):
            path = f"{stub}:{os.environ['PATH']}" if bd else "/usr/bin:/bin"
            return subprocess.run([sys.executable, *args], cwd=main, env={**plain, "PATH": path, **more}, capture_output=True, text=True, check=True).stdout
        do("home/study.py", "remember", "likes pictures")
        coach = do("home/study.py", "brief", MATHLEET_COACH="1")
        for text in ("Desk camera: read", "plan/ask.py wait` in the background", "bd create", "likes pictures"):
            self.assertIn(text, coach)
        for text in ("t-1", "bd ready", "not the MathLeet coach"):
            self.assertNotIn(text, coach)
        student = do("home/study.py", "brief", bd=False, MATHLEET_COACH="1")
        self.assertNotIn("bd create", student)
        self.assertIn("Another session can build it", student)
        other = do("home/study.py", "brief")
        for text in ("You are not the MathLeet coach", "No coach session is open right now", "also when none is running", "Work on paper", "t-1 Build a thing", "likes pictures"):
            self.assertIn(text, other)
        self.assertNotIn("Desk camera: read", other)
        session = subprocess.Popen(["/bin/bash", "-c", "sleep 60; :", "app/run.sh"])   # a stand-in with the name of the coach's script
        self.addCleanup(session.wait)
        self.addCleanup(session.kill)
        do("home/coach.py", "take", str(session.pid))
        self.assertIn("A coach session is open right now", do("home/study.py", "brief"))
        self.assertIn("A coach session is open.", do("home/coach.py"))

    def test_read_ahead_steps(self):
        """What was read before the tap changes nothing on the screen, and saves reading it again after the tap."""
        desk = self.data / "desk"
        (desk / "ahead").mkdir(parents=True)
        (self.data / "voice").write_text("off")
        (desk / "1.txt").write_text("1.jpg\nsent: double tap")
        (desk / "ahead/1.jpg").write_bytes(b"x")
        def tap(*args, given=None, code=0):
            r = subprocess.run([sys.executable, "app/tap.py", *args], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout + r.stderr
        self.assertEqual(tap("ahead", str(desk), "1", given="2x+1=7\n2x=6\nx=3"), "")
        self.assertFalse((self.data / "checking.json").exists())
        self.assertFalse((desk / "ahead/1.jpg").exists(), "read, so removed")
        out = tap("got", str(desk), "1")
        self.assertIn("read ahead", out)
        self.assertIn("2 compare with the photo: $x=3$", out)
        self.assertIn("had 2 lines", tap("read", "--ahead", "--keep", "3", given="2x+1=7", code=1))
        tap("read", "--ahead", "--keep", "2", given="2x+1=7\n3=x")
        live = json.loads((self.data / "checking.json").read_text(encoding="utf-8"))
        self.assertEqual([x["math"] for x in live["lines"]], ["$2x=6$", "$x=3$", "$3=x$"])
        self.assertTrue(all(x["status"] is None for x in live["lines"]), "read ahead, never judged ahead")
        other = self.data / "other"
        other.mkdir()
        (other / "1.txt").write_text("1.jpg\nsent: double tap")
        self.assertNotIn("read ahead", tap("got", str(other), "1"))

    def test_tap_steps(self):
        """A tap is answered in steps, and nothing is called checked before it was."""
        desk = self.data / "desk"
        desk.mkdir(parents=True)
        (self.data / "voice").write_text("off")
        (desk / "1.txt").write_text("1.jpg\nsent: double tap")
        (desk / "2.txt").write_text("2.jpg\nsent: double tap")
        def tap(*args, given=None, code=0):
            r = subprocess.run([sys.executable, "app/tap.py", *args], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout + r.stderr
        live = lambda: json.loads((self.data / "checking.json").read_text(encoding="utf-8"))
        tap("read", given="x", code=1)
        out = tap("got", str(desk), "1")
        self.assertIn("double tap", out)
        self.assertIn("level: 2", out)
        tap("judge", "1 holds", code=1)
        tap("read", given="\\int x^2 dx\nx < 5 \\text{ and } y>1\n\"so <b>it works</b>\nby $u=x^2$ we get")
        self.assertEqual([x["math"] for x in live()["lines"]], ["$x &lt; 5 \\text{ and } y&gt;1$", "so &lt;b&gt;it works&lt;/b&gt;", "by $u=x^2$ we get"])
        self.assertIn("katex", live()["html"]["lines"][0]["math"])
        self.assertIn("still to judge: 3", tap("judge", "1-2 holds the limit is right"))
        first_judged = live()["times"][3]
        self.assertGreater(first_judged, 0)
        for bad in ("4 holds", "2-1 holds", "1 fine"):
            tap("judge", bad, code=1)
        self.assertIn("line 3", tap("done", "a-check", "--skill", "integrals", "--say", "x", code=1))
        self.assertEqual(live()["stage"], "checking")
        tap("judge", "3 recheck")
        extra = {"hints": [{"text": "Look at $u$.", "say": "Look at u."}]}
        tap("done", "a-check", "--skill", "integrals", "--say", "Look at line three.", "--extra", given=json.dumps(extra))
        self.assertEqual((live()["stage"], live()["status"], live()["page"]), ("done", "recheck", "data/lessons/a-check.html"))
        self.assertTrue((self.data / "lessons/a-check.html").exists())
        row, = json.loads((self.data / "tap-times.json").read_text())
        self.assertEqual(row[:5], [0, live()["at"], live()["times"][2], first_judged, live()["times"][4]])
        self.assertEqual(row[:5], sorted(row[:5]))
        self.assertEqual(row[5:], [(desk / "1.txt").stat().st_mtime, 0, 0], "when the photo was there, and that the coach took it")
        # A tap on an unchanged page says so, and the hints stay in reach.
        tap("got", str(desk), "2")
        tap("nothing", "Line three reads the same as before.")
        self.assertEqual((live()["status"], live()["page"], live()["html"]["show"]), ("recheck", "data/lessons/a-check.html", "Line three reads the same as before."))
        self.assertEqual(json.loads((self.data / "solved.json").read_text()), {})       # not right yet, so it doesn't count
        # The next tap starts from the lines already read, but judges them again.
        self.assertIn("3 recheck: by $u=x^2$", tap("got", str(desk), "2"))
        tap("read", "--keep", "4", given="x", code=1)
        tap("read", "--keep", "2", given="\\int x^2 dx\nx^3/3 + C")
        self.assertEqual([x["status"] for x in live()["lines"]], [None] * 3)
        tap("judge", "1-3 holds")
        tap("done", "a-check", "--skill", "integrals", "--say", "All three hold.")
        self.assertIn("integrals", (self.data / "solved.json").read_text())
        # A tap with nothing new ends too, and the lines stay for the next one.
        tap("got", str(desk), "1")
        tap("nothing", "Nothing new yet.")
        self.assertEqual((live()["stage"], live()["html"]["show"], live()["lines"]), ("done", "Nothing new yet.", []))
        self.assertIn("3 holds: $x^3/3 + C$", tap("got", str(desk), "2"))

    def tap_(self, *args, given=None, code=0):
        r = subprocess.run([sys.executable, "app/tap.py", *map(str, args)], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def live_(self):
        return json.loads((self.data / "checking.json").read_text(encoding="utf-8"))

    def test_stopped_read(self):
        """A page that is still being written down when its check is stopped can't land on the next one (REQ-104, REQ-107)."""
        (self.data / "voice").write_text("off")
        for n in (1, 2): (self.data / f"{n}.txt").touch()
        self.tap_("got", self.data, 1)
        late = subprocess.Popen([sys.executable, "-u", "app/tap.py", "read"], cwd=ROOT, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(late.stdout.close)
        time.sleep(1.5)   # it waits for its text now
        self.tap_("wrong")
        self.tap_("got", self.data, 2)
        self.tap_("read", given="2+2\n5")
        out, _ = late.communicate("x+1=2\nx=1", 20)
        self.assertEqual(late.returncode, 1, out)
        self.assertIn("newer tap", out)
        self.assertEqual((self.live_()["number"], self.live_()["problem"], [x["math"] for x in self.live_()["lines"]]), (2, "$2+2$", ["$5$"]))

    def test_replaced_photo(self):
        """When another tap answers "which problem?", or follows "wrong problem", the first photos go and the new ones stay (REQ-109)."""
        (self.data / "voice").write_text("off")
        desk = (self.data / "desk").resolve()
        desk.mkdir()
        (desk / "pid").write_text(str(os.getpid()))
        for n in (1, 2, 3):
            for kind in ("", ".close"): (desk / f"{n}{kind}.jpg").write_text(f"page {n}")
            (desk / f"{n}.txt").write_text(f"{desk}/{n}.jpg\nsent: double tap\nclose-up: {desk}/{n}.close.jpg\n")
        left = lambda: sorted(p.name for p in desk.glob("*.jpg"))
        self.tap_("got", desk, 1)
        self.tap_("which", "A or B?")
        self.tap_("got", desk, 1, code=1)
        self.assertEqual(len(left()), 6, "kept until there is an answer")
        self.tap_("got", desk, 2)
        self.assertEqual(left(), ["2.close.jpg", "2.jpg", "3.close.jpg", "3.jpg"])
        self.tap_("wrong")
        (desk / "2.close.jpg").unlink()
        (desk / "2.close.jpg").write_text("somebody else's file")
        self.tap_("got", desk, 3)
        self.assertEqual(left(), ["2.close.jpg", "3.close.jpg", "3.jpg"], "a file that isn't the camera's stays")

    def test_interrupted_done(self):
        """A done that is cut off at any point can be run again, and the check counts exactly once (REQ-403)."""
        self.capture_speech()
        kept, spoken = self.data / "paper-checks.jsonl", self.data / "spoken"
        done = ("done", "sum", "--skill", "addition", "--say", "Four is correct.")
        # A stand-in that stops the program at one place, as a kill would.
        for n, cut in enumerate(("speech", "building", "counting"), 1):
            with self.subTest(cut):
                (self.data / f"{n}.txt").touch()
                self.tap_("got", self.data, n)
                self.tap_("read", given=f"{n}+2\n{n + 2}")
                self.tap_("judge", "1 holds")
                spoken.unlink(missing_ok=True)
                source = (ROOT / "app/tap.py").read_text(encoding="utf-8").replace("Path(__file__)", f"Path({str(ROOT / 'app/tap.py')!r})")
                place = {"speech": '        speak(say)\n        saving["heard"] = True\n', "building": "        built = subprocess.run(", "counting": "    make_facet.collect([item], page)\n"}[cut]
                self.assertEqual(source.count(place), 1)
                pad = place[:len(place) - len(place.lstrip())]
                broken = self.data / "broken.py"
                broken.write_text(source.replace(place, f"{pad}import signal; os.kill(os.getpid(), signal.SIGKILL)\n{place}"), encoding="utf-8")
                r = subprocess.run([sys.executable, broken, *done], cwd=ROOT, env=self.env, capture_output=True, text=True)
                self.assertEqual(r.returncode, -9, r.stderr)
                self.assertIn("run the same tap.py done again", self.tap_("next", self.data, n, code=1))
                heard = spoken.exists()
                spoken.unlink(missing_ok=True)
                self.tap_(*done)
                self.assertEqual(spoken.exists(), not heard, "said once")
                rows = [json.loads(x) for x in kept.read_text().splitlines()]
                self.assertEqual([x["first"] for x in rows], [True] * n)
                self.assertTrue((self.data / "lessons/sum.html").exists())
                self.assertIn("already finished", self.tap_(*done, code=1))
                self.assertEqual(len(kept.read_text().splitlines()), n)
        # Reading the page again makes it a new result, which is said again.
        self.tap_("got", self.data, 1)
        self.tap_("read", given="5+5\n10")
        self.assertNotIn("saving", self.live_())

    def test_result_said_first(self):
        """judge --say shows and speaks the result, and done doesn't repeat it. Cut off between the two, nothing is lost or counted twice (REQ-131, REQ-403)."""
        self.capture_speech()
        spoken, kept = self.data / "spoken", self.data / "paper-checks.jsonl"
        (self.data / "1.txt").touch()
        self.tap_("got", self.data, 1)
        self.tap_("read", given="1+2\n3\n4")
        self.assertIn("not judged yet: line 2", self.tap_("judge", "1 holds", "--say", "Too early.", code=1))
        self.assertFalse(spoken.exists())
        source = (ROOT / "app/tap.py").read_text(encoding="utf-8").replace("Path(__file__)", f"Path({str(ROOT / 'app/tap.py')!r})")
        place = '        live["saving"]["heard"] = True\n'
        self.assertEqual(source.count(place), 1)
        broken = self.data / "broken.py"
        broken.write_text(source.replace(place, "        import signal; os.kill(os.getpid(), signal.SIGKILL)\n" + place), encoding="utf-8")
        verdict = ("judge", "1 holds", "2 recheck", "--say", "Look at line two.")
        self.assertEqual(subprocess.run([sys.executable, broken, *verdict], cwd=ROOT, env=self.env, capture_output=True).returncode, -9)
        self.assertEqual((self.live_()["stage"], self.live_()["status"]), ("done", "recheck"), "on the screen before it is spoken")
        self.assertFalse(kept.exists(), "nothing counts before done")
        self.assertIn("run the same tap.py done again", self.tap_("next", self.data, 1, code=1))
        self.tap_("done", "sum", "--skill", "addition")
        self.assertEqual(len(kept.read_text().splitlines()), 1)
        # Not cut off: said once, by judge.
        self.tap_("got", self.data, 1)
        self.tap_("read", given="1+2\n3")
        spoken.unlink(missing_ok=True)
        self.tap_("judge", "1 holds", "--say", "Three is right.")
        self.assertIn("Three is right.", spoken.read_text())
        spoken.unlink()
        self.tap_("done", "sum", "--skill", "addition")
        self.assertFalse(spoken.exists())
        self.assertIn("Three is right.", json.loads((self.data / "lessons/sum.json").read_text())["answer"]["html"])

    def capture_speech(self):
        spy = self.data / "say"
        self.env["FILE_SAY"] = shutil.which("say")
        spy.write_text('#!/bin/sh\nif [ "$#" != 6 ]; then exec "$FILE_SAY" "$@"; fi\ncat > "$MATHLEET_DATA/spoken"\n')
        spy.chmod(0o700)
        self.env["PATH"] = str(self.data) + os.pathsep + self.env["PATH"]

    def test_result_openings(self):
        desk = self.data
        (desk / "1.txt").touch()
        self.capture_speech()
        def tap(*args, given=None):
            r = subprocess.run([sys.executable, "app/tap.py", *args], cwd=ROOT, env=self.env, input=given, text=True, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        def check(verdict, text="Here are the details.", problem="x", *flags):
            tap("got", desk, "1")
            tap("read", given=problem + "\nx=1")
            tap("judge", "1 " + verdict)
            tap("done", "result", "--skill", "equations", "--say", text, *flags)
            said = json.loads((desk / "lessons/result.json").read_text())["answer"]["say"]
            self.assertEqual((desk / "spoken").read_text(), "[[pbas -2]] " + said)
            self.assertTrue(said.endswith(text))
            return said[:-len(text)].strip()
        a, b = check("holds"), check("holds")
        self.assertTrue(a and b and a != b)
        self.assertEqual(check("holds", a + " Here are the details."), "")
        self.assertEqual(check("holds", "Both sides agree.", "x", "--unfinished"), "")
        self.assertEqual(check("open"), "")
        self.assertRegex(check("holds"), r"(?i)now|this time")
        self.assertRegex(check("recheck"), r"(?i)look|recheck")
        self.assertNotRegex(check("holds", "Here are the details.", "y"), r"(?i)now|this time")
        self.assertEqual(check("holds", "Every line holds."), "")
        self.assertEqual(check("holds", "All correct."), "")
        tap("got", desk, "1")
        tap("read", given="x\nx+3=4")
        tap("judge", "1 open")
        self.assertNotRegex(check("holds"), r"(?i)open|now|this time")  # a replacement, not the same step
        tap("got", desk, "1")
        tap("nothing", "That was an accidental tap.")
        said = (desk / "spoken").read_text()
        self.assertEqual(said, "[[pbas -2]] That was an accidental tap.")   # the coach also asks questions this way, so nothing is put in front
        tap("nothing", "Nothing new yet.")
        self.assertEqual((desk / "spoken").read_text(), "[[pbas -2]] Nothing new yet.")

    def test_check_times(self):
        self.assertIn("No finished checks", self.run_("app/tap.py", "times"))
        # One outlier outside the last ten; one gesture without a tap time.
        rows = [[1, 99, 100, 102, 105]] + [[100, 100 + n, 120, 122, 125] for n in range(1, 9)] + [[100, 109, 120, 122, 125, 103, 114, 1], [0, 111, 120, 122, 125]]   # the older ones have five numbers
        (self.data / "tap-times.json").write_text(json.dumps(rows))
        out = self.run_("app/tap.py", "times")
        self.assertEqual(len(out.splitlines()), 12)  # headings, ten checks, middle values
        self.assertIn("tap to got", out)
        self.assertTrue(out.splitlines()[-3].endswith("watcher"), out)
        self.assertEqual([s.strip() for s in out.splitlines()[-1].split("|")], ["Middle", "3.00", "6.00", "5.00", "5.00", "14.50", "2.00", "3.00", "19.50", "25.00"])

    def test_next_gesture(self):
        # Use the real CLI, but don't start a camera or wait in the test.
        for part in ("app", "bin", "desk"):
            (self.data / part).mkdir()
        script = self.data / "app/tap.py"
        shutil.copy(ROOT / "app/tap.py", script)
        for part in ("facet", "home", "plan"):
            (self.data / part).symlink_to(ROOT / part, target_is_directory=True)
        camera = self.data / "bin/deskshot"
        camera.write_text('#!/bin/sh\nprintf "%s|%s|%s\\n" "$@"\nif test -f "$2/$3.txt"; then cat "$2/$3.txt"; exit 0; fi\necho closed >&2\nexit 6\n')
        camera.chmod(0o700)
        desk = (self.data / "desk").resolve()
        (self.data / "voice").write_text("off")
        note = desk / "1.txt"
        photo, close = desk / "1.jpg", desk / "1.close.jpg"
        pid = desk / "pid"
        pid.write_text("12345")
        note.write_text(f"{photo}\nsent: double tap\nclose-up: {close}\ntapped at: 1234.25")
        for f in (photo, close, desk / "2.jpg"):
            f.touch()
        def next_check(code, folder=desk, n="1"):
            r = subprocess.run([sys.executable, script, "next", folder, n], env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stderr)
            if code == 6:
                self.assertEqual((r.stdout, r.stderr), (f"--next|{desk}|2\n", "closed\n"))
            if code == 0:
                self.assertEqual((r.stdout, r.stderr), (f"--next|{desk}|2\nqueued tap\n", ""))
        def got(): self.run_(script, "got", desk, "1")
        got()
        next_check(1)
        self.run_(script, "nothing", "not inspected")
        next_check(6)
        self.assertTrue(photo.exists() and close.exists())
        got()
        self.run_(script, "nothing", "--read-photos", "unchanged")
        next_check(1, n="2")
        next_check(1, folder=self.data)
        pid.rename(desk / "saved-pid")
        next_check(1)
        (desk / "saved-pid").rename(pid)
        got()
        read = subprocess.run([sys.executable, script, "read"], input="x+1=2\nx=1", env=self.env, capture_output=True, text=True)
        self.assertEqual(read.returncode, 0, read.stderr)
        self.run_(script, "judge", "1 holds")
        next_check(1)
        self.assertTrue(photo.exists() and close.exists())
        self.run_("app/tap.py", "done", "addition", "--skill", "adding", "--say", "It holds.")
        next_check(6)
        self.assertFalse(photo.exists() or close.exists())
        photo.touch()  # another file in the same spot must survive a retry
        (desk / "2.txt").write_text("queued tap\n")
        next_check(0)
        self.assertTrue(all(f.exists() for f in (photo, note, pid, desk / "2.jpg")))
        rows = json.loads((self.data / "tap-times.json").read_text())
        self.assertEqual([r[0] for r in rows], [1234.25] * 3)
        self.assertEqual(rows[0][2:4], [0, 0])
        self.assertLessEqual(rows[1][2], rows[1][4])

    def test_unclear_symbol(self):
        """A sign that can't be read is asked about, and its line can't be judged on a guess."""
        desk = self.data / "desk"
        desk.mkdir(parents=True)
        self.capture_speech()
        for n in (1, 2): (desk / f"{n}.txt").write_text(f"{n}.jpg\nsent: double tap")
        def tap(*args, given=None, code=0):
            r = subprocess.run([sys.executable, "app/tap.py", *args], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout + r.stderr
        live = lambda: json.loads((self.data / "checking.json").read_text(encoding="utf-8"))
        store = lambda name: json.loads((self.data / name).read_text(encoding="utf-8"))
        question = "I can’t tell whether that sign on line 2 is a plus or a minus. Which did you write?"
        rows = "3(x + 2) = 18\n3(x + 2) = 18\n3x \\mathbin{\\boxed{?}} 6 = 18\n3x = 12"
        done = ("done", "sign", "--skill", "linear equations", "--say")
        tap("got", str(desk), "1")
        tap("read", given=r"x+\boxed{?}=7" + "\nx=5")
        tap("judge", "1 holds", code=1)
        tap(*done, "The line holds.", code=1)
        self.assertFalse((self.data / "spoken").exists())  # no generic question before the specific one
        tap("ask", "Which sign", code=1)
        q = "Is the boxed sign < or > in the problem?"
        tap("ask", q)
        self.assertEqual((self.data / "spoken").read_text(), "[[pbas -2]] " + q)
        self.assertIn("&lt; or &gt;", live()["html"]["show"])
        self.assertIn("katex", live()["html"]["show"])
        self.assertGreater(live()["times"][4], 0)
        self.assertEqual((live()["stage"], live()["status"], live()["lines"][0]["status"]), ("done", "unclear", None))
        self.assertRegex(live()["html"]["show"], r"problem.*\?")
        self.assertFalse((self.data / "lessons/sign.html").exists())
        self.assertFalse((self.data / "solved.json").exists())
        tap("read", given=rows)
        tap("ask", q, code=1)  # a box in a work line is handled by judge, not ask
        for guess in ("2 holds", "1-2 holds", "2 recheck", "2 unclear", "2 unclear the sign is faint", "1 unclear Is it a 3?"):
            tap("judge", guess, code=1)
        tap("judge", "1 holds", "2 unclear " + question, "3 open")
        tap(*done, "Line one holds.")
        self.assertEqual((live()["status"], live()["show"]), ("unclear", "Line one holds. " + question), "it is asked even when the result forgets to")
        page = lambda: json.loads(re.search(r'id="data">(.*?)</script>', (self.data / "lessons/sign.html").read_text(encoding="utf-8"), re.S)[1])["work"]["html"]
        card = page()
        self.assertIn(question, card)
        self.assertIn("isn’t judged yet", card)
        self.assertNotIn("holds so far", card)
        self.assertEqual((store("solved.json"), store("review.json")), ({}, {}), "neither solved nor a miss")
        # They answer in words: the line is read again and judged.
        tap("read", given=rows.replace("\\mathbin{\\boxed{?}}", "+"))
        tap("judge", "1-3 holds")
        tap(*done, "All three hold.")
        self.assertEqual(live()["status"], "holds")
        self.assertNotIn(question, page())
        # Another line that needs a second look keeps its hints, and the question is still asked once.
        tap("got", str(desk), "2")
        tap("read", given=rows)
        tap("judge", "1 recheck", "2 unclear " + question, "3 open")
        tap(*done, "Look at line one. " + question, "--extra", given=json.dumps({"hints": [{"text": "Look at line 1.", "say": "Look at line one."}]}))
        self.assertEqual((live()["status"], live()["show"].count(question)), ("recheck", 1))

    def test_mastery(self):
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        now, day = datetime(2030, 1, 20, 12), 864e5
        ms = lambda ago: now.timestamp() * 1000 - ago * day
        (self.data / "plans").mkdir(parents=True)
        (self.data / "progress").mkdir(parents=True, exist_ok=True)
        plan = json.loads((ROOT / "plan/examples/chain-rule.json").read_text(encoding="utf-8"))
        (self.data / "plans/chain.json").write_text(json.dumps(plan))
        def state(paper, answers, at=0):
            (self.data / "solved.json").write_text(json.dumps({"p": {"first": (now - timedelta(paper)).astimezone().isoformat(), "skill": "chain rule", "math": "p", "lesson": None}} if paper is not None else {}))
            (self.data / "progress/quiz-plan-chain.json").write_text(json.dumps({"answers": [{"id": i, "at": ms(ago), "ok": ok, "sure": ok} for i, ago, ok in answers]}))
            return xp.mastery(self.data, ms(at)).get("chain rule", {}).get("state")
        good = [("step1-1", 5, True), ("final1", 5, True), ("step2-1", 1, True)]
        self.assertEqual(state(4, good), "mastered")
        for ago, expected in [(2 + 1 / day, "learning"), (2, "mastered")]:   # three days apart, minus one millisecond or exactly
            self.assertEqual(state(4, good[:2] + [("step2-1", ago, True)]), expected)
        self.assertEqual(state(4, good, -40), "refresh")
        self.assertEqual(state(None, good + [("final2", 1, True)]), "learning")         # never on paper
        self.assertEqual(state(4, good + [("final2", 0, False)]), "learning")           # the latest one was wrong
        self.assertEqual(state(1, [(i, 1, ok) for i, _, ok in good]), "learning")      # all in one day
        self.assertEqual(state(4, [good[0], good[2]]), "learning")                      # never picked a method
        self.assertEqual(state(4, [("step1-1", 5, True), ("final1", 5, True), ("step1-1", 1, True)]), "learning")   # the same problem again
        self.assertEqual(state(None, [("step1-1", 5, False)]), "new")
        one_day = [("step2-1", 4, True), ("final2", 4, True), ("final1", 0, True)]     # all solved in one day, and only a method picked later
        self.assertEqual(state(4, one_day), "learning")
        self.assertEqual(state(4, one_day + [("final3", 0, True)]), "mastered")         # until a problem is solved later too

    def test_method_picked_before_answer(self):
        """REQ-209: a method picked after the right one was shown is practice. It stays in the history and earns no credit."""
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        for name in ("plans", "progress", "quizzes"):
            (self.data / name).mkdir(parents=True, exist_ok=True)
        q = lambda **k: {"problem": "$1+2$", "choices": ["3", "4"], "right": 1, "why": "Three.", **k}
        lesson = json.loads((ROOT / "plan/examples/chain-rule.json").read_text(encoding="utf-8"))
        (self.data / "plans/chain.json").write_text(json.dumps({**lesson, "skill": "sum"}))
        (self.data / "plans/algebra-mixed-1.json").write_text(json.dumps({"kind": "mixed", "items": [{"skill": "sum", "problem": f"$1+{i}$", "method": q(), "solve": q()} for i in (1, 2)]}))
        (self.data / "quizzes/week.json").write_text(json.dumps({"items": [q(id="m", kind="method", skill="sum")]}))
        def picked(name, *answers):
            """Each answer is an id and whether it was right, and for a new record also whether the answer was seen."""
            for old in (self.data / "progress").glob("*.json"):
                old.unlink()
            rows = [{"id": a[0], "ok": a[1], "sure": a[1], "at": 1000 + n, **({"seen": a[2]} if len(a) > 2 else {})} for n, a in enumerate(answers)]
            (self.data / f"progress/{name}.json").write_text(json.dumps({"answers": rows, "from": 1000}))
            return dict(xp.mastery(self.data)["sum"]["checks"])["Picked the right method before solving"]
        mixed, chain = "quiz-plan-algebra-mixed-1", "quiz-plan-chain"
        wrong, solve = ("mix1-method", False, False), ("mix1", True)
        self.assertFalse(picked(mixed, wrong, solve, ("mix1-method", True, True)))
        self.assertFalse(picked(mixed, wrong, ("mix1-method", True, True), solve))                       # seen, though not solved yet
        self.assertTrue(picked(mixed, ("mix1-method", True, False), solve))
        self.assertTrue(picked(mixed, wrong, solve, ("mix1-method", True, False), solve))                # a new round that starts with the same problem
        self.assertFalse(picked(chain, ("final1", False, False), ("final1", True, True)))
        self.assertTrue(picked(chain, ("final1", True, False)))
        # Records from before "seen" was saved.
        first, again, other = ("mix1-method", False), ("mix1-method", True), [("mix2-method", False), ("mix2", True)]
        self.assertFalse(picked(mixed, first, solve, again))
        self.assertFalse(picked(mixed, *other, first, again, solve))
        self.assertTrue(picked(mixed, again, solve))
        self.assertTrue(picked(mixed, first, solve, *other, again, solve))                               # right in the second round
        self.assertFalse(picked(chain, ("final1", False), ("step1-1", True), ("final1", True)))
        self.assertTrue(picked(chain, ("final1", True), ("final1", False)))
        self.assertTrue(picked("quiz-week", ("m", False), ("m", True)))                                 # a quiz asks once a round

    def test_paper_recheck_mastery(self):
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        now = datetime.now().astimezone()
        for name in ("plans", "progress", "desk"):
            (self.data / name).mkdir()
        shutil.copy(ROOT / "plan/examples/chain-rule.json", self.data / "plans/chain.json")
        solved = {"a": {"first": (now - timedelta(days=5)).isoformat(), "skill": "chain rule"}}
        (self.data / "solved.json").write_text(json.dumps(solved))
        answers = [{"id": q, "ok": True, "sure": True, "at": (now - timedelta(days=d)).timestamp() * 1000}
                   for q, d in (("final1", 4), ("step1-1", 2), ("step2-1", 1))]
        (self.data / "progress/quiz-plan-chain.json").write_text(json.dumps({"answers": answers}))
        (self.data / "voice").write_text("off")
        (self.data / "desk/1.txt").write_text("tap")
        def check(verdict):
            self.run_("app/tap.py", "got", str(self.data / "desk"), "1")
            cli = [sys.executable, "app/tap.py"]
            subprocess.run([*cli, "read"], env=self.env, input="a\n5", text=True, check=True)
            self.run_("app/tap.py", "judge", "1 " + verdict)
            hints = {"hints": [{"text": "Check the line.", "say": "Check the line."}]} if verdict == "recheck" else {}
            subprocess.run([*cli, "done", "demo", "--skill", "chain rule", "--say", "Check the line.", "--extra"],
                           env=self.env, input=json.dumps(hints), text=True, check=True, stdout=subprocess.PIPE)
        state = lambda: xp.mastery(self.data)["chain rule"]
        self.assertEqual(state()["state"], "mastered")
        for verdict, expected in (("recheck", "learning"), ("holds", "learning"), ("holds", "learning"), ("holds", "mastered")):
            check(verdict)
            self.assertEqual(state()["state"], expected)
            self.assertEqual(dict(state()["checks"])["Your last three answers were right"], expected == "mastered")
        self.assertEqual(json.loads((self.data / "solved.json").read_text()), solved)

    def test_pending_study_requests(self):
        self.run_("-c", "from plan import ask; assert all(ask.add(f'Topic {i}') for i in range(1, 32))")
        ids = [r["id"] for r in json.loads(self.run_("plan/ask.py", "list"))]
        self.assertEqual(ids, list(range(31, 0, -1)))
        self.assertIn("request 1,", self.run_("plan/ask.py", "wait"))
        self.assertEqual(len(json.loads(self.run_("-c", "from plan import ask; import json; print(json.dumps(ask.status()['requests']))"))), 4)

    def test_plans(self):
        plans = self.data / "plans"
        plans.mkdir(parents=True)
        for name in ("chain-rule", "probability"):
            (plans / f"{name}.json").write_text((ROOT / f"plan/examples/{name}.json").read_text(encoding="utf-8"))
            self.run_("plan/make_plan.py", str(plans / f"{name}.json"))
            page = (plans / f"{name}.html").read_text(encoding="utf-8")
            self.assertIn("katex", page)
            self.assertNotIn("__NONCE__", page)
        good = json.loads((plans / "chain-rule.json").read_text())
        (plans / "limits.json").write_text(json.dumps({**good, "needs": [{"title": "Limits as $n$ goes to <b>infinity</b>", "why": "Every test ends in one."}]}))
        self.run_("plan/make_plan.py", str(plans / "limits.json"))
        self.assertIn('"ask": "Limits as n goes to infinity"', (plans / "limits.html").read_text(encoding="utf-8"), "Teach me this first sends plain text")
        for spoil in (lambda p: p.pop("goal"), lambda p: p["final"].pop(0), lambda p: p["paper"].pop() and p["paper"].pop(), lambda p: p["steps"][0]["check"][0].update(right=9), lambda p: p.update(kind="other")):
            bad = json.loads(json.dumps(good))
            spoil(bad)
            (plans / "bad.json").write_text(json.dumps(bad))
            self.run_("plan/make_plan.py", str(plans / "bad.json"), ok=False)
        self.assertFalse((plans / "bad.html").exists())
        # A topic goes from the menu to Claude and back.
        waiting = subprocess.Popen([sys.executable, "plan/ask.py", "wait"], cwd=ROOT, env=self.env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(waiting.kill)
        code = "import sys; sys.path.insert(0, 'plan'); import ask; print(ask.add('  the chain\\n rule '), ask.add('The chain rule'), ask.add('x'), ask.add(7), len(ask.status()['requests']))"
        sent = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(sent.stdout.split(), ["True", "True", "False", "False", "1"], sent.stderr)
        out, _ = waiting.communicate(timeout=15)
        self.assertIn('"the chain rule"', out)
        self.run_("plan/ask.py", "ready", "1", "missing", ok=False)
        self.run_("plan/ask.py", "ready", "1", "chain-rule")
        self.assertEqual(json.loads((self.data / "study-requests.json").read_text())[0]["status"], "ready")

    def test_algebra_lines(self):
        """The checker works lines out for real: what is true passes, and slips people make don't."""
        code = r"""import sys; sys.path.insert(0, "algebra"); import lines as L
good = [("3x + 7 = 22", r"3x + 7 \x{- 7} = 22 \x{- 7}", [{"x": 5}]), ("5(x - 2)", "5x - 10", []), ("x^2 = 9", r"x = 3 \text{ or } x = -3", [{"x": 3}, {"x": -3}]), ("x^2 = 9", r"x = \pm 3", [{"x": 3}]),
        ("-2x < 6", "x > -3", []), (r"\sqrt{x^2}", "|x|", []), (r"\log_{2}(8x)", r"3 + \log_{2} x", []), (r"\begin{cases} x + y = 3 \\ x - y = 1 \end{cases}", r"x = 2 \text{ and } y = 1", [{"x": 2, "y": 1}]), ("i^2", "-1", []), (r"2\p{x}{x}^{2}", r"2 \cdot x \cdot x", [])]
bad = [(r"\frac{x^2 - 1}{x - 1}", "x + 1", []), ("3x + 7 = 22", "3x = 29", [{"x": 5}]), ("3(x + 2)", "3x + 2", []), ("(x + 3)^2", "x^2 + 9", []), ("-2x < 6", "x < -3", []), (r"\sqrt{x^2 + 9}", "x + 3", []), ("x^2 = 5x", "x = 5", [{"x": 0}, {"x": 5}]), (r"\sqrt{x} = x - 2", "x = (x - 2)^2", [{"x": 4}]), (r"\sqrt{x^2}", "x", []), (r"\frac{x + 3}{3}", "x", []), ("7 - (x - 2)", "7 - x - 2", [])]
for a, b, k in good: assert L.same(a, b, k) is None, (a, b, L.same(a, b, k))
for a, b, k in bad: assert L.same(a, b, k), (a, b)
assert L.same(r"\sqrt{x} = x - 2", "x = (x - 2)^2", [{"x": 4}], only=True) is None
assert L.letters(r"x-9=11\\y=x+4") == ["x", "y"]
system = r"x-9=11\\y=x+4"
assert not L.answered(system, [{"x": 20, "y": 24}]) and L.answered(system, [{"x": 20, "y": 25}])
assert not L.answered("x^2-y^2=64", [{"y": r"\sqrt{x^2-64}"}, {"y": r"-\sqrt{x^2-64}"}]) and L.answered("x^2-y^2=64", [{"y": r"\sqrt{x^2-60}"}])
assert not L.answered(r"U+\sqrt{d}=\sqrt{d}", [{"U": 0}], given="d>0")
assert L.answered("x^2 = 9", [{"x": 3}]) and not L.answered("x^2 = 9", [{"x": 3}, {"x": -3}]) and L.answered("2x = 8", [{"x": 5}])"""
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])

    def test_squaring_candidates(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        lesson = json.loads((ROOT / "algebra/sections/algebra-4-1.json").read_text())
        rep = lesson["starts"][0] = dict(problem=r"Solve $\sqrt{x}=x-2$.", move="Square both sides.",
            lines=[r"\sqrt{x}=x-2", "x=(x-2)^2", "(x-1)(x-4)=0", r"x=1\text{ or }x=4"],
            answers=[{"x": 4}], gains=[2])
        with self.assertRaisesRegex(SystemExit, "start 1"):
            section.check(lesson)
        rep["lines"].append("x=4")
        section.check(lesson)

    def ways(self, n, part):
        """The ways to go for one problem. One that also solves it must not be offered as a wrong one."""
        items = json.loads((ROOT / f"algebra/sections/algebra-mixed-{n}.json").read_text(encoding="utf-8"))["items"]
        m = next(x["method"] for x in items if part in x["problem"])
        return m["choices"], m["right"]

    def test_mixed_3_methods_do_not_overlap(self):
        # Matching parts solves (1-2i)(a+bi) = 3-4i, and multiplying by -i turns an arrow, so both choices must say when they apply.
        choices, right = self.ways(3, "3-4i")
        self.assertEqual(right, 1)
        self.assertIn("the problem says are zero or equal", choices[2])
        choices, right = self.ways(3, "quarter turn")
        self.assertEqual(right, 2)
        self.assertIn("a given expression with no unknown", choices[0])

    def test_mixed_20_methods_do_not_overlap(self):
        # 4 is a root of the cubic, x and 1/x are the roots of 10x^2-29x+10, and the roots of the cubic with a add up to -3.
        for part, answer in (("greatest common divisor", 3), ("frac{29}{10}", 1), ("Fill in $a$", 3)):
            choices, right = self.ways(20, part)
            self.assertEqual(right, answer)
            self.assertRegex(choices[3], "^Build a polynomial from all of its roots, or find a sum of powers")

    def one_step(self, name, *have):
        """The pieces a lesson says you can get in one step from these."""
        p = json.loads((ROOT / f"algebra/sections/algebra-{name}.json").read_text(encoding="utf-8"))
        return {r["to"] for r in p["ladder"] + p["back"] if set(r["from"]) <= set(have)} - set(have)

    def test_turning_height_needs_the_quadratic(self):
        # x^2 and x^2+7 have the same multiplier, square and input at the turn, but not the same height there.
        self.assertNotIn("k", self.one_step("5-3", "a", "s", "h"))
        self.assertIn("k", self.one_step("5-3", "f", "a", "s", "h"))
        self.assertNotIn("s", self.one_step("5-3", "k", "a"))
        self.assertIn("s", self.one_step("5-3", "f", "k", "a"))

    def test_later_difference_is_its_own_piece(self):
        # For x^2 at 0 the first difference is 1 and the second is 2. Their sum, 3, is the first difference at 1.
        self.assertEqual(self.one_step("17-5", "change", "second"), {"later"})
        self.assertNotIn("second", self.one_step("17-5", "change"))
        self.assertIn("second", self.one_step("17-5", "change", "later"))

    def test_difference_answer_names_the_row_of_each_equation(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        x = json.loads((ROOT / "algebra/sections/algebra-17-5.json").read_text(encoding="utf-8"))["paper"][2]
        for equation, row in (("v-5=1", "first"), ("(v-5)-(5-7)=(5-7)-(7-12)", "second")):
            self.assertIn(f"${equation}$ has a {row} difference on each side", x["answer"])
            self.assertIsNone(lines.answered(equation, x["answers"]))

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_starting_reps_show_the_conclusion(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        for name, n, said in (("20-5", 1, "is $1$"), ("12-6", 1, "$s=4$"), ("15-3", 0, "mirror symmetry"),
                              ("1-3", 5, "No."), ("5-4", 5, "No."), ("18-3", 3, "No."), ("15-4", 0, "strictly increasing"), ("15-4", 1, "both nondecreasing and nonincreasing"),
                              ("15-4", 2, "$r(a)<r(b)$"), ("15-4", 3, "$s(a)<s(b)$"), ("15-4", 5, "negative")):
            start = section.page(json.loads((ROOT / f"algebra/sections/algebra-{name}.json").read_text(encoding="utf-8")))["starts"][n]
            src = (ROOT / "plan/template.html").read_text(encoding="utf-8")
            reps = src[src.index("  saved.starts ||= [];"):src.index('  app.append(card("start"')]
            code = "const P = " + json.dumps({"starts": [start]}) + ", said = " + json.dumps(said) + """;
                const el = (tag, cls, ...kids) => ({kids:kids.filter(k => k != null), style:{}, setAttribute() {}, append(...x) { this.kids.push(...x); }, replaceChildren(...x) { this.kids = x; }, remove() {}});
                const rich = el, btn = (label, cls, click) => ({...el("button", cls, label), click}), saved = {}, store = () => {};
                const text = e => typeof e === "string" ? e : (e?.kids || []).map(text).join(" ");
                const find = (e, label) => e.kids?.[0] === label && e.click ? e : (e.kids || []).map(k => find(k, label)).find(Boolean);
                """ + reps + """
                for (const i of [0, 1, 2]) {
                    stage = i; rep();
                    if (text(place).includes(P.starts[0].end)) throw Error("The answer shows before the comparison");
                    find(place, "I wrote it. Compare").click();
                    if (text(place).includes(P.starts[0].end) !== (i === 2)) throw Error("Wrong conclusion at stage " + i);
                }
                if (!text(place).includes(said)) throw Error("The conclusion is missing");"""
            done = subprocess.run(["node", "-e", code], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, f"{name}: {done.stderr}")

    def test_algebra_sections(self):
        book = json.loads((ROOT / "algebra/book.json").read_text(encoding="utf-8"))["chapters"]
        self.assertEqual([c["n"] for c in book], list(range(21)))
        ours = sorted((ROOT / "algebra/sections").glob("*.json"))
        self.assertTrue(ours)
        folder = ROOT / "algebra/sections"
        for c in book:
            n = c["n"]
            if all((folder / f"algebra-{n}-{i}.json").is_file() for i in range(1, len(c["sections"]) + 1)):
                with self.subTest(chapter=n):
                    source = folder / f"algebra-mixed-{n}.json"
                    self.assertTrue(source.is_file(), f"Finished chapter {n} needs a mixed set")
                    mixed = json.loads(source.read_text(encoding="utf-8"))
                    self.assertEqual((mixed["kind"], mixed["chapter"], len(mixed["items"])), ("mixed", n, 8))
        page = (ROOT / "plan/template.html").read_text(encoding="utf-8")   # names and captions arrive as HTML, so they must not be put in as text
        for shown in ('rich("span", "", " " + p.name)', 'rich("dt", "", f)', 'rich("span", "", ". " + g.caption)'):
            self.assertIn(shown, page)
        with ThreadPoolExecutor(4) as pool:
            built = list(pool.map(lambda p: subprocess.run([sys.executable, "plan/make_plan.py", str(p)], cwd=ROOT, env=self.env, capture_output=True, text=True), ours))
        for source, r in zip(ours, built):
            self.assertEqual(r.returncode, 0, f"{source.name}: {r.stderr}")
            self.assertTrue((self.data / f"plans/{source.stem}.json").is_file())   # so that its questions count
        pages = [(self.data / f"plans/{p.stem}.html").read_text(encoding="utf-8") for p in ours]
        first = ROOT / "algebra/sections/algebra-1-1.json"
        # Run the generated paper controls with just the element operations they use.
        html = pages[ours.index(first)]
        sheet = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])["paper"][0]
        renderer = re.search(r'const paper = P\.paper\.map.*?(?=\s*app\.append\(card\("paper")', html, re.S)[0]
        script = self.data / "paper.js"
        script.write_text("const P = " + json.dumps({"paper": [sheet]}) + ";\n" + """
            let button;
            const el = (tag, cls, ...kids) => ({kids: kids = kids.filter(k => k != null), style:{}, append(x) { kids.push(x); }});
            const rich = el, btn = (label, cls, click) => button = {textContent:label, click, remove() { this.removed = true; }};
        """ + renderer + """
            const text = e => typeof e === "string" ? e : (e.kids || []).map(text).join(" ");
            const {hints, answer} = P.paper[0], steps = [...hints, answer];
            for (const [i, part] of steps.entries()) {
                if (button.removed || text(paper[0]).includes(answer)) throw Error("Answer revealed before its turn");
                if (button.textContent !== (i === hints.length ? "Show the answer" : i ? "Another hint" : "Hint")) throw Error("Wrong hint button");
                button.click();
                if (!text(paper[0]).includes(part)) throw Error("Missing paper hint or answer after click " + (i + 1));
            }
        """)
        engine = ["osascript", "-l", "JavaScript"] if sys.platform == "darwin" else ["node"]
        result = subprocess.run([*engine, str(script)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        both = [any("\\\\" in s.get("before", "") for e in json.loads(p.read_text(encoding="utf-8")).get("examples", []) for s in e["steps"]) for p in ours]
        self.assertIn(True, both)
        for p, html, system in zip(ours, pages, both):   # two equations stand under each other, not in one line
            lined = re.search(r'class=.{0,2}col-align-l', html) is not None
            if system or r"\\\\" not in p.read_text(encoding="utf-8"):   # rows may also stand in an "after", a warm-up or a division
                self.assertEqual(lined, system, p.name)
        sys.path[:0] = [str(ROOT / "home"), str(ROOT / "algebra")]
        import section
        import xp
        mixed = json.loads((ROOT / "algebra/sections/algebra-mixed-1.json").read_text(encoding="utf-8"))
        for word, spoil in {"solves it too": lambda p: p["items"][0]["solve"].update(right=1), "doesn't solve it": lambda p: p["items"][0].update(answers=[{"x": "9"}]), "same words": lambda p: p["items"][0].update(skill="x")}.items():
            bad = json.loads(json.dumps(mixed))
            spoil(bad)
            with self.assertRaises(SystemExit) as no:
                section.check_mixed(bad)
            self.assertRegex(str(no.exception), "solve" if "solve" in word else word)
        ids = [q["id"] for q in xp.plan_items(mixed)]
        self.assertEqual((ids[:2], len(ids)), (["mix1-method", "mix1"], 2 * len(mixed["items"])))
        good = json.loads(first.read_text(encoding="utf-8"))
        step = lambda p, n: p["examples"][0]["steps"][n]
        spoils = {"silent": lambda p: step(p, 1).update(before=r"3x \\x{+ 8 - 8} = \\x{22 - 7}".replace("\\\\", "\\")), "untrue": lambda p: step(p, 5).update(after="x = \\x{6}"), "unboxed": lambda p: step(p, 1).update(after="3x + 0 = 15"),
                  "answer": lambda p: p["paper"][0].update(answers=[{"x": "8"}]), "start": lambda p: p["starts"][0]["lines"].__setitem__(2, "4x = 10"), "ladder": lambda p: p["ladder"][0].update(to="z"), "link": lambda p: p["links"][0].update(to="9.9"),
                  "useful": lambda p: p["useful"]["where"].__delitem__(slice(2, None)), "reason": lambda p: step(p, 0).pop("legal"), "method": lambda p: p["final"].pop(1)}

        def refused(name):
            bad = json.loads(json.dumps(good))
            spoils[name](bad)
            folder = self.data / name / "plans"
            folder.mkdir(parents=True)
            (folder / first.name).write_text(json.dumps(bad))
            return subprocess.run([sys.executable, "plan/make_plan.py", str(folder / first.name)], cwd=ROOT, env={**self.env, "MATHLEET_DATA": str(self.data / name)}, capture_output=True, text=True)
        with ThreadPoolExecutor(4) as pool:
            for name, r in zip(spoils, pool.map(refused, spoils)):
                with self.subTest(name):
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn({"silent": "changes silently", "untrue": "doesn't hold", "unboxed": "box the piece", "answer": "doesn't solve it", "start": "doesn't hold", "ladder": "a rung needs", "link": "a link needs", "useful": "at least 3 cases", "reason": "needs do", "method": "a method question"}[name], r.stderr)

    def test_solved_once(self):
        lesson = json.loads((ROOT / "facet/examples/check.json").read_text(encoding="utf-8"))
        item = {"math": "1) $x + 1 = 2$", "status": "holds", "skill": "Linear Equations"}
        page = {"brief": True, "title": "Check", "problem": "$x + 1 = 2$", "answer": lesson["answer"], "work": {"items": [item]}}
        (self.data / "lessons").mkdir(parents=True, exist_ok=True)
        for math_ in ("1) $x + 1 = 2$", "$x+1=2$"):
            item["math"] = math_
            (self.data / "lessons/p.json").write_text(json.dumps(page))
            self.run_("facet/make_facet.py", str(self.data / "lessons/p.json"), str(self.data / "lessons/p.html"))
        saved = json.loads((self.data / "solved.json").read_text())
        self.assertEqual([s["skill"] for s in saved.values()], ["linear equations"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_logic_complete_rule(self):
        code = """const {makeQuestion} = require('./home/questions.js'), assert = require('assert');
        const rows = [[false,false], [false,true], [true,false], [true,true]];
        const rules = {'both are true':(p,q)=>p&&q, 'at least one is true':(p,q)=>p||q,
          'exactly one is true':(p,q)=>p!==q, 'neither is true':(p,q)=>!p&&!q, 'at least one is false':(p,q)=>!p||!q};
        for (const [i, symbol, truth] of [[0,'p ∧ q','0001'],[1,'p ∨ q','0111'],[2,'¬p ∧ ¬q','1000']]) {
          const rolls = [.75,(i+.5)/3]; Math.random = () => rolls.shift() ?? .5;
          const q = makeQuestion('logic',1);
          assert(q.ask.includes(symbol) && q.ask.includes('exactly when'), q.ask);
          q.choices.forEach((answer,j) => assert.equal(rows.map(row=>+rules[answer](...row)).join('')===truth, j===q.right));
        }"""
        done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[:600])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_questions(self):
        code = """const { makeQuestion } = require("./home/questions.js"), vm = require("vm"), fs = require("fs");
        for (const f of ["algebra", "calculus", "geometry", "logic", "numbers", "physics", "chemistry"]) for (const l of [1, 2, 3]) for (let i = 0; i < 3000; i++) { const q = makeQuestion(f, l), t = JSON.stringify(q);
          if (q.choices.length !== 4 || new Set(q.choices).size !== 4 || !(q.right >= 0) || !q.why || /NaN|undefined|Infinity/.test(t)) throw t; }
        const [P, T, draw] = vm.runInNewContext(fs.readFileSync("home/people.js", "utf8") + ";[PEOPLE, TALENT, portrait]"), names = P.map(p => p.name);
        if (new Set(names).size !== names.length) throw "someone is there twice"; for (const n in T) if (!names.includes(n)) throw n;
        for (const p of P) if (!!T[p.name] === p.years.startsWith("born") || !p.about || !p.ask || !p.answer || /undefined|NaN/.test(draw(p))) throw p.name;"""
        done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[:600])


    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_gear(self):
        """The game's rules: every place has gear, better is rarer, luck and long explorations help, and every fight ends."""
        code = """const G = require("./home/gear.js"), assert = require("assert"), vm = require("vm"), fs = require("fs");
        const [P, T] = vm.runInNewContext(fs.readFileSync("home/people.js", "utf8") + ";[PEOPLE, TALENT]"), sum = a => a.reduce((x, y) => x + y);
        assert.equal(Object.keys(G.SLOTS).length, 9);
        for (const s in G.SLOTS) assert(Object.values(G.KINDS).filter(k => k.slot === s).length >= 3, s);
        for (const [id, k] of Object.entries(G.KINDS)) { assert(G.SLOTS[k.slot] && k.name && k.story && k.art, id); assert(!/NaN|undefined/.test(G.badge(id)), id); if (k.slot === "weapon") assert(k.does && Number.isFinite(k.hit({ deep: true, run: 2, first: true, foe: 50, mine: .4, edge: 1, base: 20 })), id); }
        for (const n of G.STARTERS) { assert(T[n] && P.some(p => p.name === n), n); assert.equal(Object.values(G.KINDS).filter(k => k.of === n).length, 1, n); }
        for (const luck of [0, 50, 200]) { const o = G.odds(luck); assert(Math.abs(sum(o) - 1) < 1e-9); assert(o.every((x, i) => !i || luck || x < o[i - 1])); }
        assert(G.odds(100)[4] > G.odds(0)[4] && G.odds(100)[0] < G.odds(0)[0]);
        assert(G.runLuck({ wave: 30, right: 8 }, 0) > G.runLuck({ wave: 3, right: 1 }, 0) && G.runLuck({ wave: 1e6, right: 1e6 }, 0) <= 200);
        for (let i = 0; i < 3000; i++) { const least = i % 5, g = G.roll({ level: 1 + i % 40, luck: i % 200, least }); assert(g.quality >= least && Object.values(g.stats).every(v => v >= 1 && Number.isInteger(v)), JSON.stringify(g)); }
        const mean = quality => sum(Array.from({ length: 400 }, () => G.worth(G.roll({ level: 5, kind: "bronze", quality })))) / 400; for (let q = 1; q < 5; q++) assert(mean(q) > mean(q - 1));
        for (let i = 0; i < 2000; i++) { const me = G.sum(1 + i % 30, {}), foe = G.slipAt(1 + i % 45), o = G.fight(me, me.energy, foe); assert(o.won !== (o.hp <= 0) || o.blows.length >= 199); const dealt = sum([0, ...o.blows.filter(b => b[0] === "me").map(b => b[1])]); assert(o.won ? dealt === foe.max : dealt < foe.max); assert.equal(me.energy - sum([0, ...o.blows.filter(b => b[0] === "foe").map(b => b[1])]), o.hp); }
        assert.deepEqual([G.levelOf(0).level, G.levelOf(G.needs(1)).level, G.levelOf(1e9).level], [1, 2, 60]);"""
        done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[:900])


class Server(Case):
    def start_server(self, timeout=5):
        s = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(s.wait)
        self.addCleanup(s.terminate)
        for _ in range(50):
            time.sleep(0.1)
            if (self.data / "server-url").exists():
                break
        url = (self.data / "server-url").read_text()

        def status(path, data=None, **headers):
            request = urllib.request.Request(url + path, data, {k.replace("_", "-"): v for k, v in headers.items()})
            try:
                with urllib.request.urlopen(request, timeout=timeout) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, b""

        return status

    def test_old_address(self):
        """An address that is left over may lead to another copy's server. A page or a photo must not go there."""
        self.start_server()
        ask = lambda **env: subprocess.run([sys.executable, "app/server.py", "--running"], cwd=ROOT, env={**self.env, **env}, capture_output=True, text=True)
        address = (self.data / "server-url").read_text()
        self.assertEqual(ask().stdout.strip(), address)
        other = self.data / "other"
        other.mkdir()
        (other / "server-url").write_text(address)
        r = ask(MATHLEET_DATA=str(other))
        self.assertEqual((r.returncode, r.stdout), (1, ""))

    def test_only_one_server_writes_a_data_folder(self):
        """REQ-403: another ordinary launch must leave the first writer and its address alone."""
        status = self.start_server()
        url = self.data / "server-url"
        address = url.read_text()
        second = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        try:
            self.assertTrue(self.until(lambda: second.poll() is not None or url.read_text() != address))
            self.assertEqual(url.read_text(), address)
            self.assertIsNotNone(second.poll())
            self.assertEqual(status("/whoami")[0], 200)
        finally:
            second.terminate()
            second.wait()

    def stand_ins(self, **programs):
        """Programs that only write down how they were called, so a test opens no window and starts no Claude."""
        folder = self.data / "programs"
        folder.mkdir(exist_ok=True)
        for name, body in programs.items():
            (folder / name).write_text(f'#!/bin/sh\necho "$*" >> "{self.data}/{name}-called"\n{body}\n')
            (folder / name).chmod(0o755)
        self.env["PATH"] = f"{folder}:{os.environ['PATH']}"

    def until(self, ready, seconds=12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if ready(): return True
            time.sleep(0.1)
        return False

    def test_session_from_the_menu(self):
        """Start opens one terminal window, only for a click on the page, and the menu shows how far it is."""
        self.stand_ins(open="")
        status = self.start_server()
        state = lambda: json.loads(status("/state")[1])["session"]
        go, opened = b'{"do": "session"}', self.data / "open-called"
        self.assertEqual(state(), "off")
        self.assertEqual(status("/action", go)[0], 403)
        self.assertFalse(opened.exists())
        for _ in range(2):
            self.assertEqual(status("/action", go, X_MathLeet="1")[0], 204)
        self.assertEqual(len(opened.read_text().splitlines()), 1, "a second click doesn't open a second one")
        self.assertEqual(state(), "starting")
        script = (self.data / "session.command").read_text()
        self.assertIn(f"export MATHLEET_DATA={self.data}", script)
        self.assertEqual(subprocess.run(["sh", "-n", self.data / "session.command"]).returncode, 0)
        (self.data / "session-pid").write_text(str(os.getpid()))   # some other program that got the old number
        self.assertEqual(state(), "starting")

    def test_app_and_session_share_a_server(self):
        """A session uses the server of the app and leaves it running. It stops when both have ended."""
        self.stand_ins(open="", claude=f'echo "coach: $MATHLEET_COACH" >> "{self.data}/env"; while [ ! -e "{self.data}/enough" ]; do sleep 0.1; done')
        app = subprocess.Popen(["/bin/bash", "-c", "sleep 60; :", "MathLeet"])   # a stand-in with the app's name
        self.addCleanup(app.wait)
        self.addCleanup(app.kill)
        start = lambda: subprocess.Popen([sys.executable, "app/server.py", "--app", str(app.pid)], cwd=ROOT, env=self.env, stdout=subprocess.PIPE, text=True)
        server = start()
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.kill)
        address = server.stdout.readline().strip()
        self.assertTrue(address.startswith("http://127.0.0.1:"))
        again = start()
        self.assertEqual(again.communicate(timeout=20)[0].strip(), address, "opened twice: the same server")
        session = subprocess.Popen(["sh", "app/run.sh"], cwd=ROOT, env=self.env, stdin=subprocess.DEVNULL)
        self.addCleanup(session.wait)
        self.addCleanup(lambda: (self.data / "enough").touch())
        self.assertTrue(self.until((self.data / "claude-called").exists))
        self.assertEqual((self.data / "claude-called").read_text(), "/desk\n")
        self.assertFalse((self.data / "open-called").exists(), "the menu is open already")
        self.assertEqual((self.data / "server-url").read_text(), address)
        with urllib.request.urlopen(address + "/state", timeout=5) as r:
            self.assertEqual(json.load(r)["session"], "on")
        self.assertTrue(self.until((self.data / "env").exists))
        self.assertEqual((self.data / "env").read_text(), "coach: 1\n")
        pid = (self.data / "session-pid").read_text()
        for more, says in (((), "already open in another window"), (("/reps",), "type /reps")):   # one coach at a time
            second = subprocess.run(["sh", "app/run.sh", *more], cwd=ROOT, env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn(says, second.stdout)
        click = urllib.request.Request(address + "/action", b'{"do": "session"}', {"X-MathLeet": "1"})
        with urllib.request.urlopen(click, timeout=5) as r:
            self.assertEqual(r.status, 204)
        self.assertFalse((self.data / "open-called").exists(), "the menu opens no second coach")
        self.assertEqual((self.data / "claude-called").read_text(), "/desk\n")
        self.assertEqual((self.data / "session-pid").read_text(), pid)
        app.kill(); app.wait()
        time.sleep(3)
        self.assertIsNone(server.poll(), "the session still needs it")
        (self.data / "enough").touch()
        session.wait(10)
        self.assertEqual(server.wait(10), 0)
        self.assertFalse((self.data / "server-url").exists())
        self.assertFalse((self.data / "session-pid").exists())

    def test_level_skill_uses_the_selected_folder(self):
        """What /level saves is what the Settings screen shows, also when MATHLEET_DATA selects another folder."""
        skill = (ROOT / ".claude/skills/level/SKILL.md").read_text(encoding="utf-8")
        command = re.search(r"`(echo N > [^`]+)`", skill)
        self.assertIsNotNone(command, "the skill gives no command that saves the level")
        status = self.start_server()
        (self.data / "data").mkdir()
        save = lambda n, env: subprocess.run(["sh", "-c", command[1].replace("N", str(n), 1)], cwd=self.data, env=env, check=True)   # never in the project's own folder
        save(4, self.env)
        self.assertEqual(json.loads(status("/settings")[1])["level"], "4")
        self.assertEqual(list((self.data / "data").iterdir()), [])
        save(3, {k: v for k, v in self.env.items() if k != "MATHLEET_DATA"})
        self.assertEqual((self.data / "data/level").read_text().strip(), "3")
        for text in ("COACH.md", ".claude/skills/level/SKILL.md", ".claude/skills/show/SKILL.md"):
            self.assertNotIn("`data/level`", (ROOT / text).read_text(encoding="utf-8"), text)

    def test_greek_check_page(self):
        status = self.start_server()
        lessons = self.data / "lessons"
        lessons.mkdir(exist_ok=True)
        (lessons / "π.html").write_text("A saved check")
        (self.data / "pages.json").write_text(json.dumps(["π"]))
        for path in ("/data/lessons/%CF%80.html", "/mypage"):
            code, body = status(path)
            self.assertEqual(code, 200)
            self.assertIn(b"A saved check", body)
        self.assertEqual(status("/data/lessons/%2e%2e%2fpages.json")[0], 404)

    def test_repeat_early_quiz(self):
        status = self.start_server()
        path = self.data / "progress/algebra-rewrites.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"answers": [dict(id="cancel-4-if", kind="cancel", ok=False,
            at=int(time.time()*1000), verdict="if", chose="if", named=False)]}))
        def request_quiz():
            self.assertEqual(status("/action", b'{"do":"quiz-now"}', X_MathLeet="1")[0], 204)
            ready = json.loads(status("/state")[1])["week"]["ready"]
            self.assertIsNotNone(ready)
            self.assertEqual(status(f"/data/quizzes/{ready}.html")[0], 200)
            return ready
        first = request_quiz()
        answers = {"answers": [dict(id="rewrite-cancel-4-if", ok=True, sure=True, at=int(time.time()*1000))]}
        saved = path.parent / f"quiz-{first}.json"
        saved.write_text(json.dumps(answers))
        self.assertEqual(json.loads(status("/state")[1])["week"]["ready"], None)
        request_quiz()
        self.assertEqual(json.loads(saved.read_text()), answers)

    def test_starting_reps_today(self):
        status = self.start_server()
        (self.data / "plans").mkdir(exist_ok=True)
        (self.data / "plans/one.html").touch()
        now = datetime.now()
        at = lambda d: (now - timedelta(days=d)).timestamp() * 1000
        reps = {"starts": [{"at": at(d), "ok": ok} for d, ok in ((0, True), (0, True), (0, False), (1, True))],
                "answers": [{"id": "final1", "at": at(0), "ok": True}]}
        self.assertEqual(status("/progress/quiz-plan-one", json.dumps(reps).encode(), X_MathLeet="1")[0], 204)
        state = json.loads(status("/state")[1])
        self.assertEqual(state["activity"][-1], [now.date().isoformat(), 4])
        self.assertEqual(state["activity"][-2][1], 1)
        self.assertEqual(state["total"], 5)

    def test_reopened_while_the_old_server_closes(self):
        """REQ-403: closing and opening again at once waits for the lock. It doesn't fail."""
        import fcntl
        with (self.data / "server.lock").open("a") as old:
            fcntl.flock(old, fcntl.LOCK_EX)
            new = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env, stderr=subprocess.DEVNULL)
            self.addCleanup(lambda: (new.terminate(), new.wait()))
            time.sleep(1)
            self.assertIsNone(new.poll())
            self.assertFalse((self.data / "server-url").exists())
        self.assertTrue(self.until(lambda: (self.data / "server-url").exists()))

    def test_home_uses_numeric_card_schedule(self):
        """REQ-432: Home uses the review date saved by the drill, also for a numeric id."""
        folder = self.data / "drills"
        folder.mkdir()
        (folder / "adding.html").touch()
        (folder / "adding.json").write_text(json.dumps({"cards": [{"id": 7, "from": "work", "front": "1+1", "back": "2"}]}))
        status = self.start_server()
        for due, expected in [(0, 1), (time.time() * 1000 + 864e5, 0)]:
            body = {"cards": {"7": {"box": 1, "due": due}}}
            self.assertEqual(status("/progress/adding", json.dumps(body).encode(), X_MathLeet="1")[0], 204)
            drill, = json.loads(status("/state")[1])["drills"]
            self.assertEqual(drill["due"], expected)

    def test_written_copies_from_two_tabs(self):
        """REQ-403: two tabs start at the same count; retrying either save adds nothing."""
        status = self.start_server()
        path, day = "/progress/adding", "Wed Dec 31 2025"
        def save(count, ids, when=day):
            fields = {"day": when, "cards": {}, "reps": {"sum": count}}
            if ids is not None:
                fields["repIds"] = {"sum": ids}
            self.assertEqual(status(path, json.dumps(fields).encode(), X_MathLeet="1")[0], 204)
            return json.loads(status(path)[1])["reps"]["sum"]
        self.assertEqual(save(1, None), 1)   # progress from before copies had ids
        for ids, want in [(["a"], 2), (["b"], 3), (["a"], 3), (["b"], 3)]:
            self.assertEqual(save(2, ids), want)
        self.assertEqual(save(1, ["c"], "Thu Jan 01 2026"), 1)
        self.assertEqual(save(2, ["a"]), 1)   # yesterday's retry
        self.assertEqual(save(1, ["c"], "Thu Jan 01 2026"), 1)

    def test_stale_drill_progress(self):
        status = self.start_server()
        path = "/progress/atlas"
        def save(**fields):
            self.assertEqual(status(path, json.dumps(fields).encode(), X_MathLeet="1")[0], 204)
            return json.loads(status(path)[1])

        today, tomorrow = "Wed Dec 31 2025", "Thu Jan 01 2026"
        old = {"at": 1, "s": 2, "ok": True, "peeked": False}
        a, b = ({**old, "attempt": key} for key in ("a", "b"))
        got, again = {"box": 1, "due": 10}, {"box": 0, "due": 0}
        save(day=today, reps={"one": 6, "two": 2}, times={"one": [old, old, a]}, cards={"A": got})
        for _ in range(2):  # a retry must not add another timing
            saved = save(day=today, reps={"one": 1}, times={"one": [old, b]}, cards={"B": again})
            self.assertEqual(saved["reps"], {"one": 6, "two": 2})
            self.assertEqual(saved["times"]["one"], [old, old, a, b])
            self.assertEqual(saved["cards"], {"A": got, "B": again})
        save(day=tomorrow, reps={"two": 1}, times={}, cards={})
        saved = save(day=today, reps={"one": 6}, times={}, cards={})
        self.assertEqual((saved["day"], saved["reps"]), (tomorrow, {"two": 1}))
        self.assertEqual(len(saved["times"]["one"]), 4)

    def test_minds_keeps_drill(self):
        status = self.start_server()
        file = self.data / "progress/minds.json"
        file.parent.mkdir(exist_ok=True)
        file.write_text(json.dumps({"future": {"work": [1]}}))
        stale = json.loads(status("/progress/minds")[1])
        drill = {"day": "Monday", "reps": {"d": 1}, "times": {}, "cards": {}}
        def post(path, data, **headers):
            return status(path, json.dumps(data).encode(), X_MathLeet="1", **headers)[0]
        self.assertEqual(post("/progress/minds", drill), 204)
        self.assertEqual(post("/game/minds", {**stale, "hero": "Ahmes", "team": [], "restDay": "Tuesday",
                                             "future": {}, "reps": {}}, X_Minds_Revision="0"), 204)
        game = json.loads(status("/game/minds")[1])
        self.assertEqual(game["hero"], "Ahmes")
        self.assertEqual(game["future"], {"work": [1]})
        self.assertEqual({k: game[k] for k in drill}, drill)
        self.assertEqual(post("/progress/minds", {**drill, "reps": {"d": 2}}), 204)
        self.assertEqual(json.loads(file.read_text()), {**game, "reps": {"d": 2}})

    def test_minds_drill_counts_two_tabs(self):
        """REQ-403: the drill that shares its file with the game also counts copies from two tabs."""
        status = self.start_server()
        page = {"X_MathLeet": "1", "Referer": "http://127.0.0.1/data/drills/minds.html"}
        for copy in ("a", "b", "b"):
            body = {"day": "Wed Dec 31 2025", "cards": {}, "reps": {"sum": 1}, "repIds": {"sum": [copy]}}
            self.assertEqual(status("/progress/minds", json.dumps(body).encode(), **page)[0], 204)
        self.assertEqual(json.loads(status("/progress/minds", **page)[1])["reps"]["sum"], 2)

    def test_stale_minds(self):
        status = self.start_server()
        path = "/progress/minds"
        file = self.data / "progress/minds.json"
        file.parent.mkdir(exist_ok=True)
        file.write_text(json.dumps({"team": [], "record": 1, "xp": 7}))  # before revisions
        def save(game, **headers):
            return status(path, json.dumps(game).encode(), X_MathLeet="1", **headers)[0]
        old = json.loads(status(path)[1])
        self.assertEqual(save({**old, "record": 0}), 409)  # already-open old game
        self.assertEqual(save(old, X_Minds_Revision="0"), 204)
        self.assertEqual(save({**old, "xp": 0}, X_Minds_Revision="0"), 409)
        latest = json.loads(status(path)[1])
        self.assertEqual((latest["xp"], latest["record"], latest["revision"]), (7, 1, 1))
        self.assertEqual(save(latest, X_Minds_Revision="1"), 204)

    def test_stale_progress(self):
        status = self.start_server()
        for key in ("answers", "starts"):
            path = "/progress/quiz-" + key
            old = {"at": 10, "ok": True}
            miss = {"at": 20, "ok": False}
            right = {"at": 20, "ok": True}
            for rows in ([old, old, miss], [old, old, right], [old, old, right], [old]):
                self.assertEqual(status(path, json.dumps({key: rows}).encode(), X_MathLeet="1")[0], 204)
            self.assertEqual(json.loads(status(path)[1])[key], [old, old, miss, right])

    def test_damaged_study_requests(self):
        """REQ-401: a list of requests that can't be read is kept for repair, and never replaced by a new one."""
        status = self.start_server()
        ask = lambda topic: status("/study", json.dumps({"topic": topic}).encode(), X_MathLeet="1")[0]
        self.assertEqual([ask("Fractions"), ask("Ratios")], [204, 204])
        path = self.data / "study-requests.json"
        whole = path.read_bytes()
        for damaged in (whole[:-1], b"", b"{}", b"\xff"):
            with self.subTest(damaged=damaged):
                path.write_bytes(damaged)
                self.assertEqual(ask("Graphs"), 503)
                self.run_("plan/ask.py", "done", "1", ok=False)
                waiting = subprocess.run([sys.executable, "plan/ask.py", "wait"], cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=10)
                self.assertNotEqual(waiting.returncode, 0)
                self.assertIn("study-requests.json", waiting.stderr)
                self.assertNotIn("Traceback", waiting.stderr)
                self.assertEqual(status("/study")[0], 200)
                self.assertEqual(status("/state")[0], 200)
                # Checking a page goes on without the list.
                self.assertEqual(status("/now", b'{"busy": "tap", "shot": "desk/1"}', X_MathLeet="1")[0], 200)
                (self.data / "checking.json").write_text(json.dumps({"shot": "desk/1", "at": 1, "stage": "reading"}))
                self.assertEqual(json.loads(status("/now")[1])["live"]["stage"], "reading")
                self.assertEqual(path.read_bytes(), damaged)
        path.write_bytes(whole)   # mended: everything is there again
        self.assertEqual(ask("Graphs"), 204)
        self.assertEqual([r["topic"] for r in json.loads(status("/study")[1])["requests"]], ["Graphs", "Ratios", "Fractions"])

    def test_devices(self):
        status = self.start_server(timeout=15)
        found = json.loads(status("/devices")[1])
        for name in ("camera", "mic"):
            for d in found[name]["found"][:1]:
                self.assertEqual(status("/settings", json.dumps({"set": name, "to": d["id"]}).encode(), X_MathLeet="1")[0], 204)
                self.assertEqual(json.loads(status("/devices")[1])[name]["chosen"], {"id": d["id"], "name": d["name"]})
            (self.data / name).write_text("gone-id\nOld One\n")
            self.assertTrue(json.loads(status("/devices")[1])[name]["missing"])
            self.assertEqual(status("/settings", json.dumps({"set": name, "to": "auto"}).encode(), X_MathLeet="1")[0], 204)
            self.assertFalse((self.data / name).exists())
        self.assertEqual(status("/settings", b'{"set":"camera","to":"../x"}', X_MathLeet="1")[0], 400)

    def test_space_check(self):
        status = self.start_server()
        desk = self.data / "desk"
        desk.mkdir()
        (self.data / "voice").write_text("off")
        photo = b"\xff\xd8 a page"
        (desk / "1.jpg").write_bytes(photo)
        (desk / "1.txt").write_text("1.jpg\nsent: whole page\ntaken by: the Space bar")
        status("/now")   # the live window is already open
        self.run_("app/server.py", "--busy", "key", str(desk / "1.jpg"))
        self.assertEqual(status("/photo"), (200, photo))
        self.run_("app/tap.py", "got", str(desk), "1")
        subprocess.run([sys.executable, "app/tap.py", "read"], input="x=1\n1=x", cwd=ROOT, env=self.env, text=True, check=True)
        self.run_("app/tap.py", "judge", "1 holds")
        now = json.loads(status("/now")[1])
        self.assertEqual((now["kind"], now["photo"], now["live"]["lines"][0]["status"]), ("key", False, "holds"))

    def test_server(self):
        status = self.start_server(timeout=60)   # the first look at a lesson waits for Lean
        self.run_("home/study.py", "add", "--course", "c", "--title", "One")
        self.run_("home/study.py", "add", "--course", "c", "--title", "Two")
        (self.data / "current-page.jpg").write_text("private")
        home = status("/")[1].decode()
        self.assertIn("MathLeet", home)
        self.assertEqual(set(re.findall(r'<a [^>]*data-to="(\w+)"', home)), set(re.findall(r'data-view="(\w+)"', home)))   # each tab has its place
        ids = re.findall(r'\bid="([\w-]+)"', home)
        self.assertEqual(set(re.findall(r'\$\("([\w-]+)"\)', home)) - set(ids), set())   # nothing the page uses went missing
        self.assertEqual(len(ids), len(set(ids)))
        library_url = re.search(r'href="([^"]+)">Find an equation', home)[1]
        code, body = status(library_url)  # no checked page has been made yet
        self.assertEqual(code, 200)
        self.assertIn(b'Every equation', body)
        self.assertEqual(status("/graph/graph.html")[0], 200)
        self.assertIn(b"Cathedral", status("/cathedral")[1])
        self.assertIn(b"Collapse", status("/modes")[1])
        self.assertNotIn(b"__NONCE__", status("/modes")[1])
        self.assertIn(b'id="givens"', status("/modes")[1])
        self.assertEqual(status("/progress/givens")[1], b"{}")
        givens = {"saved": "2030-01-01T00:00:00Z", "givens": [{"letter": "x", "kind": "real", "is": "∈ ℝ", "conditions": "x ≠ 0"}]}
        self.assertEqual(status("/progress/givens", json.dumps(givens).encode(), X_MathLeet="1")[0], 204)
        self.assertEqual(json.loads(status("/progress/givens")[1]), givens)
        self.assertEqual(json.loads((self.data / "progress/givens.json").read_text(encoding="utf-8")), givens)
        self.assertEqual(status("/state")[0], 200)   # the home page must not mistake it for a drill
        self.assertEqual(status("/modes/modes.html")[0], 404)
        self.assertEqual(status("/music.js")[0], 200)
        self.assertIn(b"TERMS", status("/jargon.js")[1])
        self.assertIn(b"many jobs", status("/symbols")[1])
        self.assertTrue(any(s["sign"] == "sin" and s["places"] for s in json.loads(status("/symbols.json")[1])["signs"]))
        self.assertEqual(set(json.loads(status("/state")[1])["week"]), {"ready", "resume", "collected", "questions", "next"})
        self.assertIn(b"QuackEvoy", status("/duck.js")[1])
        self.assertIn(b"Wittgenstein", status("/people.js")[1])
        self.assertEqual(status("/action", b'{"do":"next","on":2}', X_MathLeet="1")[0], 204)
        self.assertEqual(json.loads(status("/state")[1])["modules"][0]["title"], "Two")
        for bad in (b'{"do":"remove","on":1}', b'{"do":"done","on":"1"}', b'{"do":"day-done","on":"--help"}', b"[]"):
            self.assertEqual(status("/action", bad, X_MathLeet="1")[0], 400, bad)
        self.assertEqual(status("/action", b'{"do":"done","on":1}')[0], 403)
        for private in ("/data/current-page.jpg", "/data/study.json", "/COACH.md", "/data/lessons/../study.json", "/data/lessons/..%2fstudy.json"):
            self.assertEqual(status(private)[0], 404, private)
        self.assertEqual(status("/", Host="evil.example")[0], 403)
        self.assertIn(b"Great Minds", status("/minds")[1])
        self.assertIn(b"makeQuestion", status("/questions.js")[1])
        self.assertIn(b"QUALITY", status("/gear.js")[1])
        self.assertEqual(json.loads(status("/state")[1])["xp"]["level"], 1)
        self.assertEqual([s["title"] for s in json.loads(status("/state")[1])["suggest"]], ["Two"])
        self.assertEqual(status("/study", b'{"topic":"optics"}', X_MathLeet="1")[0], 204)
        self.assertEqual(json.loads(status("/study")[1])["requests"][0]["topic"], "optics")
        self.assertFalse(json.loads(status("/study")[1])["listening"])
        # Algebra Reps: every lesson comes with the program and is built when it is opened.
        chapters = json.loads(status("/state")[1])["algebra"]
        self.assertEqual((len(chapters), chapters[1]["sections"][0]["ready"], chapters[20]["sections"][5]["ready"]), (21, True, True))   # all 98 are written
        self.assertIn(b"Isolation", status("/algebra/1.1")[1])
        self.assertIn(b"Symmetric Sums Revisited", status("/algebra/20.6")[1])
        self.assertEqual(status("/algebra/99.9")[0], 404)
        self.assertEqual(status("/study", b'{"topic":"optics"}')[0], 403)
        for bad in (b'{"topic":""}', b'{"topic":["x"]}', b"[]"):
            self.assertEqual(status("/study", bad, X_MathLeet="1")[0], 400, bad)
        # Settings: only known values, and only devices that are connected.
        found = json.loads(status("/settings")[1])
        self.assertEqual(found, {"voice": "on", "palm": "off", "level": "2", "trigger": "tap"})
        for change in (("voice", "off"), ("palm", "on"), ("level", "3"), ("trigger", "key"), ("trigger", "palm"), ("trigger", "tap")):
            self.assertEqual(status("/settings", json.dumps(dict(zip(("set", "to"), change))).encode(), X_MathLeet="1")[0], 204)
            self.assertEqual((self.data / change[0]).read_text(), change[1] + "\n")
        self.assertEqual(json.loads(status("/state")[1])["level"], "3")
        for bad in (b'{"set":"level","to":"5"}', b'{"set":"study.json","to":"on"}', b'{"set":"trigger","to":"other"}', b'{"set":["level"],"to":"1"}', b"[]"):
            self.assertEqual(status("/settings", bad, X_MathLeet="1")[0], 400, bad)
        self.assertEqual(status("/settings", b'{"set":"level","to":"1"}')[0], 403)
        # A lesson that is already open is told to show the next page, instead of a second window opening.
        page = b'{"page": "data/lessons/a.html#hint=1"}'
        self.assertEqual(json.loads(status("/now", page, X_MathLeet="1")[1]), {"open": False})
        self.assertEqual(json.loads(status("/now")[1])["page"], "data/lessons/a.html#hint=1")
        self.assertEqual(json.loads(status("/now", page, X_MathLeet="1")[1]), {"open": True})
        self.assertEqual(json.loads(status("/now")[1])["turn"], 2)
        self.assertEqual(status("/now", page)[0], 403)
        # A gesture brings up the window at once, and the page that answers it takes over.
        self.assertIn(b"Reading your page", status("/facet")[1])
        self.assertNotIn(b"__NONCE__", status("/facet")[1])
        status("/now", b'{"busy": "palm"}', X_MathLeet="1")
        now = json.loads(status("/now")[1])
        self.assertEqual((now["busy"], now["busyTurn"], now["turn"]), ("palm", 1, 2))
        self.assertEqual((now["photo"], now["live"], status("/photo")[0]), (False, None, 404))
        # The live screen: the photo at once, then each step of the check as app/tap.py settles it.
        desk = self.data / "desk"
        desk.mkdir()
        (desk / "3.jpg").write_bytes(b"\xff\xd8 a picture")
        (desk / "3.txt").write_text("3.jpg\nsent: double tap")
        self.run_("app/server.py", "--busy", "tap", str(desk / "3.jpg"))
        self.assertEqual(status("/photo"), (200, b"\xff\xd8 a picture"))
        self.assertIsNone(json.loads(status("/now")[1])["live"])
        self.run_("app/tap.py", "got", str(desk), "3")
        self.assertEqual(json.loads(status("/now")[1])["live"]["stage"], "reading")
        (self.data / "voice").write_text("off")
        subprocess.run([sys.executable, "app/tap.py", "read"], input="2x + 1 = 7\n2x = 6\nx = 3", cwd=ROOT, env=self.env, text=True, check=True)
        # Once it has been read, the server lets go of the full photo. A late word about another one changes nothing.
        self.assertEqual((status("/photo")[0], json.loads(status("/now")[1])["photo"], json.loads(status("/now")[1])["busy"]), (404, False, "tap"))
        (desk / "4.jpg").write_bytes(b"\xff\xd8 the next")
        self.run_("app/server.py", "--busy", "tap", str(desk / "4.jpg"))
        self.assertEqual(status("/now", b'{"read": "desk/3"}', X_MathLeet="1")[0], 200)
        self.assertEqual(status("/photo"), (200, b"\xff\xd8 the next"))
        self.assertEqual(status("/now", b'{"read": "desk/4"}')[0], 403)
        self.assertEqual(status("/now", b'{"read": "desk/4"}', X_MathLeet="1")[0], 200)
        self.assertEqual(status("/photo")[0], 404)
        self.run_("app/server.py", "--busy", "tap", str(desk / "3.jpg"))
        self.run_("app/tap.py", "judge", "1-2 holds")
        self.run_("app/tap.py", "done", "two-x", "--skill", "linear equations", "--say", "Both lines hold.")
        now = json.loads(status("/now")[1])
        self.assertEqual((now["live"]["stage"], now["live"]["page"], now["page"], now["busy"]), ("done", "data/lessons/two-x.html", "data/lessons/two-x.html", None))
        self.assertEqual(status("/photo")[0], 404, "nothing is left after the check either")
        (self.data / "level").write_text("1")
        self.assertEqual(json.loads(status("/now")[1])["live"]["level"], "1")
        status("/now", b'{"busy": "tap", "photo": "PGI+", "shot": "x/1"}', X_MathLeet="1")   # not a picture, and the old check isn't shown for a new tap
        self.assertEqual(status("/photo")[0], 404)
        self.assertIsNone(json.loads(status("/now")[1])["live"])
        status("/now", page, X_MathLeet="1")
        self.assertIsNone(json.loads(status("/now")[1])["busy"])
        for bad in (b'{"page": "https://evil.example"}', b'{"page": "data/study.json"}', b'{"busy": "wave"}', b"[]"):
            self.assertEqual(status("/now", bad, X_MathLeet="1")[0], 400, bad)
        self.assertEqual(status("/progress/a", b'{"x":1}')[0], 403)
        self.assertEqual(status("/progress/a", b'{"x":1}', X_MathLeet="1")[0], 204)
        self.assertEqual(json.loads(status("/progress/a")[1]), {"x": 1})
        with ThreadPoolExecutor(12) as pool:   # saves arriving together must all succeed
            codes = list(pool.map(lambda i: status("/progress/b", b'{"n":%d}' % i, X_MathLeet="1")[0], range(60)))
        self.assertEqual(set(codes), {204})
        self.assertEqual(status("/progress/a", b"nope", X_MathLeet="1")[0], 400)


class Rewrites(Case):
    """The legal rewrites. The lines are read back from their LaTeX and worked out here, without the generator's own checker."""
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "algebra"))
        import rewrites
        cls.R = rewrites

    @staticmethod
    def unboxed(s):
        while (at := s.find(r"\x{")) >= 0:
            end, depth = at + 3, 1
            while depth:
                depth += {"{": 1, "}": -1}.get(s[end], 0)
                end += 1
            s = s[:at] + s[at + 3:end - 1] + s[end:]
        return s.replace("{}", "")

    def line(self, s):
        """LaTeX to a function of the letters: a number, None where undefined, or true and false for an equation."""
        s = self.unboxed(s)
        for word, join in (("or", any), ("and", all)):
            if rf"\text{{ {word} }}" in s:
                parts = [self.line(p.replace(r"\;", "")) for p in s.split(rf"\text{{ {word} }}")]
                return lambda at: join(p(at) for p in parts)
        if r"\text{with }" in s:
            main, given = s.split(r"\quad\text{with }")
            name, v = given.split("=")
            main, v = self.line(main), self.line(v)
            return lambda at: main({**at, name.strip(): v(at)})
        sides = re.split(r"(=|\\lt|\\gt|\\le(?!ft)|\\ge|\\ne)", s.replace(r"\;", " "))
        if len(sides) > 1:
            values, near = [self.line(p) for p in sides[::2]], lambda a, b: math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
            test = {"=": near, r"\ne": lambda a, b: not near(a, b), r"\lt": lambda a, b: a < b and not near(a, b), r"\gt": lambda a, b: a > b and not near(a, b),
                    r"\le": lambda a, b: a < b or near(a, b), r"\ge": lambda a, b: a > b or near(a, b)}

            def true(at):
                v = [f(at) for f in values]
                return None not in v and all(test[op](v[i], v[i + 1]) for i, op in enumerate(sides[1::2]))
            true.gaps = [(values[i], values[i + 1]) for i in range(len(values) - 1)]
            return true
        tokens, i = re.findall(r"\\[a-z]+|\d+|\S", s), 0

        def take(want=None):
            nonlocal i
            i += 1
            self.assertTrue(want is None or tokens[i - 1] == want, (s, tokens[i - 1:]))
            return tokens[i - 1]

        def peek():
            return tokens[i] if i < len(tokens) else ""

        def group(close="}"):
            take()
            e = total()
            take(close)
            return e

        def total():
            parts = []
            while not parts or peek() in ("+", "-"):
                sign = {"+": 1, "-": -1}[take()] if peek() in ("+", "-") else 1
                parts.append((sign, product()))
            return lambda at: sum(k * f(at) for k, f in parts)

        def product():
            f = factor()
            while peek() and peek() not in ("+", "-", "}", r"\right"):
                op = take() if peek() in (r"\cdot", r"\div") else r"\cdot"
                f = (lambda a, b: lambda at: a(at) / b(at))(f, factor()) if op == r"\div" else (lambda a, b: lambda at: a(at) * b(at))(f, factor())
            return f

        def factor():
            t = take()
            if t.isdigit():
                f = lambda at: float(t)
            elif t == r"\frac":
                a, b = group(), group()
                f = lambda at: a(at) / b(at)
            elif t == r"\sqrt":
                a = group()
                f = lambda at: math.sqrt(a(at))
            elif t == r"\log":
                take("_"), take("{")
                base = int(take())
                take("}")
                a = factor()
                return lambda at: math.log(a(at)) / math.log(base)
            elif t == r"\left":
                shape = peek()
                a = group(r"\right")
                take({"(": ")", "|": "|"}[shape])
                f = a if shape == "(" else lambda at: abs(a(at))
            else:
                self.assertRegex(t, "^[a-z]$", s)
                f = lambda at: at[t]
            if peek() == "^":
                take()
                n = group()
                return lambda at: f(at) ** int(n(at))
            return f

        whole = total()
        self.assertEqual(i, len(tokens), s)

        def value(at):
            try:
                return float(whole(at))
            except (ZeroDivisionError, ValueError):
                return None
        return value

    def places(self, texts):
        """Many numbers, and wherever the two sides of a line cross."""
        letters = sorted({c for t in texts for c in re.findall(r"[a-z]", re.sub(r"\\text\{[^}]*\}|\\[a-z]+", "", t).split("with")[0])})
        if len(letters) != 1:
            return [dict(zip(letters, v)) for v in ([(a, b) for a in (-9, -4, -2, -1, 0, .5, 1, 2, 3, 7, 16) for b in (-9, -4, -2, -1, 0, .5, 1, 2, 3, 7, 16)] if letters else [()])]
        x, grid = letters[0], [n / 2 for n in range(-190, 200)]
        out = grid + [b ** n for b in (2, 3, 4, 5, 10) for n in range(-3, 6)]
        for t in texts:
            for part in re.split(r"\\text\{ (?:or|and) \}", self.unboxed(t).replace(r"\;", " ")):
                for left, right in getattr(self.line(part), "gaps", []):
                    gap = lambda v: None if None in (left({x: v}), right({x: v})) else left({x: v}) - right({x: v})
                    seen = [(v, gap(v)) for v in grid]
                    for (a, fa), (b, fb) in zip(seen, seen[1:]):
                        if None not in (fa, fb) and fa * fb < 0:
                            for _ in range(60):
                                m = (a + b) / 2
                                fm = gap(m)
                                if not fm:
                                    break
                                a, b, fa = (m, b, fm) if fa * fm > 0 else (a, m, fa)
                            out.append((a + b) / 2)
        return [{x: v} for v in out]

    def agree(self, f, g, at):
        u, v = f(at), g(at)
        return u is v if None in (u, v) or isinstance(u, bool) else math.isclose(u, v, rel_tol=1e-7, abs_tol=1e-7)

    def verify(self, i):
        at_all = self.places([i[k] for k in ("before", "after", "fixed", "condition") if i[k]])
        before, after = self.line(i["before"]), self.line(i["after"])
        apart = [at for at in at_all if not self.agree(before, after, at)]
        self.assertEqual(not apart, i["verdict"] == "legal", (i["id"], i["before"], i["after"], apart[:3]))
        for k in ("before", "after", *(["fixed"] if i["fixed"] else [])):
            self.assertEqual(i[k].count(r"\x{"), len(i["pairs"][k]), i["id"])
        self.assertTrue(i["pairs"]["before"] and i["pairs"]["after"])
        self.assertEqual((len(set(i["rules"])), i["rules"].count(i["rule"])), (4, 1), i["id"])
        self.assertNotRegex(i["why"] + i["rule"], "[–—!]|\\\\x")
        if i["verdict"] == "if":
            self.assertEqual((len(set(i["conditions"])), i["conditions"].count(i["condition"])), (4, 1), i["id"])
            for c in i["conditions"]:   # the right one is enough, and none of the others is
                holds = self.line(c)
                self.assertEqual(any(holds(at) for at in apart), c != i["condition"], (i["id"], i["before"], i["after"], c))
        if i["verdict"] == "not":
            fixed = self.line(i["fixed"])
            self.assertTrue(all(self.agree(before, fixed, at) for at in at_all), (i["id"], i["before"], i["fixed"]))
        if i["test"]:
            at = {k: float(Fraction(str(v))) for k, v in i["test"]["at"].items()}
            self.assertFalse(self.agree(before, after, at), (i["id"], i["test"]))
            if isinstance(before(at), float) or before(at) is None:
                for f, said in ((before, i["test"]["left"]), (after, i["test"]["right"])):
                    self.assertTrue(f(at) is None if said is None else math.isclose(f(at), float(Fraction(str(said))), rel_tol=.01, abs_tol=.01), (i["id"], i["test"]))

    def all_items(self, seeds):
        return [self.R.make(k, s, v) for k in self.R.KINDS for v in self.R.CAN[k] for s in seeds]

    def test_reader(self):   # the reader itself, on lines worked out by hand
        for text, at, want in ((r"-\x{3}^{2} - 6 \x{\left(-3\right)}", {}, 9), (r"\frac{x + 6}{2}", {"x": 4}, 5), (r"2 \div \frac{4}{x}", {"x": 6}, 3), (r"3 \log_{2} x", {"x": 8}, 9), (r"\left|x - 5\right|", {"x": 1}, 4),
                               (r"\sqrt{x}", {"x": -1}, None), (r"x \x{{}-5} = 2", {"x": 7}, True), (r"\x{-3} \lt \x{x} \lt \x{3}", {"x": 3}, False), (r"x^{2} \quad\text{with } x = \x{-2}", {}, 4)):
            got = self.line(text)(at)
            self.assertTrue(got is want if want in (None, True, False) else math.isclose(got, want), (text, got))

    def test_sum_of_squares_feedback(self):
        for seed in (10, 11):
            d = self.R.make("difference-of-squares", seed, "not")
            self.assertIn("common factor of $4$", d["why"])
            self.assertIn("linear factors", d["why"])
            self.assertNotEqual(d["before"], d["fixed"])

    def test_every_kind(self):
        self.assertGreaterEqual(len(self.R.KINDS), 25)
        for k, can in self.R.CAN.items():
            self.assertLessEqual({"legal", "not"}, set(can), k)
        for i in self.all_items(range(5)):
            self.verify(i)

    def test_more_seeds(self):
        for i in self.all_items(range(100, 105)):
            self.verify(i)

    def test_typeset(self):
        items = self.all_items(range(20))
        for i, done in zip(items, self.R.typeset(items)):
            text = json.dumps(done)
            self.assertNotIn("$", text)
            for k in ("before", "after"):   # each box keeps the number of its pair, wherever KaTeX puts it
                self.assertEqual(sorted(map(int, re.findall(r'data-box="(\d)"', done[k]))), sorted(i["pairs"][k]), i["id"])
            self.assertIn(done["rule"], done["rules"])

    def test_batch(self):
        R = self.R
        for seed in range(30):
            items = R.batch(seed=seed, misses=["log-form", "cancel"])
            self.assertEqual(items, R.batch(seed=seed, misses=["log-form", "cancel"]))
            self.assertEqual(([i["kind"] for i in items[:2]], len({(i["before"], i["after"]) for i in items})), (["log-form", "cancel"], 10))
            for n in (2, 3, 10):
                self.assertGreater(len({i["verdict"] for i in R.batch(["distribute"], n, seed)}), 1)
        self.assertEqual(R.make("cancel", 7, "if"), R.make("cancel", 7, "if"))
        for bad in (("nothing", 1, None), ("distribute", 1, "if")):
            self.assertRaises(ValueError, R.make, *bad)
        a = lambda kind, ok: {"kind": kind, "ok": ok}
        self.assertEqual(R.missed({"answers": [a("cancel", False), a("distribute", False), a("cancel", True), a("log-form", False), a("gone", False), 3]}), ["log-form", "distribute"])
        for odd in ([], None, {"answers": 4}):
            self.assertEqual(R.missed(odd), [])
        self.assertIn("log-form", self.run_("algebra/rewrites.py", "--list"))
        self.assertIn("test:", self.run_("algebra/rewrites.py", "--show", "cancel"))
        self.run_("algebra/rewrites.py", "--show", "nothing", ok=False)

    def test_route(self):
        (self.data / "progress").mkdir()
        (self.data / "progress" / "algebra-rewrites.json").write_text('{"answers": [{"kind": "flip-sign", "ok": false}]}')
        server = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(lambda: (server.terminate(), server.wait()))
        for _ in range(100):
            if (self.data / "server-url").exists() and (self.data / "server-url").read_text():
                break
            time.sleep(.05)
        url = (self.data / "server-url").read_text()

        def get(path):
            try:
                with urllib.request.urlopen(url + path, timeout=20) as r:
                    return r.status, r.read().decode(), r.headers
            except urllib.error.HTTPError as e:
                return e.code, "", e.headers
        code, page, headers = get("/rewrites")
        self.assertEqual(code, 200)
        self.assertNotRegex(page, "__NONCE__|KATEX\\*/")
        self.assertIn("font-src data:", headers["Content-Security-Policy"])
        self.assertIn("function mountRewrites", get("/rewrites.js")[1])
        mixed = json.loads(get("/rewrites.json")[1])
        self.assertEqual((len(mixed["items"]), mixed["items"][0]["kind"], set(mixed["kinds"])), (10, "flip-sign", set(self.R.KINDS)))
        some = json.loads(get("/rewrites.json?kinds=cancel,log-form&n=4")[1])["items"]
        self.assertEqual((len(some), {i["kind"] for i in some}), (4, {"cancel", "log-form"}))
        self.assertIn("katex", some[0]["before"])
        for bad in ("n=0", "n=21", "n=-1", "n=x", "n=", "n=%C2%B2", "kinds=nothing", "kinds=cancel,../x"):
            self.assertEqual(get("/rewrites.json?" + bad)[0], 400, bad)


class Ideas(unittest.TestCase):
    """The equation and picture beside each suggestion on the menu."""
    @classmethod
    def setUpClass(cls):
        sys.path[:0] = [str(ROOT / "home"), str(ROOT / "algebra")]
        import ideas
        import lines
        cls.ideas, cls.lines = ideas, lines

    def true(self, claim):
        kind, *c = claim
        if kind == "fact": return self.lines.truth(c[0], {})
        if kind == "same": return c[0] == c[1] or (isinstance(c[0], (int, float)) and abs(c[0] - c[1]) < 1e-9)
        f = c[0]
        if kind == "on": return abs(f(c[1]) - c[2]) < 1e-9
        if kind == "slope": return abs((f(c[1] + 1e-5) - f(c[1] - 1e-5)) / 2e-5 - c[2]) < 1e-5
        if kind == "area":
            a, b, value = c[1:]
            return abs(sum(f(a + (b - a) * (i + .5) / 2000) for i in range(2000)) * (b - a) / 2000 - value) < 1e-5
        self.fail(kind)

    def test_numbers(self):
        """Every number in a picture is worked out again. A wrong one would be caught."""
        for name, i in self.ideas.IDEAS.items():
            claims = i["draw"]().claims
            with self.subTest(name):
                self.assertTrue(claims, "nothing to check")
                for claim in claims: self.assertTrue(self.true(claim), claim[1:])
        self.assertFalse(self.true(("fact", "2+2=5")) or self.true(("on", lambda x: x, 1, 2)) or self.true(("slope", lambda x: x, 1, 2)) or self.true(("area", lambda x: x, 0, 1, 1)) or self.true(("same", 1, 2)))

    def test_shown(self):
        """One gold piece in the equation and gold in the picture. Every equation of the library has its own idea."""
        library = json.loads((ROOT / "facet/library.json").read_text(encoding="utf-8"))
        self.assertEqual(set(library) - set(self.ideas.IDEAS), set())
        self.ideas.tex.typeset([])
        for name in self.ideas.IDEAS:
            with self.subTest(name):
                x = self.ideas.shown(name)
                self.assertTrue(x["eq"].startswith("<math") and x["eq"].endswith("</math>"))
                self.assertEqual("mathcolor" in x["eq"], name != "implication")   # there the gold is the one F in the table
                self.assertIn(self.ideas.GOLD, x["svg"])
                self.assertNotIn("<script", x["svg"] + x["eq"])

    def test_suggestions(self):
        """Each suggestion has its picture, or none. The order and what the button does stay the same, and a picture that can't be made never stops the menu."""
        source, server = ROOT / "app/server.py", types.ModuleType("server")   # only its functions: the lines at the end start it
        server.__file__ = str(source)
        exec(compile(source.read_text(encoding="utf-8").split("\nif sys.argv[1:2]")[0], str(source), "exec"), server.__dict__)
        modules = [{"title": "The chain rule", "course": "c", "done": False}]
        mistakes = [{"topic": "Spanish verbs", "fixed": None}]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "lessons").mkdir()
            (Path(d) / "lessons/a.json").write_text('{"uses": ["ftc"]}')
            old, server.DATA = server.DATA, Path(d)
            try:
                found = server.suggest(modules, 3, mistakes, {})
                real, self.ideas.IDEAS["chain-rule"] = self.ideas.IDEAS["chain-rule"], {"eq": r"\nonsense{", "says": "", "draw": None}
                self.ideas.made.pop("chain-rule", None)
                try:
                    with contextlib.redirect_stderr(io.StringIO()): self.assertIsNone(server.suggest(modules, 0, [], {})[0]["idea"])
                finally: self.ideas.IDEAS["chain-rule"] = real
            finally: server.DATA = old
        self.assertEqual([(x["title"], x["do"]) for x in found], [("The chain rule", "Start"), ("Spanish verbs", "Practice"), ("Substitution in an integral", "Look"), ("Flashcards", "Review")])
        self.assertEqual([x["idea"] and x["idea"]["says"] for x in found[:3]], [self.ideas.IDEAS["chain-rule"]["says"], None, self.ideas.IDEAS["u-sub"]["says"]])
        self.assertEqual(found[3]["cards"], 3)

    def test_match(self):
        """A title gets the idea it is about. When none fits there is no picture, not an unrelated one."""
        for title, want in (("Radius of convergence", "radius"), ("Truth tables for p → q", "implication"), ("Integration by parts", "by-parts"), ("completing the square", "complete-square"), ("U-substitution", "u-sub"),
                            ("Product rule for counting outfits", None), ("Counting: the product rule", None), ("The product rule", "product-rule"),
                            ("Substitution", None), ("Factor a quadratic", "factor-pairs"), ("Spanish verbs", None), ("Optics", None), ("Integrals", None), ("Partial fractions", None), ("Decaying buildings", None), ("Triangle inequality", None), ("", None)):
            with self.subTest(title): self.assertEqual(self.ideas.find(title), want)
        self.assertIsNone(self.ideas.shown(None))
        for name, words in self.ideas.WORDS: self.assertIn(name, self.ideas.IDEAS)


class AvaSession(Case):
    """The handwriting session, with a camera and a voice that are only stand-ins."""
    def session(self, name, steps=None):
        import ava_session as ava
        with patch.object(ava, "DATA", self.data):
            session = ava.Session(self.data / name, steps)
        self.addCleanup(session.plan_file.close)
        self.addCleanup(shutil.rmtree, session.settings, True)
        return session

    def test_cue_time(self):
        for source in ("timestamp", "mtime"):
            with self.subTest(source):
                session = self.session(source, [])
                if source == "mtime":   # copying the note out of a resumed feed must preserve its time
                    session.plan_file.close()
                    session = self.session(source)
                def cue(step):
                    for n, when in enumerate((100.5, 102.5), 1):
                        (session.feed / f"{n}.jpg").touch()
                        note = session.feed / f"{n}.txt"
                        note.write_text(f"sent\ntapped at: {when}\n" if source == "timestamp" else "sent")
                        os.utime(note, (104 if source == "timestamp" else when,) * 2)
                session.tell, session.say = cue, lambda words: None
                session.start_camera = lambda: True
                with patch("ava_session.time.time", return_value=101), patch("ava_session.subprocess.run"):
                    self.assertTrue(session.step(dict(say="Write.", lines=[], truth=["x"], tests="line")))
                self.assertEqual([(r["photo"], r["tests"]) for r in session.key], [(1, "extra"), (2, "line")])

    def test_saved_before_view(self):
        session = self.session("view", [])
        session.start_camera = lambda: True
        session.ready = lambda setup, **kw: "ready" if not (session.photos / "1.txt").exists() else "q"
        def cue(step):
            (session.photos / "1.jpg").touch()
            (session.photos / "view.txt").write_text("Move the page.")
            (session.photos / "1.txt").write_text("tapped at: 102.1")
        session.tell, session.say = cue, lambda words: None
        with patch("ava_session.time.time", return_value=101), patch("ava_session.subprocess.run"):
            self.assertTrue(session.step(dict(setup="Notebook.", say="Write.", truth=["x"], tests="line")))
        self.assertEqual(session.key[-1]["photo"], 1)

    def test_patience(self):
        """A page that never fits the view can't hold up the second recording."""
        session = self.session("patience", [])
        said, now = [], [0.]
        (session.photos / "view.txt").write_text("Part of your page may be out of view.")
        def typed(seconds):
            now[0] += 1
            self.assertLess(now[0], 30, "still waiting")
        session.typed, session.say, session.camera = typed, said.append, types.SimpleNamespace(poll=lambda: None)
        with patch("ava_session.time.monotonic", lambda: now[0]):
            self.assertEqual(session.ready("Notebook.", patience=25), "ready")
        self.assertEqual(said[-1], "That's close enough. Let's start.")

    def test_leftover_pairs(self):
        session = self.session("resume", [])
        for run in range(3):
            feed = session.feed
            (feed / "1.jpg").write_text(str(run))
            (feed / "1.close.jpg").write_text("detail")
            (feed / "1.txt").write_text(f"close-up: {feed}/1.close.jpg")
            (feed / "2.jpg").write_text("unfinished")
            session.plan_file.close()  # interrupted before it could drain the feed
            session = self.session("resume")
            self.assertEqual(len(session.key), run + 1)
            photo = session.key[-1]["photo"]
            self.assertEqual(photo, 2 * run + 1)
            self.assertEqual((session.photos / "2.jpg").read_text(), "unfinished")
            self.assertEqual(session.key[-1]["tests"], "extra")
            self.assertEqual((session.photos / f"{photo}.jpg").read_text(), str(run))
            self.assertEqual((session.photos / f"{photo}.txt").read_text(), f"close-up: {session.photos}/{photo}.close.jpg")

    def test_session(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import ava_session as ava
        self.assertEqual(ava.aloud("x² − 3x + ½ = 0"), "x squared minus three x plus one half equals zero")
        for seed in range(40):   # the changes really are in what the page should hold, and one time nothing changes
            last = ava.plan(random.Random(seed))[-1][1]
            changed = [sum(x != y for x, y in zip(a["truth"], b["truth"])) for a, b in zip(last, last[1:])]
            self.assertEqual([c for c, s in zip(changed, last[1:]) if s["tests"] == "change: nothing"], [0])
            self.assertLessEqual(max(changed), 1)
        stubs = self.data / "programs"
        stubs.mkdir()
        (stubs / "say").write_text(f'#!/bin/sh\ncat >> "{self.data}/said"\n')
        (stubs / "afplay").write_text("#!/bin/sh\n")
        fake = stubs / "camera"   # a photo each time the test asks for one
        fake.write_text('#!/bin/sh\nfor last; do :; done\necho "$MATHLEET_DATA" > "$last/../settings"\necho $$ > "$last/pid"\nexec sleep 60\n')
        for f in stubs.iterdir(): f.chmod(0o755)
        steps = [("One", [{"say": "Empty desk.", "lines": [], "truth": [], "tests": "no paper", "empty": True}, {"say": "Write.", "lines": ["x = 1"], "truth": ["x = 1"], "tests": "normal", "setup": "Open your notebook."},
                          {"say": "Skip me.", "lines": [], "truth": ["x = 2"], "tests": "skipped"}, {"say": "Last.", "lines": [], "truth": ["x = 3"], "tests": "last"}])]
        code = f"""import sys, json
sys.path.insert(0, {str(ROOT / 'tests')!r})
import ava_session as a
from pathlib import Path
a.time.time = lambda t=a.time.time: t() * 20
session = a.Session(Path({str(self.data / 'out')!r}), json.loads({json.dumps(steps)!r}), [{str(fake)!r}])
poll = session.typed
def typed(seconds):
    Path({str(self.data / 'waiting')!r}).write_text(Path({str(self.data / 'said')!r}).read_text())
    return poll(seconds)
session.typed = typed
session.run()
"""
        p = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env={**self.env, "PATH": f"{stubs}:{os.environ['PATH']}"})
        def until(words, count=1):
            path = self.data / "waiting"   # Ava has finished speaking and is waiting for a tap
            end = time.monotonic() + 15
            while time.monotonic() < end:
                if path.exists() and path.read_text().count(words) >= count: return
                time.sleep(0.03)
            self.fail(words)
        until("Good. No picture.")
        until("x equals one")
        (self.data / "out/photos/1.jpg").touch()
        (self.data / "out/photos/1.txt").write_text(f"tapped at: {time.time() * 20}")
        until("Skip me.")
        p.stdin.write("s\n"); p.stdin.flush()
        until("Last.")
        p.stdin.write("b\n"); p.stdin.flush()   # nothing to take again right after a skip: she only repeats herself
        until("Last.", 2)
        (self.data / "out/photos/2.jpg").touch()
        (self.data / "out/photos/2.txt").write_text(f"tapped at: {time.time() * 20}")
        p.wait(timeout=20)   # closing stdin would ask Ava to quit
        out, err = p.communicate(timeout=20)
        self.assertEqual((p.returncode, err), (0, ""))
        key = json.loads((self.data / "out/key.json").read_text(encoding="utf-8"))
        self.assertEqual([(k["photo"], k["tests"], k["truth"]) for k in key], [(None, "no paper", []), (1, "normal", ["x = 1"]), (None, "skipped", None), (2, "last", ["x = 3"])])
        self.assertFalse(Path((self.data / "out/settings").read_text().strip()).exists(), "its settings are cleaned up")
        self.assertNotIn("x = 3", out)   # the terminal shows only what has to be written

    def test_filmed_report(self):
        """Each request counts what was seen until the next one: a miss, a false tap and a lost second tap are all named."""
        import recording_report
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            recording_report.filmed(["1 .5 .5 .9 1", "# prompt 10 laptop Scroll.", "# saw 12 tap .5 .01", "# prompt 20 tap Middle.", "# saw 22 tap .5 .2", "# prompt 30 tap Bottom.",
                                     "# prompt 40 two Twice.", "# saw 42 tap .5 .2", "# prompt 50 light Move it.", "# saw 52 tap .5 .2", "# prompt 60 none Write."])
        self.assertEqual(out.getvalue().splitlines(), ["On the laptop, none: 0 of 1 right", "One double tap: 1 of 2 right", "Two double taps: 0 of 1 right", "Ordinary work, none: 1 of 1 right",
                                                      "Wrong:", "  laptop: Scroll. 1 seen, 0 asked for", "  tap: Bottom. 0 seen, 1 asked for", "  two: Twice. 1 seen, 2 asked for"])

    def test_second(self):
        """Eleven minutes by the clock: a bell never overlaps the next cue, a miss never holds it up, and every photo lands in its own stretch."""
        import ava_session as ava
        import recording_report
        camera = self.data / "bin/deskshot"
        camera.parent.mkdir()
        camera.write_text('#!/bin/sh\nfor feed; do :; done\necho whole > "$feed/view.txt"\necho $$ > "$feed/pid"\nexec sleep 60\n')
        camera.chmod(0o755)
        now, n, said, bells, takes = [1000.], [0], [], [], []
        def shot(feed, when, how="tapped at: "):
            n[0] += 1
            (feed / f"{n[0]}.jpg").touch()
            (feed / f"{n[0]}.txt").write_text(f"{how}{when}" if how else "sent")
            if not how: os.utime(feed / f"{n[0]}.txt", (when, when))
        feed = lambda: next((self.data / "handwriting").glob("*/photos"))
        def say(session, words):
            said.append((now[0], words))
            now[0] += len(words.split()) / 2.5   # 150 words a minute
            if words == "Blue.": shot(session.feed, now[0])   # writing passed for a tap
        def poll(session, seconds):
            now[0] += seconds
            if (session.feed / "take").exists():
                (session.feed / "take").unlink()
                takes.append(now[0])
                shot(session.feed, now[0], "")
            return "again" if "Take a break" in said[-1][1] else None
        def bell():
            bells.append(now[0])
            if len(bells) % 4: shot(feed(), now[0] + 1)   # every fourth tap is missed
        out = io.StringIO()
        with patch.object(ava, "ROOT", self.data), patch.object(ava, "DATA", self.data), \
             patch.object(ava, "time", types.SimpleNamespace(time=lambda: now[0], sleep=time.sleep, monotonic=time.monotonic)), \
             patch.object(ava.Session, "say", say), patch.object(ava.Session, "typed", poll), patch.object(ava, "bell", bell), \
             patch.object(sys, "argv", ["ava_session.py", "--second"]), contextlib.redirect_stdout(out):
            ava.main()
        folder = feed().parent
        rows = json.loads((folder / "key.json").read_text())
        kinds = lambda kind: [r for r in rows if r["tests"] == kind]
        for part in (1, 2):
            some = [r for r in rows if r["part"] == part]
            self.assertLess(some[-1]["end"] - some[0]["start"], 345, "six minutes with the introduction")
            self.assertEqual(len([r for r in some if r["tests"] == "tap"]), 18)
        self.assertEqual([len(r["photos"]) for r in kinds("writing")], [0, 1, 0, 0, 0] * 2)
        self.assertEqual([len(r["photos"]) for r in kinds("page")], [1, 1])
        self.assertFalse(any(r["photos"] for r in kinds("moving")))
        self.assertEqual([len(r["photos"]) for r in kinds("tap") + kinds("bare desk")], [int(i % 4 > 0) for i in range(1, 38)])
        self.assertEqual([r["start"] for r in kinds("tap") + kinds("bare desk")], bells)
        for a, b in zip(rows, rows[1:]): self.assertLessEqual(a["end"], b["start"] + 0.01)
        for start, words in said:   # nothing is said while a tap is awaited
            self.assertFalse(any(b < start < b + 4.9 for b in bells), words)
        for words, wait in [(w, 3.5) for w in ava.TAPS] + ava.PEN: self.assertLess(len(words.split()) / 2.5, wait, words)
        self.assertIsNone(re.search("[½⅓¼]", out.getvalue()), "too small to tell apart in a terminal")
        self.assertIn("Tell Claude: the second recording is done.", out.getvalue())
        (folder / "clock.txt").write_text("500\n")
        (folder / "fingers-1.txt").write_text("1 0.5 0.5\n" + "".join(f"# gesture {b - 499} 0 0\n" for b in bells[:18]))
        blind = self.run_("tests/recording_report.py", folder)
        self.assertIn("Taps: 18 seen, 14 with a photo, of 18", blind)
        self.assertIn("Taps: 0 seen, 13 with a photo, of 18", blind)
        self.assertIn("1 photos, in 75 seconds", blind)
        self.assertNotIn("black:", blind)
        self.assertIn("black:", self.run_("tests/recording_report.py", folder, "--answers"))

    def test_framing_refusals_and_resume(self):
        """REQ-117. Run the real command twice. The stand-ins use text markers, never a camera or voice."""
        programs = self.data / "bin"
        programs.mkdir()
        script = self.data / "tests/ava_session.py"
        script.parent.mkdir()
        shutil.copy(ROOT / "tests/ava_session.py", script)
        (programs / "say").write_text('#!/bin/sh\ncat >> "$FIXTURE/said"\n')
        (programs / "afplay").write_text('#!/bin/sh\necho bell >> "$FIXTURE/bells"\n')
        (programs / "deskshot").write_text('''#!/bin/sh
for folder; do :; done
[ ! -f "$folder/pid" ] || exit 2
sh -c 'echo child-stdout; echo child-stderr >&2; sleep 0.02'
if [ "${folder##*/}" = photos ]; then
    echo intro > "$folder/1.jpg"
    echo sent > "$folder/1.txt"
    echo '0.1	Put the notebook in view.' > "$folder/refused.txt"
fi
echo "$folder" > "$FIXTURE/feed"
echo $$ > "$folder/pid"
exec sleep 90
''')
        for p in programs.iterdir(): p.chmod(0o755)
        env = {**self.env, "FIXTURE": str(self.data), "PATH": f"{programs}:{os.environ['PATH']}"}
        def run(*args):
            p = subprocess.Popen([sys.executable, script, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, env=env)
            self.addCleanup(lambda: p.communicate("q\n", timeout=10) if p.poll() is None else None)
            return p
        def read(name):
            path = self.data / name
            return path.read_text() if path.exists() else ""
        def wait(name, words):
            end = time.monotonic() + 8
            while words not in read(name) and time.monotonic() < end: time.sleep(0.03)
            self.assertIn(words, read(name))
        def command(p, word):
            p.stdin.write(word + "\n"); p.stdin.flush()
        def stop(p):
            out, err = p.communicate("q\n", timeout=10)
            self.assertEqual((p.returncode, err), (0, ""))
            self.assertNotIn("child-stdout", out)
            return out

        p = run()
        wait("bells", "bell")
        photos = Path(read("feed").strip())
        folder = photos.parent
        self.assertGreaterEqual((photos / "pid").stat().st_mtime_ns, (self.data / "feed").stat().st_mtime_ns,
                                "pid announces that setup is finished")
        command(p, "s")   # skip the 14-second empty-desk trial
        wait("said", "open to a clean page")
        time.sleep(2.2)   # a refusal identifies the newer camera even before its first view report
        self.assertNotIn("Pick up your black pen", read("said"))
        (photos / "view.txt").write_text("Move the notebook to the left.\n")
        wait("said", "Move the notebook to the left.")
        self.assertNotIn("Pick up your black pen", read("said"))
        (photos / "view.txt").write_text("whole\n")
        wait("said", "Pick up your black pen")
        with (photos / "refused.txt").open("a") as f:
            f.write("12.1\tTap on the page.\n12.5\tMove your hand"); f.flush()
            wait("said", "Tap on the page.")
            f.write(" away.\n")
        wait("said", "Move your hand away.")
        (photos / "2.jpg").write_text("original")
        (photos / "2.txt").write_text("sent")
        wait("said", "Write these two lines")
        command(p, "b")
        wait("said", "Put the last page back")
        out = stop(p)   # an unfinished retake must leave the original answer intact
        for words in ("Move the notebook to the left.", "Tap on the page.", "Move your hand away."):
            self.assertEqual(out.count(words), 1)
        key = lambda: json.loads((folder / "key.json").read_text())
        before = key()
        self.assertEqual([(k["tests"], k["photo"]) for k in before], [("extra", 1), ("no paper", None), ("normal", 2)])
        plan = (folder / "plan.json").read_text()
        lines = json.loads(plan)[1][1][0]["lines"]
        (self.data / "said").write_text("")
        (self.data / "bells").write_text("")
        p = run("--resume", folder)
        wait("said", "Write these two lines")
        wait("bells", "bell")
        wait("feed", "camera-")
        feed = Path(read("feed").strip())
        self.assertNotEqual(feed, photos)
        (feed / "1.jpg").write_text("resumed")
        (feed / "1.close.jpg").write_text("detail")
        (feed / "1.txt").write_text(f"close-up: {feed}/1.close.jpg")
        wait("said", "A clean page, and still the black pen")
        out = stop(p)
        self.assertNotIn("Tap on the page.", out)
        self.assertNotIn("Pick up your black pen", out)
        self.assertIn("\n        ".join(lines), out)
        self.assertEqual((folder / "plan.json").read_text(), plan)
        self.assertEqual(key()[:-1], before)
        self.assertEqual((key()[-1]["photo"], key()[-1]["truth"]), (3, lines))
        self.assertEqual([(photos / path).read_text() for path in ("1.jpg", "2.jpg", "3.jpg", "3.close.jpg", "3.txt")],
                         ["intro\n", "original", "resumed", "detail", f"close-up: {photos.resolve()}/3.close.jpg"])


class CameraCompare(Case):
    def compare(self, interrupt=False):
        import camera_compare as compare
        cameras = [dict(id=k, name=k.upper(), kind=v) for k, v in
                   [("face", "built in, faces you"), ("desk", "desk view"), ("usb", "webcam"), ("ios", "phone")]]
        chosen = []
        def deskshot(args, *, env, **kw):
            settings = Path(env["MATHLEET_DATA"])
            self.assertNotEqual(settings, self.data)
            if args[1:] == ["--camera", "--json"]:
                return subprocess.CompletedProcess(args, 0, json.dumps(cameras))
            if args[1] == "--camera":
                chosen.append(args[2])
                (settings / "camera").write_text(args[2])
            else:
                self.assertIn("--whole", args)
                self.assertIn("--tap", args)
                device = (settings / "camera").read_text()
                if device == "usb":
                    if interrupt: raise KeyboardInterrupt
                    raise subprocess.CalledProcessError(4, args, stderr="busy")
                Path(args[-1]).write_text(device)
            return subprocess.CompletedProcess(args, 0, "")
        out = io.StringIO()
        with patch.object(compare, "DATA", self.data), patch.object(compare.subprocess, "run", side_effect=deskshot), patch("builtins.input", return_value=""), contextlib.redirect_stdout(out):
            if interrupt:
                with self.assertRaises(KeyboardInterrupt): compare.main()
            else: compare.main()
        folder, = (self.data / "handwriting").glob("*-cameras")
        self.assertIn(str(folder), out.getvalue())
        return out.getvalue(), chosen, folder, json.loads((folder / "key.json").read_text())

    def test_same_page(self):
        out, chosen, folder, key = self.compare()
        self.assertEqual(chosen, ["desk", "usb", "ios"])
        self.assertFalse((self.data / "camera").exists())
        for size in ("normal", "half size"):
            lines = key["page"][size]
            self.assertEqual(len(lines), 3)
            for symbol in "½⅓¼²³+−": self.assertIn(symbol, "".join(lines))
            for line in lines: self.assertIn(__import__("ava_session").shown(line), out)
        desk, usb, phone = key["cameras"]
        for row, device in ((desk, "desk"), (phone, "ios")):
            self.assertEqual((folder / row["photo"]).read_text(), device)
            self.assertEqual(row["name"], device.upper())
        self.assertIn("busy", usb["error"])
        self.assertIn("Tell Claude: the camera comparison is done.", out)

    def test_interrupt(self):
        choice = self.data / "camera"
        choice.write_bytes(b"saved-id\nMy camera\n")
        _, chosen, folder, key = self.compare(interrupt=True)
        self.assertEqual(choice.read_bytes(), b"saved-id\nMy camera\n")
        self.assertEqual(chosen, ["desk", "usb"])
        self.assertEqual((folder / key["cameras"][0]["photo"]).read_text(), "desk")


class Changes(Pages):
    """What changed from one written line to the next, on the check page."""
    def test_between(self):
        sys.path.insert(0, str(ROOT / "facet"))
        import moves
        pairs = lambda a, b: [(p["was"], p["now"], p["crossed"]) for p in (moves.between(a, b) or ("", []))[1]]
        self.assertEqual(pairs("$2x+3=11$", "$2x=11-3$"), [("$+ 3$", "$- 3$", True)])
        self.assertEqual(pairs("$x^2-x=6$", "$x^2-x-6=0$"), [("$6$", "$- 6$", True)])
        self.assertEqual(pairs("$2x=8$", "$x=4$"), [("$2 x$", "$x$", False), ("$8$", "$4$", False)])
        self.assertEqual(pairs(r"$\frac12+x$", r"$\frac24+x$"), [(r"$\frac{1}{2}$", r"$\frac{2}{4}$", False)])
        self.assertEqual(pairs("$x + 1 &lt; 3$", "$x &lt; 3 - 1$"), [("$+ 1$", "$- 1$", True)], "written lines are escaped for the page")
        same = moves.between("$2x+3=11$", "$2x=11-3$")[0]
        self.assertEqual(re.sub(r"\\x|[{}\s]", "", same), "$2x=11-3$", "the line itself stays as written")
        for a, b in (("$x>3$", "$x<3$"), ("$x=1$", "$x=1$"), ("so $x=1$", "$x=2$"), ("$3(x+1$", "$3(x+2$"), (r"$x \text{ or } y$", "$x$"), (r"$3x\mathbin{\boxed{?}}6=18$", "$3x=12$"), ("$a$", "$b+c+d$"), (r"$\begin{cases}x=1\\y=2\end{cases}$", "$x=1$"), ("$$", "$x$"), ("$+$", "$x$")):
            self.assertIsNone(moves.between(a, b), f"{a} to {b}: nothing useful to show")

    def quick(self, *lines):
        item = {"math": "$2x + 3 = 11$", "status": "recheck", "here": True, "lines": list(lines)}
        return {"brief": True, "title": "T", "problem": "$2x + 3 = 11$", "answer": {"title": "Check", "html": "<p>Line 2</p>", "say": "Line two."}, "work": {"items": [item]}}

    def test_page(self):
        card = self.made(self.quick({"math": "$2x = 11 - 3$", "status": "holds"}, {"math": "$x^2 = 8$", "status": "recheck"}))["work"]["html"]
        self.assertIn("on the other side, with the opposite sign", card)
        self.assertEqual(card.count('class="shift"'), 2)
        self.assertIn('data-box="1"', card)
        page = self.quick({"math": "$2x + 3 = 11$", "status": "holds", "rule": {"id": "squaring", "fit": {"n": "4"}}})
        made = self.made(page)
        self.assertIn("What line 1 uses: <b>Squaring</b>", made["work"]["html"])
        self.assertIn("Here it is", made["work"]["html"])
        self.assertIn("squaring:n", made["tints"])
        page["work"]["items"][0]["lines"][0]["rule"]["fit"] = {"zz": "4"}
        self.made(page, ok=False)

    def test_no_rule_on_a_mistake(self):
        self.made(self.quick({"math": "$2x = 14$", "status": "recheck", "rule": {"id": "squaring"}}), ok=False)
        code = """import sys, json
sys.argv = ["tap.py"]; src = open("app/tap.py").read(); at = src.index("def name_rules"); words = str; from pathlib import Path; import re; ROOT = Path(".")
exec(src[at:src.index("\\n\\n\\n", at)])
live = {"lines": [{"status": "holds"}, {"status": "recheck"}]}
name_rules(live, ["1 power-rule n=3"]); assert live["lines"][0]["rule"] == {"id": "power-rule", "fit": {"n": "3"}}
for bad in ("2 power-rule n=3", "1 no-such-rule", "1 power-rule zz=3", "9 power-rule", "power-rule"):
    try: name_rules(live, [bad])
    except SystemExit: continue
    raise AssertionError(bad)"""
        self.run_("-c", code)


# Only its own tests: the ones it inherits run in Pages already.
for _name in [n for n in dir(Pages) if n.startswith("test_")]:
    setattr(Changes, _name, None)


class Connect(Case):
    """How ideas belong together: the question, what comes of it, and the menu's Today."""
    start_server = Server.start_server

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ROOT / "home"))
        import connect
        self.c = connect
        old, connect.DATA = connect.DATA, self.data
        self.addCleanup(setattr, connect, "DATA", old)

    def test_every_link(self):
        """Every link between two formulas has its own question and an answer that can be typeset, and nothing is left over."""
        lib, asked = self.c.library(), self.c.questions()
        self.assertEqual(set(asked), {"~".join(sorted((a, b))) for a, e in lib.items() for b, _ in e["links"]})
        for key, (ask, why) in self.c.tex.fill(asked).items():
            self.assertTrue(ask.rstrip().endswith("?"), key)
            self.assertNotIn("$", ask + why, key)
            self.assertNotIn("**", why, key)
        for e in lib.values():
            self.assertNotIn(r"\p{", self.c.plain(e["equation"]))

    def test_kin(self):
        """What a formula is built from and leads to are the same relation, read from its two ends. What it is confused with is never itself."""
        sys.path.insert(0, str(ROOT / "facet"))
        import make_facet
        lib = make_facet.read("library.json")
        cards = {c["id"]: c for c in make_facet.library_cards(list(lib), lib, [])}
        for name, c in cards.items():
            for other, title in c["from"]:
                self.assertIn([name, lib[name]["title"]], cards[other]["to"])
                self.assertEqual(title, lib[other]["title"])
        self.assertEqual(sum(len(c["from"]) for c in cards.values()), sum(len(c["to"]) for c in cards.values()))
        confused = make_facet.read("confused.json")
        self.assertLessEqual(set(confused), set(lib))
        for name, (other, tell) in make_facet.tex.fill(confused).items():
            self.assertNotEqual(name, other)
            self.assertNotIn("$", other + tell, name)
        self.assertEqual(cards["product-rule"]["confused"][:2], ["chain-rule", "Chain rule"])
        self.assertEqual(cards["ftc"]["confused"][:2], [None, "The indefinite integral"])

    def test_about(self):
        """The formulas come from what the page names, from the rules on its lines, or from its title. Otherwise there is no question."""
        rule = {"lines": [{"math": "x", "rule": {"id": "chain-rule", "fit": {}}}]}
        self.assertEqual(self.c.touched({"about": ["geometric"], "title": "A ratio test", "work": {"items": [rule]}}), ["geometric", "chain-rule", "ratio-test"])
        self.assertEqual(self.c.after({"about": ["geometric", "ratio-test"]})["key"], "geometric~ratio-test")
        self.assertIsNone(self.c.after({"title": "Something else"}))

    def test_coming_back(self):
        day, key = 864e5, "geometric~maclaurin"
        due = lambda *oks: (self.c.due({"tries": [{"at": 0, "ok": ok, "text": ""} for ok in oks]})) / day
        self.assertEqual([due(False), due(True), due(True, True), due(True, True, True), due(*[True] * 6), due(True, True, False), due(False, True)], [1, 3, 7, 21, 60, 1, 3])
        self.assertTrue(self.c.answer({"key": key, "ok": False, "text": " not sure "}, now=1000))
        self.assertEqual(self.c.saved()[key]["tries"], [{"at": 1000, "ok": False, "text": "not sure"}])
        self.assertNotEqual(self.c.pick(["geometric"], now=1000 + .5 * day), key)   # not the same one again the same day
        self.assertEqual(self.c.pick(["chain-rule"], now=1000 + day), key)          # what is due comes before anything new
        self.assertIsNone(self.c.pick([], now=1000))
        self.assertNotEqual((self.c.after({"about": ["chain-rule"]}) or {})["key"], key, "after a problem it is about that problem, whatever else is due")

    def test_web(self):
        threads = lambda: re.findall(r'class="(thread[^"]*)"', self.c.web())
        self.assertEqual(threads(), ["thread"] * len(self.c.questions()))
        (self.data / "solved.json").write_text(json.dumps({"x": {"skill": "geometric series", "first": "2026-12-01T12:00:00"}}))
        self.c.answer({"key": "geometric~maclaurin", "ok": False, "text": ""}, now=1)
        self.assertNotIn("thread lit", threads(), "neither a right answer on paper nor a try that missed the link lights it")
        self.c.answer({"key": "geometric~maclaurin", "ok": True, "text": ""}, now=2)
        self.assertEqual(threads().count("thread lit"), 1)
        self.c.answer({"key": "geometric~maclaurin", "ok": False, "text": ""}, now=3)
        self.assertNotIn("thread lit", threads(), "it goes out again when they have lost it")

    def test_offered_after_it_holds(self):
        (self.data / "lessons").mkdir()
        (self.data / "lessons/a.json").write_text(json.dumps({"about": ["geometric", "ratio-test"], "title": "T", "work": {"items": []}}))
        get = self.start_server(20)
        photo = base64.b64encode(b"\xff\xd8x").decode()
        for n, (status, page, offered) in enumerate([("recheck", "data/lessons/a.html", False), ("open", "data/lessons/a.html", False), ("holds", None, False), ("holds", "data/lessons/../study.html", False), ("holds", "data/lessons/a.html", True)]):
            self.assertEqual(get("/now", json.dumps({"busy": "tap", "photo": photo, "shot": f"s{n}"}).encode(), X_MathLeet="1")[0], 200)
            (self.data / "checking.json").write_text(json.dumps({"at": n, "shot": f"s{n}", "stage": "done", "status": status, "lines": [], "html": {}, "page": page}))
            link = json.loads(get("/now")[1])["live"]["connect"]
            self.assertEqual(link and link["key"], "geometric~ratio-test" if offered else None, (status, page))

    def test_server(self):
        get = self.start_server(20)
        put = lambda value, **h: get("/connect", json.dumps(value).encode(), **h)[0]
        good = {"key": "gcd~inverse-mod", "ok": True, "text": "x is the inverse"}
        self.assertEqual(put(good), 403)
        for bad in ([], {**good, "key": "a~b"}, {**good, "ok": 1}, {**good, "text": 3}, {**good, "text": "x" * 4001}, {**good, "key": ["gcd"]}):
            self.assertEqual(put(bad, X_MathLeet="1"), 400, bad)
        self.assertFalse((self.data / "links.json").exists())
        self.assertEqual(put(good, X_MathLeet="1"), 204)
        page = json.loads(get("/connect.json?link=gcd~inverse-mod")[1])
        self.assertEqual((page["before"]["text"], page["lit"], page["a"]["title"]), ("x is the inverse", 1, "Greatest common divisor"))
        self.assertEqual(get("/connect.json?link=nope")[0], 400)
        self.assertEqual(get("/connect.json")[0], 200)
        self.assertEqual(get("/data/links.json")[0], 404)   # their own words are only on the page that asks for them
        self.assertIn(b"thread lit", get("/web.json")[1])
        self.assertEqual(json.loads(get("/state")[1])["connect"]["today"], 1)

    def test_done_today(self):
        get, day, now = self.start_server(20), 864e5, time.time() * 1000
        did = lambda: json.loads(get("/state")[1])["did"]
        (self.data / "progress").mkdir(exist_ok=True)
        self.assertEqual(did(), {"fix": False, "learn": False, "remember": False})
        save = lambda name, value: (self.data / "progress" / name).write_text(json.dumps(value))
        save("quiz-plan-x.json", {"answers": [{"id": "a", "ok": True, "at": now - 2 * day}]})
        save("reps.json", {"cards": {"a": {"box": 2, "due": now - 2 * day + 3 * day}, "b": {"box": 0, "due": now}}})
        self.assertEqual(did(), {"fix": False, "learn": False, "remember": False}, "that was two days ago")
        save("quiz-plan-x.json", {"answers": [{"id": "a", "ok": True, "at": now - 1}]})
        save("reps.json", {"cards": {"a": {"box": 2, "due": now - 1 + 3 * day}}})
        self.assertEqual(did(), {"fix": False, "learn": True, "remember": True})

    def test_places(self):
        """Every address the menu knows leads to a place that exists, and every page has the same way around."""
        menu = (ROOT / "home/home.html").read_text(encoding="utf-8")
        views = set(re.findall(r'data-view="(\w+)"', menu))
        self.assertEqual(views, {"home", "learn", "practice", "lookup", "me"})
        places = dict(re.findall(r'(\w+):"(\w+)"', re.search(r"const PLACES = \{(.*?)\}", menu)[1]))
        self.assertLessEqual(set(places.values()), views)
        self.assertLessEqual({"explore", "map", "guests", "algebra", "quick"}, set(places))   # addresses from before
        sys.path.insert(0, str(ROOT / "facet"))
        import tex
        self.assertEqual([to for to, _ in tex.TABS], re.findall(r'data-to="(\w+)"', menu[menu.index("<nav"):menu.index("</nav>")])[1:])
        for f in ROOT.glob("*/*.html"):
            for to in re.findall(r'href="/?#(\w+)"' if f.name == "home.html" else r'href="/#(\w+)"', f.read_text(encoding="utf-8")):
                self.assertIn(to, {*places, "home"}, f)
        ids = re.findall(r'\bid="([\w-]+)"', menu)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(set(re.findall(r'\$\("([\w-]+)"\)', menu)), set(ids), "the script asks for something that isn't on the page")


class Subjects(Case):
    """Choosing a subject: how topics rest on each other, and how ready somebody is, from made-up words and made-up work."""
    start_server = Server.start_server
    DAY = 864e5

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ROOT / "home"))
        import subjects
        self.s, self.now = subjects, datetime(2026, 12, 30, 12).timestamp() * 1000
        self.folder = self.data / "subjects"
        (self.folder / "words").mkdir(parents=True)
        shutil.copy(ROOT / "subjects/map.json", self.folder)
        self.words = json.loads((ROOT / "tests/subject_words.json").read_text(encoding="utf-8"))
        self.write()
        self.env["MATHLEET_SUBJECTS"] = str(self.folder)
        for name, to in (("DATA", self.data), ("HERE", self.folder)):
            self.addCleanup(setattr, subjects, name, getattr(subjects, name))
            setattr(subjects, name, to)

    def write(self):
        for name, words in self.words.items():
            (self.folder / "words" / f"{name}.json").write_text(json.dumps(words), encoding="utf-8")

    def paper(self, *rows):
        """(skill, how many different problems, days ago, right)"""
        with (self.data / "paper-checks.jsonl").open("a") as f:
            for skill, n, ago, ok in rows:
                for i in range(n):
                    f.write(json.dumps({"at": self.now - ago * self.DAY + i, "skill": skill, "what": f"{skill}{ago}{i}", "ok": ok, "first": False, "check": i}) + "\n")

    def log(self, *rows):
        (self.data / "mistakes.jsonl").write_text("".join(json.dumps({"id": i, "time": datetime.fromtimestamp((self.now - ago * self.DAY) / 1000).astimezone().isoformat(), "topic": topic, "type": kind, "fixed": fixed}) + "\n" for i, (topic, ago, kind, fixed) in enumerate(rows)))

    def states(self):
        return self.s.standing(self.s.topics(), self.now)

    def ready(self, topic):
        all_ = self.s.topics()
        return self.s.ready(topic, all_, self.s.standing(all_, self.now))

    def test_names(self):
        """A name belongs to the topic whose phrase is in it, the longer phrase wins, and a lesson of the book stays in its own chapter."""
        all_ = self.s.topics()
        find, about = self.s.matcher(all_), self.s.belongs(all_)
        self.assertEqual(find("The Chain Rule with powers"), {"chain-rule"})
        self.assertEqual(find("power series"), {"power-series"})
        self.assertEqual(find("one-to-one, onto and bijections"), {"function-proofs"}, "a topic without words goes by its title")
        self.assertEqual(find("chain rules"), {"chain-rule"})
        self.assertEqual(find("unlimited"), set())
        self.assertEqual((find("a universal property"), find("rsa"), find("RSA keys")), (set(), {"rsa"}, {"rsa"}))
        self.assertEqual(find("limits and the chain rule"), {"chain-rule"}, "the later one uses the earlier one")
        self.assertEqual(about("fishing"), [])
        self.assertEqual(about("read a function rule"), [("functions", True)])
        self.assertEqual({i: sure for i, sure in about("substitution")}, {"linear-equations": False, "systems": False}, "chapter 1 has two topics, and neither is the substitution of calculus")
        self.assertEqual(self.s.behind("chain-rule", all_)[:2], ["derivative-rules", "functions"])
        for s in self.s.subjects():
            done = set()
            for i in self.s.in_order([t["id"] for t in s["topics"]], all_):
                self.assertFalse({n for n in all_[i]["needs"] if all_[n]["subject"] == s["id"]} - done, i)
                done.add(i)

    def test_evidence(self):
        state = lambda i: self.states()[i]["state"]
        self.assertEqual({o["state"] for o in self.states().values()}, {"none"})
        self.paper(("chain rule", 1, 1, True))
        self.assertEqual(state("chain-rule"), "some", "one right answer is weak evidence")
        self.assertEqual(state("functions"), "none", "and says nothing about what is behind it")
        self.paper(("chain rule", 1, 1, True))
        self.assertEqual(state("chain-rule"), "some", "the same problem again is no new evidence")
        self.paper(("chain rule", 1, 2, True))
        self.assertEqual(state("chain-rule"), "shown")
        self.assertEqual((state("functions"), state("limits"), state("numbers")), ("some",) * 3, "it was used, so it isn't unseen")
        self.paper(("product rule", 2, 60, True))
        self.assertEqual(state("derivative-rules"), "old")
        self.assertIn("31 October", self.states()["derivative-rules"]["says"])
        # Slips
        self.log(("chain rule", 0, "concept", None))
        self.assertEqual(state("chain-rule"), "shown", "one slip doesn't undo it")
        self.log(("chain rule", 0, "concept", None), ("chain rule", 0, "setup", None))
        self.assertEqual((state("chain-rule"), self.states()["chain-rule"]["says"]), ("look", "Two slips today"))
        self.log(("chain rule", 0, "concept", None), ("chain rule", 0, "sign", None))
        self.assertEqual(state("chain-rule"), "shown", "a lost sign says nothing about the chain rule")
        self.log(("chain rule", 0, "concept", "2026-12-30T13:00:00-07:00"), ("chain rule", 0, "concept", None))
        self.assertEqual(state("chain-rule"), "shown", "a slip that was fixed is over")
        self.log(("implicit differentiation", 3, "concept", None))
        self.assertEqual(state("implicit"), "look")
        self.paper(("implicit differentiation", 1, 3, False))
        self.assertEqual(self.states()["implicit"]["slips"], 1, "the page and the log are about the same slip")
        self.paper(("implicit differentiation", 1, 1, True))
        self.assertEqual(state("implicit"), "look")
        self.paper(("implicit differentiation", 1, .5, True))
        self.assertEqual(state("implicit"), "shown", "two different right answers close it")
        self.log(("limits", 120, "concept", None))
        self.assertEqual(state("limits"), "some", "a slip from long ago")
        # Links and reps alone are no solved problem
        (self.data / "links.json").write_text(json.dumps({f"chain-rule~{x}": {"tries": [{"at": self.now, "ok": True, "text": ""}]} for x in ("power-rule", "product-rule", "u-sub")}))
        (self.data / "paper-checks.jsonl").unlink()
        self.assertEqual(self.states()["chain-rule"]["says"], "You explained a link to it")

    def test_ready(self):
        self.assertEqual(self.ready("numbers"), {"state": "ready", "says": "Ready: nothing comes before this.", "first": None})
        r = self.ready("chain-rule")
        self.assertEqual((r["state"], r["says"]), ("unseen", "Not seen yet: MathLeet hasn’t seen you do any of what this rests on."))
        self.paper(("product rule", 2, 9, True))
        self.assertEqual(self.ready("chain-rule")["state"], "try")
        self.assertEqual(self.ready("curve-shape")["says"], "Partly seen: you’ve shown 1 of the 2 things this rests on. Not seen yet: Inequalities and absolute value.")
        self.paper(("function rule", 2, 9, True))
        self.assertEqual(self.ready("chain-rule")["says"], "Ready: you’ve shown both things this rests on.")
        self.paper(("polynomials and their roots", 2, 3, True), ("inverses and determinants", 2, 3, True))
        self.assertEqual(self.ready("eigenvalues")["says"], "Ready: you’ve shown 2 of the 3 things this rests on. Not seen yet: Linear maps.")
        self.log(("chain rule", 8, "concept", None), ("chain rule", 9, "concept", None))
        for topic in ("implicit", "substitution", "stokes"):
            self.assertEqual((self.ready(topic)["says"], self.ready(topic)["first"]), ("Look at this first: the chain rule (two slips last week).", "chain-rule"))
        self.assertEqual(self.ready("chain-rule")["says"], "Look at this again: two slips last week.")
        self.paper(("substitution", 0, 1, True), ("integration by substitution", 2, 1, True))
        self.assertNotEqual(self.ready("by-parts")["state"], "first", "what they have shown is not looked behind")
        self.assertEqual(self.ready("substitution")["state"], "known")
        for t in self.s.topics():
            self.assertNotRegex(self.ready(t)["says"], r"%|weak")

    def test_quick_look(self):
        pick = lambda x, how: {"id": x["about"]["id"], "q": x["q"], "pick": {"right": self.s.topics()[x["about"]["id"]]["check"][x["q"]]["answer"], "unsure": x["choices"][-1][0]}.get(how, how)}
        def go(goal, *how):
            asked, x = [], self.s.look(goal)
            for h in how:
                self.assertNotIn("end", x)
                asked.append(pick(x, h))
                x = self.s.answer({"goal": goal, "asked": asked}, self.now)["next"]
            return x, [a["id"] for a in asked]
        x, asked = go("chain-rule", "right", "right")
        self.assertEqual((asked, x["end"]["begin"]["id"]), (["derivative-rules", "functions"], "chain-rule"))
        self.assertEqual(self.states()["functions"]["state"], "some", "it counts, but shows nothing by itself")
        kept = self.s.read(self.data / "looks.json", [])
        x, asked = go("chain-rule", "right", "unsure", "right")
        self.assertEqual((asked, x["end"]["begin"]["id"]), (["derivative-rules", "functions", "linear-equations"], "functions"), "further back only where one is missed")
        self.assertIn("You have to see which function is inside which.", " ".join(x["end"]["why"]))
        self.assertEqual(self.states()["functions"]["slips"], 0, "not knowing yet is no slip")
        self.assertNotEqual(kept[0]["what"], self.s.read(self.data / "looks.json", [])[2]["what"], "the other question this time")
        wrong = next(k for k, _ in self.s.look("implicit")["choices"][:-1] if k != self.s.topics()["chain-rule"]["check"][0]["answer"])
        r = self.s.answer({"goal": "implicit", "asked": [{"id": "chain-rule", "q": 0, "pick": wrong}]}, self.now)
        self.assertEqual((r["ok"], r["slip"]), (False, "The inner rate is missing."))
        self.assertEqual(self.ready("implicit")["first"], "chain-rule")
        # Never more than six, and none about what they have shown
        every = {i: {"check": [{"q": f"{i}?", "choices": ["a", "b", "I don't know yet"], "answer": 0, "because": "."}]} for i in self.s.topics()}
        for s in self.s.subjects():
            (self.folder / "words" / f"{s['id']}.json").write_text(json.dumps({t["id"]: every[t["id"]] for t in s["topics"]}))
        x, asked = go("stokes", *["unsure"] * 6)
        self.assertEqual(len(set(asked)), 6)
        self.assertNotIn(x["end"]["begin"]["id"], ("stokes", "greens"))
        self.paper(("the chain rule", 2, 1, True))
        x, asked = go("implicit", "right")
        self.assertEqual((asked, "end" in x), (["area-volume"], True), "the chain rule is shown, so only the other one is asked")
        self.assertIsNone(self.s.look("nothing"))

    def test_page(self):
        self.paper(("function rule", 2, 9, True), ("read a function rule", 2, 9, True))
        page = self.s.page(self.now)["subjects"]
        rows = {t["id"]: t for s in page for t in s["topics"]}
        self.assertEqual(set(rows), set(self.s.topics()))
        self.assertEqual(next(s for s in page if s["id"] == "algebra")["levels"], ("Easy", "Hard", "Super hard"))
        for i, t in rows.items():   # the same link, read from its two ends
            for n in t["needs"]:
                self.assertEqual(next(o["why"] for o in rows[n["id"]]["opens"] if o["id"] == i), n["why"])
            self.assertTrue(t["ready"]["says"])
            self.assertTrue(2 <= len(t["ask"]) <= 200 and t["ask"].startswith(t["title"]), t["ask"])
        self.assertEqual(rows["chain-rule"]["ask"], "The chain rule (Calculus 1). Not seen yet: Power, product and quotient rules. Has shown: Functions")
        self.assertEqual((rows["functions"]["start"], rows["polynomials"]["start"], rows["chain-rule"]["start"]), ("2.1", "6.1", None))
        self.assertIn(["Functions", ["Limits", "The chain rule"]], next(s for s in page if s["id"] == "calc1")["uses"][0]["topics"])
        self.assertIsNone(rows["chain-rule"]["lesson"])
        (self.data / "plans").mkdir()
        (self.data / "plans/chain.json").write_text('{"skill": "chain rule"}')
        (self.data / "plans/chain.html").write_text("x")
        self.assertEqual({t["id"]: t["lesson"] for s in self.s.page(self.now)["subjects"] for t in s["topics"] if t["lesson"]}, {"chain-rule": "/data/plans/chain.html"})

    def test_stations(self):
        """Every station has a whole lesson whose formulas can be read, and its problems have three stations to choose from (REQ-436)."""
        self.s.HERE = ROOT / "subjects"
        self.assertEqual(self.s.faults(), [])
        all_ = self.s.topics()
        for i in ("by-parts", "groups", "numbers", "residues"):
            x = self.s.station(i)
            self.assertIn("katex", json.dumps(x["lesson"]))
            self.assertIn(i, {w["id"] for w in x["lesson"]["which"]})
            for w in x["lesson"]["which"]:
                self.assertIn(i, {c["id"] for c in w["choices"]})
                self.assertEqual(len({c["id"] for c in w["choices"]} & {w["id"]}), 1)
            self.assertEqual({n["id"] for n in x["needs"] if not n.get("again")}, set(all_[i]["needs"]))
            self.assertTrue(all(n["why"] for n in x["needs"] + x["opens"]))
        self.assertIsNone(self.s.station("nowhere"))
        self.assertIsNone(self.s.rounds("nowhere"))
        for s in self.s.subjects():
            first = [w["choices"][0]["id"] == w["id"] for w in self.s.choosing(s["id"], all_)]
            self.assertEqual(len(first), len(s["topics"]))
            self.assertLess(sum(first), len(first), "the right one isn't always first")

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_roads(self):
        """On every map no two stations share a place, a line runs to the right, and no transfer's number covers a station or another number (REQ-436)."""
        self.s.HERE = ROOT / "subjects"
        rows = [{k: s[k] for k in ("id", "topics", "lines", "crossings")} for s in self.s.page(self.now)["subjects"]]
        file = self.data / "roads.json"
        file.write_text(json.dumps(rows))
        Pages.page_js(self, """const R = require('./home/roadmap.js'), assert = require('assert/strict'), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
        for (const s of JSON.parse(require('fs').readFileSync(%s))) { const m = R.layout(s), spots = Object.values(m.spot); assert.equal(spots.length, s.topics.length, s.id); assert.equal(new Set(spots.map(String)).size, spots.length, s.id);
          for (const l of s.lines) l.stations.forEach((x, i) => { if (i) assert.ok(m.spot[x][0] > m.spot[l.stations[i - 1]][0], x); });
          for (const c of s.crossings) assert.ok(m.spot[c.to][0] >= m.spot[c.from][0] || !s.topics.find(t => t.id === c.to).needs.some(n => n.id === c.from), c.to + ' stands before what it needs');
          m.transfers.forEach((t, i) => { assert.ok(t.why, s.id); assert.doesNotMatch(t.d, /NaN/); for (const p of spots) assert.ok(far(p, t.badge) > 22, s.id + ' ' + t.n); for (const u of m.transfers.slice(i + 1)) assert.ok(far(u.badge, t.badge) > 19, s.id + ' ' + t.n + ' ' + u.n); }); }""" % json.dumps(str(file)))

    def test_server(self):
        get = self.start_server(20)
        self.assertEqual(get("/subjects")[0], 200)
        self.assertEqual(get("/station")[0], 200)
        self.assertEqual(json.loads(get("/station.json?topic=chain-rule")[1])["title"], "The chain rule")
        self.assertEqual(len(json.loads(get("/subjects.json")[1])["subjects"]), 21)
        x = json.loads(get("/look.json?topic=implicit")[1])
        self.assertEqual(x["about"]["id"], "chain-rule")
        self.assertNotIn("answer", x)
        self.assertEqual(get("/look.json?topic=nothing")[0], 400)
        put = lambda value, **h: get("/look", json.dumps(value).encode(), **h)
        good = {"goal": "implicit", "asked": [{"id": "chain-rule", "q": 0, "pick": 1}]}
        self.assertEqual(put(good)[0], 403)
        for bad in ([], {}, {**good, "goal": "x"}, {**good, "goal": ["implicit"]}, {**good, "asked": []}, {**good, "asked": good["asked"] * 2}, *({**good, "asked": [{**good["asked"][0], **b}]} for b in ({"id": "functions"}, {"id": 1}, {"q": 2}, {"q": True}, {"pick": -1}, {"pick": 3}, {"pick": "1"}))):
            self.assertEqual(put(bad, X_MathLeet="1")[0], 400, bad)
        self.assertFalse((self.data / "looks.json").exists())
        code, r = put(good, X_MathLeet="1")
        self.assertEqual((code, json.loads(r)["ok"], json.loads(r)["next"]["end"]["begin"]["id"]), (200, True, "implicit"))
        self.assertEqual(len(json.loads((self.data / "looks.json").read_text())), 1)
        menu = (ROOT / "home/home.html").read_text(encoding="utf-8")
        self.assertEqual(menu.count('href="/subjects"'), 2, "on the first screen and in Learn")
        self.assertEqual(re.findall(r'<a class="plate" data-plate="([\w-]+)" href="/subjects#([\w-]+)">.*?<b>([^<]+)</b>', menu), [(s["id"], s["id"], s["name"]) for s in self.s.subjects()], "every subject has its own button on the menu")
        self.assertEqual(get("/plates.js")[0], 200)

    def test_validator(self):
        """It finds each kind of mistake. The real words are checked by hand, because they are written on their own."""
        self.words = {}
        for s in self.s.subjects():
            self.words[s["id"]] = {t["id"]: {"says": "A.", "why": {n: "B." for n in t["needs"]}, "match": [t["id"]], "check": [{"q": f"${n}$?", "choices": ["a", "b", "I don't know yet"], "answer": 0, "because": "c", "wrong": {"1": "d"}} for n in (1, 2)]} for t in s["topics"]}
        self.write()
        self.assertEqual(self.s.problems(), [])
        calc = self.words["calc1"]
        del calc["continuity"]
        calc["extra"] = calc["limits"]
        calc["implicit"]["why"] = {"limits": "x"}
        calc["chain-rule"]["match"] = ["limits"]
        calc["integral"]["check"][0]["answer"] = 2
        calc["ftc"]["check"][1]["q"] = "$\\frac{1$"
        self.write()
        found = "\n".join(self.s.problems())
        for part in ("nothing about continuity", "extra is no topic", "calc1/implicit: no why for chain-rule", "calc1/implicit: no why for area-volume", "calc1/implicit: a why for limits", "'limits' is also in limits", "calc1/integral: question 1 has a bad answer index: 2", "calc1/ftc: LaTeX I can't typeset"):
            self.assertIn(part, found)
        self.assertEqual(len(found.split("\n")), 8, found)
        self.assertIn("nothing about continuity", self.run_("home/subjects.py", "check", ok=False))

    def test_every_name_has_a_topic(self):
        """In the real map, work on any section or formula counts for one topic. A new one without a place is named (REQ-422)."""
        self.s.HERE = ROOT / "subjects"
        self.assertEqual(self.s.problems(), [])
        all_ = self.s.topics()
        about, find = self.s.belongs(all_), self.s.matcher(all_)
        self.assertEqual(about("rewrite logarithms"), [("logarithms", True)])
        self.assertEqual(about("elimination"), [("systems", True)])
        self.assertEqual((find("Euler's theorem"), find("Subset")), ({"fermat-euler"}, {"sets"}))
        cards = {x["id"]: x["also"] for x in self.s.page()["subjects"]}
        self.assertEqual({k: sorted(v) for k, v in cards.items() if v}, {"diffeq": ["calc3", "discrete"], "linear": ["calc3", "proofs"], "numtheory": ["calc2", "crypto"], "proofs": ["calc1"]})
        shutil.copytree(ROOT / "subjects/words", self.folder / "words", dirs_exist_ok=True)
        (self.folder / "names.json").write_text(json.dumps({"sections": {}, "formulas": {"nowhere": "sets"}}))
        self.s.HERE = self.folder
        self.assertIn("formulas has nowhere, which isn't there", "\n".join(self.s.problems()))
        (self.folder / "names.json").write_text("{}")
        self.assertIn("section 1.3: no one topic", "\n".join(self.s.problems()))


class Trace(Case):
    """The block behind several slips, with the real map and made-up slips (REQ-423 to REQ-426)."""
    start_server = Server.start_server

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ROOT / "home"))
        import subjects
        import trace_slips
        self.env.pop("MATHLEET_LOG", None)   # the log lies with the other data
        self.s, self.t, self.now = subjects, trace_slips, time.time() * 1000
        self.addCleanup(setattr, subjects, "DATA", subjects.DATA)
        subjects.DATA = self.data
        self.all = subjects.topics()

    def slips(self, *rows):
        """(topic, block or ... for not looked at, days ago, problem)"""
        self.rows = [{"id": n, "time": datetime.fromtimestamp((self.now - ago * 864e5) / 1000).astimezone().isoformat(), "topic": topic, "type": "algebra", "problem": problem, "where": "line 2", "detail": "d", "mode": "check", "sure": None, "fixed": None,
                      **({} if block is ... else {"block": block})} for n, (topic, block, ago, problem) in enumerate(rows, 1)]
        (self.data / "mistakes.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        return [(p["id"], p["n"], p["of"]) for p in self.t.patterns(self.all, self.now)]

    def test_block(self):
        self.run_("log/mistakes.py", "add", "--topic", "partial fractions", "--type", "algebra", "--problem", "P", "--where", "line 1", "--detail", "d")
        self.assertIn("1  partial fractions  P", self.run_("home/trace_slips.py", "unplaced"))
        offered = self.run_("home/trace_slips.py", "blocks", "1").split("\n")
        self.assertTrue(offered[0].startswith("partial-fractions "))
        self.assertTrue(any(x.startswith("factoring ") for x in offered))
        self.run_("log/mistakes.py", "block", "1", "fishing", ok=False)
        self.run_("log/mistakes.py", "block", "1", "factoring")
        entry = lambda: json.loads((self.data / "mistakes.jsonl").read_text())
        self.assertEqual(entry()["block"], "factoring")
        self.run_("log/mistakes.py", "block", "1", "none")
        self.assertIsNone(entry()["block"])
        self.assertIn("every slip has been looked at", self.run_("home/trace_slips.py", "unplaced"))

    def test_patterns(self):
        self.assertEqual(self.slips(), [])
        self.assertIsNone(self.t.first())
        self.assertEqual(self.slips(("partial fractions", "factoring", 3, "A"), ("limits", "rational-expressions", 2, "B")), [], "two unrelated slips")
        self.assertEqual(self.slips(("partial fractions", "factoring", 3, "A"), ("partial fractions", "factoring", 2, "A")), [], "one problem twice")
        self.assertEqual(self.slips(("partial fractions", ..., 3, "A"), ("limits", ..., 2, "B")), [], "nobody has said where they belong")
        self.assertEqual(self.slips(("fishing", None, 3, "A"), ("fishing", None, 2, "B")), [])
        self.assertEqual(self.slips(("factoring quadratics", "factoring", 3, "A"), ("factoring quadratics", "factoring", 2, "B")), [], "that is the topic itself, and nothing earlier")
        self.assertEqual(self.slips(("partial fractions", "factoring", 100, "A"), ("limits", "factoring", 2, "B")), [], "one is too old")
        self.assertEqual(self.slips(("chain rule", None, 9, "Z"), ("partial fractions", "factoring", 5, "A"), ("chain rule", None, 4, "C"), ("limits", "factoring", 2, "B")), [("factoring", 2, 3)])
        self.assertEqual(self.t.first(), {"title": "Expanding and factoring: behind 2 of your last 3 slips", "url": "/subjects#trace/factoring"})

    def test_way(self):
        """Each step of the way rests on the next one, and says why."""
        self.slips(("partial fractions", "factoring", 3, "x < 3 and $x^2$"), ("fishing", "factoring", 2, "B"))
        found = self.t.page(self.now)["trace"][0]
        fishing, fractions = found["slips"]
        self.assertEqual((fishing["path"], fishing["in"]), ([], ""))
        way = ["partial-fractions", *[x["id"] for x in fractions["path"]]]
        self.assertEqual(way[-1], "factoring")
        for a, b, x in zip(way, way[1:], fractions["path"]):
            self.assertIn(b, self.all[a]["needs"])
            self.assertTrue(x["why"])
        self.assertIn("x &lt; 3", fractions["problem"])
        self.assertNotIn("$", fractions["problem"])
        self.assertEqual(self.t.path("factoring", "taylor", self.all), [])

    def test_walk(self):
        """It asks about the block itself, goes back only from what is missed, and stops where something holds."""
        def go(right):
            asked = []
            while True:
                x = self.s.look("factoring", asked, trace=True)
                if "end" in x:
                    return [a["id"] for a in asked], x["end"]
                q = self.all[x["about"]["id"]]["check"][x["q"]]
                asked.append({"id": x["about"]["id"], "q": x["q"], "pick": q["answer"] if x["about"]["id"] in right else len(q["choices"]) - 1})
        ids, end = go({"factoring"})
        self.assertEqual((ids, end["holds"], end["begin"]["id"]), (["factoring"], True, "factoring"))
        needs = self.all["factoring"]["needs"]
        ids, end = go(set(needs))
        self.assertEqual((ids, end["holds"], end["begin"]["id"]), (["factoring", *needs], False, "factoring"))
        self.assertIn("held", " ".join(end["why"]))
        ids, end = go(set())
        self.assertLessEqual(len(ids), self.s.MOST)
        self.assertNotEqual(end["begin"]["id"], "factoring")
        self.assertIn(end["begin"]["id"], self.s.behind("factoring", self.all))

    def test_rebuild(self):
        get, asked = self.start_server(), []
        self.slips(("partial fractions", "factoring", 3, "A"), ("limits", "factoring", 2, "B"))
        self.assertFalse(self.t.rebuild({"block": "fishing"}, asked.append))
        self.assertFalse(self.t.rebuild({"block": ["factoring"]}, asked.append))
        self.assertFalse(self.t.rebuild({"block": "factoring"}, lambda text: False), "the request wasn't kept")
        self.assertFalse((self.data / "repairs.json").exists())
        base = (self.data / "server-url").read_text().strip().rstrip("/")
        def post(value):
            request = urllib.request.Request(base + "/trace", json.dumps(value).encode(), {"X-MathLeet": "1"})
            try:
                return urllib.request.urlopen(request, timeout=20).status
            except urllib.error.HTTPError as e:
                return e.code
        self.assertEqual(json.loads(get("/subjects.json")[1])["trace"][0]["id"], "factoring")
        self.assertEqual(post({"block": "nowhere"}), 400)
        self.assertEqual(post({"block": "exponents", "from": "factoring"}), 204)
        kept = json.loads((self.data / "study-requests.json").read_text())
        self.assertEqual(kept[-1]["topic"], "Rebuild one block: Exponents (Algebra). Then back to your problem (mistake 2)")
        after = json.loads(get("/subjects.json")[1])
        self.assertEqual(after["trace"], [], "those slips are settled")
        self.assertIn("Nothing has used it since.", after["repaired"][0]["says"])
        # What happened afterwards, whatever it is.
        done = json.loads((self.data / "repairs.json").read_text())["factoring"]
        with (self.data / "paper-checks.jsonl").open("a") as f:
            f.write(json.dumps({"at": done + 1000, "skill": "partial fractions", "what": "p1", "ok": True, "first": False, "check": 1}) + "\n")
        later = {**self.rows[0], "id": 3, "problem": "C", "time": datetime.fromtimestamp(done / 1000 + 5).astimezone().isoformat()}
        with (self.data / "mistakes.jsonl").open("a") as f:
            f.write(json.dumps(later) + "\n")
        says = {x["id"]: x["says"] for x in self.t.page(done + 9000)["repaired"]}["factoring"]
        self.assertIn("1 right answer that rests on it, and 1 slip traced to it", says)


class Quick(Case):
    """REQ-131, REQ-132: a double tap checked in one round. The waiting Claude is a stand-in that plays back rows."""
    PLAIN = "PROBLEM 4x+3=19\nLINE 4x=16\nLINE x=4\nVERDICT 1-2 holds\nSAY Both lines hold.\nSKILL linear equations\nEND"
    SLIP = "NAME 3 a\nPROBLEM 2(x-3)=10\nLINE 2x-3=10\nLINE 2x=13\nVERDICT 1 recheck\nVERDICT 2 open\nSAY Take another look at line one.\nSKILL linear equations\nHINT Look at $2(x-3)$. | Look at the left side.\nHINT The 2 goes to both. | The two goes to both.\nSPOT 2(x-3) | What does the 2 multiply?\nMISTAKE algebra | line 1 | the 2 only reached x\nEND"

    def desk(self, *answers, slow_start=0):
        """Starts the watcher with these answers, one for each question after the first."""
        self.folder, stub = self.data / "desk", self.data / "stub"
        (self.folder / "ahead").mkdir(parents=True)
        stub.mkdir()
        (self.data / "voice").write_text("off")
        (stub / "answers.json").write_text(json.dumps(answers))
        (stub / "asked.jsonl").touch()
        (stub / "claude").write_text(f"""#!{sys.executable}
import json, sys, time
for line in sys.stdin:
    answers = json.load(open({str(stub / 'answers.json')!r}))   # there are two of these at a time, a first and a spare
    asked = json.loads(line)["message"]["content"]
    with open({str(stub / 'asked.jsonl')!r}, "a") as f: f.write(json.dumps([len(asked) - 1, asked[-1]["text"]]) + "\\n")
    warming = asked[-1]["text"] == "Answer only: END"
    answer = "END" if warming else answers.pop(0)
    if warming: time.sleep({slow_start})
    wait = 0
    if answer.startswith("SLOW"): wait, answer = int(answer[4:].split()[0]), answer.split(" ", 1)[1]
    if not warming:
        with open({str(stub / 'answers.json')!r}, "w") as f: json.dump(answers, f)
    time.sleep(wait)
    for i in range(0, len(answer), 7):   # pieces that stop in the middle of a word
        print(json.dumps({{"type": "stream_event", "event": {{"delta": {{"type": "text_delta", "text": answer[i:i + 7]}}}}}}), flush=True)
    print(json.dumps({{"type": "result", "is_error": False}}), flush=True)
""")
        (stub / "claude").chmod(0o755)
        self.camera = subprocess.Popen(["sleep", "100"])
        self.addCleanup(self.camera.wait)
        self.addCleanup(self.camera.kill)
        (self.folder / "pid").write_text(str(self.camera.pid))
        self.env = {**self.env, "PATH": f"{stub}:{os.environ['PATH']}"}
        self.asked = lambda: [json.loads(r) for r in (stub / "asked.jsonl").read_text().splitlines() if "Answer only: END" not in r]
        self.watcher = subprocess.Popen([sys.executable, "app/quick.py", "watch", self.folder], cwd=ROOT, env=self.env)
        self.addCleanup(self.watcher.wait)
        self.addCleanup(self.watcher.kill)

    def tap(self, n, note="sent: whole page; double tap: check every step so far"):
        for kind in ("", ".close"):
            (self.folder / f"{n}{kind}.jpg").write_bytes(b"x")
        (self.folder / f"{n}.txt").write_text(f"{self.folder}/{n}.jpg\n{note}\nclose-up: {self.folder}/{n}.close.jpg\ntapped at: {time.time()}")
        r = subprocess.run([sys.executable, "app/quick.py", "report", self.folder, str(n)], cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def live(self):
        return json.loads((self.data / "checking.json").read_text(encoding="utf-8"))

    def test_plain_and_slip(self):
        self.desk(self.PLAIN, self.SLIP)
        self.assertTrue(self.tap(1).startswith("checked: gesture 1"))
        self.assertEqual((self.live()["status"], [x["status"] for x in self.live()["lines"]]), ("holds", ["holds", "holds"]))
        self.assertTrue((ROOT / self.live()["page"]).name.startswith("check-"))
        self.assertFalse(list(self.folder.glob("*.jpg")), "read, so removed")
        out = self.tap(2)
        self.assertIn('mistake: ["algebra | line 1 | the 2 only reached x"]', out)
        self.assertEqual((self.live()["status"], self.live()["show"]), ("recheck", "Take another look at line one."))
        page = json.loads((self.data / "lessons" / (Path(self.live()["page"]).stem + ".json")).read_text(encoding="utf-8"))
        self.assertEqual(len(page["work"]["items"][0]["hints"]), 2)
        self.assertEqual([n for n, _ in self.asked()], [2, 2], "the page and its close-up")
        self.camera.kill()
        self.camera.wait()
        self.assertEqual(self.watcher.wait(10), 0, "it ends with the camera")

    def test_result_before_the_page(self):
        """The result is on the screen while the hints are still being written."""
        sys.path.insert(0, str(ROOT / "app"))
        import quick
        self.desk()
        order = []
        with patch.object(quick, "tap", lambda *a, given=None: order.append(a[0]) or ""), patch.object(quick, "numbers", lambda rows: {}), patch.object(quick, "DATA", self.data):
            (self.data / "checking.json").write_text("{}")
            class Talks:
                def ready(self): return self
                def send(self, *a): pass
                def rows(self):
                    for row in Quick.SLIP.split("\n"):
                        order.append(row.split()[0])
                        yield (row.split(" ", 1) + [""])[:2]
            quick.check(Talks(), self.folder, 1)
        self.assertLess(order.index("judge"), order.index("HINT"))
        self.assertLess(order.index("read"), order.index("SAY"))

    def test_second_look(self):
        """Numbers don't agree with a verdict: nothing is said before the photo was looked at again."""
        wrong = "PROBLEM 2(x-3)=10\nLINE 2x-3=10\nVERDICT 1 holds\nSAY It holds.\nSKILL linear equations\nEND"
        self.desk(wrong, self.SLIP, self.PLAIN)
        self.assertIn("looked twice: true", self.tap(1))
        self.assertEqual(self.live()["status"], "recheck")
        self.assertIn("Line 1: you say it holds", self.asked()[1][1])
        self.assertIn("looked twice: false", self.tap(2), "the next check starts clean")

    def test_numbers(self):
        sys.path.insert(0, str(ROOT / "app"))
        import quick
        self.assertIsNone(quick.numbers(["Solve $5-2x<11$", "-2x<6", "x<-3"])[1])
        self.assertTrue(quick.numbers(["Solve $5-2x<11$", "-2x<6", "x<-3"])[2])
        self.assertTrue(quick.numbers(["(x+1)^2", "=x^2+2x+1", "=x^2+3x"])[2], "a line that goes on with =")
        for rows in (["\\text{Differentiate } y=x^2", "y'=2x"], ["\\int 2x\\,dx", "x^2+C"], ["\\lim_{x\\to0}\\frac{\\sin(5x)}{x}", "5"], ["\\frac{x^2-9}{x-3}", "x+3"]):
            self.assertFalse(quick.numbers(rows), rows)

    def test_for_the_coach(self):
        """What isn't a plain check, or goes wrong, reaches the coach with its photo, and the next tap is still answered."""
        self.desk("COACH nothing is written yet", "WHICH 4 a or 4 b?", "I think that this", self.PLAIN)
        out = self.tap(1, "sent: whole page; dragged along a line: the pink band marks the piece")
        self.assertTrue(out.startswith("yours: gesture 1"))
        self.assertIn("nothing is written yet", self.tap(2))
        self.assertIn("4 a or 4 b", self.tap(3))
        self.assertTrue(self.live()["awaiting"])
        self.assertIn("isn't one of ours", self.tap(4))
        self.assertTrue((self.folder / "4.jpg").exists(), "the coach still needs the photo")
        self.assertTrue(self.tap(5).startswith("checked"))

    def test_reads_ahead(self):
        self.desk("PROBLEM 4x+3=19\nLINE 4x=16\nEND", "PROBLEM 4x+3=19\nKEEP 1\nLINE x=4\nVERDICT 1-2 holds\nSAY Both hold.\nSKILL linear equations\nEND")
        (self.folder / "ahead/1.jpg").write_bytes(b"x")
        (self.folder / "ahead/1.txt").write_text("read ahead")
        late = time.time() + 20
        while (self.folder / "ahead/1.txt").exists() and time.time() < late:
            time.sleep(0.05)
        self.assertFalse(list((self.folder / "ahead").iterdir()))
        self.assertFalse((self.data / "checking.json").exists(), "nothing is shown")
        self.tap(1)
        self.assertEqual([x["math"] for x in self.live()["lines"]], ["$4x=16$", "$x=4$"])

    def test_a_tap_never_waits(self):
        """Not for long for reading ahead, and not for a new Claude to start after one was used up."""
        self.desk("SLOW20 PROBLEM 4x+3=19\nEND", self.PLAIN, "COACH a graph", self.PLAIN, slow_start=2)
        time.sleep(3.5)   # both are ready
        self.begin_ahead()
        start = time.time()
        out = self.tap(1)
        self.assertTrue(out.startswith("checked"), out)
        self.assertLess(time.time() - start, 12, "it waited for the reading ahead")
        self.assertFalse(list((self.folder / "ahead").iterdir()))
        self.assertFalse((self.data / "ahead.json").exists(), "half a reading isn't kept")
        time.sleep(3)   # a new spare
        self.assertTrue(self.tap(2).startswith("yours"))
        self.assertTrue(self.tap(3).startswith("checked"))
        tap, got, read, judged, done, saved, began, by = json.loads((self.data / "tap-times.json").read_text())[-1]
        self.assertLess(began - got, 1.5, "it waited for a new Claude")
        self.assertEqual([tap, saved, got, began, read, judged, done], sorted([tap, saved, got, began, read, judged, done]))
        self.assertEqual(by, 1)

    def test_a_reading_that_is_nearly_done(self):
        """A tap waits for it, because the check is then faster than one that starts from nothing."""
        self.desk("SLOW2 PROBLEM 4x+3=19\nLINE 4x=16\nEND", "PROBLEM 4x+3=19\nKEEP 1\nLINE x=4\nVERDICT 1-2 holds\nSAY Both hold.\nSKILL linear equations\nEND")
        self.begin_ahead()
        self.assertTrue(self.tap(1).startswith("checked"))
        self.assertEqual([x["math"] for x in self.live()["lines"]], ["$4x=16$", "$x=4$"])

    def begin_ahead(self):
        (self.folder / "ahead/1.jpg").write_bytes(b"x")
        (self.folder / "ahead/1.txt").write_text("read ahead")
        late = time.time() + 10
        while not self.asked() and time.time() < late:
            time.sleep(0.05)

    def test_nobody_there(self):
        self.desk()
        self.camera.kill()
        self.camera.wait()
        self.watcher.wait(10)
        r = subprocess.run([sys.executable, "app/quick.py", "report", self.folder, "1"], cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (6, "the camera is off"))


class Look(Server):
    """The shared look, the search, the live problem and moving terms by hand."""
    def test_theme_everywhere(self):
        theme = (ROOT / "home/theme.css").read_text(encoding="utf-8")
        for f in ("home/home.html", "home/symbols.html", "facet/waiting.html", "facet/page.css", "quiz/myweek.html", "home/connect.html", "home/cards.html", "home/subjects.html", "home/missing.html", "home/station.html", "quiz/template.html", "drill/template.html", "plan/template.html", "algebra/rewrites.html", "algebra/move.html", "modes/modes.html", "home/cathedral.html", "graph/graph.html", "home/minds.html"):
            self.assertEqual((ROOT / f).read_text(encoding="utf-8").count("/*THEME*/"), 1, f)
        tokens = theme[theme.index(":root"):theme.index("html {")]
        self.assertIn(tokens, (ROOT / "graph/graph.html").read_text(encoding="utf-8"), "the graph has its own copy, because it is also opened as a file")
        # Both color schemes set the same names, so nothing keeps a light color in the dark. The fonts are the same in both.
        light, dark = (set(re.findall(r"(--[\w-]+):", part)) for part in tokens.split("@media"))
        self.assertEqual(light - dark, {"--serif", "--sans"})
        self.assertLessEqual(dark, light)
        get = self.start_server(20)   # a lesson is built when it is first opened
        for path in ("/", "/symbols", "/modes", "/rewrites", "/myweek", "/connect", "/cards", "/subjects", "/station", "/missing", "/move", "/facet", "/cathedral", "/graph/graph.html", "/algebra/1.1", "/minds"):
            code, page = get(path)
            self.assertEqual(code, 200, path)
            self.assertIn(b"--pen:", page, path)
            self.assertNotIn(b"/*THEME*/", page, path)
            self.assertEqual(page.count(b'<svg class="m"'), 1, f"{path}: the mark leads back to the menu from every page")
            self.assertNotRegex(page, rb"<!--(MARK|FIGURE)", path)
        self.run_("facet/make_facet.py", "facet/examples/tangent.json", str(self.data / "lessons/t.html"))
        self.assertIn("--pen:", (self.data / "lessons/t.html").read_text(encoding="utf-8"))

    def test_mark(self):
        """The M on the menu is the curve it claims to be, and the four small dots cut its line in the golden ratio."""
        mark = re.search(r'<svg class="m".*?</svg>', (ROOT / "home/mark.svg").read_text(encoding="utf-8"), re.S)[0]
        points = [tuple(map(float, p.split(","))) for p in re.search(r'points="([^"]+)"', mark)[1].split()]
        self.assertGreater(len(points), 50)
        for x, y in points:
            self.assertAlmostEqual(-y, 2 * x ** 2 - x ** 4, places=3)
        a, b, c, d = (float(x) for x in re.findall(r'class="cut" cx="([^"]+)"', mark))
        self.assertAlmostEqual((c - b) / (b - a), (1 + 5 ** 0.5) / 2, places=2)
        self.assertAlmostEqual(-d, a)

    def test_figures(self):
        """The drawings beside the titles are what their sentences say they are."""
        sys.path.insert(0, str(ROOT / "home"))
        import figures as f
        self.assertAlmostEqual(sum(w * h for _, _, w, h in f.halves(30)), 1)
        for x, y in f.lemniscate(38):
            self.assertAlmostEqual(math.hypot(x - 38, y) * math.hypot(x + 38, y), 38 ** 2, places=6)
        corners = f.star()
        self.assertEqual(len({(round(x, 9), round(y, 9)) for x, y in corners}), 7)
        self.assertEqual(len({round(math.dist(a, b), 9) for a, b in zip(corners, corners[1:] + corners[:1])}), 1)
        (x, y), = {f.arc(66, 72, 52, 62, 62, 1)[0]}   # Thales: the two sides from the ends of the half circle meet at a right angle
        self.assertAlmostEqual((x - 14) * (x - 118) + (y - 72) ** 2, 0)
        used = set()
        for page in ROOT.glob("*/*.html"):
            used |= set(re.findall(r"<!--FIGURE (\w+)-->", page.read_text(encoding="utf-8")))
        self.assertLessEqual(used, set(f.FIGURES))
        for name in f.FIGURES:
            drawn = f.figure(name)
            for x, y in re.findall(r"[ML](-?[\d.]+) (-?[\d.]+)", drawn):
                self.assertTrue(-1 <= float(x) <= f.W + 1 and -1 <= float(y) <= f.H + 1, f"{name} leaves its frame at {x}, {y}")
            self.assertRegex(drawn, r'aria-label="[^"]{30,}"')

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_pictures(self):
        """Every topic has a picture button: a drawing that stays in its frame through its whole motion, and one short sentence (REQ-435)."""
        Pages.page_js(self, r"""const P = require('./home/pictures.js'), assert = require('assert/strict'), topics = require('./subjects/map.json').subjects.flatMap(s => s.topics.map(t => t.id));
        assert.deepEqual(Object.keys(P).sort(), [...topics].sort());
        for (const [k, [draw, says]] of Object.entries(P)) { const seen = new Set(); for (let i = 0; i <= 60; i++) { const s = draw(i / 60); seen.add(s); assert.doesNotMatch(s, /NaN|undefined|Infinity/, k);
            for (const m of s.matchAll(/(?:[ML]|cx=")(-?[\d.]+)(?: |" cy=")(-?[\d.]+)/g)) assert.ok(+m[1] >= 0 && +m[1] <= 120 && +m[2] >= 0 && +m[2] <= 72, `${k} leaves its frame at ${m[1]}, ${m[2]}`); }
          assert.ok(seen.size > 1, k + ' moves'); assert.ok(says.length > 25 && says.length < 125 && /[.?…]$/.test(says), k + ': ' + says.length); }
        assert.equal(new Set(Object.values(P).map(p => p[1])).size, topics.length);""")
        self.assertIn("/pictures.js", (ROOT / "home/subjects.html").read_text(encoding="utf-8"))

    def test_plates(self):
        """The drawings on the subject buttons are what their sentences say, all the way through their motion."""
        Pages.page_js(self, r"""const P = require('./home/plates.js'), assert = require('assert/strict'), near = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} is not ${b}`);
        const map = Object.fromEntries(require('./subjects/map.json').subjects.map(s => [s.id, s.from]));
        assert.deepEqual(Object.fromEntries(Object.entries(P.FROM).map(([k, v]) => [k, [...v].sort()])), Object.fromEntries(Object.entries(map).map(([k, v]) => [k, [...v].sort()])));
        assert.deepEqual(Object.keys(P.draw).sort(), [...Object.keys(map), 'map'].sort()); assert.deepEqual(Object.keys(P.SAY).sort(), Object.keys(P.draw).sort());
        for (const [k, draw] of Object.entries(P.draw)) for (let i = 0; i <= 60; i++) { const s = draw(i / 60); assert.doesNotMatch(s, /NaN|undefined|Infinity/, k);
          for (const m of s.matchAll(/(?:[ML]|cx=")(-?[\d.]+)(?: |" cy=")(-?[\d.]+)/g)) assert.ok(+m[1] >= 0 && +m[1] <= (k === 'map' ? 560 : 120) && +m[2] >= 0 && +m[2] <= (k === 'map' ? 100 : 72), `${k} leaves its frame at ${m[1]}, ${m[2]}`); }
        for (let i = 0; i <= 10; i++) { const { c, x } = P.roots(i / 10); for (const v of x) near(v * v - v - 1, c); }
        near(P.roots(0).x[1], (1 + Math.sqrt(5)) / 2); near(P.roots(1).x[0], P.roots(1).x[1]);
        near(P.slope(1e-5), P.slope(0), 1e-4);
        const area = t => P.bars(t).reduce((n, b) => n + b.w * b.h, 0), sums = [0, .4, .7, 1].map(area); assert.ok(sums.every((v, i) => v < 2 / 3 && (!i || v > sums[i - 1]))); near(sums[3], 2 / 3, .02);
        const poly = q => Math.abs(q.reduce((n, p, i) => n + p[0] * q[(i + 1) % q.length][1] - p[1] * q[(i + 1) % q.length][0], 0)) / 2, inside = (p, q) => { const s = q.map((a, i) => { const b = q[(i + 1) % 3]; return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); }); return s.every(v => v > 1e-6) || s.every(v => v < -1e-6); };
        for (let i = 0; i <= 40; i++) { const T = P.triangles(i / 40); for (const q of T) near(poly(q), P.A * P.B / 2);   // they only slide, and never cover each other
          for (let x = .5; x < P.A + P.B; x++) for (let y = .5; y < P.A + P.B; y++) assert.ok(T.filter(q => inside([x + .013, y + .007], q)).length < 2, `triangles overlap at ${i / 40}`); }
        for (let x = .5; x < P.A; x++) for (let y = P.B + .5; y < P.A + P.B; y++) assert.ok(!P.triangles(1).some(q => inside([x, y], q)), 'a² is free');
        for (let x = P.A + .5; x < P.A + P.B; x++) for (let y = .5; y < P.B; y++) assert.ok(!P.triangles(1).some(q => inside([x, y], q)), 'b² is free');
        const edges = P.TOUR.slice(1).map((e, i) => [P.TOUR[i], e].sort().join('')); assert.equal(new Set(edges).size, 10); assert.equal(P.TOUR[0], P.TOUR.at(-1));
        for (const p of Object.values(P.sum)) near(p[1] ** 2, P.cubic(p[0]));
        assert.deepEqual(Object.keys(P.SPOT).sort(), Object.keys(map).sort()); for (const [k, from] of Object.entries(map)) for (const f of from) assert.ok(P.SPOT[f][0] < P.SPOT[k][0], `${f} stands left of ${k}`);
        const seen = t => { const { a, b, p } = P.corner(t), u = [a[0] - p[0], a[1] - p[1]], v = [b[0] - p[0], b[1] - p[1]]; return Math.acos((u[0] * v[0] + u[1] * v[1]) / Math.hypot(...u) / Math.hypot(...v)); };
        for (let i = 0; i <= 10; i++) near(seen(i / 10), (5.72 - 3.7) / 2);   // half the angle at the middle
        for (const y0 of [P.start(0), P.start(1)]) { for (let x = 0; x < 6; x += .5) { const y = P.logistic(y0, x), h = 1e-5; near((P.logistic(y0, x + h) - P.logistic(y0, x - h)) / 2 / h, y * (1 - y), 1e-6); } near(P.logistic(y0, 0), y0); near(P.logistic(y0, 40), 1); }
        for (const k of [1, 2.5, 4]) { let sum = 0; for (let x = -8; x < 8; x += .01) sum += .01 * P.bell(x, k); near(sum, 1, 1e-6); } near(P.bell(0, 4), 2 * P.bell(0, 1));
        const prime = k => { for (let d = 2; d * d <= k; d++) if (k % d === 0) return false; return k > 1; }; for (const { k, gone } of P.sieve(1)) assert.equal(!gone, prime(k), String(k));
        assert.deepEqual([...new Set(P.sieve(1).filter(x => !x.gone && x.k > 3).map(x => x.k % 12))].sort((a, b) => a - b), [1, 5, 7, 11]);
        for (let i = 0; i <= 10; i++) { const { e, a, from } = P.band(i / 10); assert.ok(from < 16 && a.slice(from).every(v => Math.abs(v) < e) && (!from || Math.abs(a[from - 1]) >= e)); }
        near(P.newton[3], Math.SQRT2, .005);
        for (let i = 0; i <= 10; i++) { const f = P.fall(i / 10); assert.equal(f.drop[1], f.thrown[1]); }
        const loss = ([x, y]) => x * x / 2 + 3 * y * y; P.descent.slice(1).forEach((p, i) => assert.ok(loss(p) < loss(P.descent[i])));
        for (let i = 0; i <= 20; i++) { const [o, h] = [26, 11].map((r, k) => P.ring(i / 20, r, k * 2.4 * i / 20)); for (const [x, y] of h) assert.ok(o.every(q => Math.hypot(q[0] - x, q[1] - y) > 2), 'the hole stays inside'); }""")

    def test_finder(self):
        get = self.start_server(20)
        found = json.loads(get("/find.json")[1])
        self.assertLessEqual({"Equation", "Sign", "Word", "Algebra lesson", "Subject", "Topic"}, {x["kind"] for x in found})
        self.assertEqual([x["url"] for x in found if x["title"] in ("Calculus 2", "Galois theory")], ["/subjects#calc2", "/subjects#abstract/galois"])
        self.assertTrue(all(x["title"] and x["url"].startswith("/") for x in found))
        self.assertEqual(get(next(x["url"] for x in found if x["kind"] == "Algebra lesson"))[0], 200)

    def test_last_problem(self):
        page = Pages.example("check")
        (self.data / "lessons").mkdir()
        (self.data / "lessons/check.json").write_text(json.dumps(page), encoding="utf-8")
        (self.data / "lessons/check.html").write_text("x")
        get = self.start_server(20)
        self.assertEqual(json.loads(get("/last.json")[1]), None, "no page of their own yet")
        (self.data / "pages.json").write_text('["check"]')
        live = json.loads(get("/last.json")[1])
        self.assertEqual([s["id"] for s in live["symbols"]], ["g"], "the other three are worked out in a step that is still closed")
        self.assertEqual({m["sym"] for m in live["plot"]["marks"]}, {"g"})
        self.assertNotIn("6(3x+1)", json.dumps(live))
        (self.data / "lessons/check.json").write_text(json.dumps({**page, "relations": []}))   # an older page the builder no longer accepts
        self.assertEqual(json.loads(get("/last.json")[1]), None)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_moves_keep_the_answers(self):
        """Hundreds of random moves: a value that made the equation true still does, and one that didn't still doesn't."""
        Pages.page_js(self, r"""const M = require('./algebra/move.js'), assert = require('assert/strict');
        let seed = 7; const rnd = n => (seed = seed * 48271 % 2147483647) % n;
        const off = (e, at) => M.worth(e[0], at) - M.worth(e[1], at);
        const cases = [['2x+3=11', [{x:4}]], ['5x-4=2x+8', [{x:4}]], ['x/3-2=5', [{x:21}]], ['PV=nRT', [{P:6, V:2, n:3, R:2, T:2}]], ['F=9C/5+32', [{F:212, C:100}, {F:32, C:0.0000001 * 0 + 1e-300}]], ['x^2+x=6', [{x:2}, {x:-3}]], ['x/(2y)=3', [{x:12, y:2}]], ['2(x+3)=10', [{x:2}]], ['-x=4', [{x:-4}]], ['0.5x=-2', [{x:-4}]]];
        let moves = 0;
        for (const [text, right] of cases) for (let run = 0; run < 12; run++) {
          let e = M.read(text).sides;
          for (let k = 0; k < 8; k++) {
            const s = rnd(2), i = rnd(e[s].length), all = [];
            if (!M.zero(e[s][i])) all.push(() => M.across(e, s, i));
            e[s].forEach((t, j) => { if (j !== i && M.alike(t, e[s][i])) all.push(() => M.combine(e, s, i, j)); });
            for (const f of M.factors(e[s])) all.push(() => M.undo(e, f));
            all.push(() => M.both(e, '+−×÷'[rnd(4)], M.term(rnd(5) + 1, rnd(3) + 1)), () => M.turn(e));
            let m; try { m = all[rnd(all.length)](); } catch (x) { assert.match(x.message, /too large/); break; } e = m.sides; moves++;
            assert.ok(m.how && m.why); assert.ok(e.every(x => x.length));
            for (const at of right) assert.ok(Math.abs(off(e, at)) < 1e-6 * (1 + Math.abs(M.worth(e[0], at))), text + ': ' + M.text(e));
            const wrong = Object.fromEntries(Object.entries(right[0]).map(([k, v], n) => [k, v + 1.37 + n])); if (text !== 'x^2+x=6') assert.ok(Math.abs(off(e, wrong)) > 1e-12, text + ' lost its meaning: ' + M.text(e));
          } }
        assert.ok(moves > 600, String(moves));
        let e = M.read('2x+3=11').sides; e = M.across(e, 0, 1).sides; assert.equal(M.text(e), '2x = 11 − 3'); e = M.combine(e, 1, 0, 1).sides; e = M.undo(e, M.factors(e[0])[0]).sides; assert.equal(M.text(e), 'x = 4'); assert.equal(M.alone(e), 'x');
        const pv = M.read('PV=nRT').sides, by = M.undo(pv, M.factors(pv[1]).find(f => M.words(f.by) === 'T')); assert.deepEqual(by.needs, ['T']);
        for (const bad of ['2x', 'x=1=2', 'sin(x)=1', '1/(x+1)=2', '2x+=3', '', '1/0=x', 'x=(2', 'x=<b>']) assert.throws(() => M.read(bad), Error, bad);
        assert.throws(() => M.both(pv, '×', M.term(0))); assert.throws(() => M.both(pv, '÷', M.term(0)));""")


for _name in [n for n in dir(Server) if n.startswith("test_")]:
    setattr(Look, _name, None)


class Docs(Case):
    def test_requirements(self):
        """Every requirement has its own number and says how it is known to hold, and every test it names exists."""
        text = (ROOT / "docs" / "02-requirements.md").read_text(encoding="utf-8")
        rows = re.findall(r"^- (REQ-\d+) (.+)$", text, re.M)
        self.assertGreater(len(rows), 30)
        self.assertEqual(len(rows), len({n for n, _ in rows}))
        for n, row in rows:
            self.assertRegex(row, r"(Test|By hand|Open): ", n)
            for c, t in re.findall(r"\b([A-Z][A-Za-z]+)\.(test_\w+)", row):
                self.assertTrue(hasattr(globals().get(c), t), f"{n} names {c}.{t}, which isn't there")


class Org(Case):
    def test_chain(self):
        """Each role is a fork of the one before it, comes back to its own session, and leaves the camera alone."""
        main, stub = self.data / "main", self.data / "stub"
        for d in (stub, main / "app", main / "home"):
            d.mkdir(parents=True)
        shutil.copy(ROOT / "app/org.sh", main / "app")
        shutil.copy(ROOT / "home/study.py", main / "home")
        shutil.copytree(ROOT / "docs/roles", main / "docs/roles")
        (stub / "claude").write_text('#!/bin/sh\necho "$MATHLEET_ROLE $BEADS_ACTOR: $*"\n')
        (stub / "claude").chmod(0o755)
        env = {**self.env, "PATH": f"{stub}:{os.environ['PATH']}"}
        def do(*args, code=0, **more):
            r = subprocess.run(args, cwd=main, env={**env, **more}, capture_output=True, text=True)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            return r.stdout
        self.assertIn("Start the parent first", do("app/org.sh", "senior", code=1))
        out, it = do("app/org.sh", "it"), (main / "org/it.session").read_text().strip()
        self.assertIn(f"it it: --session-id {it}", out)
        self.assertNotIn("--fork-session", out)
        self.assertIn("SYSTEM.md yet", do("app/org.sh", "senior", code=1))
        self.assertFalse((main / "org/senior.session").exists())
        (main / "org/SYSTEM.md").write_text("a Mac")
        out, senior = do("app/org.sh", "senior"), (main / "org/senior.session").read_text().strip()
        self.assertIn(f"--resume {it} --fork-session --session-id {senior}", out)
        self.assertIn("You were the IT engineer", out)
        self.assertIn(f"--resume {senior} --fork-session", do("app/org.sh", "orchestrator"))
        self.assertEqual(do("app/org.sh", "senior").strip(), f"senior senior: --resume {senior}")
        do("app/org.sh", "new", "senior")
        self.assertNotEqual((main / "org/senior.session").read_text().strip(), senior)
        brief = do(sys.executable, "home/study.py", "brief", MATHLEET_ROLE="it")
        self.assertIn("do NOT start the desk camera", brief)
        self.assertNotIn("Desk camera: read", brief)


class MyWeek(Case):
    """New problems for the slips of the week. Every slip here is made up, and the time is passed in."""
    NOW = datetime(2030, 5, 15, 18, 0).astimezone()   # a Wednesday

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ROOT / "quiz"))
        import myweek
        import weekly
        self.M = myweek
        for module, name, value in ((myweek, "DATA", self.data), (myweek, "STORE", self.data / "myweek.json"), (weekly, "DATA", self.data), (myweek.ask, "DATA", self.data)):
            self.addCleanup(setattr, module, name, getattr(module, name))
            setattr(module, name, value)

    def ago(self, days):
        return self.NOW - timedelta(days=days)

    def log(self, *rows):
        """(days ago, topic, type, problem, detail)"""
        rows = [{"id": n, "time": self.ago(d).isoformat(timespec="seconds"), "topic": t, "type": k, "problem": p, "where": "line 2", "detail": x, "sure": None, "fixed": None} for n, (d, t, k, p, x) in enumerate(rows, 1)]
        (self.data / "mistakes.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    def save(self, name, value):
        (self.data / name).parent.mkdir(parents=True, exist_ok=True)
        (self.data / name).write_text(json.dumps(value))

    def problem(self, n, **more):
        """x + n = 2n, with one answer: x = n"""
        return {"kind": "choose", "problem": f"$x + {n} = {2 * n}$", "choices": [f"$x = {3 * n}$", f"$x = {n}$"], "right": 2, "answer": f"$x = {n}$", "why": f"Take ${n}$ away on both sides.",
                "turn": {"before": f"x + {n} = \\x{{{2 * n}}}", "after": f"x = \\x{{{n}}}", "also": f"{n} was taken away on both sides"}, "check": f"x+{n}={2 * n}", "answers": [{"x": str(n)}],
                "watch": {"line": f"x \\x{{+ {n}}} = {2 * n}", "text": "Which side does it leave, and what happens on the other?"}, **more}

    def one(self):
        """One slip with nothing to match, and three problems for it."""
        self.log((1, "linear equations", "arithmetic", "$x + 3 = 11$", "a number came out differently"))
        key = self.M.board(self.NOW)[1][0]["key"]
        self.M.add({"slips": [{"key": key, "problems": [self.problem(n) for n in (12, 13, 14)]}]}, self.NOW)
        return key

    def at(self, now):
        return self.M.current(self.M.board(now)[1][0])

    def test_grouping(self):
        self.log((1, "chain rule", "concept", "$y = (3x+1)^2$", "the inside was left out"), (2, "signs", "sign", "$5 - x = 2$", "a sign"), (3, "signs", "sign", "$9 - x = 4$", "a sign"),
                 (3, "signs", "arithmetic", "$9 - x = 4$", "a number"), (12, "signs", "sign", "$7 - x = 4$", "too long ago"))
        self.save("review.json", {m: {"first": self.ago(1).isoformat(), "last": self.ago(1).isoformat(), "status": "recheck", "lesson": None} for m in ("$(3x+1)^2$", "$5-x=2$", "$8 = 2x$")})
        q = {"kind": "choose", "ask": "?", "choices": ["1", "2"], "right": 1, "why": "w"}
        self.save("quizzes/week-x.json", {"title": "t", "items": [{**q, "id": "mistake-2", "problem": "$6 - x = 1$"}, {**q, "id": "other", "problem": "$x^3$", "skill": "Cubes"}]})
        self.save("progress/quiz-week-x.json", {"answers": [{"id": i, "ok": False, "sure": True, "at": self.ago(0).timestamp() * 1000} for i in ("mistake-2", "other")]})
        groups, left = self.M.board(self.NOW)
        self.assertEqual({g["type"]: g["count"] for g in groups}, {"sign": 2, "arithmetic": 1, "concept": 1, "page": 1, "quiz": 1})
        self.assertEqual((groups[0]["type"], len(left), len({s["key"] for s in left})), ("sign", 6, 6))
        self.assertEqual(groups[0]["topics"], [("signs", 2)])

    def test_page_first_logged_later(self):
        # Practiced under the name the check page gave it, and logged afterwards: it goes on where it was.
        self.save("review.json", {"$4x + 1 = 9$": {"first": self.ago(1).isoformat(), "last": self.ago(1).isoformat(), "status": "recheck", "lesson": None}})
        key = self.M.board(self.NOW)[1][0]["key"]
        self.M.add({"slips": [{"key": key, "problems": [self.problem(n) for n in (12, 13, 14)]}]}, self.NOW)
        self.M.answer(key, "p1", pick=2, now=self.NOW)
        self.log((0, "linear equations", "arithmetic", "Solve 4x + 1 = 9 for x", "a number"))
        left = self.M.board(self.NOW)[1]
        self.assertEqual([(s["key"], s["st"]["stage"], s["mistakes"]) for s in left], [(key, 2, [1])])
        # One of the new problems, checked on paper, isn't a new slip.
        self.save("review.json", {"$x+13=26$": {"first": self.ago(0).isoformat(), "last": self.ago(0).isoformat(), "status": "recheck", "lesson": None}})
        self.assertEqual(len(self.M.board(self.NOW)[1]), 1)

    def test_stages(self):
        key, M, now = self.one(), self.M, self.NOW
        self.assertEqual(M.needs(now), [])
        self.assertIsNone(M.answer(key, "p2", pick=2, now=now))   # not the one it is at
        self.assertEqual(M.answer(key, "p1", pick=2, now=now), {"ok": True, "stage": 2, "due": None, "done": False, "more": True})
        self.assertIsNone(M.answer(key, "p1", pick=2, now=now))
        self.assertEqual(M.answer(key, "p2", pick=2, now=now)["due"], "2030-05-18")
        self.assertIsNone(self.at(now + timedelta(days=2)))
        self.assertIsNone(M.answer(key, "p3", pick=2, now=now + timedelta(days=2)))
        self.assertEqual((M.summary(now)["waiting"], M.summary(now)["back"], M.summary(now)["ready"]), (1, "2030-05-18", 0))
        later = now + timedelta(days=9)   # its week is over, but it was begun
        self.assertEqual(self.at(later)["id"], "p3")
        self.assertTrue(M.answer(key, "p3", pick=2, now=later)["done"])
        self.assertEqual(M.board(later)[1], [])
        self.assertTrue(json.loads((self.data / "mistakes.jsonl").read_text())["fixed"])
        sys.path.insert(0, str(ROOT / "home"))
        import xp
        self.assertEqual([e["kind"] for e in xp.events(self.data)], ["fixed"])

    def test_going_back(self):
        key, M, now = self.one(), self.M, self.NOW
        self.assertEqual((M.answer(key, "p1", pick=1, now=now)["stage"], self.at(now)["id"]), (1, "p2"))   # stays at the first, with a fresh one
        M.answer(key, "p2", pick=2, now=now)
        self.assertEqual(M.needs(now)[0]["write"], 1)   # the third one was used up
        self.assertEqual(M.answer(key, "p3", pick=1, now=now), {"ok": False, "stage": 1, "due": None, "done": False, "more": False})
        self.assertEqual({k: M.needs(now)[0][k] for k in ("write", "with watch", "stage")}, {"write": 3, "with watch": 1, "stage": 1})
        M.add({"slips": [{"key": key, "problems": [self.problem(n) for n in (15, 16, 17)]}]}, now)
        for id_ in ("p4", "p5"):
            M.answer(key, id_, pick=2, now=now)
        self.assertEqual(M.answer(key, "p6", pick=1, now=now + timedelta(days=3))["stage"], 2)   # the third goes back to the second, and doesn't wait
        self.assertFalse(M.board(now + timedelta(days=3))[1][0]["waiting"])

    def test_comes_back(self):
        """The same slip again, after it was fixed: it starts over, and old problems aren't used twice."""
        key, M, now = self.one(), self.M, self.NOW
        for id_, days in (("p1", 0), ("p2", 0), ("p3", 3)):
            M.answer(key, id_, pick=2, now=now + timedelta(days=days))
        row = json.loads((self.data / "mistakes.jsonl").read_text())
        again = {**row, "id": 2, "fixed": None, "time": (now + timedelta(days=4)).isoformat()}
        (self.data / "mistakes.jsonl").write_text(json.dumps(row) + "\n" + json.dumps(again) + "\n")
        slip, = M.board(now + timedelta(days=5))[1]
        self.assertEqual((slip["key"], slip["st"]["stage"], M.current(slip), M.wants(slip)), (key, 1, None, {"problems": 3, "watch": 1}))

    def test_rewrites(self):
        """Only a slip that clearly is one of the kinds gets rewrites. They are fresh each time, and stay the same until they are answered."""
        fits = lambda type, topic, detail: self.M.fits({"type": type, "topic": topic, "detail": detail})
        for kind, *entry in (("flip-sign", "sign", "inequalities", "divided by a negative number and did not flip the inequality"), ("minus-parens", "sign", "linear equations", "the minus was not distributed to the second term in the parentheses"),
                             ("power-of-sum", "algebra", "expanding", "squared the sum without the middle term"), ("cancel", "algebra", "fractions", "cancelled a term that is not a factor of the top"),
                             (None, "arithmetic", "inequalities", "divided by a negative number and did not flip the inequality"), (None, "algebra", "matrices", "cancelled a term in a matrix fraction, top and bottom"),
                             (None, "concept", "chain rule", "the derivative of the inside is missing"), (None, "sign", "integration by parts", "lost the minus in front")):
            self.assertEqual(fits(*entry), kind, entry)
        self.assertLessEqual(set(self.M.FITS), set(self.M.rewrites.KINDS))
        self.save("progress/algebra-rewrites.json", {"answers": [{"kind": "cancel", "ok": False, "at": self.ago(1).timestamp() * 1000}, {"kind": "log-form", "ok": False, "at": self.ago(2).timestamp() * 1000}, {"kind": "log-form", "ok": True, "at": self.ago(1).timestamp() * 1000}]})
        slip, other = self.M.board(self.NOW)[1]
        self.assertEqual(other["rewrite"], "log-form")
        self.assertEqual((slip["rewrite"], self.M.needs(self.NOW)), ("cancel", []))
        seen = set()
        for _ in range(6):
            p = self.at(self.NOW)
            self.assertEqual((p, p["item"]["kind"]), (self.at(self.NOW), "cancel"))
            seen.add((p["before"], p["after"]))
            self.M.answer(slip["key"], p["id"], ok=False, now=self.NOW)
        self.assertEqual(len(seen), 6)

    def test_rewrite_review_rounds(self):
        key, now = self.M.short("rewrite:cancel"), self.NOW
        self.save("progress/algebra-rewrites.json", {"answers": [dict(kind="cancel", at=self.ago(d).timestamp() * 1000, ok=ok) for d, ok in [(2, False), (1, True)]]})
        self.assertEqual(self.M.board(now)[0][0]["count"], 1)
        self.assertEqual(self.M.answer(key, self.at(now)["id"], ok=True, now=now)["stage"], 2)
        self.assertEqual(self.M.answer(key, self.at(now)["id"], ok=True, now=now)["due"], "2030-05-18")
        self.assertIsNone(self.at(self.ago(-2)))
        later = self.ago(-3)
        self.assertTrue(self.M.answer(key, self.at(later)["id"], ok=True, now=later)["done"])
        self.assertEqual(self.M.board(later)[0][0]["fixed"], 1)

    def test_refused(self):
        self.log((1, "linear equations", "arithmetic", "$x + 3 = 11$", "a number"))
        key = self.M.board(self.NOW)[1][0]["key"]
        rest = [self.problem(13), self.problem(14)]

        def refused(why, problem, more=rest):
            with self.assertRaisesRegex(SystemExit, why):
                self.M.add({"slips": [{"key": key, "problems": [problem, *more]}]}, self.NOW)
        p = self.problem
        refused("right is counted from 1 to 2", p(12, right=3))
        refused("right is counted", p(12, right=0))
        refused("right is counted", p(12, right=True))
        refused("two choices are alike", p(12, choices=["$x=12$", "$x = 12$"]))
        refused("but right points at", p(12, right=1))
        refused("verified solution", p(12, right=1, answer="$x=36$"))
        refused("verified solution", p(12, choices=["36", "12"], right=1, answer="36"))
        refused("doesn't solve it", p(12, answers=[{"x": "11"}]))
        refused("solves it too", p(12, check="x^2=144", answers=[{"x": "12"}]))
        refused("the old problem again", p(12, problem="Solve $x+3 = 11$."))
        refused("is there twice", p(13))
        refused("gives the answer away", p(12, watch={"line": "x \\x{+ 12} = 24", "text": "It is $x = 12$."}))
        refused("outside the box changed", p(12, turn={"before": "x + 12 = \\x{24}", "after": "x = \\x{12}"}))
        refused("the step in turn doesn't hold", p(12, turn={"before": "\\x{x + 12 = 24}", "after": "\\x{x = 36}"}))
        refused("needs check and answers", {k: v for k, v in p(12).items() if k != "check"})
        refused("choice 2 is right too", p(12, choices=["$2x+2$", "$2 + 2x$"], right=1, answer="$2x+2$", check=["2(x+1)", "2x+2"]))
        refused("without !", p(12, why="Well done!"))
        refused("needs hint", p(12, kind="paper"))
        refused("can't typeset", p(12, why="$\\frac{1$"))
        refused("needs 1 more", p(12), rest[:1])
        refused("one of them with watch", p(12, watch=None), [{k: v for k, v in r.items() if k != "watch"} for r in rest])
        with self.assertRaisesRegex(SystemExit, "no slip with the key"):
            self.M.add({"slips": [{"key": "nothing", "problems": rest}]}, self.NOW)
        self.assertEqual(self.M.load(), {"slips": {}})   # nothing is kept from a refused file
        self.assertEqual(self.M.add({"slips": [{"key": key, "problems": [p(12), *rest]}]}, self.NOW), 3)
        file = self.data / "new.json"
        file.write_text("[]")
        self.run_("quiz/myweek.py", "add", str(file), ok=False)
        file.write_text("{")
        self.run_("quiz/myweek.py", "add", str(file), ok=False)

    def test_request(self):
        self.save("study-requests.json", [{"id": 7, "topic": self.M.TOPIC, "at": 0, "status": "waiting"}])
        self.assertTrue(self.M.asked()["going"])
        self.assertIn("skills/myweek/SKILL.md", self.run_("plan/ask.py", "wait"))
        self.run_("plan/ask.py", "done", "7")
        self.run_("plan/ask.py", "done", "8", ok=False)
        self.assertFalse(self.M.asked()["going"])
        self.save("study-requests.json", [{"id": 1, "topic": "optics", "at": 0, "status": "waiting"}])
        self.assertIn("skills/study/SKILL.md", self.run_("plan/ask.py", "wait"))

    def test_routes(self):
        self.NOW = datetime.now().astimezone()
        key = self.one()
        server = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(lambda: (server.terminate(), server.wait()))
        for _ in range(100):
            if (self.data / "server-url").exists() and (self.data / "server-url").read_text():
                break
            time.sleep(.05)
        url = (self.data / "server-url").read_text()

        def ask(path, value=None, **headers):
            data = None if value is None else json.dumps(value).encode()
            try:
                with urllib.request.urlopen(urllib.request.Request(url + path, data, {k.replace("_", "-"): v for k, v in headers.items()}), timeout=20) as r:
                    return r.status, r.read().decode()
            except urllib.error.HTTPError as e:
                return e.code, ""
        code, page = ask("/myweek")
        self.assertEqual(code, 200)
        self.assertNotRegex(page, "__NONCE__|KATEX\\*/")
        now = json.loads(ask("/myweek.json?skip=" + key)[1])["now"]
        self.assertEqual((now["key"], now["problem"]["id"], now["stage"]), (key, "p1", 1))
        self.assertIn("katex", now["problem"]["watch"]["line"])
        self.assertEqual(ask("/myweek.json?skip=../x")[0], 400)
        self.assertEqual(json.loads(ask("/state")[1])["myweek"], {"slips": 1, "ready": 1, "waiting": 0, "back": None})
        good = {"key": key, "id": "p1", "pick": 2}
        self.assertEqual(ask("/myweek", good)[0], 403)
        for bad in ([], {}, {**good, "pick": "2"}, {**good, "pick": True}, {**good, "ok": True}, {"key": key, "id": "p1", "ok": 1}, {**good, "key": ["x"]}):
            self.assertEqual(ask("/myweek", bad, X_MathLeet="1")[0], 400, bad)
        self.assertEqual(json.loads(ask("/myweek", good, X_MathLeet="1")[1])["stage"], 2)
        self.assertEqual(ask("/myweek", good, X_MathLeet="1")[0], 409)
        self.assertNotIn("watch", json.loads(ask("/myweek.json")[1])["now"]["problem"])   # on their own now


class Division(unittest.TestCase):
    # REQ-204, REQ-205: each checked step reveals only its new entries.
    def setUp(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        self.section = section
        self.lesson = json.loads((ROOT / "algebra/sections/algebra-1-1.json").read_text())

    def steps(self, kind, p, d, count):
        steps = [{"kind": kind, "dividend": p, "divisor": d, "through": i,
                  "do": "Fill the next part.", "legal": "Use the division rule"} for i in range(1, count + 1)]
        self.lesson["examples"][0].update(answers=[], steps=steps)
        return steps

    def tables(self):
        self.section.check(self.lesson)
        return [s["table"] for s in self.section.page(self.lesson)["examples"][0]["steps"]]

    def test_both_layouts(self):
        for kind, count in (("long division", 9), ("synthetic division", 7)):
            self.steps(kind, [1, -2, 5, -3], [1, -2], count)
            tables = self.tables()
            rows = {r["label"]: r["cells"] for r in tables[-1]["rows"]}
            if kind == "long division":
                self.assertEqual(rows["Quotient"], [None, "1", "0", "5"])
                self.assertEqual(rows["Remainder"][-1], "7")
            else:
                self.assertEqual(rows["Result"], ["1", "0", "5", "7"])
                self.assertEqual(rows["Multiply"], [None, "2", "0", "10"])
            self.assertEqual(tables[-1]["answer"], "Quotient: $x^{2}+5$. Remainder: $7$.")
            previous = {}
            for t in tables:
                row, start, length = t["new"]
                filled = {(r, c): v for r, line in enumerate(t["rows"]) if line["label"] != "Dividend"
                          for c, v in enumerate(line["cells"]) if v is not None}
                self.assertEqual(filled.keys() - previous.keys(), {(row, c) for c in range(start, start + length)})
                self.assertTrue(previous.items() <= filled.items())
                previous = filled

    def test_missing_powers_and_fractions(self):
        for kind, d, count, result in (("long division", [2, -1], 9, [None, "1/2", "1/4", "1/8"]),
                                       ("synthetic division", [1, "-1/2"], 7, ["1", "1/2", "1/4", "-7/8"])):
            self.steps(kind, [1, 0, 0, -1], d, count)
            rows = {r["label"]: r["cells"] for r in self.tables()[-1]["rows"]}
            self.assertEqual(rows["Dividend"], ["1", "0", "0", "-1"])
            self.assertEqual(rows.get("Quotient", rows.get("Result")), result)
            if "Remainder" in rows:
                self.assertEqual(rows["Remainder"][-1], "-7/8")

    def test_non_linear_and_short_dividends(self):
        for p, d, count, answer in (([1, 0, 0, 0, -1], [1, 0, -1], 9, "Quotient: $x^{2}+1$. Remainder: $0$."),
                                    ([2, 1], [1, 1, 2], 2, "Quotient: $0$. Remainder: $2x+1$."),
                                    ([2, 1], [-1], 6, "Quotient: $-2x-1$. Remainder: $0$.")):
            self.steps("long division", p, d, count)
            self.assertEqual(self.tables()[-1]["answer"], answer)

    def test_refuses_bad_work(self):
        for kind, d in (("synthetic division", [2, -4]), ("synthetic division", [1, 0, -1]), ("long division", [0])):
            self.steps(kind, [1, -2, 5, -3], d, 7)
            with self.assertRaisesRegex(SystemExit, "form x − c|nonzero divisor"):
                self.section.check(self.lesson)
        for change in ({"values": [8]}, {"through": 6}, {"dividend": [2, -2, 5, -3]}, {"divisor": [2, -4]}):
            steps = self.steps("synthetic division", [1, -2, 5, -3], [1, -2], 7)
            steps[-1].update(change)
            with self.assertRaises(SystemExit):
                self.section.check(self.lesson)
        steps = self.steps("long division", [1, -2, 5, -3], [1, -2], 9)
        steps[1]["values"] = [1, 2]  # the product should be x³ − 2x²
        with self.assertRaises(SystemExit):
            self.section.check(self.lesson)


class Boxes(unittest.TestCase):
    def test_order(self):
        """A piece keeps its color although KaTeX draws the bottom of a fraction before its top."""
        sys.path[:0] = [str(ROOT / "facet")]
        import tex
        html = tex.fill({"t": r"$\frac{\x{a}}{\x{b}}$"})["t"]
        seen = re.findall(r'data-box="(\d)"[^>]*>.*?mathnormal[^>]*>(\w)', html[html.index("katex-html"):])
        self.assertEqual(sorted(seen), [("1", "a"), ("2", "b")])


class Lines(unittest.TestCase):
    def test_complex_parts(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for eq in (r"\overline{3+4i}=3-4i", r"\operatorname{Re}(3+4i)=3",
                   r"2\operatorname{Im}(\overline{3+4i})^2=32"):
            self.assertTrue(lines.truth(eq, {}), eq)
        self.assertEqual(lines.letters(r"\operatorname{Re}(z)+\operatorname{Im}(w)"), ["w", "z"])
        for z, inside in ((2+2j, True), (2+3j, False), (2+4j, False)):
            self.assertEqual(lines.truth("|z-2|<3", {"z": z}), inside)
        self.assertIsNone(lines.same("|z|^2", "z^2"))  # real unless the problem says otherwise

    def test_complex_lesson_lines(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        def check(a, b, domain="z w"):
            section.honest(a, b, [], False, "step", {"complex": domain})
        for letter in "zw":
            check(f"|{letter}|^2", rf"{letter}\overline{{{letter}}}")
            with self.assertRaisesRegex(SystemExit, "doesn't hold"):
                check(f"|{letter}|^2", f"{letter}^2")
        check(r"\overline{a+bi}+z", "a-bi+z")
        check("|z-2|<3", r"(\operatorname{Re}(z)-2)^2+\operatorname{Im}(z)^2<9")
        with self.assertRaisesRegex(SystemExit, "real"):
            check("z<3", "z<3")
        section.solved(r"\overline{z}=2+i", [{"z": "2-i"}], "paper", {"complex": "z"})
        with self.assertRaisesRegex(SystemExit, "outside"):
            section.solved("z=i", [{"z": "i"}], "paper", {"complex": "z", "given": "|z|>2"})
        with self.assertRaisesRegex(SystemExit, "solves it too"):
            section.solved(r"\operatorname{Re}(z)=0", [{"z": 0}], "paper", {"complex": "z"})

    def test_cancellation_domain(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for first, second in (("x/x", "1"), ("1", "x/x")):
            self.assertTrue(lines.same(first, second, [{"x": 0}]))
            self.assertIsNone(lines.same(first, second, given=r"x\ne0"))
        self.assertIsNone(lines.same("x/x", "x^2/x^2"))

    def test_irrational_gaps(self):
        """A cancelled denominator adds inputs, also where it is 0 at a number no grid hits."""
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        f = r"\frac{x^2-2}{x^2-2}"
        for a, b in ((f, "1"), ("1", f), (r"\frac{x^4-4}{x^2-2}", "x^2+2"), ("(x^3-2)^{-1}(x^3-2)", "1"), (r"\frac{e^x-2}{e^x-2}", "1"),
                     (r"\frac{x^2-2y^2}{x^2-2y^2}", "1"), (r"\frac{x(x^2-2)}{x^2-2}=x", "0=0")):
            self.assertRegex(lines.same(a, b) or "", "only the .* has a value|is false and", (a, b))
        for a, b, given in ((f, "1", r"x^2\ne2"), (f, r"\frac{(x^2-2)^2}{(x^2-2)^2}", None), (r"\frac{1}{x^2-2}", r"\frac{x^2-2}{(x^2-2)^2}", None),
                            (r"\frac{x^2+2}{x^2+2}", "1", None), (r"\frac{x^2-2}{x-\sqrt{2}}", r"x+\sqrt{2}", r"x\ne\sqrt{2}"),
                            (r"\frac{x^3-2x}{x^2-2}=3", "x=3", None), (r"\sqrt{x^2-2}", r"\sqrt{(x^2-2)}", None)):
            self.assertIsNone(lines.same(a, b, given=given), (a, b))

    def test_power_after_a_function(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for a, b in ((r"\sin(x)^2", r"\sin(x^2)"), (r"\cos\left(x\right)^2", r"\cos(x^2)"), (r"\ln(x)^2", r"\ln(x^2)"), (r"\log_2(x)^2", r"2\log_2(x)")):
            self.assertTrue(lines.same(a, b, given="x>0"), (a, b))
        for a, b in ((r"\sin(x)^2", r"(\sin(x))^2"), (r"\sin x^2", r"\sin(x^2)"), (r"\sin(x)^2+\cos(x)^2", "1"), (r"\sin((x+1)^2)", r"\sin(x^2+2x+1)"),
                     (r"\log_2(x)^2", r"(\log_2 x)^2"), (r"\ln(x^2)", r"2\ln(x)"), (r"\sin(x)y", r"y\sin(x)")):
            self.assertIsNone(lines.same(a, b, given="x>0"), (a, b))

    def test_or_in_a_condition(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for given in (r"x=0\lor x=2", r"x=2\lor x=0", r"x=0 \text{ or } x=2"):
            self.assertIn("x = 2", lines.same("x^2", "x", given=given))
            self.assertIsNone(lines.same("x^2", "2x", given=given))
        self.assertIsNone(lines.same("x^2", "x", given=r"x=1\lor x=0"))
        self.assertTrue(lines.same("xy", "y", given=r"x=1,y=3\lor x=2,y=5"))
        self.assertIsNone(lines.same("xy", "7x-4", given=r"x=1,y=3\lor x=2,y=5"))

    def test_unsampled_answer(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for equation in ("|x|=50", "|x|=50, x<100"):
            self.assertIsInstance(lines.answered(equation, [{"x": 50}]), lines.Unverified)
        self.assertIn("solves it too", lines.answered("|x|=5", [{"x": 5}]))

    def test_all_answers_of_a_system(self):
        """None is only for a list that is proved complete."""
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        s = lambda *pairs: [{"x": x, "y": y} for x, y in pairs]
        r = r"\sqrt{2}"
        for eq, answers in ((r"x^2=1\\y=x", s()), (r"x^2=1\\y=x", s((1, 1))), (r"x+y=3\\x-y=1", s()), (r"x^2=2\\y=x", s((r, r))),
                            (r"x+y=32\\xy=207", s((9, 23))), (r"e^x=y\\y=1", s()), (r"x^2+y^2=0", s()), ("x^2y=4y", [{"x": 2}]), (r"x<5\\y=2", s())):
            found = lines.answered(eq, answers)
            self.assertRegex(found or "", "solves it too", eq)
            self.assertNotIsInstance(found, lines.Unverified)
        for eq, answers, given in ((r"x^2=1\\y=x", s((1, 1), (-1, -1)), None), (r"x^2=1\\y=x", s((1, 1)), "x>0"), (r"x+y=3\\x+y=4", s(), None),
                                   (r"x^2=-1\\y=x", s(), None), ("x^2+y^2+2x+5=0", s(), None), ("x^2+y^2=0", s((0, 0)), None), (r"x^2=2\\y=x", s((r, r), ("-"+r, "-"+r)), None),
                                   (r"\frac{1}{x}+\frac{1}{y}=5\\\frac{1}{x}-\frac{1}{y}=1", s((r"\frac{1}{3}", r"\frac{1}{2}")), None),
                                   ("x^2+y^2=25", [{"y": r"\sqrt{25-x^2}"}, {"y": r"-\sqrt{25-x^2}"}], None), ("ax-4=bx+3", [{"x": r"\frac{7}{a-b}"}], None)):
            self.assertIsNone(lines.answered(eq, answers, given=given), eq)
        self.assertIsNone(lines.answered("x^2+5=A(x-2)^2+B", [], every=["x"]))
        for eq, answers in ((r"e^x=y\\y=1", s((0, 1))), ("xy=0", [{"x": 0}]), (r"2^x=y\\y=0", s()), (r"2^x+y=1\\y=1", s())):   # true, but not proved to be all
            self.assertIsInstance(lines.answered(eq, answers), lines.Unverified, eq)

    def test_unproved_list_is_said(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import section
        with contextlib.redirect_stderr(io.StringIO()) as said:
            section.solved(r"e^x=y\\y=1", [{"x": "0", "y": "1"}], "paper problem 1")
        self.assertIn("Not checked: paper problem 1", said.getvalue())
        with self.assertRaisesRegex(SystemExit, "could not prove"):   # "no solution" is never taken on trust
            section.solved(r"e^x+e^{-x}=y\\y=1", [], "paper problem 1", {"none": True})

    def test_rule_for_each_input(self):
        """A lesson can't use the rule for x >= 7 at 6."""
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines, section
        plain, cases = r"For $x<7$, $a(x)=x+9$. For $x\ge 7$, $a(x)=3x$. Find $a(6)$.", r"Let $a(x)=\begin{cases}x+9 & \text{if } x<7 \\ 3x & x\ge 7\end{cases}$."
        for problem in (plain, cases, r"Let $a(x)=x+9$ for $x<7$ and $a(x)=3x$ for $x\ge 7$."):
            item = lambda rule: {"problem": problem, "functions": {"a(x)": rule}}
            section.honest("a(6)", "15", [], False, "paper", item("x+9"))
            section.honest("a(7)", "21", [], False, "paper", item("3x"))
            for wrong in (("a(6)", "18"), ("a(7)", "16")):
                with self.assertRaisesRegex(SystemExit, "doesn't hold"):
                    section.honest(*wrong, [], False, "paper", item("3x"))
            self.assertEqual(lines.pieces(problem, {"a(x)": "3x"})[1], [])
        item = {"problem": "For $x<1$, $t(x)=x^2-2$. For $x\\ge 1$, $t(x)=x+4$.", "functions": {"t(x)": "x^2-2"}}
        section.solved("t(x)=0", [{"x": r"-\sqrt{2}"}], "paper", item)   # the other root of x^2-2 is above 1
        with self.assertRaisesRegex(SystemExit, "solves it too"):
            section.solved("t(x)=7", [{"x": "-3"}], "paper", item)   # and 3, by the second rule
        with contextlib.redirect_stderr(io.StringIO()) as said:
            section.shown({"problem": "For a day or two $c(d)=4d$. For longer stays $c(d)=3d+2$.", "functions": {"c(d)": "3d+2"}}, "start 6")
        self.assertIn("more than one rule for c(d)", said.getvalue())
        self.assertEqual(lines.pieces("Let $f(x)=x^2-1$, so $f(x)=(x-1)(x+1)$. When is $f(x)=11$?", {"f(x)": "x^2-1"}), ({"f(x)": "x^2-1"}, []))

    def test_real_fractional_powers(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        self.assertIn("only the second line has a value", lines.same("((-4)^{1/2})^2", "-4") or "")
        for exponent, result in (("1/3", "-2"), ("2/6", "-2"), ("2/3", "4"), ("-1/3", "-0.5")):
            self.assertIsNone(lines.same(f"(-8)^{{{exponent}}}", result), exponent)
        self.assertIsNone(lines.same(r"(-\sqrt{64})^{1/3}", "-2"))
        self.assertIsNone(lines.same("((-4)^{1/2})^2", "-4", complex_names=["z"]))
        self.assertIsNone(lines.same("(-8)^{1/3}", r"1+i\sqrt{3}"))

    def test_real_radicals_and_logs(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        eq = r"\sqrt{x}\sqrt{x}=-1"
        self.assertTrue(lines.answered(eq, [{"x": -1}]))
        self.assertIsNone(lines.answered(eq, []))
        for bad in (r"\log_{-2}(-2)=1", r"\ln(-1)-\ln(-1)=0", r"\log_1(1)=0"):
            self.assertFalse(lines.truth(bad, {}))
        for good in (r"\sqrt[3]{-8}=-2", r"\sqrt{4}=2", r"\log_{0.5}(4)=-2", r"\sqrt{-1}=i"):
            self.assertTrue(lines.truth(good, {}))

    def test_numeric_scale(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for eq in ("100000000=100000001", "10000000000000001=10000000000000000", "0.00000001=0"):
            self.assertFalse(lines.truth(eq, {}), eq)
        for eq in ("0.00000001>0", "-0.000000000000001<0", "10000000000000001>10000000000000000",
                   "0.1+0.2=0.3", r"(\sqrt{2})^2=2", r"\frac{1}{3}+\frac{2}{3}=1"):
            self.assertTrue(lines.truth(eq, {}), eq)

    def test_printed_notation(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        self.assertIsNone(lines.same(r"-3x\lt 12", r"x\gt -4"))
        self.assertTrue(lines.same(r"-3x\lt 12", r"x\lt -4"))
        self.assertIsNone(lines.same(".5x", "x/2"))
        self.assertEqual(lines.value("x^12", {"x": 3}), 6)
        self.assertTrue(lines.same("x^12", "x^{12}"))
        self.assertEqual(lines.value("x^{12}", {"x": 3}), 531441)

    def test_zero_power(self):
        """x^0 is 1 wherever x isn't 0. At 0 it has no value here, so that point is left out."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import lines
        self.assertIsNone(lines.same("x^0", "1", given=r"x\ne0"))
        self.assertIsNone(lines.same("x^{-2}", r"\frac{1}{x^2}"))
        for before, after in (("x^0", "0"), ("0^0", "1"), ("x^{-2}", "-x^2")):
            self.assertTrue(lines.same(before, after), before)

    def test_functions(self):
        """A letter with a rule is a function. Any other letter before a parenthesis is multiplied."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import lines
        rules = {"f(x)": "2x+3", "g(x)": "x^2", "f^{-1}(x)": r"\frac{x-3}{2}"}
        for before, after in (("f(3)", r"2 \cdot 3+3"), (r"(f \circ g)(x)", "2x^2+3"), ("g(f(x))", "(2x+3)^2"), ("f^{-1}(f(x))", "x"), ("f(x)=11", "2x+3=11")):
            self.assertIsNone(lines.same(before, after, functions=rules), before)
        for before, after in (("f(3)", "6"), (r"(f \circ g)(x)", "(2x+3)^2"), ("f(x+1)", "2x+4"), ("f^{-1}(x)", r"\frac{1}{2x+3}")):
            self.assertTrue(lines.same(before, after, functions=rules), before)
        self.assertIsNone(lines.same("k(x+1)", "kx+k"))
        self.assertIsNone(lines.answered("f(x)=11", [{"x": "4"}], functions=rules))
        self.assertTrue(lines.answered("f(x)=11", [{"x": "5"}], functions=rules))

    def test_distant_inequalities(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for t in (40, -70, 15000, 40.125):
            self.assertTrue(lines.same(f"2x>{2*t}", f"x>{t+.25}"))
            self.assertIsNone(lines.same(f"2x>{2*t}", f"x>{t}"))
            self.assertTrue(lines.same(f"x>{t}", rf"x\ge {t}"))

    def test_far_from_zero(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for a, b in ((r"\frac{x-100}{x-100}", "1"), (r"\frac{2x-300}{2x-300}", "1"), ("(x-100)^2<1", "(x-100)^2<4"), ("x(x-250)>0", "x(x-250)>9")):
            self.assertTrue(lines.same(a, b), (a, b))
        for a, b in ((r"\frac{x^2-10000}{x-100}", "x+100"), (r"\frac{x-100}{x-100}", "1")):
            self.assertIsNone(lines.same(a, b, given=r"x\ne100"), (a, b))
        for a, b in (("(x-100)^2<4", "x^2-200x+9996<0"), ("3x+450=900", "x=150"), (r"\frac{x}{40}+250", r"\frac{x+10000}{40}"), ("0.05x^2>500", "x^2>10000"), ("2^{x+50}", r"2^x\cdot2^{50}"), ("10^{x+12}", r"10^x\cdot10^{12}"), ("e^{x+30}", r"e^x\cdot e^{30}"), ("500(1.06)^x", r"500e^{x\ln(1.06)}")):
            self.assertIsNone(lines.same(a, b), (a, b))

    def test_curve_points(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        self.assertTrue(lines.same("x^2+y^2=25", "x^2+y^2=36"))
        for before, after in (("4x^2+9y^2=36", "x^2/9+y^2/4=1"),
                              ("(x-150)^2+(y-200)^2=1", "(y-200)^2=1-(x-150)^2"),
                              ("x^2-y^2=2", "x^2=2+y^2")):
            self.assertIsNone(lines.same(before, after))
        self.assertTrue(lines.same("x^2+y^2=-1", "x^2+y^2=-2"))
        self.assertIsNone(lines.same("x^2+y^2=-1", "x^2+y^2=-2", none=True))

    def test_all_polynomial_roots(self):
        sys.path.insert(0, str(ROOT / "algebra"))
        import lines
        for eq, partial, rest, missing in (
            ("x^3=8", [2], [r"-1+i\sqrt{3}", r"-1-i\sqrt{3}"], "i"),
            ("x^4-1=0", [1, -1], ["i", "-i"], "i"),
            ("(x^2-2)(x-1)=0", [1], [r"\sqrt{2}", r"-\sqrt{2}"], "1.414"),
            ("(6x-1)(x-2)=0", [2], ["1/6"], "0.166"),
            ("(x-3)^5=0", [], [3], "3")):
            answers = lambda xs: [{"x": x} for x in xs]
            self.assertIn(missing, lines.answered(eq, answers(partial)) or "")
            self.assertIsNone(lines.answered(eq, answers(partial + rest)))
        self.assertIsNone(lines.answered("x^3=8", [{"x": 2}], given=r"x\in\mathbb{R}"))

    def test_given(self):
        """A rule with a condition holds there, and is refused without it."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import lines
        for before, after, given in ((r"\ln(ab)", r"\ln a+\ln b", "a>0, b>0"), (r"\sqrt{x^2}", "x", r"x \ge 0")):
            self.assertIsNone(lines.same(before, after, given=given), before)
            self.assertTrue(lines.same(before, after), before)
        self.assertIsNone(lines.answered("x^2=9", [{"x": "3"}], given="x>0"))
        self.assertTrue(lines.answered("x^2=9", [{"x": "-3"}], given="x>0"))
        self.assertIsNone(lines.answered(r"y=\frac{1}{x-8}", [{"x": r"\frac{1}{y}+8"}], given=r"x \ne 8"))   # an answer with another letter in it

    def test_named_and_vanishing(self):
        """A letter can stand for a number, and two numbers near 0 are not equal because of that."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import lines
        named = r"a=\log_2(3), b=\log_2(5)"
        self.assertIsNone(lines.same(r"\log_2(45)", "2a+b", given=named))
        self.assertTrue(lines.same(r"\log_2(45)", "a+2b", given=named))
        self.assertIsNone(lines.answered("27^{x-1}=9^{x+1}", [{"x": "5"}]))
        self.assertTrue(lines.answered("x^2=9", [{"x": "3"}]))

    def test_one_row(self):
        """A box over two equations would print them as one."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import section
        section.one_row(r"\x{2<x} \\ \x{x<5}", "here")
        with self.assertRaises(SystemExit):
            section.one_row(r"\x{2<x \\ x<5}", "here")

    def test_rule_shown(self):
        """The problem has to say what the function does, and an inverse has to undo it."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import section
        section.shown({"problem": "Let $f(x) = 2x+3$.", "functions": {"f(x)": "2x+3", "f^{-1}(x)": r"\frac{x-3}{2}"}}, "here")
        for problem, inverse in (("Find $f(3)$.", r"\frac{x-3}{2}"), ("Let $f(x) = 2x+3$.", r"\frac{x+3}{2}")):
            with self.assertRaises(SystemExit):
                section.shown({"problem": problem, "functions": {"f(x)": "2x+3", "f^{-1}(x)": inverse}}, "here")


class Kiro(unittest.TestCase):
    """Another company's model writes drafts. It gets no tools, an empty folder, and nothing but the text it is sent."""

    def test_limits(self):
        sys.path[:0] = [str(ROOT / "algebra")]
        import kiro
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "kiro-cli"
            fake.write_text("#!/usr/bin/env python3\nimport json, os, sys\nprint('Here it is:\\n```json\\n' + json.dumps({'examples': [], 'args': sys.argv[1:], 'files': os.listdir('.')}) + '\\n```')\nprint('Credits: 1.50', file=sys.stderr)\n")
            fake.chmod(0o755)
            before = os.environ["PATH"]
            os.environ["PATH"] = f"{tmp}:{before}"
            try:
                found, cost = kiro.ask("a lesson, please", "examples", "some-model")
            finally:
                os.environ["PATH"] = before
        self.assertEqual((found["files"], cost), ([], "Credits: 1.50"))
        self.assertIn("--trust-tools=", found["args"])
        self.assertEqual(found["args"][-1], "a lesson, please")
        self.assertIsNone(kiro.answer("no lesson { here }", "examples"))

        # Capture the actual outbound review request. No Beads task or model call is made.
        lesson = (ROOT / "algebra/sections/algebra-1-1.json").read_text(encoding="utf-8")
        with patch.object(kiro, "beads", return_value=""), patch.object(kiro, "ask", return_value=({"findings": []}, "offline")) as ask, contextlib.redirect_stdout(io.StringIO()):
            kiro.review("1.1", "offline")
        expected = f"{kiro.REVIEW}\nTHE FORMAT AND RULES\n{kiro.section.__doc__}\nTHE LESSON\n{lesson}"
        self.assertEqual(ask.call_count, 1)
        self.assertTrue(ask.call_args.args == (expected, "findings", "offline"), "Review must send only its instructions, the rules, and the selected lesson")

    def test_draft(self):
        sys.path[:0] = [str(ROOT / "algebra")]
        import kiro
        good = json.loads((ROOT / "algebra/sections/algebra-1-3.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "algebra-1-3.json"
            for spoil, says in ((lambda d: None, "^every line holds$"), (lambda d: d["paper"][0].update(problem="Solve $x+4y=40$ and $x-4y=9$."), "paper 1 shows"), (lambda d: d["paper"][0].update(answers=[{"x": "1", "y": "1"}]), "solve")):
                bad = json.loads(json.dumps(good))
                spoil(bad)
                draft.write_text(json.dumps(bad), encoding="utf-8")
                self.assertRegex(kiro.check(draft), says)


sys.path.insert(0, str(ROOT / "plan"))
from test_section_lean import SectionLean  # noqa: E402
from test_algebra_prove import Proofs  # noqa: E402
from test_review import Review  # noqa: E402
from test_stuck import Stuck  # noqa: E402
from test_stuck_more import LessonLookBackChecks, LiveHelpQueue, TapHelp  # noqa: E402
from test_skeptic import Skeptic  # noqa: E402
from test_which import Which  # noqa: E402
from test_cards import Cards  # noqa: E402
from test_missing import Missing  # noqa: E402
from test_missing_page import MissingPage  # noqa: E402
from test_missing_log import MissingLog  # noqa: E402
from test_fix_missing import FixMissing  # noqa: E402
from test_fix_pages import FixMyWeek, FixPages, FixPagesInChrome  # noqa: E402
from test_fix_lines import FixLines  # noqa: E402
from test_fix_live import FixLive  # noqa: E402
from test_fix_lessons import FixLessons  # noqa: E402

unittest.main()
