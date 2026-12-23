// The map of mathematics, laid out as a cathedral. The main menu and the Floor plan mode both draw it from here.
// To add a subject, add a wing. To connect two, add a corridor: [wing, wing, path, shared idea, example, optional [mode address, button]].
"use strict";
const block = (x, y, w, h) => ({ d: `M${x} ${y}h${w}v${h}h${-w}Z`, r: `M${x} ${y}l${w} ${h}M${x + w} ${y}l${-w} ${h}`, x: x + w / 2, y: y + h / 2 + 5 });
const WINGS = {
 alg:{n:'Algebra',...block(150,350,100,195),t:'The nave, where you come in. Working with unknowns and keeping both sides equal.'},
 fun:{n:'Functions',...block(150,250,100,100),t:'The crossing, where the wings meet. A function takes something in and gives exactly one thing back.'},
 log:{n:'Logic',l:['Logic','and proof'],...block(50,250,100,100),t:'What follows from what, and how to be sure of it.'},
 geo:{n:'Geometry',...block(250,250,100,100),t:'Shape, distance and angle, including trigonometry.'},
 calc:{n:'Calculus',...block(150,140,100,110),t:'Change and accumulation. The same limit idea drives both.'},
 de:{n:'Differential equations',l:['Differential','equations'],d:'M150 140V100A50 50 0 0 1 250 100V140Z',r:'M200 50V140M165 64L200 140L235 64',x:200,y:103,t:'Equations where the unknown is a whole function, described by how it changes.'},
 pro:{n:'Probability',...block(20,150,104,66),t:'Counting and measuring how likely things are.'},
 num:{n:'Number theory',l:['Number','theory'],...block(20,385,104,60),t:'Whole numbers, primes and divisibility.'},
 lin:{n:'Linear algebra',l:['Linear','algebra'],...block(280,395,110,66),t:'Vectors and matrices: many equations handled as one object.'},
 phy:{n:'Physics',...block(280,30,110,66),far:1,t:'Another cathedral. It borrows calculus to describe how things move.'},
 cs:{n:'Computer science',l:['Computer','science'],...block(20,484,104,60),far:1,t:'Another cathedral. Its foundations are logic and counting.'}};
const CORRIDORS = [
 ['alg','fun','M200 338V362','Treat a chunk as one input','x⁴ − 5x² + 4 looks new, but it is an ordinary quadratic with x² fed into it.',['sub','See the swap']],
 ['fun','calc','M200 238V262','How fast the output changes','f(x) = x² is a rule. Ask how steep it is at each x and you get a new rule, 2x.',['relate=derivative','See it in symbols and a picture']],
 ['fun','log','M138 300H162','True and false can be outputs','p ∧ q is a function. It takes two truth values and gives one back, and a truth table lists every input.',['collapse=(p ∧ q) → ¬r','Watch one collapse']],
 ['fun','geo','M238 300H262','Angles go in, heights come out','sin θ is the height of a point on a circle of radius 1. The wave is that height plotted against θ.'],
 ['calc','de','M200 128V152','The unknown becomes a function','y′ = y asks which function is its own slope. The answer is y = Ceˣ. The simplest ones, like y′ = x, are solved by integrating.',['relate=integral','See integrating undo a derivative']],
 ['calc','geo','M312 250V215H250','Slice a shape and add the slices','Cut a polar region into thin wedges of area ½ r² dθ and an integral adds them up.',['relate=polar','See the wedges']],
 ['calc','phy','M345 96V175H250','Speed is a derivative','If a dropped ball has fallen about 5t² metres, its speed is the derivative, 10t metres per second.'],
 ['de','phy','M280 78H242','Laws of motion are equations about change','A spring pulls back harder the further it is stretched: x″ = −x in the simplest units. Cosine solves it, so springs oscillate.'],
 ['pro','calc','M124 183H150','A chance can be an area','For a measurement like height, the chance of landing between a and b is the area under a curve from a to b.'],
 ['pro','log','M88 216V250','The same count of cases','Three letters give 2³ = 8 truth-table rows. Three coin flips give the same 8 outcomes.'],
 ['log','num','M88 350V385','Proofs need something to be about','“If n is even, then n² is even” is a p → q statement, and one of the usual first proofs.',['relate=implies','See what p → q rules out']],
 ['num','alg','M124 415H150','Factoring works on numbers and letters','x² − 1 = (x − 1)(x + 1). Put in x = 10 and it factors 99 as 9 · 11.'],
 ['num','cs','M72 445V484','Easy one way, hard to undo','Multiplying two large primes is quick. Finding them again from the product is very slow, and RSA encryption relies on that.'],
 ['log','cs','M50 300H9V514H20','Every condition is a logic statement','if (a && !b) runs its block exactly when a ∧ ¬b is T.',['collapse=a∧¬b','Collapse a ∧ ¬b']],
 ['geo','lin','M325 350V395','Moving shapes with matrices','Turning the plane 90° sends (x, y) to (−y, x). A 2 by 2 matrix does that to every point at once.'],
 ['alg','lin','M250 428H280','Many equations, one object','Two equations in two unknowns can be written as a single matrix equation, Ax = b.']];
// The plan itself. `on` is a wing's key, `via` a corridor's number (or null), `here` the wing you are working in.
function floorPlan(on, via, here) {
  const c = CORRIDORS[via], near = new Set(CORRIDORS.flatMap(k => k[0] === on ? [k[1]] : k[1] === on ? [k[0]] : []));
  const wing = ([k, w]) => { const L = w.l || [w.n], lit = c ? c[0] === k || c[1] === k : k === on; return `<g data-w="${k}" tabindex="0" role="button" aria-pressed="${lit}" aria-label="${w.n}${k === here ? ", you are here" : ""}" class="${lit ? "on" : !c && near.has(k) ? "near" : ""}${k === here ? " here" : ""}"><path class="w${w.far ? " far" : ""}" d="${w.d}"/><path class="rib" d="${w.r}"/>${L.map((t, i) => `<text x="${w.x}" y="${w.y + (i - (L.length - 1) / 2) * 17}">${t}</text>`).join("")}${k === here ? `<circle class="dot" cx="${w.x}" cy="${w.y + 22}" r="5"/>` : ""}</g>`; };
  const corridor = (k, i) => `<g data-c="${i}" class="${c === k ? "on" : !c && (k[0] === on || k[1] === on) ? "near" : ""}"><path class="cor" d="${k[2]}"/><path class="in" d="${k[2]}"/><path d="${k[2]}" fill="none" stroke="transparent" stroke-width="26"/></g>`;
  return Object.entries(WINGS).map(wing).join("") + CORRIDORS.map(corridor).join("");
}
