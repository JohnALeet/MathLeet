#!/usr/bin/env python3
"""A PDF of cards for two-sided printing (REQ-433, REQ-434): sheet.py OUT.pdf [--size 8|4] [--paper letter|a4] [--flip long|short]

The layout is in cards/sheet.html. bin/cardpress (cards/press.swift) lets WebKit draw it, so the math looks as it does on the pages.
A browser's own “Save as PDF” is not used: its margins, scale and page size are up to the dialog, and one wrong setting moves the backs.
"""
import json
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "facet"))
import tex  # noqa: E402

SIZES, PAPERS, FLIPS = (8, 4), ("letter", "a4"), ("long", "short")


class Failed(Exception):
    """The file couldn't be made, and why, for the student."""


def pdf(cards, size=8, paper="letter", flip="long"):
    """(the file, what is on it): {"pages", "cards", "big": how many needed a larger card, "long": ids of cards that fit on none}. The cards' math is typeset already."""
    if size not in SIZES or paper not in PAPERS or flip not in FLIPS or not cards:
        raise ValueError("no such sheet")
    job = {"size": size, "paper": paper, "flip": flip, "cards": [{k: c[k] for k in ("id", "front", "back", "topic")} for c in cards]}
    page = (ROOT / "cards" / "sheet.html").read_text(encoding="utf-8").replace("__NONCE__", secrets.token_urlsafe(16)).replace("/*KATEX*/", tex.styles()).replace("__JOB__", json.dumps(job, ensure_ascii=False).replace("<", "\\u003c"))
    press = ROOT / "bin" / "cardpress"
    if not press.is_file():
        raise Failed("The part that makes the file isn’t built yet. Close MathLeet and start it again with make.")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "cards.pdf"
        try:
            r = subprocess.run([str(press), str(out)], input=page, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Failed("The file couldn’t be made. Try fewer cards.") from e
        if "laid out no cards" in r.stderr:
            raise Failed("These cards are too long for any card size. Ask your coach for shorter ones.")
        if r.returncode:
            print(f"cardpress: {r.stderr.strip()}", file=sys.stderr)
            raise Failed("The file couldn’t be made.")
        return out.read_bytes(), json.loads(r.stdout)


if __name__ == "__main__":
    import argparse
    import deck
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("out")
    p.add_argument("--size", type=int, choices=SIZES, default=8)
    p.add_argument("--paper", choices=PAPERS, default="letter")
    p.add_argument("--flip", choices=FLIPS, default="long")
    a = p.parse_args()
    try:
        body, plan = pdf(deck.page()["cards"], a.size, a.paper, a.flip)
    except (Failed, ValueError) as e:
        raise SystemExit(str(e))
    Path(a.out).write_bytes(body)
    print(json.dumps(plan))
