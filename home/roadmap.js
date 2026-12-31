"use strict";
// The road map of a subject (REQ-436). Its lines run from left to right, its topics are the stations, and a dashed transfer shows what one line hands to another.
// roadmap(subject, { at, go }) gives the drawing. at: the station to mark. Every station is a link to its lesson.
const ROADMAP = (() => {
  const DX = 132, DY = 128, LEFT = 74, TOP = 62;
  // A station stands right of the one before it on its line, and never left of what it needs from another line.
  function columns(s) {
    const col = {}, line = {}, before = {}; s.lines.forEach((l, i) => l.stations.forEach((id, k) => { line[id] = i; before[id] = l.stations[k - 1]; }));
    const needs = {}; for (const c of s.crossings) (needs[c.to] ??= []).push(c.from);
    const at = (id, seen = []) => { if (id in col) return col[id]; if (seen.includes(id)) return 0; const on = [...seen, id]; return col[id] = Math.max(0, before[id] ? at(before[id], on) + 1 : 0, ...(needs[id] || []).map(n => at(n, on))); };
    for (const l of s.lines) l.stations.forEach(id => at(id)); return { col, line };
  }
  function layout(s) {
    const { col, line } = columns(s), spot = {}; for (const id in col) spot[id] = [LEFT + col[id] * DX, TOP + line[id] * DY];
    const all = Object.values(spot), rows = Object.fromEntries(s.topics.map(t => [t.id, wrap(t.title).length])), taken = [...all, ...Object.entries(spot).flatMap(([id, [x, y]]) => Array.from({ length:rows[id] }, (_, i) => [-44, -15, 15, 44].map(k => [x + k, y + 24 + i * 14.5])).flat())], w = LEFT * 2 + Math.max(...Object.values(col)) * DX, h = TOP + (s.lines.length - 1) * DY + 62;
    const transfers = s.crossings.map((c, i) => {
      const [x, y] = spot[c.from], [u, v] = spot[c.to], down = v > y ? 1 : -1, far = Math.abs(v - y) > DY + 1, side = u === x ? (far ? 1 : 0) : 0;
      // Through more than one row the way runs between two columns, so that it passes no station.
      const lane = far ? (u > x ? u - DX / 2 : x + DX / 2) : 0, r = 16;
      const pts = far ? [[x, y], [lane, y + down * 40], [lane, v - down * 40], [u, v]] : [[x, y], [x + side, y + (v - y) * .5], [u, y + (v - y) * .5], [u, v]];
      const at = t => { const b = [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3]; return far ? along(pts, t) : [0, 1].map(k => pts.reduce((a, p, j) => a + p[k] * b[j], 0)); };
      const d = far ? `M${pts[0]}C${x} ${y + down * 34} ${lane} ${y + down * 24} ${lane} ${y + down * 58}L${lane} ${v - down * 58}C${lane} ${v - down * 24} ${u} ${v - down * 34} ${pts[3]}` : `M${pts[0]}C${pts[1]} ${pts[2]} ${pts[3]}`;
      let best = null; for (const t of [.5, .45, .55, .4, .6, .35, .65, .3, .7, .25, .75]) { const p = at(t), room = Math.min(...taken.map(q => Math.hypot(p[0] - q[0], (p[1] - q[1])))) - Math.abs(t - .5) * 12; if (!best || room > best.room + 1) best = { p, room }; if (best.room > 26) break; }
      taken.push(best.p); return { ...c, n:i + 1, d, badge:best.p };
    });
    return { spot, col, line, transfers, w, h };
  }
  function along(p, t) { const l = p.slice(1).map((b, i) => Math.hypot(b[0] - p[i][0], b[1] - p[i][1])), all = l.reduce((a, b) => a + b); let s = t * all; for (let i = 0; i < l.length; i++) { if (s <= l[i] || i === l.length - 1) { const k = s / l[i]; return [0, 1].map(j => p[i][j] + (p[i + 1][j] - p[i][j]) * k); } s -= l[i]; } }
  function wrap(title, most = 17) { const out = [""]; for (const w of title.split(" ")) { const now = out.at(-1); if (now && (now + " " + w).length > most) out.push(w); else out[out.length - 1] = (now + " " + w).trim(); } return out; }
  function draw(s, { at = null, url = t => "/station#" + t } = {}) {
    const NS = "http://www.w3.org/2000/svg", make = (tag, a = {}, ...kids) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); e.append(...kids); return e; };
    const m = layout(s), T = Object.fromEntries(s.topics.map(t => [t.id, t])), svg = make("svg", { class:"road" + (m.transfers.length > 9 ? " busy" : ""), viewBox:`0 0 ${m.w} ${m.h}`, role:"group", "aria-label":`Road map of ${s.name}: ${s.topics.length} stations on ${s.lines.length} lines` });
    svg.style.minWidth = m.w * .8 + "px"; svg.style.maxWidth = m.w * 1.25 + "px";
    for (const t of m.transfers) svg.append(make("path", { class:"transfer", d:t.d, "data-t":t.n }));
    s.lines.forEach((l, i) => { const p = l.stations.map(id => m.spot[id]), g = make("path", { class:"rail", d:"M" + p.map(q => q.join(" ")).join("L") + (p.length === 1 ? "h.01" : ""), pathLength:1 }); g.style.setProperty("--line", `var(--p${i + 1})`); g.style.setProperty("--late", i * .12 + "s"); svg.append(g); });
    for (const t of m.transfers) { const g = make("a", { class:"badge", href:"#", "data-t":t.n, "aria-label":`Transfer ${t.n}: ${T[t.from].title} to ${T[t.to].title}` }, make("circle", { cx:t.badge[0], cy:t.badge[1], r:9.5 }), make("text", { x:t.badge[0], y:t.badge[1] + 3.8 }, String(t.n))); svg.append(g); }
    s.lines.forEach((l, i) => l.stations.forEach((id, k) => {
      const [x, y] = m.spot[id], t = T[id], state = t.own?.state === "shown" ? "shown" : t.own?.state === "look" ? "look" : "", hub = m.transfers.some(c => c.from === id || c.to === id), a = make("a", { class:["station", state, hub ? "hub" : "", id === at ? "at" : ""].join(" ").trim(), href:url(id), "data-id":id }), rows = wrap(t.title);
      a.setAttribute("aria-label", `${t.title}. ${l.name}, station ${k + 1} of ${l.stations.length}${state === "shown" ? ". Shown" : ""}`); if (id === at) a.setAttribute("aria-current", "page"); a.style.setProperty("--line", `var(--p${i + 1})`);
      a.append(make("rect", { class:"reach", x:x - DX / 2 + 4, y:y - 20, width:DX - 8, height:28 + rows.length * 15 + 14 })); if (id === at) a.append(make("circle", { class:"halo", cx:x, cy:y, r:17 })); a.append(make("circle", { class:"stop", cx:x, cy:y, r:hub ? 9.5 : 7.5 })); if (state === "shown") a.append(make("path", { class:"tick", d:`M${x - 3.6} ${y + .2}l2.6 2.7 4.8-5.6` }));
      a.append(make("text", { x, y:y + 27 }, ...rows.map((r, j) => make("tspan", { x, dy:j ? 14.5 : 0 }, r)))); svg.append(a);
    }));
    return { svg, transfers:m.transfers };
  }
  // The map with what goes under it: the names of the lines, one sentence about what is pointed at, and each transfer with its reason.
  function put(box, s, options = {}) {
    const el = (tag, cls = "", text = "") => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }, T = Object.fromEntries(s.topics.map(t => [t.id, t])), { svg, transfers } = draw(s, options);
    const key = el("ul", "roadKey"), slide = el("div", "roadSlide"), says = el("p", "roadSays"), rest = options.at ? "" : "Every station is a lesson. Follow a line, or start wherever your problem is."; says.textContent = rest; says.setAttribute("aria-hidden", "true");
    key.append(...s.lines.map((l, i) => { const li = el("li", "", l.name); li.style.setProperty("--line", `var(--p${i + 1})`); return li; })); if (transfers.length) key.append(el("li", "dashed", "One line helps another")); slide.append(svg); box.replaceChildren(key, slide, says);
    const light = (some, text) => { svg.classList.toggle("on", !!some.length); for (const e of svg.querySelectorAll("[data-t]")) e.classList.toggle("lit", some.some(t => t.n === +e.dataset.t)); const near = new Set(some.flatMap(t => [t.from, t.to])); for (const a of svg.querySelectorAll(".station")) a.classList.toggle("near", near.has(a.dataset.id)); for (const li of box.querySelectorAll(".roadWhy li")) li.classList.toggle("lit", some.some(t => t.n === +li.dataset.n)); says.textContent = text; };
    const over = e => { const a = e.target.closest?.(".station, .badge"); if (!a) return light([], rest); if (a.dataset.id) { const id = a.dataset.id; light(transfers.filter(t => t.from === id || t.to === id), typeof PICTURES === "object" && PICTURES[id]?.[1] || T[id].title); } else { const t = transfers[a.dataset.t - 1]; light([t], `${T[t.from].title} helps with ${T[t.to].title}.`); } };
    svg.addEventListener("pointerover", over); svg.addEventListener("focusin", over); svg.addEventListener("pointerleave", () => light([], rest)); svg.addEventListener("focusout", () => light([], rest));
    if (transfers.length && !options.at) {
      const d = el("details", "roadWhy"), ol = el("ol"); d.append(el("summary", "", transfers.length === 1 ? "Why the lines meet" : `Why the lines meet, in ${transfers.length} places`), ol);
      ol.append(...transfers.map(t => { const li = el("li"), p = el("p"), a = el("a", "", T[t.from].title), b = el("a", "", T[t.to].title), why = el("p", "why"); li.dataset.n = t.n; li.id = "transfer" + t.n; a.href = "/station#" + t.from; b.href = "/station#" + t.to; p.append(a, " → ", b); why.innerHTML = t.why; li.append(el("b", "", String(t.n)), p, why); return li; })); box.append(d);
      svg.addEventListener("click", e => { const g = e.target.closest(".badge"); if (!g) return; e.preventDefault(); d.open = true; light([transfers[g.dataset.t - 1]], ""); document.getElementById("transfer" + g.dataset.t).scrollIntoView({ block:"center", behavior:matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); });
    } else svg.addEventListener("click", e => { if (e.target.closest(".badge")) e.preventDefault(); });
    const here = options.at && svg.querySelector(".at .stop"); if (here) requestAnimationFrame(() => { const r = here.getBoundingClientRect(), b = slide.getBoundingClientRect(); slide.scrollLeft += r.left - b.left - b.width / 2; });
  }
  return { layout, put };
})();
if (typeof module !== "undefined") module.exports = ROADMAP;
