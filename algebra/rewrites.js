// Legal rewrites: two lines, is the second one allowed? Then the rule or the condition, then why.
// mountRewrites(root, items, {onAnswer, more, moreText, lit}): items come from algebra/rewrites.py, typeset.
//   onAnswer({id, kind, verdict, ok, at, chose, named})   once per item. ok: both choices were right.
//   more()                                                 when the set is done. It may return new items, or a promise of them.
//   lit                                                    mark the pieces from the start, not only after the first answer
function mountRewrites(root, items, { onAnswer = () => {}, more = null, moreText = "More of these", lit = false } = {}) {
  const STYLE = `
.rw { scroll-margin-top:72px; color:var(--ink,#f3eee2); font:17px/1.55 system-ui, sans-serif; display:grid; grid-template-columns:minmax(0,1fr); gap:16px; text-align:left; } .rw * { box-sizing:border-box; min-width:0; } .rw p, .rw h3 { margin:0; } .rw [hidden] { display:none; }
.rw-top { display:flex; justify-content:space-between; gap:12px; color:var(--muted,#aeb0c6); font-size:15px; }
.rw-lines { display:grid; gap:2px; padding:16px 18px; border-radius:9px; background:var(--tint); } .rw-line small { display:block; color:var(--muted,#aeb0c6); font-size:14px; } .rw-eq { overflow-x:auto; overflow-y:hidden; padding:12px 2px 14px; font-size:24px; white-space:nowrap; } .rw-eq .katex { font-size:1em; } .rw-down { color:var(--muted,#aeb0c6); line-height:1; padding-left:4px; }
.rw [data-box] { display:inline-block; border:2px solid transparent; border-radius:6px; padding:0 2px; margin:0 1.5px; line-height:1.1; transition:background .3s, border-color .3s; }
.rw .rw-lit [data-box] { --c:var(--rw1); border-color:var(--c); background:color-mix(in srgb, var(--c) 30%, transparent); }
.rw .rw-eq [data-box]:has(.mfrac) { padding-block:5px; }
.rw { --rw1:var(--s1,#4d9df5); --rw2:var(--s2,#f47d3c); --rw3:var(--s7,#a596f5); --rw4:var(--s4,#dda11f); }
.rw .rw-lit [data-box="2"] { --c:var(--rw2); } .rw .rw-lit [data-box="3"] { --c:var(--rw3); } .rw .rw-lit [data-box="4"] { --c:var(--rw4); } .rw .rw-lit [data-alone] { border-style:dashed; }
.rw-numbered .rw-lit [data-box]::before { content:attr(data-box); display:inline-block; font:700 11px/14px system-ui, sans-serif; width:14px; height:14px; margin-right:3px; border-radius:50%; text-align:center; background:var(--c); color:var(--bg); vertical-align:.35em; } .rw-numbered .rw-lit sup [data-box]::before, .rw-numbered .rw-lit .msupsub [data-box]::before { vertical-align:0; }
.rw-ask { font:400 21px/1.3 var(--serif,Georgia,serif); } .rw-ask:focus { outline:none; } .rw-tell { color:var(--muted,#aeb0c6); font-size:15px; margin-top:4px !important; }
.rw-choices { display:grid; gap:8px; } .rw-verdicts { grid-template-columns:repeat(3,minmax(0,1fr)); }
.rw button { font:inherit; color:inherit; cursor:pointer; min-height:48px; padding:10px 16px; border-radius:12px; border:1px solid var(--line,#c9cdf026); background:var(--field); } .rw button:hover:enabled { border-color:var(--gold,#f0cb7e); } .rw button:disabled { cursor:default; opacity:1; } .rw button:focus-visible { outline:2px solid var(--gold,#f0cb7e); outline-offset:3px; }
.rw-choice { display:flex; align-items:center; gap:12px; text-align:left; } .rw-choice kbd { flex:none; font:600 13px/22px system-ui, sans-serif; width:22px; height:22px; text-align:center; border-radius:6px; background:var(--tint); color:var(--muted,#aeb0c6); } .rw-choice em { margin-left:auto; flex:none; font-style:normal; font-weight:600; font-size:14px; }
.rw-choice > span { overflow-wrap:anywhere; } .rw-choice .katex { white-space:nowrap; } .rw .rw-right { border-color:var(--good,#7fd6a4); background:color-mix(in srgb,var(--good) 13%,var(--field)); } .rw .rw-wrong { border-color:var(--bad,#ff9a8a); background:color-mix(in srgb,var(--bad) 13%,var(--field)); }
.rw-why { display:grid; gap:12px; border-top:1px solid var(--line,#c9cdf026); padding-top:16px; } .rw-why h3 { font:400 21px/1.3 var(--serif,Georgia,serif); color:var(--gold,#f0cb7e); } .rw-why b { font-weight:600; } .rw-note { color:var(--muted,#aeb0c6); font-size:15px; } .rw-fixed { padding:12px 18px; border-radius:9px; border:1px solid var(--good,#7fd6a4); }
.rw button.rw-next { justify-self:start; font-weight:600; border-radius:9px; padding-inline:22px; background:var(--gold,#f0cb7e); border-color:var(--gold,#f0cb7e); color:var(--onpen); }
@media (max-width:560px) { .rw-verdicts { grid-template-columns:minmax(0,1fr); } .rw-eq { font-size:21px; } .rw-lines, .rw-fixed { padding-inline:12px; } }
@media (prefers-reduced-motion:reduce) { .rw * { transition:none !important; } }`;
  if (!document.getElementById("rw-style")) { const s = document.createElement("style"); s.id = "rw-style"; s.textContent = STYLE; document.head.append(s); }

  const el = (tag, cls, ...kids) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...kids.filter(k => k != null)); return e; };
  const rich = (tag, cls, html) => { const e = el(tag, cls); e.innerHTML = html;
    for (const k of e.querySelectorAll(".katex")) { const t = k.nextSibling, end = t?.nodeType === 3 && t.data.match(/^[.,:;]/), last = k.querySelector(".katex-html")?.lastElementChild; if (end && last) { last.append(end[0]); t.data = t.data.slice(1); } }   // a full stop never starts a line
    return e; };
  const NAMES = { legal:"Legal", if:"Legal only if…", not:"Not legal" };
  const box = el("div", "rw"); root.replaceChildren(box);
  let at = 0, choices = [], started = false;

  // Long lines get a little smaller before they would have to scroll.
  function fit() { for (const e of box.querySelectorAll(".rw-eq")) { e.style.fontSize = ""; const size = parseFloat(getComputedStyle(e).fontSize), over = e.scrollWidth / e.clientWidth; if (!e.clientWidth || over <= 1) continue; let to = Math.floor(size / over); do e.style.fontSize = to + "px"; while (e.scrollWidth > e.clientWidth && --to >= 14); } }
  let width = 0; new ResizeObserver(() => { if (box.clientWidth !== width) { width = box.clientWidth; fit(); } }).observe(box); document.fonts?.ready.then(fit);

  // Every piece has the number of its pair in data-box. A piece with no partner in the other line is dashed.
  function line(item, which, other) {
    const eq = rich("div", "rw-eq", item[which]), theirs = item.pairs[other] || [];
    eq.querySelectorAll("[data-box]").forEach(b => { if (!theirs.includes(Number(b.dataset.box))) b.dataset.alone = ""; });
    return eq;
  }

  function ask(list, labels, cls, done) {
    list.className = "rw-choices " + cls;
    choices = labels.map((label, i) => { const b = el("button", "rw-choice", el("kbd", "", String(i + 1)), rich("span", "", label)); b.type = "button"; b.onclick = () => { choices = []; done(i); }; return b; });
    list.replaceChildren(...choices);
  }
  function mark(list, right, picked) {
    [...list.children].forEach((b, i) => { b.disabled = true; if (i === right) { b.classList.add("rw-right"); b.append(el("em", "", i === picked ? "✓ Your choice" : "✓")); } else if (i === picked) { b.classList.add("rw-wrong"); b.append(el("em", "", "Your choice")); } });
  }

  function show() {
    const item = items[at], order = ["legal", "if", "not"], numbered = new Set([...item.pairs.before, ...item.pairs.after, ...(item.pairs.fixed || [])]).size > 1;
    const lines = el("div", "rw-lines", el("div", "rw-line", el("small", "", "First line"), line(item, "before", "after")), el("div", "rw-down", "↓"), el("div", "rw-line", el("small", "", "Second line"), line(item, "after", "before")));
    const head = el("h3", "rw-ask", "Is the second line allowed?"), tell = el("p", "rw-tell", "Legal: the two lines agree for every number. Legal only if: they agree once one condition is added."), list = el("div"), more_ = el("div"), said = el("div", "rw-why");
    head.tabIndex = -1; said.hidden = true; said.setAttribute("aria-live", "polite"); list.setAttribute("role", "group"); list.setAttribute("aria-label", "Is the second line allowed?");
    box.classList.toggle("rw-numbered", numbered); if (lit) lines.classList.add("rw-lit");
    box.replaceChildren(el("div", "rw-top", el("span", "", `${at + 1} of ${items.length}`)), lines, el("div", "", head, tell), list, more_, said);
    fit();
    if (started) {   // not on the first one: the page around it may be read from the top
      head.focus({ preventScroll:true });
      if (box.getBoundingClientRect().top < 0) box.scrollIntoView({ block:"start" });
    }
    ask(list, order.map(v => NAMES[v]), "rw-verdicts", picked => {
      started = true;
      const chose = order[picked], good = chose === item.verdict;
      mark(list, order.indexOf(item.verdict), picked);
      lines.classList.add("rw-lit"); fit();
      const cond = item.verdict === "if", options = cond ? item.conditions : item.rules, right = options.indexOf(cond ? item.condition : item.rule);
      head.innerHTML = cond ? "What has to be true?" : item.verdict === "not" ? "Which rule does it break?" : "Which rule allows it?";
      tell.textContent = (good ? "Yes. " : "") + (cond ? "This line is legal only with a condition." : item.verdict === "not" ? "This line is not legal." : "This line is legal.");
      more_.setAttribute("role", "group"); more_.setAttribute("aria-label", head.textContent);
      list.after(head.parentNode); head.focus({ preventScroll:true });
      ask(more_, options, "", named => {
        mark(more_, right, named); why(item, said, numbered);
        onAnswer({ id:item.id, kind:item.kind, verdict:item.verdict, ok:good && named === right, at:Date.now(), chose, named:named === right });
      });
      // Bring the second question into view without a jump when there is no need for one.
      more_.scrollIntoView({ block:"nearest", behavior:matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
    });
  }

  function why(item, said, numbered) {
    const last = at + 1 >= items.length;
    const next = el("button", "rw-next", last ? moreText : "Next"); next.type = "button";
    next.onclick = async () => {
      if (!last) { at++; return show(); }
      next.disabled = true; let fresh;
      try { fresh = await more(); } catch {}
      if (Array.isArray(fresh) && fresh.length) { items = fresh; at = 0; show(); } else next.disabled = false;
    };
    said.append(el("h3", "", "Why"), rich("p", "", item.why));
    if (item.verdict === "if") said.append(rich("p", "", "<b>The rule:</b> " + item.rule));
    if (item.test) said.append(rich("p", "", `<b>${item.verdict === "if" ? "Where it goes wrong:" : "Check with a number:"}</b> ${item.test.text}`));
    if (item.fixed) said.append(el("div", "rw-fixed rw-lit", el("small", "rw-note", "The correct second line"), line(item, "fixed", "before")));
    if (box.querySelector(".rw-lit [data-box]")) said.append(el("p", "rw-note", (numbered ? "The same number and color mark the same piece in both lines." : "The color marks the same piece in both lines.") + (box.querySelector(".rw-lit [data-alone]") ? " A dashed piece is only in one of them." : "")));
    if (!last || more) said.append(next); else said.append(el("p", "rw-note", "That was the last one."));
    said.hidden = false; fit();
    if (next.isConnected) next.focus({ preventScroll:true });
    said.scrollIntoView({ block:"nearest", behavior:matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
  }

  // 1 to 4 choose. On a page with more than one of these, only the one that has the focus listens.
  const keys = e => {
    if (!box.isConnected) return document.removeEventListener("keydown", keys);
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat || !choices.length) return;
    const here = box.contains(e.target), alone = e.target === document.body && document.querySelectorAll(".rw").length === 1;
    const b = (here || alone) && choices[Number(e.key) - 1];
    if (b) { e.preventDefault(); b.click(); }
  };
  document.addEventListener("keydown", keys);
  if (items.length) show();
}
