// Dr. QuackEvoy, the helper duck. He knows every command, suggests what to do next, and listens while you think out loud.
// He lives on top of an open laptop. At random times he flies over to something useful and says one thing about it, loops around for fun,
// or naps flat on his back on the roof of his little house: a nod to a certain cartoon beagle, drawn our own way. He never takes the keyboard, and "Stay put" stops him.
// He never gives answers. COMMANDS is the one list of commands: the /duck skill reads it too, and a test checks that none is missing.
"use strict";
{
const COMMANDS = [
  ["While you work", [
    ["/desk", "Sit with me. I tap the page when I want a look."],
    ["/check", "Look at my page now."],
    ["/stuck", "Help me get started, without the answer."],
    ["/legal", "Is this step allowed?"],
    ["/level", "Get more help or less, from 1 (nudge) to 4 (teach)."]]],
  ["When something isn’t clicking", [
    ["/explain", "Walk me through my mistake, with a picture."],
    ["/show", "Collapse it, substitute it, or see how it connects."],
    ["/connect", "Every piece, change and identity, and what leads to what."],
    ["/teach-back", "I explain it, you find the gaps."],
    ["/duck", "Bring Dr. QuackEvoy into the chat."]]],
  ["Practice", [
    ["/study", "Teach me a topic: a map of it, or step by step."],
    ["/problem", "Give me a problem."],
    ["/practice", "New problems aimed at my mistakes."],
    ["/myweek", "New problems for this week’s slips, on the My week page."],
    ["/reps", "Drill definitions and steps until they’re automatic."],
    ["/mixed", "Shuffled problems where I choose the method."],
    ["/find-mistake", "Find the error in a worked solution."],
    ["/flashcards", "Make cards from what I got wrong."]]],
  ["Tests", [
    ["/weekly-test", "Test me on this week’s mistakes."],
    ["/exam", "Count down to an exam with a daily plan."]]]];
const GESTURES = [["Double-tap", "Check every step so far."], ["Double-tap, slide along a line, hold", "Get the answer."], ["Double-tap, slide down the margin, hold", "Get the answer for those steps."]];
const QUESTIONS = ["What are you trying to find? Say it in one sentence.", "What do you know already? Say what each letter is, too.", "Which is the last line you’re completely sure of?", "Read me the next line. What did you do to get there?",
  "Why is that allowed? Name the rule.", "Try an easy number in both lines. Do they still agree?", "What would a picture of this look like?", "Where did your voice slow down just now? Look there again."];

const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const style = make("style"); style.textContent = `
#duck { position:fixed; z-index:7; left:24px; bottom:62px; width:84px; height:84px; min-height:0; padding:0; border:0; border-radius:50%; background:none; cursor:pointer; }
#duck:hover, #duck:active { background:none; transform:none; } #duck svg { width:100%; height:100%; display:block; overflow:visible; filter:drop-shadow(0 3px 5px #0003); }
#duck:focus-visible, #duckbox :focus-visible { outline:2px solid var(--pen); outline-offset:3px; }
#duck .bob { animation:duckbob 4s ease-in-out infinite; } #duck .blink { transform-box:fill-box; transform-origin:center; animation:duckblink 5.3s infinite; } #duck.quack .bill { transform-box:fill-box; transform-origin:0 0; animation:duckquack .18s 5 alternate; }
#duckbox { position:fixed; z-index:8; left:18px; bottom:156px; width:min(400px, calc(100vw - 36px)); max-height:min(600px, calc(100vh - 174px)); overflow:auto; overscroll-behavior:contain; background:var(--field); color:var(--ink); border:1px solid var(--edge); border-radius:12px; padding:18px 20px; font:16px/1.45 system-ui, sans-serif; box-shadow:0 12px 50px #000a; }
#duckbox[hidden] { display:none; } #duckbox h2 { font:400 22px/1.2 var(--serif); color:var(--pen); margin:0 40px 2px 0; } #duckbox h3 { font:600 15px/1.3 system-ui, sans-serif; color:var(--soft); margin:16px 0 6px; } #duckbox p { margin:0 0 10px; }
#duckbox button, #duckbox a { font:600 15px/1.3 system-ui, sans-serif; min-height:0; color:var(--ink); background:none; border:1px solid var(--hair); border-radius:12px; padding:9px 13px; cursor:pointer; text-decoration:none; display:inline-block; } #duckbox button:hover, #duckbox a:hover { border-color:var(--pen); }
#duckbox .x { position:absolute; right:14px; top:14px; padding:4px 11px; } #duckbox .tabs { display:flex; flex-wrap:wrap; gap:6px; margin:12px 0 4px; } #duckbox .tabs button { padding:7px 12px; border-radius:20px; } #duckbox .tabs [aria-pressed=true] { background:var(--pen); color:var(--onpen); border-color:var(--pen); }
#duckbox .c { display:grid; grid-template-columns:112px 1fr; gap:10px; width:100%; text-align:left; margin-bottom:5px; align-items:baseline; } #duckbox .c b { font:600 14px ui-monospace, monospace; color:var(--pen); } #duckbox .c span { font-weight:400; }
#duckbox .say { font:400 21px/1.35 var(--serif); min-height:4em; margin:14px 0; } #duckbox .note { color:var(--soft); font-size:14px; min-height:1.4em; margin:12px 0 0; } #duckbox dl { margin:0; } #duckbox dt { font-weight:600; } #duckbox dd { margin:0 0 7px; color:var(--soft); }
@keyframes duckbob { 50% { transform:translateY(-3px) rotate(-2deg); } } @keyframes duckblink { 0%,95%,100% { transform:scaleY(1); } 97.5% { transform:scaleY(.1); } } @keyframes duckquack { to { transform:rotate(9deg); } }
#duck .flap { display:none; transform-box:fill-box; transform-origin:60% 100%; } #duck.fly .flap { display:block; animation:duckflap .16s infinite alternate; } #duck.fly .rest { display:none; } #duck.left svg { transform:scaleX(-1); } #duck { will-change:transform; }
#ducksay { position:fixed; z-index:8; width:max-content; max-width:min(330px, calc(100vw - 24px)); background:var(--ink); color:var(--bg); border-radius:12px; padding:13px 16px; font:16px/1.4 system-ui, sans-serif; box-shadow:0 8px 30px #000a; } #ducksay[hidden] { display:none; } #ducksay p { margin:0 0 10px; }
#ducksay button, #ducksay a { font:600 14px/1.3 system-ui, sans-serif; min-height:0; display:inline-block; margin:0 6px 0 0; padding:7px 13px; border-radius:18px; border:1px solid currentColor; background:none; color:inherit; cursor:pointer; text-decoration:none; } #ducksay .do { background:var(--bg); color:var(--ink); } #ducksay :focus-visible { outline:2px solid #201703; outline-offset:2px; }
#ducktop { position:fixed; z-index:6; left:8px; bottom:4px; width:118px; pointer-events:none; } #ducktop svg, #duckhouse svg { display:block; width:100%; height:auto; overflow:visible; } #ducktop text { font:600 17px "STIX Two Text", Palatino, serif; } #ducktop .cursor { animation:duckcursor 1.1s steps(1) infinite; } @keyframes duckcursor { 50% { opacity:0; } }
#duckhouse { position:fixed; z-index:6; right:26px; bottom:0; width:158px; pointer-events:none; opacity:0; transform:translateY(24px); transition:opacity .7s, transform .7s; } #duckhouse.up { opacity:1; transform:none; }
#duckhouse .z { opacity:0; animation:duckz 4.5s infinite; } #duckhouse .z:nth-of-type(2) { animation-delay:1.2s; } #duckhouse .z:nth-of-type(3) { animation-delay:2.4s; } @keyframes duckz { 0% { opacity:0; transform:translate(0,14px); } 30%,70% { opacity:1; } 100% { opacity:0; transform:translate(8px,-14px); } }
#duck .scarf { display:none; } #duck.fly .scarf { display:block; } #duck.fly .scarf path { transform-box:fill-box; transform-origin:100% 50%; animation:duckscarf .3s infinite alternate; } @keyframes duckscarf { to { transform:rotate(9deg) scaleX(.93); } }
#duck .lying { display:none; } #duck.nap svg > g { display:none; } #duck.nap svg > .lying { display:block; } #duck .lying .belly { transform-box:fill-box; transform-origin:50% 100%; animation:duckbreathe 3.6s ease-in-out infinite; } @keyframes duckbreathe { 50% { transform:scaleY(1.09); } }
@keyframes duckflap { from { transform:scaleY(1) rotate(-8deg); } to { transform:scaleY(-.55) rotate(6deg); } }
@media (max-width:640px) { #duck { width:64px; height:64px; left:22px; bottom:60px; } #duckbox { left:18px; bottom:132px; max-height:calc(100vh - 150px); } }
@media (prefers-reduced-motion:reduce) { #duck *, #ducktop *, #duckhouse * { animation:none !important; } #duckhouse .z { opacity:1; } }`;
document.head.append(style);

const duck = make("button"); duck.id = "duck"; duck.type = "button"; duck.title = "Dr. QuackEvoy"; duck.setAttribute("aria-label", "Dr. QuackEvoy, the helper duck: commands and help"); duck.setAttribute("aria-expanded", "false"); duck.setAttribute("aria-controls", "duckbox");
duck.innerHTML = `<svg viewBox="0 0 120 120" aria-hidden="true"><g stroke="#59608a" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round">
<path d="M52 104l-3 10h-8M70 104l3 10h8" fill="none" stroke="#f09a36" stroke-width="5"/><g class="bob">
<path d="M12 62C20 66 28 68 36 66C46 60 56 60 66 62L92 58C98 78 90 106 60 107C32 108 14 90 12 62Z" fill="#15161f"/><path class="rest" d="M30 78C40 70 58 72 66 82C60 96 40 98 30 78Z" fill="#262a40"/><path class="flap" d="M36 82C14 62 4 38 12 14C26 22 34 30 40 40C46 34 52 34 56 38C64 54 66 70 62 84Z" fill="#262a40"/><path d="M38 82Q48 90 60 85" fill="none"/>
<circle cx="74" cy="40" r="27" fill="#15161f"/><path d="M66 14Q68 4 76 6Q72 9 75 14" fill="#15161f"/>
<g class="bill"><path d="M92 50Q108 50 114 57Q104 64 90 60Z" fill="#d97f1f" stroke="#7a430d"/></g><path d="M90 42Q106 42 117 54Q102 57 88 55Q84 48 90 42Z" fill="#f5a63d" stroke="#7a430d"/></g></g>
<g class="scarf"><path d="M58 62C40 58 24 66 6 58C14 68 8 72 2 76C24 82 42 74 60 70Z" fill="#c8323c" stroke="#7c1c24"/></g><g class="bob"><g class="blink"><ellipse cx="66" cy="38" rx="6" ry="7" fill="#fff"/><ellipse cx="89" cy="36" rx="5.5" ry="7" fill="#fff"/><circle cx="68" cy="39" r="3.2" fill="#0a0a10"/><circle cx="91" cy="37" r="3.2" fill="#0a0a10"/></g>
<g fill="#bfe0ff24" stroke="#f0cb7e" stroke-width="3"><circle cx="66" cy="38" r="11.5"/><circle cx="90" cy="36" r="10.5"/><path d="M77.5 36Q79 34 80 35M54.5 37L46 34" fill="none"/></g></g>
<g class="lying" stroke="#59608a" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"><path d="M92 82L95 62L105 60M103 85L108 67L118 66" fill="none" stroke="#f09a36" stroke-width="5"/><path d="M106 90Q117 84 121 90Q116 101 104 103Z" fill="#15161f"/><path class="belly" d="M34 107Q38 74 72 72Q108 73 112 96Q111 107 100 107Z" fill="#15161f"/><path d="M58 90Q74 84 84 94Q82 112 66 120Q58 108 58 90Z" fill="#262a40"/>
<circle cx="28" cy="83" r="24" fill="#15161f"/><path d="M6 92Q-4 92 -3 100Q3 97 8 99" fill="#15161f"/><path d="M20 61Q18 46 25 39Q35 44 38 61Q29 66 20 61Z" fill="#f5a63d" stroke="#7a430d"/><path d="M30 63Q32 50 25 39" fill="none" stroke="#7a430d"/>
<g fill="#bfe0ff24" stroke="#f0cb7e" stroke-width="3"><circle cx="16" cy="77" r="10"/><circle cx="39" cy="77" r="10.5"/><path d="M26 75Q28 73 29 75" fill="none"/></g><path d="M11 77Q16 82 21 77M34 77Q39 82 44 77" fill="none" stroke="#fff" stroke-width="2.5"/></g></svg>`;

const box = make("section"); box.id = "duckbox"; box.hidden = true; box.setAttribute("aria-label", "Dr. QuackEvoy");
const close = make("button", "x", "×"), tabs = make("div", "tabs"), body = make("div"), note = make("p", "note"); close.type = "button"; close.setAttribute("aria-label", "Close"); note.setAttribute("role", "status");
const perch = make("button"); perch.type = "button"; perch.style.marginTop = "14px";
box.append(close, make("h2", "", "Dr. QuackEvoy"), make("p", "", "Forgot a command? Stuck? Quack at me."), tabs, body, note, perch);
const button = (text, act, cls) => { const b = make("button", cls, text); b.type = "button"; b.onclick = act; return b; };
async function copy(command) { try { await navigator.clipboard.writeText(command); note.textContent = `Copied ${command}. Paste it to Claude.`; } catch { note.textContent = `Type ${command} to Claude.`; } }
function row([name, what]) { const b = button("", () => copy(name), "c"); b.append(make("b", "", name), make("span", "", what)); return b; }
const know = name => row(COMMANDS.flatMap(c => c[1]).find(c => c[0] === name));

// What is worth doing now, most useful first. `at` is the part of the main menu it is about.
function study(s) {
  const out = [], days = s.exam ? Math.round((new Date(s.exam.date + "T12:00") - new Date(s.today + "T12:00")) / 864e5) : -1, due = s.drills.filter(d => d.due), cards = due.reduce((n, d) => n + d.due, 0), next = s.modules.find(m => !m.done), mine = s.pages?.[0];
  if (mine) out.push({ why:`Your page is still open: ${mine.title}`, url:"/mypage", label:"Back to my page", at:"#mine" });
  if (s.working) out.push({ why:`You left a problem unfinished: ${s.working.topic}`, command:"/desk", at:"#mine" });
  if (days >= 0 && days <= 7) out.push({ why:`${s.exam.name} is ${days === 0 ? "today" : days === 1 ? "tomorrow" : `in ${days} days`}`, command:"/weekly-test", at:"#exam" });
  if (cards) out.push({ why:`${cards} ${cards === 1 ? "card is" : "cards are"} due`, url:`/data/drills/${due[0].name}.html#cards`, label:"Review them", at:"#quick" });
  if (s.unfixed) out.push({ why:`${s.unfixed} ${s.unfixed === 1 ? "mistake" : "mistakes"} still to fix`, command:"/practice", at:"#slips" });
  if (next) out.push({ why:`Next up: ${next.title}`, command:"/reps", at:"#more" });
  return out;
}

const VIEWS = {
  "Commands"() {
    const taps = make("dl"); for (const [how, what] of GESTURES) taps.append(make("dt", "", how), make("dd", "", what));
    return [...COMMANDS.flatMap(([title, list]) => [make("h3", "", title), ...list.map(row)]), make("h3", "", "On your page, once /desk is running"), taps];
  },
  "What now?"() {
    const spot = make("div"); spot.append(make("p", "", "Let me look at your notes…"));
    fetch("/state").then(r => r.json()).then(s => {
      const ideas = study(s).map(i => { const d = make("div"), a = make("a", "", i.label); a.href = i.url || "#"; d.append(make("h3", "", i.why), i.url ? a : know(i.command)); return d; });
      if (!ideas.length) ideas.push(make("h3", "", "A clean pond! Start with a problem"), know("/problem"));
      spot.replaceChildren(...ideas.slice(0, 3));
    }).catch(() => spot.replaceChildren(make("p", "", "I can’t reach your notes. Is MathLeet still running? Start it with make.")));
    return [spot];
  },
  "Think out loud"() {
    let at = 0; const say = make("p", "say"), next = button("", () => { at = at < QUESTIONS.length ? at + 1 : 0; show(); }), wrap = make("div"); say.setAttribute("aria-live", "polite");
    const show = () => { const over = at === QUESTIONS.length; say.textContent = over ? "Did you find it? If not, let Claude listen or take a look." : QUESTIONS[at]; next.textContent = over ? "Start again" : "Next question"; wrap.replaceChildren(...(over ? [row(["/teach-back", "I explain it, you find the gaps."]), row(["/check", "Look at my page now."])] : [])); };
    show(); return [make("p", "", "Tell me about your problem, out loud. I’m only a duck, so explain everything. I’m not recording."), say, wrap, next];
  } };
function view(name) { note.textContent = ""; for (const b of tabs.children) b.setAttribute("aria-pressed", b.textContent === name); body.replaceChildren(...VIEWS[name]()); box.scrollTop = 0; }
for (const name of Object.keys(VIEWS)) tabs.append(button(name, () => view(name)));
function open(on) { box.hidden = !on; duck.setAttribute("aria-expanded", on); if (on) { view("Commands"); duck.classList.remove("quack"); void duck.offsetWidth; duck.classList.add("quack"); tabs.firstChild.focus({ preventScroll:true }); } else duck.focus({ preventScroll:true }); }
duck.onclick = () => open(box.hidden); close.onclick = () => open(false);
box.addEventListener("keydown", e => { if (e.key === "Escape") { e.stopPropagation(); open(false); } else if (/^(Arrow|w$|s$)/.test(e.key)) e.stopPropagation(); });
box.addEventListener("wheel", e => e.stopPropagation(), { passive:true });   // in the cathedral, scrolling walks
const laptop = make("div"), house = make("div"); laptop.id = "ducktop"; house.id = "duckhouse"; for (const e of [laptop, house]) e.setAttribute("aria-hidden", "true");
laptop.innerHTML = `<svg viewBox="0 0 160 92"><path d="M26 8Q26 3 31 3H129Q134 3 134 8V72H26Z" fill="#3b3f5c" stroke="#8b91bd" stroke-width="2"/><path d="M33 10H127V66H33Z" fill="#0d1024"/><text x="41" y="33" fill="#f0cb7e">p → q</text><text x="41" y="55" fill="#bfe0ff">∴ quack<tspan class="cursor">_</tspan></text><path d="M26 72H134L156 86Q157 90 152 90H8Q3 90 4 86Z" fill="#5a5f85" stroke="#8b91bd" stroke-width="2"/><path d="M34 76H126L131 81H29Z" fill="#2b2e47"/></svg>`;
house.innerHTML = `<svg viewBox="0 0 200 160"><path d="M34 74H166V158H34Z" fill="#2c6f78" stroke="#123b41" stroke-width="3"/><path d="M34 96H166M34 118H166M34 140H166" stroke="#123b41" stroke-width="1.5"/><path d="M72 158V118Q72 92 100 92Q128 92 128 118V158Z" fill="#0b1a20"/><path d="M38 34H162L188 80H12Z" fill="#e0a33a" stroke="#7a4f0d" stroke-width="3" stroke-linejoin="round"/><path d="M29 50H171M20 65H180" stroke="#7a4f0d" stroke-width="1.5"/><path d="M34 34H166" stroke="#7a4f0d" stroke-width="7" stroke-linecap="round"/><rect x="66" y="80" width="68" height="17" rx="3" fill="#f3eee2" stroke="#123b41"/><text x="100" y="93" text-anchor="middle" fill="#201703" style="font:700 12px system-ui">DR. Q</text>
<g fill="#f0cb7e" style="font:italic 22px Palatino, serif"><text class="z" x="22" y="-52">z</text><text class="z" x="4" y="-76">z²</text><text class="z" x="-16" y="-102">z³</text></g></svg>`;
document.body.append(laptop, house, duck, box);

// ---------- flying ----------
const bubble = make("div"), still = matchMedia("(prefers-reduced-motion:reduce)"), pause = ms => new Promise(done => setTimeout(done, ms)); bubble.id = "ducksay"; bubble.hidden = true; bubble.setAttribute("role", "status"); document.body.append(bubble);
try { for (const k of Object.keys(localStorage)) if (k.startsWith("mathreps:")) { const n = k.replace("mathreps:", "mathleet:"); if (localStorage.getItem(n) === null) localStorage.setItem(n, localStorage.getItem(k)); } } catch {}   // what was saved under the old name, Math_Reps
let flies = true, out = false, where = [0, 0], turnN = 0, leave = null; try { flies = localStorage.getItem("mathleet:duckfly") !== "0"; } catch {}
function settle(on) { flies = on; perch.textContent = on ? "Stay put, please" : "You can fly again"; try { localStorage.setItem("mathleet:duckfly", on ? "1" : "0"); } catch {} }
perch.onclick = () => settle(!flies); settle(flies);
window.duck = { flies: () => flies, settle, commands: COMMANDS.flatMap(c => c[1]) };   // for Settings on the main menu
async function glide(to) {
  const [x0, y0] = where, [x1, y1] = to, far = Math.hypot(x1 - x0, y1 - y0); where = to;
  if (far > 4 && !still.matches) {
    const mid = [(x0 + x1) / 2, Math.min(y0, y1) - Math.min(170, far * .35)], path = Array.from({ length:25 }, (_, i) => { const t = i / 24, u = 1 - t; return { transform:`translate(${u * u * x0 + 2 * u * t * mid[0] + t * t * x1}px, ${u * u * y0 + 2 * u * t * mid[1] + t * t * y1}px)` }; });
    duck.classList.toggle("left", x1 < x0); duck.classList.add("fly"); try { await duck.animate(path, { duration:Math.max(1300, Math.min(3400, far * 3)), easing:"ease-in-out" }).finished; } catch {}
  }
  duck.style.transform = x1 || y1 ? `translate(${x1}px, ${y1}px)` : ""; duck.classList.remove("fly", "left");
}
// Where to land: on the top right corner of the thing he is talking about, if it is on screen.
function landing(at) {
  const size = duck.offsetWidth, home = [duck.offsetLeft, duck.offsetTop], r = at && document.querySelector(at)?.getBoundingClientRect(), seen = r && r.width && r.top > 40 && r.top < innerHeight - 200;
  const x = seen ? Math.min(r.right - size - 10, innerWidth - size - 20) : innerWidth * (.35 + Math.random() * .4), y = seen ? Math.max(8, r.top - size * .72) : innerHeight * (.2 + Math.random() * .25);
  return [x - home[0], y - home[1]];
}
function thoughts(s) {
  const own = study(s), more = [{ why:QUESTIONS[Math.floor(Math.random() * QUESTIONS.length)], think:true }, { why:"On your page, a double tap checks every step so far. The hint button is on the screen." }];
  if (typeof CORRIDORS !== "undefined") { const i = Math.floor(Math.random() * CORRIDORS.length), c = CORRIDORS[i]; more.unshift({ why:`${WINGS[c[0]].n} and ${WINGS[c[1]].n} are connected. ${c[3]}.`, corridor:i, at:"#map" }); }
  return own.flatMap((idea, i) => more[i] ? [idea, more[i]] : [idea]).concat(more.slice(own.length));   // something to do, then something to think about
}
const busy = () => document.hidden || !box.hidden || !!document.querySelector("#doors:not([hidden]):not(.open) #enter") || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
async function visit() {
  if (out || !flies || busy()) return; out = true;
  try {
    const list = thoughts(await (await fetch("/state")).json()), idea = list[turnN++ % list.length];
    await glide(still.matches ? [0, 0] : landing(idea.at)); if (!box.hidden) return;
    const gone = new Promise(done => leave = done), act = (text, fn, cls) => { const b = make("button", cls, text); b.type = "button"; b.onclick = fn; return b; }; bubble.replaceChildren(make("p", "", idea.why + (/[.?!]$/.test(idea.why) ? "" : ".")));
    if (idea.url) { const a = make("a", "do", idea.label); a.href = idea.url; bubble.append(a); }
    if (idea.command) bubble.append(act(`Copy ${idea.command}`, async e => { const b = e.target; await copy(idea.command); b.textContent = note.textContent; }, "do"));
    if (idea.corridor != null && window.showCorridor) bubble.append(act("Show me", () => { window.showCorridor(idea.corridor); leave(); }, "do"));
    if (idea.think) bubble.append(act("Think it through", () => { leave(); open(true); view("Think out loud"); }, "do"));
    bubble.append(act("Thanks", () => leave()), act("Stay put", () => { settle(false); leave(); })); bubble.hidden = false;
    const d = duck.getBoundingClientRect(), w = bubble.offsetWidth, h = bubble.offsetHeight, beside = d.left > w + 20 ? d.left - w - 8 : d.right + 8;
    bubble.style.left = Math.max(12, Math.min(innerWidth - w - 12, beside)) + "px"; bubble.style.top = Math.max(12, Math.min(innerHeight - h - 12, d.top + 6)) + "px";
    duck.classList.add("quack"); setTimeout(() => duck.classList.remove("quack"), 900);
    await Promise.race([gone, (async () => { await pause(14000); while (bubble.matches(":hover, :focus-within")) await pause(1000); })()]);
  } catch {} finally { bubble.hidden = true; leave = null; await glide([0, 0]); out = false; }
}
const between = (a, b) => a + Math.random() * (b - a);
// Loop around the page, just for fun.
async function swoop() {
  if (out || !flies || busy() || still.matches) return; out = true;
  try { for (let n = 1 + Math.floor(Math.random() * 3); n > 0 && box.hidden; n--) { await glide(landing()); await pause(between(200, 1500)); } } finally { await glide([0, 0]); out = false; }
}
// Nap on the roof, flat on his back, feet in the air. A click wakes him.
const DREAMS = ["It was a dark and stormy proof…", "Here’s the famous flying duck, high above the x-axis…", "Happiness is a warm derivative.", "Zzz… let ε be greater than zero… zzz…"];
async function nap() {
  if (out || !flies || busy()) return; out = true;
  try {
    house.classList.add("up"); await pause(500);
    const h = house.getBoundingClientRect(), size = duck.offsetWidth, ridge = h.bottom - house.offsetHeight * (1 - 32 / 160);
    await glide([h.left + h.width / 2 - size / 2 - duck.offsetLeft, ridge - size * .89 - duck.offsetTop]); if (!box.hidden) return;
    duck.classList.add("nap"); const woken = new Promise(done => leave = done);
    if (Math.random() < .6) { bubble.replaceChildren(make("p", "", DREAMS[Math.floor(Math.random() * DREAMS.length)])); bubble.firstChild.style.margin = 0; bubble.hidden = false; const d = duck.getBoundingClientRect(); bubble.style.left = Math.max(12, d.left - bubble.offsetWidth - 46) + "px"; bubble.style.top = d.top - 4 + "px"; setTimeout(() => { if (duck.classList.contains("nap")) bubble.hidden = true; }, 6500); }
    await Promise.race([woken, pause(between(14000, 32000))]);
  } finally { bubble.hidden = true; leave = null; duck.classList.remove("nap"); await glide([0, 0]); house.classList.remove("up"); out = false; }
}
duck.addEventListener("click", () => leave?.());
const MOODS = { visit, swoop, nap }; window.duckMood = name => MOODS[name]();   // to try one: duckMood("nap")
setTimeout(function again() { const dice = Math.random(); (dice < .45 ? visit : dice < .72 ? nap : swoop)(); setTimeout(again, between(20000, 95000)); }, between(5000, 14000));
}
