"""The live check when things overlap or go wrong: late verdicts, a slow page, numbers that disagree, damaged requests, a watcher that stops."""
import contextlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "plan")]
import quick  # noqa: E402

CLAUDE = """#!%s
import json, pathlib, sys, time
here = pathlib.Path(%r)
for line in sys.stdin:
    asked = json.loads(line)["message"]["content"][-1]["text"]
    if asked == "Answer only: END":
        time.sleep(%d)
        answer = "END"
    else:
        with open(here / "asked", "a") as f: f.write(json.dumps(asked) + "\\n")
        answer, *rest = json.loads((here / "answers").read_text())
        (here / "answers").write_text(json.dumps(rest))
    if answer.startswith("SLOW"):
        time.sleep(20)
    for i in range(0, len(answer), 7):   # pieces that stop in the middle of a word
        print(json.dumps({"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": answer[i:i + 7]}}}), flush=True)
    print(json.dumps({"type": "result", "is_error": False}), flush=True)
"""


class FixLive(unittest.TestCase):
    PLAIN = "PROBLEM 4x+3=19\nLINE 4x=16\nLINE x=4\nVERDICT 1-2 holds\nSAY Both lines hold.\nSKILL linear equations\nEND"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name).resolve()
        self.env = {**os.environ, "MATHLEET_DATA": str(self.data), "MATHLEET_LOG": str(self.data / "m.jsonl")}
        (self.data / "voice").write_text("off")

    def desk(self, *answers, slow_start=0):
        """Starts the watcher beside a camera that does nothing, with a stand-in for Claude that gives these answers."""
        self.folder, stub = self.data / "desk", self.data / "stub"
        (self.folder / "ahead").mkdir(parents=True)
        stub.mkdir()
        (stub / "answers").write_text(json.dumps(answers))
        (stub / "asked").touch()
        (stub / "claude").write_text(CLAUDE % (sys.executable, str(stub), slow_start))
        (stub / "claude").chmod(0o755)
        self.env["PATH"] = f"{stub}:{os.environ['PATH']}"
        self.asked = lambda: (stub / "asked").read_text().splitlines()
        self.camera = subprocess.Popen(["sleep", "100"])
        (self.folder / "pid").write_text(str(self.camera.pid))
        self.watcher = subprocess.Popen([sys.executable, "app/quick.py", "watch", self.folder], cwd=ROOT, env=self.env)
        for p in (self.camera, self.watcher):
            self.addCleanup(p.wait)
            self.addCleanup(p.kill)

    def check(self, n):
        for kind in ("", ".close"):
            (self.folder / f"{n}{kind}.jpg").write_bytes(b"x")
        (self.folder / f"{n}.txt").write_text(f"{self.folder}/{n}.jpg\nsent: whole page; double tap: check every step so far\nclose-up: {self.folder}/{n}.close.jpg\ntapped at: {time.time()}")
        return self.run_("app/quick.py", "report", self.folder, n)

    def live(self):
        return json.loads((self.data / "checking.json").read_text(encoding="utf-8"))

    def run_(self, *args):
        r = subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def tap(self, *args, given=None, code=0):
        r = subprocess.run([sys.executable, "app/tap.py", *map(str, args)], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def note(self, n, folder=None):
        folder = folder or self.data / "desk"
        folder.mkdir(exist_ok=True)
        (folder / f"{n}.txt").write_text(f"{folder}/{n}.jpg\nsent: whole page; double tap: check every step so far")
        return folder

    def until(self, true, most=10):
        late = time.time() + most
        while not true():
            self.assertLess(time.time(), late, "nothing came of it")
            time.sleep(0.02)

    def two(self):
        """The coach reads gesture 1, and the watcher takes gesture 2 meanwhile."""
        self.note(1), self.note(2)
        self.assertIn("--gesture desk/1", self.tap("got", self.data / "desk", 1))
        self.tap("read", given="2+2\n4")
        self.tap("got", self.data / "desk", 2, "--watcher")

    def test_late_verdict(self):
        """What belongs to one gesture never lands on a newer one, with or without its name."""
        late = (("judge", "1 holds", "--say", "It holds."), ("done", "sum", "--skill", "sums", "--say", "It holds."), ("read",), ("nothing", "Same."), ("wrong",), ("which", "A or B?"), ("ask", "Is it a plus?"))
        self.two()
        for stage in ("reading", "checking"):
            if stage == "checking":
                self.tap("read", "--gesture", "desk/2", given="3+3\n7")
            before = self.live()
            for command in late:
                for name in ((), ("--gesture", "desk/1"), ("--gesture", self.data / "desk/1")):
                    with self.subTest(stage=stage, command=command[0], name=name):
                        out = self.tap(*command, *name, given="2+2\n4", code=1)
                        self.assertIn("desk/2", out)
                        self.assertIn("nothing was changed", out)
                        self.assertEqual(self.live(), before)
        self.assertFalse((self.data / "solved.json").exists())
        self.tap("judge", "1 recheck", "--say", "Look at line one.", "--gesture", "desk/2")
        self.assertEqual(self.live()["status"], "recheck")

    def test_answer_to_the_watchers_question(self):
        """The coach goes on with a gesture that the watcher handed over in the middle, by naming it."""
        self.note(1)
        self.tap("got", self.data / "desk", 1, "--watcher")
        self.tap("which", "A or B?", "--gesture", "desk/1")
        self.tap("read", "--gesture", self.data / "desk/1", given="2+2\n4")
        self.tap("judge", "1 holds", "--gesture", "desk/1")
        self.assertEqual(self.live()["lines"][0]["status"], "holds")

    def test_older_page(self):
        """The page of an older check is ready last: the correction stays, on the page and in the review."""
        for newer_page in ("sum", "other"):
            with self.subTest(newer_page):
                for name in ("review.json", "paper-checks.jsonl", "building", "go"):
                    (self.data / name).unlink(missing_ok=True)
                self.note(1), self.note(2)
                source = (ROOT / "app/tap.py").read_text(encoding="utf-8").replace("Path(__file__)", f"Path({str(ROOT / 'app/tap.py')!r})")
                place = "        built = subprocess.run("
                self.assertEqual(source.count(place), 1)
                slow = self.data / "slow.py"
                slow.write_text(source.replace(place, f"        (DATA / 'building').touch()\n        while not (DATA / 'go').exists(): time.sleep(.02)\n{place}"), encoding="utf-8")
                self.tap("got", self.data / "desk", 1)
                self.tap("read", given="2+2\n5")
                self.tap("judge", "1 recheck", "--say", "Look at line one.")
                old = subprocess.Popen([sys.executable, slow, "done", "sum", "--skill", "sums"], cwd=ROOT, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                self.addCleanup(old.kill)
                self.until((self.data / "building").exists)
                self.tap("got", self.data / "desk", 2)
                self.tap("read", given="2+2\n4")
                self.tap("judge", "1 holds", "--say", "It holds.")
                self.tap("done", newer_page, "--skill", "sums")
                (self.data / "go").touch()
                out, _ = old.communicate(timeout=30)
                self.assertEqual(old.returncode, 0, out)
                page = json.loads((self.data / f"lessons/{newer_page}.json").read_text())
                self.assertEqual(page["work"]["items"][0]["status"], "holds")
                self.assertIn("It holds.", (self.data / f"lessons/{newer_page}.html").read_text(encoding="utf-8"))
                self.assertEqual([r for r in json.loads((self.data / "review.json").read_text()).values() if not r["held"]], [])
                self.assertEqual(self.live()["status"], "holds")
                rows = [json.loads(x) for x in (self.data / "paper-checks.jsonl").read_text().splitlines()]
                self.assertEqual([r["ok"] for r in sorted(rows, key=lambda r: r["at"])], [False, True], "both count, in the order of the taps")

    def test_cut_off_line(self):
        """A check is never glued to a last line that was cut off, also in the middle of a letter."""
        file, whole = self.data / "paper-checks.jsonl", b'{"at": 1, "skill": "sums", "what": "a", "ok": true, "first": true, "check": 1}\n'
        cut = whole[:-1] + b'\n{"at": 2, "skill": "r\xc3'
        for n, before in enumerate((cut, whole, b""), 1):
            file.write_bytes(before)
            self.note(n)
            self.tap("got", self.data / "desk", n)
            self.tap("read", given="2+2\n4")
            self.tap("judge", "1 holds", "--say", "It holds.")
            self.tap("done", "sum", "--skill", "sums")
            self.assertTrue(file.read_bytes().startswith(before), "what was there stays")
            *old, new, end = file.read_bytes().split(b"\n")
            self.assertEqual((old, end), (before.split(b"\n")[:len(old)], b""))
            self.assertEqual(json.loads(new)["what"], "2+2")

    def test_numbers_still_disagree(self):
        """After the second look too: nothing is announced, and the coach gets the photo."""
        wrong = "PROBLEM 2+2\nLINE 5\nVERDICT 1 holds\nSAY It holds.\nSKILL sums\nEND"
        self.desk(wrong, wrong, self.PLAIN)
        out = self.check(1)
        self.assertTrue(out.startswith("yours"), out)
        self.assertIn("the first is 4 and the next is 5", out)
        live = self.live()
        self.assertEqual((live["stage"], live.get("show"), [x["status"] for x in live["lines"]]), ("checking", None, [None]))
        self.assertTrue((self.folder / "1.jpg").exists())
        self.assertFalse((self.data / "solved.json").exists())
        self.assertTrue(self.check(2).startswith("checked"))

    def test_kept_inequality(self):
        """A line kept from reading ahead is compared as it was written."""
        answer = "PROBLEM x+2>5\nKEEP 1\nVERDICT 1 holds\nSAY It holds.\nSKILL inequalities\nEND"
        self.desk(answer, "PROBLEM x+2>5\nLINE x<3\nVERDICT 1 recheck\nSAY Look at line one.\nSKILL inequalities\nEND")
        (self.folder / "ahead/1.jpg").write_bytes(b"x")
        self.tap("ahead", self.folder, 1, given="x+2>5\nx<3")
        self.assertIn("looked twice: true", self.check(1))
        self.assertEqual(self.live()["status"], "recheck")

    def test_every_equality(self):
        self.assertTrue(quick.numbers(["2+2", "=3+2=4"])[1])
        self.assertTrue(quick.numbers(["2+2", "=4=5"])[1])
        self.assertEqual(quick.numbers(["2+2", "=1+3=4", "=2\\cdot 2"]), {1: None, 2: None})
        self.assertTrue(quick.numbers(["2+2", "=4", "=5=4"])[2])
        self.assertTrue(quick.numbers(["(x+1)^2", "=x^2+2x+2=x^2+2x+1"])[1])
        self.assertTrue(quick.numbers(["2+2", "=k=5"])[1], "the ends differ, whatever the middle is")
        self.assertEqual(quick.numbers(["2+2", "=k=4"]), {}, "a new letter in the middle can't be compared")
        self.assertEqual(quick.numbers(["(x+1)(x-1)", "=x^2-x+x-1=x^2-1"]), {1: None})

    def test_nothing_new(self):
        """The photos go, the last check stays for the next comparison, and the next check starts clean."""
        self.desk(self.PLAIN, "NOTHING Line two reads the same as before.\n", self.PLAIN, "NOTHING Same.\nI think", self.PLAIN)
        self.check(1)
        page = self.live()["page"]
        for n in (2, 4):
            out = self.check(n)
            self.assertTrue(out.startswith("nothing"), out)
            self.assertFalse(list(self.folder.glob("*.jpg")), "read, so removed")
            self.assertEqual(self.live()["before"]["problem"], "$4x+3=19$")
            self.assertTrue(self.live()["before"]["page"])
            out = self.check(n + 1)
            self.assertTrue(out.startswith("checked"), out)
        self.assertIn(Path(page).stem, out, "still the same page")
        self.assertFalse(list(self.folder.glob("*.jpg")))

    def test_damaged_request(self):
        """One row that can't be read stops nothing, and it is still there after every change."""
        file, bad = self.data / "study-requests.json", [{}, None, 3, {"id": "x", "topic": "Limits", "status": "waiting", "at": 1}, {"id": 5, "topic": ["a"], "status": "waiting", "at": 1}, {"id": 6, "topic": "Sums", "status": "working", "at": 1}]
        good = [{"id": 1, "topic": "Fractions", "at": 1, "status": "waiting"}, {"id": 2, "topic": "I'm stuck", "at": 1, "status": "waiting", "checkAt": 1}]
        file.write_text(json.dumps([bad[0], good[0], *bad[1:], good[1]]))
        self.note(1)
        self.tap("got", self.data / "desk", 1)
        self.tap("read", given="2+2\n4")
        def kept():
            rows = json.loads(file.read_text())
            self.assertEqual([rows[0], *rows[2:7]], bad)
            return [r for r in rows if r not in bad]
        self.assertEqual([r["status"] for r in kept()], ["waiting", "over"])
        shown = "import sys; sys.path.insert(0, 'plan'); import ask; ask.add('Ratios'); ask.live_help(1); print([r['topic'] for r in ask.status()['requests']])"
        self.assertEqual(self.run_("-c", shown).strip(), "['Ratios', 'Fractions']")
        self.assertIn("Fractions", self.run_("plan/ask.py", "wait"))
        self.run_("plan/ask.py", "done", "1")
        self.assertEqual([r["status"] for r in kept()], ["done", "over", "waiting"])
        self.assertEqual(len({r["id"] for r in kept()} | {5, 6}), 5, "a new number, not one that a damaged row has")

    def test_wrong_problem_stays_closed(self):
        """Stopped while the watcher was reading: nobody takes that gesture up again, also not after the next one."""
        self.desk("PROBLEM 4x+3=19\nLINE x=4\nVERDICT 1 holds\nSLOW", self.PLAIN)
        # The stand-in plays an answer at once, so the stop comes from inside: the first command after read.
        with patch.object(quick, "DATA", self.data), patch.dict(os.environ, self.env):
            self.camera.kill(), self.camera.wait(), self.watcher.wait(10)
            (self.folder / "pid").write_text(str(os.getpid()))
            self.note(1, self.folder)
            real, test = quick.tap, self
            def tap(*args, given=None):
                out = real(*args, given=given)
                if args[0] == "read":
                    test.tap("wrong", "--gesture", "desk/1")
                    (test.folder / "pid").write_text("gone")
                return out
            class Talks:
                turns, p = 0, None
                def __init__(self): self.p = type("P", (), {"poll": lambda p: None})()
                def ready(self, *a): return self
                def send(self, *a): pass
                def fit(self): return True
                def close(self, *a): pass
                def end(self): pass
                def rows(self, *a): return iter([r.split(" ", 1) for r in FixLive.PLAIN.split("\n")[:-1]])
            with patch.object(quick, "tap", tap), patch.object(quick, "Waiting", Talks):
                quick.watch(self.folder)
        out = (self.folder / "checks/1.txt").read_text()
        self.assertTrue(out.startswith("stopped: gesture 1"), out)
        self.assertIn("wrong problem", self.tap("got", self.folder, 1, code=1))
        self.assertTrue(self.live()["cancelled"])
        self.note(2, self.folder)
        self.tap("got", self.folder, 2)
        self.assertIn("wrong problem", self.tap("got", self.folder, 1, code=1))
        self.assertEqual(self.live()["number"], 2)

    def report(self, folder, n):
        """Its words and its exit code, if 21 seconds have already gone by."""
        clock, said = iter([0]), io.StringIO()
        with patch.object(quick.time, "monotonic", lambda: next(clock, 21)), contextlib.redirect_stdout(said):
            try:
                quick.report(folder, n)
            except SystemExit as end:
                return said.getvalue(), end.code
        return said.getvalue(), 0

    def test_report_after_the_camera(self):
        folder = self.note(4)
        (folder / "checks").mkdir()
        (folder / "pid").write_text("gone")
        (folder / "checks/pid").write_text(str(os.getpid()))
        self.assertEqual(self.report(folder, 5)[1], 6, "no such gesture, and none can come")
        write = threading.Timer(0.5, quick.write, (folder, 4, "yours", {"why": "a graph"}))
        write.start()
        self.assertIn("a graph", self.report(folder, 4)[0])
        (folder / "checks/4.txt").unlink()
        (folder / "checks/pid").unlink()
        self.assertEqual(self.report(folder, 4)[1], 7, "a watcher that is started again still takes it")

    def test_stopped_watcher(self):
        """SIGTERM in the middle of an answer: its Claudes end with it, and its pid file goes."""
        self.desk("SLOW20 " + self.PLAIN)
        mine = lambda: [int(p) for p in subprocess.run(["pgrep", "-f", str(self.data / "stub/claude")], capture_output=True, text=True).stdout.split()]
        self.addCleanup(lambda: [os.kill(p, signal.SIGKILL) for p in mine()])
        self.until(lambda: len(mine()) == 2)
        self.note(1, self.folder)
        self.until(self.asked)
        self.watcher.terminate()
        self.watcher.wait(10)
        self.assertEqual(mine(), [])
        self.assertFalse((self.folder / "checks/pid").exists())

    def test_warming_up_counts(self):
        """A tap that came while the first Claude was still starting isn't kept waiting by reading ahead."""
        self.desk(self.PLAIN, slow_start=3)
        (self.folder / "ahead/1.jpg").write_bytes(b"x")
        (self.folder / "ahead/1.txt").write_text("read ahead")
        time.sleep(1)
        self.assertTrue(self.check(1).startswith("checked"))
        self.assertEqual(len(self.asked()), 1, "no reading ahead was sent")
        self.assertFalse(list((self.folder / "ahead").iterdir()))

    def test_seconds_to_the_result(self):
        clock = [100.0]
        class Talks:
            def ready(self, *a): return self
            def send(self, *a): pass
            def rows(self, *a):
                for row in FixLive.PLAIN.split("\n"):
                    if row.startswith("SKILL"):
                        clock[0] += 12
                    yield (row.split(" ", 1) + [""])[:2]
        (self.data / "checking.json").write_text("{}")
        with patch.object(quick, "tap", lambda *a, given=None: ""), patch.object(quick, "numbers", lambda rows: {}), patch.object(quick, "DATA", self.data), patch.object(quick.time, "time", lambda: clock[0]):
            kind, out = quick.check(Talks(), self.data / "desk", 1)
        self.assertEqual((out["seconds to the result"], out["seconds in all"]), (0, 12))


if __name__ == "__main__":
    unittest.main()
