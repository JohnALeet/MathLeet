"""The line checker and the page Rearrange an equation: what TeX shows, no lost solutions, no "no solution" on trust (REQ-411)."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "algebra"))
import lines  # noqa: E402
import prove  # noqa: E402

# the same on the page, without and with braces
SHOWN = [(r"\frac12x", r"\frac{1}{2}x"), (r"\frac1{x}", r"\frac{1}{x}"), (r"\frac{1}2", r"\frac{1}{2}"), (r"\frac ab", r"\frac{a}{b}"), (r"\frac ab^2", r"{\frac{a}{b}}^2"),
         (r"\sqrt x", r"\sqrt{x}"), (r"\sqrt49", r"\sqrt{4}9"), (r"\sqrt[3]x", r"\sqrt[3]{x}"), (r"\sqrt[3]27", r"\sqrt[3]{2}7"), ("x^12", "x^{1}2"), ("x_12", "x_{1}2"),
         (r"\frac\pi2", r"\frac{\pi}{2}"), (r"\tfrac34x", r"\tfrac{3}{4}x"), (r"\dfrac123", r"\dfrac{1}{2}3"), (r"\sqrt\frac12", r"\sqrt{\frac{1}{2}}"), (r"x^\frac12", r"x^{\frac{1}{2}}"), (r"\log_28", r"\log_{2}8")]
AT = {"x": 6, "a": 8, "b": 2, "x_1": 5}


def page_js(case, code):
    done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
    case.assertEqual(done.returncode, 0, done.stderr)


class FixLines(unittest.TestCase):
    def test_one_token_without_braces(self):
        for short, full in SHOWN:
            self.assertTrue(lines.close(lines.value(short, AT), lines.value(full, AT)), short)
        self.assertEqual(lines.value(r"\frac12x", {"x": 6}), 3)
        self.assertEqual(lines.value(r"\sqrt49", {}), 18)
        self.assertIsNone(lines.same(r"\frac12x", "x/2"))
        for a, b in ((r"\frac12x", "12/x"), (r"\sqrt49", "7")):
            self.assertTrue(lines.same(a, b), a)

    def test_marks_stay_whole(self):
        for marked, full in ((r"\sqrt\x{16}", "4"), (r"2^\x{10}", "1024"), (r"\frac\x{12}{3}", "4"), (r"\frac{12}\x{24}", r"\frac{1}{2}"), (r"\frac{\frac{1}{2}}\p{t}{10}", r"\frac{1}{20}")):
            self.assertTrue(lines.close(lines.value(marked, {}), lines.value(full, {})), marked)
        self.assertEqual(lines.value(r"3\x{2+1}", {}), 7)   # no parentheses on the page, so none here

    def test_unclear_without_braces(self):
        """What the page shows makes no sense, so nothing is said about it."""
        for tex in (r"\sqrt1.5", "x^a_1", r"\sqrt x_1", r"\sqrt(x+1)", "x^(2)", "x^-1", r"\frac.52"):
            with self.assertRaises(lines.Unreadable, msg=tex):
                lines.value(tex, AT)
        with self.assertRaises(lines.Unreadable):
            lines.value("x^f(2)", {**AT, **lines.known({"f(x)": "x+1"})})

    def test_proofs_read_the_same(self):
        for short, full in ((r"\frac12x", r"\frac{1}{2}x"), (r"\sqrt49", r"\sqrt{4}9"), ("x^12", "x^{1}2"), ("x_12", "x_{1}2"), (r"\frac ab", r"\frac{a}{b}"), (r"\frac\pi2", r"\frac{\pi}{2}")):
            self.assertEqual(prove.step(short, "y", {}), prove.step(full, "y", {}), short)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_page_shows_the_same(self):
        page_js(self, r"""const K = require('./facet/katex/katex.min.js'), assert = require('assert/strict');
        const show = t => K.renderToString(t, {output: 'mathml'}).replace(/<annotation.*?<\/annotation>/s, '').replace(/<\/?mrow>/g, '');
        for (const [a, b] of """ + json.dumps(SHOWN) + r""") assert.equal(show(a), show(b), a);""")

    def test_an_answer_that_divides(self):
        """Where an answer has no value, it doesn't cover what solves the problem there."""
        found = lines.answered("xy=x", [{"y": "x/x"}])
        self.assertIsInstance(found, lines.Unverified)
        self.assertIn("x = 0", found)
        for eq, answers, given in (("xy=x", [{"y": "x/x"}], r"x\ne0"), ("xy=x", [{"y": "x/x"}, {"x": "0"}], None), ("ax-4=bx+3", [{"x": r"\frac{7}{a-b}"}], None),
                                   (r"A=\frac12bh, b\ne0", [{"h": r"\frac{2A}{b}"}], None), (r"y=\frac{2x+1}{x-5}", [{"x": r"\frac{5y+1}{y-2}"}], None),
                                   ("ax^2+bx+c=0", [{"x": rf"\frac{{-b{s}\sqrt{{b^2-4ac}}}}{{2a}}"} for s in "+-"], r"a\ne0")):
            self.assertIsNone(lines.answered(eq, answers, given=given), eq)
        for eq, answers in ((r"A=\frac12bh", [{"h": r"\frac{2A}{b}"}]), ("PV=nRT", [{"T": r"\frac{PV}{nR}"}])):
            self.assertIsInstance(lines.answered(eq, answers), lines.Unverified, eq)

    def test_no_solution_needs_a_proof(self):
        for eq in ("x>0", "1/x=1/50", "x<3, x>1", r"(x-1)^2\le0", "|x-400|=3", r"\ln x=5", "3=3", r"\sqrt{x^2-2}+\sqrt{2-x^2}=0", "2^x>5", "x^2>5000"):
            found = lines.answered(eq, [])
            self.assertTrue(found, eq)
            self.assertNotIsInstance(found, lines.Unverified, eq)
        for eq in ("1/x=0", r"\sqrt{x}=-3", r"\sqrt{x}<-2", "|x|=-2", "|x|<-3", "|x|<0", "|2x-5|+7=3", "2^x=-4", "2^x=0", "e^x<0", "x^2<0", "x^2+1<0", "x<1, x>3", r"\frac{x}{x-2}=\frac{2}{x-2}",
                   r"\sqrt{x-1}=-x", r"\sqrt{x+5}+\sqrt{x}=1", "x=x+1", r"x\ne x", "1=2"):
            self.assertIsNone(lines.answered(eq, []), eq)
        for eq in ("2^x=2^{50}", r"\sin x=2", r"\ln(x)=\ln(-x)"):
            self.assertIsInstance(lines.answered(eq, []), lines.Unverified, eq)
        self.assertIsNone(lines.answered("|z+6i|=-2", [], complex_names=["z"]))
        self.assertIsInstance(lines.answered("|z+6i|=200", [], complex_names=["z"]), lines.Unverified)
        self.assertIsNone(lines.answered("x>0", [{"x": "1"}]))   # examples of an inequality, not a list

    def test_whole_number_parts(self):
        for tex, want in ((r"\lfloor0.9999999999\rfloor", 0), (r"\lceil0.0000000001\rceil", 1), (r"\lfloor-0.0000000001\rfloor", -1), (r"\lceil\frac{10000000001}{10000000000}\rceil", 2),
                          (r"\lfloor3\rfloor", 3), (r"\lfloor\log_2(8)\rfloor", 3), (r"\lceil\sqrt{49}\rceil", 7)):
            self.assertEqual(lines.value(tex, {}), want, tex)
        self.assertIsNone(lines.same(r"\lfloor0.9999999999\rfloor", "0"))

    def test_thousands(self):
        """10\\,000 is one number, not 10 times 0."""
        for tex, want in ((r"10\,000", 10000), (r"1\,220\,703", 1220703), ("24{,}389", 24389), (r"2\,300x", 2300), (r"2\,x", 2), (r"3\,(4)", 12), (r"4\,30", 120)):
            self.assertEqual(lines.value(tex, {"x": 1}), want, tex)
        self.assertIsNone(lines.same(r"2\cdot5\,000", r"10\,000"))
        self.assertIsNotNone(lines.same(r"2\cdot5\,000", r"1\,000"))

    def test_fast_enough(self):
        """A live check gives all its lines 2.5 seconds together."""
        start = time.process_time()
        for _ in range(5):
            self.assertIsNone(lines.same(r"\frac12x^2+\frac ab=\sqrt49", r"x^2=2(18-\frac{a}{b})"))
        self.assertLess(time.process_time() - start, 2.5)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_moves_name_what_may_not_be_0(self):
        page_js(self, r"""const M = require('./algebra/move.js'), assert = require('assert/strict');
        for (const [t, needs] of [['x/x=1', ['x']], ['0/x=3', ['x']], ['x/(1/y)=2', ['y']], ['x^-1*x=1', ['x']], ['x^0=1', ['x']], ['xy/(2y)=3', ['y']], ['2x+3=11', []]]) assert.deepEqual(M.read(t).needs, needs, t);
        for (const t of ['(x+1)^0=1', '0^0=1']) assert.throws(() => M.read(t), Error, t);
        const eq = M.read('x=0').sides, by = t => { const r = M.read(t + '=0'); return [r.sides[0][0], r.needs]; };
        for (const op of '+−×÷') for (const t of ['1/x', 'x/x']) assert.deepEqual(M.both(eq, op, ...by(t)).needs, ['x'], op + t);
        assert.deepEqual(M.both(eq, '+', by('1/x')[0]).needs, ['x']); assert.match(M.both(eq, '+', by('1/x')[0]).why, /x isn’t 0/);
        assert.deepEqual(M.both(eq, '+', ...by('3x')).needs, []);""")


if __name__ == "__main__":
    unittest.main()
