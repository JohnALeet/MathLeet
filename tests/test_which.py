"""Photo handoff and speech order, without a camera or audio device."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


class Which(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.env = {**os.environ, 'MATHLEET_DATA': tmp.name, 'MATHLEET_LOG': str(self.data / 'mistakes'), 'PATH': tmp.name + os.pathsep + os.environ['PATH']}
        spy = self.data / 'say'
        spy.write_text(f"#!{sys.executable}\n" + """import os, signal, sys, time
from pathlib import Path
if '?' in sys.argv:
    print('Ava (Premium) en_US'); sys.exit()
if '-o' in sys.argv:
    data = Path(os.environ['MATHLEET_DATA'])
    if (data / 'hold-build').exists():
        (data / 'building').touch()
        for _ in range(500):
            if not (data / 'hold-build').exists(): break
            time.sleep(.01)
    Path(sys.argv[sys.argv.index('-o') + 1]).touch(); sys.exit()
os.chdir(os.environ['MATHLEET_DATA'])
text = sys.stdin.read()
with open('speech', 'a') as f: print('start', text, file=f)
def stopped(*_):
    with open('speech', 'a') as f: print('end', text, file=f)
    sys.exit()
signal.signal(signal.SIGTERM, stopped)
for _ in range(500):
    if not text.startswith('[[pbas -2]] Checking') or not Path('hold').exists(): break
    time.sleep(.01)
with open('speech', 'a') as f: print('end', text, file=f)
""")
        spy.chmod(0o700)

    def tap(self, *args, rows=None, ok=True):
        r = subprocess.run([sys.executable, 'app/tap.py', *args], cwd=Path(__file__).resolve().parents[1],
                           env=self.env, input=rows, text=True, capture_output=True, timeout=7)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return r.stdout + r.stderr

    def got(self, aim="", n=1):
        (self.data / f'{n}.jpg').touch()
        (self.data / 'pid').write_text('123')
        (self.data / f'{n}.txt').write_text(str(self.data / f'{n}.jpg') + '\nwhole page; double tap: check every step so far (the small pink ring marks the spot)\n' + aim)
        return self.tap('got', self.data, str(n))

    def live(self):
        return json.loads((self.data / 'checking.json').read_text())

    def heard(self, line):
        path = self.data / 'speech'
        for _ in range(100):
            if path.exists() and line in path.read_text().splitlines():
                return
            time.sleep(.01)
        self.fail('missing speech: ' + line)

    def test_ask_which(self):
        for args, question in [((), 'Which problem should I check?'), (('4 a or 4 b?',), '4 a or 4 b?')]:
            with self.subTest(question=question):
                self.assertIn('tap.py which', self.got())
                self.tap('which', *args)
                shot = self.live()
                self.assertEqual((shot['stage'], shot['html']['show'], shot['lines']), ('done', question, []))
                self.heard('end [[pbas -2]] ' + question)
                self.assertIn('answer', self.tap('next', self.data, '1', ok=False))
                self.assertTrue((self.data / '1.jpg').exists(), "the answer goes with the same photo")
                self.tap('read', rows='"problem\n"step')
                self.tap('judge', '1 holds')
                self.assertEqual((self.live()['shot'], self.live()['times'][4], self.live()['lines'][0]['status']), (shot['shot'], 0, 'holds'))
        self.got()
        self.tap('which', '4 a or 4 b', ok=False)
        self.tap('which')
        self.got(n=2)   # tapping again is an answer too
        self.assertNotIn('awaiting', self.live())

    def test_preview_does_not_block_judgment_or_overlap_result(self):
        self.assertIn('ring', self.got())
        hold = self.data / 'hold'
        hold.touch()
        self.tap('read', '--name', '4 b', rows='"problem\n"step')
        self.heard('start [[pbas -2]] Checking 4 b.')
        self.tap('judge', '1 holds')
        self.tap('done', 'right', '--skill', 'example', '--say', 'Every line holds.')
        hold.unlink()
        self.heard('end [[pbas -2]] Every line holds.')
        self.assertEqual((self.data / 'speech').read_text().splitlines()[1:3],
                         ['end [[pbas -2]] Checking 4 b.', 'start [[pbas -2]] Every line holds.'])

    def test_wrong(self):
        self.got()  # an older camera note
        self.tap('read', rows='"old\n"step')
        self.tap('judge', '1 holds')
        self.tap('done', 'old', '--skill', 'example', '--say', 'Every line holds.')
        log = self.data / 'paper-checks.jsonl'
        before = log.read_bytes()
        self.got()
        self.tap('read', rows='"other\n"step')
        self.tap('judge', '1 recheck')
        hold = self.data / 'hold-build'
        hold.touch()
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(self.tap, 'done', 'wrong', '--skill', 'example', '--say', 'Look again.', ok=False)
            try:
                for _ in range(200):
                    if (self.data / 'building').exists(): break
                    time.sleep(.01)
                self.assertTrue((self.data / 'building').exists())
                self.tap('wrong')
            finally:
                hold.unlink()
            result.result()
        self.heard('end [[pbas -2]] Could you double-tap the problem you want me to check?')
        self.assertEqual((self.live()['stage'], self.live()['lines']), ('done', []))
        self.tap('read', rows='x\nx', ok=False)
        self.tap('done', 'wrong', '--skill', 'example', '--say', 'Look again.', ok=False)
        self.assertEqual(log.read_bytes(), before)
        self.assertFalse((self.data / 'mistakes').exists())
        self.assertFalse((self.data / 'lessons/wrong.json').exists())
        out = self.got(n=2)
        self.assertIn('1 holds: step', out)
        self.assertNotIn('other', out)

    def test_unreadable_not_announced(self):
        self.got()
        self.tap('read', '--name', '4 b', rows=r'\boxed{?}' + '\nx')
        self.assertFalse((self.data / 'speech').exists())
