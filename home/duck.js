// Dr. QuackEvoy, the mascot and helper (REQ-442 to REQ-445). The server puts him on every page (with_duck in app/server.py).
// He sleeps on the roof of his doghouse until he is clicked. Now and then he makes himself a coffee or flies a round: a nod to a certain cartoon beagle, drawn our own way.
// Awake, he explains the page he is on, gives a tour of MathLeet, or answers a typed question. What he explains is written in home/guide.json, and home/duck.py asks Claude the rest.
// He never gives the answer to a problem. COMMANDS is the one list of commands: the /duck skill reads it too, and a test checks that none is missing.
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
const button = (text, act, cls) => { const b = make("button", cls, text); b.type = "button"; b.onclick = act; return b; };
const pause = ms => new Promise(done => setTimeout(done, ms)), between = (a, b) => a + Math.random() * (b - a), still = matchMedia("(prefers-reduced-motion:reduce)");
const seen = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
try { for (const k of Object.keys(localStorage)) if (k.startsWith("mathreps:")) { const n = k.replace("mathreps:", "mathleet:"); if (localStorage.getItem(n) === null) localStorage.setItem(n, localStorage.getItem(k)); } } catch {}   // what was saved under the old name, Math_Reps
const keep = (key, value) => { try { if (value === undefined) return localStorage.getItem("mathleet:" + key); localStorage.setItem("mathleet:" + key, value); } catch { return null; } };

const style = make("style"); style.textContent = `
#duckhome { --w:98px; position:fixed; z-index:30; right:14px; bottom:0; width:var(--w); height:calc(var(--w) * 1.14); pointer-events:none; font:16px/1.45 var(--sans, system-ui, sans-serif); } body:has(#wayback) #duckhome { bottom:66px; }
#duckhome > svg { position:absolute; left:0; bottom:0; width:100%; display:block; overflow:visible; }
#duck { position:absolute; left:20%; bottom:54%; width:60%; aspect-ratio:1; min-height:0; margin:0; padding:0; border:0; border-radius:40%; background:none; cursor:pointer; pointer-events:auto; will-change:transform; } #duck:hover, #duck:active { background:none; border:0; transform:none; } #duck::after { content:""; position:absolute; inset:0 -28% -95%; }
#duck svg { width:100%; height:100%; display:block; overflow:visible; } #duck.right svg { transform:scaleX(-1); } #duck.away::after { display:none; }
#duck:focus-visible, #duckbox :focus-visible, #ducktour :focus-visible { outline:2px solid var(--pen); outline-offset:3px; }
#duck .up, #duck .mug, #duck .scarf, #duck .flap { display:none; } #duck:not([data-pose=sleep]) .up { display:block; } #duck:not([data-pose=sleep]) .down { display:none; } #duck[data-pose=coffee] .mug, #duck[data-pose=fly] :is(.scarf, .flap) { display:block; } #duck:is([data-pose=coffee], [data-pose=fly]) .wing { display:none; } #duck[data-pose=fly] .legs { transform:rotate(-38deg); transform-origin:70px 104px; }
#duck .belly, #duck .lid, #duck .flap, #duck .scarf { transform-box:fill-box; } #duck .belly { transform-origin:50% 100%; animation:duckbreathe 4.2s ease-in-out infinite; } #duck .lid { transform-origin:50% 0; transform:scaleY(0); animation:duckblink 5.3s infinite; } #duck .flap { transform-origin:30% 100%; animation:duckflap .17s infinite alternate; } #duck .scarf { transform-origin:0 50%; animation:duckscarf .3s infinite alternate; }
#duck .speck { opacity:0; transform-box:fill-box; transform-origin:center; animation:ducktwinkle 4.6s ease-in-out infinite; } #duck .sip { transform-box:view-box; transform-origin:62px 92px; animation:ducksip 6s ease-in-out infinite; } #duck .steam { opacity:0; animation:ducksteam 2.6s infinite; } #duck .steam + .steam { animation-delay:1.1s; } #duck.hop svg { animation:duckhop .38s; }
#duckhome .z { opacity:0; animation:duckz 5.4s infinite; } #duckhome .z:nth-of-type(2) { animation-delay:1.3s; } #duckhome .z:nth-of-type(3) { animation-delay:2.6s; } #duckhome:not(.asleep) .zs { display:none; }
@keyframes duckbreathe { 50% { transform:scaleY(1.08); } } @keyframes duckblink { 0%,95%,100% { transform:scaleY(0); } 97.5% { transform:scaleY(1); } } @keyframes duckflap { from { transform:scaleY(1) rotate(6deg); } to { transform:scaleY(-.5) rotate(-6deg); } } @keyframes duckscarf { to { transform:rotate(-9deg) scaleX(.93); } } @keyframes duckhop { 40% { transform:translateY(-9px); } }
@keyframes ducktwinkle { 0%,62%,100% { opacity:0; transform:scale(.3); } 78% { opacity:.95; transform:scale(1); } } @keyframes ducksip { 0%,40%,82%,100% { transform:none; } 52%,70% { transform:translate(-1px,-17px) rotate(13deg); } } @keyframes ducksteam { 0% { opacity:0; transform:translateY(5px); } 40% { opacity:.8; } 100% { opacity:0; transform:translateY(-8px); } } @keyframes duckz { 0% { opacity:0; transform:translate(0,12px); } 30%,70% { opacity:.9; } 100% { opacity:0; transform:translate(-7px,-12px); } }
#duckbox, #ducktour { position:fixed; z-index:32; box-sizing:border-box; color:var(--ink); background:var(--field); border:1px solid var(--edge); border-radius:14px; box-shadow:0 14px 44px #0000003d; font:16px/1.5 var(--sans, system-ui, sans-serif); text-align:left; } #duckbox[hidden], #ducktour[hidden], #duckring[hidden] { display:none; }
#duckbox { right:16px; bottom:132px; width:min(400px, calc(100vw - 32px)); max-height:calc(100vh - 148px); overflow:auto; overscroll-behavior:contain; padding:18px 20px 16px; }
:is(#duckbox, #ducktour) :is(p, h2, h3, dl, dd) { margin:0; padding:0; max-width:none; } #duckbox h2 { font:400 22px/1.3 var(--serif, Georgia, serif); color:var(--ink); margin:0 44px 8px 0; } #duckbox h3 { font:600 14px/1.4 var(--sans, system-ui, sans-serif); color:var(--soft); margin:16px 0 6px; } #duckbox p + p { margin-top:8px; }
:is(#duckbox, #ducktour) :is(button, a) { font:500 15px/1.35 var(--sans, system-ui, sans-serif); min-height:0; width:auto; margin:0; color:var(--ink); background:none; border:1px solid var(--edge); border-radius:9px; padding:8px 14px; cursor:pointer; text-decoration:none; display:inline-block; text-align:left; } :is(#duckbox, #ducktour) :is(button, a):hover { border-color:var(--pen); color:var(--pen); background:none; } :is(#duckbox, #ducktour) button:disabled { opacity:.5; cursor:default; }
:is(#duckbox, #ducktour) .do { background:var(--ink); border-color:var(--ink); color:var(--bg); } :is(#duckbox, #ducktour) .do:hover { background:var(--pen); border-color:var(--pen); color:var(--onpen); }
#duckbox .x { position:absolute; right:12px; top:13px; padding:3px 10px; border-color:transparent; color:var(--soft); font-size:18px; } #duckbox .row, #ducktour .row { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-top:14px; } #duckbox .less { gap:4px 16px; margin-top:16px; padding-top:12px; border-top:1px solid var(--hair); } #duckbox .less button { border:0; padding:3px 0; color:var(--soft); font-weight:400; } #duckbox .less button:hover { color:var(--pen); }
#duckbox form { display:flex; gap:8px; align-items:stretch; margin:16px 0 0; padding:0; border:0; } #duckbox input { flex:1; width:auto; max-width:none; min-width:0; min-height:0; margin:0; box-sizing:border-box; font:16px/1.4 var(--sans, system-ui, sans-serif); padding:8px 12px; color:var(--ink); background:var(--bg); border:1px solid var(--edge); border-radius:9px; } #duckbox .note { color:var(--soft); font-size:14px; margin-top:8px; }
#duckbox .asked { color:var(--soft); margin-top:14px; } #duckbox .said { margin-top:6px; white-space:pre-wrap; overflow-wrap:anywhere; } #duckbox .c { display:grid; grid-template-columns:112px 1fr; gap:10px; width:100%; margin-bottom:5px; align-items:baseline; } #duckbox .c b { font:600 14px ui-monospace, monospace; color:var(--pen); } #duckbox .c span { font-weight:400; } #duckbox .think { font:400 21px/1.35 var(--serif, Georgia, serif); min-height:4em; margin:14px 0; } #duckbox dt { font-weight:600; } #duckbox dd { margin:0 0 7px; color:var(--soft); }
#duckring { position:fixed; z-index:28; pointer-events:none; border:2px solid var(--pen); border-radius:12px; box-shadow:0 0 0 200vmax #0b0d1080; transition:left .3s, top .3s, width .3s, height .3s; } #duckring.none { border-color:transparent; }
#ducktour { width:min(380px, calc(100vw - 24px)); padding:16px 18px; } #ducktour .where { color:var(--soft); font-size:14px; } #ducktour .say { font:400 20px/1.35 var(--serif, Georgia, serif); margin-top:4px; } #ducktour .why { margin-top:8px; } #ducktour .say b, #ducktour .why b { font-weight:600; } #ducktour .row span { flex:1; }
body:not(.duckflat) { padding-bottom:134px !important; }
@media (max-width:760px) { #duckhome { --w:80px; right:8px; } #duckbox { right:12px; bottom:108px; width:calc(100vw - 24px); max-height:calc(100vh - 124px); } body:not(.duckflat) { padding-bottom:112px !important; } }
@media (prefers-reduced-motion:reduce) { #duckhome *, #duckring { animation:none !important; transition:none !important; } #duckhome .z { opacity:.9; } #duck .steam { opacity:.7; } #duck .speck { opacity:.55; } }
@media print { #duckhome, #duckbox, #ducktour, #duckring { display:none !important; } body:not(.duckflat) { padding-bottom:0 !important; } }`;
document.head.append(style);

// ---------- how he looks ----------
const INK = "#15161d", EDGE = "#666d96", BILL = "#c8560f", DARK = "#7d3206";
const glasses = (x, y) => `<g fill="none" stroke-linejoin="round"><path d="M${x + 47} ${y + 7}L${x + 56} ${y + 4}" stroke="#d9dced" stroke-width="5"/><g stroke="#d9dced" stroke-width="7"><rect x="${x}" y="${y}" width="21" height="19" rx="5"/><rect x="${x + 26}" y="${y}" width="21" height="19" rx="5"/></g><g stroke="#23252f" stroke-width="4"><rect x="${x}" y="${y}" width="21" height="19" rx="5"/><rect x="${x + 26}" y="${y}" width="21" height="19" rx="5"/></g></g><rect x="${x + 20.5}" y="${y + 5}" width="6" height="8" rx="1" fill="#fff"/>`;
// His feathers shimmer, as a real black duck's do: a band of green and violet glides over them, and small specks catch the light.
const SHEEN = `<defs><linearGradient id="ducksheen" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="120" y2="60" spreadMethod="repeat"><stop offset="0" stop-color="#2fd6b0" stop-opacity="0"/><stop offset=".3" stop-color="#2fd6b0" stop-opacity=".2"/><stop offset=".5" stop-color="#5b8cff" stop-opacity=".24"/><stop offset=".7" stop-color="#b06bff" stop-opacity=".2"/><stop offset="1" stop-color="#b06bff" stop-opacity="0"/>${still.matches ? "" : '<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="120 60" dur="9s" repeatCount="indefinite"/>'}</linearGradient></defs>`;
const sheen = (...paths) => `<g fill="url(#ducksheen)" stroke="none">${paths.map(d => `<path d="${d}"/>`).join("")}</g>`;
const glitter = (...specks) => `<g stroke="none" fill="#eef4ff">${specks.map(([x, y, r], i) => `<path class="speck" style="animation-delay:${-(i * 1.37 % 4.6).toFixed(2)}s" d="M${x} ${y - r}L${x + r * .28} ${y - r * .28}L${x + r} ${y}L${x + r * .28} ${y + r * .28}L${x} ${y + r}L${x - r * .28} ${y + r * .28}L${x - r} ${y}L${x - r * .28} ${y - r * .28}Z"/>`).join("")}</g>`;
const ART = `<svg viewBox="0 0 120 120" aria-hidden="true">${SHEEN}<g stroke="${EDGE}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
<g class="up"><g class="legs" fill="none" stroke="${BILL}" stroke-width="5"><path d="M60 102V114L51 117M78 102V114L69 117"/></g><path class="scarf" d="M62 62C82 56 96 66 116 56C108 68 114 72 119 78C98 84 80 76 62 72Z" fill="#b3362c" stroke="#6d1b15"/>
<path d="M90 72Q108 70 116 57Q121 82 106 96Q94 108 68 108Q40 108 38 86Q38 70 52 62Z" fill="${INK}"/>${sheen("M90 72Q108 70 116 57Q121 82 106 96Q94 108 68 108Q40 108 38 86Q38 70 52 62Z")}<path class="wing" d="M66 78Q84 70 100 82Q92 100 74 98Q62 92 66 78Z" fill="#292c3c"/><path class="flap" d="M62 84C58 58 72 30 98 14C104 30 102 42 98 50C104 50 108 54 108 60C100 76 86 86 74 90Z" fill="#292c3c"/>
${glitter([104, 80, 3.4], [92, 96, 2.6], [50, 92, 3], [112, 68, 2.4], [70, 102, 2.2], [84, 84, 2.8])}<circle cx="52" cy="41" r="27" fill="${INK}"/>${sheen("M52 14A27 27 0 1 1 51.9 14Z")}${glitter([40, 20, 2.8], [66, 21, 2.4], [74, 54, 2.4])}<path d="M50 15Q46 4 56 3Q54 8 60 9Q56 11 58 16" fill="${INK}"/>
<path d="M44 58Q30 68 12 62Q20 58 40 54Z" fill="${DARK}" stroke="${DARK}"/><path d="M50 51Q38 43 20 47Q3 49 0 58Q8 64 26 61Q42 61 50 57Z" fill="${BILL}" stroke="${DARK}"/><path d="M15 52L20 51" stroke="${DARK}" fill="none"/>
<g stroke="none"><rect x="27" y="27" width="21" height="19" rx="5" fill="#fff"/><rect x="53" y="27" width="21" height="19" rx="5" fill="#fff"/><circle cx="36" cy="38" r="4" fill="#0a0a10"/><circle cx="61" cy="38" r="4" fill="#0a0a10"/><g class="lids"><rect class="lid" x="27" y="27" width="21" height="19" rx="5" fill="#292c3c"/><rect class="lid" x="53" y="27" width="21" height="19" rx="5" fill="#292c3c"/></g></g>${glasses(27, 27)}
<g class="mug"><g class="sip"><path d="M24 80Q14 80 14 87Q14 95 25 94" fill="none" stroke="#f3eee2" stroke-width="4"/><path d="M24 76H46L44 99Q35 102 26 99Z" fill="#f3eee2" stroke="#6b6355"/><ellipse cx="35" cy="77" rx="11" ry="3" fill="#4b2a14" stroke="#6b6355"/><path d="M76 82Q58 78 44 87Q46 98 60 98Q74 98 76 82Z" fill="#292c3c"/></g><g fill="none" stroke="var(--soft,#888)" stroke-width="2"><path class="steam" d="M31 72Q27 67 31 63"/><path class="steam" d="M39 72Q43 67 39 62"/></g></g></g>
<g class="down"><path d="M92 84L95 64L105 61M103 86L109 69L119 68" fill="none" stroke="${BILL}" stroke-width="5"/><path d="M106 92Q117 86 121 92Q116 103 104 105Z" fill="${INK}"/><g class="belly"><path d="M34 108Q38 75 72 73Q108 74 112 97Q111 108 100 108Z" fill="${INK}"/>${sheen("M34 108Q38 75 72 73Q108 74 112 97Q111 108 100 108Z")}${glitter([94, 88, 3.2], [72, 79, 2.6], [103, 99, 2.4], [50, 90, 2.6])}</g><path d="M58 91Q74 85 84 95Q82 113 66 121Q58 109 58 91Z" fill="#292c3c"/>
<circle cx="30" cy="84" r="25" fill="${INK}"/>${sheen("M30 59A25 25 0 1 1 29.9 59Z")}${glitter([20, 100, 2.4], [42, 99, 2.8])}<path d="M6 92Q-4 92 -3 100Q3 97 8 99" fill="${INK}"/><path d="M19 64Q13 42 23 31Q38 38 41 63Q30 70 19 64Z" fill="${BILL}" stroke="${DARK}"/><path d="M31 66Q33 48 23 31" fill="none" stroke="${DARK}"/><g stroke="none" fill="#fff" opacity=".14"><rect x="7" y="71" width="21" height="19" rx="5"/><rect x="33" y="71" width="21" height="19" rx="5"/></g>${glasses(7, 71)}<path d="M12 80Q17 85 23 80M38 80Q43 85 49 80" fill="none" stroke="#fff" stroke-width="2.6"/></g></g></svg>`;
const HOUSE = `<svg viewBox="0 0 200 160" aria-hidden="true"><path d="M34 74H166V160H34Z" fill="#a33b2c" stroke="#571a12" stroke-width="3"/><path d="M34 96H166M34 118H166M34 140H166" stroke="#571a12" stroke-width="1.5"/><path d="M72 160V120Q72 94 100 94Q128 94 128 120V160Z" fill="#1c0d0a"/><path d="M38 34H162L190 80H10Z" fill="#c04a37" stroke="#571a12" stroke-width="3" stroke-linejoin="round"/><path d="M29 50H171M19 65H181" stroke="#571a12" stroke-width="1.5"/><path d="M34 34H166" stroke="#571a12" stroke-width="7" stroke-linecap="round"/><rect x="62" y="79" width="76" height="19" rx="3" fill="#f3eee2" stroke="#571a12"/><text x="100" y="93" text-anchor="middle" fill="#201703" style="font:700 13px system-ui">DR. Q</text>
<g class="zs" fill="var(--soft,#888)" style="font:italic 24px Palatino, serif"><text class="z" x="26" y="-62">z</text><text class="z" x="6" y="-84">z²</text><text class="z" x="-18" y="-108">z³</text></g></svg>`;
const home = make("div"), duck = make("button"); home.id = "duckhome"; home.className = "asleep"; home.innerHTML = HOUSE; duck.id = "duck"; duck.type = "button"; duck.dataset.pose = "sleep"; duck.title = "Dr. QuackEvoy. Click to wake him."; duck.innerHTML = ART;
duck.setAttribute("aria-label", "Dr. QuackEvoy, the helper duck: explains this page, gives a tour and takes questions"); duck.setAttribute("aria-expanded", "false"); duck.setAttribute("aria-controls", "duckbox"); home.append(duck);
const pose = name => { duck.dataset.pose = name; home.classList.toggle("asleep", name === "sleep"); };
const hop = () => { duck.classList.remove("hop"); void duck.offsetWidth; duck.classList.add("hop"); };

// ---------- flying ----------
let at = [0, 0], trip = 0;   // trip: a newer flight takes over from the one in the air
async function glide(to, then = "sit") {
  const mine = ++trip, now = new DOMMatrix(getComputedStyle(duck).transform), [x0, y0] = [now.e, now.f], [x1, y1] = to, far = Math.hypot(x1 - x0, y1 - y0); at = to; duck.getAnimations().forEach(a => a.id === "glide" && a.cancel()); duck.style.transform = `translate(${x1}px, ${y1}px)`; duck.classList.toggle("away", !!(x1 || y1));
  if (far > 4 && !still.matches) {
    const mid = [(x0 + x1) / 2, Math.min(y0, y1) - Math.min(140, far * .3)], path = Array.from({ length:25 }, (_, i) => { const t = i / 24, u = 1 - t; return { transform:`translate(${u * u * x0 + 2 * u * t * mid[0] + t * t * x1}px, ${u * u * y0 + 2 * u * t * mid[1] + t * t * y1}px)` }; });
    duck.classList.toggle("right", x1 > x0); pose("fly"); const a = duck.animate(path, { duration:Math.max(600, Math.min(2600, far * 2.4)), easing:"ease-in-out" }); a.id = "glide"; try { await a.finished; } catch {}
  }
  if (mine !== trip) return false;
  duck.classList.remove("right"); pose(then); return true;
}
// Where he has to move to, for his upper left corner to be at x, y on the screen.
const spot = (x, y) => { const h = home.getBoundingClientRect(); return [x - h.left - duck.offsetLeft, y - h.top - duck.offsetTop]; };

// ---------- what he knows ----------
let guide = null; const learn = async () => guide ||= await (await fetch("/guide.json")).json();
const TALK = () => keep("ducktalk") === "last" ? "last" : "first";   // the conclusion first and then the reason, or the other way round
function claim(box, { say, why }) {
  const s = make("p", "say"), w = make("p", "why"); if (TALK() === "first") { s.textContent = say; w.append(make("b", "", "Why? "), why); box.append(s, w); } else { s.append(make("b", "", "So: "), say); w.textContent = why; box.append(w, s); }
}
function place() {   // the page he is on. `when` tells apart pages that share an address: the first that fits counts
  const path = decodeURIComponent(location.pathname), view = document.body.dataset.at;
  return guide.pages.find(p => (p.path.endsWith("*") ? path.startsWith(p.path.slice(0, -1)) : path === p.path) && (!p.view || p.view === view) && (!p.hash || location.hash.startsWith(p.hash)) && (!p.when || seen(find(p.when)))) || guide.other;
}
// "#id" is a selector. "=Words" is the part whose heading begins with these words.
function find(at) {
  if (!at) return null; if (!at.startsWith("=")) return [...document.querySelectorAll(at)].find(seen) || null;
  const h = [...document.querySelectorAll("h2, h3")].find(h => seen(h) && h.textContent.trim().startsWith(at.slice(1))); return h ? h.closest("section") || h.parentElement : null;
}

// ---------- the box ----------
const box = make("section"), close = button("×", () => open(false), "x"), title = make("h2"), body = make("div"), note = make("p", "note"), more = make("div", "row less"); box.id = "duckbox"; box.hidden = true; box.setAttribute("aria-label", "Dr. QuackEvoy"); close.setAttribute("aria-label", "Close"); note.setAttribute("role", "status"); box.append(close, title, body, note, more);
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


const talk = [];   // the last questions on this page. Nothing of it is saved
let asking = null;
function askForm() {
  const form = make("form"), input = make("input"), go = make("button", "", "Ask"), wrap = make("div"), log = make("div"), foot = make("p", "note", "Your question and the words on this page go to Claude."); log.setAttribute("aria-live", "polite"); input.maxLength = 600; input.autocomplete = "off"; input.placeholder = "Or ask me something"; input.setAttribute("aria-label", "Ask Dr. QuackEvoy"); go.type = "submit"; form.append(input, go);
  const show = (q, a) => log.replaceChildren(make("p", "asked", q), make("p", "said", a)); if (talk.length) show(...talk.at(-1)); if (asking) { show(asking, "Let me think. I’ll have a sip of coffee…"); go.disabled = true; }
  form.onsubmit = async e => {
    e.preventDefault(); const q = input.value.trim(); if (!q || asking) return; asking = q; input.value = ""; go.disabled = true; show(q, "Let me think. I’ll have a sip of coffee…"); pose("coffee"); let a, ok = false;
    try { const words = (document.querySelector("main") || document.body).innerText.slice(0, 6000), r = await fetch("/duck", { method:"POST", headers:{ "X-MathLeet":"1" }, body:JSON.stringify({ question:q, path:decodeURIComponent(location.pathname), title:document.title, about:place().name, words, before:talk.slice(-3), talk:TALK() }) }), said = await r.json().catch(() => ({})); ok = r.ok && !!said.answer; a = said.answer || said.why || "I can’t reach MathLeet. If it was just updated, close it and open it again."; } catch { a = "I can’t reach MathLeet. Is it still running?"; }
    if (ok) talk.push([q, a]); else input.value = q; asking = null; go.disabled = false; show(q, a); if (!box.hidden) { pose("sit"); hop(); if (!log.isConnected) view("hello"); } else sleepSoon();
  };
  wrap.append(form, foot, log); return wrap;
}
const VIEWS = {
  hello() {
    const p = place(), main = p.view === "home", tour = button("Show me how it all works", () => startTour(), main ? "do" : ""), page = button(main ? "Explain this page" : "Yes, explain this page", () => explain(), main ? "" : "do"), buttons = make("div", "row"); title.textContent = main ? "Quack! You woke me." : `This is ${p.name}.`;
    buttons.append(...(main ? [tour, page] : [page, tour]));
    return [...(main ? guide.hello.map(t => make("p", "", t)) : [make("p", "", "Want me to explain something?")]), buttons, askForm()];
  },
  "What now?"() {
    const spot = make("div"); spot.append(make("p", "", "Let me look at your notes…"));
    fetch("/state").then(r => r.json()).then(s => {
      const ideas = study(s).map(i => { const d = make("div"), a = make("a", "", i.label); a.href = i.url || "#"; d.append(make("h3", "", i.why), i.url ? a : know(i.command)); return d; });
      if (!ideas.length) ideas.push(make("h3", "", "A clean pond! Start with a problem"), know("/problem"));
      spot.replaceChildren(...ideas.slice(0, 3));
    }).catch(() => spot.replaceChildren(make("p", "", "I can’t reach your notes. Is MathLeet still running?")));
    return [spot];
  },
  "Commands"() {
    const taps = make("dl"); for (const [how, what] of GESTURES) taps.append(make("dt", "", how), make("dd", "", what));
    return [make("p", "", "Type these to your coach. Press one to copy it."), ...COMMANDS.flatMap(([title, list]) => [make("h3", "", title), ...list.map(row)]), make("h3", "", "On your page, once /desk is running"), taps];
  },
  "Think out loud"() {
    let at = 0; const say = make("p", "think"), next = button("", () => { at = at < QUESTIONS.length ? at + 1 : 0; show(); }), wrap = make("div"); say.setAttribute("aria-live", "polite");
    const show = () => { const over = at === QUESTIONS.length; say.textContent = over ? "Did you find it? If not, let Claude listen or take a look." : QUESTIONS[at]; next.textContent = over ? "Start again" : "Next question"; wrap.replaceChildren(...(over ? [row(["/teach-back", "I explain it, you find the gaps."]), row(["/check", "Look at my page now."])] : [])); };
    show(); return [make("p", "", "Tell me about your problem, out loud. I’m only a duck, so explain everything. I’m not recording."), say, wrap, next];
  } };
function view(name) {
  note.textContent = ""; if (name !== "hello") title.textContent = name; body.replaceChildren(...VIEWS[name]()); box.scrollTop = 0;
  more.replaceChildren(...["hello", ...Object.keys(VIEWS).slice(1)].filter(n => n !== name).map(n => button(n === "hello" ? "← Back" : n, () => { view(n); more.firstChild.focus({ preventScroll:true }); })));
}
let dozing; const sleepSoon = () => { clearTimeout(dozing); dozing = setTimeout(() => { if (box.hidden && !steps && !asking) pose("sleep"); }, 5000); };
async function open(on) {
  if (on) { clearTimeout(dozing); if (at[0] || at[1]) glide([0, 0]); else pose("sit"); hop(); try { await learn(); } catch { title.textContent = "Quack?"; body.replaceChildren(make("p", "", "I can’t reach MathLeet. If it was just updated, close it and open it again.")); } if (guide) view("hello"); }
  box.hidden = !on; duck.setAttribute("aria-expanded", on); if (on) (body.querySelector(".do") || close).focus({ preventScroll:true }); else { duck.focus({ preventScroll:true }); sleepSoon(); }
}
duck.onclick = () => steps ? stop() : open(box.hidden);

// ---------- explaining: he flies to one part after the other ----------
const ring = make("div"), card = make("section"); ring.id = "duckring"; card.id = "ducktour"; ring.hidden = card.hidden = true; card.setAttribute("aria-label", "Dr. QuackEvoy explains"); card.tabIndex = -1;
let steps = null, n = 0, target = null, mode = "", drawn = 0;
function frame() {   // the page may scroll or change under him
  if (!steps) return; if (target && !target.isConnected) target = find(steps[n].at);
  const r = target && seen(target) && target.getBoundingClientRect(); ring.classList.toggle("none", !r); const [l, t, w, h] = r ? [Math.max(4, r.left - 8), Math.max(4, r.top - 8), Math.min(innerWidth - 8, r.width + 16), Math.min(innerHeight - 8, r.bottom + 8) - Math.max(4, r.top - 8)] : [innerWidth / 2, innerHeight / 2, 0, 0];
  ring.style.cssText = `left:${l}px;top:${t}px;width:${w}px;height:${Math.max(0, h)}px`; drawn = requestAnimationFrame(frame);
}
function put() {   // the card goes below the part, above it, or over its lower end, and he stands on the card
  const r = target?.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight, size = duck.offsetWidth, top = size * .85 + 10; let x = (innerWidth - w) / 2, y = (innerHeight - h) / 2;
  if (r) { x = r.left; y = r.bottom + size * .85 + 22; if (y + h > innerHeight - 12) y = r.top - h - 20; if (y < top) { y = innerHeight - h - 16; x = innerWidth - w - 20; } }
  x = Math.max(12, Math.min(innerWidth - w - 12, x)); y = Math.max(top, Math.min(innerHeight - h - 12, y)); card.style.left = x + "px"; card.style.top = y + "px"; return spot(x + w - size - 14, y - size * .9);
}
async function go(i) {
  n = i; const s = steps[n], mine = steps; card.hidden = true;
  if (s.go) { const to = new URL(s.go, location.origin); if (location.pathname !== to.pathname) { try { sessionStorage.setItem("mathleet:tour", n); } catch {} location.href = to; return; } if (location.hash !== to.hash) { location.hash = to.hash; await pause(150); } }
  target = find(s.at); if (target) { const tall = target.getBoundingClientRect().height > innerHeight * .55; target.scrollIntoView({ block:tall ? "start" : "center", behavior:"instant" }); if (tall) scrollBy({ top:-90, behavior:"instant" }); await pause(60); } if (steps !== mine || n !== i) return;
  const last = n === steps.length - 1, buttons = make("div", "row"), next = button(last ? "Done" : "Next", () => last ? stop() : go(n + 1), "do"), back = button("Back", () => go(n - 1)); back.disabled = !n;
  card.replaceChildren(make("p", "where", `${s.name || mode} · ${n + 1} of ${steps.length}`)); claim(card, s); buttons.append(back, next, make("span")); if (!last) buttons.append(button("Stop", stop)); card.append(buttons); card.hidden = false; glide(put()); next.focus({ preventScroll:true });
}
function begin(list, name, from = 0) { box.hidden = true; duck.setAttribute("aria-expanded", "false"); clearTimeout(dozing); steps = list; mode = name[0].toUpperCase() + name.slice(1); ring.hidden = false; cancelAnimationFrame(drawn); frame(); go(from); }
function stop() { steps = target = null; ring.hidden = card.hidden = true; try { sessionStorage.removeItem("mathleet:tour"); } catch {} duck.focus({ preventScroll:true }); glide([0, 0]).then(home => home && sleepSoon()); }
// Every part of the page that is there right now, after what the page is for.
function explain() { const p = place(); scrollTo(0, 0); begin([{ say:p.say, why:p.why }, ...(p.steps || []).filter(s => find(s.at))], p.title || p.name); }
function startTour(from = 0) { begin(guide.tour, "Tour", from); }
addEventListener("resize", () => { if (steps && !card.hidden) glide(put()); });
addEventListener("hashchange", () => { if (!box.hidden) { box.hidden = true; duck.setAttribute("aria-expanded", "false"); sleepSoon(); } });

// Keys meant for him never reach the page: on a drill, Space means “I wrote it”. ⌘K still does.
for (const e of [home, box, card]) for (const kind of ["keydown", "keyup", "keypress"]) e.addEventListener(kind, k => {
  if (k.metaKey || k.ctrlKey) return; k.stopPropagation(); if (kind !== "keydown") return;
  if (k.key === "Escape") { if (steps) stop(); else if (!box.hidden) open(false); } else if (e === card && k.key === "ArrowRight" && n < steps.length - 1) go(n + 1); else if (e === card && k.key === "ArrowLeft" && n) go(n - 1);
});
for (const e of [box, card]) e.addEventListener("wheel", w => w.stopPropagation(), { passive:true });   // in the cathedral, scrolling walks

// ---------- his own life ----------
// "on": he sleeps, makes coffee and flies. "off": he never leaves his house. "away": he isn't there.
const fly = keep("duckfly"); let life = fly === "0" ? "off" : fly === "away" ? "away" : "on";
function settle(how) { life = how; keep("duckfly", how === "on" ? "1" : how === "off" ? "0" : "away"); home.hidden = how === "away"; home.style.display = how === "away" ? "none" : ""; document.body.classList.toggle("duckflat", flat || how === "away"); if (how === "away" && !box.hidden) open(false); }
const flat = ["/cathedral", "/graph/graph.html"].includes(location.pathname);   // pages that fill the window and don't scroll
const busy = () => document.hidden || life === "away" || !box.hidden || !!steps || !!asking || duck.dataset.pose !== "sleep" || !!document.querySelector("dialog[open]") || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
const MOODS = {
  async coffee() { if (busy()) return; pose("sit"); hop(); await pause(1400); if (duck.dataset.pose !== "sit" || !box.hidden || steps) return; pose("coffee"); await pause(between(18000, 30000)); if (box.hidden && !steps && !asking) pose("sleep"); },
  async round() {
    if (busy() || life !== "on" || still.matches) return; const mine = () => box.hidden && !steps;
    for (let k = 1 + Math.floor(Math.random() * 2); k > 0; k--) if (!await glide(spot(innerWidth * between(.15, .75), innerHeight * between(.08, .45)), "fly") || !mine()) return;
    if (await glide([0, 0]) && mine()) { await pause(900); if (mine()) pose("sleep"); }
  } };
window.duck = { life:() => life, settle, talk:TALK, talkAs:how => keep("ducktalk", how), commands:COMMANDS.flatMap(c => c[1]), mood:name => MOODS[name]() };   // for Settings on the menu. To try one: duck.mood("coffee")
document.body.append(ring, home, box, card); settle(life);
setTimeout(async function again() { const dice = Math.random(); if (dice < .35) await MOODS.coffee(); else if (dice < .55) await MOODS.round(); setTimeout(again, between(70000, 200000)); }, between(40000, 100000));
let left = null; try { left = sessionStorage.getItem("mathleet:tour"); sessionStorage.removeItem("mathleet:tour"); } catch {}   // the tour began on another page
if (left !== null && life !== "away") learn().then(() => startTour(Math.min(+left || 0, guide.tour.length - 1))).catch(() => {});
}
