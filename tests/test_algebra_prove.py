"""Translation tests need only Python. The rejection test runs when Lean is installed."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'algebra'))
import prove


class Proofs(unittest.TestCase):
    def test_translation(self):
        statement = prove.step(r'\frac{a}{z}', r'a/z', {'complex': 'z', 'given': 'a>0'})
        for part in ('(a : ℝ)', '(z : ℂ)', 'given1', 'domain1', 'z ≠ 0'):
            self.assertIn(part, statement)
        self.assertIn(' ↔ ', prove.step('x^2=4', 'x=2', {}))
        self.assertIn(' → ', prove.step('x=2', 'x^2=4', {}, True))
        self.assertIn('0 ≤ x', prove.step(r'\sqrt{x}', 'x', {}))
        self.assertIn('((4 : ℤ) - (2 : ℤ))', prove.step('x^{4-2}', 'x^2', {}))
        self.assertIn('given2', prove.step('b^r', 'b^r', {'given': r'b>0, b\ne1'}))

    def test_local_domains(self):
        # A domain restriction in one alternative does not constrain the other.
        statement = prove.step(r'x=0\lor 1/x=1', r'x=0\lor x=1', {})
        self.assertNotIn('domain1', statement)
        self.assertIn('∨ (x ≠ 0 ∧', statement)
        self.assertNotIn('domain1', prove.step('1/0', '4', {}))
        self.assertNotIn('given1', prove.answer('x^2=1', {'given': 'x>0'}, {'x': '-1'}))
        self.assertNotIn('given1', prove.answer('x_{1}=0', {'given': 'x_{1}>0'}, {'x_1': '0'}))
        with self.assertRaises(prove.Unsupported):
            prove.answer('x_{1}=0', {}, {'x_1': 'x_{1}'})
        with self.assertRaisesRegex(prove.Unsupported, 'not in the problem'):
            prove.answer('x=2', {}, {'x': '2', 'u': '999'})

    def test_answer_must_be_a_defined_value(self):
        claim = prove.answer('x=0', {'given': 't>0'}, {'x': '1/(t-t)'})
        self.assertNotIn('domain1', claim)
        self.assertIn(': ((t - t) ≠ 0 ∧', claim)
        with self.assertRaisesRegex(prove.Unsupported, 'assigned letter'):
            prove.answer('x^2=4', {'answers': [{'x': 'x'}]})

    def test_reader(self):
        item = {'functions': {'f(t)': 't^2+1'}}
        self.assertEqual(prove.step(r'\x{f(-x)}', '1+x^2', item),
                         prove.step('(-x)^2+1', '1+x^2', {}))
        with self.assertRaises(prove.Unsupported):
            prove.step(r'\sqrt[3]{x}', 'x', {})

    def test_power_after_a_function(self):
        self.assertIn('((Real.sin x) ^ 2) = (Real.sin (x ^ 2))', prove.step(r'\sin(x)^2', r'\sin(x^2)', {}))
        self.assertIn('((Real.log x) ^ 2)', prove.step(r'\ln(x)^2', '1', {'given': 'x>0'}))
        self.assertIn('(Real.sin (x ^ 2)) = (Real.sin (x ^ 2))', prove.step(r'\sin x^2', r'\sin(x^2)', {}))

    def test_lost_condition_has_to_be_proved(self):
        claim = prove.step('(x^2-2)/(x^2-2)', '1', {})
        self.assertNotIn('domain1', claim)
        self.assertIn('(True → ((x ^ 2) - (2 : ℝ)) ≠ 0)', claim)
        self.assertIn('domain1', prove.step('1/x+1/x', '2/x', {}))   # nothing lost
        self.assertIn(': ((0 : ℝ) ≠ 0 ∧ ', prove.step('x/x+1/0', '1+1/0', {}))   # never an assumption

    def test_rule_for_the_input(self):
        item = {'problem': r'For $x<7$, $a(x)=x+9$. For $x\ge 7$, $a(x)=3x$.', 'functions': {'a(x)': '3x'}, 'answers': [{'x': '8'}]}
        self.assertIn('(6 : ℝ) ≥ (7 : ℝ) ∧ ', prove.step('a(6)', '18', item))
        with self.assertRaisesRegex(prove.Unsupported, 'other rules'):
            prove.answer('a(x)=24', item)
        self.assertIn('x ≥ (7 : ℝ)', prove.answer('a(x)=24', {**item, 'given': r'x \ge 7'}))
        with self.assertRaisesRegex(prove.Unsupported, 'which rule'):
            prove.step('c(3)', '11', {'problem': 'First $c(d)=4d$, later $c(d)=3d+2$.', 'functions': {'c(d)': '3d+2'}})

    def test_interval_answer(self):
        doc = {'paper': [{'check': 'x^2<1', 'answers': [{'x': '0'}], 'answer': '$-1<x<1$'}]}
        (label, fn, args), (interval, check, both) = prove.tasks(doc)
        self.assertEqual(label, 'paper 1 answer 1')
        self.assertIn(' < ', fn(*args))
        self.assertEqual(interval, 'paper 1 solution interval')
        self.assertEqual(check(*both), prove.step('x^2<1', '-1<x<1', {}))

    def test_batch_without_lean(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source, code = folder / 'lesson.json', folder / 'Batch.lean'
            source.write_text(json.dumps({'starts': [{'lines': ['x=2', 'x^2=4', r'\sqrt[3]{x}=1'],
                                                      'gains': [2], 'answers': [{'x': '2'}]}]}))
            run = subprocess.run([sys.executable, prove.__file__, source, '--write', code],
                                 env={**os.environ, 'MATHLEET_LEAN': str(folder/'missing')},
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 1)
            for part in ('proved: 0\n', 'not translated: 1\n', 'not proved: 3\n',
                         'start 1 line 3: indexed or complex root', 'start 1 answer 1: Lean'):
                self.assertIn(part, run.stdout)
            self.assertIn(' → ', code.read_text())
            self.assertNotIn('sorry', code.read_text())

    def test_incomplete_or_sorry_is_not_a_proof(self):
        n = len(prove.HEADER.splitlines()) + 2
        warning = {'severity': 'warning', 'pos': {'line': n}, 'data': "declaration uses 'sorry'"}
        done = {'severity': 'information', 'pos': {'line': n+1}, 'data': '"Batch complete"'}
        for messages in ([], [warning, done]):
            run = subprocess.CompletedProcess([], 0, '\n'.join(map(json.dumps, messages)), '')
            with patch.object(prove, 'available', return_value=True), patch.object(subprocess, 'run', return_value=run):
                self.assertIn('claim', prove.check([('claim', ': True')]))

    @unittest.skipUnless(prove.available(), 'needs Lean with Mathlib')
    def test_lean_rejects_bad_steps(self):
        pairs = [('x+1', 'x-1'), ('x^2=4', 'x=2'), ('x^2=x', 'x^2/x=x/x'),
                 ('1', 'x/x'), ('x+1', '1+x'), ('1/0', '1'), (r'\sqrt{-4}', '0')]
        claims = [(str(i), prove.step(a, b, {})) for i, (a, b) in enumerate(pairs)]
        claims += [('complex', prove.step(r'\overline{z}', r'\overline{z}', {'complex': 'z'})),
                   ('division', prove.step('1/x+1/x', '2/x', {})),
                   ('out of domain', prove.answer('x/x=1', {}, {'x': '0'})),
                   ('imaginary', prove.answer('x^2=-1', {}, {'x': 'i'})),
                   ('missing answer', prove.answer('x^2=4', {'answers': [{'x': '2'}]})),
                   ('gain', prove.step('x=2', 'x^2=4', {}, True)),
                   ('nonzero', prove.step('x^2=x', 'x=1', {'given': r'x\ne0'})),
                   ('empty', prove.answer('x^2=-1', {'none': True})),
                   ('negative root', prove.answer('x=0', {'given': 'x>0'}, {'x': '0'})),
                   ('sine', prove.step(r'\sin(x)^2', r'\sin(x^2)', {})),
                   ('cancel', prove.step('(x^2-2)/(x^2-2)', '1', {})),
                   ('cancel, given', prove.step('(x^2-2)/(x^2-2)', '1', {'given': r'x^2\ne2'})),
                   ('wrong rule', prove.step('a(6)', '18', {'problem': r'For $x<7$, $a(x)=x+9$. For $x\ge 7$, $a(x)=3x$.', 'functions': {'a(x)': '3x'}}))]
        errors = prove.check(claims)
        self.assertEqual(set(errors), {'0', '1', '2', '3', '5', '6', 'imaginary', 'out of domain', 'missing answer', 'negative root', 'sine', 'cancel', 'wrong rule'})


if __name__ == '__main__':
    unittest.main()
