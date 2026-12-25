#!/usr/bin/env python3
"""Ava's handwriting session: she says what to write, the screen shows it, and a double tap on the page moves her on.

  ava_session.py            run it, in your own terminal
  ava_session.py --resume FOLDER   continue a stopped session using its saved plan.json and key.json
  ava_session.py --second   eleven minutes by the clock in two parts: writing, movements that look like taps, double taps at a bell, and pages to read
  ava_session.py --taps     about seven minutes of double taps and writing, FILMED: the film stays on this Mac and helps to make taps more reliable
  ava_session.py --stress   about fourteen minutes, FILMED: everything that has fooled the camera so far, such as fingers on the trackpad, taps at the edges and two taps close together
  ava_session.py --script   print an example of everything she says, without the camera or her voice

The numbers and signs are picked at random. What was asked for goes into key.json and the photos into photos/, so whoever reads the
photos can write down what they see before they open the key. Both stay in data/handwriting/, which is never in git. Delete the photos once they are read.
While she waits: Enter says it again, b takes the last photo again, s skips, q stops. What is done so far is kept.
"""
import fcntl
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


def shown(line):
    """Fractions in full size: ½ and ⅓ look the same in a terminal, and a student copied one for the other."""
    return line.replace("½", "1/2").replace("⅓", "1/3").replace("¼", "1/4")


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
            step("Take all paper off the desk, so the camera sees only the desk. When you hear the sound, double tap the desk. The camera should not take a picture.", tests="no paper", empty=True),
            step("Pick up your black pen. Write this line at your normal size, then double tap it with a finger, and move your hand away.", [line()], tests="normal", setup="Put your usual notebook where you normally work, open to a clean page.")]),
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
    def __init__(self, folder, steps=None, camera=None):
        self.folder, self.key = folder, []
        self.photos = folder / "photos"
        plan_file = folder / "plan.json"
        if steps is not None:
            self.photos.mkdir(parents=True)   # a fresh session never reuses an existing photo folder
            plan_file.write_text(json.dumps(steps, ensure_ascii=False), encoding="utf-8")
            self.save()
        if not plan_file.is_file():
            raise SystemExit("That folder has no saved plan. I can't recover the lines to ask for.")
        self.plan_file = plan_file.open(encoding="utf-8")
        try:
            fcntl.flock(self.plan_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("That session is still running. Stop it before resuming.")
        self.parts = json.load(self.plan_file)
        self.key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
        self.feed, self.base = self.photos, 0
        self.n = 0
        if steps is None:
            self.recover()
            self.feed = Path(tempfile.mkdtemp(prefix="camera-", dir=folder))
            self.base = self.n
            (self.feed / "offset").write_text(str(self.base))
        self.refused_at = 0
        self.settings = Path(tempfile.mkdtemp())   # its own settings: the camera stays quiet, no window comes up, and the student's page and progress aren't touched
        (self.settings / "voice").write_text("off\n")
        if (DATA / "camera").exists():
            shutil.copy(DATA / "camera", self.settings / "camera")
        self.command = [*(camera or [ROOT / "bin/deskshot"]), "--tap", "--stay", "--again", "--tap-log", folder / f"fingers-{int(time.time())}.txt", self.feed]
        # The finger log counts seconds since the computer started. Add this to get the times in key.json.
        (folder / "clock.txt").write_text(f"{time.time() - time.monotonic()}\n")
        self.camera = None

    def say(self, words):
        subprocess.run(["say", "-v", "Ava (Premium)", "-r", "150", "-f", "-"], input="[[pbas -2]] " + words, text=True, check=False)

    def recover(self):
        used = {r["photo"] for r in self.key if r["photo"] is not None}
        self.n = max(used, default=0)
        feeds = [(self.photos, 0)] + [(p.parent, int(p.read_text())) for p in self.folder.glob("camera-*/offset")]
        for feed, base in sorted(feeds, key=lambda pair: pair[1]):
            numbers = {int(p.name.split(".")[0]) for p in feed.iterdir() if p.name.split(".")[0].isdecimal()}
            for local in sorted(numbers):
                n = base + local
                self.n = max(self.n, n)   # reserve even an interrupted jpg without its note
                if n not in used and self.collect(feed, base, local):
                    self.extra(n)
                    used.add(n)

    def collect(self, feed, base, local):
        n = base + local
        note = feed / f"{local}.txt"   # the note comes last
        if not note.exists(): return False
        if feed != self.photos:
            if not ((feed / f"{local}.jpg").exists() or (self.photos / f"{n}.jpg").exists()): return False
            for suffix in (".jpg", ".close.jpg"):
                source, dest = feed / f"{local}{suffix}", self.photos / f"{n}{suffix}"
                if source.exists():
                    if dest.exists(): raise SystemExit(f"Photo already exists: {dest}")
                    source.rename(dest)
            text = note.read_text(encoding="utf-8").replace(f"{feed}/{local}.", f"{self.photos}/{n}.")
            tmp = self.photos / f"{n}.tmp"
            tmp.write_text(text, encoding="utf-8")
            shutil.copystat(note, tmp)   # older cameras date the tap by the note's file time
            tmp.replace(self.photos / f"{n}.txt")
            note.unlink()
        return (self.photos / f"{n}.jpg").exists()

    def extra(self, n, when=None):
        self.key.append({"photo": n, "tests": "extra", "truth": None})
        self.save()

    def answer(self, since):
        while self.collect(self.feed, self.base, self.n + 1 - self.base):
            self.n += 1
            note = self.photos / f"{self.n}.txt"
            match = re.search(r"^tapped at: (\d+(?:\.\d+)?)$", note.read_text(), re.M)
            when = float(match[1]) if match else note.stat().st_mtime
            if when >= since: return True
            self.extra(self.n, when)
        return False

    def extras(self):
        self.answer(float("inf"))

    def advice(self, words):
        print("  " + words, flush=True)
        self.say(words)

    def refusals(self):
        # REQ-117: a refused gesture has no numbered photo. Speak each complete line once.
        path = self.feed / "refused.txt"
        if path.exists():
            with path.open(encoding="utf-8") as f:
                f.seek(self.refused_at)
                while (line := f.readline()).endswith("\n"):
                    self.refused_at = f.tell()
                    _, sep, words = line.strip().partition("\t")
                    if sep and words:
                        self.advice(words)

    def start_camera(self):
        if self.camera is None:
            self.camera = subprocess.Popen(self.command, env={**os.environ, "MATHREPS_DATA": str(self.settings)},
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # Even older --stay cameras write pid once the capture session is running.
            deadline = time.monotonic() + 60
            while not (self.feed / "pid").exists():
                if self.camera.poll() is not None or time.monotonic() >= deadline:
                    print("  The camera did not start.")
                    return False
                time.sleep(0.1)
        return True

    def ready(self, setup, pending=False, patience=None):
        """With patience, it goes on after that many seconds even if the page still isn't whole."""
        self.advice(setup)
        path = self.feed / "view.txt"
        last = None
        # On resume the camera may still be starting. Older cameras never write view.txt.
        deadline, enough = time.monotonic() + 2, time.monotonic() + (patience or float("inf"))
        known = (self.photos / "view.txt").exists() or (self.photos / "refused.txt").exists()
        while True:
            self.refusals()
            view = path.read_text(encoding="utf-8").strip() if path.exists() else ""
            if view == "whole" or (pending and (self.feed / f"{self.n + 1 - self.base}.txt").exists()):
                return "ready"
            if time.monotonic() >= enough:
                self.advice("That's close enough. Let's start.")
                return "ready"
            if not patience and not view and not known and not (self.feed / "refused.txt").exists() and last is None and time.monotonic() >= deadline:
                self.advice("Check that you can see all four corners of the page in the camera window.")
                return "ready"
            if view and view != last:
                self.advice(view)
                last = view
            if self.camera.poll() is not None:
                return "q"
            word = self.typed(0.2)
            if word in ("q", "s"):
                return word
            if word == "again":
                self.advice(view or setup)

    def typed(self, seconds):
        if select.select([sys.stdin], [], [], seconds)[0]:
            line = sys.stdin.readline()
            return "q" if line == "" else line.strip().lower() or "again"

    def save(self):
        tmp = self.folder / "key.tmp"
        tmp.write_text(json.dumps(self.key, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.folder / "key.json")

    def tell(self, s):
        if s["lines"]:
            print("\n" + "\n".join(f"        {shown(x)}" for x in s["lines"]) + "\n", flush=True)
        self.say(s["say"] + ("" if s.get("quiet") or not s["lines"] else " " + ". ".join(aloud(x) for x in s["lines"]) + "."))

    def skip(self, s):
        self.key.append({"photo": None, "tests": s["tests"], "truth": None, "skipped": True})
        self.save()
        return True

    def step(self, s, reading=False):
        """True to go on, False to stop."""
        if not s.get("empty") and not self.start_camera():
            return False
        if s.get("setup"):
            word = self.ready(s["setup"])
            if word == "q": return False
            if word == "s": return self.skip(s)
        self.extras()
        print(f"\n  {s['say']}", flush=True)
        self.tell(s)
        if s.get("wait"):
            time.sleep(s["wait"])
            self.key.append({"photo": None, "tests": s["tests"], "truth": []})
            self.save()
            return True
        if s.get("empty"):
            # Leave the camera off throughout the introduction, including the empty-desk instructions.
            if not self.start_camera(): return False
            self.extras()   # a tap during the introduction is not an empty-desk trial
        start = time.time()
        if not reading: bell()
        while True:
            self.refusals()
            if self.answer(start):
                self.key.append({"photo": self.n, "tests": s["tests"], "truth": [] if s.get("empty") else s["truth"], "seconds": round(time.time() - start, 1)})
                self.save()
                self.say("Hm. I took a picture, and I shouldn't have. Good to know." if s.get("empty") else "Got it.")
                return True
            # A first report can arrive after the older-camera fallback. Give its directions too.
            if s.get("setup") and (self.feed / "view.txt").exists() and (self.feed / "view.txt").read_text(encoding="utf-8").strip() != "whole":
                word = self.ready(s["setup"], pending=True)
                if word == "q": return False
                if word == "s": return self.skip(s)
                continue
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
            if reading and word not in (None, "again"): continue
            if word == "s":
                return self.skip(s)
            if word == "b" and self.key and self.key[-1]["tests"] != "extra" and self.key[-1]["photo"] == self.n:
                index, last = len(self.key) - 1, self.key[-1]
                self.say("Okay. Put the last page back the way it was, and double tap it again.")
                retake = time.time()
                while not self.answer(retake):
                    self.refusals()
                    if self.camera.poll() is not None or self.typed(0.2) == "q":
                        return False
                self.key[index] = {**last, "tests": "extra", "truth": None}
                self.key.append({**last, "photo": self.n})
                self.save()
                self.say("Got it. Back to where we were.")
                self.tell(s)
                start = time.time()
            elif word:
                self.tell(s)
                start = time.time()

    def record(self):
        print("  Enter: say it again    b: take the last photo again    s: skip    q: stop")
        done = sum(row["tests"] != "extra" for row in self.key)
        if not done:
            self.say("Hi. Today I'm testing how well I can read, not how well you write. So write the way you always do. I'll wait for you every time, and a double tap moves us on.")
        for i, (title, steps) in enumerate(self.parts, 1):
            if done >= len(steps):
                done -= len(steps)
                continue
            print(f"\n== Part {i} of {len(self.parts)}: {title}")
            self.say(f"Part {i} of {len(self.parts)}. {title}.")
            remaining, done = steps[done:], 0
            for s in remaining:
                if not self.step(s):
                    self.say("Okay, we'll stop here. What you did so far is saved.")
                    return
        self.say("That's everything. Thank you. That will really help.")

    def run(self):
        try:
            self.record()
        except KeyboardInterrupt:
            print("\n  Stopped. What you did so far is saved.")
        finally:
            if self.camera is not None:
                self.camera.terminate()
                self.camera.wait()
                self.extras()
            self.save()
            self.plan_file.close()
            shutil.rmtree(self.settings, ignore_errors=True)
            print(f"\n  Session folder: {self.folder}\n  Photos: {self.photos}\n")


def bell():
    subprocess.run(["afplay", "/System/Library/Sounds/Tink.aiff"], check=False)


MOVES = ["Cross out one number.", "Follow a line with your finger.", "Turn the page, then turn it back.", "Scratch your wrist.", "Put your pen down. Pick it up.", "Rest both hands on the page."]
TAPS = ["Middle.", "Top edge.", "Bottom edge.", "Middle, fast.", "Middle, slow.", "Middle, other hand."]
PEN = [("Hold your pen. Tap with your finger.", 6)] * 2 + [("Write some x's until the bell, then tap.", 8)] * 2
INK = {"notebook": ["black: x³ − 2x + ⅓ = 7", "blue: x² + 9x − ½ = 4", "red: x³ − 5x + ¼ = 1", "green: x² + 4x − ⅓ = 8", "pencil: x³ + 7x − ½ = 2"],
       "yellow pad": ["black: x² − 7x + ½ = 9", "blue: x³ + 5x − ⅓ = 1", "red: x² + 2x − ½ = 6", "green: x³ − 9x + ⅓ = 4", "pencil, half size: x² + 3x − ¼ = 5"]}


def second(paper, other, last):
    """One part: what kind it is, what Ava says, seconds before the bell or the photo, seconds that count, and what is written."""
    steps = [("ready", "Only double tap when you hear the bell. Use a finger, then move your hand away.", 7, 0, None), ("ready", "First, copy each line as it shows up. No tapping.", 5, 0, None)]
    steps += [("writing", line.split(":")[0].capitalize() + ".", 0, 15, line) for line in INK[paper]]
    steps += [("page", "Hands off the page.", 5, 5, INK[paper])]
    steps += [("moving", words, 0, 7, None) for words in MOVES]
    steps += [("ready", "Now double tap once at each bell. Put your pen down.", 6, 0, None)]
    steps += [("tap", words, 3.5, 5, None) for words in TAPS] + [("tap", words, wait, 5, None) for words, wait in PEN]
    steps += [("ready", f"Switch to a clean page on the {other}, and put your pen down.", 13, 0, None)]
    steps += [("tap", words, 3.5, 5, None) for words in TAPS[::-1]] + [("tap", words, wait, 5, None) for words, wait in PEN[1:3]]
    if last: steps += [("bare desk", "Take all the paper away. Double tap the desk at the bell.", 11, 5, None)]
    return steps


class SecondSession(Session):
    # key.json has one row for each stretch of time that counts, with the photos of taps recognized in it.
    # Whether a photo is right depends on the kind: only "tap" and "page" should have one.
    def extra(self, n, when=None):
        for row in reversed(self.key):
            if row.get("start", float("inf")) <= when < row["end"]:
                row["photos"].append(n)
                return self.save()
        super().extra(n, when)

    def until(self, end):
        while (left := end - time.time()) > 0:
            self.extras()
            if self.camera.poll() is not None or self.typed(min(left, 0.2)) == "q":
                return False
        return True

    def part(self, number, steps):
        at = time.time()
        for kind, words, wait, counts, line in steps:
            print(f"  {words}" + (f"\n\n        {shown(line)}\n" if kind == "writing" else ""), flush=True)
            row = dict(tests=kind, part=number, asked=words, truth=line, start=at + wait, end=at + wait + counts, photos=[])
            if counts and not wait: self.key.append(row)
            self.say(words)
            if not self.until(at + wait): return False
            if counts and wait:
                # Late speech must not eat into the time to answer.
                row.update(start=time.time(), end=time.time() + counts)
                self.key.append(row)
                if kind == "page": (self.feed / "take").touch()
                else: bell()
            self.save()
            if not self.until(row["end"]): return False
            at = max(row["end"], time.time())
        return True

    def record(self):
        self.advice("Hi. Cover your other notes, and open your notebook to a clean page. Keep your pens and the yellow pad close.")
        if not self.start_camera() or self.ready("Keep the whole page in view.", patience=25) == "q": return
        print("  q and Return: stop")
        if not self.part(1, second("notebook", "yellow pad", False)): return
        self.advice("That was part one. Take a break. Then put a clean page of the yellow pad in view, and press Return.")
        while (word := self.typed(0.5)) != "again":
            self.extras()
            if word == "q" or self.camera.poll() is not None: return
        if not self.part(2, second("yellow pad", "notebook", True)): return
        self.until(time.time() + 5)   # the last tap may still be decided
        self.say("That's everything. Thank you! That will really help.")
        print("\n  Tell Claude: the second recording is done.")


def taps(kind="--taps-only"):
    """The camera's own practice mode asks for each tap, films it, and writes down the time of each request."""
    folder = DATA / "handwriting" / (datetime.now().strftime("%Y-%m-%d-%H%M%S-") + ("stress" if kind == "--stress" else "taps"))
    (folder / "photos").mkdir(parents=True)
    settings = Path(tempfile.mkdtemp())   # her voice is on, whatever the student's own setting
    try:
        if (DATA / "camera").exists(): shutil.copy(DATA / "camera", settings / "camera")
        print("  This films what the camera sees, your hands and lap too. The film stays in the folder below. Space pauses. Close the camera window to stop.")
        subprocess.run([ROOT / "bin/deskshot", "--tap", "--stay", "--again", "--tap-log", folder / "log.txt", "--practice", folder / "desk.mov", kind, folder / "photos"],
                       env={**os.environ, "MATHREPS_DATA": str(settings)})
    finally:
        shutil.rmtree(settings, ignore_errors=True)
    film = folder / "desk.mov"
    print(f"\n  Folder: {folder}\n  " + ("Tell Claude: the tap recording is done." if film.exists() and film.stat().st_size else "There is no film. Tell Claude."))


def main():
    if sys.argv[1:] == ["--script"]:
        for i, (title, steps) in enumerate(plan(random.SystemRandom()), 1):
            print(f"\nPart {i}. {title}")
            for s in steps:
                if s.get("setup"): print(f"  Ava: {s['setup']}")
                print(f"  Ava: {s['say']}" + "".join(f"\n         {shown(x)}" + ("" if s.get("quiet") else f"      (“{aloud(x)}”)") for x in s["lines"]))
    elif len(sys.argv) == 3 and sys.argv[1] == "--resume":
        Session(Path(sys.argv[2]).resolve()).run()
    elif sys.argv[1:] == ["--taps"]:
        taps()
    elif sys.argv[1:] == ["--stress"]:
        taps("--stress")
    elif sys.argv[1:] not in ([], ["--second"]):
        raise SystemExit(__doc__)
    else:
        if not (ROOT / "bin/deskshot").exists():
            raise SystemExit("Run make build first.")
        folder = DATA / "handwriting" / datetime.now().strftime("%Y-%m-%d-%H%M%S")
        if sys.argv[1:]: SecondSession(folder, []).run()
        else: Session(folder, plan(random.SystemRandom())).run()


if __name__ == "__main__":
    main()
