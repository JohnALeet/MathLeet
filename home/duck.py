"""A typed question for Dr. QuackEvoy, on its way to Claude and back (REQ-445). His rules are in duck.md, and what he knows about the pages in guide.json.

The Claude that answers has no tools and no files. It gets the question, the last few on this page, and the words that can be read on the page,
so an answer behind a closed step stays out. Nothing is saved.
"""
import json
import os
import subprocess
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("MATHLEET_DATA") or HERE.parent / "data")
PATIENCE = 60
ORDER = {"first": "Say the conclusion first, in one sentence. Then say why it is so.", "last": "Say the reasons first, then what follows from them."}
one = threading.Lock()   # one question at a time, so a stuck one can't pile up


def known():
    """What the app's own notes say: every page, the tour and the commands."""
    guide = json.loads((HERE / "guide.json").read_text(encoding="utf-8"))
    pages = [f"{p['name']}: {p['say']} {p['why']} " + " ".join(s["say"] for s in p["steps"]) for p in guide["pages"]]
    script = (HERE / "duck.js").read_text(encoding="utf-8")
    return "\n".join([*(f"{s['say']} {s['why']}" for s in guide["tour"]), "", *pages, "", script[script.index("const COMMANDS"):script.index("const QUESTIONS")]])


def text(value, most):
    return value.strip()[:most] if isinstance(value, str) else ""


def answer(value):
    """(code, what the page is told)"""
    v = value if isinstance(value, dict) else {}
    question = text(v.get("question"), 600)
    if not question:
        return 400, {}
    before = [b for b in v.get("before") or [] if isinstance(b, list) and len(b) == 2] if isinstance(v.get("before"), list) else []
    said = "".join(f"They asked: {text(q, 600)}\nYou said: {text(a, 1500)}\n\n" for q, a in before[-3:])
    ask = (f"The page: {text(v.get('about'), 80)}, “{text(v.get('title'), 200)}”, at {text(v.get('path'), 200)}\n\n<page>\n{text(v.get('words'), 6000)}\n</page>\n\n{said}They ask now: {question}")
    if not one.acquire(blocking=False):
        return 409, {"why": "One question at a time, please. I’m still on the last one."}
    try:
        rules = (HERE / "duck.md").read_text(encoding="utf-8").replace("{ORDER}", ORDER["last" if v.get("talk") == "last" else "first"]).replace("{KNOWN}", known())
        DATA.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["claude", "-p", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--effort", "low", "--system-prompt", rules],
                           input=ask, capture_output=True, text=True, cwd=DATA, timeout=PATIENCE)
    except subprocess.TimeoutExpired:
        return 503, {"why": "That took too long, so I stopped. Try a shorter question."}
    except OSError:
        return 503, {"why": "I can’t reach Claude from here. “Explain this page” and the tour work without it."}
    finally:
        one.release()
    if r.returncode or not r.stdout.strip():
        return 503, {"why": "Claude didn’t answer. “Explain this page” and the tour work without it."}
    return 200, {"answer": r.stdout.strip()}
