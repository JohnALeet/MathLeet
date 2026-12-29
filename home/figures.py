"""The small drawing beside a page's title (REQ-412). Each is a true piece of mathematics, worked out here from its own rule, never drawn by eye.
It is quiet until somebody points at it: then the last part draws itself, and one sentence says what it is. Nobody needs it to use the page.

A page asks for one with <!--FIGURE name-->. dress() in facet/tex.py puts it there."""
import html
import math

W, H = 132, 92   # every drawing is made for this frame


def path(points, cls="", close=False):
    return f'<path class="{cls}" d="M' + "L".join(f"{x:.2f} {y:.2f}" for x, y in points) + ("Z" if close else "") + '"/>'


def line(a, b, cls=""):
    return path([a, b], cls)


def box(x, y, w, h, cls=""):
    return path([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], cls, True)


def dot(x, y, cls="", r=2.4):
    return f'<circle class="{cls}" cx="{x:.2f}" cy="{y:.2f}" r="{r}"/>'


def arc(cx, cy, r, a, b, n=60):
    """Points on a circle from angle a to angle b, in degrees, counterclockwise as on paper."""
    return [(cx + r * math.cos(math.radians(a + (b - a) * k / n)), cy - r * math.sin(math.radians(a + (b - a) * k / n))) for k in range(n + 1)]


def halves(n=8):
    """The pieces 1/2, 1/4, 1/8 ... of a unit square, as (x, y, width, height)."""
    out, x, y, w, h = [], 0.0, 0.0, 1.0, 1.0
    for k in range(n):
        if k % 2 == 0:
            w /= 2
            out.append((x, y, w, h))
            x += w
        else:
            h /= 2
            out.append((x, y, w, h))
            y += h
    return out


def lemniscate(a, n=160):
    """Points whose distances to (-a, 0) and (a, 0) multiply to a squared."""
    c = a * math.sqrt(2)
    return [(c * math.cos(t) / (1 + math.sin(t) ** 2), c * math.sin(t) * math.cos(t) / (1 + math.sin(t) ** 2)) for t in (2 * math.pi * k / n for k in range(n + 1))]


def star(n=7, step=3):
    """The corners of a regular polygon, in the order that skips `step` at a time."""
    return [(math.sin(2 * math.pi * k * step / n), math.cos(2 * math.pi * k * step / n)) for k in range(n)]


def _recorde():
    return line((26, 38), (106, 38)) + line((26, 54), (106, 54)) + "".join(line((x, 38), (x, 54), "late") for x in (26, 66, 106))


def _square():
    x, y, a, b = 26, 6, 52, 28
    return box(x, y, a + b, a + b) + line((x + a, y), (x + a, y + a + b)) + line((x, y + a), (x + a + b, y + a)) + box(x + a, y, b, a, "late fill") + box(x, y + a, a, b, "late fill")


def _mirror():
    u, x0, y0 = 15.0, 58.0, 54.0
    at = lambda x, y: (x0 + u * x, y0 - u * y)
    up = [at(x, math.exp(x)) for x in (-3.4 + 4.6 * k / 60 for k in range(61))]
    down = [at(math.exp(y), y) for y in (-2.3 + 3.8 * k / 60 for k in range(61))]
    return path(up) + path(down, "pen") + line(at(-2.4, -2.4), at(3.4, 3.4), "late thin")


def _gnomon():
    s, x, y = 22, 33, 6
    out = "".join(dot(x + s * i, y + 76 - s * j, "", 2) for i in range(4) for j in range(4))
    hooks = "".join(path([(x, y + 76 - s * k), (x + s * k, y + 76 - s * k), (x + s * k, y + 76)], "late" if k == 3 else "thin") for k in range(1, 4))
    return out + hooks


def _heptagon():
    c = [(66 + 40 * x, 48 - 40 * y) for x, y in star()]
    ring = sorted(c, key=lambda p: math.atan2(p[1] - 48, p[0] - 66))
    return path(c, "", True) + path(ring, "late thin", True) + "".join(dot(x, y, "pen", 2) for x, y in c)


def _coins():
    return "".join(dot(30 + 18 * k, 82 - 12 * j, "pen" if k == 2 else "", 3) for k in range(5) for j in range(math.comb(4, k))) + path([(30 + 18 * k, 82 - 12 * (math.comb(4, k) - 1)) for k in range(5)], "late thin")


def _halves():
    s = 80
    return box(26, 6, s, s) + "".join(box(26 + s * x, 6 + s * y, s * w, s * h, "late fill" if k == 0 else "thin") for k, (x, y, w, h) in enumerate(halves()))


def _stairs():
    s, x, y = 15, 28, 10
    return "".join(dot(x + s * i, y + 4 * s + 6 - s * j, "" if j <= i - 1 else "late pen", 3) for i in range(6) for j in range(5))


def _pythagoras():
    u, x, y = 8.0, 48.0, 58.0   # a 3, 4, 5 triangle, right angle at (x, y)
    a, b = (x + 4 * u, y), (x, y - 3 * u)
    return path([(x, y), a, b], "pen", True) + box(x, y, 4 * u, 4 * u) + box(x - 3 * u, y - 3 * u, 3 * u, 3 * u) + path([a, b, (b[0] + 3 * u, b[1] - 4 * u), (a[0] + 3 * u, a[1] - 4 * u)], "late", True)


def _tap():
    p = [(66 + x, 46 - y) for x, y in lemniscate(38)]
    k = 14
    return path(p, "", True) + line((28, 46), p[k], "late thin") + line((104, 46), p[k], "late thin") + dot(28, 46, "pen", 3) + dot(104, 46, "pen", 3) + dot(*p[k], "late", 2)


def _thales():
    r, cx, cy = 52, 66, 72
    p = arc(cx, cy, r, 62, 62, 1)[0]
    return path(arc(cx, cy, r, 0, 180)) + path([(cx - r, cy), p, (cx + r, cy)], "pen", True) + path([(cx - r, cy), arc(cx, cy, r, 118, 118, 1)[0], (cx + r, cy)], "late thin")


def _arch():
    s, x, y = 60, 36, 74   # both arcs have the opening as their radius
    return path(arc(x, y, s, 0, 60)) + path(arc(x + s, y, s, 180, 120)) + line((x, y), (x + s, y)) + path([(x, y), (x + s / 2, y - s * math.sqrt(3) / 2), (x + s, y)], "late thin") + dot(x, y, "pen") + dot(x + s, y, "pen")


def _euler():
    s, d, x, y = 46, 20, 33, 30
    f = [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]
    b = [(px + d, py - d) for px, py in f]
    return path(f, "", True) + path(b[:3], "") + line(f[0], b[0]) + line(f[1], b[1]) + line(f[2], b[2]) + path([b[2], b[3], b[0]], "late thin") + line(b[3], f[3], "late thin") + "".join(dot(*p, "pen", 2) for p in f + b[:3])


def _fibonacci():
    u, x, y = 9.5, 4, 8   # 8, 5, 3, 2, 1, 1 fill a 13 by 8 rectangle
    cells = [(0, 0, 8), (8, 0, 5), (10, 5, 3), (8, 6, 2), (8, 5, 1), (9, 5, 1)]
    turns = [(8, 8, 180, 90), (8, 5, 90, 0), (10, 5, 0, -90), (10, 6, -90, -180), (9, 6, 180, 90), (9, 6, 90, 0)]
    return "".join(box(x + u * a, y + u * b, u * s, u * s, "thin") for a, b, s in cells) + "".join(path(arc(x + u * cx, y + u * cy, u * s, a, b, 24), "late") for (_, _, s), (cx, cy, a, b) in zip(cells, turns))


FIGURES = {
    "recorde": (_recorde, "Robert Recorde drew the first equals sign in 1557: two parallel lines, because no two things can be more equal."),
    "square": (_square, "(a + b)² = a² + 2ab + b². The two rectangles are the part that gets forgotten."),
    "mirror": (_mirror, "eˣ and ln x. Each one undoes the other, so each is the other’s mirror image."),
    "gnomon": (_gnomon, "1 + 3 + 5 + 7 = 4². Each odd number wraps around the square before it."),
    "heptagon": (_heptagon, "Seven sides, like seven days. It’s the first regular shape that a compass and an unmarked ruler can’t draw."),
    "coins": (_coins, "Toss four coins. There are 1, 4, 6, 4 and 1 ways to get 0, 1, 2, 3 or 4 heads."),
    "halves": (_halves, "½ + ¼ + ⅛ + … = 1. Half of what is left, again and again, fills the square."),
    "stairs": (_stairs, "1 + 2 + 3 + 4 + 5 is half of 5 × 6. The other half is the same stairs, upside down."),
    "pythagoras": (_pythagoras, "3² + 4² = 5². The two smaller squares hold exactly as much as the large one."),
    "tap": (_tap, "Two points, like a double tap. From anywhere on the curve, the distances to them multiply to the same number."),
    "thales": (_thales, "Every angle that stands in a half circle is a right angle. The first proof is credited to Thales."),
    "arch": (_arch, "A pointed arch is Euclid’s first drawing: two circles, and a triangle with three equal sides."),
    "euler": (_euler, "8 corners − 12 edges + 6 faces = 2. Euler: so it is for every solid without a hole or a dent."),
    "fibonacci": (_fibonacci, "1, 1, 2, 3, 5, 8. Each square is as wide as the two before it together."),
}


def figure(name):
    draw, says = FIGURES[name]
    says = html.escape(says)
    return f'<figure class="fig" tabindex="0" data-nojargon><svg viewBox="0 0 {W} {H}" role="img" aria-label="{says}">{draw()}</svg><figcaption aria-hidden="true">{says}</figcaption></figure>'
