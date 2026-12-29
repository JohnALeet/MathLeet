// One color per piece of jargon: the word in a sentence and its sign in an equation light up in exactly the same color.
// Every page with math loads this. It works on whatever is on the page, also on what is added later.
// To add one: [id, signs, words (a pattern), color as an angle from 0 to 360, meaning]. A color too close to one already on the page moves until it is easy to tell apart.
(() => {
  const TERMS = [
    ["and", "∧", "AND|“and”|and (?=statement)|both (?:are|must be) true|conjunction|^and(?=:)", 300, "and: true only when both sides are true"],
    ["or", "∨", "OR|“or”|or (?=statement)|at least one (?:is|of them is) true|disjunction|^or(?=:)", 345, "or: true when at least one side is true"],
    ["not", "¬", "NOT|“not”|not (?=statement)|negations?|negated|opposite of|flips?|^not(?=:)", 215, "not: swaps true and false"],
    ["if", "→", "IF(?=\\b)|“if”|“if … then”|“if p,? then q”|if … then|implication|implies|promise", 125, "if … then: fails only when the start is true and the end is false"],
    ["iff", "⇔|↔", "exactly when|if and only if", 305, "each side forces the other"],
    ["so", "⇒", "forces|therefore", 205, "so: the left side forces the right side"],
    ["toward", "", "approaches|gets closer (?:and closer )?to|closes in on", 330, "gets closer and closer to"],
    ["root", "", "square roots?|under the root|the root of", 20, "undoes a square"],
    ["power", "", "exponents?|powers?|squared|cubed|squaring", 285, "how many times it is multiplied by itself"],
    ["pm", "±", "plus or minus", 100, "two answers in one: once with plus, once with minus"],
    ["partial", "∂", "partial derivatives?", 175, "change one letter, hold the rest still"],
    ["prime", "′", "derivatives?|slopes?|prime(?! number| factor)", 175, "how steep it is at each point"],
    ["integral", "∫", "integrals?|integrate[ds]?|antiderivatives?", 230, "adds up tiny pieces"],
    ["sum", "∑", "sums?|series|running totals?", 75, "add up all the terms"],
    ["product", "∏", "products?", 320, "multiply all the terms"],
    ["limit", "lim", "limits?", 130, "the value it gets closer and closer to"],
    ["sin", "sin", "sines?", 200, "height on the unit circle"], ["cos", "cos", "cosines?", 30, "distance across on the unit circle"], ["tan", "tan", "tangent(?! line)", 110, "sine ÷ cosine"],
    ["ln", "ln", "natural log(?:arithm)?s?", 160, "the power of e that gives this"], ["log", "log", "logarithms?", 60, "the power of the base that gives this"],
    ["in", "∈", "is in|members? of|elements? of", 215, "is one of the things in the set"], ["notin", "∉", "is not in|not a member", 10, "is not in the set"], ["union", "∪", "unions?", 50, "in either set"], ["inter", "∩", "intersections?", 255, "in both sets"], ["subset", "⊆|⊂", "subsets?", 140, "everything in it is also in the bigger set"], ["empty", "∅", "empty set", 340, "a set with nothing in it"],
    ["all", "∀", "for every|for all|for any", 90, "true for every one"], ["some", "∃", "there exists|there is at least one", 300, "at least one works"],
    ["same", "≡", "congruent|same remainder|equivalent", 185, "the same on this clock or, in logic, always the same T or F"], ["mod", "mod", "modulus|remainders?|modulo", 65, "keep only what is left over"], ["perp", "⊥", "perpendicular|right angles?", 270, "they meet at 90°"],
    ["ne", "≠", "not equal|doesn’t equal|isn’t equal", 25, "not equal"], ["le", "≤", "at most|less than or equal", 120, "less than or equal"], ["ge", "≥", "at least(?! one)|greater than or equal", 290, "greater than or equal"], ["lt", "<", "less than(?! or)|smaller than", 80, "less than"], ["gt", ">", "greater than(?! or)|bigger than", 225, "greater than"],
    ["infinity", "∞", "infinity|endlessly many", 240, "grows without end"], ["pi", "π", "pi", 350, "about 3.14159: half a turn"], ["delta", "Δ", "change in", 105, "the change in"],
  ].map(([id, sign, words, hue, means]) => ({ id, sign: sign ? sign.split("|") : [], word: new RegExp(`(?<![\\p{L}\\d])(?:${words.replace(/(^|\|)([a-z])/g, (_, bar, c) => `${bar}[${c}${c.toUpperCase()}]`)})(?![\\p{L}\\d])`, "gu"), hue, means }));
  const BY = Object.fromEntries(TERMS.map(t => [t.id, t])), bySign = {}; TERMS.forEach(t => t.sign.forEach(s => bySign[s] = t));
  // Outside typeset math, only signs that can't be punctuation. An arrow counts when it stands between two statements: "p → q".
  const PLAIN = /[∧∨¬⇔↔⇒±∂∫∑∏∈∉∪∩⊆∅∀∃≡⊥≠≤≥∞πΔ]|(?<=[\p{L}\d)] ?)→(?= ?(?!ℝ)[\p{L}(¬])/gu, TYPESET = /lim|sin|cos|tan|ln|log|mod|[∧∨¬→⇔↔⇒±∂′∫∑∏∈∉∪∩⊆⊂∅∀∃≡⊥≤≥<>∞πΔ]/gu;
  const SKIP = "script,style,textarea,input,select,nav,svg,.jg,.katex-mathml,[data-nojargon]";
  const style = document.createElement("style");
  style.textContent = `.jg { background:linear-gradient(var(--j),var(--j)) 0 100% / 100% 2px no-repeat, color-mix(in oklab, var(--j) 9%, transparent); border-radius:3px 3px 1px 1px; cursor:help; transition:background-color .2s; } .jg:hover { background-color:color-mix(in oklab, var(--j) 34%, transparent); }
    .jg.root { background:none; box-shadow:none; } .jg.root > .vlist-t > .vlist-r:first-child > .vlist > span:last-child svg, .jg.root .hide-tail > svg { fill:var(--j); } .jg.root .hide-tail { background:color-mix(in oklab, var(--j) 26%, transparent); }
    .large-op .jg, .large-op.jg { background:linear-gradient(color-mix(in oklab, var(--j) 48%, var(--page, var(--bg, Canvas))) 0 0) center / 100% 58% no-repeat; box-shadow:none; }
    .jg.lit { outline:2.5px solid var(--j); outline-offset:1px; }`;
  document.head.append(style);

  // ---------- colors ----------
  const lab = (L, C, h) => [L, C * Math.cos(h * Math.PI / 180), C * Math.sin(h * Math.PI / 180)], apart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const hex = s => { const m = /^#([0-9a-f]{6})$/i.exec(s.trim()); if (!m) return null; const [r, g, b] = [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    const l = Math.cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b), n = Math.cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b), s2 = Math.cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b);
    return [.2104542553 * l + .793617785 * n - .0040720468 * s2, 1.9779984951 * l - 2.428592205 * n + .4505937099 * s2, .0259040371 * l + .7827717662 * n - .808675766 * s2]; };
  const POOL = [[.72, .15], [.58, .17], [.84, .11]].flatMap(([L, C]) => Array.from({ length: 24 }, (_, i) => ({ L, C, h: i * 15, at: lab(L, C, i * 15) }))), given = {}, taken = [];
  function color(t) {
    if (given[t.id]) return given[t.id];
    const used = [...taken, ...new Set([...document.querySelectorAll("[data-sym]")].map(e => getComputedStyle(e).getPropertyValue("--k")))].map(c => typeof c === "string" ? hex(c) : c).filter(Boolean);
    const want = lab(.72, .15, t.hue), room = c => Math.min(1, ...used.map(u => apart(u, c.at)));
    const best = POOL.filter(c => room(c) >= .1).sort((a, b) => apart(a.at, want) - apart(b.at, want))[0] || [...POOL].sort((a, b) => room(b) - room(a))[0];
    taken.push(best.at); return given[t.id] = `oklch(${best.L} ${best.C} ${best.h})`;
  }
  const paint = (e, t) => { e.classList.add("jg"); e.dataset.jargon = t.id; e.style.setProperty("--j", color(t)); if (!e.title) e.title = t.means; };
  function wrap(node, pattern, find) {
    const text = node.data; let at = 0, out = null;
    for (const m of text.matchAll(pattern)) { const t = find(m[0], m); if (!t || m.index < at || !m[0]) continue;
      out ||= document.createDocumentFragment(); const word = m[0].trimEnd(), e = document.createElement("span"); e.textContent = word; paint(e, t); out.append(text.slice(at, m.index), e); at = m.index + word.length; }
    if (out) { out.append(text.slice(at)); node.replaceWith(out); }
  }

  // ---------- the names a page gives its own letters: "the discriminant" gets the color of D ----------
  function names() {
    let L; try { L = JSON.parse(document.getElementById("data").textContent); } catch { return []; }
    const all = (L.symbols || []).map(s => [s.id, String(s.name || "").replace(/<[^>]*>/g, "").replace(/^(the|a|an) /i, "").trim()]).filter(([, n]) => n.length > 3), count = {};
    all.forEach(([, n]) => count[n] = (count[n] || 0) + 1);
    return all.filter(([, n]) => count[n] === 1).sort((a, b) => b[1].length - a[1].length).map(([id, n]) => [id, new RegExp(`${/ /.test(n) ? "(?<![\\p{L}\\d])" : "(?<=(?<![\\p{L}\\d])(?:the|this|your) )"}${n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\d])`, "giu")]);
  }
  const NAMES = names();

  // ---------- one pass over the page ----------
  const texts = root => { const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => n.data.trim() && !n.parentElement.closest(SKIP) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT }), out = []; while (w.nextNode()) out.push(w.currentNode); return out; };
  function pass() {
    for (const e of document.querySelectorAll(".katex-html .sqrt:not(.jg)")) { paint(e, BY.root); e.classList.add("root"); }
    for (const e of document.querySelectorAll(".katex-html .msupsub > .vlist-t:not(.vlist-t2) [class*=\"sizing\"]")) if (!e.closest(".jg:not(.root)") && !/[′∘]/.test(e.textContent) && e.textContent.trim()) paint(e, /^\(.*\)$/.test(e.textContent.replace(/\u200b/g, "").trim()) ? BY.prime : BY.power);   // f⁽ⁿ⁾ counts derivatives. It is not a power
    for (const e of document.querySelectorAll(".katex-html .mrel")) if (!e.closest(".jg:not(.root)") && e.textContent.includes("\ue020") && !e.parentElement.closest(".mrel")) paint(e, BY.ne);
    for (const n of texts(document.body)) {
      const math = n.parentElement.closest(".katex-html");
      if (math) wrap(n, TYPESET, s => s === "→" && n.parentElement.closest(".op-limits") ? BY.toward : bySign[s]);
      else if (n.data.trim() === "→" && n.parentElement.closest("#signs td:first-child")) wrap(n, /→/g, () => BY.if);
      else wrap(n, PLAIN, s => bySign[s]);
    }
    const here = new Set([...document.querySelectorAll("[data-jargon]")].map(e => e.dataset.jargon)), live = TERMS.filter(t => here.has(t.id));
    for (const n of texts(document.body)) {
      if (n.parentElement.closest(".katex,code,pre,.mono,[data-sym],.named")) continue;
      const hits = [];
      if (!n.parentElement.closest("#applied,.use,button,h2,h3")) for (const [id, re] of NAMES) for (const m of n.data.matchAll(re)) hits.push([m.index, m[0].length, id, null]);
      for (const t of live) for (const m of n.data.matchAll(t.word)) hits.push([m.index, m[0].trimEnd().length, null, t]);
      hits.sort((a, b) => a[0] - b[0] || b[1] - a[1]); if (!hits.length) continue;
      const out = document.createDocumentFragment(), text = n.data; let at = 0;
      for (const [i, len, id, t] of hits) { if (i < at) continue; const e = document.createElement("span"); e.textContent = text.slice(i, i + len);
        if (t) paint(e, t); else { e.className = "jg named"; e.dataset.sym = id; e.style.setProperty("--j", "var(--k)"); } out.append(text.slice(at, i), e); at = i + len; }
      out.append(text.slice(at)); n.replaceWith(out);
    }
  }
  let waiting = 0; const watch = new MutationObserver(() => { clearTimeout(waiting); waiting = setTimeout(run, 60); });
  function run() { watch.disconnect(); try { pass(); } finally { watch.observe(document.body, { childList: true, subtree: true, characterData: true }); } }
  const light = on => e => { const id = e.target.closest?.("[data-jargon]")?.dataset.jargon; if (id) document.querySelectorAll(`[data-jargon="${id}"]`).forEach(x => x.classList.toggle("lit", on)); };
  document.addEventListener("pointerover", light(true)); document.addEventListener("pointerout", light(false));
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
