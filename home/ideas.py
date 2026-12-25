"""An equation and a picture for a suggestion on the menu. find(title) or IDEAS[id] gives one, and None when nothing fits: never a picture of something else.

  shown(id)      {"eq": MathML, "svg", "says"} for the page

Each idea uses small numbers of its own, never the student's problem. \\k{...} in the equation is the piece that is gold in the picture too.
Whatever is drawn is also written down in Pic.claims, so tests/test.py Ideas can work it out again:
  ("on", f, x, y)  the point is on the curve     ("area", f, a, b, value)     ("slope", f, x, m)     ("fact", LaTeX)  read by algebra/lines.py
  ("same", a, b)   two values worked out in different ways
"""
import math
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "facet"))
import tex  # noqa: E402

GOLD, INK, DIM, BLUE = "#f0cb7e", "#f3eee2", "#9a9db8", "#8fb8ef"
W, H = 260, 150


class Pic:
    def __init__(self, x0=0, x1=W, y0=0, y1=H):
        """A drawing in units of its own, y upward."""
        self.box, self.out, self.claims = (x0, x1, y0, y1), [], []

    def at(self, x, y):
        x0, x1, y0, y1 = self.box
        return round(14 + (x - x0) / (x1 - x0) * (W - 28), 1), round(H - 14 - (y - y0) / (y1 - y0) * (H - 28), 1)

    def line(self, *points, color=INK, width=2, dash="", fill="none", close=False):
        d = "M" + "L".join(f"{a} {b}" for a, b in (self.at(*p) for p in points)) + ("Z" if close else "")
        self.out.append(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
        return self

    def rect(self, x0, y0, x1, y1, color=INK, fill="none", width=2):
        return self.line((x0, y0), (x1, y0), (x1, y1), (x0, y1), color=color, fill=fill, width=width, close=True)

    def ring(self, x, y, r, color=INK, fill="none", width=2):
        """r is in pixels, so a circle stays round."""
        a, b = self.at(x, y)
        self.out.append(f'<circle cx="{a}" cy="{b}" r="{r}" fill="{fill}" stroke="{color}" stroke-width="{width}"/>')
        return self

    def spot(self, x, y, color=INK, r=4):
        return self.ring(x, y, r, color, color, 0)

    def text(self, x, y, words, color=INK, dx=0, dy=0, anchor="middle", size=13):
        a, b = self.at(x, y)
        self.out.append(f'<text x="{round(a + dx, 1)}" y="{round(b + dy + size * .35, 1)}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{escape(str(words))}</text>')
        return self

    def axes(self):
        x0, x1, y0, y1 = self.box
        if y0 <= 0 <= y1: self.line((x0, 0), (x1, 0), color=DIM, width=1)
        if x0 <= 0 <= x1: self.line((0, y0), (0, y1), color=DIM, width=1)
        return self

    def curve(self, f, a=None, b=None, color=INK, width=2, dash=""):
        x0, x1, y0, y1 = self.box
        a, b = x0 if a is None else a, x1 if b is None else b
        points = [(x, f(x)) for x in (a + (b - a) * i / 80 for i in range(81))]
        return self.line(*[p for p in points if y0 - 1e-9 <= p[1] <= y1 + 1e-9], color=color, width=width, dash=dash)

    def point(self, f, x, y, label="", color=INK, dx=0, dy=-13):
        self.claims.append(("on", f, x, y))
        return self.spot(x, y, color).text(x, y, label, color, dx, dy)

    def shade(self, f, a, b, value, color=GOLD, over=None):
        """The area under f from a to b, down to 0 or to over."""
        self.claims.append(("area", (lambda x: f(x) - over(x)) if over else f, a, b, value))
        xs = [a + (b - a) * i / 60 for i in range(61)]
        return self.line(*[(x, f(x)) for x in xs], *[(x, over(x) if over else 0) for x in reversed(xs)], color=color, width=1, fill=color + "66", close=True)

    def tangent(self, f, x, m, reach, color=GOLD):
        self.claims.append(("slope", f, x, m))
        return self.line((x - reach, f(x) - m * reach), (x + reach, f(x) + m * reach), color=color)

    def same(self, *pairs):
        self.claims += [("same", a, b) for a, b in pairs]
        return self

    def fact(self, *lines):
        self.claims += [("fact", re.sub(r"\\frac(\d)(\d)", r"\\frac{\1}{\2}", t)) for t in lines]   # lines.py reads \frac12 as \frac{12}
        return self


IDEAS = {}


def idea(id_, eq, says):
    def keep(draw):
        IDEAS[id_] = {"eq": eq, "says": says, "draw": draw}
        return draw
    return keep


def dots(f, limit=None, n=8, top=2.2):
    """The first n terms of a list, as dots, with the line they lean on."""
    p = Pic(0, n + .5, 0, top).axes()
    if limit is not None: p.line((0, limit), (n + .5, limit), color=GOLD, dash="6 5")
    for k in range(1, n + 1): p.point(f, k, f(k))
    return p


def tiles(rows, gold=lambda r, c: False, size=16):
    """Rows of dots, centred. rows: how many in each."""
    p, wide = Pic(), max(rows)
    for r, n in enumerate(rows):
        for c in range(n):
            p.spot(W / 2 + (c - (wide - 1) / 2) * size * 1.5, H / 2 + ((len(rows) - 1) / 2 - r) * size * 1.4, GOLD if gold(r, c) else INK, 6)
    return p


def clock(p, n, x, marks, r=54, y=H / 2):
    """A clock with n numbers. marks: {number: color}"""
    p.ring(x, y, r, DIM, width=1.5)
    for k in range(n):
        a = math.pi / 2 - 2 * math.pi * k / n
        px, py = x + r * math.cos(a) * (W / (W - 28)), y + r * math.sin(a) * (H / (H - 28))
        p.ring(px, py, 9, marks.get(k, DIM), marks.get(k, "#14152a"), 1).text(px, py, k, "#14152a" if k in marks else INK, size=11)
    return p


def boxes(p, cells, y=H / 2, w=46, h=34, x=None):
    """A row of boxes with words. cells: [(words, color)]"""
    x = W / 2 - w * len(cells) / 2 if x is None else x
    for i, (words, color) in enumerate(cells):
        p.rect(x + i * w, y - h / 2, x + (i + 1) * w, y + h / 2, color, color + "33").text(x + (i + .5) * w, y, words, color)
    return p


# ---------- lists and sums ----------
@idea("sequence-limit", r"\lim_{n\to\infty}\left(1+\frac{1}{n}\right)=\k{1}", "Each dot is a term. They sink toward the gold line at height 1.")
def _(): return dots(lambda n: 1 + 1 / n, 1)


@idea("decreasing", r"\frac{1}{n}>\k{\frac{1}{n+1}}", "Every dot is lower than the one before it. After 1/2, the gold one is 1/3.")
def _():
    f = lambda n: 1 / n
    return dots(f, n=6, top=1.2).point(f, 2, 1 / 2, "1/2").point(f, 3, 1 / 3, "1/3", GOLD).fact(r"\frac{1}{2}>\frac{1}{3}")


@idea("monotone-bounded", r"a_n\ge a_{n+1}\ge\k{1}", "The dots only go down, and the gold floor at 1 stops them, so they must settle on a limit.")
def _():
    f = lambda n: 1 + 1 / n
    return dots(f, 1).line((0, .5), (8.5, .5), color="none").same(*[(max(f(k + 1), f(k)), f(k)) for k in range(1, 8)])


def halves(first, cells, whole):
    p, x = Pic(0, whole, 0, 1), 0
    for i in range(cells):
        w = first / 2 ** i
        p.rect(x, .42, x + w, .72, INK, INK + "22")
        if w > whole / 10: p.text(x + w / 2, .57, ["1", "½", "¼", "⅛"][i + (first < 1)])
        x += w
    return p.same((x, whole - first / 2 ** (cells - 1))).line((0, .3), (whole, .3), color=GOLD, width=3).text(whole / 2, .14, whole, GOLD)


@idea("series-sum", r"\frac12+\frac14+\frac18+\cdots=\k{1}", "Each piece fills half of what is left, so the running total closes in on 1.")
def _(): return halves(.5, 7, 1).fact(r"\frac12+\frac14+\frac18=1-\frac18")


@idea("geometric", r"1+\frac12+\frac14+\cdots=\frac{1}{1-\frac12}=\k{2}", "Each piece is half as long as the last. Together they reach length 2 and never pass it.")
def _(): return halves(1, 7, 2).fact(r"\frac{1}{1-\frac12}=2")


@idea("ratio-test", r"\left|\frac{a_{n+1}}{a_n}\right|=\k{\frac12}<1", "Each bar is 1/2 of the one before. Terms that shrink like that add up to something finite.")
def _():
    p = Pic(0, 7, 0, 1.15)
    for k in range(6): p.rect(k + .2, 0, k + .9, .5 ** k, GOLD if k == 1 else INK, (GOLD if k == 1 else INK) + "44")
    return p.text(.55, 1, "1", dy=-9).text(1.55, .5, "½", GOLD, dy=-10).same((.5 ** 3 / .5 ** 2, 1 / 2))


@idea("radius", r"\sum\frac{(x-3)^n}{2^n}:\quad|x-3|<\k{2}", "This series converges on the thick part. The center is 3. The gold length is the radius: 2 each way, from 1 to 5.")
def _():
    p = Pic(-.5, 6.5, -1, 1).line((-.5, 0), (6.5, 0), color=DIM, width=1.5).line((1, 0), (5, 0), width=5)
    for k in range(7): p.text(k, 0, k, dy=20)
    return p.ring(1, 0, 6, INK, "#14152a").ring(5, 0, 6, INK, "#14152a").spot(3, 0).line((3, .45), (5, .45), color=GOLD, width=3).text(4, .45, 2, GOLD, dy=-14).fact("|1-3|=2", "|5-3|=2")


@idea("taylor", r"\sqrt{x}\approx 2+\frac{x-\k{4}}{4}-\frac{(x-\k{4})^2}{64}", "A polynomial built at the gold point, x = 4, hugs the curve near there.")
def _():
    f, g = math.sqrt, lambda x: 2 + (x - 4) / 4 - (x - 4) ** 2 / 64
    p = Pic(0, 10, 0, 3.6).axes().curve(f).curve(g, color=BLUE, dash="6 5").point(g, 4, 2).point(f, 4, 2, "x = 4", GOLD, dy=18)
    p.claims.append(("slope", f, 4, 1 / 4))
    return p.text(9, 3, "√x", dy=-12).fact(r"\sqrt{4}=2")


@idea("maclaurin", r"e^x\approx\k{1+x+\frac{x^2}{2}}", "The gold polynomial starts out with the same height, slope and bend as the curve at 0.")
def _():
    f, g = math.exp, lambda x: 1 + x + x * x / 2
    p = Pic(-2.5, 1.7, 0, 5).axes().curve(f).curve(g, color=GOLD, dash="6 5").point(f, 0, 1).point(g, 0, 1).text(1.35, 4.4, "eˣ", dx=-14)
    p.claims += [("slope", f, 0, 1), ("slope", g, 0, 1)]
    return p


# ---------- change ----------
@idea("derivative-definition", r"\frac{f(1+h)-f(1)}{h}=\frac{\k{4-1}}{1}=3", "For f(x) = x² with h = 1, the line rises by the gold 3 over a run of 1. Shrink h and it turns into the tangent.")
def _():
    f = lambda x: x * x
    return Pic(-.4, 2.6, -.4, 5.4).axes().curve(f, 0, 2.3).line((.6, -.2), (2.3, 4.9), color=BLUE).line((1, 1), (2, 1), dash="4 4").line((2, 1), (2, 4), color=GOLD, width=3).point(f, 1, 1, "1", dx=-10, dy=-9).point(f, 2, 4, "4", dx=-12, dy=-6).text(2, 2.5, 3, GOLD, dx=12).fact(r"\frac{4-1}{1}=3", "(1+1)^2=4").same((1 + 3 * (.6 - 1), -.2), (1 + 3 * (2.3 - 1), 4.9))


@idea("power-rule", r"\frac{d}{dx}x^2=\k{2x}", "Let a square with side x grow a little. It gains two gold strips, each as long as x.")
def _():
    return Pic(0, 260, 0, 150).rect(80, 20, 160, 100).rect(160, 20, 174, 100, GOLD, GOLD + "66").rect(80, 100, 160, 114, GOLD, GOLD + "66").rect(160, 100, 174, 114, DIM).text(120, 60, "x²").text(120, 8, "x").text(68, 60, "x").text(188, 60, "x", GOLD).text(120, 126, "x", GOLD).fact(r"(3+0.1)^2-3^2=2\cdot3\cdot0.1+0.1^2")


@idea("product-rule", r"(uv)'=\k{u'v}+uv'", "uv is the area of the rectangle. When u grows, the gold strip is added; when v grows, the blue one.")
def _():
    return Pic(0, 260, 0, 150).rect(60, 24, 170, 94).rect(170, 24, 188, 94, GOLD, GOLD + "66").rect(60, 94, 170, 110, BLUE, BLUE + "66").text(115, 59, "uv").text(115, 11, "u").text(48, 59, "v").text(212, 59, "u′v", GOLD).text(115, 124, "uv′", BLUE).fact(r"(3+0.1)(4+0.2)-3\cdot4=0.1\cdot4+3\cdot0.2+0.1\cdot0.2")


@idea("quotient-rule", r"\frac{1\cdot2-1\cdot1}{2^2}=\k{\frac14}", "This is the slope of x/(x + 1) at x = 1, where top and bottom are 1 and 2 and both grow at rate 1. The gold tangent climbs 1 for every 4 across.")
def _():
    f = lambda x: x / (x + 1)
    return Pic(0, 4.2, 0, 1.2).axes().curve(f).tangent(f, 1, 1 / 4, 1).point(f, 1, 1 / 2, "slope ¼", GOLD, dy=20, dx=12).fact(r"\frac{(1+1)-1}{(1+1)^2}=\frac14")


@idea("chain-rule", r"\frac{d}{dx}(3x)^2=2(3x)\cdot\k{3}", "At x = 1 the inside grows 3 times as fast as x, and the square 6 times as fast as the inside. The rates multiply: 18.")
def _():
    p = Pic(0, 260, 0, 150)
    for x, t in ((34, "x"), (130, "3x"), (226, "(3x)²")): p.ring(x, 80, 22).text(x, 80, t)
    p.line((62, 80), (100, 80), color=GOLD, width=3).text(81, 96, "×3", GOLD).line((158, 80), (196, 80), width=3).text(177, 96, "×6").text(130, 26, "×18 altogether", DIM)
    p.claims.append(("slope", lambda x: (3 * x) ** 2, 1, 18))
    return p.fact(r"2(3\cdot1)=6", r"6\cdot3=18")


@idea("lhopital", r"\lim_{x\to0}\frac{\sin x}{x}=\lim_{x\to0}\frac{\cos x}{1}=\k{1}", "Both curves leave 0 with the same slope, so near 0 their heights are almost equal. Their ratio goes to 1.")
def _():
    f = lambda x: x
    p = Pic(-.3, 2.2, -.2, 1.7).axes().curve(f, 0, 1.6, color=BLUE).curve(math.sin, 0, 2.2).text(1.45, 1.55, "x", BLUE, dx=-12).text(2, .9, "sin x", dy=-12).point(math.sin, 0, 0, "", GOLD)
    p.claims += [("slope", math.sin, 0, 1), ("slope", f, 0, 1)]
    return p.fact(r"\frac{\cos(0)}{1}=1")


@idea("tangent-line", r"y=1+\k{2}(x-1)", "The line touches y = x² at x = 1 and has the curve’s slope there: the gold 2.")
def _():
    f = lambda x: x * x
    return Pic(-.8, 2.4, -.6, 4.4).axes().curve(f, -.8, 2.08).tangent(f, 1, 2, .8).point(f, 1, 1).text(1.8, 2.6, "slope 2", GOLD, dx=30)


@idea("trig-wave", r"y=\k{2}\sin(x)+1", "The middle of the wave is at 1. It climbs the gold 2 above that, up to 3, and falls as far below.")
def _():
    f = lambda x: 2 * math.sin(x) + 1
    return Pic(-.3, 6.6, -1.4, 3.6).axes().curve(f, 0, 6.6).line((0, 1), (6.6, 1), color=DIM, dash="5 5").line((math.pi / 2, 1), (math.pi / 2, 3), color=GOLD, width=3).point(f, math.pi / 2, 3).text(math.pi / 2, 2, 2, GOLD, dx=12).fact(r"2\sin(\frac{\pi}{2})+1=3")


# ---------- area ----------
@idea("ftc", r"\int_1^3 2x\,dx=3^2-1^2=\k{8}", "The gold area under y = 2x is 8. An antiderivative, x², gets it from the two ends alone.")
def _():
    f = lambda x: 2 * x
    return Pic(-.2, 4, -.6, 7.4).axes().shade(f, 1, 3, 8).curve(f, 0, 3.6).text(2.2, 1.8, 8, "#fff", size=16).text(1, 0, 1, dy=11).text(3, 0, 3, dy=11).fact("3^2-1^2=8")


@idea("integral-end", r"\frac{d}{dx}\int_0^x t^2\,dt=\k{x^2}", "Move the right end a little. The area gains a thin strip, and its height is the gold x².")
def _():
    f = lambda t: t * t
    return Pic(-.2, 2.6, -.5, 5).axes().shade(f, 0, 1.6, 1.6 ** 3 / 3, BLUE).shade(f, 1.6, 1.75, (1.75 ** 3 - 1.6 ** 3) / 3).curve(f, 0, 2.2).text(1.6, 0, "x", dy=11).text(1.75, 1.4, "height x²", GOLD, dx=8, anchor="start")


@idea("u-sub", r"\int_0^1(x^2+1)\,2x\,dx=\int_1^2\k{u}\,du", "With u = x² + 1 the area is under the plain gold line, from u = 1 to 2.")
def _():
    f = lambda u: u
    p = Pic(-.1, 2.6, -.35, 2.5).axes().shade(f, 1, 2, 3 / 2, BLUE).curve(f, 0, 2.4, color=GOLD).text(1.5, .7, "3/2").text(1, 0, 1, dy=11).text(2, 0, 2, dy=11).text(2.2, 2.2, "u", GOLD, dx=-12, dy=-7)
    p.claims.append(("area", lambda x: 2 * x * (x * x + 1), 0, 1, 3 / 2))
    return p.fact("0^2+1=1", "1^2+1=2")


@idea("by-parts", r"\int u\,dv=uv-\k{\int v\,du}", "The box has area uv. Take away the gold part under the curve and the blue part is left.")
def _():
    f = lambda u: u * u
    return Pic(-.7, 1.7, -.16, 1.1).shade(f, 0, 1, 1 / 3).shade(lambda u: 1, 0, 1, 2 / 3, BLUE, over=f).rect(0, 0, 1, 1).text(.78, .2, "∫v du", dx=-2).text(.36, .66, "∫u dv").text(.5, 0, "u", dy=11).text(0, .5, "v", dx=-11).fact(r"1\cdot1-\frac13=\frac23")


@idea("polar-area", r"\frac12\int_0^{\pi/2}\k{2}^2\,d\theta=\pi", "A quarter of a circle with the gold radius 2: thin wedges, each ½r² dθ, add up to π.")
def _():
    p = Pic()
    arc = [(80 + 110 * math.cos(math.pi / 2 * i / 40), 16 + 110 * math.sin(math.pi / 2 * i / 40)) for i in range(41)]
    p.line((80, 16), *arc, color=BLUE, fill=BLUE + "33", close=True)
    for i in (10, 20, 30): p.line((80, 16), arc[i], color=DIM, width=1)
    p.claims.append(("area", lambda t: 2 ** 2 / 2, 0, math.pi / 2, math.pi))
    return p.line((80, 16), (190, 16), color=GOLD, width=4).text(135, 4, 2, GOLD)


# ---------- algebra ----------
def area_model(a, b, gold):
    p = Pic(0, 260, 0, 150).rect(70, 50, 140, 120).rect(140, 50, 140 + 22 * b, 120).rect(70, 50 - 16 * a, 140, 50).rect(140, 50 - 16 * a, 140 + 22 * b, 50, GOLD, GOLD + "55")
    return p.text(105, 85, "x²").text(140 + 11 * b, 85, f"{b}x").text(105, 50 - 8 * a, f"{a}x").text(140 + 11 * b, 50 - 8 * a, gold, GOLD).text(105, 132, "x").text(140 + 11 * b, 132, b).text(58, 85, "x").text(58, 50 - 8 * a, a)


@idea("factor-pairs", r"x^2+5x+\k{6}=(x+2)(x+3)", "The sides are x + 3 and x + 2. The two strips make 5x, and the gold corner is 2 · 3 = 6.")
def _(): return area_model(2, 3, 6).fact(r"2\cdot3=6", "2+3=5").same(*[(x * x + 5 * x + 6, (x + 2) * (x + 3)) for x in (-4, 1, 7)])


@idea("complete-square", r"x^2+6x+\k{9}=(x+3)^2", "Split 6x into two strips of 3x. The gold corner that makes it a full square is 3 · 3 = 9.")
def _():
    p = Pic(0, 260, 0, 150).rect(75, 48, 150, 123).rect(150, 48, 190, 123).rect(75, 8, 150, 48).rect(150, 8, 190, 48, GOLD, GOLD + "55")
    return p.text(112, 85, "x²").text(170, 85, "3x").text(112, 28, "3x").text(170, 28, 9, GOLD).text(112, 134, "x").text(170, 134, 3).text(63, 85, "x").text(63, 28, 3).fact(r"3\cdot3=9", "3+3=6").same(*[(x * x + 6 * x + 9, (x + 3) ** 2) for x in (-4, 1, 7)])


@idea("quadratic-formula", r"x^2-4x+3=0:\quad x=2\pm\k{1}", "The answers sit the same gold distance, 1, on each side of the middle, x = 2.")
def _():
    f = lambda x: x * x - 4 * x + 3
    return Pic(-.4, 4.4, -1.6, 3.4).axes().line((2, -1.6), (2, 3.4), color=DIM, dash="5 5").curve(f).line((2, 0), (3, 0), color=GOLD, width=4).point(f, 1, 0, 1, dx=-9, dy=12).point(f, 3, 0, 3, dx=9, dy=12).text(2.5, 0, 1, GOLD, dy=-11).fact(r"\frac{4+\sqrt{16-12}}{2}=2+1", r"\frac{4-\sqrt{16-12}}{2}=2-1")


@idea("discriminant", r"x^2-4x+4:\quad b^2-4ac=\k{0}", "When b² − 4ac is 0, the curve only touches the axis: one answer, at the gold point x = 2.")
def _():
    f = lambda x: x * x - 4 * x + 4
    return Pic(-.4, 4.4, -.8, 4.4).axes().curve(f).point(f, 2, 0, "x = 2", GOLD, dy=-16).fact(r"(-4)^2-4\cdot1\cdot4=0")


@idea("inequality", r"(x-1)(x-4)<0:\ \k{1<x<4}", "Below 0 means under the axis. That happens on the gold stretch, between 1 and 4.")
def _():
    f = lambda x: (x - 1) * (x - 4)
    return Pic(-.3, 5.3, -2.8, 4.4).axes().curve(f).line((1, 0), (4, 0), color=GOLD, width=5).point(f, 1, 0, 1, dx=-9, dy=12).point(f, 4, 0, 4, dx=9, dy=12).fact("(2-1)(2-4)<0", "(5-1)(5-4)>0", "(0-1)(0-4)>0")


@idea("system", r"\begin{cases}x+y=4\\x-y=2\end{cases}\k{(3,1)}", "Each line holds the points that fit one equation. Only the gold point is on both.")
def _():
    f, g = lambda x: 4 - x, lambda x: x - 2
    return Pic(-.5, 5, -.8, 4.4).axes().curve(f).curve(g, color=BLUE).point(f, 3, 1).point(g, 3, 1, "(3, 1)", GOLD, dx=30, dy=0).fact("3+1=4", "3-1=2")


@idea("isolate", r"2x+3=11:\quad x=\k{4}", "Both bars are 11 long. Take 3 off each, then split the 8 that is left into two equal parts: 4 each.")
def _():
    p, u = Pic(0, 260, 0, 150), 20
    for x, w, t, c in ((20, 4, "x", GOLD), (100, 4, "x", GOLD), (180, 3, "3", INK)): p.rect(x, 82, x + w * u, 116, c, c + "33").text(x + w * u / 2, 99, t, c)
    return p.rect(20, 36, 240, 70, INK, INK + "22").text(130, 53, 11).fact(r"2\cdot4+3=11", "11-3=8", r"8/2=4").same((4 + 4 + 3, (240 - 20) / u))


@idea("exponents", r"2^3\cdot2^2=2^{\k{5}}", "Three 2s times two 2s is five 2s in a row, so the exponents add: 3 + 2 = 5.")
def _(): return boxes(Pic(), [(2, INK)] * 3 + [(2, BLUE)] * 2, y=88, w=40).line((30, 58), (230, 58), color=GOLD, width=3).text(130, 42, 5, GOLD).fact(r"2^3\cdot2^2=2^5", "3+2=5")


@idea("roots", r"\sqrt{9}=\k{3}", "A square with area 9 has a side of 3. Taking the root gets the gold side back from the area.")
def _():
    p = tiles([3, 3, 3], size=22)
    return p.line((88, 14), (172, 14), color=GOLD, width=3).text(186, 14, 3, GOLD).fact(r"3^2=9", r"\sqrt{9}=3").same((sum("circle" in s for s in p.out), 9))


@idea("fractions", r"\frac12+\frac13=\frac{3}{\k{6}}+\frac26=\frac56", "Cut both into the same size of piece, gold sixths. Then the pieces can be counted: 3 and 2 make 5.")
def _():
    p = Pic(0, 6, 0, 3)
    for i in range(6): p.rect(i, 1, i + 1, 2, GOLD, INK + "44" if i < 3 else BLUE + "66" if i < 5 else "none")
    return p.text(1.5, 2.35, "½").text(4, 2.35, "⅓", BLUE).text(3, .6, "sixths", GOLD).fact(r"\frac12+\frac13=\frac36+\frac26", r"\frac36+\frac26=\frac56", "3+2=5")


@idea("distribute", r"3(x+2)=3x+\k{6}", "Three rows of x + 2. The 3 multiplies both parts, so the gold part is 3 · 2 = 6.")
def _():
    p = Pic(0, 260, 0, 150)
    for r in range(3): p.rect(50, 24 + 32 * r, 150, 50 + 32 * r).text(100, 37 + 32 * r, "x").rect(156, 24 + 32 * r, 210, 50 + 32 * r, GOLD, GOLD + "44").text(183, 37 + 32 * r, 2, GOLD)
    return p.fact(r"3\cdot2=6").same(*[(3 * (x + 2), 3 * x + 6) for x in (-4, 1, 7)])


@idea("compose", r"f(\k{g(3)})=f(4)=8", "Here g adds 1 and f doubles. The inside goes first: 3 becomes the gold 4, and 4 becomes 8.")
def _():
    p = Pic(0, 260, 0, 150)
    for x, t, c in ((30, 3, INK), (130, 4, GOLD), (230, 8, INK)): p.ring(x, 75, 20, c).text(x, 75, t, c, size=16)
    return p.line((56, 75), (104, 75)).text(80, 92, "g: + 1").line((156, 75), (204, 75)).text(180, 92, "f: × 2").fact("3+1=4", r"2\cdot4=8")


@idea("inverse", r"f(x)=2x,\quad f^{-1}(x)=\k{\frac{x}{2}}", "The inverse swaps input and output, so its gold graph is the mirror image across y = x: (1, 2) turns into (2, 1).")
def _():
    f, g = lambda x: 2 * x, lambda x: x / 2
    return Pic(-.8, 4.6, -.4, 3).axes().curve(f, 0, 1.5).curve(g, 0, 4.4, color=GOLD).curve(lambda x: x, 0, 3, color=DIM, dash="5 5").point(f, 1, 2, "(1, 2)", dx=-24, dy=0).point(g, 2, 1, "(2, 1)", GOLD, dx=22, dy=12)


@idea("exponential", r"y=\k{2}^x", "One step to the right multiplies the height by the gold 2: 1, 2, 4, 8.")
def _():
    f, p = lambda x: 2 ** x, Pic(-.6, 3.6, 0, 9.4).axes()
    for x in range(4): p.point(f, x, 2 ** x, 2 ** x, dx=-10, dy=-8)
    return p.curve(f, -.6, 3.2).line((2, 4), (3, 4), color=DIM, dash="4 4").line((3, 4), (3, 8), color=GOLD, width=3).text(3, 6, "×2", GOLD, dx=15)


@idea("decay", r"N=8\left(\frac12\right)^{t/\k{3}}", "Every gold 3 hours, half is left: 8, 4, 2, 1.")
def _():
    f, p = lambda t: 8 * .5 ** (t / 3), Pic(-.6, 10.4, -1.2, 9.4).axes()
    for t, n in ((0, 8), (3, 4), (6, 2), (9, 1)): p.point(f, t, n, n, dx=9, dy=-9)
    return p.curve(f, 0, 10.4).line((0, 0), (3, 0), color=GOLD, width=4).text(1.5, 0, 3, GOLD, dy=11)


@idea("conjugate", r"(3-\sqrt5)(3\k{+}\sqrt5)=4", "With opposite signs the two middle parts cancel, and so do the roots: only 9 − 5 is left.")
def _():
    p = Pic(0, 260, 0, 150)
    for x, y, t, c in ((70, 60, "9", INK), (150, 60, "+3√5", GOLD), (70, 26, "−3√5", INK), (150, 26, "−5", INK)): p.rect(x, y, x + 80, y + 34, c, c + "22").text(x + 40, y + 17, t, c)
    return p.text(110, 106, 3).text(190, 106, "+√5", GOLD).text(50, 77, 3).text(46, 43, "−√5").fact(r"(3-\sqrt{5})(3+\sqrt{5})=4", "9-5=4", r"\sqrt{5}\cdot\sqrt{5}=5")


@idea("log-rules", r"\log_2(2\cdot4)=1+\k{2}=3", "A log counts doublings. 2 is one doubling and 4 is the gold two, so 2 · 4 = 8 is three.")
def _():
    p = Pic(-.4, 3.4, -1, 1).line((0, 0), (3, 0), color=DIM)
    for k in range(4): p.spot(k, 0).text(k, 0, 2 ** k, dy=19)
    return p.line((0, .4), (1, .4), width=3).text(.5, .4, 1, dy=-13).line((1, .4), (3, .4), color=GOLD, width=3).text(2, .4, 2, GOLD, dy=-13).fact(r"\log_2(8)=3", r"\log_2(2)=1", r"\log_2(4)=2", r"2\cdot4=8")


@idea("pythagorean", r"\cos^2\theta+\k{\sin}^2\theta=1", "On a circle with radius 1, the point (0.6, 0.8) is cos θ across and the gold sin θ up: 0.36 + 0.64 = 1.")
def _():
    x, y, r = 130, 18, 108
    arc = [(x - 60 + r * math.cos(math.pi / 2 * i / 40), y + r * math.sin(math.pi / 2 * i / 40)) for i in range(41)]
    q = (x - 60 + .6 * r, y + .8 * r)
    return Pic().line(*arc, color=DIM).line((x - 60, y), q).line((x - 60, y), (q[0], y), color=BLUE, width=3).line((q[0], y), q, color=GOLD, width=3).text(x - 60 + .3 * r, y, 0.6, BLUE, dy=12).text(q[0], y + .4 * r, 0.8, GOLD, dx=16).text(x - 60 + .3 * r, y + .4 * r, 1, dx=-9, dy=-7).fact("0.6^2=0.36", "0.8^2=0.64", "0.36+0.64=1")


# ---------- logic and sets ----------
@idea("implication", r"(p\to q)\equiv(\lnot p\lor q)", "Only one row breaks the promise: p is true and q is false. That is the gold F.")
def _():
    p = Pic(0, 260, 0, 150)
    for i, row in enumerate([("p", "q", "p → q"), *[("FT"[a], "FT"[b], "FT"[not a or b]) for a in (1, 0) for b in (1, 0)]]):
        for x, t in zip((60, 110, 185), row): p.text(x, 130 - 26 * i, t, GOLD if x == 185 and t == "F" else DIM if not i else INK, size=15)
    for a in (0, 1):
        for b in (0, 1): p.same((int(not a or b), int(a <= b)))
    return p.line((30, 118), (230, 118), color=DIM, width=1)


@idea("contrapositive", r"(p\to q)\equiv(\k{\lnot q}\to\lnot p)", "p lies inside q. Anything in the gold region, outside q, is outside p too.")
def _():
    p = Pic(0, 260, 0, 150).rect(30, 4, 230, 146, GOLD, GOLD + "33").ring(130, 75, 52, INK, "#14152a").ring(130, 66, 24, BLUE, BLUE + "33")
    return p.text(130, 66, "p", BLUE).text(130, 110, "q").text(54, 24, "¬q", GOLD).same(*[(int(not a or b), int(b or not a)) for a in (0, 1) for b in (0, 1)])


@idea("de-morgan", r"\lnot(p\lor q)\equiv\k{\lnot p\land\lnot q}", "Not in “p or q” is the gold region: outside p and also outside q.")
def _():
    p = Pic(0, 260, 0, 150).rect(30, 4, 230, 146, GOLD, GOLD + "33").ring(105, 75, 42, INK, "#14152a").ring(155, 75, 42, INK, "#14152a").ring(105, 75, 42)
    return p.text(88, 75, "p").text(172, 75, "q").same(*[(int(not (a or b)), int(not a and not b)) for a in (0, 1) for b in (0, 1)])


@idea("set-builder", r"\{x\in\mathbb{Z}\mid \k{x^2<5}\}", "The rule after the bar decides who gets in. The gold integers pass it. 3 doesn’t, because 9 isn’t less than 5.")
def _():
    p = Pic(-4.5, 4.5, -1, 1).line((-4.5, 0), (4.5, 0), color=DIM, width=1.5)
    for k in range(-4, 5): p.spot(k, 0, GOLD if k * k < 5 else DIM, 6).text(k, 0, str(k).replace("-", "−"), GOLD if k * k < 5 else DIM, dy=20)
    return p.fact("2^2<5", "3^2>5", "3^2=9").same((sum(k * k < 5 for k in range(-99, 99)), 5))


@idea("subset", r"\k{\{2,4\}}\subseteq\{1,2,3,4\}", "Everything in the gold set is also in the larger one.")
def _():
    p = Pic(0, 260, 0, 150).ring(130, 75, 64).ring(148, 75, 32, GOLD, GOLD + "33").same((len({2, 4} - {1, 2, 3, 4}), 0))
    return p.text(138, 86, 2, GOLD).text(158, 64, 4, GOLD).text(84, 92, 1).text(88, 54, 3)


@idea("union-intersection", r"\{1,2,3\}\cap\{3,4\}=\k{\{3\}}", "“And” keeps only what is in both circles: the gold 3. “Or” would keep all four numbers.")
def _():
    p = Pic(0, 260, 0, 150).ring(102, 75, 48).ring(162, 75, 48, BLUE)
    return p.text(132, 75, 3, GOLD, size=18).text(78, 90, 1).text(82, 56, 2).text(182, 75, 4, BLUE).same((sorted({1, 2, 3} & {3, 4}), [3]), (len({1, 2, 3} | {3, 4}), 4))


# ---------- whole numbers and clocks ----------
@idea("divides", r"3\mid12\ \text{because}\ 12=3\cdot\k{4}", "12 dots fill 3 full rows of 4, with none left over.")
def _():
    p = tiles([4, 4, 4], gold=lambda r, c: r == 0)
    return p.fact(r"12=3\cdot4").same((sum("circle" in s for s in p.out), 12))


@idea("division", r"17=3\cdot5+\k{2}", "17 dots make 3 full rows of 5. The gold 2 are left over, fewer than a row.")
def _():
    p = tiles([5, 5, 5, 2], gold=lambda r, c: r == 3)
    return p.fact(r"17=3\cdot5+2", "2<5").same((sum("circle" in s for s in p.out), 17))


@idea("gcd", r"\gcd(12,8)=\k{4}", "The largest square tile that covers a 12 by 8 floor exactly has the gold side 4.")
def _():
    p, u = Pic(0, 260, 0, 150), 14
    for a in range(3):
        for b in range(2): p.rect(40 + 4 * u * a, 14 + 4 * u * b, 40 + 4 * u * (a + 1), 14 + 4 * u * (b + 1), GOLD if (a, b) == (0, 1) else INK, (GOLD if (a, b) == (0, 1) else INK) + "33")
    return p.text(68, 98, "4 × 4", GOLD).text(124, 138, 12).text(220, 70, 8).same((math.gcd(12, 8), 4), (3 * 4, 12), (2 * 4, 8))


@idea("prime-factors", r"12=\k{2}^2\cdot3", "Keep splitting until nothing splits. The ends of the branches are the primes: the gold 2 twice, and 3 once.")
def _():
    p = Pic(0, 260, 0, 150)
    for a, b in (((110, 130), (70, 80)), ((110, 130), (160, 80)), ((70, 80), (40, 26)), ((70, 80), (100, 26))): p.line(a, b, color=DIM)
    for x, y, n, c in ((110, 130, 12, INK), (70, 80, 4, INK), (160, 80, 3, INK), (40, 26, 2, GOLD), (100, 26, 2, GOLD)): p.ring(x, y, 14, c, "#14152a").text(x, y, n, c)
    return p.fact(r"12=4\cdot3", r"4=2\cdot2", r"12=2^2\cdot3")


@idea("congruence", r"17\equiv\k{5}\pmod{12}", "Count 17 hours from 0 on a clock with 12 numbers: once around, and you stop at the gold 5.")
def _(): return clock(Pic(), 12, 130, {17 % 12: GOLD}).text(130, 75, "17").same((17 % 12, 5))


@idea("residue-class", r"[\k{2}]_5=\{\ldots,-3,2,7,12,\ldots\}", "All of these land on the gold 2 of a clock with 5 numbers.")
def _(): return clock(Pic(), 5, 80, {2: GOLD}).text(200, 100, "−3, 2, 7, 12", size=14).text(200, 60, "all stop at 2", GOLD).same(*[(k % 5, 2) for k in (-3, 2, 7, 12)])


@idea("mod-arithmetic", r"9+5\equiv\k{2}\pmod{12}", "Start at 9 and go on 5 hours. You pass 12, which is 0 here, and stop at the gold 2.")
def _(): return clock(Pic(), 12, 130, {9: INK, (9 + 5) % 12: GOLD}).text(130, 75, "+5").same(((9 + 5) % 12, 2), (12 % 12, 0))


@idea("inverse-mod", r"3\cdot\k{5}\equiv1\pmod7", "5 steps of 3 on a clock with 7 numbers end at 1, so the gold 5 undoes multiplying by 3.")
def _():
    p = clock(Pic(), 7, 80, {1: GOLD})
    for i in range(1, 6): p.text(186, 142 - 23 * i, f"{i} · 3 → {3 * i % 7}", GOLD if i == 5 else INK).same(((3 * i) % 7 == 1, i == 5))
    return p


@idea("crt", r"\k{8}\leftrightarrow(2\bmod3,\ 3\bmod5)", "8 stops at 2 on the clock with 3 numbers and at 3 on the one with 5. From 0 to 14, only 8 does both.")
def _(): return clock(clock(Pic(), 3, 70, {8 % 3: GOLD}, 42), 5, 190, {8 % 5: GOLD}, 42).same((8 % 3, 2), (8 % 5, 3), ([n for n in range(15) if n % 3 == 2 and n % 5 == 3], [8]))


@idea("euler", r"3^{\k{4}}\equiv1\pmod{10}", "The last digits of the powers of 3 are 3, 9, 7, 1. After the gold 4 steps they are back at 1.")
def _():
    last = [3 ** k % 10 for k in range(1, 5)]
    p = boxes(Pic(), [(n, GOLD if i == 3 else INK) for i, n in enumerate(last)], w=50)
    for i in range(4): p.text(55 + 50 * i, 112, f"3{'¹²³⁴'[i]}", GOLD if i == 3 else DIM)
    return p.same((last, [3, 9, 7, 1]), (sum(math.gcd(k, 10) == 1 for k in range(1, 11)), 4))


@idea("counting-on", r"4+\k{3}=7", "Start at 4 and count on 3 more: 5, 6, 7.")
def _():
    p = Pic(-.4, 8.4, -1, 1).line((0, 0), (8, 0), color=DIM)
    for k in range(9): p.spot(k, 0, GOLD if 4 < k < 8 else INK).text(k, 0, k, GOLD if 4 < k < 8 else INK, dy=19)
    return p.line((4, .4), (7, .4), color=GOLD, width=3).text(5.5, .4, "+3", GOLD, dy=-13).fact("4+3=7")


@idea("squaring", r"\k{4}^2=4\cdot4=16", "A square with the gold side 4 holds 4 rows of 4: 16 dots.")
def _():
    p = tiles([4, 4, 4, 4], gold=lambda r, c: r == 0)
    return p.fact(r"4^2=16").same((sum("circle" in s for s in p.out), 16))


# Words in a title, most telling first. The first that fits wins, so a narrow idea stands above a broad one.
WORDS = [("radius", r"(radius|interval) of convergence|power series"), ("ratio-test", r"ratio test"), ("maclaurin", r"maclaurin"), ("taylor", r"taylor"), ("geometric", r"geometric (series|sum)"),
         ("integral-end", r"derivative of (an|the) integral|d/dx (of )?∫|ftc part 1"), ("by-parts", r"(integration )?by parts"), ("u-sub", r"u-?sub(stitution)?|substitution in an integral"), ("polar-area", r"polar area|area in polar"),
         ("lhopital", r"l.?h[oô]s?pital"), ("chain-rule", r"chain rule"), ("product-rule", r"(the )?product rule( (of|for) differentiation)?"), ("quotient-rule", r"quotient rule"), ("power-rule", r"power rule"), ("tangent-line", r"tangent lines?"), ("derivative-definition", r"(definition of the|limit definition of the) derivative|difference quotient"),
         ("ftc", r"fundamental theorem of calculus|definite integrals?"), ("decreasing", r"decreasing( sequences?)?"), ("sequence-limit", r"limits? of (a )?sequences?|sequence limits?"), ("series-sum", r"infinite series|partial sums?"),
         ("complete-square", r"complet(e|ing) (a|the) square"), ("discriminant", r"discriminant|count real roots"), ("quadratic-formula", r"quadratic formula"), ("inequality", r"quadratic inequalit(y|ies)|test the intervals"), ("factor-pairs", r"factor(ing)? (a )?quadratics?"),
         ("conjugate", r"(radical |use a )conjugates?"), ("decay", r"(exponential )?decay|half-li(fe|ves)"), ("log-rules", r"log(arithm)?s? (rules|laws|identit(y|ies))|logarithmic identities|open and combine logs"), ("exponential", r"exponential (functions?|rules|growth)( basics)?|read exponential rules"),
         ("inverse", r"inverse functions?"), ("compose", r"compose two functions|(function )?composition"), ("exponents", r"exponent rules|laws of exponents"), ("roots", r"square roots?|working with square roots"), ("fractions", r"(adding |working with )?fractions"),
         ("distribute", r"distribut(e|ing)( and collecting)?|distributive law|expand and collect"), ("system", r"elimination|systems? of (linear )?equations"), ("isolate", r"isolat(ion|ing a variable)|linear equations?"),
         ("contrapositive", r"contrapositive"), ("implication", r"truth tables?( for p → q\b.*)?|implications?|conditional statements?"), ("de-morgan", r"de ?morgan.?s? laws?"), ("set-builder", r"set-?builder( notation)?"), ("subset", r"subsets?"), ("union-intersection", r"unions? and intersections?|venn diagrams?"),
         ("euler", r"euler.?s theorem"), ("crt", r"chinese remainder( theorem)?"), ("inverse-mod", r"modular inverses?|inverses? mod( n)?"), ("residue-class", r"residue class(es)?"), ("congruence", r"congruences?"), ("mod-arithmetic", r"modular arithmetic"), ("gcd", r"gcd|greatest common divisors?"), ("prime-factors", r"prime factori[sz]ation"), ("divides", r"divisibility"),
         ("pythagorean", r"pythagorean identity"), ("trig-wave", r"amplitude|sine waves?|graph(ing|s of) (sine|trig)( functions)?")]
# These also turn up in titles about something else ("partial fractions", "congruent triangles", "tooth decay"), so they have to be the whole title.
WHOLE = {"product-rule", "fractions", "roots", "congruence", "decay", "system", "isolate", "subset", "decreasing", "distribute", "compose", "divides", "implication", "exponential"}
WORDS = [(id_, re.compile(rf"\s*(?:{words})\s*$" if id_ in WHOLE else rf".*(?<![\w-])(?:{words})(?![\w-])", re.I | re.S)) for id_, words in WORDS]
made = {}


def find(title):
    """The id of the idea a title is about, or None."""
    return next((id_ for id_, words in WORDS if words.match(title)), None)


def mathml(latex):
    """The menu shows MathML, which needs no fonts of its own."""
    colored = re.sub(r"\\k(?=\{)", lambda _: r"\gold", latex)
    colored = re.sub(r"\\gold\{", lambda _: r"\textcolor{" + GOLD + "}{", colored)
    tex.typeset([(colored, False)])
    found = re.search(r"<math.*?</math>", tex.done[colored, False], re.S)[0]
    found = re.sub(r"<annotation.*?</annotation>", "", found, flags=re.S)
    return found.replace('<mi mathvariant="double-struck">Z</mi>', "<mi>ℤ</mi>")   # browsers no longer draw the variant


def shown(id_):
    if id_ not in IDEAS:
        return None
    if id_ not in made:
        i = IDEAS[id_]
        made[id_] = {"eq": mathml(i["eq"]), "says": i["says"], "svg": f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(i["says"], quote=True)}" font-family="system-ui, sans-serif">{"".join(i["draw"]().out)}</svg>'}
    return made[id_]
