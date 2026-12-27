"""Adversarial stuck sessions using only synthetic work. Run directly or with unittest discovery."""
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

import test_which

ROOT = Path(__file__).resolve().parents[1]


class LiveHelpQueue(unittest.TestCase):
    """REQ-119: the live windows and the coach agree about the same request."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.env = {**os.environ, 'MATHLEET_DATA': tmp.name}
        self.root = ROOT
        self.page = dict(shot='desk/1', at=12.5, stage='done', status='open', lines=[], html={})
        (self.data / 'checking.json').write_text(json.dumps(self.page))
        self.beat = self.data / 'study-listening'
        self.lease = self.beat.open('a')
        self.addCleanup(self.lease.close)
        fcntl.flock(self.lease, fcntl.LOCK_EX)
        server = subprocess.Popen([sys.executable, 'app/server.py'], cwd=self.root, env=self.env)
        self.addCleanup(lambda: (server.terminate(), server.wait(timeout=5)))
        url = self.data / 'server-url'
        for _ in range(100):
            if url.exists() and url.read_text(): break
            time.sleep(.05)
        self.url = url.read_text()
        self.http('/now', dict(busy='tap', shot='desk/1'))

    def http(self, route, body=None):
        req = urllib.request.Request(self.url + route, None if body is None else json.dumps(body).encode(), {'X-MathLeet': '1'})
        try:
            with urllib.request.urlopen(req, timeout=3) as out:
                return out.status, out.read()
        except urllib.error.HTTPError as err:
            err.close()
            return err.code, b''

    def live_now(self):
        return json.loads(self.http('/now')[1])['live']

    def ask(self, *args):
        return subprocess.run([sys.executable, 'plan/ask.py', *args], cwd=self.root, env=self.env, capture_output=True, text=True, timeout=4)

    def test_two_windows_and_listener_loss(self):
        body = dict(topic="I'm stuck", at=self.live_now()['at'], n=0)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(lambda _: self.http('/study', body)[0], range(2))), [204, 204])
        self.assertTrue(self.live_now()['pending'])
        self.assertEqual(len(json.loads((self.data/'study-requests.json').read_text())), 1)
        os.utime(self.beat, (1, 1))
        self.assertFalse(self.live_now()['pending'])
        self.assertFalse(self.live_now()['listening'])
        self.assertNotEqual(self.http('/study', body)[0], 204)
        self.beat.touch()
        self.assertEqual(self.http('/study', body)[0], 204)
        self.lease.close()
        out = self.ask('wait')
        self.assertIn('--request 2', out.stdout)
        self.assertTrue(self.live_now()['pending'])  # worker has it, the waiter has exited
        self.assertFalse(self.live_now()['listening'])
        self.ask('sorry', '2', 'Please ask again.')
        self.assertFalse(self.live_now()['pending'])

    def test_tap_identity_and_direct_claim(self):
        def current():
            return subprocess.check_output([sys.executable, '-c', 'import sys; sys.path.insert(0,"plan"); import ask; print(ask.current_help(1,12.5,"I\'m stuck"))'], cwd=self.root, env=self.env, text=True).strip()
        body = dict(topic="I'm stuck", at=12.5, n=0)
        self.assertEqual(self.http('/study', body)[0], 204)
        self.assertEqual(self.ask('help', "I'm stuck").stdout.strip(), '1')
        self.assertEqual(current(), 'True')
        self.assertNotEqual(self.ask('help', "I'm stuck").returncode, 0)
        self.page['at'] += 1
        (self.data/'checking.json').write_text(json.dumps(self.page))
        self.assertEqual(current(), 'False')
        self.assertFalse(self.live_now()['pending'])
        self.assertNotEqual(self.http('/study', body)[0], 204)
        self.beat.unlink(missing_ok=True)
        self.assertEqual(self.ask('help', "I'm stuck").stdout.strip(), '2')

    def test_page_updates_controls_from_queue(self):
        """Run the served page's actual help renderer, without a GUI or browser dependency."""
        if not shutil.which('node'): self.skipTest('node not installed')
        status, page = self.http('/facet')
        self.assertEqual(status, 200)
        js = re.search(r'<script nonce="[^"]+">(.*?)</script>', page.decode(), re.S)[1]
        harness = """
const assert = require('node:assert/strict'), elements = {};
global.document = {getElementById(id){return elements[id] ||= {}}};
global.setInterval = () => {}; global.fetch = async () => { throw Error() };
"""
        cases = """
const live = {at:12.5,status:'open',level:'2',helpReady:true,listening:true,pending:false};
const render = () => help({busyTurn:1},live,'done');
render(); assert.equal(!!$('stuckGo').disabled,false);
live.pending=true; render(); assert.equal($('stuckGo').disabled,true);
assert.match($('stuckSays').textContent,/asked/i);
live.pending=false; live.listening=false; render(); assert.equal($('stuck').hidden,false);
assert.match($('stuckSays').textContent,/\\/stuck/);
live.listening=true; render(); assert.equal(!!$('stuckGo').disabled,false);
live.status='recheck'; render(); assert.equal($('stuck').hidden,true);
"""
        subprocess.run(['node', '-'], input=harness+js+cases, text=True, check=True, timeout=5)

    def test_worker_expires_and_wrong_topic_is_refused(self):
        self.page['stuck'] = dict(n=1, most=3)
        (self.data/'checking.json').write_text(json.dumps(self.page))
        self.assertEqual(self.ask('help', 'Show a first move').stdout.strip(), '1')
        cmd = '''import sys; sys.path.insert(0, 'plan'); import ask
assert ask.current_help(1,12.5,'first')
assert not ask.current_help(1,12.5,'stuck')
assert not ask.current_help(2,12.5,'first')
assert not ask.current_help(1,13.5,'first')'''
        subprocess.run([sys.executable, '-c', cmd], cwd=self.root, env=self.env, check=True)
        queue = self.data/'study-requests.json'
        rows = json.loads(queue.read_text()); rows[0]['at'] = 1; queue.write_text(json.dumps(rows))
        self.assertFalse(self.live_now()['pending'])
        self.assertEqual(json.loads(queue.read_text())[0]['status'], 'over')
        self.assertEqual(self.ask('help', 'Show a first move').stdout.strip(), '2')

    def test_changed_question_and_unavailable_help(self):
        self.page['stuck'] = dict(n=3, most=3)
        (self.data/'checking.json').write_text(json.dumps(self.page))
        for topic, n in [("I'm stuck", 3), ('Show a first move', 2)]:
            self.assertEqual(self.http('/study', dict(topic=topic, n=n, at=12.5))[0], 409)
        self.assertEqual(self.http('/study', dict(topic='Show a first move', n=3, at=12.5))[0], 204)
        self.page['lines'] = [dict(status='recheck')]
        (self.data/'checking.json').write_text(json.dumps(self.page))
        self.assertFalse(self.live_now()['pending'])
        self.assertNotEqual(self.ask('help', 'Show a first move').returncode, 0)

    def test_waiter_dies_with_a_fresh_heartbeat(self):
        self.lease.close()
        self.beat.unlink()
        waiter = subprocess.Popen([sys.executable, 'plan/ask.py', 'wait'], env=self.env, cwd=self.root)
        try:
            for _ in range(50):
                if self.live_now()['listening']: break
                time.sleep(.02)
            self.assertTrue(self.live_now()['listening'])
        finally:
            waiter.terminate(); waiter.wait(timeout=4)
        self.assertFalse(self.live_now()['listening'])
        self.assertEqual(self.http('/study', dict(topic="I'm stuck", at=12.5, n=0))[0], 409)

    def test_gesture_supersedes_reply_before_read(self):
        self.assertEqual(self.ask('help', "I'm stuck").stdout.strip(), '1')
        self.http('/now', dict(busy='tap', shot='desk/2'))
        self.assertNotEqual(self.ask('help', "I'm stuck").returncode, 0)
        self.assertIsNone(self.live_now())
        self.page.update(shot='desk/2', at=13, times=[1, 2, 3, 4, 0])  # result visible; page still building
        (self.data/'checking.json').write_text(json.dumps(self.page))
        self.assertNotEqual(self.ask('help', "I'm stuck").returncode, 0)
        self.page['times'][-1] = 5
        (self.data/'checking.json').write_text(json.dumps(self.page))
        self.assertEqual(self.ask('help', "I'm stuck").stdout.strip(), '2')

    def test_new_gesture_during_question(self):
        self.page.update(problem='$x=9$', times=[1, 2, 3, 4, 5])
        (self.data/'checking.json').write_text(json.dumps(self.page))
        args = ['app/tap.py', 'stuck', 'What is wanted?', '--when', 'blank', '--request', self.ask('help', "I'm stuck").stdout.strip()]
        hook = """import runpy, sys
sys.argv.pop(0)
def rendering(frame, event, arg):
    if event == 'call' and frame.f_code.co_name == 'typeset' and frame.f_code.co_filename == sys.argv[0]:
        print('rendering', flush=True); input()
sys.setprofile(rendering)
runpy.run_path(sys.argv[0], run_name='__main__')"""
        with subprocess.Popen([sys.executable, '-c', hook, *args], cwd=self.root, env=self.env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as reply:
            try:
                self.assertTrue(select.select([reply.stdout], [], [], 5)[0]); self.assertEqual(reply.stdout.readline().strip(), 'rendering')
                self.assertEqual(self.http('/now', dict(busy='tap', shot='desk/2'))[0], 200)
            finally:
                _, message = reply.communicate('\n', timeout=5)
        self.assertNotEqual(reply.returncode, 0)
        self.assertIn('no current request', message)
        self.assertFalse((self.data/'stuck.json').exists())
        self.assertNotIn('stuck', json.loads((self.data/'checking.json').read_text()))

    def test_publication_and_retirement_are_atomic(self):
        self.page.update(problem='$x=9$', times=[1, 2, 3, 4, 5])
        (self.data/'checking.json').write_text(json.dumps(self.page))
        args = ['app/tap.py', 'stuck', 'What is wanted?', '--when', 'blank', '--request', self.ask('help', "I'm stuck").stdout.strip()]
        # At the first irreversible write, the server must no longer be able to retire the request underneath it.
        hook = """import runpy, sys, fcntl, os
sys.argv.pop(0)
def recording(frame, event, arg):
    if event == 'call' and frame.f_code.co_name == 'record':
        with open(os.environ['MATHLEET_DATA']+'/study.lock', 'a') as competing:
            try: fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError: return
            raise AssertionError('request can be retired mid-publication')
sys.setprofile(recording); runpy.run_path(sys.argv[0], run_name='__main__')"""
        (self.data/'voice').write_text('off')
        subprocess.run([sys.executable, '-c', hook, *args], cwd=self.root, env=self.env, check=True)
        self.assertFalse(self.live_now()['pending'])

    def test_in_browser(self):
        pw = Path.home() / 'pw/node_modules/playwright'
        if not (pw.is_dir() and shutil.which('node') and os.environ.get('PLAYWRIGHT_BROWSERS_PATH')):
            self.skipTest('no local Playwright browser')
        source = self.data / 'algebra-0-1.json'
        lesson = json.loads((self.root / 'algebra/sections' / source.name).read_text())
        lesson['paper'][-1]['think'] = {k: ['What does "<group>" & $a<b$ mean?', 'Compare $a-b$.']
                                        for k in ('understand', 'plan', 'carry', 'look')}
        source.write_text(json.dumps(lesson))
        subprocess.run([sys.executable, 'plan/make_plan.py', source], cwd=self.root, env=self.env, check=True, capture_output=True)
        js = r"""
const [pw,url,dir,lesson]=process.argv.slice(1), fs=require('node:fs'), assert=require('node:assert/strict');
(async()=>{const b=await require(pw).chromium.launch(); try {
  const p=await b.newPage(); p.setDefaultTimeout(3500);
  for (const width of [1200,390]) {
    await p.setViewportSize({width,height:800}); await p.goto(lesson);
    const think=p.locator('details.think'), answers=think.locator('details');
    assert.equal(await answers.count(),4); assert.equal(await think.getAttribute('open'),null);
    for(let i=0; i<300 && !await think.locator(':scope > summary').evaluate(e=>e===document.activeElement); ++i) await p.keyboard.press('Tab');
    await p.keyboard.press('Enter'); assert.equal(await think.getAttribute('open'),'');
    for(let i=0;i<4;i++) {
      await p.keyboard.press('Tab'); await p.keyboard.press('Space');
      assert.equal(await think.locator('details[open]').count(),1);
      assert.equal(await answers.nth(i).getAttribute('open'),'');
      assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width);
      await p.keyboard.press('Enter');
    }
    assert((await think.innerText()).includes('"<group>" &'));
  }
  const second=await b.newPage(), tabs=[p,second];
  const state=(stage,status,stuck)=>{let at=12.5, shot='desk/1', html={lines:[],show:'Checked',problem:'',stuck:{text:'What is wanted?', first:'A move.'}};
    fs.writeFileSync(dir+'/new.json',JSON.stringify({shot,at,stage,status,lines:[],html,stuck}));fs.renameSync(dir+'/new.json',dir+'/checking.json');};
  const poll=(p,fn,arg)=>p.waitForFunction(fn,arg,{timeout:3500});
  fs.unlinkSync(dir+'/checking.json');
  for (const tab of tabs) await tab.goto(url+'/facet');
  await p.getByText('Got your double tap',{exact:true}).waitFor(); assert(!await p.locator('#stuckGo').isVisible());
  for(const [stage,status,heading] of [['reading',null,'Reading your page'],['checking',null,'Checking each step'],['done','recheck','Checked'],['done','unclear','One question first'],['done','holds','Checked'],['done',null,'Checked']]) {
    state(stage,status); await poll(p,([h])=>document.querySelector('#what').textContent===h && document.querySelector('#stuck').hidden,[heading]);
  }
  state('done','open'); fs.writeFileSync(dir+'/study-listening','');
  await p.locator('#stuckGo').click(); await second.getByText('Asked. The answer shows up here.').waitFor();
  fs.utimesSync(dir+'/study-listening',1,1); await second.getByText(/No one is listening/).waitFor();
  assert(!await second.locator('#stuckGo').isVisible()); fs.writeFileSync(dir+'/study-listening','');
  await poll(second,()=>!document.querySelector('#stuckGo').hidden && !document.querySelector('#stuckGo').disabled);
  state('done','stuck',{n:3,most:3,text:'What is wanted?'}); await p.locator('#stuckMove').waitFor(); assert(!await p.locator('#stuckGo').isVisible());
  state('done','stuck',{n:3,most:3,text:'What is wanted?',first:'A move.'}); await p.locator('#stuckFirst').waitFor(); assert(!await p.locator('#stuckMove').isVisible());
} finally {await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
"""
        subprocess.run(['node', '-e', js, pw, self.url, self.data, (self.data/'plans/algebra-0-1.html').as_uri()], check=True, timeout=60)


class LessonLookBackChecks(unittest.TestCase):
    """REQ-120/121/213: independent prompts and observations, using synthetic work."""
    def setUp(self):
        test_which.Which.setUp(self)
        self.root = ROOT
        self.tap = test_which.Which.tap.__get__(self)
        self.got = test_which.Which.got.__get__(self)

    def test_each_stage_references_problem(self):
        sys.path.insert(0, str(self.root / 'algebra'))
        import section
        think = {k: ['How could you check the radius?', 'Measure it.'] for k in section.THINK}
        think['carry'][0] = 'What do you know?'
        with self.assertRaises(SystemExit):
            section.check_think({'problem': 'Find the radius.', 'level': 'exam', 'think': think}, 'paper')

    def test_generated_lesson_literal_text_and_math(self):
        name = 'algebra-0-1.json'
        lesson = json.loads((self.root / 'algebra/sections' / name).read_text())
        p = lesson['paper'][-1]
        p['think'] = {k: ['What does <group> & $a<b$ mean here?', 'Compare <terms> & $a-b$.']
                      for k in ('understand', 'plan', 'carry', 'look')}
        source = self.data / name
        source.write_text(json.dumps(lesson))
        subprocess.run([sys.executable, 'plan/make_plan.py', source], cwd=self.root, env=self.env, check=True, capture_output=True)
        page = (self.data / 'plans' / source.with_suffix('.html').name).read_text()
        content = json.loads(re.search(r'id="data">(.*?)</script>', page, re.S)[1])
        for _, question, answer in content['paper'][-1]['think']:
            self.assertIn('&lt;group&gt; &amp;', question)
            self.assertIn('&lt;terms&gt; &amp;', answer)
            self.assertIn('class="katex"', question)
            self.assertIn('class="katex"', answer)

    def test_look_before_result_and_on_direct_build(self):
        self.got()
        self.tap('read', rows='2x=8\nx=4')
        self.tap('judge', '1 holds')
        args = ('done', 'quiet', '--skill', 's', '--say', 'Every line holds.', '--extra')
        for bad in (False, ['Why?'], 'Check again.', 'Why? Why again?'):
            with self.subTest(bad=bad):
                msg = self.tap(*args, rows=json.dumps({'look': bad}), ok=False)
                self.assertIn('one question', msg)
                self.assertFalse((self.data / 'lessons/quiet.json').exists())
        self.tap(*args, rows=json.dumps({'look': 'What changes for <terms> & $x<4$?'}))
        page = self.data / 'lessons/quiet.html'
        self.assertIn('One more look', page.read_text())
        self.assertNotIn('What changes', (self.data / 'speech').read_text())
        source = page.with_suffix('.json')
        lesson = json.loads(source.read_text())
        item = lesson['work']['items'][0]
        item['lines'][0]['status'] = 'open'
        source.write_text(json.dumps(lesson))
        r = subprocess.run([sys.executable, 'facet/make_facet.py', source, self.data / 'direct.html'], cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('every line holds', r.stderr)

    def test_only_one_look_per_page(self):
        self.got(); self.tap('read', rows='x=9\nx=9'); self.tap('judge', '1 holds')
        self.tap('done', 'look', '--say', 'Every line holds.', '--skill', 's', '--extra', rows=json.dumps({'look':'What can you check?'}))
        source = self.data/'lessons/look.json'
        page = json.loads(source.read_text())
        page['work']['items'].append({**page['work']['items'][0], 'here': False})
        source.write_text(json.dumps(page))
        output = subprocess.run([sys.executable, 'facet/make_facet.py', source, self.data/'both.html'], env=self.env, cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(output.returncode, 0)
        self.assertIn('one look', output.stderr)

    def test_my_week_no_tap_time_window(self):
        page = (self.root / 'quiz/myweek.html').read_text()
        self.assertIn('within a day', page)
        self.assertNotIn('you did after', page)

    def test_optional_look_markup(self):
        for n, extra in enumerate(({}, {'look': 'What if <terms> & $x<4$ changed?'}), 1):
            self.got(n=n)
            self.tap('read', rows='2x=8\nx=4')
            self.tap('judge', '1 holds')
            self.tap('done', 'quiet', '--skill', 's', '--say', 'Every line holds.', '--extra', rows=json.dumps(extra))
            page = (self.data / 'lessons/quiet.html').read_text()
            work = json.loads(re.search(r'id="data">(.*?)</script>', page, re.S)[1])['work']['html']
            if not extra:
                self.assertNotIn('One more look', work)
            else:
                self.assertIn('<details class="use look"><summary>One more look', work)
                self.assertIn('&lt;terms&gt; &amp;', work)
                self.assertIn('class="katex"', work.split('One more look')[1].split('</details>')[0])


class TapHelp(unittest.TestCase):
    setUp, tap, got, live = (getattr(test_which.Which, k) for k in ("setUp", "tap", "got", "live"))

    def claim(self, topic="I'm stuck"):
        return subprocess.check_output([sys.executable, 'plan/ask.py', 'help', topic],
                                       cwd=ROOT, env=self.env, text=True).strip()

    def blank(self, n=1, problem='x^2=9'):
        self.got(n=n)
        self.tap('read', rows=problem)

    def test_only_current_request_can_speak(self):
        self.blank()
        old = self.claim()
        self.blank(2, 'y=9')
        request = self.claim()
        args = ('stuck', 'What is wanted?', '--when', 'blank')
        self.tap(*args, '--request', old, ok=False)
        self.tap(*args, ok=False)
        self.assertFalse((self.data/'stuck.json').exists())
        self.tap(*args, '--request', request)
        self.tap(*args, '--request', request, ok=False)
        self.tap('first', 'An unsolicited move.', ok=False)
        move = self.claim('Show a first move')
        self.tap('read', rows='y=9\ny=7')
        self.tap('judge', '1 recheck')
        self.tap('first', 'An old move.', '--request', move, ok=False)
        self.assertNotIn('stuck', self.live())

    def test_one_question_and_suppose(self):
        self.blank()
        request = self.claim()
        for bad in ('What is wanted? What is given?', 'Imagine $3$. What changes?', 'What if you suppose $3$ instead?'):
            self.tap('stuck', bad, '--when', 'blank', '--request', request, ok=False)
        self.tap('stuck', 'Suppose the exponent were $1$. What changes?', '--when', 'blank', '--request', request)

    def test_failed_typesetting_does_not_spend_a_question(self):
        self.blank()
        req = self.claim()
        self.tap('stuck', r'What is $\badmathcommand$?', '--when', 'blank', '--request', req, ok=False)
        self.tap('stuck', 'What is wanted?', '--when', 'blank', '--request', req)
        self.assertEqual(json.loads((self.data/'stuck.json').read_text())[0]['questions'], 1)

    def test_new_blank_tap_even_with_different_tex(self):
        for n, problem in enumerate(('x^2=9', 'x^{2} = 9'), 1):
            self.blank(n, problem)
            self.tap('stuck', 'What is wanted?', '--when', 'blank', '--request', self.claim())
        rows = json.loads((self.data/'stuck.json').read_text())
        self.assertEqual([(r['next'], r['questions']) for r in rows], [('same', 1), (None, 1)])

    def test_broken_and_missing_history(self):
        log = self.data/'stuck.json'
        for bad in (None, '[', '{}', '[null, {"at": "oops"}]'):
            if bad is not None: log.write_text(bad)
            subprocess.run([sys.executable, '-c', '''import sys; sys.path.insert(0, 'home'); import stuck
assert stuck.counts()['times'] == 0
assert stuck.record('x', 'blank', [], {})['questions'] == 1
assert stuck.counts()['times'] == 1'''], env=self.env, cwd=ROOT, check=True, capture_output=True)
            if bad is not None:
                self.assertTrue(any(p.read_text() == bad for p in self.data.glob('stuck*.bak')), 'keep the damaged original')

    def test_explicit_method_and_next_line(self):
        self.blank(problem='x^2=9')
        req = self.claim()
        for question in ('Could you use the quadratic formula?', 'Could you write $x=9$ next?', 'What happens for x^2?'):
            with self.subTest(question=question):
                self.tap('stuck', question, '--when', 'blank', '--request', req, ok=False)

    def test_next_day_and_format_only_line(self):
        self.got()
        self.tap('read', rows='x^2=9\nx^2=9')
        self.tap('judge', '1 holds')
        self.tap('stuck', 'What is wanted?', '--when', 'restated', '--request', self.claim())
        self.got(n=2)
        self.tap('read', rows='x^{2}=9\nx^{2}=9')
        self.tap('judge', '1 holds')
        self.tap('done', 'check', '--say', 'Good so far.', '--skill', 's', '--unfinished')
        log = self.data/'stuck.json'
        self.assertEqual(json.loads(log.read_text())[0]['next'], 'same')
        self.tap('stuck', 'What is wanted?', '--when', 'restated', '--request', self.claim())
        rows = json.loads(log.read_text()); rows[-1]['at'] = time.time() - 25 * 3600; log.write_text(json.dumps(rows))
        self.blank(3)
        self.tap('stuck', 'What is wanted?', '--when', 'blank', '--request', self.claim())
        self.assertEqual([r['next'] for r in json.loads(log.read_text())], ['same', None, None])

    def test_first_after_losing_history(self):
        self.blank()
        self.tap('stuck', 'What is wanted?', '--when', 'blank', '--request', self.claim())
        log = self.data/'stuck.json'
        at = json.loads(log.read_text())[0]['at']
        log.write_text('[')
        self.tap('first', 'Mark the exponent.', '--request', self.claim('Show a first move'))
        row, = json.loads(log.read_text())
        self.assertEqual((row['at'], row['when'], row['questions'], row['first']), (at, 'blank', 1, True))

    def test_earlier_tap_finishes_later(self):
        subprocess.run([sys.executable, '-c', """import sys; sys.path.insert(0,'home'); import stuck
stuck.record('x','blank',[],{})
at = stuck.rows()[0]['at']
line = dict(math='x',status='holds')
stuck.tapped('x', [line], at+2)
stuck.tapped('x', [], at+1)
assert (stuck.rows()[0]['next'], stuck.rows()[0]['nextAt']) == ('same', at+1)
"""], cwd=ROOT, env=self.env, check=True)

    def test_two_workers_publishing_one_claim(self):
        self.blank()
        args = [sys.executable, 'app/tap.py', 'stuck', 'What is wanted?', '--when', 'blank', '--request', self.claim()]
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda _: subprocess.run(args, env=self.env, cwd=ROOT, capture_output=True).returncode, range(2)))
        self.assertEqual(sorted(outcomes), [0, 1])
        self.assertEqual(json.loads((self.data/'stuck.json').read_text())[0]['questions'], 1)

    def test_next_tap_before_expiry_but_read_after(self):
        self.blank()
        self.tap('stuck', 'What is wanted?', '--when', 'blank', '--request', self.claim())
        log = self.data/'stuck.json'
        rows = json.loads(log.read_text()); rows[0]['at'] = time.time() - 86410; log.write_text(json.dumps(rows))
        at = rows[0]['at'] + 86398
        (self.data/'2.txt').write_text(f'tapped at: {at}')
        self.tap('got', self.data, '2'); self.tap('read', rows='x^2=9\nx=3')
        self.tap('judge', '1 holds'); self.tap('done', 'late', '--say', 'Good so far.', '--skill', 's', '--unfinished')
        row = json.loads(log.read_text())[0]
        self.assertEqual((row['nextAt'], row['next']), (at, 'moved'))


if __name__ == "__main__":
    unittest.main()
