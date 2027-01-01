"""Pages and saving: drill tabs, My week, quiz ids, Legal rewrites, damaged files, and whose practice is waiting in the browser."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("home", "quiz")]
import myweek  # noqa: E402
import weekly  # noqa: E402
import xp  # noqa: E402

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
# Opens pages in headless Chrome, with real clicks and keys. STEPS is the body of an async function.
BROWSER = r"""
const {spawn} = require('child_process'), fs = require('fs'), path = require('path'), assert = require('assert/strict');
const [chrome, folder, base, other] = process.argv.slice(1), nap = ms => new Promise(r => setTimeout(r, ms)), profile = path.join(folder, 'chrome'), file = path.join(profile, 'DevToolsActivePort');
const child = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', '--no-first-run', '--user-data-dir=' + profile, 'about:blank'], {stdio:'ignore'});
(async () => {
  for (let i = 0; i < 100 && !(fs.existsSync(file) && fs.readFileSync(file, 'utf8').includes('\n')); i++) await nap(100);
  const port = fs.readFileSync(file, 'utf8').split('\n')[0], errors = [];
  const tab = async () => {
    const t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, {method:'PUT'})).json(), ws = new WebSocket(t.webSocketDebuggerUrl), waiting = {}; let id = 0;
    await new Promise(r => ws.onopen = r);
    ws.onmessage = m => { const d = JSON.parse(m.data); waiting[d.id]?.(d.result || d.error); if (d.method === 'Runtime.exceptionThrown') errors.push(d.params.exceptionDetails.exception?.description); };
    const send = (method, params = {}) => new Promise(r => { waiting[++id] = r; ws.send(JSON.stringify({id, method, params})); });
    await send('Runtime.enable'); await send('Page.enable');
    const js = async e => { const r = await send('Runtime.evaluate', {expression:e, awaitPromise:true, returnByValue:true}); if (r.exceptionDetails) throw new Error(e + ': ' + r.exceptionDetails.exception?.description); return r.result.value; };
    const until = async (e, what = e) => { for (let i = 0; i < 100; i++) { try { if (await js(e)) return; } catch {} await nap(50); } throw new Error('never: ' + what); };
    const go = async url => { await send('Page.navigate', {url:'about:blank'}); await send('Page.navigate', {url}); await until(`location.href.startsWith(${JSON.stringify(url.split('#')[0])}) && document.readyState === 'complete'`); await nap(200); };
    const click = async sel => { const [x, y] = await js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); e.scrollIntoView({block:'center', behavior:'instant'}); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
      for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', {type, x, y, button:'left', clickCount:1}); await nap(50); };
    const key = async (key, code, n, text) => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', {type, key, code, windowsVirtualKeyCode:n, text:type === 'keyDown' ? text : undefined}); await nap(50); };
    const shot = async name => { if (process.env.SHOTS) fs.writeFileSync(path.join(process.env.SHOTS, name), Buffer.from((await send('Page.captureScreenshot')).data, 'base64')); };
    return {send, js, until, go, click, key, shot};
  };
  STEPS
  assert.deepEqual(errors, []);
})().catch(e => { console.error(e); process.exitCode = 1; }).finally(() => { child.once('exit', () => process.exit()); child.kill(); });
"""
CUT = b'{"id": 9, "time": "2026-12-30T10:00:00+01:00", "problem": "x \xe2\x88'   # stopped in the middle of a letter
DRILL = {"title": "Halves", "definitions": [{"term": "half", "html": "One of two equal parts"}], "chunks": [{"name": "half of six", "cue": "Halve it", "html": "3"}, {"name": "half of ten", "cue": "Halve it", "html": "5"}],
         "cards": [{"id": "a", "from": "key", "front": "Half of two?", "back": "One."}]}


class Fix(unittest.TestCase):
    def setUp(self):
        self.data, self.env = self.folder()

    def folder(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)   # Chrome may still be writing
        self.addCleanup(folder.cleanup)
        env = {**os.environ, "MATHLEET_DATA": folder.name}
        env.pop("MATHLEET_LOG", None)
        (Path(folder.name) / "voice").write_text("off\n")
        return Path(folder.name), env

    def run_(self, *args, code=0, env=None):
        r = subprocess.run([sys.executable, *args], cwd=ROOT, env=env or self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def save(self, name, value, data=None):
        file = (data or self.data) / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode())
        return file

    def serve(self, data=None, env=None):
        data = data or self.data
        server = subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT, env=env or self.env, stderr=subprocess.DEVNULL)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        for _ in range(200):
            if (data / "server-url").exists() and (data / "server-url").read_text():
                break
            time.sleep(.05)
        self.url = (data / "server-url").read_text()
        return self.url

    def ask(self, path, value=None, url=None, **headers):
        """(status, body, headers)"""
        headers = {k.replace("_", "-"): v for k, v in headers.items()} or ({} if value is None else {"X-MathLeet": "1"})
        request = urllib.request.Request((url or self.url) + path, None if value is None else json.dumps(value).encode(), headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def browse(self, steps, *args):
        r = subprocess.run(["node", "-e", BROWSER.replace("STEPS", steps), str(CHROME), str(self.data), *args], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class FixPages(Fix):
    def slip(self, n, **more):
        return {"id": n, "time": datetime.now().astimezone().isoformat(), "topic": "sums", "type": "arithmetic", "problem": f"$1+{n}$", "where": "one", "detail": "a number", "sure": None, "fixed": None, **more}

    # ---------- damaged lines ----------
    def test_damaged_log_line(self):
        """One damaged line in the mistake log takes no page away, and stays on disk."""
        q = {"kind": "choose", "ask": "Which sum?", "problem": "$2+2$", "choices": ["4", "5"], "right": 1, "why": "Count."}
        damaged = [b"\0\0", b"null", b"[1]", b'{"id": 3}', json.dumps(self.slip(5, time="soon")).encode(), CUT]
        log = self.save("mistakes.jsonl", b"\n".join([json.dumps(self.slip(1, quiz=q)).encode(), *damaged[:-1], json.dumps(self.slip(2, fixed=datetime.now().astimezone().isoformat())).encode(), CUT]))
        before = log.read_bytes()
        self.serve()
        code, body, _ = self.ask("/state")
        self.assertEqual(code, 200)
        state = json.loads(body)
        self.assertEqual((state["unfixed"], state["mistakes"], state["myweek"]["slips"], state["xp"]["total"]), (1, [["arithmetic", 2]], 2, 30))
        for path in ("/myweek.json", "/cards.json"):
            self.assertEqual(self.ask(path)[0], 200, path)
        self.assertEqual(self.run_("quiz/weekly.py", "--list").count("$1+"), 2)
        self.run_("cards/deck.py", "needs")
        self.assertEqual(log.read_bytes(), before)

    def test_damaged_paper_check(self):
        row = lambda what, **more: json.dumps({"at": time.time() * 1000, "skill": "sums", "what": what, "ok": True, "first": True, "check": 1, **more}).encode()
        file = self.save("paper-checks.jsonl", b"\n".join([row("1+1"), b'{"at": 17, "sk', b"null", b'{"at": 1}', row("1+2", at="x"), row("1+3"), CUT]))
        before = file.read_bytes()
        self.assertEqual([r["what"] for r in xp.attempts(self.data)["sums"]], ["1+1", "1+3"])
        self.assertEqual(xp.mastery(self.data)["sums"]["state"], "learning")
        self.serve()
        for path in ("/state", "/subjects.json"):
            self.assertEqual(self.ask(path)[0], 200, path)
        self.assertEqual(file.read_bytes(), before)

    # ---------- quizzes ----------
    def quiz(self, id_):
        return {"title": "Sums", "items": [{"id": id_, "kind": "choose", "ask": "Which sum?", "problem": "$2+2$", "skill": "Sums", "choices": ["4", "5"], "right": 1, "why": "Count."}]}

    def test_numeric_quiz_id(self):
        """A quiz whose question has a number for an id keeps working with the answers saved for it."""
        now = time.time() * 1000
        self.run_("quiz/make_quiz.py", str(self.save("sums.json", self.quiz(1))))
        page = (self.data / "quizzes/sums.html").read_text()
        self.assertIn('"id": "1"', page)
        self.serve()
        for id_, at in ((1, now - 2), ("1", now - 1)):   # the page from before, and the one from now
            self.assertEqual(self.ask("/progress/quiz-sums", {"answers": [{"id": id_, "at": at, "ok": id_ == 1, "sure": True, "pick": 1}]})[0], 204)
        code, body, _ = self.ask("/state")
        self.assertEqual(code, 200)
        quiz, = json.loads(body)["quizzes"]
        self.assertEqual((quiz["solved"], quiz["right"], quiz["answered"]), (1, 1, 2))
        self.assertEqual([r["ok"] for r in xp.attempts(self.data)["sums"]], [True, False])
        self.assertIn("ready", self.run_("quiz/weekly.py", "--list"))
        self.assertEqual(self.ask("/myweek.json")[0], 200)
        self.assertEqual([a["id"] for a in json.loads((self.data / "progress/quiz-sums.json").read_text())["answers"]], [1, "1"])

    def test_quiz_id_refused(self):
        for n, id_ in enumerate((None, True, "", " ", 1.5, [1])):
            self.run_("quiz/make_quiz.py", str(self.save(f"bad{n}.json", self.quiz(id_))), code=1)
            self.assertFalse((self.data / f"quizzes/bad{n}.html").exists(), id_)
        two = self.quiz(1)
        two["items"] += self.quiz("1")["items"]
        self.assertIn("share an id", self.run_("quiz/make_quiz.py", str(self.save("two.json", two)), code=1))

    # ---------- two windows at once ----------
    def test_rewrites_from_two_windows(self):
        self.serve()
        old = {"id": "old", "kind": "cancel", "ok": False, "at": 1}
        self.save("progress/algebra-rewrites.json", {"note": "kept", "answers": [old]})
        rows = [{"id": f"cancel-{n}-if", "kind": "cancel", "verdict": "if", "ok": False, "at": 10 + n, "chose": "if", "named": False} for n in range(20)]
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual({r[0] for r in pool.map(lambda a: self.ask("/rewrites", a), rows + rows[:3])}, {204})   # some were sent twice
        saved = lambda: json.loads(self.ask("/progress/algebra-rewrites")[1])
        self.assertEqual(saved(), {"note": "kept", "answers": [old, *rows]})
        # A lesson still sends the whole list, as it was when that window read it.
        new = {"id": "both-add-1-not", "kind": "both-add", "ok": True, "at": 99}
        self.assertEqual(self.ask("/progress/algebra-rewrites", {"note": "kept", "answers": [old, new]})[0], 204)
        self.assertEqual(saved()["answers"], [old, *rows, new])
        self.assertEqual(self.ask("/rewrites", rows[0], X_Other="1")[0], 403)
        for bad in ([], {}, {**new, "at": "x"}, {**new, "kind": "nothing"}, {**new, "ok": 1}):
            self.assertEqual(self.ask("/rewrites", bad)[0], 400, bad)
        self.save("progress/algebra-rewrites.json", {"answers": [{"kind": "cancel", "ok": False, "at": n} for n in range(500)]})
        self.ask("/rewrites", {**new, "at": 1000})
        self.assertEqual([a["at"] for a in saved()["answers"]], [*range(1, 500), 1000])
        file = self.save("progress/algebra-rewrites.json", b'{"answers": [')
        self.assertEqual(self.ask("/rewrites", new)[0], 400)
        self.assertEqual(file.read_bytes(), b'{"answers": [')

    def test_not_sure_from_two_windows(self):
        self.serve()
        self.save("progress/unsure.json", {"pages": {"old": {"title": "Old", "at": 5}}})
        mark = lambda page, on: self.ask("/unsure", {"page": page, "title": page.upper(), "on": on})[0]
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(set(pool.map(lambda n: mark(f"p{n}", True), range(20))), {204})
        pages = lambda: json.loads(self.ask("/progress/unsure")[1])["pages"]
        self.assertEqual(set(pages()), {"old", *(f"p{n}" for n in range(20))})
        self.assertEqual(pages()["old"], {"title": "Old", "at": 5})
        self.assertLess(abs(pages()["p3"]["at"] - time.time() * 1000), 60000)
        self.assertEqual((mark("p3", False), mark("gone", False)), (204, 204))
        self.assertNotIn("p3", pages())
        self.assertEqual(mark("%CF%80", True), 204)   # as the address bar gives it
        for bad in ([], {}, {"page": "a/b", "title": "t", "on": True}, {"page": "a", "title": "t", "on": 1}, {"page": "a", "title": 3, "on": True}):
            self.assertEqual(self.ask("/unsure", bad)[0], 400, bad)
        self.assertEqual(self.ask("/unsure", {"page": "a", "title": "t", "on": True}, X_Other="1")[0], 403)
        file = self.save("progress/unsure.json", b'{"pages": {')
        self.assertEqual(mark("a", True), 400)
        self.assertEqual(file.read_bytes(), b'{"pages": {')

    # ---------- a page inside another page ----------
    def test_no_page_in_a_frame(self):
        """REQ-502: every page tells the browser that no other page may hold it."""
        self.run_("drill/make_drill.py", str(self.save("halves.json", DRILL)))
        self.run_("quiz/make_quiz.py", str(self.save("sums.json", self.quiz("a"))))
        self.save("lessons/old.html", b"<title>Old</title><body>An older page</body>")
        self.serve()
        for path in ("/", "/facet", "/rewrites", "/myweek", "/data/drills/halves.html", "/data/quizzes/sums.html", "/data/lessons/old.html", "/graph/graph.html", "/algebra/1.1"):
            code, _, headers = self.ask(path)
            self.assertEqual(code, 200, path)
            self.assertIn("frame-ancestors 'none'", headers.get("Content-Security-Policy", ""), path)

    # ---------- drills ----------
    def test_practice_of_another_folder(self):
        self.run_("drill/make_drill.py", str(self.save("halves.json", DRILL)))
        self.serve()
        who = self.ask("/whoami")[1].decode()
        self.assertIn(f'<meta name="mathleet-data" content="{who}">', self.ask("/data/drills/halves.html")[1].decode())
        work = {"cards": {"a": {"box": 1, "due": 5}}, "times": {}}
        self.assertEqual(self.ask("/progress/halves", work, X_MathLeet="1", X_MathLeet_Data="0" * 20)[0], 409)
        self.assertFalse((self.data / "progress/halves.json").exists())
        self.assertEqual(self.ask("/progress/halves", work, X_MathLeet="1", X_MathLeet_Data=who)[0], 204)
        self.assertEqual(self.ask("/progress/halves", work)[0], 204)   # a page made before this


@unittest.skipUnless(CHROME.exists() and shutil.which("node"), "needs Chrome and node")
class FixPagesInChrome(Fix):
    def drill(self, data=None, env=None):
        self.run_("drill/make_drill.py", str(self.save("halves.json", DRILL, data)), env=env)

    def test_drill_tabs(self):
        """Clicking a tab shows its part, also with the keyboard."""
        self.drill()
        self.browse(r"""const t = await tab(), open = () => t.js("[...document.querySelectorAll('section.card')].filter(s => !s.hidden).map(s => s.id).join()"), picked = () => t.js("document.querySelector('[aria-selected=true]').dataset.tab");
        await t.go(base + '/data/drills/halves.html'); assert.equal(await open(), 'reps');
        for (const name of ['defs', 'cards', 'speed', 'reps']) { await t.click(`[data-tab=${name}]`); assert.equal(await open(), name); assert.equal(await picked(), name); await t.shot(name + '.png'); }
        await t.js("document.querySelector('[data-tab=reps]').focus()"); await t.key('Tab', 'Tab', 9); await t.key('Enter', 'Enter', 13, '\r'); assert.equal(await open(), 'defs');
        await t.key('Tab', 'Tab', 9); assert.equal(await t.js("document.activeElement.dataset.tab"), 'cards'); await t.key(' ', 'Space', 32, ' '); assert.equal(await open(), 'cards');
        await t.key(' ', 'Space', 32, ' '); assert.match(await t.js("document.querySelector('#face').innerText"), /One/);
        await t.click('#got'); await t.click('.mast a[href="/#practice"], .mast a:last-child'); await t.until("location.pathname === '/'");""", self.serve())
        self.assertEqual(json.loads((self.data / "progress/halves.json").read_text())["cards"]["a"]["box"], 1)

    def test_waiting_practice_stays_with_its_folder(self):
        """Practice that waits in the browser goes to its own folder by itself. To any other only when the student says so."""
        other, env = self.folder()
        self.drill()
        self.drill(other, env)
        mine, theirs = self.serve(), self.serve(other, env)
        # One address, and first one folder behind it, then the other: the second server is asked through the first address.
        self.browse(r"""const http = require('http'); let to = base, away = false;
        const door = http.createServer((q, s) => { if (away && q.method === 'POST') return q.socket.destroy(); const u = new URL(to), r = http.request({host:u.hostname, port:u.port, path:q.url, method:q.method, headers:{...q.headers, host:u.host}}, a => { s.writeHead(a.statusCode, a.headers); a.pipe(s); }); r.on('error', () => s.destroy()); q.pipe(r); });
        await new Promise(r => door.listen(0, '127.0.0.1', r)); const page = `http://127.0.0.1:${door.address().port}/data/drills/halves.html`, t = await tab();
        const kept = async url => (await (await fetch(url + '/progress/halves')).json()), waiting = () => t.js("Object.keys(localStorage).filter(k => k.startsWith('mathleet:pending:')).length"), dots = () => t.js("document.querySelectorAll('#dots .on').length"), offered = () => t.js("!document.querySelector('#waiting').hidden");
        try {
          await t.go(page); away = true; await t.click('#rep'); await t.until("/Not saved/.test(document.querySelector('#saveStatus').textContent)"); assert.equal(await waiting(), 1);
          to = other; away = false; await nap(3500);   // the open page tries again, and finds another folder
          assert.deepEqual(await kept(other), {}); assert.equal(await waiting(), 1);
          await t.go(page); assert.equal(await dots(), 0); assert.equal(await offered(), true); await t.shot('waiting.png'); await t.click('#rep'); await t.until("document.querySelector('#saveStatus').textContent === ''");
          await nap(300); assert.equal((await kept(other)).reps['half of six'], 1); assert.equal(await waiting(), 1);
          to = base; await t.go(page); await t.until("document.querySelectorAll('#dots .on').length === 1"); assert.equal(await waiting(), 0); assert.equal((await kept(base)).reps['half of six'], 1); assert.equal(await offered(), false);
          // From before the update: nobody knows whose it is, so it waits for a click.
          await t.js(`localStorage.setItem('mathleet:pending:halves:5:x', JSON.stringify({day:new Date().toDateString(), reps:{'half of six':3}, times:{}, cards:{}}))`);
          await t.js(`localStorage.setItem('mathreps:pending:halves:4:y', JSON.stringify({day:new Date().toDateString(), reps:{'half of ten':2}, times:{}, cards:{a:{box:2,due:7}}}))`);
          await t.js(`localStorage.setItem('mathleet:pending:halves-2:5:x', '{}')`);   // another drill
          await t.go(page); assert.equal(await dots(), 1); assert.equal(await offered(), true); assert.equal(await waiting(), 3);
          await t.click('#waiting button'); await t.until("document.querySelectorAll('#dots .on').length === 3"); assert.equal(await offered(), false); assert.equal(await waiting(), 1);
          const now = await kept(base); assert.deepEqual(now.reps, {'half of six':3, 'half of ten':2}); assert.equal(now.cards.a.box, 2);
        } finally { door.closeAllConnections(); door.close(); }""", mine, theirs)

    def test_two_windows(self):
        """Two windows that read the same history both keep their answer and their mark."""
        for name in ("one", "two"):
            page = json.loads((ROOT / "facet/examples/factor.json").read_text())
            page["lean"] = {"none": "not needed here"}
            self.run_("facet/make_facet.py", str(self.save(f"{name}.json", page)), str(self.data / f"lessons/{name}.html"))
        self.browse(r"""const held = `(() => { const real = fetch; let go; const gate = new Promise(r => go = r); window.letGo = () => go(); window.fetch = async (u, o) => { if (o?.method === 'POST') { window.ready = true; await gate; } return real(u, o); }; })()`;
        const a = await tab(), b = await tab();
        for (const t of [a, b]) { await t.go(base + '/rewrites'); await t.until("!document.querySelector('#mix').disabled && document.querySelector('#groups button')"); await t.click('#mix'); await t.until("document.querySelector('.rw-choice')"); await t.js(held);
          await t.js("document.querySelector('.rw-choice').click()"); await t.js("document.querySelectorAll('.rw-choices')[1].querySelector('button').click()"); await t.until('window.ready'); }
        for (const t of [a, b]) await t.js('letGo()'); await nap(500);
        assert.equal((await (await fetch(base + '/progress/algebra-rewrites')).json()).answers.length, 2);
        for (const [t, name] of [[a, 'one'], [b, 'two']]) { await t.go(base + `/data/lessons/${name}.html`); await t.until("!document.querySelector('#doubt').hidden"); await nap(300); await t.js(held); await t.js("document.querySelector('#unsure').click()"); await t.until('window.ready'); }
        for (const t of [a, b]) await t.js('letGo()');
        for (const t of [a, b]) await t.until("document.querySelector('#unsure').textContent === 'Marked: not sure yet'");
        const marks = async () => Object.keys((await (await fetch(base + '/progress/unsure')).json()).pages).sort(); assert.deepEqual(await marks(), ['one', 'two']);
        await a.js("document.querySelector('#unsure').click()"); await a.until("document.querySelector('#unsure').getAttribute('aria-pressed') === 'false'"); assert.deepEqual(await marks(), ['two']);""", self.serve())


class FixMyWeek(Fix):
    NOW = datetime(2030, 5, 15, 18, 0).astimezone()

    def setUp(self):
        super().setUp()
        for module, name, value in ((myweek, "DATA", self.data), (myweek, "STORE", self.data / "myweek.json"), (weekly, "DATA", self.data), (myweek.ask, "DATA", self.data)):
            self.addCleanup(setattr, module, name, getattr(module, name))
            setattr(module, name, value)
        self.save("mistakes.jsonl", json.dumps({"id": 1, "time": (self.NOW - timedelta(days=1)).isoformat(), "topic": "sums", "type": "arithmetic", "problem": "$7+5$", "where": "line 2", "detail": "a number", "sure": None, "fixed": None}).encode() + b"\n")
        self.key = myweek.board(self.NOW)[1][0]["key"]

    def sum(self, n, right, wrong, answer=None, **more):
        """n + n, with two choices. The check says what it really is."""
        return {"kind": "choose", "problem": f"${n}+{n}$", "choices": [wrong, right], "right": 2, "answer": answer or right, "why": "Count on.",
                "turn": {"before": f"\\x{{{n}+{n}}}", "after": f"\\x{{{2 * n}}}"}, "check": [f"{n}+{n}", str(2 * n)], "watch": {"line": f"\\x{{{n}}} + {n}", "text": "How far do you count?"}, **more}

    def add(self, *problems):
        return myweek.add({"slips": [{"key": self.key, "problems": list(problems)}]}, self.NOW)

    def test_key_differs_from_check(self):
        rest = [self.sum(13, "$26$", "$25$"), self.sum(14, "$28$", "$27$")]
        for bad in (self.sum(12, "$25$", "$24$"), self.sum(12, "$x=25$", "$x=24$"), self.sum(12, "$25$", "$23$"), self.sum(12, "$x > 3$", "$x > 2$", check=["2x>4", "x>2"], turn={"before": "\\x{2x}>4", "after": "\\x{x}>2", "also": "both sides were halved"}),
                    {**self.sum(12, "$25$", "$24$"), "kind": "paper", "hint": "Count on."}):
            with self.assertRaisesRegex(SystemExit, "differs from the verified"):
                self.add(bad, *rest)
        for bad in (self.sum(12, "$24$", "$20+4$"), self.sum(12, "$20+4$", "$24$"), self.sum(12, "$x=24$", "$24$")):
            with self.assertRaisesRegex(SystemExit, "choice 1 is right too"):
                self.add(bad, *rest)
        self.assertEqual(myweek.load(), {"slips": {}})
        self.assertEqual(self.add(self.sum(12, "$20+4$", "$25$"), self.sum(13, "$x = 26$", "$x = 25$"), self.sum(14, "Twenty-eight", "Twenty-seven")), 3)   # words can't be compared
        self.assertTrue(myweek.answer(self.key, "p1", pick=2, now=self.NOW)["ok"])

    def test_damaged_store_is_kept(self):
        self.add(*(self.sum(n, f"${2 * n}$", f"${2 * n + 1}$") for n in (12, 13, 14)))
        myweek.answer(self.key, "p1", pick=2, now=self.NOW)
        file = self.data / "myweek.json"
        good = file.read_bytes()
        stamp = file.stat().st_ino
        self.assertIsNone(myweek.answer(self.key, "p1", pick=2, now=self.NOW))
        self.assertEqual((file.stat().st_ino, file.read_bytes()), (stamp, good), "a refused answer writes nothing")
        new = {"slips": [{"key": self.key, "problems": [self.sum(n, f"${2 * n}$", f"${2 * n + 1}$") for n in (15, 16, 17)]}]}
        for bad in (good.rstrip()[:-1], b"[]", b'{"slips": []}', b"\xff"):
            file.write_bytes(bad)
            for change in (lambda: myweek.answer(self.key, "p2", pick=2, now=self.NOW), lambda: myweek.answer("nothing", "p2", ok=True, now=self.NOW), lambda: myweek.add(new, self.NOW)):
                with self.assertRaisesRegex(SystemExit, "can't be read"):
                    change()
                self.assertEqual(file.read_bytes(), bad)
            self.assertEqual(myweek.summary(self.NOW)["slips"], 1)   # the pages still open
        file.write_bytes(good)
        self.assertTrue(myweek.answer(self.key, "p2", pick=2, now=self.NOW)["ok"])
        file.write_bytes(b"")   # nothing is in it that could be lost
        self.assertEqual(myweek.add(new, self.NOW), 3)

    def test_damaged_store_on_the_page(self):
        bad = b'{"slips": {'
        file = self.save("myweek.json", bad)
        self.serve()
        self.assertEqual([self.ask(p)[0] for p in ("/state", "/myweek.json")], [200, 200])
        code, body, _ = self.ask("/myweek", {"key": self.key, "id": "p1", "pick": 2})
        self.assertEqual(code, 503)
        self.assertIn("can't be read", body.decode())
        self.assertEqual(file.read_bytes(), bad)


if __name__ == "__main__":
    unittest.main()
