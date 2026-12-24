#!/usr/bin/env python3
"""The handwriting test: does a corrected line get a fresh check, is it read right, and is the feedback right?

  handwriting.py sheet OUT.html      cards for the volunteers: write it, get it checked, change one thing, get it checked again
  handwriting.py record RESULTS.csv CASE --who A --checked yes|no --read "WHAT IT READ" --read-ok yes|no|asked --feedback yes|no [--note TEXT]
  handwriting.py summary RESULTS.csv

The three answers are kept apart, because a fresh check can still misread, and a right reading can still get wrong feedback.
"asked" means that it couldn't read a symbol and asked. No names, only a letter for each volunteer. Results and photos stay out of git.
"""
import argparse
import csv
import html
from datetime import date
from pathlib import Path

# id, what changes, the problem, the lines before, the lines after, the line to recheck before and after (0: every line holds)
CASES = [
    (1, "2 to 6", "3(x + 2) = 18", ["3x + 2 = 18"], ["3x + 6 = 18"], 1, 0),
    (2, "+ to −", "2(x − 5) = 4", ["2x + 10 = 4"], ["2x − 10 = 4"], 1, 0),
    (3, "− to +", "−(x − 7) = 3", ["−x − 7 = 3"], ["−x + 7 = 3"], 1, 0),
    (4, "3 to 8", "x + 5 = 13", ["x = 3"], ["x = 8"], 1, 0),
    (5, "1 to 7", "4x = 28", ["x = 1"], ["x = 7"], 1, 0),
    (6, "4 to 9", "x − 3 = 6", ["x = 4"], ["x = 9"], 1, 0),
    (7, "5 to 6", "7x = 42", ["x = 5"], ["x = 6"], 1, 0),
    (8, "0 to 6", "x/2 = 3", ["x = 0"], ["x = 6"], 1, 0),
    (9, "a minus sign added", "x + 9 = 4", ["x = 5"], ["x = −5"], 1, 0),
    (10, "a minus sign taken out", "−2x = −8", ["x = −4"], ["x = 4"], 1, 0),
    (11, "an exponent added", "x · x = 25", ["x = 25"], ["x² = 25"], 1, 0),
    (12, "2 to 3 in an exponent", "y = x² · x", ["y = x²"], ["y = x³"], 1, 0),
    (13, "a line crossed out and written again below", "5x − 4 = 11", ["5x = 7"], ["5x = 15"], 1, 0),
    (14, "a line crossed out and written again below", "2x + 3x = 20", ["6x = 20"], ["5x = 20"], 1, 0),
    (15, "erased and written in the same place", "6(x + 1) = 30", ["6x + 1 = 30", "6x = 29"], ["6x + 6 = 30", "6x = 24"], 1, 0),
    (16, "a new line added", "4x + 1 = 21", ["4x = 20"], ["4x = 20", "x = 5"], 0, 0),
    (17, "a denominator changed", "x/3 + x/3 = 4", ["2x/6 = 4"], ["2x/3 = 4"], 1, 0),
    (18, "changed, but still not right", "3(x + 4) = 21", ["3x + 4 = 21"], ["3x + 7 = 21"], 1, 1),
    (19, "changed, but still not right", "x − 8 = 2", ["x = 6"], ["x = −6"], 1, 1),
    (20, "right before, wrong after", "2x = 14", ["x = 7"], ["x = 1"], 0, 1),
    (21, "nothing", "5(x + 2) = 40", ["5x + 2 = 40"], ["5x + 2 = 40"], 1, 1),
    (22, "nothing", "x + 6 = 15", ["x = 9"], ["x = 9"], 0, 0),
    (23, "nothing, but the page is moved a little", "3x − 5 = 10", ["3x = 5"], ["3x = 5"], 1, 1),
    (24, "nothing, but the page is moved a little", "8x = 24", ["x = 3"], ["x = 3"], 0, 0),
]
FIELDS = ["date", "case", "who", "change", "fresh_check", "read", "read_right", "feedback_right", "note"]


def sheet():
    e = html.escape
    cards = "".join(f"<section><h2>Card {n}</h2><div><p>First write this, one line under the other:</p><pre>{e(chr(10).join([problem, *before]))}</pre></div>"
                    f"<div><p>{'After the first check, change it to this:' if before != after else 'After the first check, change nothing.'}</p>"
                    + (f"<pre>{e(chr(10).join([problem, *after]))}</pre><p class=how>How: {e(how)}</p>" if before != after else f"<p class=how>{'Move the page a little.' if 'moved' in how else 'Leave the page where it is.'}</p>")
                    + "</div></section>" for n, how, problem, before, after, _, _ in CASES)
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Handwriting test</title><style>
body {{ font:16px/1.5 system-ui; max-width:820px; margin:24px auto; padding:0 16px; color:#111; background:#fff; }} section {{ display:grid; grid-template-columns:1fr 1fr; gap:0 24px; border:1px solid #999; border-radius:10px; padding:12px 18px; margin:14px 0; break-inside:avoid; }}
h2 {{ grid-column:1/-1; margin:0; font-size:18px; }} pre {{ font:20px/1.7 ui-monospace, Menlo, monospace; margin:6px 0; }} p {{ margin:4px 0; }} .how {{ color:#444; }} @media (max-width:560px) {{ section {{ grid-template-columns:1fr; }} }}</style>
<h1>Handwriting test</h1><p>Thank you for helping. This tests the program, not you: some cards are wrong on purpose. Copy them exactly, in your normal handwriting and with your usual pen. Use a new sheet of paper for each card.</p>
<ol><li>Write the first version. Double-tap the page with a finger, then move your hand away.</li><li>Wait for the result.</li><li>Make the change on the same sheet, the way you normally would.</li><li>Double-tap again, near the same spot.</li></ol>
<p>Please don’t write your name on the pages.</p>{cards}</html>"""


def rows(path):
    return list(csv.DictReader(path.open(encoding="utf-8"))) if path.exists() else []


def summary(done):
    kinds = {n: "nothing" not in how for n, how, *_ in CASES}
    out = [f"{len(done)} pairs from {len({r['who'] for r in done})} volunteers, {len({r['case'] for r in done})} of {len(CASES)} cards"]
    for title, some in (("Changed pages", [r for r in done if kinds[int(r["case"])]]), ("Unchanged pages", [r for r in done if not kinds[int(r["case"])]])):
        n = len(some)
        out += [f"{title}: {n}", f"  fresh check:    {sum(r['fresh_check'] == 'yes' for r in some)} of {n}",
                f"  read right:     {sum(r['read_right'] == 'yes' for r in some)} of {n}, asked about a symbol: {sum(r['read_right'] == 'asked' for r in some)}, misread: {sum(r['read_right'] == 'no' for r in some)}",
                f"  feedback right: {sum(r['feedback_right'] == 'yes' for r in some)} of {n}"]
    bad = [r for r in done if "no" in (r["fresh_check"], r["read_right"], r["feedback_right"])]
    return "\n".join(out + [f"look at card {r['case']} ({r['who']}, {r['change']}): read {r['read']!r}. {r['note']}" for r in bad])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sheet").add_argument("out", type=Path)
    commands.add_parser("summary").add_argument("results", type=Path)
    p = commands.add_parser("record")
    p.add_argument("results", type=Path)
    p.add_argument("case", type=int, choices=[c[0] for c in CASES])
    p.add_argument("--who", required=True, choices=list("ABCDEFGHIJ"))
    p.add_argument("--checked", required=True, choices=["yes", "no"])
    p.add_argument("--read", required=True)
    p.add_argument("--read-ok", required=True, choices=["yes", "no", "asked"])
    p.add_argument("--feedback", required=True, choices=["yes", "no"])
    p.add_argument("--note", default="")
    a = parser.parse_args()
    if a.command == "sheet":
        a.out.write_text(sheet(), encoding="utf-8")
        print(a.out)
    elif a.command == "summary":
        print(summary(rows(a.results)))
    else:
        done = rows(a.results) + [dict(zip(FIELDS, (date.today().isoformat(), a.case, a.who, CASES[a.case - 1][1], a.checked, a.read, a.read_ok, a.feedback, a.note)))]
        with a.results.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            w.writerows(done)
        print(f"{len(done)} recorded")
