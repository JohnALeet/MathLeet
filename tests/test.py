"""Run with `make test`. Uses temporary folders, never your data, camera or microphone."""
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
import unittest
from concurrent.futures import ThreadPoolExecutor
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


class Log(Case):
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
    def test_memory(self):
        S = str(self.data / "study.py")   # a copy on its own, so it passes in a helper's folder too
        self.data.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "home/study.py", S)
        self.assertIn("fresh start", self.run_(S, "brief"))
        self.run_(S, "working-on", "--topic", "Logic", "--problem", "p", "--status", "row 2")
        self.run_(S, "remember", "likes pictures")
        self.assertIn("row 2", self.run_(S, "brief"))
        self.assertIn("likes pictures", self.run_(S, "brief"))
        self.run_(S, "left-off", "--topic", "Logic", "--problem", "p", "--warmup", "w")
        self.assertNotIn("Unfinished", self.run_(S, "brief"))
        self.run_(S, "forget", "1")
        self.run_(S, "forget", "1", ok=False)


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
                self.assertEqual(sorted(p.name for p in folder.glob("*.txt")), [f"{n}.txt" for n in range(1, count + 1)])
                for n in range(1, count + 1):
                    r = subprocess.run([ROOT / "bin/deskshot", "--next", folder, str(n)], capture_output=True, text=True, env=self.env)
                    self.assertIn("taken by: a double tap", r.stdout)
                    self.assertTrue((folder / f"{n}.jpg").exists())
                r = subprocess.run([ROOT / "bin/deskshot", "--next", folder, str(count + 1)], capture_output=True, text=True, env=self.env)
                self.assertEqual(r.returncode, 6, "the camera has gone")
        self.assertIn("warning:", (runs["cut"][0] / "1.txt").read_text())

    def test_practice(self):
        """Ava's practice session goes through every request in order, 50 times as fast and without a camera."""
        (self.data / "voice").write_text("off\n")
        script = (ROOT / "camera/Practice.swift").read_text(encoding="utf-8")
        steps = re.findall(r'\("(tap|drag|none|palm|two|point|thumb|light)", "([^"]*)", \d+\)', script)
        for part, count in ((1, len(steps)), (8, 11)):
            folder, log = self.data / f"p{part}", self.data / f"p{part}.txt"
            folder.mkdir()
            r = subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--tap-log", log, "--rehearse", ROOT / "tests/page.png", "--practice", self.data / "none.mov",
                                "--part", str(part), folder], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=self.env, timeout=90)
            self.assertEqual(r.returncode, 0, r.stderr)
            asked = [tuple(line.split(" ", 4)[3:]) for line in log.read_text().splitlines() if line.startswith("# prompt")]
            self.assertEqual(asked, steps[-count:])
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
        self.assertLess(self.shape(folder / "1.jpg"), 0.95)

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


class Pages(Case):
    def test_builders(self):
        quiz = {"title": "Q", "items": [{"id": "a", "kind": "find", "problem": "</script>", "lines": ["1", "2"], "wrong": 2, "fix": "f", "why": "w"}]}
        path = self.data / "q.json"
        path.write_text(json.dumps(quiz))
        self.run_("quiz/make_quiz.py", str(path))
        self.assertEqual((self.data / "quizzes/q.html").read_text().count("</script>"), 3)   # the page's own three, and none from the quiz
        quiz["items"][0]["wrong"] = 3
        path.write_text(json.dumps(quiz))
        self.run_("quiz/make_quiz.py", str(path), ok=False)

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
        self.run_("log/mistakes.py", "quiz", "1", json.dumps(question))
        self.assertIn("ready", self.run_("quiz/weekly.py", "--list"))
        name = f"week-{date.today()}-early"
        self.assertIn(name, self.run_("quiz/weekly.py", "--now"))
        self.assertIn("katex", (self.data / f"quizzes/{name}.html").read_text(encoding="utf-8"))
        # An answer that was right but unsure comes back too.
        (self.data / "progress").mkdir(exist_ok=True)
        (self.data / f"progress/quiz-{name}.json").write_text(json.dumps({"answers": [{"id": "mistake-1", "ok": True, "sure": False, "at": time.time() * 1000}]}))
        self.assertEqual(self.run_("quiz/weekly.py", "--list").count("ready"), 2)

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

    def test_facet_check(self):
        # A check page shows the lines as written, keeps the fix closed, and explains every symbol and term it uses.
        page = self.example("check")
        page["lean"] = {"none": "not needed here"}
        page["words"] = {"zorn": "a made-up word"}
        made = self.made(page, "p")
        card = made["work"]["html"]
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


class Progress(Case):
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
        shutil.copy(ROOT / "home/study.py", main / "home")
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
        self.assertIn("Desk camera: read", do(sys.executable, "home/study.py", "brief"))
        do("git", "worktree", "add", "-q", "-b", "study", "../main-study")       # another version of the program is no helper
        self.assertIn("Desk camera: read", do(sys.executable, "home/study.py", "brief", cwd=main.parent / "main-study"))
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
        for bad in ("4 holds", "2-1 holds", "1 fine"):
            tap("judge", bad, code=1)
        self.assertIn("line 3", tap("done", "a-check", "--skill", "integrals", "--say", "x", code=1))
        self.assertEqual(live()["stage"], "checking")
        tap("judge", "3 recheck")
        extra = {"hints": [{"text": "Look at $u$.", "say": "Look at u."}]}
        tap("done", "a-check", "--skill", "integrals", "--say", "Look at line three.", "--extra", given=json.dumps(extra))
        self.assertEqual((live()["stage"], live()["status"], live()["page"]), ("done", "recheck", "data/lessons/a-check.html"))
        self.assertTrue((self.data / "lessons/a-check.html").exists())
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

    def test_unclear_symbol(self):
        """A sign that can't be read is asked about, and its line can't be judged on a guess."""
        desk = self.data / "desk"
        desk.mkdir(parents=True)
        (self.data / "voice").write_text("off")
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
        tap("read", given=rows)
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
        self.assertEqual(state(4, good, -40), "refresh")
        self.assertEqual(state(None, good + [("final2", 1, True)]), "learning")         # never on paper
        self.assertEqual(state(4, good + [("final2", 0, False)]), "learning")           # the latest one was wrong
        self.assertEqual(state(1, [(i, 1, ok) for i, _, ok in good]), "learning")      # all in one day
        self.assertEqual(state(4, [good[0], good[2]]), "learning")                      # never picked a method
        self.assertEqual(state(4, [("step1-1", 5, True), ("final1", 5, True), ("step1-1", 1, True)]), "learning")   # the same problem again
        self.assertEqual(state(None, [("step1-1", 5, False)]), "new")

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
good = [("3x + 7 = 22", r"3x + 7 \x{- 7} = 22 \x{- 7}", [{"x": 5}]), ("5(x - 2)", "5x - 10", []), (r"\frac{x^2 - 1}{x - 1}", "x + 1", []), ("x^2 = 9", r"x = 3 \text{ or } x = -3", [{"x": 3}, {"x": -3}]), ("x^2 = 9", r"x = \pm 3", [{"x": 3}]),
        ("-2x < 6", "x > -3", []), (r"\sqrt{x^2}", "|x|", []), (r"\log_{2}(8x)", r"3 + \log_{2} x", []), (r"\begin{cases} x + y = 3 \\ x - y = 1 \end{cases}", r"x = 2 \text{ and } y = 1", [{"x": 2, "y": 1}]), ("i^2", "-1", []), (r"2\p{x}{x}^{2}", r"2 \cdot x \cdot x", [])]
bad = [("3x + 7 = 22", "3x = 29", [{"x": 5}]), ("3(x + 2)", "3x + 2", []), ("(x + 3)^2", "x^2 + 9", []), ("-2x < 6", "x < -3", []), (r"\sqrt{x^2 + 9}", "x + 3", []), ("x^2 = 5x", "x = 5", [{"x": 0}, {"x": 5}]), (r"\sqrt{x} = x - 2", "x = (x - 2)^2", [{"x": 4}]), (r"\sqrt{x^2}", "x", []), (r"\frac{x + 3}{3}", "x", []), ("7 - (x - 2)", "7 - x - 2", [])]
for a, b, k in good: assert L.same(a, b, k) is None, (a, b, L.same(a, b, k))
for a, b, k in bad: assert L.same(a, b, k), (a, b)
assert L.same(r"\sqrt{x} = x - 2", "x = (x - 2)^2", [{"x": 4}], only=True) is None
assert L.answered("x^2 = 9", [{"x": 3}]) and not L.answered("x^2 = 9", [{"x": 3}, {"x": -3}]) and L.answered("2x = 8", [{"x": 5}])"""
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])

    def test_algebra_sections(self):
        book = json.loads((ROOT / "algebra/book.json").read_text(encoding="utf-8"))["chapters"]
        self.assertEqual([c["n"] for c in book], list(range(21)))
        ours = sorted((ROOT / "algebra/sections").glob("*.json"))
        self.assertTrue(ours)
        with ThreadPoolExecutor(4) as pool:
            built = list(pool.map(lambda p: subprocess.run([sys.executable, "plan/make_plan.py", str(p)], cwd=ROOT, env=self.env, capture_output=True, text=True), ours))
        for source, r in zip(ours, built):
            self.assertEqual(r.returncode, 0, f"{source.name}: {r.stderr}")
            self.assertTrue((self.data / f"plans/{source.stem}.json").is_file())   # so that its questions count
        pages = [(self.data / f"plans/{p.stem}.html").read_text(encoding="utf-8") for p in ours]
        first = ROOT / "algebra/sections/algebra-1-1.json"
        both = [any("\\\\" in s["before"] for e in json.loads(p.read_text(encoding="utf-8")).get("examples", []) for s in e["steps"]) for p in ours]
        self.assertIn(True, both)
        for p, html, system in zip(ours, pages, both):   # two equations stand under each other, not in one line
            self.assertEqual(re.search(r'class=.{0,2}col-align-l', html) is not None, system, p.name)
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
    def test_people(self):
        code = """const vm = require("vm"), fs = require("fs"), [P, draw] = vm.runInNewContext(fs.readFileSync("home/people.js", "utf8") + ";[PEOPLE, portrait]"), names = P.map(p => p.name);
        if (new Set(names).size !== names.length) throw "someone is there twice"; for (const p of P) if (!p.about || !p.ask || !p.answer || /undefined|NaN/.test(draw(p))) throw p.name;"""
        done = subprocess.run(["node", "-e", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[:600])


class Server(Case):
    def test_server(self):
        s = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(s.wait)
        self.addCleanup(s.terminate)
        self.run_("home/study.py", "add", "--course", "c", "--title", "One")
        self.run_("home/study.py", "add", "--course", "c", "--title", "Two")
        (self.data / "current-page.jpg").write_text("private")
        for _ in range(50):
            time.sleep(0.1)
            if (self.data / "server-url").exists():
                break
        url = (self.data / "server-url").read_text()

        def status(path, data=None, **headers):
            request = urllib.request.Request(url + path, data, {k.replace("_", "-"): v for k, v in headers.items()})
            try:
                with urllib.request.urlopen(request, timeout=5) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, b""

        home = status("/")[1].decode()
        self.assertIn("MathLeet", home)
        self.assertEqual(set(re.findall(r'<a [^>]*data-to="(\w+)"', home)), set(re.findall(r'data-view="(\w+)"', home)))   # each tab has its place
        ids = re.findall(r'\bid="([\w-]+)"', home)
        self.assertEqual(set(re.findall(r'\$\("([\w-]+)"\)', home)) - set(ids), set())   # nothing the page uses went missing
        self.assertEqual(len(ids), len(set(ids)))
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
        self.assertEqual(set(json.loads(status("/state")[1])["week"]), {"ready", "collected", "questions", "next"})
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
        self.assertEqual(status("/minds")[0], 404)       # the game is only in the other version
        self.assertNotIn("Great Minds", home)
        self.assertEqual(json.loads(status("/state")[1])["xp"]["level"], 1)
        self.assertEqual([s["title"] for s in json.loads(status("/state")[1])["suggest"]], ["Two"])
        self.assertEqual(status("/study", b'{"topic":"optics"}', X_MathLeet="1")[0], 204)
        self.assertEqual(json.loads(status("/study")[1])["requests"][0]["topic"], "optics")
        self.assertFalse(json.loads(status("/study")[1])["listening"])
        # Algebra Reps: a lesson that comes with the program is built when it is opened, and one that isn't written leads to the menu.
        chapters = json.loads(status("/state")[1])["algebra"]
        self.assertEqual((len(chapters), chapters[1]["sections"][0]["ready"], chapters[20]["sections"][5]["ready"]), (21, True, False))
        self.assertIn(b"Isolation", status("/algebra/1.1")[1])
        self.assertIn(b'id="algebra"', status("/algebra/20.6")[1])
        self.assertEqual(status("/algebra/99.9")[0], 404)
        self.assertEqual(status("/study", b'{"topic":"optics"}')[0], 403)
        for bad in (b'{"topic":""}', b'{"topic":["x"]}', b"[]"):
            self.assertEqual(status("/study", bad, X_MathLeet="1")[0], 400, bad)
        # Settings: only known values, and only devices that are connected.
        found = json.loads(status("/settings")[1])
        self.assertEqual((found["voice"], found["palm"], found["level"], found["camera"]["chosen"], found["mic"]["chosen"]), ("on", "off", "2", None, None))
        for change in (("voice", "off"), ("palm", "on"), ("level", "3")):
            self.assertEqual(status("/settings", json.dumps(dict(zip(("set", "to"), change))).encode(), X_MathLeet="1")[0], 204)
            self.assertEqual((self.data / change[0]).read_text(), change[1] + "\n")
        self.assertEqual(json.loads(status("/state")[1])["level"], "3")
        for name in ("camera", "mic"):
            for d in found[name]["found"][:1]:
                self.assertEqual(status("/settings", json.dumps({"set": name, "to": d["id"]}).encode(), X_MathLeet="1")[0], 204)
                self.assertEqual(json.loads(status("/settings")[1])[name]["chosen"], {"id": d["id"], "name": d["name"]})
            (self.data / name).write_text("gone-id\nOld One\n")
            self.assertTrue(json.loads(status("/settings")[1])[name]["missing"])
            self.assertEqual(status("/settings", json.dumps({"set": name, "to": "auto"}).encode(), X_MathLeet="1")[0], 204)
            self.assertFalse((self.data / name).exists())
        for bad in (b'{"set":"level","to":"5"}', b'{"set":"study.json","to":"on"}', b'{"set":"camera","to":"../x"}', b'{"set":["level"],"to":"1"}', b"[]"):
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
        self.run_("app/tap.py", "judge", "1-2 holds")
        self.run_("app/tap.py", "done", "two-x", "--skill", "linear equations", "--say", "Both lines hold.")
        now = json.loads(status("/now")[1])
        self.assertEqual((now["live"]["stage"], now["live"]["page"], now["page"], now["busy"]), ("done", "data/lessons/two-x.html", "data/lessons/two-x.html", None))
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


class Marks(Case):
    """What is written on the page says what they want: ? for a hint, next for a problem, again to hear it once more."""
    def setUp(self):
        super().setUp()
        self.desk = self.data / "desk"
        self.desk.mkdir(parents=True)
        (self.data / "voice").write_text("off")
        (self.desk / "1.txt").write_text("1.jpg\nsent: double tap")

    def tap(self, *args, given=None, code=0):
        r = subprocess.run([sys.executable, "app/tap.py", *args], input=given, cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def kept(self, name): return json.loads((self.data / name).read_text(encoding="utf-8"))
    def waiting(self): return self.kept("next.json")["waiting"]
    def show(self): return self.kept("checking.json")["show"]
    def said(self): return self.kept("marks.json")["said"]

    def check(self, line, verdict, *marks, hints=(), done=(), code=0, problem="3(x + 2) = 18"):
        out = self.tap("got", str(self.desk), "1") + self.tap("read", *(["--marks", *marks] if marks else []), given=f"{problem}\n{problem}\n{line}")
        self.tap("judge", "1 holds", f"2 {verdict}")
        return out + self.done(hints, *done, code=code)

    def done(self, hints=(), *more, code=0, **extra):
        rows = [h if isinstance(h, dict) else {"text": h, "say": h} for h in hints]
        return self.tap("done", "a", "--skill", "linear equations", "--say", "Result.", "--unfinished", *more, "--extra", given=json.dumps({"hints": rows, **extra}), code=code)

    def lines(self, rows, verdicts, *marks, hints=(), code=0):
        self.tap("got", str(self.desk), "1")
        self.tap("read", *(["--marks", *marks] if marks else []), given="\n".join(["3(x+2)=18", *rows]))
        self.tap("judge", *verdicts)
        return self.done(hints, code=code)

    def test_hints(self):
        two = ("First hint.", "Second hint.")
        self.check("3x + 2 = 18", "recheck", hints=two)
        self.assertNotIn("hint", self.show(), "nobody asked")
        self.check("3x + 2 = 18", "recheck", "2 ?", hints=two)
        self.assertIn("Hint 1: First hint.", self.show())
        self.assertRegex(self.said()["say"], "^Result.*First hint")
        out = self.tap("got", str(self.desk), "1")   # so that nobody has to guess which marks are new
        self.assertIn("? beside 3x+2=18 (1)", out)
        self.assertIn("hints given: 1", out)
        self.assertIn("First hint.", out)
        self.check("3x+2 = 18", "recheck", "2 ?", hints=two)
        self.assertIn("Hint 2: Second hint.", self.show(), "the same line, spaced another way")
        self.assertIn("asks for hint 3", self.check("3x + 2 = 18", "recheck", "2 ?", hints=two, code=1))
        self.assertIn("(2)", self.tap("got", str(self.desk), "1"), "a refused one didn't use up the mark")
        self.check("3x + 2 = 18", "recheck", "2 ?", hints=(*two, "Third hint."))
        self.assertIn("Hint 3: Third hint.", self.show())
        self.check("3x + 5 = 18", "recheck", "2 ?", hints=("New line hint.",))
        self.assertIn("Hint 1: New line hint.", self.show(), "the line changed, so it starts again")
        self.check("3x + 6 = 18", "holds", "2 ?")
        self.assertIn("You asked about line 2. It holds as it is.", self.show())
        self.check("3x + 6 = 18", "holds", "2 ?", hints=("What could you take from both sides?",))
        self.assertIn("Hint 1: What could", self.show(), "stuck on the next step")
        self.check(r"3x \mathbin{\boxed{?}} 6 = 18", "unclear Is that a plus?", "2 ?", hints=two)
        self.assertNotIn("Hint", self.show(), "the question comes first")
        self.assertTrue(self.said()["say"].endswith("then double tap."), "they hear what to do on paper")
        self.assertNotIn("boxed", self.tap("got", str(self.desk), "1").split("marks answered")[1].split("\n")[0], "still owed")
        for bad in ("3 ?", "2", "4 ??"):
            self.tap("read", "--marks", bad, given="x\nx\nx", code=1)

    def test_two_question_marks(self):
        """They hear which line a hint is about, and that the other one is waiting. A new problem ends that."""
        both = [{"line": n, "text": f"On {n}.", "say": f"On {n}."} for n in (1, 2)]
        rows, verdicts = ["3x+2=18", "3x=20"], ["1-2 recheck"]
        self.lines(rows, verdicts, "1 ?", "2 ?", hints=both)
        self.assertIn("On line 1: On 1.", self.said()["say"])
        self.assertTrue(self.said()["say"].endswith("Double tap again for the question mark beside line 2."))
        self.assertNotIn("another one later", self.said()["say"])
        self.assertNotIn("? beside 3x=20", self.tap("got", str(self.desk), "1"), "still owed")
        self.lines(rows, verdicts, "2 ?", hints=both)
        self.assertIn("On line 2: On 2.", self.said()["say"])
        self.assertIn("another one later", self.said()["say"], "said once, when nothing else is waiting")
        self.assertNotIn("Double tap again", self.said()["say"])
        self.lines(["3x+5=18", "3x=25"], verdicts, "1 ?", "2 ?", hints=both)
        self.tap("got", str(self.desk), "1")
        self.tap("next")
        self.assertIn("? beside 3x=25 (1)", self.tap("got", str(self.desk), "1"), "they moved on")
        self.assertIn("Copy this down.", self.said()["slow"])
        self.lines(["3x+4=18", "3x=22"], verdicts, "1 ?", "2 ?", "next", hints=both)
        self.assertNotIn("Double tap again", self.said()["say"])
        self.assertIn("? beside 3x=22 (1)", self.tap("got", str(self.desk), "1"))
        self.tap("help")
        self.assertIn("beside the problem", self.said()["say"])
        self.assertIn("stronger hint", self.said()["say"])

    def test_hint_belongs_to_its_line(self):
        """A hint about line 2 is never given for line 1, and hints follow a line when it moves."""
        about = {"line": 2, "text": "About two.", "say": "About two."}
        self.lines(["3x+6=18", "3x=24"], ["1 holds", "2 recheck"], "1 ?", hints=[about])
        self.assertNotIn("About two", self.show())
        self.assertIn("You asked about line 1. It holds", self.show())
        self.lines(["3x+6=18", "3x=24"], ["1 holds", "2 recheck"], "2 ?", hints=[about])
        self.assertIn("Hint 1: About two.", self.show())
        moved = [{**about, "line": 3}, {"line": 3, "text": "More.", "say": "More."}]
        self.lines(["3x+6=18", "3x=18-6", "3x=24"], ["1-2 holds", "3 recheck"], "3 ?", hints=moved)
        self.assertIn("Hint 2: More.", self.show())
        both = [{"line": n, "text": f"On {n}.", "say": f"On {n}."} for n in (1, 2)]
        self.assertIn("still owed, so new again next time: a ? beside line 2", self.lines(["3x+2=18", "x=9"], ["1-2 recheck"], "1 ?", "2 ?", hints=both))
        self.assertIn("On 1.", self.show())
        self.assertNotIn("On 2.", self.show())
        # Stuck before the first line: the ? is beside the problem.
        self.tap("got", str(self.desk), "1")
        self.tap("read", given="3(x+2)=18", code=1)
        self.tap("read", "--marks", "0 ?", given="3(x+2)=18")
        self.done([{"line": 0, "text": "What does the 3 multiply?", "say": "What does the three multiply?"}])
        self.assertIn("Hint 1: What does the 3", self.show())
        self.assertIn("? beside the problem 3(x+2)=18", self.tap("got", str(self.desk), "1"))

    def test_refused(self):
        """Something that can't be shown uses up nothing, and a page that wasn't built is made without saying it all again."""
        self.tap("got", str(self.desk), "1")
        self.tap("next")
        first = self.waiting()
        for bad in ({"text": r"Look at $\frac{1$", "say": "Look."}, {"text": "No words to say."}, {"line": 9, "text": "a", "say": "a"}):
            self.check("5", "holds", "2 ?", "next", hints=(bad,), problem=first["math"], code=1)
            self.assertEqual(self.waiting()["id"], first["id"])
            self.assertNotIn("? beside", self.tap("got", str(self.desk), "1"))
        self.tap("got", str(self.desk), "1")
        self.tap("read", "--marks", "1 ?", "next", given="3(x+2)=18\n3x+2=18")
        self.tap("judge", "1 recheck")
        self.assertIn("only the page is made", self.done(("Good.",), code=1, spot={"math": "no box"}))
        said, given, shown = self.said(), self.waiting(), self.show()
        self.assertIn("Good.", shown)
        self.done(("Good.",))
        self.assertEqual((self.said(), self.waiting(), self.show()), (said, given, shown))
        self.assertIn("Good.", (self.data / "lessons/a.html").read_text(encoding="utf-8"))

    def test_next_and_again(self):
        self.tap("next", code=1)   # there was no tap
        self.tap("got", str(self.desk), "1")
        self.tap("again")
        self.assertIn("nothing to repeat", self.show())
        self.tap("next")
        first = self.waiting()
        self.assertIn("Your next problem", self.show())
        out = self.tap("got", str(self.desk), "1")
        self.assertIn("read out, not finished", out)
        self.assertIn("its row for read: " + first["math"], out)
        self.assertIn("next (1)", out)
        self.tap("nothing", "An accident.")
        self.tap("again")
        self.assertEqual(self.waiting()["id"], first["id"])
        self.assertIn(self.kept("checking.json")["show"], self.said()["show"])
        self.assertIn(first["slow"], self.said()["slow"], "an accident isn't what gets repeated")
        self.tap("next")
        self.assertNotEqual(self.waiting()["id"], first["id"], "asked for another one on purpose")
        # Under finished work: the result first, then the problem. "again" has both, and the hint too.
        self.check("3x + 6 = 18", "holds", "next", "2 ?", hints=("A nudge about x.",))
        third = self.waiting()
        self.assertRegex(self.said()["say"], "^Result\\. ")
        self.assertTrue(self.said()["say"].endswith(third["say"]))
        self.assertRegex(self.said()["slow"], "^Result.*A nudge about x.*" + re.escape(third["slow"]) + "$")
        self.assertNotIn("answer", json.dumps(third))
        self.check("3x + 6 = 18", "holds")
        self.assertEqual((self.waiting()["id"], self.said()["say"]), (third["id"], "Result."))
        self.check("3x + 6 = 18", "holds", "help", "again")
        self.assertIn("question mark beside a line", self.show())

    def test_copied(self):
        self.tap("got", str(self.desk), "1")
        self.tap("copied", "I read a plus.", code=1)
        self.tap("next")
        given = self.waiting()
        self.assertIn("If they were copying that", self.check("x = 1", "open", problem="x = 1 + 0"))
        self.tap("copied", "I read a one. The problem starts another way.")
        self.assertIn("I read a one.", self.show())
        self.assertTrue(self.said()["say"].endswith(given["slow"]))
        self.tap("help")
        self.assertIn("question mark beside a line", self.show())
        self.tap("got", str(self.desk), "1")
        self.assertIn("this is the problem that was read out", self.tap("read", given=f"{given['do']} ${given['math']}$\n{given['math']}"), "with its instruction in front")
        self.tap("judge", "1 holds")
        self.tap("done", "b", "--skill", "x", "--say", "It holds.")
        self.assertNotIn("read out, not finished", self.tap("got", str(self.desk), "1"), "finished")
        self.assertIs(self.kept("next.json")["given"][-1]["right"], True)
        # One that needed a second look on the way isn't a clean one, so the next isn't harder.
        self.tap("next")
        given = self.waiting()
        self.check("x = 1", "recheck", problem=given["math"])
        self.check("x = 1", "holds", problem=given["math"])
        self.assertIsNotNone(self.waiting(), "not finished yet")
        self.tap("judge", "1-2 holds")
        self.tap("done", "b", "--skill", "x", "--say", "It holds.")
        self.assertIs(self.kept("next.json")["given"][-1]["right"], False)
        # Left for another one while a line needed a look: that counts, and a problem that comes back starts clean.
        self.tap("next")
        given = self.waiting()
        self.check("x = 1", "recheck", "next", problem=given["math"])
        saved = self.kept("next.json")
        self.assertIs(next(g for g in saved["given"][::-1] if g["id"] == given["id"])["right"], False)
        self.assertNotEqual(saved["waiting"]["id"], given["id"])


class Docs(Case):
    def test_requirements(self):
        """Every requirement has its own number and says how it is known to hold, and every test it names exists."""
        text = (ROOT / "docs" / "02-requirements.md").read_text(encoding="utf-8")
        rows = re.findall(r"^- (REQ-\d+) (.+)$", text, re.M)
        self.assertGreater(len(rows), 30)
        self.assertEqual(len(rows), len({n for n, _ in rows}))
        for n, row in rows:
            self.assertRegex(row, r"(Test|By hand|Open): ", n)
            for c, t in re.findall(r"\b([A-Z][a-z]+)\.(test_\w+)", row):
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
        slip, = self.M.board(self.NOW)[1]
        self.assertEqual((slip["rewrite"], self.M.needs(self.NOW)), ("cancel", []))
        seen = set()
        for _ in range(6):
            p = self.at(self.NOW)
            self.assertEqual((p, p["item"]["kind"]), (self.at(self.NOW), "cancel"))
            seen.add((p["before"], p["after"]))
            self.M.answer(slip["key"], p["id"], ok=False, now=self.NOW)
        self.assertEqual(len(seen), 6)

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


class NextProblem(Case):
    """The next problem to copy down. Every slip here is made up, and the time is passed in."""
    NOW, ago, log, save = MyWeek.NOW, MyWeek.ago, MyWeek.log, MyWeek.save

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(ROOT / "quiz"))
        import importlib
        import myweek
        import weekly
        self.M, self.N = myweek, importlib.import_module("next")
        N = self.N
        for module, name, value in ((N, "DATA", self.data), (N, "BANK", N.BANK), (myweek, "DATA", self.data), (myweek, "STORE", self.data / "myweek.json"), (weekly, "DATA", self.data)):
            self.addCleanup(setattr, module, name, getattr(module, name))
            setattr(module, name, value)
        self.bank = json.loads(N.BANK.read_text(encoding="utf-8"))

    def slips(self, *problems, topic="linear equations", detail="a number came out differently"):
        """One logged slip, with these paper problems written for it: (problem, answer, check, answers)."""
        self.log((1, topic, "arithmetic", "$x + 90 = 111$", detail))
        key = self.M.board(self.NOW)[1][0]["key"]
        rows = [{"kind": "paper", "problem": p, "answer": a, "check": c, "answers": s, "hint": "Look at the first step.", "why": "Because.", "turn": {"before": "\\x{2+2}", "after": "\\x{4}"}, "watch": {"line": "\\x{1}", "text": "Look here."}} for p, a, c, s in problems]
        self.M.add({"slips": [{"key": key, "problems": rows}]}, self.NOW)
        return key

    def linear(self, n):
        return f"Solve $2x + {n} = {n + 8}$.", "$x = 4$", f"2x+{n}={n + 8}", [{"x": "4"}]

    def test_order(self):
        N, now = self.N, self.NOW
        key = self.slips(*map(self.linear, (3, 5, 7)))
        first = N.give(now)
        self.assertEqual(first, {"id": f"slip-{key}-p1", "source": "slip", "skill": "linear equations", "math": "2x + 3 = 11", "do": "Solve for x.",
                                 "say": "Solve for x. Two x plus three equals eleven.", "slow": "Solve for x. Two x, plus three, equals eleven."})
        self.assertEqual(N.now(), first)
        self.assertEqual(N.result(True, now), {"id": first["id"], "source": "slip", "right": True})
        self.assertEqual((N.now(), N.result(True, now)), (None, None))
        self.assertEqual(self.M.board(now)[1][0]["st"]["stage"], 2)   # My week knows
        second = N.give(now)
        self.assertEqual(second["id"], f"slip-{key}-p2")
        third = N.give(now)   # passed over, so something else: the same skill, from the bank
        self.assertEqual((third["source"], third["skill"]), ("bank", "linear equations"))
        N.result(False, now)
        self.assertEqual(self.M.board(now)[1][0]["st"]["stage"], 2)   # a bank problem says nothing about the slip
        ids = [N.give(now)["id"] for _ in range(3)]
        self.assertIn(second["id"], ids)   # and after a few others it is back
        self.assertEqual(len(set(ids)), 3)

    def test_slip_answered_elsewhere(self):
        key = self.slips(*map(self.linear, (3, 5, 7)))
        self.N.give(self.NOW)
        self.M.answer(key, "p1", ok=False, now=self.NOW)
        self.N.result(True, self.NOW)
        self.assertEqual([a["ok"] for a in self.M.load()["slips"][key]["answers"]], [False])   # counted once

    def test_empty(self):
        self.assertEqual((self.N.now(), self.N.result(True)), (None, None))
        given = [self.N.give(self.NOW) for _ in self.bank]
        self.assertEqual(len({g["id"] for g in given}), len(self.bank))   # each once before any comes back
        self.assertEqual({b["level"] for b in self.bank if b["id"] in [g["id"] for g in given[:12]]}, {1})
        self.assertEqual(self.N.give(self.NOW)["id"], given[0]["id"])
        self.N.BANK = self.data / "none.json"
        self.assertIsNone(self.N.give(self.NOW))

    def test_stand_ins(self):
        """A slip that can't be read out gets a bank problem of the same skill, never a forced one."""
        N = self.N
        for text in ("Which one is $2x+3=11$?", "Solve $2x+3=11$ and $y=2$.", "Solve $\\frac{\\frac{x}{2}+1}{3} = 4$.", "Solve $am = 4$ for $m$.", "Show that $x + 1 > x$.", "$2x+3$"):
            self.assertIsNone(N.from_slip({"key": "k", "topic": "t"}, {"id": "p1", "problem": text, "answer": "$x=4$"}), text)
        for text, do in (("Simplify $3(x+2)-x$.", "Simplify."), ("$x^2 = 9$", "Solve for x."), ("Solve $\\frac{x}{3} \\le 5$ for $x$.", "Solve for x.")):
            self.assertEqual(N.from_slip({"key": "k", "topic": "t"}, {"id": "p1", "problem": text, "answer": "$x=4$"})["do"], do)
        for topic, kind, detail, skill in (("expanding", "algebra", "squared the sum without the middle term", None), ("inequalities", "sign", "divided by a negative number and did not flip the inequality", "linear inequalities"),
                                           ("fractions", "algebra", "added the denominators", "fractions"), ("log rules", "concept", "wrong base", None)):
            self.log((1, topic, kind, "$x + 90 = 111$", detail))
            (self.data / "next.json").unlink(missing_ok=True)
            row = N.give(self.NOW)
            self.assertEqual(row["source"], "bank")
            self.assertNotIn(detail, json.dumps(row))
            if skill:
                self.assertEqual(row["skill"], skill, topic)

    def test_recent_work_and_level(self):
        N, now = self.N, self.NOW
        self.save("solved.json", {f"a{n}": {"first": self.ago(days).isoformat(), "skill": skill, "math": "a", "lesson": None} for n, (days, skill) in enumerate(((9, "fractions"), (2, "square roots")))})
        self.assertEqual([N.give(now)["skill"] for _ in range(3)], ["square roots", "fractions", "square roots"])
        history = lambda *right: [{"right": r} for r in right]
        self.assertEqual([N.level(history(*r), None) for r in ((), (True,), (True, True), (True,) * 4, (True, True, False), (False,), (None, True))], [1, 1, 2, 3, 1, 1, 1])
        self.assertEqual(N.level([], "mastered"), 2)

    def test_answer_stays_here(self):
        for _ in range(12):
            row = self.N.give(self.NOW)
            self.assertEqual(set(row), {"id", "source", "skill", "math", "do", "say", "slow"})
        self.assertEqual(json.loads(self.run_("quiz/next.py", "now")), self.N.now())
        self.assertIn('"right": false', self.run_("quiz/next.py", "again"))
        self.assertIn("nothing is waiting", self.run_("quiz/next.py", "right"))
        self.assertIn('"say"', self.run_("quiz/next.py", "give"))
        self.run_("quiz/next.py", "what", ok=False)

    def test_bank(self):
        N = self.N
        self.assertEqual(N.check_bank(), [])
        good = {"id": "a-1", "skill": "s", "level": 1, "math": "2(x+3)=14", "do": "Solve for x.", "say": "Solve for x. Two times the quantity x plus three, end quantity, equals fourteen.",
                "slow": "Solve for x. Two times, the quantity, x plus three, end quantity, equals fourteen.", "check": "2(x+3)=14", "answers": [{"x": "4"}]}
        terms = {**{k: v for k, v in good.items() if k != "answers"}, "math": "x+4x", "do": "Simplify.", "say": "Simplify. X plus four x.", "slow": "Simplify. X, plus four x.", "check": ["x+4x", "5x"]}
        rule = {**terms, "math": "f(x)=x+4", "do": "Find f of negative three.", "say": "F of x equals x plus four. Find f of negative three.", "slow": "F of x equals, x plus four. Find f of negative three.", "check": ["-3+4", "1"]}
        self.assertEqual(N.check_bank([good, {**terms, "id": "a-2"}, {**rule, "id": "a-3"}]), [])

        def refused(why, row, **change):
            self.assertRegex(" ".join(N.check_bank([{**row, **change}])), why)
        both = lambda a, b: {k: good[k].replace(a, b) for k in ("say", "slow")}
        refused("fields", good, hint="h")
        refused("level is", good, level=4)
        refused("level is", good, level=True)
        refused("id is", good, id="A 1")
        refused("doesn't solve it", good, answers=[{"x": "5"}])
        refused("solves it too", good, math="x^2=9", check="x^2=9", answers=[{"x": "3"}])
        refused("1.41421 solves it too", good, math="(x-1)(x^2-2)=0", check="(x-1)(x^2-2)=0", answers=[{"x": "1"}, {"x": "-\\sqrt{2}"}])
        refused("60 solves it too|don't", good, math="(x-4)(x-60)=0", check="(x-4)(x-60)=0", answers=[{"x": "4"}])
        refused("settle on one", good, math="x+y=3\\\\2x+2y=6", check="x+y=3\\\\2x+2y=6", answers=[{"x": "1", "y": "2"}])
        refused("as many equations", good, math="x+y=3", check="x+y=3", answers=[{"x": "1", "y": "2"}])
        refused("different problems", good, math="2(x+3)=15")
        refused("still the problem", terms, check=["x+4x", "x + 4x"])
        refused("the first is", terms, check=["x+4x", "4x"])
        refused("check isn't", rule, check=["3+4", "7"])
        refused("which number", rule, do="Find the value.")
        refused("what is heard", good, **both("three", "thirteen"))
        refused("what is heard", good, **both("plus", "minus"))
        refused("what is heard", good, **both("the quantity", ""))   # 2x + 3 instead of 2(x + 3)
        refused("easy to mishear", {**json.loads(json.dumps(good).replace("x+3", "m+3").replace("for x", "for m").replace("quantity x", "quantity m").replace(", x plus", ", m plus")), "answers": [{"m": "4"}]})
        refused("runs together", good, say="Solve for x. 2x plus three.")
        refused("can't be read out", good, say="Solve for x. $2(x+3)=14$")
        refused("other words", good, slow="Solve for x. Two times.")
        refused("needs a comma", good, slow=good["say"].replace(",", ""))
        refused("what is in do", good, **both("Solve for x. ", ""))
        self.assertRegex(" ".join(N.check_bank([good, good])), "there twice")
        self.assertRegex(" ".join(N.check_bank([good, {**good, "id": "a-2"}])), "the same problem as a-1")
        draft = self.data / "draft.json"
        draft.write_text(json.dumps([{**good, "level": 9}]))
        self.run_("quiz/next.py", "check", str(draft), ok=False)

    def test_numbers_heard(self):
        for text, want in (("one hundred twenty one", [121]), ("two hundred and five", [205]), ("twenty-three x", [23, "x"]), ("two point five", [2.5]), ("twenty thirds", [20, 3]), ("x squared", ["x", 2]),
                           ("five, six", [5, 6]), ("x is less than or equal to negative one", ["x", "≤", "-", 1])):
            self.assertEqual(self.N.heard(text), want, text)
        for n in range(1000):
            self.assertEqual(self.N.heard(self.N.number(str(n))), [n])

    def test_sheet(self):
        long = ("Solve $\\frac{\\frac{x}{2} + 1}{3} = 1$ and show every line.", "$x = 4$", "\\frac{\\frac{x}{2} + 1}{3} = 1", [{"x": "4"}])
        self.slips(long, self.linear(5), self.linear(7))
        out = self.data / "sheet.html"
        self.assertEqual(self.N.sheet(out, 6, self.NOW), 6)
        page = out.read_text(encoding="utf-8")
        body = page[page.index("<body>"):]
        self.assertEqual((body.count("<b>"), body.count("<section>")), (6, 2))
        self.assertIn("show every line", body)   # too long for the ear, fine on paper
        self.assertIn("Double tap on the page", body)
        for word in ("<script", "<button", "<input", "$", "Look at the first step", "Because.", "–", "—", "!"):
            self.assertNotIn(word, body)
        self.assertNotRegex(page, r"(src|href)=")
        self.assertIsNone(self.N.now())
        given = json.loads((self.data / "next.json").read_text())["given"]
        self.assertNotIn(self.N.give(self.NOW)["id"], [g["id"] for g in given])
        for r in self.bank:   # no answers
            for a in r.get("answers", []):
                self.assertNotIn(json.dumps(a), body)
        self.assertIn("3 problems", self.run_("quiz/next.py", "sheet", str(out), "3"))
        self.run_("quiz/next.py", "sheet", str(out), "0", ok=False)


class Boxes(unittest.TestCase):
    def test_order(self):
        """A piece keeps its color although KaTeX draws the bottom of a fraction before its top."""
        sys.path[:0] = [str(ROOT / "facet")]
        import tex
        html = tex.fill({"t": r"$\frac{\x{a}}{\x{b}}$"})["t"]
        seen = re.findall(r'data-box="(\d)"[^>]*>.*?mathnormal[^>]*>(\w)', html[html.index("katex-html"):])
        self.assertEqual(sorted(seen), [("1", "a"), ("2", "b")])


class Lines(unittest.TestCase):
    def test_zero_power(self):
        """x^0 is 1 wherever x isn't 0. At 0 it has no value here, so that point is left out."""
        sys.path[:0] = [str(ROOT / "algebra")]
        import lines
        self.assertIsNone(lines.same("x^0", "1"))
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


unittest.main()
