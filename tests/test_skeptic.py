"""Interrupted and overlapping tap commands. Only synthetic pictures and silent speech."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import unittest

TAP = Path(__file__).resolve().parents[1] / 'app/tap.py'
DONE = ('done', 'one', '--skill', 'doubling', '--say', 'Every line holds.')


class Skeptic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = self.root / 'data'  # initially absent, including lessons and the library
        self.desk = self.root / 'desk'
        self.desk.mkdir()
        self.env = dict(os.environ, MATHLEET_DATA=str(self.data), MATHLEET_LOG=str(self.root / 'mistakes'),
                        PATH=str(self.root) + os.pathsep + os.environ['PATH'], PYTHONDONTWRITEBYTECODE='1')
        say = self.root / 'say'
        say.write_text('#!' + sys.executable + '\n' + '''import os, sys
from pathlib import Path
if '?' in sys.argv: print('Ava (Premium) en_US')
elif '-o' in sys.argv: Path(sys.argv[sys.argv.index('-o') + 1]).touch()
else:
    with (Path(os.environ['MATHLEET_DATA']) / 'speech').open('a') as f: print(sys.stdin.read(), file=f)
''')
        say.chmod(0o700)
        self.shot(self.desk)
        self.tap('got', self.desk, '1')

    def shot(self, desk, n=1):
        if not (desk / 'pid').exists():
            (desk / 'pid').write_text(str(os.getpid()))
        for name in (f'{n}.jpg', f'{n}.close.jpg'):
            (desk / name).touch()
        (desk / f'{n}.txt').write_text(f'{desk}/{n}.jpg\nclose-up: {desk}/{n}.close.jpg\n')

    def cmd(self, *args, hook=''):
        if hook:  # instrument this process only, then run the actual CLI
            hook = 'import os, runpy, signal, sys\nsys.argv.pop(0)\n' + hook + '\nrunpy.run_path(sys.argv[0], run_name="__main__")'
            return [sys.executable, '-c', hook, TAP, *args]
        return [sys.executable, TAP, *args]

    def tap(self, *args, rows=None, hook='', check=True):
        return subprocess.run(self.cmd(*args, hook=hook), input=rows, text=True, env=self.env,
                              capture_output=True, check=check, timeout=15)

    def ready(self, process, stage):
        self.assertTrue(select.select([process.stdout], [], [], 10)[0], 'did not reach ' + stage)
        self.assertEqual(process.stdout.readline().strip(), stage)

    def check_count(self):
        log = self.data / 'paper-checks.jsonl'
        return len(log.read_text().splitlines()) if log.exists() else 0

    def judged(self):
        self.tap('read', rows='"Double three\n"Six')
        self.tap('judge', '1 holds')

    def test_cancel_after_interrupted_commit(self):
        self.judged()
        # Kill after page/progress writes, just before finished saves the live receipt.
        result = self.tap(*DONE, check=False, hook='''def stop(frame, event, arg):
    if event == 'call' and frame.f_code.co_name == 'finished' and frame.f_code.co_filename == sys.argv[0]:
        os.kill(os.getpid(), signal.SIGKILL)
sys.setprofile(stop)''')
        self.assertEqual(result.returncode, -signal.SIGKILL, result.stderr)
        wrong = self.tap('wrong', check=False)
        if wrong.returncode == 0:  # refusing cancellation of a committed check is also consistent
            xp = subprocess.check_output([sys.executable, TAP.parents[1] / 'home/xp.py'], env=self.env, timeout=5)
            self.assertEqual((json.loads(xp)['total'], self.check_count()), (0, 0))

    def test_two_terminals_finish_one_tap(self):
        self.judged()
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.tap(*DONE, check=False), range(2)))
        self.assertTrue(any(r.returncode == 0 for r in results), [r.stderr for r in results])
        heard = (self.data / 'speech').read_text().splitlines()
        self.assertEqual((self.check_count(), heard.count('[[pbas -2]] Every line holds.')), (1, 1))

    def test_new_tap_during_build_keeps_announced_check(self):
        self.judged()
        # Stop at builder launch after the result has been delivered. Stdin is the gate.
        hook = """import subprocess
run = subprocess.run
def gate(args, **kw):
    if any(str(x).endswith('/make_facet.py') for x in args):
        print('building', flush=True)
        sys.stdin.readline()
    return run(args, **kw)
subprocess.run = gate"""
        with subprocess.Popen(self.cmd(*DONE, hook=hook), env=self.env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as done:
            try:
                self.ready(done, 'building')
                self.shot(self.desk, 2)
                self.tap('got', self.desk, '2')
            finally:
                done.communicate('continue', timeout=15)
        self.assertIn('Every line holds.', (self.data / 'speech').read_text())
        self.assertEqual(self.check_count(), 1)

    def test_question_keeps_both_photos(self):
        self.tap('read', rows=r'\boxed{?}+3' + '\n6')
        self.tap('ask', 'Which digit?')
        self.tap('next', self.desk, '1', check=False, hook='os.execv = lambda *_: sys.exit(0)')
        self.assertEqual(sorted(p.name for p in self.desk.glob('*.jpg')), ['1.close.jpg', '1.jpg'])

    def test_wrong_while_other_terminal_is_typing(self):
        reader = self.cmd('read', hook='''class Input:
    def read(self):
        print('typing', flush=True)
        return sys.__stdin__.read()
sys.stdin = Input()''')
        with subprocess.Popen(reader, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL) as p:
            try:
                self.ready(p, 'typing')
                try:
                    subprocess.run(self.cmd('wrong'), env=self.env, capture_output=True, check=True, timeout=2)
                except subprocess.TimeoutExpired:
                    raise self.failureException('wrong still blocked after 2 seconds with read waiting for EOF') from None
            finally:
                p.stdin.close()

    def test_new_camera_answers_which(self):
        self.tap('which', 'Four or five?')
        other = self.root / 'new-camera'
        other.mkdir()
        self.shot(other)  # a restarted camera numbers its first gesture 1 again
        result = self.tap('got', other, '1', check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.data / 'checking.json').read_text())['shot'], 'new-camera/1')


if __name__ == '__main__':
    unittest.main()
