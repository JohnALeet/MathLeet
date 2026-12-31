// The small drawings on the menu's subject buttons (REQ-428). Each is one true piece of its subject, worked out from t:
// 0 is how it rests, 1 is where it goes when somebody looks. Nothing moves until then, except one drawing now and then.
"use strict";
const PLATES = (() => {
  const n = v => +v.toFixed(2), P = (pts, end = "") => "M" + pts.map(p => n(p[0]) + " " + n(p[1])).join("L") + end;
  const path = (d, c = "") => `<path${c && ` class="${c}"`} d="${d}"/>`, dot = ([x, y], r = 2, c = "pen") => `<circle${c && ` class="${c}"`} cx="${n(x)}" cy="${n(y)}" r="${r}"/>`;
  const span = (a, b, k, f) => Array.from({ length:k + 1 }, (_, i) => f(a + (b - a) * i / k)), part = (t, a, b) => { const x = Math.min(1, Math.max(0, (t - a) / (b - a))); return x * x * (3 - 2 * x); }, mix = (a, b, t) => a + (b - a) * t;
  const TAU = 2 * Math.PI;

  // x² − x − 1 = c: at rest the answers are φ and −1/φ. The line sinks to c = −5/4, where the two answers are one.
  const roots = t => { const c = mix(0, -1.25, t), r = Math.sqrt(Math.max(0, 1.25 + c)); return { c, x:[.5 - r, .5 + r] }; };
  const algebra = t => { const at = (x, y) => [60 + (x - .5) * 19, 46 - y * 14], { c, x } = roots(t); return path(P(span(-1.45, 2.45, 40, u => at(u, u * u - u - 1)))) + path(P([at(-2, c), at(3, c)]), "pen") + dot(at(x[0], c)) + dot(at(x[1], c)); };

  // A point goes once around the circle, and its height is the wave.
  const trig = t => { const a = .9 + TAU * t, r = 20, p = [30 + r * Math.cos(a), 36 - r * Math.sin(a)]; return `<circle class="line" cx="30" cy="36" r="20"/>` + path(P([[30, 36], p])) + path(P([p, [60, p[1]]]), "pen thin") + path(P(span(0, 54, 50, u => [60 + u, 36 - r * Math.sin(a - u * TAU / 46)]))) + dot(p) + dot([60, p[1]]); };

  // The second point slides into the first, and the line through both becomes the tangent.
  const bend = x => .12 * x * x * x - .5 * x + .3, slope = h => h < 1e-6 ? .36 * .64 - .5 : (bend(-.8 + h) - bend(-.8)) / h;
  const calc1 = t => { const at = (x, y) => [60 + x * 18, 36 - y * 20], h = 3 * (1 - t), m = slope(h), l = x => at(x, bend(-.8) + m * (x + .8)); return path(P(span(-2.7, 2.8, 50, x => at(x, bend(x))))) + path(P([l(-2.6), l(2.8)]), "pen") + dot(at(-.8, bend(-.8))) + dot(at(-.8 + h, bend(-.8 + h))); };

  // Bars under y = √x. Each splits in two and the right half grows up to the curve: 4, 8, 16, then 32.
  const bars = t => { const s = Math.min(2.999, t * 3), k = 4 * 2 ** Math.floor(s), grow = part(s % 1, 0, 1), last = t >= 1 ? 1 : grow; return Array.from({ length:2 * k }, (_, i) => { const x = i / (2 * k), low = Math.sqrt((i - i % 2) / (2 * k)); return { x, w:1 / (2 * k), h:mix(low, Math.sqrt(x), last) }; }); };
  const calc2 = t => { const at = (x, y) => [16 + x * 88, 62 - y * 48]; return path(bars(t).map(b => { const [x, y] = at(b.x, b.h), [x2, y2] = at(b.x + b.w, 0); return b.h ? P([[x, y2], [x, y], [x2, y], [x2, y2]], "Z") : ""; }).join(""), "pen thin fill") + path(P(span(0, 1, 40, u => at(u * u, u)))) + path(P([at(-.05, 0), at(1.05, 0)])); };

  // The saddle z = x² − y². A quarter turn puts it upside down, and a half turn gives it back.
  const calc3 = t => { const a = .5 + Math.PI * t, see = (x, y) => { const u = x * Math.cos(a) - y * Math.sin(a), v = x * Math.sin(a) + y * Math.cos(a); return [60 + u * 31, 36 + v * 13 - (x * x - y * y) * 15]; }; let d = "";
    for (let i = -4; i <= 4; i++) if (i) d += P(span(-1, 1, 16, u => see(u, i / 4))) + P(span(-1, 1, 16, u => see(i / 4, u))); return path(d, "thin") + path(P(span(-1, 1, 20, u => see(u, 0))) + P(span(-1, 1, 20, u => see(0, u))), "pen"); };

  // Pythagoras: four equal triangles in one square. They leave c² free, and after sliding, a² and b².
  const A = 22, B = 34, C = A + B, triangles = t => { const go = [part(t, 0, .4), part(t, .32, .7), part(t, .64, 1)], by = (pts, x, y) => pts.map(p => [p[0] + x, p[1] + y]);
    return [[[0, 0], [A, 0], [0, B]], by([[C, 0], [C, A], [A, 0]], 0, B * go[1]), by([[C, C], [B, C], [C, A]], -B * go[0], -A * go[0]), by([[0, C], [0, B], [B, C]], A * go[2], 0)]; };
  const proofs = t => { const at = p => [60 - C / 2 + p[0], 36 - C / 2 + p[1]]; return path(P([[0, 0], [C, 0], [C, C], [0, C]].map(at), "Z")) + path(triangles(t).map(k => P(k.map(at), "Z")).join(""), "pen fill"); };

  // Five points, every pair joined, in one stroke that uses each line once and ends where it began.
  const TOUR = [0, 1, 2, 3, 4, 0, 2, 4, 1, 3, 0];
  const discrete = t => { const at = i => [60 + 30 * Math.sin(i * TAU / 5), 39 - 30 * Math.cos(i * TAU / 5)], k = Math.min(9, Math.floor(t * 10)), f = t * 10 - k, a = at(TOUR[k]), b = at(TOUR[k + 1]), p = [mix(a[0], b[0], f), mix(a[1], b[1], f)]; return path(TOUR.slice(1).map((e, i) => P([at(TOUR[i]), at(e)])).join(""), "thin") + (t ? path(P([...TOUR.slice(0, k + 1).map(at), p]), "pen") : "") + [0, 1, 2, 3, 4].map(i => dot(at(i), 1.7, "")).join("") + dot(p, 2.4); };

  // The plane leans over by one step. Every point of the level line through the middle stays put, and the square keeps its area.
  const linear = t => { const at = (x, y) => [60 + (x + t * y) * 11, 36 - y * 11]; let d = ""; for (let i = -3; i <= 3; i++) d += P([at(i, -2), at(i, 2)]); for (let j = -2; j <= 2; j++) if (j) d += P([at(-3, j), at(3, j)]); return path(d, "thin") + path(P([at(0, 0), at(1, 0), at(1, 1), at(0, 1)], "Z"), "pen fill") + path(P([at(-4, 0), at(4, 0)]), "pen"); };

  // The six symmetries of a triangle as six points. A third of a turn moves every point, and the drawing is the same.
  const abstract = t => { const at = (i, r) => { const a = (i + t) * TAU / 3; return [60 + r * Math.sin(a), 38 - r * Math.cos(a)]; }, tri = r => P([0, 1, 2].map(i => at(i, r)), "Z"); return path(tri(30) + tri(12)) + path([0, 1, 2].map(i => P([at(i, 12), at(i, 30)])).join(""), "pen") + [0, 1, 2].flatMap(i => [30, 12].map(r => dot(at(i, r), i || r === 12 ? 1.7 : 2.6, i || r === 12 ? "" : "pen"))).join(""); };

  // Two ways around a square of arrows. They commute: both end at the same place.
  const beyond = t => { const Q = [[32, 14], [88, 14], [88, 58], [32, 58]], arrow = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], s = [a[0] + u[0] * 6, a[1] + u[1] * 6], e = [b[0] - u[0] * 6, b[1] - u[1] * 6], w = k => [e[0] - u[0] * 4 - u[1] * k, e[1] - u[1] * 4 + u[0] * k]; return P([s, e]) + P([w(2.6), e, w(-2.6)]); }, walk = (a, b, c) => t < .5 ? [mix(a[0], b[0], 2 * t), mix(a[1], b[1], 2 * t)] : [mix(b[0], c[0], 2 * t - 1), mix(b[1], c[1], 2 * t - 1)];
    return path(arrow(Q[0], Q[1]) + arrow(Q[1], Q[2]) + arrow(Q[0], Q[3]) + arrow(Q[3], Q[2])) + Q.map(q => dot(q, 1.7, "")).join("") + dot(walk(Q[0], Q[1], Q[2]), 2.6) + dot(walk(Q[0], Q[3], Q[2]), 2.6); };

  // Adding two points of y² = x³ − 2x + 2: the line through them meets the curve once more, and the mirror image is the sum.
  const cubic = x => x * x * x - 2 * x + 2, sum = (() => { const p = [-1.4, Math.sqrt(cubic(-1.4))], q = [.2, Math.sqrt(cubic(.2))], m = (q[1] - p[1]) / (q[0] - p[0]), x = m * m - p[0] - q[0], y = p[1] + m * (x - p[0]); return { p, q, third:[x, y], sum:[x, -y] }; })();
  const crypto = t => { const at = ([x, y]) => [55 + x * 17, 36 - y * 10], end = -1.7692923542386314, half = s => span(0, Math.sqrt(2.35 - end), 50, u => at([end + u * u, s * Math.sqrt(Math.max(0, cubic(end + u * u)))])), l = part(t, 0, .55), d = part(t, .55, 1), { p, q, third } = sum, far = [mix(q[0], third[0], l), mix(q[1], third[1], l)], down = [third[0], mix(third[1], -third[1], d)];
    return path(P([...half(1).reverse(), ...half(-1).slice(1)])) + path(P([at(p), at(far)]), "pen thin") + (d ? path(P([at(third), at(down)]), "pen thin") : "") + dot(at(p), 2, "") + dot(at(q), 2, "") + dot(at(d ? down : far), 2.4); };

  // The angle over an arc, seen from the circle. The corner wanders, and the angle stays.
  const corner = t => { const at = a => [Math.cos(a), Math.sin(a)]; return { a:at(3.7), b:at(5.72), p:at(mix(.75, 2.5, t)) }; };
  const geometry = t => { const at = ([x, y]) => [60 + 30 * x, 36 - 30 * y], { a, b, p } = corner(t), u = Math.atan2(a[1] - p[1], a[0] - p[0]), v = Math.atan2(b[1] - p[1], b[0] - p[0]), w = ((v - u) % TAU + TAU) % TAU;
    return `<circle class="line" cx="60" cy="36" r="30"/>` + path(P([a, p, b].map(at)), "pen") + path(P(span(0, w, 12, s => at([p[0] + .3 * Math.cos(u + s), p[1] + .3 * Math.sin(u + s)]))), "pen thin") + dot(at(a), 1.7, "") + dot(at(b), 1.7, "") + dot(at(p), 2.4); };

  // The slopes of y' = y(1 − y). The solution starts lower and lower, follows them, and still settles toward 1.
  const start = t => mix(1.55, .06, t), logistic = (y0, x) => 1 / (1 + (1 / y0 - 1) * Math.exp(-x));
  const diffeq = t => { const at = (x, y) => [12 + x * 16, 62 - y * 32]; let d = ""; for (let i = 0; i <= 6; i++) for (let j = 0; j <= 6; j++) { const x = i, y = j / 4, m = y * (1 - y) * 2, l = 3.6 / Math.hypot(1, m), [a, b] = at(x, y); d += P([[a - l, b + m * l], [a + l, b - m * l]]); } return path(d, "thin") + path(P(span(0, 6, 40, x => at(x, logistic(start(t), x)))), "pen") + dot(at(0, start(t))); };

  // The mean of n values: its bell gets narrower like 1/√n, and the area under it stays 1.
  const bell = (x, n) => Math.sqrt(n / TAU) * Math.exp(-n * x * x / 2);
  const stats = t => { const at = (x, y) => [60 + x * 16, 62 - y * 62], n = 1 + 3 * t, draw = k => span(-3, 3, 60, x => at(x, bell(x, k))); return path(P([at(-3.1, 0), at(3.1, 0)])) + path(P(draw(1))) + path(P(draw(n), "Z"), "pen fill"); };

  // The numbers 1 to 72 in rows of twelve. The multiples of 2, 3, 5 and 7 go, and the primes are left, in few columns.
  const sieve = t => Array.from({ length:72 }, (_, i) => { const k = i + 1, by = k < 2 ? 0 : [2, 3, 5, 7].findIndex(p => k > p && k % p === 0); return { k, gone:k < 2 ? 1 : by < 0 ? 0 : part(t, by * .22, by * .22 + .3) }; });
  const numtheory = t => sieve(t).map(({ k, gone }) => dot([16 + (k - 1) % 12 * 8, 11 + Math.floor((k - 1) / 12) * 10], n(mix(2, .55, gone)), gone ? "" : "pen")).join("");

  // Terms that swing around their limit. The band gets narrower, and from some place on every term is inside it.
  const band = t => { const e = mix(.62, .13, t), a = Array.from({ length:16 }, (_, i) => (i % 2 ? 1 : -1) / (i + 1)); let from = 16; while (from && Math.abs(a[from - 1]) < e) from--; return { e, a, from }; };
  const analysis = t => { const { e, a, from } = band(t), at = (i, y) => [13 + i * 6.3, 36 - y * 26]; return path(P([at(-.8, e), at(15.8, e), at(15.8, -e), at(-.8, -e)], "Z"), "pen thin fill") + path(P([at(-.8, 0), at(15.8, 0)]), "thin") + a.map((y, i) => dot(at(i, y), 1.9, i >= from ? "pen" : "")).join(""); };

  // A net of circles and rays under z → z^p, from p = 1 to z². Every crossing stays a right angle.
  const complex = t => { const p = 1 + t, k = mix(50, 34, t), see = (r, a) => [mix(35, 60, t) + k * r ** p * Math.cos(a * p), mix(62, 54, t) - k * r ** p * Math.sin(a * p)]; let d = "";
    for (let i = 1; i <= 5; i++) d += P(span(0, TAU / 4, 24, a => see(i / 5, a))); for (let j = 0; j <= 6; j++) if (j !== 2) d += P(span(.02, 1, 12, r => see(r, j * TAU / 24))); return path(d, "thin") + path(P(span(.02, 1, 12, r => see(r, TAU / 12))) + P(span(0, TAU / 4, 24, a => see(.6, a))), "pen") + dot(see(.6, TAU / 12)); };

  // A ring that bends out of shape. Whatever it does, there is one hole.
  const ring = (t, r, turn) => span(0, TAU, 72, a => { const w = r * (1 + t * (.2 * Math.cos(3 * a + turn) + .1 * Math.sin(2 * a))); return [60 + w * 1.25 * Math.cos(a), 36 - w * Math.sin(a)]; });
  const topology = t => `<path class="pen fill" fill-rule="evenodd" d="${P(ring(t, 26, 0), "Z") + P(ring(t, 11, 2.4 * t), "Z")}"/>`;

  // Newton's method for √2: down the tangent to the axis, up to the curve, and again.
  const newton = (() => { const x = [2.75]; while (x.length < 5) x.push(x.at(-1) - (x.at(-1) ** 2 - 2) / (2 * x.at(-1))); return x; })();
  const numerical = t => { const at = (x, y) => [x * 38 - 6, 60 - y * 8.6], way = newton.slice(0, 4).flatMap((x, i) => i < 3 ? [at(x, x * x - 2), at(newton[i + 1], 0)] : [at(x, x * x - 2)]), s = Math.min(5.9999, t * 6), k = Math.floor(s), end = [0, 1].map(c => mix(way[k][c], way[k + 1][c], s - k)); return path(P(span(.95, 2.8, 30, x => at(x, x * x - 2)))) + path(P([at(.6, 0), at(2.95, 0)])) + path(P([...way.slice(0, k + 1), end]), "pen") + dot(end, 2.4); };

  // Two balls leave the same height at once. One is thrown level, one only dropped: they are always equally high.
  const fall = t => ({ drop:[0, 1 - t * t], thrown:[t, 1 - t * t] });
  const physics = t => { const at = ([x, y]) => [26 + x * 66, 62 - y * 50], { drop, thrown } = fall(t); return path(P([[14, 64], [106, 64]])) + path(P(span(0, 1, 24, s => at(fall(s).thrown))) + P([at([0, 1]), at([0, 0])]), "thin") + path(P([at(drop), at(thrown)]), "pen thin") + dot(at(drop), 2.6) + dot(at(thrown), 2.6); };

  // Gradient descent in a long valley, x²/2 + 3y². Each step goes straight down the slope, across the level lines.
  const descent = (() => { const p = [[-2.7, .85]]; while (p.length < 11) { const [x, y] = p.at(-1); p.push([x - .27 * x, y - .27 * 6 * y]); } return p; })();
  const ml = t => { const at = ([x, y]) => [60 + x * 20, 36 - y * 20], level = c => P(span(0, TAU, 48, a => at([Math.sqrt(2 * c) * Math.cos(a), Math.sqrt(c / 3) * Math.sin(a)])), "Z"), s = Math.min(9.9999, t * 10), k = Math.floor(s), end = [0, 1].map(i => mix(descent[k][i], descent[k + 1][i], s - k)); return path([.25, 1, 2.2, 4].map(level).join(""), "thin") + path(P([...descent.slice(0, k + 1), end].map(at)), "pen") + dot(at(end), 2.4); };

  // Every subject, and what it is built on. The same lines as subjects/map.json. The map is one wide strip, simplest at the left.
  const FROM = { algebra:[], geometry:["algebra"], trig:["algebra", "geometry"], calc1:["algebra", "trig"], calc2:["calc1", "trig"], calc3:["calc2", "trig"], diffeq:["calc2", "linear"], proofs:["algebra"], discrete:["algebra", "proofs"], linear:["algebra"], stats:["discrete", "calc2"], numtheory:["discrete"], analysis:["calc2", "proofs"], complex:["calc3", "analysis"], abstract:["proofs", "discrete", "linear"], beyond:["abstract", "linear"], topology:["analysis", "abstract"], crypto:["discrete", "abstract", "linear"], numerical:["calc1", "linear", "diffeq"], physics:["calc3", "diffeq"], ml:["calc3", "linear", "stats"] };
  const SPOT = {"algebra": [12, 50], "geometry": [101, 14], "proofs": [101, 54], "linear": [101, 86], "trig": [190, 12], "discrete": [190, 66], "calc1": [280, 14], "numtheory": [280, 54], "abstract": [280, 82], "calc2": [369, 20], "crypto": [369, 68], "beyond": [369, 92], "calc3": [458, 10], "diffeq": [458, 27], "stats": [458, 44], "analysis": [458, 60], "physics": [548, 10], "numerical": [548, 28], "ml": [548, 46], "complex": [548, 64], "topology": [548, 84]};
  const under = id => [...new Set(FROM[id].flatMap(f => [f, ...under(f)]))];
  const sway = ([x, y], [u, v]) => `M${x} ${y}C${(x + u) / 2} ${y} ${(x + u) / 2} ${v} ${u} ${v}`;
  const map = (t, id) => { const lit = id ? [id, ...under(id)] : []; return Object.entries(FROM).map(([to, from]) => from.map(f => path(sway(SPOT[f], SPOT[to]), lit.includes(to) ? "pen" : "thin")).join("")).join("") + Object.entries(SPOT).map(([i, p]) => dot(p, i === id ? 4 : 2.6, lit.includes(i) ? "pen" : "")).join(""); };

  const SAY = {
    algebra:"The curve is x² − x − 1. As the line sinks, its two answers meet and become one.", trig:"A point goes once around a circle. Its height draws the wave.", calc1:"Two points on a curve. When one slides into the other, their line becomes the tangent.",
    calc2:"Each bar splits in two, and the sum closes in on the area under the curve.", calc3:"A quarter turn puts this saddle upside down. A half turn gives it back.", proofs:"The four triangles only slide. What they leave free is first c², then a² + b². That is Pythagoras.",
    discrete:"Every pair of points is joined, in one stroke that uses no line twice.", linear:"The whole plane leans, yet every point of the middle line stays where it is, and the square keeps its area.", abstract:"After a third of a turn every point has moved, and the drawing is the same.",
    geometry:"The corner wanders along the circle, and its angle stays the same.", diffeq:"The solution follows the little slopes. Wherever it starts above 0, it settles toward 1.", stats:"With more data the mean strays less. The bell gets narrower, and its area stays 1.",
    numtheory:"The numbers 1 to 72 in rows of twelve. Strike out multiples, and the primes are left, nearly all in four columns.", analysis:"However narrow the band, from some place on every term is inside. That is what a limit means.", complex:"Squaring opens the net to twice its angle, and every crossing stays a right angle.",
    topology:"It bends as it likes, and there is still exactly one hole.", numerical:"Down the tangent, up to the curve, and again: three steps are enough to find the root of 2 to two places.", physics:"One ball is dropped, one is thrown level. They are always equally high.", ml:"Each step goes straight down the slope, and the walk swings toward the lowest point.",
    beyond:"Two ways around, one arrival. Much of higher algebra is about when that happens.", crypto:"Two points on a curve have a sum: follow their line to the curve again, then mirror. No fast way is known to undo many such steps on an ordinary computer.", map:"Each line goes from a subject to one that is built on it." };
  return { draw:{ algebra, geometry, trig, calc1, calc2, calc3, diffeq, proofs, discrete, linear, stats, numtheory, analysis, complex, abstract, beyond, topology, crypto, numerical, physics, ml, map }, SAY, FROM, SPOT, under, corner, start, logistic, bell, sieve, band, ring, newton, fall, descent, roots, slope, bars, triangles, sum, cubic, TOUR, A, B };
})();

function plates(grid, says) {
  const calm = matchMedia("(prefers-reduced-motion:reduce)"), wait = 2200, tiles = [...grid.querySelectorAll("[data-plate]")].map(a => ({ a, id:a.dataset.plate, svg:a.querySelector("svg"), t:0, to:0 })), map = tiles.find(x => x.id === "map"), name = i => tiles.find(x => x.id === i).a.querySelector("b").textContent;
  const list = ids => ids.length < 2 ? ids.join("") : ids.slice(0, -1).join(", ") + " and " + ids.at(-1), rest = says.innerHTML; let on = null, last = 0, running = false, linger, shown = {};
  const paint = x => { x.svg.innerHTML = PLATES.draw[x.id](x.t < .5 ? 4 * x.t ** 3 : 1 - (2 - 2 * x.t) ** 3 / 2, on?.id); };
  function frame(now) { const step = Math.min(50, now - last) / wait; last = now; let more = false;
    for (const x of tiles) if (x.t !== x.to) { x.t = x.to > x.t ? Math.min(x.to, x.t + step) : Math.max(x.to, x.t - step * 1.6); paint(x); more ||= x.t !== x.to; }
    running = more; if (more) requestAnimationFrame(frame); }
  function go(x, to) { x.to = to; if (calm.matches) { x.t = to; paint(x); } else if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } }
  function look(x) { if (x === on) return; clearTimeout(linger); on = x; grid.classList.toggle("on", !!x); const base = x && x !== map ? PLATES.FROM[x.id] : [];
    for (const y of tiles) { y.a.classList.toggle("under", base.includes(y.id)); y.a.classList.toggle("here", y === x); go(y, y === x ? 1 : 0); } paint(map);
    if (!x) { says.innerHTML = rest; return; }
    const next = Object.keys(PLATES.FROM).filter(i => PLATES.FROM[i].includes(x.id)), first = document.createElement("span"), more = document.createElement("span"), n = shown[x.id];
    first.textContent = x === map ? "Every subject, and what it is built on." : [base.length ? `Built on ${list(base.map(name))}.` : "Everything here starts with it.", next.length ? `Leads to ${list(next.map(name))}.` : "", n?.[0] ? `You’ve shown ${n[0]} of its ${n[1]} topics.` : ""].filter(Boolean).join(" ");
    more.textContent = PLATES.SAY[x.id]; more.className = "late"; says.replaceChildren(first, more); linger = setTimeout(() => more.classList.add("come"), calm.matches ? 0 : 1300); }
  tiles.forEach(paint);
  grid.addEventListener("pointerover", e => { if (e.pointerType !== "touch") look(tiles.find(x => x.a.contains(e.target)) || on); }); grid.addEventListener("pointerleave", () => look(null));
  grid.addEventListener("focusin", e => { if (e.target.matches(":focus-visible")) look(tiles.find(x => x.a === e.target)); }); grid.addEventListener("focusout", () => look(null));
  grid.addEventListener("pointermove", e => { const r = grid.getBoundingClientRect(); grid.style.setProperty("--x", e.clientX - r.left + "px"); grid.style.setProperty("--y", e.clientY - r.top + "px"); });
  // Left alone, one drawing after the other goes through its motion, slowly, with a long rest between.
  let turn = 0; setInterval(() => { if (on || calm.matches || document.hidden || !grid.offsetParent || !grid.closest("section").matches(":not([hidden])")) return; const r = grid.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) return; const x = tiles[turn++ * 5 % (tiles.length - 1)]; go(x, 1); setTimeout(() => { if (x !== on) go(x, 0); }, 4200); }, 7000);
  return { shown(rows) { for (const s of rows) { shown[s.id] = [s.shown, s.topics.length]; tiles.find(x => x.id === s.id)?.a.style.setProperty("--shown", s.shown / s.topics.length); } } };
}
if (typeof module !== "undefined") module.exports = PLATES;
