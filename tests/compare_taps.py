#!/usr/bin/env python3
"""Which taps did each of two cameras see? Compares two finger logs of the same session, numbers only.
  compare_taps.py MAC.txt FILM.txt [--meant TIMES.txt]
MAC.txt is from deskshot --tap-log, FILM.txt from deskshot --film. TIMES.txt has the clock time (Unix seconds) of one meant tap a line, then any words.
The Mac's log counts seconds since the Mac started. To get clock time, this adds --mac-clock SECONDS, or else the number in clock.txt beside
the log, or else what the log's last change says: the last frame was written then. So copy a log with cp -p, and don't edit it."""
import argparse
from bisect import bisect_left
from pathlib import Path
from statistics import median

TAP = 1.0   # a double tap is recognized up to this long after it starts


class View:
    def __init__(self, path, offset=None):
        self.name, self.frames, self.taps, self.laptop = path.stem, [], [], []
        received = []
        for i, line in enumerate(path.read_text().splitlines(), 1):
            w = line.split()
            try:
                if not w: continue
                if w[0] != "#": self.frames.append(float(w[0]))
                elif w[1:3] == ["received", "tap"]: received.append(float(w[3]))
                elif w[1] == "laptop": self.laptop.append(float(w[2]))
                elif w[1] in ("gesture", "saw"): self.taps.append((float(w[2]), "refused" if w[-1] == "refused" else ""))
            except (ValueError, IndexError):
                raise ValueError(f"{path.name}, line {i} is not from a finger log")
        if not self.frames: raise ValueError(f"{path.name} has no frames")
        self.how = "clock time in the log"
        if self.frames[0] < 1e9:
            clock = path.parent / "clock.txt"
            if offset is not None: self.how = "--mac-clock"
            elif clock.exists(): offset, self.how = float(clock.read_text()), "clock.txt"
            else: offset, self.how = path.stat().st_mtime - self.frames[-1], "the log's last change"
        else: offset = 0
        # The end of a gesture depends on when the hand leaves. The receipt comes at the second touch, so it is the better time to compare.
        starts, before = [], float("-inf")
        for t, note in self.taps:
            at = max((r for r in received if before < r <= t + 0.5 and t - r < 9), default=t)
            starts.append((at + offset, note)); before = max(t, at)
        self.taps = starts
        self.frames = sorted(t + offset for t in self.frames)
        self.laptop = [t + offset for t in self.laptop]

    def looking(self, t):
        i = bisect_left(self.frames, t)
        return any(abs(f - t) < 0.5 for f in self.frames[max(0, i - 1):i + 1])


def pair(a, b, early, late):
    """Nearest first, each used once. Returns {index in a: index in b} where b comes at most early before a and late after it."""
    near = sorted((abs(y - x), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if -early <= y - x <= late)
    pairs = {}
    for _, i, j in near:
        if i not in pairs and j not in pairs.values(): pairs[i] = j
    return pairs


def compare(mac, film, meant, within):
    """Rows of (time, meant words or None, index of the Mac's tap or None, index of the film's), in order, and what was left out."""
    start, end = max(mac.frames[0], film.frames[0]), min(mac.frames[-1], film.frames[-1])
    if start >= end: raise ValueError(f"The two logs don't overlap: one is {start - end:.0f} seconds away from the other. Check --mac-clock.")
    asked = [m for m in meant or [] if start <= m[0] <= end]
    views = (mac, film)
    hits = [pair([t for t, _ in asked], [t for t, _ in v.taps], within, within + TAP) for v in views]
    rows = [(t, words, hits[0].get(i), hits[1].get(i)) for i, (t, words) in enumerate(asked)]
    # A tap that the other camera could not have filmed says nothing about either.
    left = [[i for i, (t, _) in enumerate(v.taps) if i not in h.values() and start <= t <= end] for v, h in zip(views, hits)]
    both = pair([mac.taps[i][0] for i in left[0]], [film.taps[j][0] for j in left[1]], within, within)
    rows += [(mac.taps[i][0], None, i, left[1][both[n]] if n in both else None) for n, i in enumerate(left[0])]
    rows += [(film.taps[j][0], None, None, j) for n, j in enumerate(left[1]) if n not in both.values()]
    outside = len(meant or []) - len(asked) + sum(not start <= t <= end for v, h in zip(views, hits) for i, (t, _) in enumerate(v.taps) if i not in h.values())
    return sorted(rows, key=lambda r: r[0]), (start, end), outside


def report(mac, film, meant, within):
    rows, (start, end), outside = compare(mac, film, meant, within)
    print(f"Both cameras: {(end - start) / 60:.1f} minutes, from {start:.1f}. The Mac's clock is from {mac.how}.")
    if outside: print(f"{outside} left out: only one camera was on.")
    print(f"{'clock time':<14}{'into it':>9}  {'Mac':<16}{'film':<16}")
    def cell(view, i, t):
        if i is None: return "no" if view.looking(t) else "not looking"
        return "seen" + (f" ({view.taps[i][1]})" if view.taps[i][1] else "")
    for t, words, i, j in rows:
        laptop = ", trackpad or keys in use" if any(abs(t - x) <= within for x in mac.laptop) else ""
        print(f"{t:<14.1f}{t - start:>8.1f}s  {cell(mac, i, t):<16}{cell(film, j, t):<16}" + ("" if meant is None else "false" if words is None else f"meant {words}".strip()) + laptop)
    for name, view, k in (("Mac", mac, 2), ("Film", film, 3)):
        if meant is None: continue
        asked = [r for r in rows if r[1] is not None]
        away = sum(r[k] is None and not view.looking(r[0]) for r in asked)
        print(f"{name}: {sum(r[k] is not None for r in asked)} of {len(asked)} meant taps seen, {sum(r[k] is None for r in asked) - away} missed, {away} while not looking, {sum(r[1] is None and r[k] is not None for r in rows)} false")
    both = [film.taps[r[3]][0] - mac.taps[r[2]][0] for r in rows if r[2] is not None and r[3] is not None]
    print(f"Seen by both: {len(both)}. Only the Mac: {sum(r[2] is not None and r[3] is None for r in rows)}. Only the film: {sum(r[2] is None and r[3] is not None for r in rows)}. Neither: {sum(r[2] is None and r[3] is None for r in rows)}.")
    if both: print(f"The film is {median(both):+.2f} s from the Mac in the middle case. Near {within:g} s or more, the clocks are off: change --mac-clock by that much.")
    if meant is None: print("Without --meant nobody can say which are missed and which are false.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mac", type=Path)
    parser.add_argument("film", type=Path)
    parser.add_argument("--meant", type=Path)
    parser.add_argument("--mac-clock", type=float, metavar="SECONDS", help="clock time minus the Mac's uptime")
    parser.add_argument("--within", type=float, default=1.5, metavar="SECONDS", help="how far the two clocks may differ (1.5)")
    args = parser.parse_args()
    try:
        meant = None
        if args.meant:
            split = [line.split(None, 1) for line in args.meant.read_text().splitlines() if line.strip() and not line.startswith("#")]
            meant = sorted((float(w[0]), w[1] if len(w) > 1 else "") for w in split)
        report(View(args.mac, args.mac_clock), View(args.film), meant, args.within)
    except (OSError, ValueError) as e: parser.exit(1, f"Couldn't compare: {e}\n")
