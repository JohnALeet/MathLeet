"""Flashcards from their own work, and the sheet that prints front and back (REQ-430 to REQ-434). make test runs these too: tests/test.py takes them in."""
import json
import os
import re
import subprocess
import sys
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "cards"), str(ROOT / "facet"), str(ROOT / "home")]
import sheet  # noqa: E402
import tex  # noqa: E402

# Reads a PDF back with PDFKit: for each page its size, and for each word its text and the boxes of its first and last sign. y counts from the top.
WORDS = """
ObjC.import('PDFKit');
function run(argv) {
  const book = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(argv[0])), out = [];
  for (let n = 0; n < book.pageCount; n++) {
    const page = book.pageAtIndex(n), size = page.boundsForBox(0).size, text = page.string.js, words = [];
    const at = i => { const b = page.selectionForRange($.NSMakeRange(i, 1)).boundsForPage(page);   // characterBoundsAtIndex loses count at line ends and knows no rotation
      return [b.origin.x, size.height - b.origin.y - b.size.height, b.size.width, b.size.height]; };
    for (const m of text.matchAll(/\\S+/g)) words.push([m[0], at(m.index), at(m.index + m[0].length - 1)]);
    out.push({ w: size.width, h: size.height, words });
  }
  return JSON.stringify(out);
}
"""
HARD = [
    (r"$$\int_0^{\infty}\frac{x^{s-1}}{e^x-1}\,dx=\Gamma(s)\sum_{n=1}^{\infty}\frac{1}{n^s}=\Gamma(s)\,\zeta(s)\qquad(\operatorname{Re}s>1)$$", "Two lines of words, so that the back is not one short formula, and wraps."),
    (r"$$\begin{pmatrix}a_{11}&a_{12}&a_{13}&a_{14}\\a_{21}&a_{22}&a_{23}&a_{24}\\a_{31}&a_{32}&a_{33}&a_{34}\\a_{41}&a_{42}&a_{43}&a_{44}\end{pmatrix}\begin{pmatrix}x_1\\x_2\\x_3\\x_4\end{pmatrix}=\begin{pmatrix}b_1\\b_2\\b_3\\b_4\end{pmatrix}$$", r"$$x=A^{-1}b$$"),
    (r"What do you try first? $$\int x^2\,e^{3x}\cos(2x)\,dx$$", r"By parts, twice: $$u=x^2,\quad dv=e^{3x}\cos(2x)\,dx$$ It gets simpler each time, because the power of $x$ goes down."),
    (r"$$f(x)=a_0+\sum_{n=1}^{\infty}\left(a_n\cos\frac{n\pi x}{L}+b_n\sin\frac{n\pi x}{L}\right),\quad a_n=\frac1L\int_{-L}^{L}f(x)\cos\frac{n\pi x}{L}\,dx$$", r"$b_n=\frac1L\int_{-L}^{L}f(x)\sin\frac{n\pi x}{L}\,dx$"),
    (r"Why? " + "A long question that goes on and on and asks for one small thing. " * 14, "Because it had to be a long one."),
]


class Cards(unittest.TestCase):
    def setUp(self):
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.env = {**os.environ, "MATHLEET_DATA": folder.name}

    def run_(self, *args):
        r = subprocess.run([sys.executable, *args], cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def save(self, name, value):
        file = self.data / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

    def deck(self):
        return {c["id"]: c for c in json.loads(self.run_("cards/deck.py", "--json"))}

    def slip(self, topic, kind, problem="$x$", detail="d", sure="no"):
        self.run_("log/mistakes.py", "add", "--topic", topic, "--type", kind, "--problem", problem, "--where", "line 2", "--detail", detail, "--sure", sure)

    # ---------- the deck ----------
    def test_only_what_they_met(self):
        """An empty folder gives no card. A formula comes in when they have used it, and a pair of formulas only when they have met both."""
        self.assertEqual(self.deck(), {})
        self.save("lessons/a.json", {"title": "x", "uses": ["chain-rule"]})
        first = self.deck()
        self.assertEqual(set(first), {"words:chain-rule", "when:chain-rule"})
        self.save("lessons/b.json", {"title": "y", "uses": ["product-rule"]})
        both = self.deck()
        self.assertEqual({k for k in both if k.startswith("apart:")}, {"apart:chain-rule~product-rule"})
        self.assertLessEqual(set(first), set(both))
        for c in both.values():
            self.assertTrue(c["front"] and c["back"] and c["topic"] and c["due"])

    def test_every_formula_makes_cards(self):
        """All of the library can be typeset as cards, no id comes twice, and no back is long."""
        library = json.loads((ROOT / "facet/library.json").read_text(encoding="utf-8"))
        self.save("lessons/a.json", {"title": "x", "uses": list(library)})
        rows = json.loads(self.run_("cards/deck.py", "--json"))
        self.assertEqual(len(rows), len({c["id"] for c in rows}))
        self.assertGreater(len(rows), 2 * len(library))
        done = tex.fill(rows)
        for c in done:
            self.assertNotIn("$", c["front"] + c["back"], c["id"])
        for c in rows:
            self.assertLess(len(c["back"]), 330, c["id"])
        if (ROOT / "bin/cardpress").is_file():
            _, plan = sheet.pdf(done)
            self.assertEqual((plan["long"], plan["big"], plan["cards"]), ([], 0, len(rows)))

    def test_a_slip_becomes_its_idea(self):
        """Never the slip itself. What a program can't say well is left for the coach, until a card names the slip."""
        self.slip("chain rule", "concept", "$(3x+1)^2$", sure="yes")
        self.slip("limits", "sign", "$3-x$")
        self.slip("integrals", "arithmetic", "$2+2$")
        question = {"kind": "choose", "ask": "What is it?", "problem": "$7-9$", "choices": ["$2$", "$-2$"], "right": 2, "why": "The larger one is taken away."}
        self.run_("log/mistakes.py", "quiz", "2", json.dumps(question))
        cards = self.deck()
        self.assertEqual(cards["words:chain-rule"]["from"], "mistake")
        self.assertTrue(cards["words:chain-rule"]["sure"])
        own = [c for k, c in cards.items() if k.startswith("slip:")]
        self.assertEqual(len(own), 1)
        self.assertIn("$7-9$", own[0]["front"])
        self.assertNotIn("$2$", own[0]["front"])   # the choices would give it away
        self.assertIn("$-2$", own[0]["back"])
        self.assertNotIn("(3x+1)^2", json.dumps(cards))
        needs = lambda: [s["id"] for s in json.loads(self.run_("cards/deck.py", "needs"))["mistakes"]]
        self.assertEqual(needs(), [3])
        self.save("drills/sums.json", {"title": "Sums", "definitions": [{"term": "t", "html": "$x$"}], "chunks": [{"name": "n", "cue": "c", "html": "h"}],
                                       "cards": [{"id": "s", "front": "What is $1+1$?", "back": "$2$", "from": "mistake", "slips": [3]}]})
        self.assertEqual(needs(), [3])   # not built yet
        self.run_("drill/make_drill.py", str(self.data / "drills/sums.json"))
        self.assertEqual(needs(), [])
        self.assertNotIn("$1+1$", (self.data / "drills/sums.html").read_text(encoding="utf-8"))   # typeset on the reps page too

    def test_same_cards_again(self):
        """Made again, with more work and reviews in between, the deck has the same ids, and a review stays with its card."""
        self.slip("chain rule", "concept")
        self.save("solved.json", {"a": {"first": "2026-01-01T10:00:00+00:00", "skill": "chain rule", "math": "$\\sin(x^2)$", "lesson": None}})
        self.save("drills/d.json", {"title": "D", "cards": [{"id": "c1", "front": "f", "back": "b", "from": "key"}]})
        self.save("drills/d.html", "built")
        before = self.deck()
        self.assertTrue({"drill:d:c1", "words:chain-rule"} < set(before))
        self.assertEqual(sum(k.startswith("solved:") for k in before), 1)
        self.save("progress/cards.json", {"cards": {"words:chain-rule": {"box": 1, "due": time.time() * 1000 + 864e5}}})
        self.save("progress/d.json", {"cards": {"c1": {"box": 2, "due": time.time() * 1000 + 864e5}}})   # as the reps page saves it
        after = self.deck()
        self.assertEqual(set(after), set(before))
        self.assertEqual([(after[k]["due"], after[k]["box"]) for k in ("words:chain-rule", "drill:d:c1", "when:chain-rule")], [(False, 1), (False, 2), (True, 0)])

    def test_one_scheduler(self):
        """The Flashcards page, the reps page and the menu wait the same number of days."""
        gaps = [re.search(r"(?i)\bgaps = \[([\d, ]+)\]", (ROOT / f).read_text(encoding="utf-8"))[1] for f in ("home/cards.html", "drill/template.html", "home/home.html")]
        self.assertEqual(len(set(gaps)), 1, gaps)

    def test_damaged_and_untypeset(self):
        import deck
        with unittest.mock.patch("sys.stderr"):
            good = deck.typeset([{"id": "a", "front": "$x^2$", "back": "b"}, {"id": "b", "front": "$\\nosuch{$", "back": "b"}])
        self.assertEqual([c["id"] for c in good], ["a"])
        self.save("mistakes.jsonl", "not json\n")
        self.save("lessons/a.json", {"title": "x", "work": {"items": [None]}, "uses": ["chain-rule"]})
        self.assertEqual(self.deck(), {})

    def test_asking_the_coach(self):
        import deck
        self.save("study-requests.json", [{"id": 4, "topic": deck.TOPIC, "at": 0, "status": "waiting"}])
        self.assertIn("skills/flashcards/SKILL.md", self.run_("plan/ask.py", "wait"))
        self.run_("plan/ask.py", "done", "4")

    # ---------- the server and the window ----------
    def server(self):
        s = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=self.env)
        self.addCleanup(s.wait)
        self.addCleanup(s.terminate)
        file, end = self.data / "server-url", time.monotonic() + 15
        while not (file.exists() and file.read_text()) and time.monotonic() < end:
            time.sleep(0.1)
        base = file.read_text()

        def ask(path, value=None, **headers):
            request = urllib.request.Request(base + path, None if value is None else json.dumps(value).encode(), {"X-MathLeet": "1", **headers} if value is not None else {})
            try:
                with urllib.request.urlopen(request, timeout=60) as r:
                    return r.status, r.read(), r.headers
            except urllib.error.HTTPError as e:
                return e.code, e.read(), e.headers
        return base, ask

    @unittest.skipUnless((ROOT / "bin/cardpress").is_file(), "needs make build")
    def test_download(self):
        self.save("lessons/a.json", {"title": "x", "uses": ["chain-rule"]})
        base, ask = self.server()
        code, body, _ = ask("/cards.json")
        shown = json.loads(body)
        self.assertEqual((code, len(shown["cards"])), (200, 2))
        want = {"ids": [c["id"] for c in shown["cards"]], "size": 8, "paper": "letter", "flip": "long"}
        self.assertEqual(ask("/cards", want, **{"X-MathLeet": "0"})[0], 403)
        for bad in ({**want, "ids": []}, {**want, "ids": [1]}, {**want, "size": 6}, {**want, "size": [8]}, {**want, "paper": None}, []):
            self.assertEqual(ask("/cards", bad)[0], 400, bad)
        self.assertEqual(ask("/cards", {**want, "ids": ["gone"]})[0], 409)
        code, body, _ = ask("/cards", want)
        made = json.loads(body)
        self.assertEqual((code, made["cards"], made["pages"]), (200, 2, 2))
        self.assertRegex(made["url"], r"/mathleet-cards-\d{4}-\d\d-\d\d\.pdf$")
        code, body, head = ask(made["url"])
        self.assertEqual((code, body[:5]), (200, b"%PDF-"))
        self.assertIn("attachment", head["Content-Disposition"])
        self.assertEqual(ask("/cards/" + "x" * 16 + "/mathleet-cards-2026-01-01.pdf")[0], 404)
        # The app's own window can take the file, and never writes over another one.
        facet = ROOT / "bin/Facet.app/Contents/MacOS/Facet"
        if facet.is_file():
            folder = self.data / "downloads"
            folder.mkdir()
            name = made["url"].split("/")[-1]
            (folder / name).write_text("theirs")
            js = "document.getElementById('print').click(); ''"
            subprocess.run([str(facet), "--shot", base + "/cards", str(self.data / "p.png"), "700", js], env={**self.env, "FACET_DOWNLOADS": str(folder), "FACET_WAIT": "6"}, capture_output=True, timeout=60)
            self.assertEqual((folder / name).read_text(), "theirs")
            self.assertEqual((folder / name.replace(".pdf", " 2.pdf")).read_bytes()[:5], b"%PDF-")

    # ---------- the sheet ----------
    def printed(self, cards, *how):
        body, plan = sheet.pdf(tex.fill(cards), *how)
        file = self.data / "cards.pdf"
        file.write_bytes(body)
        r = subprocess.run(["osascript", "-l", "JavaScript", "-e", WORDS, str(file)], capture_output=True, text=True, check=True)
        return json.loads(r.stdout), plan

    def made_up(self, n):
        return [{"id": str(i), "topic": "Test", "front": f"Front{i}x", "back": f"Back{i}x"} for i in range(1, n + 1)]

    def where(self, page, word):
        """Middle of a word on its page, and the way it reads: 1 to the right, -1 to the left."""
        found = [w for w in page["words"] if w[0] == word]
        self.assertEqual(len(found), 1, word)
        _, a, b = found[0]
        return (min(a[0], b[0]) + max(a[0] + a[2], b[0] + b[2])) / 2, a[1] + a[3] / 2, 1 if b[0] > a[0] else -1

    @unittest.skipUnless((ROOT / "bin/cardpress").is_file(), "needs make build")
    def test_fronts_and_backs_meet(self):
        """Fold the real pages in numbers. A sheet turned over its long edge lays (x, y) of the back page behind (W - x, y) of the front, over its short edge behind (x, H - y).
        Each back must be behind its own front, read the same way up, and keep that when the sheet is cut."""
        for paper, (W, H) in {"letter": (612, 792), "a4": (595, 842)}.items():
            for flip in ("long", "short"):
                for size, (cols, rows) in {8: (2, 4), 4: (2, 2)}.items():
                    for n in (1, 7, 8, 9):
                        with self.subTest(paper=paper, flip=flip, size=size, cards=n):
                            pages, plan = self.printed(self.made_up(n), size, paper, flip)
                            self.assertEqual((len(pages), plan["pages"], plan["cards"]), (2 * -(-n // size), 2 * -(-n // size), n))
                            for p in pages:
                                self.assertEqual((p["w"], p["h"]), (W, H))
                            for i in range(n):
                                front, back = pages[i // size * 2], pages[i // size * 2 + 1]
                                fx, fy, freads = self.where(front, f"Front{i + 1}x")
                                bx, by, breads = self.where(back, f"Back{i + 1}x")
                                hx, hy = (W - bx, by) if flip == "long" else (bx, H - by)   # where the back is, seen from the front
                                k, w, h = i % size, W / cols, H / rows
                                cell = (k % cols, k // cols)
                                self.assertEqual((int(fx // w), int(fy // h)), cell)
                                self.assertEqual((int(hx // w), int(hy // h)), cell, "the back lies behind another card")
                                self.assertLess(abs(fx - hx), 2)   # centered on the same spot
                                self.assertLess(abs(fy - hy), 2)
                                self.assertEqual(freads, 1)
                                # A cut card turned like the page of a book shows its back upright: seen from the front, the back must read to the left.
                                self.assertEqual(breads * (-1 if flip == "long" else 1), -1, "the back is upside down")
                                # and the number on both sides is the same
                                for page, x, y in ((front, fx, fy), (back, bx, by)):
                                    near = [t for t, a, _ in page["words"] if t.isdigit() and int(a[0] // w) == int(x // w) and int((a[1] + a[3] / 2) // h) == int(y // h)]
                                    self.assertEqual(near, [str(i + 1)])

    @unittest.skipUnless((ROOT / "bin/cardpress").is_file(), "needs make build")
    def test_nothing_near_a_cut(self):
        """Long math gets smaller, then a larger card, and every sign stays 0.35 inch from each cut and edge."""
        cards = [{"id": f"c{i}", "topic": "A topic with quite a long name that has to stop before the number of the card", "front": f, "back": b} for i, (f, b) in enumerate(HARD)]
        endless = {"id": "endless", "topic": "T", "front": "Too long. " * 400, "back": "x"}
        for paper in ("letter", "a4"):
            for flip in ("long", "short"):
                for size in (8, 4):
                    with self.subTest(paper=paper, flip=flip, size=size):
                        pages, plan = self.printed([*cards, endless], size, paper, flip)
                        self.assertEqual((plan["long"], plan["cards"]), (["endless"], len(HARD)))
                        small = -(-(len(HARD) - plan["big"]) // 8) * 2 if size == 8 else 0   # pages with eight cells
                        if size == 8:
                            self.assertGreater(plan["big"], 0)
                        for n, p in enumerate(pages):
                            w, h = p["w"] / 2, p["h"] / (4 if n < small else 2)
                            for text, a, b in p["words"]:
                                for x, y, wide, high in (a, b):
                                    if wide <= 0 or not text.strip():
                                        continue
                                    left, middle = x % w, (y + high / 2) % h
                                    self.assertGreaterEqual(left, 25.2, text)
                                    self.assertLessEqual(left + wide, w - 25.2 + .1, text)
                                    self.assertTrue(25.2 <= middle <= h - 25.2, text)

    def test_only_known_sheets(self):
        for how in ((6, "letter", "long"), (8, "a3", "long"), (8, "letter", "up")):
            with self.assertRaises(ValueError):
                sheet.pdf(self.made_up(1), *how)
        with self.assertRaises(ValueError):
            sheet.pdf([])


if __name__ == "__main__":
    unittest.main()
