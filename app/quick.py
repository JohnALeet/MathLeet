#!/usr/bin/env python3
"""Checks a double tap in one round: a Claude that is already waiting gets the photo, and what it writes goes on the live screen as it comes.

  quick.py watch FOLDER        beside the desk camera on FOLDER, until that camera ends: check every tap, and read new writing ahead
  quick.py report FOLDER N     wait for the report on gesture N, then print it. Exit 6: the camera is off. Exit 7: nobody is watching

The coach in the terminal stays in charge. A slide, an open question, or anything that this one can't settle goes to the coach: the report then begins
with "yours". Everything on the screen goes through tap.py, as for the coach. What to write and how to judge stands in quick.md.
The waiting Claude has no tools and no files. It keeps no record of the pictures, and never sees anything but the page and what tap.py got says.
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
PATIENCE = 25     # seconds without a word before the coach takes over
TURNS = 10        # then a fresh one, so old pages don't pile up in its memory
MARKS = r"\boxed{?}"
CHECK = "double tap: check every step|raised palm: check every step"
ROW = re.compile(r"(NAME|PROBLEM|KEEP|LINE|VERDICT|UNFINISHED|SAY|SKILL|ABOUT|HINT|SPOT|MISTAKE|NOTHING|WHICH|COACH|ASK|END)\b[ :]*(.*)")


class Trouble(Exception):
    """This check is for the coach."""


class Waiting:
    """One Claude, started before it is needed."""
    def __init__(self):
        self.p = subprocess.Popen(["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                                   "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--effort", os.environ.get("MATHLEET_QUICK_EFFORT", "low"),
                                   "--system-prompt", (ROOT / "app/quick.md").read_text(encoding="utf-8")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=DATA, start_new_session=True)
        self.turns, self.said, self.rest = 0, queue.Queue(), ""   # rest: the row that is still being written
        threading.Thread(target=self.listen, daemon=True).start()
        self.warm = False
        self.send("Answer only: END")   # the first answer is the slow one, so it is over before anybody taps

    def listen(self):
        for line in self.p.stdout:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("type") == "stream_event" and r["event"].get("delta", {}).get("type") == "text_delta":
                self.said.put(r["event"]["delta"]["text"])
            elif r.get("type") == "result":
                self.said.put(None if not r.get("is_error") else Trouble(str(r.get("result") or r.get("subtype"))[:200]))
        self.said.put(Trouble("the waiting Claude ended"))

    def send(self, text, pictures=()):
        self.turns += 1
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64encode(p.read_bytes()).decode()}} for p in pictures]
        try:
            self.p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": [*content, {"type": "text", "text": text}]}}) + "\n")
            self.p.stdin.flush()
        except OSError:
            raise Trouble("the waiting Claude ended")

    def rows(self):
        """(KIND, text) for each finished row, as it is written."""
        late = time.monotonic() + PATIENCE
        while True:
            try:
                part = self.said.get(timeout=max(0.01, late - time.monotonic()))
            except queue.Empty:
                raise Trouble(f"no answer within {PATIENCE} seconds")
            if isinstance(part, Trouble):
                raise part
            late = time.monotonic() + PATIENCE
            self.rest += part if part is not None else "\n"
            while "\n" in self.rest:
                row, self.rest = self.rest.split("\n", 1)
                if m := ROW.fullmatch(row.strip()):
                    yield m[1], m[2].strip()
                elif row.strip():
                    raise Trouble(f"a row that isn't one of ours: {row.strip()[:80]}")
            if part is None:
                return

    def ready(self):
        if not self.warm:
            for _ in self.rows():
                pass
            self.warm = True
        return self

    def close(self):
        """Gives None, for the place it had."""
        if self.p.poll() is None:
            self.p.terminate()


def tap(*args, given=None):
    r = subprocess.run([sys.executable, str(ROOT / "app/tap.py"), *map(str, args)], input=given, capture_output=True, text=True)
    if r.returncode:
        raise Trouble((r.stderr or r.stdout).strip()[-300:])
    return r.stdout.strip()


def numbers(rows):
    """{line: what the numbers say} for each line that can be compared with the one before: None if they say the same. Nothing for the rest:
    a limit, a derivative, a new letter, or a factor cancelled where the problem may allow it."""
    if re.search(r"\\lim|\blimit\b", rows[0], re.I):
        return {}
    if re.search(r"different|deriv|integr|\\int|\\frac\{d|'", rows[0], re.I):
        rows = ["", *rows[1:]]   # the first line isn't the problem in other words
    code = """import json, re, sys
sys.path.insert(0, "algebra")
import lines
def math(row):
    found = re.findall(r"\\$([^$]+)\\$", row)
    return row if "$" not in row else found[0] if len(found) == 1 else None
rows, before = [math(r) for r in json.load(sys.stdin)], None
for n, now in enumerate(rows):
    if n and now and before:
        if now.lstrip().startswith("="):   # the line goes on from the last side of the one above
            now = lines.split(before)[0][-1] + now
            pair = (now.split("=")[0], now.split("=")[-1])
        else:
            pair = (before, now)
        try:
            why = lines.same(*pair) if set(lines.letters(pair[1])) <= set(lines.letters(pair[0])) else "has a value"
            if "has a value" not in (why or ""):
                print(json.dumps([n, why]), flush=True)
        except Exception:
            pass
    before = now"""
    try:
        r = subprocess.run([sys.executable, "-c", code], input=json.dumps(rows), capture_output=True, text=True, cwd=ROOT, timeout=2.5)
        out = r.stdout
    except subprocess.TimeoutExpired as late:
        out = (late.stdout or b"").decode() if isinstance(late.stdout, bytes) else late.stdout or ""
    return {n: why for n, why in map(json.loads, out.splitlines())}


def each(verdicts):
    """{line: status} from rows such as "1-3 holds"."""
    out = {}
    for v in verdicts:
        if m := re.match(r"(\d+)(?:-(\d+))?\s+(\w+)", v):
            out |= {n: m[3] for n in range(int(m[1]), int(m[2] or m[1]) + 1)}
    return out


def doubts(verdicts, problem, work):
    """Where the numbers and the verdicts differ, in words for a second look."""
    said, found = each(verdicts), numbers([problem, *work])
    out = [f"Line {n}: you say it holds, but numbers put in don't agree with the line before: {why}." for n, why in found.items() if why and said.get(n) == "holds"]
    return out + [f"Line {n}: you say recheck, but numbers put in agree with the line before everywhere they were tried." for n, why in found.items() if why is None and said.get(n) == "recheck"]


def known(folder):
    """The words already used for types of problems, and the names of the formulas."""
    try:
        solved = json.loads((DATA / "solved.json").read_text(encoding="utf-8"))
        skills = sorted({s["skill"] for s in solved.values() if s.get("skill")})
    except (OSError, ValueError, KeyError):
        skills = []
    return skills, sorted(json.loads((ROOT / "facet/library.json").read_text(encoding="utf-8")))


def pictures(folder, n):
    return [p for p in (folder / f"{n}.jpg", folder / f"{n}.close.jpg") if p.is_file()]


def check(claude, folder, n):
    """The whole check of gesture N. Gives the report."""
    start = time.time()
    told = tap("got", folder, n)
    skills, formulas = known(folder)
    ahead = json.loads((DATA / "ahead.json").read_text(encoding="utf-8")) if "\nread ahead " in told else {}
    before = json.loads((DATA / "checking.json").read_text(encoding="utf-8")).get("before", {})
    claude.ready().send(f"Check this page. The first picture is the page, the second an enlarged part of it.\n\n{told}\n\nknown skills: {', '.join(skills) or 'none yet'}\nformulas: {' '.join(formulas)}", pictures(folder, n))
    got, asked_again = {}, False
    def add(kind, text):
        got.setdefault(kind, []).append(text)
    def read():
        if len(got.get("PROBLEM", [])) != 1:
            raise Trouble("no problem was read")
        keep = int((got.get("KEEP") or ["0"])[0] or 0)
        tap("read", *(["--ahead", "--keep", keep] if keep else []), *(["--name", got["NAME"][0]] if got.get("NAME") else []), given="\n".join([*got["PROBLEM"], *got.get("LINE", [])]))
        return [x.strip("$") if x.count("$") == 2 else x for x in ahead.get("lines", [])[:keep]] + got.get("LINE", [])
    work, spoken = None, False
    for kind, text in claude.rows():
        if kind == "COACH":
            raise Trouble(text or "it needs you")
        if kind == "NOTHING":
            tap("nothing", text, "--read-photos")
            return "nothing", {"say": text}
        if kind in ("WHICH", "ASK"):
            if kind == "ASK":
                read()
            tap(kind.lower(), text)
            raise Trouble(f"asked them: {text} Their answer is about the same photo. Read it again then.")
        add(kind, text)
        if kind == "VERDICT" and work is None:
            work = read()   # on the screen while the verdicts are still being written
        if kind == "SAY":
            if not work:
                raise Trouble("no lines were judged")
            if not asked_again and (odd := doubts(got["VERDICT"], got["PROBLEM"][0], work)):
                asked_again = True
                break
            judged(got)
            spoken = True
    if asked_again:
        for _ in claude.rows():   # the rest of that answer doesn't count
            pass
        claude.send("Before this is said: " + " ".join(odd) + " Look at the photo again, for a sign or digit that you misread, and work that step out again. The numbers can be wrong about a step that only narrows things down. "
                    "Then write all rows again from the start, as you now see it. Don't use KEEP.")
        got, work = {}, None
        for kind, text in claude.rows():
            if kind == "COACH":
                raise Trouble(text or "it needs you")
            add(kind, text)
            if kind == "VERDICT" and work is None:
                work = read()
            if kind == "SAY":
                judged(got)
                spoken = True
    if not spoken:
        raise Trouble("no result was given")
    heard = time.time() - start
    page = Path(before["page"]).stem if before.get("page") and before.get("problem", "").strip("$") == got["PROBLEM"][0].strip("$") else time.strftime("check-%m%d-%H%M%S")
    two = lambda t: [x.strip() for x in t.split("|", 1)] + [""] * (1 - t.count("|"))
    recheck = "recheck" in each(got["VERDICT"]).values()
    extra = {"about": [x for x in " ".join(got.get("ABOUT", [])).replace(",", " ").split() if x in formulas][:3]}
    if recheck:
        extra["hints"] = [{"text": a, **({"say": b} if b else {})} for a, b in map(two, got.get("HINT", []))][:3]
        if got.get("SPOT"):
            extra["spot"] = dict(zip(("math", "text"), two(got["SPOT"][0])))
    skill = (got.get("SKILL") or ["algebra"])[0]
    made = tap("done", page, "--skill", skill, "--extra", given=json.dumps({k: v for k, v in extra.items() if v}))
    tap("clean", folder, n)
    return "checked", {"say": got["SAY"][0], "problem": got["PROBLEM"][0], "lines": work, "verdicts": got["VERDICT"], "skill": skill, "page": made, "unfinished": "UNFINISHED" in got,
                       "mistake": got.get("MISTAKE", []) if recheck else [], "looked twice": asked_again, "seconds to the result": round(heard, 1), "seconds in all": round(time.time() - start, 1)}


def judged(got):
    tap("judge", *got["VERDICT"], "--say", got["SAY"][-1], *(["--unfinished"] if "UNFINISHED" in got else []))


def read_ahead(claude, folder, k):
    picture = folder / "ahead" / f"{k}.jpg"
    claude.ready().send("Nobody asked for a check yet. Only read this page: PROBLEM and LINE rows for the newest problem on it, then END. No verdicts. If it shows no math, write only END.", [picture])
    rows = [text for kind, text in claude.rows() if kind in ("PROBLEM", "LINE")]
    if rows and not any(MARKS in r for r in rows):
        tap("ahead", folder, k, given="\n".join(rows))
    picture.unlink(missing_ok=True)


def alive(pid_file, default=False):
    try:
        os.kill(int(pid_file.read_text()), 0)
        return True
    except (OSError, ValueError):
        return default


def number(path):
    return int(path.name.split(".")[0])


def write(folder, n, kind, what):
    text = f"{kind}: gesture {n}\n" + "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, (list, bool)) else v}" for k, v in what.items())
    temp = folder / "checks" / f"{n}.tmp"
    temp.write_text(text + "\n", encoding="utf-8")
    temp.replace(folder / "checks" / f"{n}.txt")


def watch(folder):
    (folder / "checks").mkdir(exist_ok=True)
    (folder / "checks/pid").write_text(str(os.getpid()))
    DATA.mkdir(parents=True, exist_ok=True)
    claude, n, started = None, 1, time.monotonic()
    while (folder / "checks" / f"{n}.txt").exists():   # started again beside the same camera
        n += 1
    try:
        while True:
            on = alive(folder / "pid", default=not (folder / "pid").exists() and time.monotonic() - started < 60)
            note = folder / f"{n}.txt"
            early = sorted((folder / "ahead").glob("[0-9]*.txt"), key=number) if (folder / "ahead").is_dir() else []
            if claude is None or claude.p.poll() is not None or claude.turns > TURNS:
                if claude:
                    claude.close()
                claude = Waiting()
            if note.exists():
                what = note.read_text(encoding="utf-8")
                try:
                    if not re.search(CHECK, what):
                        raise Trouble("a slide, or something else that isn't a plain check: " + what.replace("\n", "; "))
                    write(folder, n, *check(claude, folder, n))
                except (Trouble, OSError, ValueError, KeyError, IndexError) as why:
                    claude = claude.close()   # whatever it still says belongs to no check
                    write(folder, n, "yours", {"why": f"{why}" if isinstance(why, Trouble) else f"{type(why).__name__}: {why}", "photo": folder / f"{n}.jpg"})
                n += 1
            elif not on:
                return
            elif early:
                for old in early[:-1]:   # only the newest page counts
                    old.with_suffix(".jpg").unlink(missing_ok=True)
                try:
                    if early[-1].with_suffix(".jpg").exists():
                        read_ahead(claude, folder, number(early[-1]))
                except (Trouble, OSError):
                    claude = claude.close()   # nothing is lost: the check reads the page itself
                    early[-1].with_suffix(".jpg").unlink(missing_ok=True)
                for old in early:
                    old.unlink()
            else:
                time.sleep(0.1)
    finally:
        if claude:
            claude.close()
        (folder / "checks/pid").unlink(missing_ok=True)


def report(folder, n):
    file, started = folder / "checks" / f"{n}.txt", time.monotonic()
    while True:
        on, watching = alive(folder / "pid"), alive(folder / "checks/pid")
        if file.exists():
            return print(file.read_text(encoding="utf-8").strip())
        if time.monotonic() - started > 20 and not (on and watching):
            print("the camera is off" if not on else "nobody is watching the desk: run quick.py watch again")
            raise SystemExit(6 if not on else 7)
        time.sleep(0.2)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "watch":
        watch(Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 4 and sys.argv[1] == "report":
        report(Path(sys.argv[2]).resolve(), int(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
