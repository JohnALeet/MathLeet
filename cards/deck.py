#!/usr/bin/env python3
"""Flashcards from what the student has really done (REQ-430, REQ-431). The page is /cards, and cards/sheet.py prints them.

  deck.py            how many cards there are, and from what
  deck.py needs      mistakes and solved types that only the coach can write a good card for, as JSON (the flashcards skill)
  deck.py --json     every card, with its math still in LaTeX between dollar signs, for another program

Nothing here is saved: the deck is worked out from saved work each time, so making it again changes cards and never doubles them.
A card: {"id", "front", "back", "from": "mistake" | "work" | "key", "sure", "topic", "store", "key", "box", "due"}
  id          always the same for the same card
  store, key  where its reviews are kept: data/progress/STORE.json, "cards", KEY. The same place and spacing as the reps pages.
Where cards come from:
  drills      the cards in data/drills, as they are written there. The coach writes them. "slips": [ID] names the logged mistakes a card is about.
  mistakes    the question the coach saved with a mistake (same idea, other numbers). Never the slip itself.
  formulas    the ones they have used, from facet/library.json and facet/confused.json
  solved      which idea starts this problem, when the type is a formula of the library
"""
import hashlib
import json
import os
import re
import sys
import time
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
sys.path[:0] = [str(ROOT / "home"), str(ROOT / "facet"), str(ROOT / "plan")]
import ask  # noqa: E402
import connect  # noqa: E402
import tex  # noqa: E402
import xp  # noqa: E402

STORE = "cards"      # for cards that no drill has. drill/make_drill.py keeps this name free
TOPIC = "Flashcards: better cards"   # what the page asks the coach for. .claude/skills/flashcards answers it
IDEAS = ("concept", "setup", "logic", "incomplete")   # slips where the idea of the topic is what went missing. A sign or a number says nothing about the rule
SAME_TYPE = 2        # solved problems of one type that become cards
CHOICES = re.compile(r"\b(which|these|below|following|choices?|options?)\b", re.I)
read = xp.read


def safe(text):
    """Plain text from the library, with its math left alone."""
    out, at = [], 0
    for m in tex.FIND.finditer(text):
        out += [escape(text[at:m.start()], quote=False), m[0]]
        at = m.end()
    return "".join(out) + escape(text[at:], quote=False)


def short(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12]


def mistakes():
    file, out = DATA / "mistakes.jsonl", []
    for line in file.read_text(encoding="utf-8").split("\n") if file.exists() else []:
        try:
            out += [json.loads(line)] if line.strip() else []
        except ValueError:
            pass   # one damaged line doesn't take the other cards away
    return out


def named(text, lib):
    """The formulas that a few words name, by title or id."""
    return connect.touched({"title": text, "uses": [text.strip().lower().replace(" ", "-")]}, lib)


def about(slip, lib):
    """The formula whose idea was missing in a slip, or None when the log doesn't say."""
    return next(iter(named(slip["topic"], lib) or named(slip.get("detail", ""), lib)), None) if slip["type"] in IDEAS else None


def met(lib):
    """The formulas they have used: on their own pages, and in types of problem they got right."""
    found = []
    for page in sorted((DATA / "lessons").glob("*.json")):
        try:
            found += connect.touched(read(page, {}), lib)
        except (AttributeError, KeyError, TypeError):
            pass   # an older page with another form
    for skill, m in xp.mastery(DATA).items():
        found += named(skill, lib) if m["first"] else []
    return set(found)


def formula_cards(used, slipped, lib):
    confused, done = read(ROOT / "facet" / "confused.json", {}), set()
    for k in [k for k in lib if k in used]:
        e = lib[k]
        base = {"topic": e["subject"], "from": "mistake" if k in slipped else "key", "sure": bool(slipped.get(k))}
        yield {**base, "id": f"words:{k}", "front": f"<p>Say in plain words what this tells you.</p>{e['equation']}", "back": f"<p>{safe(e['say'])}</p>"}
        if len(e["when"]) >= 25:   # “Always.” is not worth a card
            yield {**base, "id": f"when:{k}", "front": f"<p><b>{safe(e['title'])}</b></p><p>What do you check before you use it?</p>", "back": f"<p>{safe(e['when'])}</p>"}
        if k not in confused:
            continue
        other, tell = confused[k]
        if other in lib:   # two formulas: only when they have met both, and one card for the pair
            pair = tuple(sorted((k, other)))
            if other not in used or pair in done:
                continue
            done.add(pair)
            first = next(x for x in lib if x in pair and set(pair) == {x, confused.get(x, [""])[0]})   # the same words, whichever they met first
            name, other, tell = "~".join(pair), lib[confused[first][0]]["title"], confused[first][1]
            title = lib[first]["title"]
        else:
            name, title = k, e["title"]
        yield {**base, "id": f"apart:{name}", "front": f"<p><b>{safe(title)}</b></p><p>and</p><p><b>{safe(other)}</b></p><p>How do you tell them apart?</p>", "back": f"<p>{safe(tell)}</p>"}


def slip_card(slip, topic):
    q = slip.get("quiz")
    if not q:
        return None
    try:
        right, pick = q["choices"][q["right"] - 1], CHOICES.search(q["ask"])
        choices = "<ul>" + "".join(f"<li>{c}</li>" for c in q["choices"]) + "</ul>" if pick else ""
        return {"id": f"slip:{short(slip['time'], slip['problem'], slip['where'])}", "topic": topic, "from": "mistake", "sure": slip.get("sure") is True,
                "front": f"<p>{q['ask']}</p><div>{q['problem']}</div>{choices}<p>Say why, too.</p>", "back": f"<div>{right}</div><p>{q['why']}</p>"}
    except (KeyError, IndexError, TypeError):
        return None


def build(now=None):
    """(cards, what is left for the coach). The math is still LaTeX."""
    now, lib, log = now or time.time() * 1000, connect.library(), mistakes()
    out, covered = [], set()
    for page in sorted((DATA / "drills").glob("*.json")):
        drill = read(page, {})
        if not page.with_suffix(".html").is_file() or not isinstance(drill, dict):
            continue   # not finished
        for c in drill.get("cards", []):
            out.append({"id": f"drill:{page.stem}:{c['id']}", "front": c["front"], "back": c["back"], "from": c.get("from", "key"), "sure": bool(c.get("sure")),
                        "topic": drill.get("title", page.stem), "store": page.stem, "key": c["id"]})
            covered |= set(c.get("slips", []))
    slipped, left = {}, []
    for s in log:
        k = about(s, lib)
        if k:
            slipped[k] = slipped.get(k) or s.get("sure") is True
        card = slip_card(s, lib[k]["subject"] if k else s["topic"].capitalize())
        out += [card] if card else []
        if not (k or card or s["id"] in covered):
            left.append({f: s.get(f) for f in ("id", "topic", "type", "problem", "where", "detail", "sure")})
    used = met(lib) | set(slipped)
    out += formula_cards(used, slipped, lib)
    types, other = {}, {}
    for key, s in sorted(read(DATA / "solved.json", {}).items(), key=lambda s: xp.stamp(s[1]["first"]), reverse=True):
        idea = next(iter(named(s["skill"], lib)), None)
        if not idea:
            other.setdefault(s["skill"], s.get("math") or key)
            continue
        types[s["skill"]] = types.get(s["skill"], 0) + 1
        if types[s["skill"]] <= SAME_TYPE and s.get("math"):
            out.append({"id": f"solved:{short(key)}", "topic": lib[idea]["subject"], "from": "work", "sure": False,
                        "front": f"<p>Which idea starts this one, and what in it tells you?</p><div>{s['math']}</div>", "back": f"<p><b>{safe(lib[idea]['title'])}</b></p><p>{safe(lib[idea]['say'])}</p>"})
    topics = {c["topic"].lower() for c in out}
    seen, cards, saved = set(), [], {}
    for c in out:
        front = re.sub(r"<[^>]+>|\s", "", c["front"]) or c["front"]
        if front in seen:
            continue
        seen.add(front)
        c.setdefault("store", STORE)
        c.setdefault("key", c["id"])
        if c["store"] not in saved:
            progress = read(DATA / "progress" / f"{c['store']}.json", {})
            saved[c["store"]] = (progress.get("cards") if isinstance(progress, dict) else None) or {}
        at = saved[c["store"]].get(c["key"]) or {}
        cards.append({**c, "box": at.get("box", 0), "due": at.get("due", 0) <= now})
    rank = {"mistake": 1, "work": 2}
    cards.sort(key=lambda c: 0 if c["from"] == "mistake" and c["sure"] else rank.get(c["from"], 3))   # the order of the reps pages
    return cards, {"mistakes": left, "types": [{"skill": k, "problem": p} for k, p in other.items() if k.lower() not in topics]}


def typeset(cards):
    """The cards with their math ready to show. One that can't be typeset is left out, and doesn't take the others with it."""
    try:
        return tex.fill(cards)
    except SystemExit:
        good = []
        for c in cards:
            try:
                good.append(tex.fill(c))
            except SystemExit as e:
                print(f"Card {c['id']}: {e}", file=sys.stderr)
        return good


def asked():
    """Whether the coach was asked for better cards, and what came of it."""
    now = ask.status(None)
    last = next((r for r in now["requests"] if r["topic"].lower() == TOPIC.lower()), {})
    return {"going": last.get("status") in ("waiting", "working"), "listening": now["listening"], "sorry": last.get("why") if last.get("status") == "sorry" else None}


def page():
    """What /cards shows."""
    cards, left = build()
    return {"cards": typeset(cards), "left": {k: len(v) for k, v in left.items()}, "topic": TOPIC, "asked": asked()}


if __name__ == "__main__":
    cards, left = build()
    if sys.argv[1:] == ["needs"]:
        print(json.dumps(left, ensure_ascii=False, indent=1))
    elif sys.argv[1:] == ["--json"]:
        print(json.dumps(cards, ensure_ascii=False, indent=1))
    elif not sys.argv[1:]:
        print(f"{len(cards)} cards, {sum(c['due'] for c in cards)} due, {sum(c['from'] == 'mistake' for c in cards)} from mistakes. "
              f"For the coach to write: {len(left['mistakes'])} mistakes and {len(left['types'])} types of problem.")
    else:
        raise SystemExit(__doc__)
