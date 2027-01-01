"""The mistake log under the Missing piece page: damaged lines, and the way back after a rebuild (REQ-440, REQ-441)."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "home"))
import subjects  # noqa: E402
import trace_slips  # noqa: E402

CUT = b'{"id": 7, "time": "2026-12-30T10:00:00+01:00", "problem": "x \xe2\x88'   # stopped in the middle of a letter
DAMAGED = [CUT, b"\0\0\0\0", b"[1, 2]", b"null", b'  {"id": "3"}\t\r', b'{"id": 4, "problem": "\xff"}', b'{"id": 5, "type": "sign", "problem": "p", "where": "w", "fixed": null, "time": "soon"}']


class MissingLog(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.file = self.data / "mistakes.jsonl"
        self.env = {**os.environ, "MATHLEET_DATA": folder.name}
        self.env.pop("MATHLEET_LOG", None)
        self.addCleanup(setattr, subjects, "DATA", subjects.DATA)
        subjects.DATA = self.data

    def log(self, *args, code=0):
        r = subprocess.run([sys.executable, "log/mistakes.py", *args], cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r

    def add(self, problem):
        return self.log("add", "--topic", "limits", "--type", "algebra", "--problem", problem, "--where", "line 2", "--detail", "d").stdout.strip()

    def entry(self, n, topic="limits", block="factoring", **more):
        return {"id": n, "time": datetime.fromtimestamp(time.time() - 864e2 * (9 - n)).astimezone().isoformat(), "topic": topic, "type": "algebra", "problem": f"P{n}", "where": "line 2", "detail": "d", "mode": "check", "sure": None, "fixed": None, "block": block, **more}

    def test_damaged_line_is_kept(self):
        """Every command that saves leaves damaged lines as they are, where they are."""
        first, second = (json.dumps(self.entry(n)).encode() for n in (1, 2))
        self.file.write_bytes(b"\n".join([first, *DAMAGED[1:], second, CUT]))   # and the last line has no end
        def damaged():
            lines = self.file.read_bytes().split(b"\n")
            self.assertEqual(lines[1:len(DAMAGED)], DAMAGED[1:])
            self.assertEqual(lines.count(CUT), 1)
            self.assertEqual(lines[-1], b"")
            return [json.loads(x) for x in lines if x and x not in DAMAGED]
        self.assertEqual(self.add("new"), "logged 8", "7 belongs to the line that was cut off")
        self.assertEqual([e["id"] for e in damaged()], [1, 2, 8])
        self.log("fixed", "1")
        self.log("block", "2", "none")
        self.log("quiz", "8", json.dumps({"kind": "choose", "ask": "a", "problem": "p", "choices": ["1", "2", "3"], "right": 1, "why": "w"}))
        one, two, new = damaged()
        self.assertTrue(one["fixed"])
        self.assertIsNone(two["block"])
        self.assertEqual(new["quiz"]["right"], 1)
        before = self.file.read_bytes()
        self.log("remove", "7", code=1)
        self.assertEqual(self.file.read_bytes(), before)
        self.log("remove", "2")
        self.assertEqual([e["id"] for e in damaged()], [1, 8])

    def test_damaged_line_is_named(self):
        self.file.write_bytes(json.dumps(self.entry(1)).encode() + b"\n" + CUT)
        for command in (["list"], ["list", "--days", "30"], ["open"], ["summary", "--days", "30"]):
            r = self.log(*command)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("1 saved line in mistakes.jsonl can't be read", r.stderr)
        self.file.write_text(json.dumps(self.entry(1)) + "\n")
        self.assertEqual(self.log("list").stderr, "")

    def test_readers_skip_damaged_lines(self):
        """The subject page and the patterns go on with the lines that can be read."""
        self.assertEqual(subjects.logged(), [])
        good = [self.entry(1), self.entry(2, "partial fractions")]
        odd = {**self.entry(3), "block": ["factoring"]}
        self.file.write_bytes(b"\n".join([*DAMAGED, *(json.dumps(e).encode() for e in (*good, odd)), CUT]))
        self.assertEqual(subjects.logged(), good)
        self.assertEqual(trace_slips.log(), good)
        self.assertEqual([p["id"] for p in trace_slips.patterns()], ["factoring"])
        self.assertEqual(len(subjects.evidence(subjects.topics())["limits"]["slips"]), 1)

    def test_rebuild_back(self):
        """A rebuild leads back to the slip it is told, and to none that is already corrected."""
        # Different blocks: no pattern, so only `back` knows the way.
        self.file.write_text("".join(json.dumps(e) + "\n" for e in (self.entry(1), self.entry(2, block="exponents"), self.entry(3, fixed="2026-12-30T10:00:00+01:00"))))
        asked = []
        def ask(text):
            asked.append(text)
            return True
        plain = "Rebuild one block: Expanding and factoring (Algebra)"
        for back, text in ((2, plain + ". Then back to your problem (mistake 2)"), (3, plain), (99, plain)):
            self.assertTrue(trace_slips.rebuild({"block": "factoring"}, ask, now=1000 + back, back=back))
            self.assertEqual(asked[-1], text)
            self.assertEqual(json.loads((self.data / "repairs.json").read_text()), {"factoring": 1000 + back})
        self.assertFalse(trace_slips.rebuild({"block": "nowhere"}, ask, back=2))
        self.assertEqual(len(asked), 3)


if __name__ == "__main__":
    unittest.main()
