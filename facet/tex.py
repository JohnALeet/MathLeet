"""Typeset the LaTeX between dollar signs with KaTeX: $x^2$ inside a sentence, $$x^2$$ on its own line.

All of it is done when the page is made, so a page never shows half-converted math: anything KaTeX can't read is an error here.
\\p{id}{...} marks a piece of an equation as the symbol with that id. The page lights it up everywhere at once.
"""
import json
import re
import subprocess
import sys
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
MACROS = {"\\R": "\\mathbb{R}", "\\Z": "\\mathbb{Z}", "\\N": "\\mathbb{N}", "\\Q": "\\mathbb{Q}", "\\C": "\\mathbb{C}", "\\yes": "\\;✓", "\\no": "\\;✗", "\\p": "\\htmlData{sym=#1}{#2}", "\\x": "\\htmlData{box=1}{#1}",
          "\\d": "\\mathrm{d}", "\\blank": "\\boxed{\\phantom{xx}}"}
FIND = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)
RUN = """
ObjC.import('Foundation');
function text(data) { return $.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding).js; }
function run(argv) {
  (0, eval)(text($.NSData.dataWithContentsOfFile(argv[0])));
  const job = JSON.parse(text($.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile));
  const quiet = c => ['htmlExtension', 'unicodeTextInMathMode', 'unknownSymbol'].includes(c) ? 'ignore' : 'error';
  return JSON.stringify(job.math.map(([tex, display]) => {
    try { return {html: globalThis.katex.renderToString(tex, {displayMode: display, macros: {...job.macros}, trust: c => c.command === '\\\\htmlData', strict: quiet})}; }
    catch (e) { return {error: String(e.message)}; }
  }));
}
"""
done = {}   # (tex, display) -> html


def plain(tex):
    """The same LaTeX without our own marks, for copying."""
    tex = re.sub(r"\\p\{[\w:-]+\}(?=\{)|\\x(?=\{)", "", tex)
    return re.sub(r"(?<![\\\w^_])\{(\w)\}", r"\1", tex).strip()


def counted(tex):
    """Each \\x{...} gets its number, in the order it is read. KaTeX puts the bottom of a fraction first, so its own order gives the wrong color."""
    n = iter(range(1, 99))
    return re.sub(r"\\x(?=\{)", lambda _: rf"\htmlData{{box={next(n)}}}", tex)


def typeset(jobs):
    """Render (tex, display) pairs, all in one go."""
    new = [j for j in dict.fromkeys(jobs) if j not in done]
    if not new:
        return
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", RUN, str(HERE / "katex" / "katex.min.js")], input=json.dumps({"math": [(counted(t), d) for t, d in new], "macros": MACROS}), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise SystemExit(f"KaTeX did not run: {r.stderr.strip()}")
    for job, out in zip(new, json.loads(r.stdout)):
        if "error" in out:
            raise SystemExit(f"LaTeX I can't typeset: {job[0]}\n  {out['error']}")
        done[job] = out["html"]


SKIP = ("say", "svg", "expr", "id", "lean", "code", "answers", "raw", "latex", "term", "tree", "quiz", "logic")   # spoken text, formulas and Lean are not LaTeX


def fill(value):
    """Typeset the dollar-sign math in every string of a page."""
    jobs = []

    def walk(v, change, code=False):
        if isinstance(v, dict):
            if v.get("lines") and "checked" in v:   # the Lean part: its code stays as it is, the math beside it doesn't
                return {**v, "lines": walk(v["lines"], change, True), "blank": walk(v.get("blank"), change)}
            return {k: x if (k in SKIP and not isinstance(x, dict)) or (code and k in ("html", "ask")) else walk(x, change, code) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x, change, code) for x in v]
        return FIND.sub(change, v) if isinstance(v, str) and "$" in v else v

    def collect(m):
        jobs.append((unescape(m[1] or m[2]).strip(), bool(m[1])))
        return ""

    walk(value, collect)
    typeset(jobs)
    return walk(value, lambda m: done[(unescape(m[1] or m[2]).strip(), bool(m[1]))])


LOOK = [HERE.parent / "home" / f for f in ("theme.css", "mark.svg", "figures.py")]   # a page built before one of these changed is out of date


def theme():
    """The look all pages share (REQ-408). It takes the place of /*THEME*/ in a page."""
    return (HERE.parent / "home" / "theme.css").read_text(encoding="utf-8")


TABS = (("learn", "Learn"), ("practice", "Practice"), ("lookup", "Look up"), ("me", "Me"))   # the four places on the menu


def dress(page):
    """Put the shared look into a page: the theme, the mark beside the name, and the small drawing it asked for (REQ-412)."""
    sys.path.insert(0, str(HERE.parent / "home"))
    try:
        from figures import figure
    finally:
        sys.path.pop(0)
    name = (HERE.parent / "home" / "mark.svg").read_text(encoding="utf-8").strip() + 'MathLeet<i aria-hidden="true">1337 = 7 · 191</i>'
    page = page.replace("/*THEME*/", theme()).replace("<!--MARK-->", name).replace("<!--NAV-->", "".join(f'<a href="/#{to}">{text}</a>' for to, text in TABS))
    return re.sub(r"<!--FIGURE (\w+)-->", lambda m: figure(m[1]), page)


def styles():
    """KaTeX's stylesheet with its fonts inside, so a page needs nothing else."""
    import base64
    css = (HERE / "katex" / "katex.min.css").read_text(encoding="utf-8")

    def font(m):
        name = re.search(r"fonts/(KaTeX_[\w-]+)\.woff2", m[0])
        file = HERE / "katex" / "fonts" / f"{name[1]}.woff2"
        return m[0][:m[0].index("src:")] + f"src:url(data:font/woff2;base64,{base64.b64encode(file.read_bytes()).decode()}) format('woff2')}}" if file.exists() else ""

    return re.sub(r"@font-face\{[^}]*\}", font, css)
