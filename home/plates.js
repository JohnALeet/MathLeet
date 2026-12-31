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

  // The plane leans over by one step. The level line through the middle stays on itself, and the square keeps its area.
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

  // Every subject, and what it is built on. The same lines as subjects/map.json.
  const FROM = { algebra:[], trig:["algebra"], calc1:["algebra", "trig"], calc2:["calc1", "trig"], calc3:["calc2", "trig"], proofs:["algebra"], discrete:["algebra", "proofs"], linear:["algebra"], abstract:["proofs", "discrete", "linear"], beyond:["abstract", "linear"], crypto:["discrete", "abstract", "linear"] };
  const SPOT = { algebra:[10, 36], trig:[30, 16], calc1:[52, 10], calc2:[76, 10], calc3:[102, 10], proofs:[32, 38], discrete:[54, 32], linear:[44, 62], abstract:[78, 44], beyond:[106, 60], crypto:[106, 34] };
  const under = id => [...new Set(FROM[id].flatMap(f => [f, ...under(f)]))];
  const map = (t, id) => { const lit = id ? [id, ...under(id)] : []; return Object.entries(FROM).map(([to, from]) => from.map(f => path(P([SPOT[f], SPOT[to]]), lit.includes(to) ? "pen" : "thin")).join("")).join("") + Object.entries(SPOT).map(([i, p]) => dot(p, i === id ? 3.2 : 2, lit.includes(i) ? "pen" : "")).join(""); };

  const SAY = {
    algebra:"The curve is x² − x − 1. As the line sinks, its two answers meet and become one.", trig:"A point goes once around a circle. Its height draws the wave.", calc1:"Two points on a curve. When one slides into the other, their line becomes the tangent.",
    calc2:"Each bar splits in two, and the sum closes in on the area under the curve.", calc3:"A quarter turn puts this saddle upside down. A half turn gives it back.", proofs:"The four triangles only slide. What they leave free is first c², then a² + b². That is Pythagoras.",
    discrete:"Every pair of points is joined, in one stroke that uses no line twice.", linear:"The whole plane leans, yet one line stays on itself, and the square keeps its area.", abstract:"After a third of a turn every point has moved, and the drawing is the same.",
    beyond:"Two ways around, one arrival. Much of higher algebra is about when that happens.", crypto:"Two points on a curve have a sum: follow their line to the curve again, then mirror. No fast way is known to undo many such steps on an ordinary computer.", map:"Each line goes from a subject to one that is built on it." };
  return { draw:{ algebra, trig, calc1, calc2, calc3, proofs, discrete, linear, abstract, beyond, crypto, map }, SAY, FROM, under, roots, slope, bars, triangles, sum, cubic, TOUR, A, B };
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
