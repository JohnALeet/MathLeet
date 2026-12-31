#!/usr/bin/env python3
"""Whether a coach session is open: the Claude that app/run.sh starts, which sits with the student. There is one at a time.

  coach.py            say whether one is open
  coach.py take PID   app/run.sh takes the place. Exits with 3, and changes nothing, when a coach is open.
"""
import fcntl
import os
import subprocess
import sys
from pathlib import Path

DATA = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data")
SESSION = DATA / "session-pid"   # app/run.sh with Claude in it


def alive(file, name):
    """Whether the program with the number in this file still runs, and is the one we mean."""
    try:
        pid = int(file.read_text())
        os.kill(pid, 0)
    except (OSError, ValueError):
        return False
    return name in subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout


def is_open():
    return alive(SESSION, "run.sh")


if __name__ == "__main__":
    if sys.argv[1:2] == ["take"] and len(sys.argv) == 3:
        DATA.mkdir(parents=True, exist_ok=True)
        with (DATA / "session-pid.lock").open("a") as lock:   # two that start together: only one gets it
            fcntl.flock(lock, fcntl.LOCK_EX)
            if is_open():
                raise SystemExit(3)
            SESSION.write_text(sys.argv[2] + "\n")
    elif len(sys.argv) == 1:
        print("A coach session is open." if is_open() else "No coach session is open.")
    else:
        raise SystemExit(__doc__)
