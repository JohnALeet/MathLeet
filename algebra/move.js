// Rearranging an equation by hand (REQ-411). Every move does the same thing to both sides, and says what it did and when it is legal.
// A side is a list of terms. A term is {n, d, v}: a fraction n/d times letters to whole powers, {n:-3, d:2, v:{x:1, y:-1}} for −3x/(2y).
// Terms are never combined silently: putting like terms together is a move of its own.
"use strict";
const Move = (() => {
  const LIMIT = 1e9, gcd = (a, b) => { a = Math.abs(a); b = Math.abs(b); while (b) [a, b] = [b, a % b]; return a || 1; };
  const no = why => { throw new Error(why); };
  function term(n, d = 1, v = {}) {
    if (!d) no("Dividing by 0 has no answer."); if (d < 0) { n = -n; d = -d; } const g = gcd(n, d); n /= g; d /= g; if (Math.abs(n) > LIMIT || d > LIMIT) no("These numbers get too large for this page.");
    const w = {}; if (n) for (const k of Object.keys(v)) if (v[k]) w[k] = v[k]; return { n: n || 0, d, v: w };
  }
  const zero = t => t.n === 0, neg = t => term(-t.n, t.d, t.v), key = t => Object.keys(t.v).sort().map(k => k + t.v[k]).join(), alike = (a, b) => key(a) === key(b), plus = (a, b) => term(a.n * b.d + b.n * a.d, a.d * b.d, a.v);
  const times = (a, b) => { const v = { ...a.v }; for (const k in b.v) v[k] = (v[k] || 0) + b.v[k]; return term(a.n * b.n, a.d * b.d, v); };
  const over = (a, b) => { if (zero(b)) no("Dividing by 0 has no answer."); const v = {}; for (const k in b.v) v[k] = -b.v[k]; return times(a, term(b.d, b.n, v)); };
  const tidy = side => { const s = side.filter(t => !zero(t)); return s.length ? s : [term(0)]; };

  // ---------- reading ----------
  function read(text) {
    const src = text.replace(/[−–]/g, "-").replace(/[·×⋅]/g, "*").replace(/÷/g, "/").replace(/[²³]/g, c => c === "²" ? "^2" : "^3").replace(/\s+/g, ""); const sides = src.split("=");
    if (sides.length !== 2 || !sides[0] || !sides[1]) no("Write one equation with one equals sign, like 2x + 3 = 11.");
    const needs = new Set(), part = (a, b) => { for (const k in b.v) needs.add(k); return over(a, b); };   // x/x is 1, but only where x isn’t 0
    let opened = false; const eq = sides.map(s => { let at = 0; const peek = () => s[at];
      const add = (a, b) => [...a, ...b], mul = (a, b) => { if (a.length > 1 || b.length > 1) opened = true; if (a.length * b.length > 24) no("That’s too long for this page."); return a.flatMap(x => b.map(y => times(x, y))); };
      function sum() { let out = [], sign = 1; if (peek() === "-" || peek() === "+") sign = s[at++] === "-" ? -1 : 1; for (;;) { out = add(out, product().map(t => sign < 0 ? neg(t) : t)); if (peek() !== "+" && peek() !== "-") return out; sign = s[at++] === "-" ? -1 : 1; } }
      function product() { let out = power(); for (;;) { const c = peek(); if (c === "*") { at++; out = mul(out, power()); } else if (c === "/") { at++; const by = power(); if (by.length > 1) no("I can only divide by a single number or letter, not by a sum."); if (out.length > 1) opened = true; out = out.map(t => part(t, by[0])); } else if (c && /[\w(.]/.test(c)) out = mul(out, power()); else return out; } }
      function power() { let base = atom(); while (peek() === "^") { at++; const m = s.slice(at).match(/^\(?(-?\d+)\)?/); if (!m) no("A power has to be a whole number here."); at += m[0].length; const p = +m[1]; if (Math.abs(p) > 9) no("That power is too large for this page."); if (base.length > 1 && p <= 0) no(p ? "I can only divide by a single number or letter, not by a sum." : "A sum to the power 0 is 1 only where the sum isn’t 0. This page can’t keep track of that."); if (!p) { if (zero(base[0])) no("0 to the power 0 has no value."); part(base[0], base[0]); } let out = [term(1)]; for (let i = 0; i < Math.abs(p); i++) out = p > 0 ? mul(out, base) : out.map(t => part(t, base[0])); base = out; } return base; }
      function atom() { const c = peek(); if (c === "-") { at++; return power().map(neg); } if (c === "(") { at++; const inside = sum(); if (s[at++] !== ")") no("A parenthesis is never closed."); return inside; }
        const num = s.slice(at).match(/^\d+(\.\d+)?|^\.\d+/); if (num) { at += num[0].length; const places = (num[0].split(".")[1] || "").length; return [term(Math.round(+num[0] * 10 ** places), 10 ** places)]; }
        if (/^(sin|cos|tan|log|ln|sqrt)/.test(s.slice(at))) no("This page moves numbers, letters and powers. It can’t take sin, log or roots yet."); if (c && /[A-Za-z]/.test(c)) { at++; return [term(1, 1, { [c]: 1 })]; } no(c ? `I can’t read “${c}” here.` : "The equation stops too early."); }
      const out = sum(); if (at < s.length) no(`I can’t read “${s[at]}” here.`); if (out.length > 12) no("That’s too long for this page."); return tidy(out); });
    return { sides: eq, opened, needs: [...needs] };
  }

  // ---------- writing ----------
  const pow = (k, p) => p === 1 ? `<mi>${k}</mi>` : `<msup><mi>${k}</mi><mn>${p}</mn></msup>`;
  function inside(t, signed = false) {   // the term as MathML, without a minus sign unless signed
    const top = Object.keys(t.v).filter(k => t.v[k] > 0), low = Object.keys(t.v).filter(k => t.v[k] < 0), n = Math.abs(t.n), minus = signed && t.n < 0 ? "<mo>−</mo>" : "";
    const up = (n !== 1 || !top.length ? `<mn>${n}</mn>` : "") + top.map(k => pow(k, t.v[k])).join(""), down = (t.d !== 1 ? `<mn>${t.d}</mn>` : "") + low.map(k => pow(k, -t.v[k])).join("");
    return minus + (down ? `<mfrac><mrow>${up}</mrow><mrow>${down}</mrow></mfrac>` : `<mrow>${up}</mrow>`);
  }
  const math = t => `<math>${inside(t, true)}</math>`;
  const letters = (t, up) => Object.keys(t.v).filter(k => up ? t.v[k] > 0 : t.v[k] < 0).map(k => k + (Math.abs(t.v[k]) > 1 ? "^" + Math.abs(t.v[k]) : "")).join("");
  function words(t) { const up = letters(t, true), low = (t.d > 1 ? t.d : "") + letters(t, false); return (t.n < 0 ? "−" : "") + (Math.abs(t.n) !== 1 || !up ? Math.abs(t.n) : "") + up + (low ? "/" + (/^(\d+|\w)$/.test(low) ? low : `(${low})`) : ""); }
  const text = sides => sides.map(s => s.map((t, i) => i ? (t.n < 0 ? " − " + words(neg(t)) : " + " + words(t)) : words(t)).join("")).join(" = ");

  // ---------- moves: each gives {sides, how, why, needs, was:[[side, term]], now:[[side, term]]} ----------
  const copy = sides => sides.map(s => [...s]);
  function across(sides, s, i) {   // take a term away from both sides
    const t = sides[s][i], out = copy(sides); if (zero(t)) no("There is nothing to move."); out[s].splice(i, 1); out[s] = tidy(out[s]); out[1 - s] = [...out[1 - s].filter(x => !zero(x)), neg(t)]; const add = t.n < 0, a = add ? neg(t) : t;
    return { sides: out, how: `${add ? "Add" : "Subtract"} ${math(a)} ${add ? "to" : "from"} both sides`, why: `It cancels where it was and shows up on the other side with the opposite sign. ${add ? "Adding" : "Taking away"} the same amount on both sides keeps them equal.`, needs: [], was: [[s, i]], now: [[1 - s, out[1 - s].length - 1]], piece: t };
  }
  function combine(sides, s, i, j) {
    const a = sides[s][i], b = sides[s][j]; if (i === j || !a || !b || !alike(a, b)) no("Only like terms go together: the same letters with the same powers."); const [lo, hi] = i < j ? [i, j] : [j, i], out = copy(sides), sum = plus(a, b); out[s][lo] = sum; out[s].splice(hi, 1); out[s] = tidy(out[s]);
    return { sides: out, how: `Put ${math(sides[s][lo])} and ${math(sides[s][hi])} together`, why: zero(sum) ? "They are opposites, so they cancel to 0." : Object.keys(a.v).length ? "They count the same thing, so you add how many there are. The value of this side doesn’t change." : "They are both plain numbers, so you add them. The value of this side doesn’t change.", needs: [], was: [[s, lo], [s, hi]], now: zero(sum) ? [] : [[s, lo]] };
  }
  // What a lone term is multiplied by or divided by. Each of these can be undone on both sides.
  function factors(side) {
    if (side.length !== 1 || zero(side[0])) return []; const t = side[0], out = [], more = Object.keys(t.v).length > 0;
    if (more && t.n !== 1) out.push({ by: term(t.n), divide: true }); if (t.d !== 1) out.push({ by: term(t.d), divide: false });
    for (const k in t.v) if (t.v[k] < 0) out.push({ by: term(1, 1, { [k]: -t.v[k] }), divide: false }); else if (Object.keys(t.v).length > 1 || t.v[k] > 1) out.push({ by: term(1, 1, { [k]: Object.keys(t.v).length > 1 ? t.v[k] : t.v[k] - 1 }), divide: true });
    return out;
  }
  function both(sides, op, by, typed = []) {   // typed: what may not be 0 in what they typed, also where it cancelled
    const m = onBoth(sides, op, by); return { ...m, needs: [...new Set([...m.needs, ...typed])] };
  }
  function onBoth(sides, op, by) {
    if (zero(by)) no(op === "÷" ? "Dividing by 0 has no answer." : op === "×" ? "Multiplying both sides by 0 gives 0 = 0, and that forgets everything the equation said." : "Adding 0 changes nothing.");
    const all = sides.flatMap((s, a) => s.map((_, b) => [a, b])), names = Object.keys(by.v), scale = f => sides.map(s => tidy(s.map(f)));
    if (op === "+" || op === "−") { const t = op === "+" ? by : neg(by), out = sides.map(s => [...s.filter(x => !zero(x)), t]), low = names.filter(k => by.v[k] < 0); return { sides: out, how: `${op === "+" ? "Add" : "Subtract"} ${math(by)} ${op === "+" ? "to" : "from"} both sides`, why: "The same amount on both sides keeps them equal." + (low.length ? ` But ${words(by)} only has a value if ${low.join(" and ")} isn’t 0. If it can be 0, check that case by itself, or you may lose an answer.` : ""), needs: low, was: [], now: out.map((s, a) => [a, s.length - 1]) }; }
    if (op === "×") return { sides: scale(t => times(t, by)), how: `Multiply both sides by ${math(by)}`, why: names.length ? `Every term is multiplied. It is only reversible if ${names.join(" and ")} isn’t 0: otherwise both sides turn into 0.` : "Every term on both sides is multiplied, so they stay equal.", needs: names, was: all, now: all };
    return { sides: scale(t => over(t, by)), how: `Divide both sides by ${math(by)}`, why: names.length ? `Only legal if ${names.join(" and ")} isn’t 0. If it can be 0, check that case by itself, or you may lose an answer.` : `Every term is divided. That is legal because ${words(by)} isn’t 0.`, needs: names, was: all, now: all };
  }
  const undo = (sides, f) => both(sides, f.divide ? "÷" : "×", f.by);
  const turn = sides => ({ sides: [sides[1], sides[0]].map(s => [...s]), how: "Swap the two sides", why: "If a equals b, then b equals a.", needs: [], was: [], now: [] });
  // Which letter stands alone, if one does.
  function alone(sides) { for (const s of [0, 1]) { const t = sides[s][0], k = Object.keys(t.v); if (sides[s].length === 1 && t.n === 1 && t.d === 1 && k.length === 1 && t.v[k[0]] === 1 && !sides[1 - s].some(x => k[0] in x.v)) return k[0]; } return null; }
  const worth = (side, at) => side.reduce((sum, t) => sum + t.n / t.d * Object.keys(t.v).reduce((p, k) => p * at[k] ** t.v[k], 1), 0);
  return { read, term, neg, alike, zero, across, combine, factors, both, undo, turn, alone, inside, math, words, text, worth };
})();
if (typeof module !== "undefined") module.exports = Move;
