"""The lessons after the review of 2026-12-31: right numbers, questions that stand alone, and names that lead to the right station (REQ-419, REQ-422, REQ-436)."""
import json
from math import sqrt
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
import subjects  # noqa: E402

LEANS = re.compile(r"\b(that|this|these|those|the same) (\$L\$|circle|line|collision|directions?|loop|curve|matrix|function|series|group|space)\b(?! (is|has|as|with|about|that))|^What (is it|does that|does it (give|make|say)) |\b(now|above|before this)\b[, ]|does the theorem say", re.I)


class FixLessons(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, subjects, "HERE", subjects.HERE)
        subjects.HERE = ROOT / "subjects"
        self.all = subjects.topics()

    def lesson(self, topic):
        return json.loads((ROOT / "subjects/stations" / f"{self.all[topic]['subject']}.json").read_text(encoding="utf-8"))[topic]

    def text(self, topic):
        return json.dumps([self.lesson(topic), {k: self.all[topic][k] for k in ("says", "why", "check")}], ensure_ascii=False).replace("\\\\", "\\")

    def test_form(self):
        self.assertEqual(subjects.problems(), [])
        self.assertEqual(subjects.faults(), [])

    def test_questions_stand_alone(self):
        """A quick look can ask the second question without the first."""
        for i, t in self.all.items():
            for c in t["check"]:
                self.assertNotRegex(c["q"], LEANS, i)
        for i, needed in {"momentum": "stick together", "gradient-descent": "$L(w)=w^2$", "pca": "variance", "residues": "residues", "contour-integrals": "unit circle", "covering-spaces": r"\mapsto", "euler-characteristic": "$V-E+F$"}.items():
            self.assertIn(needed, self.all[i]["check"][1]["q"], i)

    def test_rsa(self):
        """Exactly one of the choices opens every message."""
        c = self.all["rsa"]["check"][0]
        p, q, e = (int(re.search(rf"\${x}=(\d+)", c["q"])[1]) for x in "pqe")
        works = [all(pow(pow(m, e, p * q), int(d), p * q) == m for m in range(p * q)) for d in c["choices"][:-1]]
        self.assertEqual(works, [k == c["answer"] for k in range(3)])

    def test_numbers(self):
        self.assertIn(f"{(sqrt(25.0801) - 5) / .01:.4f}", self.lesson("chain-rule")["example"]["check"])
        self.assertNotIn("x=2", self.lesson("rational-expressions")["slip"].replace(" ", ""), "2 isn't allowed there")
        f = lambda x: x ** 3 + x - 3
        self.assertTrue(f(1.21) < 0 < f(1.215))
        self.assertIn("f(1.215)", self.lesson("root-finding")["example"]["check"])

    def test_wrong_rules_are_gone(self):
        for topic, gone in {"hashes": "received yourself, and compare", "circuits": "Same current means series", "epsilon-delta": r"\min\left(1,\frac{\varepsilon}{M}", "cauchy-sequences": "terms can't reach", "forced": "multiply the guess by $t$",
                            "uniform-convergence": "is a limit of polynomials", "quadratic-residues": '"The squares are 1, 4 and 2."', "cosets": "let $H$ contain", "linear-systems": "needs an eigenvalue with a positive real part", "regression": "misses around the line follow"}.items():
            self.assertNotIn(gone, self.text(topic), topic)
        self.assertEqual(sum(r"\partial L}{\partial w}" in x for x in self.lesson("backpropagation")["eq"]), 2, "one for each layer")
        for topic, there in {"polar-calculus": r"r=3+\cos\theta", "exponents": "or $a>0$", "modular": "share no factor", "quantifiers": "$P$ and not $Q$", "likelihood": "density", "magnetism": "plane of the coil"}.items():
            self.assertIn(there, self.text(topic), topic)

    def test_integers(self):
        """"Whole numbers" start at 0. Where negative ones count, the text says integers."""
        for topic in ("covering-spaces", "fundamental-group", "quotients", "lattices", "diophantine", "euclid", "groups", "fields", "modules", "trig-equations", "complex-exp-log"):
            left = re.findall(r"(?<!positive )(?<!in )whole numbers?(?! and their negatives)|(?:with|for some|for every|no) whole \$?\w+", self.text(topic))
            self.assertEqual(left, [], topic)

    def test_names(self):
        find = subjects.matcher(self.all)
        for name, topic in {"Apply the Chinese remainder theorem": "crt", "A conditional probability problem": "conditional-probability", "Using the Pythagorean theorem": "pythagoras", "Cantor's diagonalization argument": "infinite-sets",
                            "Partial differential equations": "fourier-heat", "An exact differential equation": "exact-equations", "Solving systems of differential equations": "linear-systems", "The least-squares line": "regression",
                            "Primitive roots of unity": "complex-polar", "Product rule for logarithms": "logarithms", "Product rule": "derivative-rules", "Least squares": "inner-products", "Slope fields": "slope-fields"}.items():
            self.assertEqual(find(name), {topic}, name)
        for name in ("Poisson distribution", "Geometric distribution", "Hyperbolic geometry", "Prove that Q[x] is a unique factorization domain", "Counting lattice paths", "Cauchy principal value of an integral", "Sturm-Liouville problems",
                     "Connected components of a graph", "Choosing the step size"):
            self.assertEqual(find(name), set(), name)
        self.assertEqual(subjects.named()["formulas"]["crt"], "crt")
        for i, t in self.all.items():
            self.assertIn(find(f"Practice: {t['title']}, part 2"), ({i}, set()), t["title"])


if __name__ == "__main__":
    unittest.main()
