#!/usr/bin/env python3
"""Ava's handwriting session: she says what to write, the screen shows it, and a double tap on the page moves her on.

  ava_session.py            run it, in your own terminal
  ava_session.py --script   print an example of everything she says, without the camera or her voice

The numbers and signs are picked at random. What was asked for goes into key.json and the photos into photos/, so whoever reads the
photos can write down what they see before they open the key. Both stay in data/handwriting/, which is never in git. Delete the photos once they are read.
While she waits: Enter says it again, b takes the last photo again, s skips, q stops. What is done so far is kept.
"""
import json
import os
import random
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHREPS_DATA", ROOT / "data"))
NUMBERS = "zero one two three four five six seven eight nine".split()
SPOKEN = [("x²", "x squared"), ("x³", "x cubed"), ("½", "one half"), ("⅓", "one third"), ("¼", "one quarter"), ("−", " minus "), ("+", " plus "), ("=", " equals "), ("(", ", open parenthesis, "), (")", ", close parenthesis, "), ("/", " over ")]


def aloud(line):
    """x² − 3x + ½ = 0 the way a person says it."""
    for sign, words in SPOKEN:
        line = line.replace(sign, f" {words} ")
    line = re.sub(r"(?<!\d)\d(?!\d)", lambda m: f" {NUMBERS[int(m[0])]} ", line)
    return re.sub(r"\s+([,.])", r"\1", re.sub(r"\s+", " ", line)).strip(" ,")


def plan(r):
    """[(part, [step])]. A step is what she says, the lines to show, what the page should then hold (truth), and what is tested."""
    sign, digit = lambda: r.choice("+−"), lambda: r.randint(2, 9)
    line = lambda: f"{r.choice(['x²', 'x³'])} {sign()} {digit()}x {sign()} {r.choice('½⅓¼')} = {r.randint(0, 9)}"
    def step(say, lines=(), truth=None, tests="", **more):
        return {"say": say, "lines": list(lines), "truth": list(lines) if truth is None else truth, "tests": tests, **more}
    def inks(paper):
        names = ["black pen", "blue pen", "red pen", "green pen", "pencil, the way you normally press", "pencil again, as lightly as you ever would"]
        return step(f"{'Start a clean page. ' if paper == 'notebook' else ''}Six lines, one under the other, each with something different. The screen shows which. Double tap when all six are there.",
                    [f"{name}:   {line()}" for name in names], tests=f"ink on {paper}", quiet=True)
    alike = [f"{a}x {sign()} {b} = {c}{d}" for a, b, c, d in (r.sample([1, 7, 4, 9], 4), r.sample([5, 6, 8, 3], 4))]

    # One page, changed a little each time. Now and then nothing changes, so a reader can't expect a change.
    page = [f"{digit()}x {sign()} {digit()} = {digit()}", "x = 1", f"x = {r.choice([4, 5])}", f"y = x² {sign()} {digit()}"]
    first = list(page)
    def nothing(): return "Change nothing this time. Just double tap again."
    def seven(): page[1] = "x = 7"; return "On line two, turn the one into a seven. Change it, don't rewrite it."
    def minus(): page[2] = page[2].replace("= ", "= −"); return "On line three, put a minus sign in front of the number."
    def power(): page[3] = page[3].replace("x²", "x³"); return "On line four, turn the two in the exponent into a three."
    def again():
        old, page[0] = page[0], f"{digit()}x {sign()} {digit()} = {digit()}"
        return "Cross out line one. Write the new one next to it."
    changes = [seven, minus, power, again]
    r.shuffle(changes)
    changes.insert(r.randint(1, 3), nothing)
    edits = []
    for change in changes:
        say, was = change(), list(page)
        edits.append(step(say + (" Then double tap." if change is not nothing else ""), [page[0]] if change is again else [], was, "change: " + change.__name__))

    normal, half, tiny = line(), line(), line()   # a different line each time, or the large one would give the small one away
    return [
        ("Getting ready", [
            step("Take all paper off the desk, so the camera sees only the desk. When you hear the sound, double tap the desk. Nothing should happen, and that's what we want.", tests="no paper", empty=True),
            step("Now put your usual notebook where you normally work, open to a clean page. Pick up your black pen. Write this line at your normal size, then double tap it with a finger, and move your hand away.", [line()], tests="normal")]),
        ("Numbers that look alike", [step("Write these two lines, the way you normally do. No need to be neat. Then double tap.", alike, tests="look-alikes")]),
        ("How small is too small", [
            step("A clean page, and still the black pen. Write this at your normal size, and double tap.", [normal], tests="size: normal"),
            step("A clean page again. Write this one about half as big. Double tap.", [half], tests="size: half"),
            step("One more clean page. Write this as small as you would ever write. Double tap.", [tiny], tests="size: smallest"),
            step("Don't write anything. Move the notebook closer to the laptop, with the whole page still in view, and double tap the small line again.", truth=[tiny], tests="size: smallest, closer")]),
        ("Your pens and your pencil", [inks("notebook"),
            step("If you have a pencil with thinner lead, point five, write this line with it on a clean page, and double tap. If you don't, press S and then Enter.", [line()], tests="0.5 mm pencil")]),
        ("The yellow pad", [
            step("Swap the notebook for your yellow pad. I'll give you a moment.", tests="", wait=8),
            inks("yellow pad"),
            step("A clean yellow page. With your usual pencil, write this small, about half your normal size. Double tap.", [line()], tests="small pencil on yellow")]),
        ("Small changes", [
            step("The last part. A clean yellow page, and your black pen. Write these four lines with some space between them, then double tap.", first, first, "before the changes"), *edits]),
    ]


class Session:
    def __init__(self, folder, steps, camera=None):
        self.folder, self.parts, self.n, self.key = folder, steps, 0, []
        self.photos = folder / "photos"
        self.photos.mkdir(parents=True)
        self.settings = Path(tempfile.mkdtemp())   # its own settings: the camera stays quiet, no window comes up, and the student's page and progress aren't touched
        (self.settings / "voice").write_text("off\n")
        if (DATA / "camera").exists():
            shutil.copy(DATA / "camera", self.settings / "camera")
        self.camera = subprocess.Popen([*(camera or [ROOT / "bin/deskshot"]), "--tap", "--stay", "--again", self.photos], env={**os.environ, "MATHREPS_DATA": str(self.settings)}, stdin=subprocess.DEVNULL)

    def say(self, words):
        subprocess.run(["say", "-v", "Ava (Premium)", "-r", "150", "-f", "-"], input="[[pbas -2]] " + words, text=True, check=False)

    def tapped(self, n):
        return (self.photos / f"{n}.txt").exists()   # the note comes last, so the photo is complete

    def typed(self, seconds):
        if select.select([sys.stdin], [], [], seconds)[0]:
            line = sys.stdin.readline()
            return "q" if line == "" else line.strip().lower() or "again"

    def save(self):
        (self.folder / "key.json").write_text(json.dumps(self.key, ensure_ascii=False, indent=1), encoding="utf-8")

    def tell(self, s):
        if s["lines"]:
            print("\n" + "\n".join(f"        {x}" for x in s["lines"]) + "\n", flush=True)
        self.say(s["say"] + ("" if s.get("quiet") or not s["lines"] else " " + ". ".join(aloud(x) for x in s["lines"]) + "."))

    def step(self, s):
        """True to go on, False to stop."""
        while self.tapped(self.n + 1):   # a tap by accident, between two steps
            self.n += 1
            self.key.append({"photo": self.n, "tests": "extra", "truth": None})
        print(f"\n  {s['say']}", flush=True)
        self.tell(s)
        if s.get("wait"):
            time.sleep(s["wait"])
            return True
        subprocess.run(["afplay", "/System/Library/Sounds/Tink.aiff"], check=False)
        start = time.time()
        while True:
            if self.tapped(self.n + 1):
                self.n += 1
                self.key.append({"photo": self.n, "tests": s["tests"], "truth": [] if s.get("empty") else s["truth"], "seconds": round(time.time() - start, 1)})
                self.save()
                self.say("Hm. I took a picture, and I shouldn't have. Good to know." if s.get("empty") else "Got it.")
                return True
            if s.get("empty") and time.time() - start > 14:
                self.key.append({"photo": None, "tests": s["tests"], "truth": []})
                self.save()
                self.say("Good. No picture.")
                return True
            if self.camera.poll() is not None:
                print("  The camera window was closed.")
                return False
            word = self.typed(0.2)
            if word == "q":
                return False
            if word == "s":
                self.key.append({"photo": None, "tests": s["tests"], "truth": None, "skipped": True})
                self.save()
                return True
            if word == "b" and self.key and self.key[-1]["photo"] == self.n:
                last = self.key.pop()
                self.key.append({**last, "tests": "extra", "truth": None})
                self.say("Okay. Put the last page back the way it was, and double tap it again.")
                while not self.tapped(self.n + 1):
                    if self.camera.poll() is not None or self.typed(0.2) == "q":
                        return False
                self.n += 1
                self.key.append({**last, "photo": self.n})
                self.save()
                self.say("Got it. Back to where we were.")
                self.tell(s)
            elif word:
                self.tell(s)

    def run(self):
        print("  Enter: say it again    b: take the last photo again    s: skip    q: stop")
        try:
            self.say("Hi. Today I'm testing how well I can read, not how well you write. So write the way you always do. I'll wait for you every time, and a double tap moves us on.")
            for i, (title, steps) in enumerate(self.parts, 1):
                print(f"\n== Part {i} of {len(self.parts)}: {title}")
                self.say(f"Part {i} of {len(self.parts)}. {title}.")
                for s in steps:
                    if not self.step(s):
                        self.say("Okay, we'll stop here. What you did so far is saved.")
                        return
            self.say("That's everything. Thank you. That will really help.")
        except KeyboardInterrupt:
            print("\n  Stopped. What you did so far is saved.")
        finally:
            self.camera.terminate()
            self.camera.wait()
            self.save()
            shutil.rmtree(self.settings, ignore_errors=True)
            print(f"\n  Tell Claude: the handwriting session is done.\n  Photos: {self.photos}\n")


if __name__ == "__main__":
    parts = plan(random.SystemRandom())
    if sys.argv[1:] == ["--script"]:
        for i, (title, steps) in enumerate(parts, 1):
            print(f"\nPart {i}. {title}")
            for s in steps:
                print(f"  Ava: {s['say']}" + "".join(f"\n         {x}" + ("" if s.get("quiet") else f"      (“{aloud(x)}”)") for x in s["lines"]))
    elif sys.argv[1:]:
        raise SystemExit(__doc__)
    else:
        if not (ROOT / "bin/deskshot").exists():
            raise SystemExit("Run make build first.")
        Session(DATA / "handwriting" / datetime.now().strftime("%Y-%m-%d-%H%M%S"), parts).run()
