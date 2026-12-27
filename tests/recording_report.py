#!/usr/bin/env python3
"""What a finished ava_session.py --second, --taps or --stress recording shows, from its key.json or log.txt. No photo or film is opened."""
import argparse
import json
from pathlib import Path


def gestures(folder):
    """Every gesture the camera recognized, in Unix time, whether or not its photo was refused."""
    clock = folder / "clock.txt"
    offset = float(clock.read_text()) if clock.exists() else 0
    return [float(line.split()[2]) + offset for log in folder.glob("fingers-*.txt") for line in log.read_text().splitlines() if line.startswith("# gesture ")]


def report(rows, seen, answers=False):
    rows = [r for r in rows if "part" in r]
    if not rows: raise SystemExit("Use the folder from a finished --second recording.")
    hits = lambda r: sum(r["start"] <= t < r["end"] for t in seen)
    for part in sorted({r["part"] for r in rows}):
        print(f"Part {part}")
        for kind in ("writing", "moving"):
            some = [r for r in rows if (r["part"], r["tests"]) == (part, kind)]
            seconds = sum(r["end"] - r["start"] for r in some)
            print(f"  False while {kind}: {sum(map(hits, some))} seen, {sum(len(r['photos']) for r in some)} photos, in {seconds:.0f} seconds")
            for r in some:
                if hits(r): print(f"    {r['asked']} {hits(r)}")
        taps = [r for r in rows if (r["part"], r["tests"]) == (part, "tap")]
        print(f"  Taps: {sum(hits(r) > 0 for r in taps)} seen, {sum(bool(r['photos']) for r in taps)} with a photo, of {len(taps)}")
        for words in dict.fromkeys(r["asked"] for r in taps):
            some = [r for r in taps if r["asked"] == words]
            print(f"    {words} {sum(hits(r) > 0 for r in some)} seen, {sum(bool(r['photos']) for r in some)} with a photo, of {len(some)}")
        for r in rows:
            if r["part"] == part and r["tests"] == "bare desk": print(f"  Bare desk: {hits(r)} seen, {len(r['photos'])} photos (should be 0)")
    print("Photos to read blind")
    for r in rows:
        if r["tests"] == "page":
            print("  " + (", ".join(f"photos/{n}.jpg" for n in r["photos"]) or f"part {r['part']}: no photo, the page wasn't found"))
            if answers: print("".join(f"    {line}\n" for line in r["truth"]), end="")


def filmed(lines):
    """A filmed recording: what was seen after each request, until the next one."""
    prompts, seen = [], []
    for line in lines:
        w = line.split()
        if line.startswith("# prompt "): prompts.append((float(w[2]), w[3], " ".join(w[4:])))
        elif line.startswith("# saw "): seen.append((float(w[2]), w[3]))
    if not prompts: raise SystemExit("That log has no requests in it.")
    totals, wrong = {}, []
    for i, (start, want, words) in enumerate(prompts):
        end = prompts[i + 1][0] if i + 1 < len(prompts) else start + 8
        taps = sum(start <= t < end and kind == "tap" for t, kind in seen)
        if want == "light": continue
        need = {"tap": 1, "two": 2}.get(want, 0)
        if want in ("drag", "palm", "point", "thumb"): continue
        right, asked = totals.get(want, (0, 0))
        totals[want] = (right + (taps == need), asked + 1)
        if taps != need: wrong.append(f"  {want}: {words} {taps} seen, {need} asked for")
    names = {"tap": "One double tap", "two": "Two double taps", "none": "Ordinary work, none", "laptop": "On the laptop, none"}
    for want, (right, asked) in totals.items(): print(f"{names[want]}: {right} of {asked} right")
    print("\n".join(["Wrong:", *wrong] if wrong else ["Nothing wrong."]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--answers", action="store_true", help="show what was asked for on each page")
    args = parser.parse_args()
    try:
        if (args.folder / "log.txt").exists(): filmed((args.folder / "log.txt").read_text().splitlines())
        else: report(json.loads((args.folder / "key.json").read_text(encoding="utf-8")), gestures(args.folder), args.answers)
    except (OSError, json.JSONDecodeError) as e:
        parser.exit(1, f"Couldn't read the recording: {e}\n")
