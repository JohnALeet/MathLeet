"""Links between ideas (REQ-414 to REQ-416): one question about how two formulas belong together, asked after a problem holds or from the menu.
The student explains, compares with the answer in home/links.json, and says whether something was missing. Nobody grades the explanation.
Only a link they could explain lights up in the web, and it comes back later. What they wrote stays in data/links.json."""
import html
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MATHLEET_DATA") or ROOT / "data")
sys.path.insert(0, str(ROOT / "facet"))
import tex  # noqa: E402

DAY = 864e5
WAITS = (3, 7, 21, 60)   # days until a link comes back, after 1, 2, 3 and more good explanations in a row
LONGEST = 4000


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def library():
    return read(ROOT / "facet" / "library.json", {})


def questions():
    return read(ROOT / "home" / "links.json", {})


def saved():
    s = read(DATA / "links.json", {})
    return s if isinstance(s, dict) else {}


def lit(entry):
    """The last explanation had the link in it."""
    return bool(entry and entry["tries"] and entry["tries"][-1]["ok"])


def due(entry):
    """When a link comes back, in ms: the next day if something was missing, later each time if not."""
    tries = entry["tries"]
    run = next((i for i, t in enumerate(reversed(tries)) if not t["ok"]), len(tries))
    return tries[-1]["at"] + (WAITS[min(run, len(WAITS)) - 1] if run else 1) * DAY


def touched(lesson, lib=None):
    """The formulas a page is about, most certain first: the ones it names, the rules on its lines, then its title and skill."""
    lib, work = lib or library(), lesson.get("work", {}).get("items", [])
    found = [*(lesson.get("uses") or []), *(lesson.get("about") or []), *(line["rule"]["id"] for i in work for line in i.get("lines", []) if isinstance(line.get("rule"), dict))]
    text = " ".join([str(lesson.get("title", "")), *(str(i.get("skill") or "") for i in work)]).lower()
    found += [k for k, e in lib.items() if re.search(rf"\b{re.escape(e['title'].lower())}s?\b", text)]
    return [k for k in dict.fromkeys(found) if k in lib]


def pick(used, now=None, store=None):
    """One link to ask about, or None. First one that is due, then a new one between two ideas they have both used, then a new one next to an idea they have used."""
    now, store, asked = now or time.time() * 1000, saved() if store is None else store, questions()
    ripe = sorted((due(e), k) for k, e in store.items() if k in asked and e["tries"] and due(e) <= now)
    if ripe:
        return ripe[0][1]
    return fresh(used, store, asked)


def fresh(used, store, asked):
    place, order = {k: i for i, k in enumerate(used)}, {k: i for i, k in enumerate(library())}   # the library goes from basic to advanced
    new = []
    for key in asked:
        near = sorted(place[x] for x in key.split("~") if x in place)
        if near and not store.get(key, {}).get("tries"):
            new.append((-len(near), near, min(order[x] for x in key.split("~") if len(near) == 2 or x not in place), key))
    return min(new)[-1] if new else None


def after(lesson):
    """The question to offer when this page's problem holds. It must be about this problem, so nothing else that is due gets in."""
    lib, now, store, asked = library(), time.time() * 1000, saved(), questions()
    used = touched(lesson, lib)
    ripe = sorted((due(e), k) for k, e in store.items() if k in asked and e["tries"] and due(e) <= now and set(k.split("~")) & set(used))
    key = ripe[0][1] if ripe else fresh(used, store, asked)
    return key and offer(key, lib)


def offer(key, lib=None):
    lib = lib or library()
    a, b = key.split("~")
    return {"key": key, "a": lib[a]["title"], "b": lib[b]["title"], "url": f"/connect#{key}"}


def summary(used, now=None):
    """The menu's line."""
    now, store = now or time.time() * 1000, saved()
    today = time.strftime("%Y-%m-%d", time.localtime(now / 1000))
    done = [k for k, e in store.items() if any(time.strftime("%Y-%m-%d", time.localtime(t["at"] / 1000)) == today for t in e["tries"])]
    key = pick(used, now, store)
    return {"next": key and offer(key), "today": len(done), "lit": sum(map(lit, store.values())), "all": len(questions())}


def answer(value, now=None):
    """Keep one try. The first explanation is kept as it was, also when something was missing. False if it can't be right."""
    v = value if isinstance(value, dict) else {}
    key, ok, text = v.get("key"), v.get("ok"), v.get("text", "")
    if not (isinstance(key, str) and key in questions() and type(ok) is bool and isinstance(text, str) and len(text) <= LONGEST):
        return False
    store = saved()
    store.setdefault(key, {"tries": []})["tries"].append({"at": now or time.time() * 1000, "ok": ok, "text": text.strip()})
    temp = DATA / "links.tmp"
    temp.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(DATA / "links.json")
    return True


def places(lib):
    """Every formula that has a link, on one circle, its subjects side by side."""
    names = {x for k in questions() for x in k.split("~")}
    row = [k for _, k in sorted((list(dict.fromkeys(e["subject"] for e in lib.values())).index(e["subject"]), k) for k, e in lib.items() if k in names)]
    turn = lambda i: 2 * math.pi * i / len(row) - math.pi / 2
    return {k: (200 + 168 * math.cos(turn(i)), 200 + 168 * math.sin(turn(i))) for i, k in enumerate(row)}


def web(now_at=None):
    """The picture: a dot for each formula and a thread for each link. A thread takes the ink only when it was explained."""
    lib, store = library(), saved()
    at, out = places(lib), []
    for key in sorted(questions(), key=lambda k: lit(store.get(k))):   # the lit ones lie on top
        a, b = key.split("~")
        (x, y), (u, v) = at[a], at[b]
        pull = .35   # threads bend toward the middle, so neighbors don't hide each other
        bend = lambda p, q: 200 + ((p + q) / 2 - 200) * pull
        cls = " ".join(["thread", *(["lit"] if lit(store.get(key)) else []), *(["here"] if key == now_at else [])])
        d = f"M{x:.1f} {y:.1f}Q{bend(x, u):.1f} {bend(y, v):.1f} {u:.1f} {v:.1f}"
        out.append(f'<a href="/connect#{key}" data-ends="{a} {b}" aria-label="{html.escape(lib[a]["title"])} and {html.escape(lib[b]["title"])}{", explained" if lit(store.get(key)) else ""}"><path class="{cls}" d="{d}"/><path class="reach" d="{d}"/></a>')
    for k, (x, y) in at.items():
        on = any(lit(e) for key, e in store.items() if k in key.split("~"))
        out.append(f'<circle data-of="{k}" class="{"lit" if on else ""}" cx="{x:.1f}" cy="{y:.1f}" r="3.4"/>')
    return f'<svg viewBox="0 0 400 400" role="group" aria-label="{sum(map(lit, store.values()))} of {len(questions())} links explained">{"".join(out)}</svg>'


def page(key=None, used=(), now=None):
    """What /connect shows. Without a key it is the next link. None if there is no such link."""
    now, asked, lib, store = now or time.time() * 1000, questions(), library(), saved()
    if key and key not in asked:
        return None
    key = key or pick(list(used), now, store) or next((k for k in asked if not store.get(k, {}).get("tries")), None) or min(store, key=lambda k: due(store[k]))
    a, b = key.split("~")
    tries = store.get(key, {}).get("tries", [])
    ask, why = asked[key]
    side = lambda k: {"id": k, "title": lib[k]["title"], "equation": plain(lib[k]["equation"]), "says": lib[k]["say"]}
    return {**tex.fill({"key": key, "a": side(a), "b": side(b), "ask": ask, "why": why}), "before": tries[-1] if tries else None, "due": due(store[key]) if tries else None,
            "web": web(key), "lit": sum(map(lit, store.values())), "all": len(asked), "names": {k: lib[k]["title"] for k in places(lib)}}


def plain(equation):
    """The formula without the colors of its pieces, which the lessons use and this page doesn't."""
    while (at := equation.find(r"\p{")) >= 0:
        end = equation.index("}", at) + 1   # \p{name}{what is shown}
        depth, stop = 0, end
        while True:
            depth += {"{": 1, "}": -1}.get(equation[stop], 0)
            stop += 1
            if not depth:
                break
        equation = equation[:at] + "{" + equation[end + 1:stop - 1] + "}" + equation[stop:]
    return equation
