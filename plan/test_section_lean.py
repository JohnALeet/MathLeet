"""The reading extra uses Facet's checker and never becomes a scored item."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import make_plan


class SectionLean(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1] / 'algebra/sections/algebra-0-3.json'
        self.lesson = json.loads(source.read_text())
        self.part = {'lines': [{'code': 'example : 1 = 1 := rfl', 'paper': '$1=1$', 'means': 'One equals itself.'}],
                     'blank': {'line': 1, 'word': 'rfl', 'hint': 'Both sides match.'}}
        self.lesson['lean'] = self.part

    def test_render(self):
        with patch('make_facet.lean.check', return_value=('off', 'Timed out')) as check:
            make_plan.check(self.lesson)
            check.assert_called_once_with('example : 1 = 1 := rfl')
        self.assertEqual(self.part['checked'], 'off')
        self.assertIn('<input ', self.part['lines'][0]['ask'])
        self.assertIn('data-lean="rfl"', self.part['lines'][0]['html'])
        scored = [q['id'] for q in make_plan.xp.plan_items(self.lesson)]
        del self.lesson['lean']
        self.assertEqual(scored, [q['id'] for q in make_plan.xp.plan_items(self.lesson)])

    def test_error(self):
        with patch('make_facet.lean.check', return_value=('error', 'Rejected')), self.assertRaisesRegex(SystemExit, 'Rejected'):
            make_plan.check(self.lesson)

    def test_bad_readings(self):
        for change in ({'lines': self.part['lines'] * 7}, {'blank': {'word': 'rfl', 'line': 2, 'hint': 'Look again.'}},
                       {'expect': 'error'}, {'lines': [dict(self.part['lines'][0], paper='1=1')]},
                       {'blank': {'word': 'amp', 'line': 1, 'hint': 'Part of example.'}}):
            with self.subTest(change=change), self.assertRaises(SystemExit):
                self.lesson['lean'] = {**self.part, **change}
                make_plan.check(self.lesson)

    def test_no_holes_or_extra_commands(self):
        for code in ('example : 1 = 2 := sorry', 'axiom bogus : 1 = 2', '#eval 1 + 2'):
            self.part['lines'][0]['code'] = code
            self.part['blank']['word'] = code.split()[0]
            with self.subTest(code=code), self.assertRaisesRegex(SystemExit, 'holes or extra commands'):
                make_plan.section.check_reading(self.part)


if __name__ == '__main__':
    unittest.main()
