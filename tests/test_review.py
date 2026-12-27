"""Tap handoff regressions. Run with python3 tests/test_review.py. No camera or sound."""
import json
import os
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TAP = ROOT / "app/tap.py"


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name).resolve()
        self.desk = self.data / "desk"
        self.desk.mkdir()
        (self.desk / "pid").write_text(str(os.getpid()))
        (self.data / "voice").write_text("off")
        self.env = dict(os.environ, MATHLEET_DATA=temp.name, PYTHONDONTWRITEBYTECODE="1")

    def shot(self, n):
        photo = self.desk / f"{n}.jpg"
        photo.touch()  # tap.py records file identity; it doesn't decode the picture
        (self.desk / f"{n}.txt").write_text(f"{photo}\ntaken by: a double tap\n")

    def tap(self, *args, text=None, check=True):
        return subprocess.run([sys.executable, TAP, *args], env=self.env, input=text,
                              capture_output=True, text=True, check=check, timeout=20)

    def test_previous_page_does_not_dismiss_newer_tap(self):
        # Use the actual /now messages from Director --busy and tap.py done.
        server = subprocess.Popen([sys.executable, ROOT / 'app/server.py'], env=self.env)
        self.addCleanup(server.wait, 5)
        self.addCleanup(server.terminate)
        address = self.data / 'server-url'
        for _ in range(100):
            if address.exists() and address.read_text().strip():
                break
            self.assertIsNone(server.poll(), 'server exited before publishing its URL')
            time.sleep(0.05)
        url = address.read_text().strip() + '/now'

        def now(message=None):
            request = urllib.request.Request(url, json.dumps(message).encode() if message else None,
                                             {'X-MathLeet': '1'})
            with urllib.request.urlopen(request, timeout=2) as response:
                return json.load(response)

        self.shot(1)
        now({'busy': 'tap', 'shot': 'desk/1'})
        self.tap('got', self.desk, '1')
        self.tap('read', text='"Double three\n"Six')
        self.tap('judge', '1 holds')
        self.shot(2)
        now({'busy': 'tap', 'shot': 'desk/2'})
        before = now()
        self.tap('done', 'first', '--skill', 'doubling', '--say', 'Three plus three is six.')
        after = now()
        self.assertEqual((after['busy'], after['turn']), ('tap', before['turn']))

    def test_failed_lesson_build_does_not_strand_next_receipt(self):
        self.shot(1)
        self.tap('got', self.desk, '1')
        self.tap('read', text='"Double three\n"Five')
        self.tap('judge', '1 recheck')
        self.shot(2)  # queued while the first page is being made
        result = self.tap('done', 'first', '--skill', 'doubling', '--say', 'Count again.', '--extra',
                          text=json.dumps({'hints': [{'text': 'Add three twice.'}]}), check=False)
        self.assertIn("hint 1 needs text and say", result.stderr)
        self.assertEqual(json.loads((self.data / 'checking.json').read_text())['stage'], 'done')
        # Exercise next's real gates; intercept only the handoff to the Swift waiter.
        with patch.dict(os.environ, self.env), patch.object(sys, 'path', sys.path.copy()), \
             patch.object(sys, 'argv', [str(TAP), 'next', str(self.desk), '1']), \
             patch('os.execv', side_effect=SystemExit(0)) as waiter:
            with self.assertRaises(SystemExit) as stopped:
                runpy.run_path(str(TAP), run_name='__main__')
        self.assertTrue(waiter.called, str(stopped.exception))
        self.assertEqual(waiter.call_args.args[1][1:], ['--next', str(self.desk), '2'])


if __name__ == '__main__':
    unittest.main()
