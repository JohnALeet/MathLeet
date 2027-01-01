#!/usr/bin/env python3
"""Seconds from a saved tap to the result, with a real Claude and the drawn page in tests/page.png. No camera, window or voice. About a minute for each round.

  check_speed.py [ROUNDS]     a tap while the watcher is idle, right after one that it handed over, one second into reading ahead, and after that reading
"""
import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def wait(path, gone=False, most=60):
    late = time.time() + most
    while path.exists() == gone:
        if time.time() > late:
            raise SystemExit(f"nothing came of it: {path.name}")
        time.sleep(0.02)


def main(rounds):
    data = Path(tempfile.mkdtemp(prefix="check-speed-"))
    folder, env = data / "desk", {**os.environ, "MATHLEET_DATA": str(data)}
    (folder / "ahead").mkdir(parents=True)
    (data / "voice").write_text("off")
    made = subprocess.run([ROOT / "bin/deskshot", "--file", ROOT / "tests/page.png", data / "page.jpg", "0.45", "0.45"], env=env, capture_output=True, text=True)
    if made.returncode:
        raise SystemExit(made.stderr)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))   # what it started ends with it
    camera = subprocess.Popen(["sleep", "600"])
    (folder / "pid").write_text(str(camera.pid))
    watcher = subprocess.Popen([sys.executable, ROOT / "app/quick.py", "watch", folder], env=env)
    n, results = 0, {}
    def tap(what, note="double tap: check every step so far", keep=()):
        nonlocal n
        n += 1
        shutil.copy(data / "page.jpg", folder / f"{n}.jpg")
        shutil.copy(data / "page.close.jpg", folder / f"{n}.close.jpg")
        for old in ("checking.json", "ahead.json"):   # or it says, rightly, that nothing is new
            if old not in keep:
                (data / old).unlink(missing_ok=True)
        start = time.time()
        (folder / f"{n}.txt").write_text(f"{folder.resolve()}/{n}.jpg\nsent: {note}\nclose-up: {folder.resolve()}/{n}.close.jpg\ntapped at: {start}")
        wait(folder / "checks" / f"{n}.txt")
        report = (folder / "checks" / f"{n}.txt").read_text()
        if what:
            times = json.loads((data / "checking.json").read_text())["times"]
            results.setdefault(what, []).append([t - start if t else None for t in times[1:5]])
            print(f"{what}: {report.split(':')[0]}{', looked twice' if 'looked twice: true' in report else ''}", *(f"{x:.1f}" if x else "—" for x in results[what][-1]), flush=True)
    def fresh(seconds):
        """Hands one over, so the next check is by a Claude that hasn't seen this page. It would say, rightly, that nothing is new."""
        tap(None, "dragged along a line: the pink band marks the piece")
        time.sleep(seconds)
    def ahead(k, seconds):
        shutil.copy(data / "page.jpg", folder / f"ahead/{k}.jpg")
        (folder / f"ahead/{k}.txt").write_text("read ahead")
        time.sleep(seconds)
    try:
        time.sleep(4)
        for k in range(1, 2 * rounds, 2):
            fresh(6)
            tap("idle")
            fresh(0)
            tap("after one handed over")
            fresh(6)
            ahead(k, 1)
            tap("while reading ahead")
            fresh(6)
            ahead(k + 1, 5)
            tap("after reading ahead", keep=("ahead.json",))
    finally:
        for p in (watcher, camera):
            p.terminate()
            p.wait()
        shutil.rmtree(data, ignore_errors=True)
    print("\nMiddle seconds from the saved tap to: got, read, first judged line, done")
    for what, rows in results.items():
        print(f"{what:>24}", *(f"{statistics.median(v):6.1f}" if (v := [x for x in col if x]) else "     —" for col in zip(*rows)))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
