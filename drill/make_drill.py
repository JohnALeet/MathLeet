#!/usr/bin/env python3
"""Turn a drill JSON file into a page of reps and flashcards: make_drill.py DRILL.json

Writes data/drills/<name>.html, named after the JSON file. Format:
  {"title", "definitions": [{"term", "html"}],
   "chunks": [{"name", "cue", "html"}],                     short pieces to write again and again
   "cards":  [{"id", "front", "back", "from": "mistake" | "work" | "key",
              "sure": true,       the user felt sure of the mistake, so the card comes first
              "slips": [12]}]}    the logged mistakes this card is about, so that cards/deck.py doesn't ask for them again
A chunk or card can have "graph": ["x^2", "2*x"] to get a “Graph this” button.
Math is LaTeX between dollar signs ($x^2$, or $$x^2$$ on its own line) or MathML.
Give a card the same id when you rebuild a drill, so its progress is kept.
"""
import json
import os
import secrets
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "quiz"))
import source_file

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "facet"))
import tex

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
source = Path(sys.argv[1])
# Drill names are used directly in the progress folder and in browser storage.
name = source.stem.lower()
if name.startswith("quiz-") or name in {"minds", "algebra-rewrites", "givens", "modes", "unsure", "camera", "flip", "duckfly", "music", "cards"}:
    raise SystemExit("Another page uses this name. Choose a different drill name.")
text = source.read_text(encoding="utf-8")
drill = json.loads(text)
for key in ("title", "definitions", "chunks", "cards"):
    if not drill.get(key):
        raise SystemExit(f"drill is missing {key}")
names = [c["name"] for c in drill["chunks"]]
if len(names) != len(set(names)):
    raise SystemExit("Give each chunk its own name.")
ids = [c["id"] for c in drill["cards"]]
if len(ids) != len(set(ids)):
    raise SystemExit("two cards share an id")
if any(c.get("from") not in ("mistake", "work", "key") for c in drill["cards"]):
    raise SystemExit('each card needs "from": mistake, work or key')
drill["name"] = source.stem
for item in drill["definitions"] + drill["chunks"] + drill["cards"]:   # math between dollar signs, as on every other page. MathML stays as it is
    item.update(tex.fill({k: item[k] for k in ("html", "front", "back") if k in item}))
graph = "../../graph/graph.html"   # relative, so it works from a file and through the server
for item in drill["chunks"] + drill["cards"]:
    if item.get("graph"):
        item["graph"] = graph + "#" + urllib.parse.urlencode([("f", f) for f in item["graph"]], quote_via=urllib.parse.quote)
page = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
page = tex.dress(page).replace("/*KATEX*/", tex.styles()).replace("/*JARGON*/", (Path(__file__).resolve().parent.parent / "facet" / "jargon.js").read_text(encoding="utf-8")).replace("__NONCE__", secrets.token_urlsafe(16)).replace("__DRILL__", json.dumps(drill, ensure_ascii=False).replace("<", "\\u003c"))
out = Path(os.environ.get("MATHLEET_DATA") or Path(__file__).resolve().parent.parent / "data") / "drills" / f"{source.stem}.html"
out.parent.mkdir(parents=True, exist_ok=True)
source_file.keep(source, text, out)
out.write_text(page, encoding="utf-8")
print(out)
