const L = JSON.parse(document.getElementById("data").textContent), $ = id => document.getElementById(id), all = (q, at = document) => [...at.querySelectorAll(q)];
const make = (tag, props = {}, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props)) k === "html" ? e.innerHTML = v : k === "data" ? Object.assign(e.dataset, v) : e[k] = v; e.append(...kids.filter(x => x != null)); return e; };
const steps = L.steps || [], symbols = Object.fromEntries((L.symbols || []).map(s => [s.id, s])), pieces = {}, rules = {};
for (const c of L.cards || []) { rules[c.id] = c; for (const p of c.pieces) pieces[p.id] = { ...p, card: c }; }
const remember = (k, v) => { try { return v === undefined ? localStorage.getItem(k) : localStorage.setItem(k, v); } catch { return null; } };
const fmt = v => v == null ? "undefined" : String(+v.toFixed(4)).replace("-", "−");
const role = r => `<span class="role" title="${L.roles[r][0]}">${r}</span>`;

// ---------- one color for each symbol, wherever it appears ----------
{
  const css = [];
  for (const s of L.symbols || []) css.push(`[data-sym="${s.id}"]{--k:var(--s${s.slot})}`);
  for (const [id, n] of Object.entries(L.tints || {})) css.push(`[data-sym="${id}"]{--k:var(--s${n})}`);
  for (const c of L.cards || []) c.pieces.forEach((p, i) => css.push(`[data-sym="${p.id}"]{--k:var(--s${p.here.length ? symbols[p.here[0]].slot : i < 8 ? i + 1 : 0})}`));
  document.head.append(make("style", { textContent: css.join("") }));
}

// ---------- voice (recorded on this Mac when the page was made) ----------
const player = new Audio();
let at = -1, talking = L.voiceOn, playing = !!L.answer, timer = 0;   // at is -1 before the start, 0 for the opening words, n for step n
const opened = new Set();
function speak() {
  player.pause();
  if (!talking || at < 0) return;
  player.src = L.audio[at];
  player.play().catch(() => {});   // interrupted by the next step
}
player.onended = () => { if (playing && at < steps.length) timer = setTimeout(next, 1200); };

// ---------- steps ----------
const shut = i => steps[i - 1].covered && !opened.has(i) && at < i;
const later = (n, html) => n ? `<span data-wait="${n}">${html}</span><span class="lead" data-until="${n}" hidden>opens with step ${n}</span>` : html;
const waiting = {};   // parts of the picture that belong to a symbol a closed step works out
function swapHTML(s) {
  return `<div class="swap"><div class="turn"><div class="from">${s.before}</div><span aria-label="becomes">→</span><div class="to">${s.after}</div></div><p><strong>${s.verb}:</strong> ${s.about}.${s.also ? " " + s.also : ""}</p><p><strong>Allowed because</strong> ${s.legal}.</p>${s.then ? `<p class="then"><strong>From here on:</strong> ${s.then}</p>` : ""}</div>`;
}
function sumHTML(u, i) {
  const most = Math.max(...u.rows.map(r => Math.abs(r.total))) || 1, times = u.op === "×";
  return `<div class="sum" data-sum="${i}">${u.sign}<p>This one sign is short for all of this:</p>${u.written}
    <div class="scroll"><table><thead><tr><th>${u.index}</th><th>${times ? "Multiply by" : "Add"}</th><th>which is</th><th>Running total</th><th></th></tr></thead><tbody>${u.rows.map((r, k) =>
      `<tr${k > 2 ? " hidden" : ""}><td>${r.n}</td><td>${r.tex}</td><td>${fmt(r.value)}</td><td><strong>${fmt(r.total)}</strong></td><td><div class="grow" style="width:${Math.abs(r.total) / most * 100}%"></div></td></tr>`).join("")}</tbody></table></div>
    <button class="more">${times ? "Multiply in" : "Add"} the next one</button><p class="settles" hidden>${u.settles || (u.infinite ? "It keeps going, one more each time." : "That was the last one.")}</p>
    <p class="role">${u.index} is a placeholder: it only counts. The running total is an accumulator: old total, then one more.</p></div>`;
}
// What a step does to each piece: which ones come into use, which ones turn into something else, or that nothing changes.
function changeHTML(s) {
  const enter = (s.enter || []).map(id => symbols[id]).filter(Boolean), alone = (s.changed || []).filter(c => c.alone);
  return (enter.length ? `<p class="enter"><strong>Comes into use here:</strong> ${enter.map(e => `<span class="chip" data-sym="${e.id}">${e.tex}</span> ${e.name}`).join(", ")}</p>` : "")
    + alone.map(c => `<div class="swap"><div class="turn"><div class="from"><span data-box="1">${c.was}</span></div><span aria-label="becomes">→</span><div class="to"><span data-box="1">${c.now}</span></div></div><p>${c.how}</p>${c.then ? `<p class="then"><strong>From here on:</strong> ${c.then}</p>` : ""}</div>`).join("")
    + (s.still ? `<p class="still"><strong>Nothing changes yet:</strong> ${s.still}</p>` : "");
}
// The identity behind a step, right beside the step: its general form, then which piece of this problem plays each part (REQ-125).
function ruleHTML(r) {
  return `<details class="by"><summary>Uses: <b>${r.title}</b></summary>${r.equation}<ul>${r.pieces.map(p => `<li><span class="chip" data-sym="${p.id}">${p.tex}</span> ${p.what}${p.here.length ? `. Here it is ${p.here.map(id => `<span class="chip" data-sym="${id}">${symbols[id].tex}</span> ${symbols[id].name}`).join(" or ")}` : ""}</li>`).join("")}</ul><p>${r.when}</p><p><button class="rule" data-rule="${r.id}">More about it</button></p></details>`;
}
function stepHTML(s, i) {
  const flag = s.skipped ? "You skipped this step" : s.line ? `Your line ${s.line}${s.status === "holds" ? " holds" : s.status === "recheck" ? ": look again" : ""}` : "";
  const lean = L.lean && L.lean.lines ? L.lean.lines.filter(l => l.step === i).map(l => l.html).join("\n") : "";
  const many = s.swap && s.swap.length > 1;
  return `<i>${s.status === "holds" ? "✓" : s.status === "recheck" ? "↻" : i}</i><h3>${s.title}${flag ? `<span class="flag">${flag}</span>` : ""}</h3>
    <div class="inside">${s.latex ? '<button class="copy" title="Copy this step as LaTeX">Copy LaTeX</button>' : ""}${s.math || ""}${s.why ? `<p>${s.why}</p>` : ""}${changeHTML(s)}
    ${s.swap && s.swap.length ? (many ? '<div class="chain">' : "") + s.swap.map(swapHTML).join("") + (many ? `<p>Each time, one piece was replaced by what it equals, and everything else waited.${s.ends ? ` The whole statement is <strong>${s.ends}</strong>.` : ""}</p></div>` : "") : ""}
    ${s.rows ? sumHTML(s.rows, i) : ""}${s.rule ? ruleHTML(rules[s.rule]) : ""}${lean ? `<code>${lean}</code>` : ""}</div>
    <button class="shutter">Show this step</button>`;
}
function show(follow) {
  steps.forEach((s, k) => {
    const li = $("steps").children[k], i = k + 1, closed = shut(i);
    li.className = ["step", s.status, s.skipped && "skipped", closed && "shut", i === at && "now"].filter(Boolean).join(" ");
    li.querySelector(".inside").hidden = closed; li.querySelector(".shutter").hidden = !closed;
    i === at ? li.setAttribute("aria-current", "step") : li.removeAttribute("aria-current");
  });
  fit();
  if (follow && at > 0) $("steps").children[at - 1].scrollIntoView({ block: "center", behavior: "smooth" });
  $("count").textContent = at > 0 ? `${at} of ${steps.length}` : `${steps.length} step${steps.length === 1 ? "" : "s"}`;
  $("next").textContent = at < 0 ? "Start" : at === 0 ? "Show step 1" : at < steps.length ? "Next step" : "Done";
  $("next").disabled = at >= steps.length; $("again").disabled = at < 0;
  // A part of the picture named by a step waits for that step while the steps play, or until the step is opened.
  all("[data-layer]").forEach(el => {
    const first = steps.findIndex(s => (s.show || []).includes(el.dataset.layer)) + 1 || waiting[el.dataset.layer];
    el.style.visibility = first && (shut(first) || (at >= 0 && at < first && at < steps.length && !opened.has(first))) ? "hidden" : "";
  });
  if (V.type === "svg") all("#visual [data-sym]").forEach(el => {
    const wait = symbols[el.dataset.sym]?.wait;
    if (wait) el.toggleAttribute("hidden", shut(wait));
  });
  all("[data-wait]").forEach(el => el.hidden = shut(+el.dataset.wait));
  all("[data-until]").forEach(el => el.hidden = !shut(+el.dataset.until));
  if (L.graph) $("graph").hidden = V.curves.some(c => waiting[c.id] && shut(waiting[c.id]));
  if (lean) { $("copylean").hidden = lean.lines.some(l => l.step && shut(l.step)); $("ask").hidden = !!lean.blank && !!lean.lines[lean.blank.line - 1].step && shut(lean.lines[lean.blank.line - 1].step); }
}
function next() { clearTimeout(timer); at++; show(true); speak(); }
function fit() { all(".swap").forEach(s => { s.classList.remove("long"); if (all(".katex-display", s).some(d => d.scrollWidth > d.clientWidth + 1)) s.classList.add("long"); }); }
if (steps.length) {
  $("steps").append(...steps.map((s, k) => make("li", { html: stepHTML(s, k + 1) })));
  all("#steps > li").forEach((li, k) => {
    li.querySelector(".shutter").onclick = () => { opened.add(k + 1); clearTimeout(timer); at = k + 1; show(); speak(); };
    const copy = li.querySelector(".copy"); if (copy) copy.onclick = () => copied(copy, steps[k].latex);
  });
  all(".sum").forEach(box => box.querySelector(".more").onclick = e => {
    const row = box.querySelector("tr[hidden]"); if (row) row.hidden = false;
    if (!box.querySelector("tr[hidden]")) { e.target.hidden = true; box.querySelector(".settles").hidden = false; }
  });
  $("next").onclick = next;
  $("pause").hidden = !L.answer;
  $("pause").onclick = () => {
    playing = !playing; $("pause").textContent = playing ? "Pause" : "Play"; clearTimeout(timer);
    if (!playing) player.pause(); else if (at >= 0 && at < steps.length) next();
  };
  $("again").onclick = speak;
  const label = () => { $("voice").textContent = talking ? "Voice on" : "Voice off"; $("voice").setAttribute("aria-pressed", talking); };
  label(); $("voice").onclick = () => { talking = !talking; label(); if (!talking) player.pause(); };
  $("hint").textContent = steps.some(s => s.covered) ? "Closed steps wait for you, so you can stop and finish it yourself whenever it clicks." : "Press Start and the steps are read to you, or just read them.";
}
async function copied(button, text) {
  const was = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Couldn't copy"; }
  setTimeout(() => button.textContent = was, 1400);
}

// ---------- putting labels where nothing is in the way ----------
// Each label tries places around its anchor, and takes the one that covers the least.
function settle(box, labels, avoid, W, H) {
  const placed = [], svg = box.querySelector("svg.leaders") || box.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "svg"));
  svg.setAttribute("class", "leaders"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.replaceChildren(); svg.style.cssText = "position:absolute;inset:0;pointer-events:none;width:100%;height:100%";
  const hits = (r, p, pad) => p[0] > r.x - pad && p[0] < r.x + r.w + pad && p[1] > r.y - pad && p[1] < r.y + r.h + pad;
  for (const l of labels) {
    const w = l.el.offsetWidth, h = l.el.offsetHeight; let best = null;
    for (const far of [12, 24, 40, 60, 86, 118]) for (let k = 0; k < 16; k++) {
      const a = k * Math.PI / 8 - Math.PI / 4, cx = Math.cos(a), cy = Math.sin(a);
      const r = { x: l.x + cx * (far + w / 2) - w / 2, y: l.y + cy * (far + h / 2) - h / 2, w, h };
      let cost = far * 0.35 + (cy > 0.2 ? 2 : 0);
      if (r.x < 2 || r.y < 2 || r.x + w > W - 2 || r.y + h > H - 2) cost += 5000;
      for (const q of placed) if (r.x < q.x + q.w + 5 && q.x < r.x + w + 5 && r.y < q.y + q.h + 3 && q.y < r.y + h + 3) cost += 3000;
      for (const p of avoid) if (hits(r, p, 2)) cost += p[2] || 6;
      for (const o of labels) if (hits(r, [o.x, o.y], 5)) cost += 60;
      if (!best || cost < best.cost) best = { ...r, cost, far };
    }
    placed.push(best);
    l.el.style.left = best.x + "px"; l.el.style.top = best.y + "px";
    if (best.far > 14) {
      const tx = Math.max(best.x, Math.min(l.x, best.x + w)), ty = Math.max(best.y, Math.min(l.y, best.y + h));
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      for (const [k, v] of Object.entries({ x1: l.x, y1: l.y, x2: tx, y2: ty, stroke: "var(--muted)", "stroke-width": 1.2 })) line.setAttribute(k, v);
      if (l.el.dataset.layer) line.dataset.layer = l.el.dataset.layer;
      svg.append(line);
    }
  }
}
const NS = "http://www.w3.org/2000/svg";
function el(name, attrs, parent, text) {
  const e = document.createElementNS(NS, name);
  for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  parent.append(e); return e;
}
function arrow(svg, x, y, a, color, layer) { const p = t => `${x + 11 * Math.cos(t)},${y + 11 * Math.sin(t)}`; el("path", { d: `M${x},${y}L${p(a + 2.7)}L${p(a - 2.7)}Z`, fill: color, stroke: "none", "data-layer": layer }, svg); }
const markLabel = m => make("div", { className: "mark", html: m.label || symbols[m.sym].tex, data: { ...(m.sym && { sym: m.sym }), layer: m.id } });

// ---------- picture: a graph ----------
function ticks([a, b]) {
  const raw = (b - a) / 6, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(m => m * p).find(s => s >= raw), out = [];
  for (let v = Math.ceil(a / step); v * step <= b + 1e-9; v++) out.push([v * step, fmt(v * step)]);
  return out;
}
let redraw = () => {};
function plot(V) {
  const W = 640, H = 430, m = { l: 42, r: 14, t: 14, b: 30 }, [x0, x1] = V.x, [y0, y1] = V.y, box = $("visual");
  const X = v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b), color = n => `var(--s${n})`;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": V.caption }, box);
  el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b }, el("clipPath", { id: "clip" }, svg));
  for (const [v, s] of V.xticks || ticks(V.x)) { el("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, stroke: "var(--line)" }, svg); el("text", { x: X(v), y: H - 9, "text-anchor": "middle" }, svg, s); }
  for (const [v, s] of V.yticks || ticks(V.y)) { el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), stroke: "var(--line)" }, svg); el("text", { x: m.l - 7, y: Y(v) + 4, "text-anchor": "end" }, svg, s); }
  if (x0 < 0 && x1 > 0) el("line", { x1: X(0), x2: X(0), y1: m.t, y2: H - m.b, stroke: "var(--muted)" }, svg);
  if (y0 <= 0 && y1 >= 0) el("line", { x1: m.l, x2: W - m.r, y1: Y(0), y2: Y(0), stroke: "var(--muted)" }, svg);
  const gray = V.curves.filter(c => !c.slot), dash = c => [null, "9 5", "2 5", "12 4 2 4"][gray.indexOf(c)];   // gray curves differ by their dashes
  const inside = el("g", { "clip-path": "url(#clip)" }, svg), avoid = [];
  const line = (pts, attrs) => el("path", { d: "M" + pts.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("L"), fill: "none", ...attrs }, inside);
  for (const a of V.marks.filter(a => a.kind === "area")) line([[a.from, 0], ...a.points, [a.to, 0]], { fill: color(a.slot), "fill-opacity": .2, "data-layer": a.id });
  for (const c of V.curves) {
    let d = "", pen = false, last = null;
    c.points.forEach(([x, y], i) => {
      if (y == null || (last != null && Math.abs(y - last) > 2 * (y1 - y0))) pen = false;
      if (y != null) { d += `${pen ? "L" : "M"}${X(x).toFixed(1)},${Y(y).toFixed(1)}`; pen = true; if (i % 3 === 0) avoid.push([X(x), Y(y), 9]); }
      last = y;
    });
    el("path", { d, fill: "none", stroke: color(c.slot), "stroke-width": 2.5, "stroke-linejoin": "round", "stroke-dasharray": dash(c), "data-layer": c.id }, inside);
    const s = make("span", { data: { layer: c.id }, html: `<svg width="26" height="8" style="display:inline;width:26px;vertical-align:middle;margin-right:6px"><path d="M0,4H26" stroke="${color(c.slot)}" stroke-width="3" stroke-dasharray="${dash(c) || ""}"/></svg>${c.label}` }); $("legend").append(s);
  }
  const labels = [];
  for (const k of V.marks) {
    const ink = k.slot ? color(k.slot) : "var(--ink)", px = X(k.at[0]), py = Y(k.at[1]);
    if (k.line) {
      const [p, q] = k.line; line(k.line, { stroke: ink, "stroke-width": k.kind === "slope" || k.kind === "span" ? 3 : 1.8, "stroke-dasharray": k.kind === "x" || k.kind === "y" ? "5 4" : null, "data-layer": k.id });
      for (let t = 0; t <= 1; t += .06) avoid.push([X(p[0] + (q[0] - p[0]) * t), Y(p[1] + (q[1] - p[1]) * t), 9]);
      if (k.kind === "span") { const a = Math.atan2(Y(q[1]) - Y(p[1]), X(q[0]) - X(p[0])); arrow(inside, X(q[0]), Y(q[1]), a, ink, k.id); arrow(inside, X(p[0]), Y(p[1]), a + Math.PI, ink, k.id); }
    }
    if (k.kind === "point" || k.kind === "x" || k.kind === "y") el("circle", { cx: px, cy: py, r: 5.5, fill: ink, stroke: "var(--page)", "stroke-width": 2, "data-layer": k.id }, svg);
    const e = markLabel(k); box.append(e); labels.push({ el: e, px, py });
  }
  const text = all("text", svg).map(t => [+t.getAttribute("x"), +t.getAttribute("y") - 4, 14]);
  redraw = () => { const z = svg.getBoundingClientRect().width / W; if (z) settle(box, labels.map(l => ({ el: l.el, x: l.px * z, y: l.py * z })), [...avoid, ...text].map(p => [p[0] * z, p[1] * z, p[2]]), W * z, H * z); };
  // the values under the pointer, and as a table
  const rows = V.curves[0].points.filter((_, i) => i % 40 === 0).map((p, i) => [p[0], ...V.curves.map(c => c.points[i * 40][1])]);
  $("values").hidden = false;
  $("values").querySelector("table").innerHTML = `<tr><th>x</th>${V.curves.map(c => `<th data-layer="${c.id}">${c.label}</th>`).join("")}</tr>` + rows.map(r => `<tr>${r.map((v, i) => `<td${i ? ` data-layer="${V.curves[i - 1].id}"` : ""}>${fmt(v)}</td>`).join("")}</tr>`).join("");
  const cross = el("line", { y1: m.t, y2: H - m.b, stroke: "var(--muted)", visibility: "hidden" }, svg);
  svg.onpointermove = e => {
    const b = svg.getBoundingClientRect(), x = x0 + ((e.clientX - b.left) / b.width * W - m.l) / (W - m.l - m.r) * (x1 - x0);
    if (x < x0 || x > x1) return svg.onpointerleave();
    const i = Math.round((x - x0) / (x1 - x0) * (V.curves[0].points.length - 1)), px = V.curves[0].points[i][0];
    cross.setAttribute("x1", X(px)); cross.setAttribute("x2", X(px)); cross.setAttribute("visibility", "visible");
    $("tip").innerHTML = `x = ${fmt(px)}<br>` + V.curves.filter(c => svg.querySelector(`path[data-layer="${c.id}"]`).style.visibility !== "hidden").map(c => `${c.label} = ${fmt(c.points[i][1])}`).join("<br>");
    $("tip").hidden = false;
    const f = $("picture").getBoundingClientRect();
    $("tip").style.left = Math.max(4, Math.min(e.clientX - f.left + 14, f.width - $("tip").offsetWidth - 8)) + "px"; $("tip").style.top = e.clientY - f.top + $("picture").scrollTop + 16 + "px";
  };
  svg.onpointerleave = () => { $("tip").hidden = true; cross.setAttribute("visibility", "hidden"); };
}

// ---------- picture: a clock ----------
function clock(V) {
  const n = V.mod, R = 158, laps = Math.max(0, ...V.moves.map(m => Math.max(...m.path) / n | 0)), hops = V.moves.some(m => m.path.length > 2);
  const W = 2 * (R + 40 + V.moves.length * 13 + laps * 5 + (hops ? 14 : 0)), H = W, c = W / 2, box = $("visual");
  // Multiples of p and q wear the colors of p and q.
  const own = (at, other) => { const k = V.marks.find(k => k.at === at); return `var(--s${k && k.slot ? k.slot : other})`; };
  $("picture").style.setProperty("--p", own("p", 2)); $("picture").style.setProperty("--q", own("q", 1));
  const turn = s => s / n * 2 * Math.PI - Math.PI / 2, on = (s, r) => [c + r * Math.cos(turn(s)), c + r * Math.sin(turn(s))];
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": V.caption }, box), avoid = [], labels = [], played = new Set(V.play.map(p => p.r));
  el("circle", { cx: c, cy: c, r: R, fill: "none", stroke: "var(--s0)", "stroke-width": 3 }, svg);
  const fill = { zero: "color-mix(in srgb, var(--ink) 26%, var(--page))", unit: "var(--page)", p: "color-mix(in srgb, var(--p) 40%, var(--page))", q: "color-mix(in srgb, var(--q) 40%, var(--page))", shares: "color-mix(in srgb, var(--q) 40%, var(--page))" };
  const big = n <= 40, size = Math.min(17, big ? 2 * Math.PI * R / n * .43 : 13);
  for (let r = 0; r < n; r++) {
    const [x, y] = on(r, R), it = played.has(r) || r === 0;
    if (!big && !it) { if (n <= 400) el("circle", { cx: x, cy: y, r: 1.6, fill: "var(--muted)" }, svg); continue; }
    el("circle", { cx: x, cy: y, r: size, fill: fill[V.kinds[r]], stroke: it && r ? "var(--ink)" : "var(--s0)", "stroke-width": played.has(r) ? 3.5 : 1.5 }, svg);
    el("text", { x, y: y + size * .34, "text-anchor": "middle", style: `font-size:${size * (n > 99 ? .72 : .95)}px;fill:var(--ink);font-weight:${played.has(r) ? 700 : 400}` }, svg, r);
    for (let k = 0; k < 6; k++) avoid.push([x + size * .8 * Math.cos(k), y + size * .8 * Math.sin(k), 30]);
  }
  const arcs = V.moves.length;
  V.moves.forEach((m, i) => {
    const ink = m.slot ? `var(--s${m.slot})` : i ? "var(--muted)" : "var(--ink)", base = R + size + 10 + i * 13;
    m.ink = ink;
    for (let k = 1; k < m.path.length; k++) {
      const a = m.path[k - 1], b = m.path[k], pts = [], away = s => base + Math.max(0, Math.floor(Math.max(a, b) / n - 1e-9)) * 5 + (m.path.length > 2 ? 14 * Math.sin(Math.PI * (s - a) / (b - a || 1)) : 0);
      for (let t = 0; t <= 60; t++) { const s = a + (b - a) * t / 60; pts.push(on(s, away(s))); }
      el("path", { d: "M" + pts.map(p => p.map(v => v.toFixed(1)).join(",")).join("L"), fill: "none", stroke: ink, "stroke-width": 3 }, svg);
      const [p, q] = [pts[57], pts[60]]; arrow(svg, ...q, Math.atan2(q[1] - p[1], q[0] - p[0]), ink);
      pts.forEach((p, t) => t % 5 === 0 && avoid.push([...p, 12]));
      if (k === 1 && (m.sym || m.label)) { const e = markLabel({ sym: m.sym, label: m.label, id: m.sym }); box.append(e); labels.push({ el: e, px: pts[30][0], py: pts[30][1] }); }
    }
  });
  for (const k of V.marks) {
    if (k.at === "p" || k.at === "q") continue;   // these are named on the grid
    const [x, y] = k.at === "size" ? [c, c] : on(k.at, R - size), e = markLabel(k); box.append(e); labels.push({ el: e, px: x, py: y });
  }
  if (V.moves.some(m => m.turns > 0)) el("text", { x: c, y: c - R + size + 26, "text-anchor": "middle" }, svg, "↻ passing 0 starts a new lap");
  redraw = () => { const z = svg.getBoundingClientRect().width / W; if (z) settle(box, labels.map(l => ({ el: l.el, x: l.px * z, y: l.py * z })), avoid.map(p => [p[0] * z, p[1] * z, p[2]]), W * z, H * z); };

  const [p, q] = V.pair, name = at => { const k = V.marks.find(k => k.at === at); return k ? `<span class="chip" data-sym="${k.sym}">${symbols[k.sym].tex} = ${V.pair[at === "p" ? 0 : 1]}</span>` : V.pair[at === "p" ? 0 : 1]; };
  let html = V.moves.map(m => `<div style="border-left:5px solid ${m.ink};padding-left:14px;margin:12px 0">${m.math}<p>${m.says}</p></div>`).join("");
  if (p) html += `<div class="key"><span><i class="unit"></i>can be undone</span><span><i class="p"></i>holds the factor ${p}</span><span><i class="q"></i>holds the factor ${q}</span><span><i class="zero"></i>holds both: 0</span></div>`;
  else html += V.prime ? `<p>${n} is prime, so everything except 0 can be undone.</p>` : `<div class="key"><span><i class="unit"></i>can be undone</span><span><i class="shares"></i>shares a factor with ${n}</span></div>`;
  if (V.grid) html += `<div class="grid"><h3>The same ${n} spots, as ${p} × ${q}</h3><p>${n} = ${name("p")} · ${name("q")}. Each spot is a pair: its row is the remainder after ÷${p}, its column the remainder after ÷${q}.</p><div class="scroll"><table><tr><th></th>${V.grid[0].map((_, j) => `<th>${j} <small>mod ${q}</small></th>`).join("")}</tr>${V.grid.map((row, i) => `<tr><th>${i} <small>mod ${p}</small></th>${row.map(r => `<td class="${V.kinds[r]}${played.has(r) ? " played" : ""}">${r}</td>`).join("")}</tr>`).join("")}</table></div></div>`;
  html += `<ul class="elements">${V.play.map(e => `<li>${e.says}<small>Its class: { …, ${e.class.map(x => x === e.r ? `<strong>${x}</strong>` : fmt(x)).join(", ")}, … }${p ? ` &nbsp; As a pair: (${e.parts[0]} mod ${p}, ${e.parts[1]} mod ${q})` : ""}</small></li>`).join("")}</ul>`;
  $("under").innerHTML = html;
}

// ---------- the equation with its pieces named ----------
// The space a piece really takes up, without the pieces inside it.
function space(piece) {
  let r = null;
  const walk = document.createTreeWalker(piece, NodeFilter.SHOW_TEXT);
  for (let t; t = walk.nextNode();) {
    if (!t.data.trim() || t.data === "\u200b" || t.parentElement.closest("[data-sym]") !== piece) continue;
    const range = document.createRange(); range.selectNodeContents(t);
    const b = range.getBoundingClientRect(); if (!b.width) continue;
    r = r ? { left: Math.min(r.left, b.left), right: Math.max(r.right, b.right), top: Math.min(r.top, b.top), bottom: Math.max(r.bottom, b.bottom) } : { left: b.left, right: b.right, top: b.top, bottom: b.bottom };
  }
  return r || piece.getBoundingClientRect();
}
function anatomy() {
  const box = $("anatomy"); if (!L.equation || $("pieces").hidden) return;
  if (!box.firstChild) {
    box.innerHTML = `${L.equation}<svg></svg><div class="tags"></div>`;
    const ids = [...new Set(all(".katex-html [data-sym]", box).map(e => e.dataset.sym))];
    box.querySelector(".tags").append(...ids.map(id => make("div", { className: "tag", data: { sym: id }, html: `<b>${symbols[id].name}</b>${role(symbols[id].role)}<span class="get">${symbols[id].brief || symbols[id].get}</span>` })));
  }
  box.classList.remove("stack");
  const home = box.getBoundingClientRect(), eq = box.querySelector(".katex-html"), svg = box.querySelector("svg"), rows = { up: [], down: [] };
  const mid = (() => { const b = all(".katex-html .mrel", box)[0]; const r = (b || eq).getBoundingClientRect(); return (r.top + r.bottom) / 2; })();
  for (const tag of all(".tag", box)) {
    const r = space(all(`.katex-html [data-sym="${tag.dataset.sym}"]`, box)[0]), y = (r.top + r.bottom) / 2, side = Math.abs(y - mid) < 9 ? (rows.up.length <= rows.down.length ? "up" : "down") : y < mid ? "up" : "down";
    rows[side].push({ tag, x: (r.left + r.right) / 2 - home.left, edge: (side === "up" ? r.top + 3 : r.bottom - 1) - home.top, w: tag.offsetWidth, h: tag.offsetHeight });
  }
  svg.replaceChildren();
  const W = home.width, tall = Math.max(0, ...Object.values(rows).flat().map(t => t.h));
  if (Object.values(rows).some(row => row.reduce((a, t) => a + t.w + 14, 0) > W) || all(".katex-display", box)[0].scrollWidth > W + 2) return box.classList.add("stack");
  box.style.paddingBlock = tall + 44 + "px";
  if (box.dataset.tall !== String(tall)) { box.dataset.tall = tall; return anatomy(); }   // measure again with the final space
  for (const side of ["up", "down"]) {
    const row = rows[side].sort((a, b) => a.x - b.x);
    row.forEach((t, i) => { t.at = Math.max(t.x - t.w / 2, i ? row[i - 1].at + row[i - 1].w + 14 : 0); });
    for (let i = row.length - 1, wall = W; i >= 0; i--) { row[i].at = Math.min(row[i].at, wall - row[i].w); wall = row[i].at - 14; }
    // slide each run of touching labels back over the pieces they name
    for (let pass = 0; pass < 40; pass++) row.forEach((t, i) => {
      const lo = i ? row[i - 1].at + row[i - 1].w + 14 : 0, hi = (i < row.length - 1 ? row[i + 1].at - 14 : W) - t.w;
      t.at = Math.max(lo, Math.min(hi, (t.at + t.x - t.w / 2) / 2));
    });
    for (const t of row) {
      const y = side === "up" ? tall - t.h : home.height - tall;
      t.tag.style.left = t.at + "px"; t.tag.style.top = y + "px";
      el("path", { d: `M${t.x},${t.edge}L${t.at + t.w / 2},${side === "up" ? tall + 3 : y - 3}`, "data-sym": t.tag.dataset.sym }, svg);
    }
  }
}

// ---------- symbols ----------
const chip = id => `<span class="chip" data-sym="${id}">${symbols[id].tex}</span>`;
const madeFrom = id => (L.relations || []).filter(r => r.to === id);
if (L.symbols && L.symbols.length) $("table").querySelector("tbody").innerHTML = L.symbols.map(s => `<tr>
  <td><span class="chip" data-sym="${s.id}">${s.tex}</span></td>
  <td data-l="What it is here"><b>${s.name}</b><span data-sym="${s.id}">${role(s.role)}</span><p>${s.means}</p>${(s.as || []).map(a => `<p class="lead">Plays the part of <span data-sym="${a}">${pieces[a] ? pieces[a].tex : a}</span> in <button class="rule" data-rule="${a.split(":")[0]}">${rules[a.split(":")[0]] ? rules[a.split(":")[0]].title : ""}</button></p>`).join("")}${s.off ? `<p class="lead">Not in the picture: ${s.off}</p>` : ""}</td>
  <td data-l="How to get it"><p>${s.get}</p>${madeFrom(s.id).map(r => `<p>from ${r.from.map(chip).join(" ")}</p>`).join("")}</td>
  <td data-l="Here it equals">${s.value ? later(s.wait, s.value) : ""}</td><td data-l="In Lean" class="mono">${later(s.wait, s.lean.replace(/</g, "&lt;"))}</td>
  <td data-l="Used in">${s.steps.length ? "step " + s.steps.join(", ") : ""}</td></tr>`).join("");

// ---------- connections: a map from what you start with to what you want ----------
const order = [];   // relations, simplest first
function drawMap() {
  const box = $("map"), rel = L.relations || []; if (!rel.length || $("links").hidden) return;
  const depth = {}, deep = id => depth[id] ??= Math.max(0, ...madeFrom(id).flatMap(r => r.from).map(f => deep(f) + 1)), ids = Object.keys(symbols); ids.forEach(deep);
  // Something used only much later sits just before it is used.
  for (const id of ids) if (!depth[id]) { const uses = rel.filter(r => r.from.includes(id)).map(r => depth[r.to]); if (uses.length) depth[id] = Math.min(...uses) - 1; }
  if (!order.length) order.push(...rel.map((r, i) => ({ ...r, i })).sort((a, b) => depth[a.to] - depth[b.to]));
  const cols = Math.max(...Object.values(depth)) + 1, slots = Array.from({ length: cols }, () => []), pos = {};
  ids.forEach(id => slots[depth[id]].push(id));
  const edges = [];   // long ones pass through an empty place in every column on the way
  order.forEach((r, k) => r.from.forEach(f => {
    const way = [f]; for (let d = depth[f] + 1; d < depth[r.to]; d++) { const v = `·${f}·${k}·${d}`; slots[d].push(v); way.push(v); }
    edges.push({ k, way: [...way, r.to] });
  }));
  const near = {}; for (const e of edges) for (let i = 1; i < e.way.length; i++) { (near[e.way[i]] ??= []).push(e.way[i - 1]); (near[e.way[i - 1]] ??= []).push(e.way[i]); }
  const rank = () => slots.forEach(s => s.forEach((v, i) => pos[v] = (i + .5) / s.length)); rank();
  for (let pass = 0; pass < 24; pass++) { const s = slots[pass % 2 ? cols - 1 - (pass / 2 | 0) % cols : (pass / 2 | 0) % cols], m = Object.fromEntries(s.map(v => [v, (near[v] || []).reduce((a, u) => a + pos[u], 0) / (near[v] || [1]).length])); s.sort((a, b) => m[a] - m[b]); rank(); }
  box.innerHTML = "<svg></svg>";
  const W = Math.max(box.clientWidth, cols * 205), H = Math.max(...slots.map(s => s.reduce((a, v) => a + (v[0] === "·" ? 34 : 84), 0))) + 16, svg = box.firstChild, P = {};
  svg.setAttribute("width", W); svg.setAttribute("height", H); box.style.height = H + 6 + "px";
  slots.forEach((s, d) => { const total = s.reduce((a, v) => a + (v[0] === "·" ? 34 : 84), 0), gap = (H - total) / (s.length + 1); let y = 0; s.forEach(v => { const h = v[0] === "·" ? 34 : 84; y += gap + h / 2; P[v] = [W * (d + .5) / cols, y]; y += h / 2; }); });
  const node = {};
  for (const id of ids) { const e = make("div", { className: "node", data: { sym: id, node: id }, html: `${symbols[id].tex}<small>${symbols[id].name}</small>${role(symbols[id].role)}` }); e.style.left = P[id][0] + "px"; e.style.top = P[id][1] + "px"; box.append(e); node[id] = e; }
  const done = new Set();
  for (const e of edges) {
    const end = P[e.way.at(-1)], stop = end[0] - node[e.way.at(-1)].offsetWidth / 2 - 30; let d = `M${P[e.way[0]][0]},${P[e.way[0]][1]}`;
    for (let i = 1; i < e.way.length; i++) { const a = P[e.way[i - 1]], b = i === e.way.length - 1 ? [stop, end[1]] : P[e.way[i]], ax = i === 1 ? a[0] + node[e.way[0]].offsetWidth / 2 : a[0], m = (ax + b[0]) / 2; d += `L${ax},${a[1]}C${m},${a[1]} ${m},${b[1]} ${b[0]},${b[1]}`; }
    el("path", { d, "data-k": e.k }, svg);
    if (!done.has(e.k)) { done.add(e.k); el("path", { d: `M${stop},${end[1]}H${end[0] - node[e.way.at(-1)].offsetWidth / 2}`, "data-k": e.k }, svg); const b = make("span", { className: "badge", textContent: e.k + 1, data: { k: e.k } }); b.style.left = stop + "px"; b.style.top = end[1] + "px"; box.append(b); }
  }
  if (!$("how").firstChild) $("how").append(...order.map((r, k) => make("li", { data: { k }, html: `<span class="badge">${k + 1}</span><div><div class="from">${r.from.map(chip).join("")} → ${chip(r.to)}</div>${r.how}</div>` })));
}
function trace(ks, ids) {   // show only these moves and pieces; null shows everything
  all("#map path, #map .badge").forEach(e => e.classList.toggle("off", !!ks && !ks.has(+e.dataset.k)));
  all("#map .node").forEach(e => e.classList.toggle("off", !!ks && !ids.has(e.dataset.node)));
  all("#how li").forEach(e => { e.classList.toggle("off", !!ks && !ks.has(+e.dataset.k)); e.classList.remove("on"); });
}
function behind(id, ks = new Set(), ids = new Set()) { ids.add(id); order.forEach((r, k) => { if (r.to === id && !ks.has(k)) { ks.add(k); r.from.forEach(f => behind(f, ks, ids)); } }); return [ks, ids]; }
let built = -1;
$("map").onpointerover = e => { const n = e.target.closest(".node"); if (n && built < 0) trace(...behind(n.dataset.node)); };
$("map").onpointerout = e => { if (e.target.closest(".node") && built < 0) trace(null); };
function build(to) {
  built = to;
  const over = to >= order.length;
  if (to < 0 || over) { built = -1; trace(null); $("build").textContent = "Build it from the start"; $("whole").hidden = true; return; }
  const ks = new Set(order.slice(0, to + 1).map((_, k) => k)), ids = new Set(order.slice(0, to + 1).flatMap(r => [r.to, ...r.from]));
  trace(ks, ids); all("#how li")[to].classList.add("on"); $("build").textContent = to + 1 < order.length ? "Add the next piece" : "Done"; $("whole").hidden = false;
}
$("build").onclick = () => build(built + 1); $("whole").onclick = () => build(-1);

// ---------- equations ----------
const pathHTML = c => c.path.length ? `<details><summary>Build every piece that leads here (${c.path.length})</summary><ol class="path">${c.path.map(n => `<li><strong>${L.basics[n].title}</strong>${L.basics[n].equation}${L.basics[n].say}</li>`).join("")}<li><strong>${c.title}</strong>${c.equation}${c.say}</li></ol></details>` : "";
const to = ([id, title]) => `<a href="${rules[id] ? "" : "library.html"}#${id}">${title}</a>`, served = /^http/.test(location.protocol);
const link = c => ([id, title, why]) => `<li>${to([id, title])}: ${why}${served ? ` <a class="own" href="/connect#${[c.id, id].sort().join("~")}">Explain it yourself</a>` : ""}</li>`;
// Three ways a formula belongs with the others (REQ-417): what it stands on, what stands on it, and what it is mistaken for.
const kin = c => [["Built from", c.from], ["Leads to", c.to]].filter(([, x]) => x.length).map(([name, x]) => `<dt>${name}</dt><dd>${x.map(to).join(", ")}</dd>`).join("");
const unlike = c => c.confused ? `<dt>Easily confused with</dt><dd><strong>${c.confused[0] ? to(c.confused) : c.confused[1]}.</strong> ${c.confused[2]}</dd>` : "";
$("cards").innerHTML = (L.cards || []).map(c => `<article class="card" id="${c.id}"><div><h3>${c.title}</h3><div class="big">${c.equation}</div><p class="inwords" style="font-size:17px">${c.say}</p>
  <dl><dt>When you can use it</dt><dd>${c.when}</dd><dt>Why it's useful</dt><dd>${c.useful}</dd>${kin(c)}${c.links.length ? `<dt>Connects to</dt><dd><ul style="margin:0;padding-left:18px">${c.links.map(link(c)).join("")}</ul></dd>` : ""}${unlike(c)}${c.lean ? `<dt>In Lean</dt><dd class="mono">${c.lean.replace(/</g, "&lt;")}</dd>` : ""}</dl>${pathHTML(c)}</div>
  <div class="scroll"><table><thead><tr><th>Piece</th><th>What it is</th><th>How to get it</th></tr></thead><tbody>${c.pieces.map(p => `<tr><td><span class="chip" data-sym="${p.id}">${p.tex}</span></td><td>${p.what}<br><span data-sym="${p.id}">${role(p.role)}</span>${p.here.map(h => ` <span class="lead">here: ${chip(h)}</span>`).join("")}</td><td>${p.get}</td></tr>`).join("")}</tbody></table></div></article>`).join("");
if (L.library) {
  $("find").hidden = false; $("every").hidden = true; $("eqtitle").textContent = `${L.cards.length} equations and identities`;
  const index = all(".card").map((a, i) => {
    const c = L.cards[i], eq = a.querySelector(".big");
    return [c.title, c.subject, c.say, c.when, c.useful, ...c.pieces.map(p => p.what),
      ...all(".katex-html", eq).map(el => el.textContent), eq.querySelector("msqrt,mroot") ? "√" : ""].join(" ").toLowerCase();
  });
  $("find").oninput = () => { const w = $("find").value.trim().toLowerCase().split(/\s+/); all(".card").forEach((a, i) => { a.hidden = !w.every(x => index[i].includes(x)); }); };
}

// ---------- Lean ----------
const lean = L.lean && L.lean.lines ? L.lean : null;
if (lean) {
  $("verdict").textContent = { ok: "✓ Lean ran this and accepts every line.", error: "↻ Lean does not accept this, and that is the point: see below.", off: "? Not checked by Lean yet." }[lean.checked]; $("verdict").classList.add(lean.checked);
  $("code").querySelector("tbody").innerHTML = lean.lines.map((l, i) => `${l.step && steps[l.step - 1].covered && (lean.lines[i - 1] || {}).step !== l.step ? `<tr data-until="${l.step}" hidden><td colspan="3" class="lead">The next lines open with step ${l.step}.</td></tr>` : ""}<tr${l.step && steps[l.step - 1].covered ? ` data-wait="${l.step}"` : ""}><td data-l="On paper">${l.paper || ""}</td><td data-l="In Lean">${l.ask || l.html}</td><td data-l="Read it as"><span class="meaning">${l.means || ""}</span>${l.means ? '<button class="reveal" hidden>What does it say?</button>' : ""}</td></tr>`).join("");
  $("quiz").onclick = () => { const on = $("quiz").getAttribute("aria-pressed") !== "true"; $("quiz").setAttribute("aria-pressed", on); all("#code .meaning").forEach(m => { m.hidden = on; if (m.nextSibling) m.nextSibling.hidden = !on; }); };
  all("#code .reveal").forEach(b => b.onclick = () => { b.hidden = true; b.previousSibling.hidden = false; });
  $("copylean").onclick = () => copied($("copylean"), lean.raw);
  const input = $("code").querySelector("input"), k = lean.blank;
  if (input) {
    $("ask").innerHTML = `<strong>Your turn:</strong> one word is missing. ${k.hint}`;
    input.oninput = () => { const ok = [k.word, ...(k.also || [])].includes(input.value.trim()); input.className = ok ? "right" : ""; if (ok) $("ask").innerHTML = `<strong>Yes: ${k.word}.</strong> ${lean.words[k.word] ? lean.words[k.word].means : ""}`; };
    input.onchange = () => { if (input.value.trim() && input.className !== "right") { input.className = "wrong"; $("ask").innerHTML = `<strong>Not that one.</strong> ${k.hint}`; } };
  }
} else if (L.lean) $("verdict").textContent = "No Lean here: " + L.lean.none;

// ---------- signs and words ----------
if (L.words) $("signs").querySelector("tbody").innerHTML = L.words.map(([w, means, spelled, type, use, places]) => `<tr><td>${w}</td><td data-l="What it means">${means}</td><td data-l="Why it's useful">${use || ""}</td><td data-l="In Lean" class="mono">${(spelled || "").replace(/</g, "&lt;")}</td><td data-l="Type it as" class="mono">${type || ""}</td><td data-l="In other places">${(places || []).map(([, eg, what]) => `<div><b class="eg">${eg}</b> ${what}</div>`).join("")}</td></tr>`).join("");

// ---------- pointing at anything explains it ----------
let pinned = false;
const row = (k, v) => v ? `<dt>${k}</dt><dd>${v}</dd>` : "";
function explain(t) {
  const { sym, rule, lean: word } = t.dataset;
  if (word) { const w = L.lean.words[word]; return `<h3 class="mono">${word.replace(/</g, "&lt;")}</h3><p>${w.means}</p><dl>${row("Type it as", w.type && `<span class="mono">${w.type}</span>`)}</dl>`; }
  if (rule) { const r = rules[rule]; return `<h3>${r.title}</h3>${r.equation}<p>${r.say}</p><dl>${row("When you can use it", r.when)}${row("Why it's useful", r.useful)}</dl>`; }
  const s = symbols[sym];
  if (s) { const from = madeFrom(sym).map(r => `${r.from.map(f => symbols[f].tex).join(", ")}: ${r.how}`).join("<br>"); return `<h3>${s.tex} ${s.name}</h3><p>${s.means}</p><dl>${row("Its job", `${s.role}: ${L.roles[s.role][0]}`)}${row("How to get it", s.get)}${s.wait && shut(s.wait) ? row("Here it equals", `opens with step ${s.wait}`) : row("Here it equals", s.value)}${row("Made from", from)}${s.wait && shut(s.wait) ? "" : row("In Lean", `<span class="mono">${s.lean.replace(/</g, "&lt;")}</span>`)}</dl>`; }
  const p = pieces[sym]; if (!p) return "";
  return `<h3>${p.tex}</h3><p>${p.what}</p><dl>${row("Its job", `${p.role}: ${L.roles[p.role][0]}`)}${row("How to get it", p.get)}${row("Here", p.here.map(h => symbols[h].tex).join(", "))}${row("In", p.card.title)}</dl>`;
}
function light(id) {
  all(".lit").forEach(e => e.classList.remove("lit")); if (!id) return;
  const same = new Set([id, ...(symbols[id] ? symbols[id].as || [] : pieces[id] ? pieces[id].here : [])]);
  for (const s of same) all(`[data-sym="${CSS.escape(s)}"]`).forEach(e => e.classList.add("lit"));
}
function open(t) {
  const html = explain(t); if (!html) return;
  const c = $("card"), r = t.getBoundingClientRect(); c.innerHTML = html; c.style.setProperty("--k", getComputedStyle(t).getPropertyValue("--k") || "var(--s0)"); c.hidden = false;
  c.style.left = Math.max(10, Math.min(innerWidth - c.offsetWidth - 10, r.left + r.width / 2 - c.offsetWidth / 2)) + "px";
  c.style.top = (r.bottom + 12 + c.offsetHeight < innerHeight ? r.bottom + 12 : Math.max(8, r.top - c.offsetHeight - 12)) + "px";
  light(t.dataset.sym);
}
function close() { $("card").hidden = true; pinned = false; light(null); }
const WHAT = "[data-sym],[data-rule],[data-lean]";
document.addEventListener("pointerover", e => { const t = e.target.closest && e.target.closest(WHAT); if (pinned || e.pointerType === "touch") return; t ? open(t) : e.target.closest("#card") || close(); });
document.addEventListener("click", e => { if (e.target.closest("#card")) return; const t = e.target.closest(WHAT); close(); if (t) { open(t); pinned = true; } });
document.addEventListener("keydown", e => { if (e.key === "Escape") close(); });
addEventListener("scroll", () => { if (!pinned) close(); }, { passive: true });

// ---------- top of the page ----------
document.title = ($("title").textContent = L.title) + " · Facet";
$("problem").innerHTML = L.problem || "";
const intro = L.mistake || L.answer;
if (intro) { $("where").textContent = L.answer ? L.answer.title || "Answer" : L.mistake.where; $("result").innerHTML = intro.html; $("intro").classList.toggle("mistake", !!L.mistake); }
if (L.useful && (L.useful.more || L.useful.where)) {
  const list = w => `<div class="cases">${w.map(([field, what]) => `<div><b>${field}</b><p>${what}</p></div>`).join("")}</div>`;
  $("cases").innerHTML = (L.useful.where ? `<h3>This one</h3><p>${L.useful.why}</p>${list(L.useful.where)}` : "") + (L.useful.more || []).map(m => `<h3>${m.title}</h3><p>${m.big}</p>${list(m.where)}<p class="without"><strong>Without it:</strong> ${m.without}</p>`).join("");
  $("toapplied").hidden = false;
}
if (L.ladder && L.ladder.rungs.length) {
  const D = L.ladder, have = new Set(), rows = [...D.rungs.flat(), ...D.back], goal = new Set(D.goal), wait = id => symbols[id].wait, value = id => symbols[id].value ? ` <span class="is">${later(wait(id), "= " + symbols[id].value)}</span>` : "";
  const row = (r, k) => `<div class="rung" data-r="${k}"><div class="need"><span class="word">If you have</span>${r.from.map(f => chip(f)).join('<span class="word">and</span>')}</div><div class="do"><span class="word">do this:</span> ${r.how}</div><div class="get"><span class="word">and you get</span>${chip(r.to)}<b>${symbols[r.to].name}</b>${value(r.to)}${goal.has(r.to) ? '<em>the goal</em>' : ""}</div></div>`;
  let k = 0; $("rungs").innerHTML = `<li><h3>Start with</h3>${D.start.map(id => `<p>${chip(id)} <b>${symbols[id].name}</b>: ${symbols[id].get}</p>`).join("")}</li>` + D.rungs.map((g, i) => `<li><h3>${i ? "Then" : "Now you can get"}</h3>${g.map(r => row(r, k++)).join("")}</li>`).join("");
  if (D.back.length) $("backward").innerHTML = `<h3>It runs the other way too</h3>${D.back.map(r => row(r, k++)).join("")}`;
  const ties = (L.cards || []).flatMap(c => c.links.map(([id, title, why]) => [c.title, id, title, why])); if (ties.length) $("ties").innerHTML = `<h3>How it ties into other equations</h3><ul>${ties.map(([from, id, title, why]) => `<li>${from} → <a href="${rules[id] ? "" : "library.html"}#${id}">${title}</a>: ${why}</li>`).join("")}</ul>`;
  const paint = () => {
    const all_ = [...Object.keys(symbols)], reach = new Set(have); for (let more = true; more;) { more = false; for (const r of rows) if (!reach.has(r.to) && r.from.every(f => reach.has(f))) { reach.add(r.to); more = true; } }
    $("have").replaceChildren(...all_.map(id => { const b = make("button", { data: { sym: id, have: id }, html: symbols[id].tex }); b.setAttribute("aria-pressed", have.has(id)); b.title = symbols[id].name; return b; }));
    all(".rung", $("ladder")).forEach((e, i) => { const r = rows[i], now = r.from.every(f => have.has(f)); e.classList.toggle("ready", now && !have.has(r.to)); e.classList.toggle("soon", !now && r.from.every(f => reach.has(f)) && !have.has(r.to)); e.classList.toggle("got", have.has(r.to)); });
  };
  $("have").onclick = e => { const id = e.target.closest("[data-have]")?.dataset.have; if (id) { have.has(id) ? have.delete(id) : have.add(id); paint(); $("have").querySelector(`[data-have="${id}"]`).focus(); } };
  $("allhave").onclick = () => { D.start.forEach(id => have.add(id)); paint(); }; $("nohave").onclick = () => { have.clear(); paint(); }; paint();
}
$("inwords").innerHTML = L.inwords || ""; if (L.work) $("work").innerHTML = L.work.html;
if (L.back) { $("back").href = L.back + ".html"; $("back").hidden = false; }
if (L.graph) {
  const graph = new URL(L.graph, location.href);
  $("graph").href = location.protocol === "file:" ? graph.href : "/graph/graph.html" + graph.hash;
  $("graph").hidden = false;
}
$("geometry").innerHTML = later(L.geometry && L.geometry_step, L.geometry || "");
const V = L.visual || { type: "none" };
for (const part of [...(V.curves || []), ...(V.marks || []), ...(V.moves || [])]) if (part.sym) waiting[part.id || part.sym] = (symbols[part.sym] || {}).wait || 0;
$("caption").innerHTML = V.caption || "";
if (V.type === "plot") plot(V); else if (V.type === "clock") clock(V); else if (V.type === "svg") $("visual").innerHTML = V.svg; else $("caption").textContent = V.why || "";
{
  const rows = steps.flatMap((s, k) => (s.changed || []).map(c => ({ ...c, n: k + 1, wait: s.covered })));
  $("became").querySelector("tbody").innerHTML = rows.map(c => `<tr${c.wait ? ` data-wait="${c.n}"` : ""}><td data-l="Step">${c.n}</td><td data-l="It was"><span data-box="1">${c.was}</span></td><td data-l="Now it is" class="to"><span data-box="1">${c.now}</span></td><td data-l="What happened">${c.alone ? c.how : `<b>${c.how}</b>: ${c.why}`}</td><td data-l="From here on">${c.then || ""}</td></tr>`).join("");
  if (L.useful) { $("useful").hidden = false; $("usewhy").innerHTML = L.useful.why; $("usewhen").innerHTML = L.useful.when; }
}
const have = { ladder: L.ladder && L.ladder.rungs.length, applied: L.useful && (L.useful.more || L.useful.where), changes: steps.some(s => (s.changed || []).length), start: !L.library, pieces: L.equation, walk: steps.length || V.type !== "none", symbols: L.symbols && L.symbols.length, links: L.relations && L.relations.length, equations: L.cards && L.cards.length, lean: L.lean, signs: L.words && L.words.length };
for (const id in have) $(id).hidden = !have[id];
$("steps").parentNode.hidden = !steps.length;
$("picture").hidden = V.type === "none" && !V.why; $("intro").hidden = !intro; if (!lean) for (const b of ["quiz", "copylean", "code"]) $(b).hidden = true;
// Only the steps and the picture are open at first. Everything else is one click away, and is drawn when it is opened.
const extras = L.library ? [] : all("[data-nav]").filter(s => !s.hidden && s.id !== "walk");
$("nav").append(...all("[data-nav]").filter(s => !s.hidden).map(s => make("a", { href: "#" + s.id, textContent: s.dataset.nav, hidden: extras.includes(s) })));
$("morelist").append(...extras.map(s => { const b = make("button", { textContent: (s.querySelector("h2") || {}).textContent || s.dataset.nav, onclick: () => { unfold(s, s.hidden); if (!s.hidden) s.scrollIntoView({ block: "start", behavior: "smooth" }); } }); b.setAttribute("aria-expanded", false); b.setAttribute("aria-controls", s.id); return b; }));
$("more").hidden = !extras.length;
function unfold(s, on) {
  s.hidden = !on; $("morelist").children[extras.indexOf(s)].setAttribute("aria-expanded", on); $("nav").querySelector(`[href="#${s.id}"]`).hidden = !on;
  if (on) layout();
}
// A link to something inside a closed part opens that part first.
function reach(hash) { const to = /^#[\w-]+$/.test(hash) && document.getElementById(hash.slice(1)), s = to && extras.find(x => x.contains(to)); if (L.library && to && to.hidden && to.classList.contains("card")) { $("find").value = ""; $("find").oninput(); return to; } if (s && s.hidden) { unfold(s, true); return to; } }
extras.forEach(s => s.hidden = true);
addEventListener("hashchange", () => reach(location.hash)?.scrollIntoView());
document.addEventListener("click", e => { const a = e.target.closest('a[href^="#"]'); if (a) reach(a.getAttribute("href")); });
function roles(on) { document.body.classList.toggle("roles", on); $("roles").setAttribute("aria-pressed", on); }
$("roles").onclick = () => { const on = !document.body.classList.contains("roles"); roles(on); remember("roles", on ? "1" : ""); delete $("anatomy").dataset.tall; anatomy(); };
roles(remember("roles") === "1");

// ---------- which equation this page is about: it stays in view, and says so when it is a different one from last time ----------
if (location.protocol === "http:") { $("menu").hidden = false; $("mine").hidden = !!L.work; }
if (!L.library) {
  const list = L.work ? L.work.list : [], here = list.findIndex(i => i.here), eq = here >= 0 ? list[here].math : L.work ? "" : L.problem || L.title;
  $("now").hidden = false; $("noweq").innerHTML = eq;
  $("nowkind").textContent = here >= 0 ? `Checking problem ${here + 1} of ${list.length}.` : L.work ? "Checking your whole page" : L.mistake ? "Explaining" : "Answer to";
  $("nowall").append(...list.map((i, k) => make("a", { href: `#p${k + 1}`, textContent: `${k + 1} ${i.mark}`, className: i.status, title: { holds: "Holds", recheck: "Look again", open: "Open", unclear: "Not judged yet" }[i.status], ariaCurrent: i.here ? "true" : null })));
  const old = remember("equation");
  if (eq && old && old !== eq) { $("nowwas").innerHTML = `New equation. Before this: ${old}`; $("nowwas").hidden = false; $("now").classList.add("new"); setTimeout(() => { $("nowwas").hidden = true; $("now").classList.remove("new"); }, 9000); }
  if (eq) remember("equation", eq);
}

// ---------- change it yourself: move a letter and the picture answers ----------
const work = (t, env) => {
  if (typeof t === "number") return t; if (typeof t === "string") return t in env ? env[t] : { pi: Math.PI, e: Math.E }[t];
  const [op, a, b] = [t[0], work(t[1], env), t.length > 2 ? work(t[2], env) : 0];
  return op === "+" ? a + b : op === "-" ? a - b : op === "*" ? a * b : op === "/" ? a / b : op === "^" ? a ** b : Math[op](a);
};
if (L.play) {
  const P = L.play, start = {}, env = {}; $("play").hidden = false;
  if (P.logic) {
    const letters = [], seen = [], tf = v => v ? "T" : "F", value = t => typeof t === "string" ? env[t] : typeof t === "boolean" ? t : t[0] === "¬" ? !value(t[1]) : t[0] === "∧" ? value(t[1]) && value(t[2]) : t[0] === "∨" ? value(t[1]) || value(t[2]) : t[0] === "→" ? !value(t[1]) || value(t[2]) : value(t[1]) === value(t[2]);
    const text = (t, inner) => Array.isArray(t) ? t[0] === "¬" ? "¬" + text(t[1], true) : (inner ? "(" : "") + `${text(t[1], true)} ${t[0]} ${text(t[2], true)}` + (inner ? ")" : "") : String(t);
    const look = t => { if (Array.isArray(t)) { t.slice(1).forEach(look); if (!seen.some(s => text(s) === text(t))) seen.push(t); } else if (typeof t === "string" && !letters.includes(t)) letters.push(t); }; look(P.tree); letters.sort().forEach(l => start[l] = env[l] = true);
    const paint = () => { $("playset").replaceChildren(...letters.map(l => make("button", { textContent: `${l} is ${tf(env[l])}. Flip it`, onclick: () => { const at = letters.indexOf(l); env[l] = !env[l]; paint(); $("playset").children[at].focus(); } })));
      $("playview").innerHTML = `<table>${seen.map((t, i) => `<tr class="${i === seen.length - 1 ? "whole" : ""}"><td>${text(t)}</td><td>${t.slice(1).map(x => tf(value(x))).join(` ${t[0]} `).replace(/^(.)$/, "¬$1")}</td><td>=</td><td><b class="${tf(value(t))}">${tf(value(t))}</b></td></tr>`).join("")}</table>`; };
    $("playback").onclick = () => { Object.assign(env, start); paint(); }; paint();
  } else {
    const [x0, x1] = P.x, [y0, y1] = P.y, X = x => (x - x0) / (x1 - x0) * 420, Y = y => 220 - (y - y0) / (y1 - y0) * 220;
    const line = e => { let d = "", up = false; for (let i = 0; i <= 420; i++) { const x = x0 + (x1 - x0) * i / 420, y = work(P.tree, { ...e, x }), ok = Number.isFinite(y) && Math.abs(y) < 1e4; d += ok ? `${up ? "L" : "M"}${i} ${Y(y).toFixed(1)}` : ""; up = ok; } return d; };
    for (const [k, l] of Object.entries(P.letters)) start[k] = env[k] = l.start; const first = line(start);
    $("playmath").innerHTML = P.show; $("playview").innerHTML = `<svg viewBox="0 0 420 220" role="img" aria-label="The graph as you change it. Dashed: where it started"><g stroke="var(--line)" stroke-width="1.5"><path d="M0 ${Y(0)}H420M${X(0)} 0V220"/></g><path d="${first}" fill="none" stroke="var(--s0)" stroke-width="2" stroke-dasharray="6 5"/><path class="live" fill="none" stroke="var(--s1)" stroke-width="3.5"/></svg>`;
    const paint = () => $("playview").querySelector(".live").setAttribute("d", line(env));
    $("playset").innerHTML = Object.entries(P.letters).map(([k, l]) => `<label><span>${l.tex} = <output>${fmt(l.start)}</output></span><input type="range" data-k="${k}" min="${l.from}" max="${l.to}" step="${l.step}" value="${l.start}"><small>${l.does}</small></label>`).join("");
    $("playset").oninput = e => { env[e.target.dataset.k] = +e.target.value; e.target.parentNode.querySelector("output").textContent = fmt(+e.target.value); paint(); };
    $("playback").onclick = () => { all("input", $("playset")).forEach(i => { i.value = start[i.dataset.k]; i.dispatchEvent(new Event("input", { bubbles: true })); }); }; paint();
  }
}

// ---------- "I'm not sure": kept for the weekly quiz ----------
if (location.protocol === "http:" && steps.length && !L.library) {
  $("allsigns").hidden = $("doubt").hidden = false; const name = location.pathname.split("/").pop().replace(".html", ""), get = async () => { const v = await (await fetch("/progress/unsure")).json(); return v.pages ? v : { pages: {} }; };
  const mark = on => { $("unsure").setAttribute("aria-pressed", on); $("unsure").textContent = on ? "Marked: not sure yet" : "I’m not sure about this one"; };
  get().then(v => mark(name in v.pages)).catch(() => {});
  $("unsure").onclick = async () => { try { const v = await get(), on = !(name in v.pages); if (on) v.pages[name] = { title: L.title, at: Date.now() }; else delete v.pages[name]; if (!(await fetch("/progress/unsure", { method: "POST", headers: { "X-MathLeet": "1" }, body: JSON.stringify(v) })).ok) throw 0; mark(on); } catch { $("doubt").querySelector("span").textContent = "That didn’t save. Is MathLeet still running?"; } };
}

// ---------- hints ----------
function hint(card, upTo) {
  const every = all(".hint", card); every.forEach((h, i) => { if (i < upTo) h.hidden = false; });
  const left = every.filter(h => h.hidden).length, ask = card.querySelector(".ask");
  ask.querySelector("button").hidden = !left;
  ask.querySelector("span").textContent = !left ? steps.length ? "That was the last hint. The closed steps below show the rest." : "That was the last hint. Say “show me why” for the rest."
    : left < every.length ? "Want another hint?" : "Want a hint?";
  if (upTo) every[Math.min(upTo, every.length) - 1].scrollIntoView({ block: "center" });
}
all(".lines").forEach(card => {
  if (!card.querySelector(".hint")) return;
  card.querySelector(".more").onclick = () => hint(card, all(".hint:not([hidden])", card).length + 1);
  const asked = card.classList.contains("here") && location.hash.match(/^#hint=(\d+)$/);
  hint(card, asked ? +asked[1] : 0);
});

// ---------- following along: a gesture shows here at once, and the page changes when the answer is ready ----------
let turn = null, busy = null;
const front = () => { try { window.webkit.messageHandlers.front.postMessage(""); } catch {} };
async function follow() {
  if (document.hidden && !(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.front)) return;
  try {
    const now = await (await fetch("/now")).json();
    if (turn !== null && now.turn !== turn && now.page) { front(); const [page, after] = now.page.split("#"); location.href = `/${page}?turn=${now.turn}${after ? "#" + after : ""}`; }
    if (busy !== null && now.busy && now.busyTurn !== busy) { front(); location.href = "/facet"; return; }   // the live screen shows how the check goes
    $("busy").hidden = !now.busy; $("busy").textContent = now.busy ? { tap: "Got your double tap", palm: "Got your raised palm", drag: "Got your slide" }[now.busy] + ". Checking your page…" : "";
    turn = now.turn; busy = now.busyTurn;
  } catch {}   // opened as a file, or MathLeet has stopped
}
if (location.protocol === "http:") { follow(); setInterval(follow, 700); }

const jump = location.hash.match(/^#step=(\d+)$/);   // open silently at a given step
if (jump) at = Math.min(+jump[1], steps.length);
if (steps.length) show();
function layout() { delete $("anatomy").dataset.tall; anatomy(); drawMap(); redraw(); if (steps.length) { fit(); show(); } }
document.fonts.ready.then(() => { layout(); const to = reach(location.hash); if (to) to.scrollIntoView(); });
let last = innerWidth; addEventListener("resize", () => { if (innerWidth !== last) { last = innerWidth; layout(); } });
