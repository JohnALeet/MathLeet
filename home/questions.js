// Questions for Great Minds. Each is made with fresh numbers, has one right answer out of four, and says why.
// makeQuestion(field, level) gives { ask, choices, right, why }, with `right` counted from 0. Level is 1 (quick) to 3 (hard).
"use strict";
const makeQuestion = (() => {
  const int = (a, b) => a + Math.floor(Math.random() * (b - a + 1)), pick = list => list[int(0, list.length - 1)], sup = n => String(n).replace(/./g, c => "⁰¹²³⁴⁵⁶⁷⁸⁹"[c] ?? "⁻");
  const neg = n => String(n).replace("-", "−"), plus = n => n < 0 ? ` − ${-n}` : ` + ${n}`, gcd = (a, b) => b ? gcd(b, a % b) : a, shuffle = list => list.map(x => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
  const frac = (a, b) => { const g = gcd(a, b); return b === g ? String(a / g) : `${a / g}/${b / g}`; }, x = n => n === 1 ? "x" : `x${sup(n)}`, times = (k, what) => (k === 1 ? "" : k) + what;
  // Wrong answers that repeat, or that match the right one, are dropped. Numbers are topped up with near misses.
  const ask = (text, right, wrong, why) => ({ text, right: neg(right), wrong: wrong.map(neg), why });
  const BANK = {
    algebra: [
      [1, () => { const a = int(2, 9), r = int(-6, 9), b = int(1, 12); return ask(`Solve ${a}x + ${b} = ${neg(a * r + b)}.`, `x = ${r}`, [`x = ${r + 1}`, `x = ${-r}`, `x = ${r - 2}`, `x = ${r + 3}`], `Subtract ${b}, then divide by ${a}.`); }],
      [1, () => { const a = int(3, 9); return ask(`Expand (x + ${a})².`, `x² + ${2 * a}x + ${a * a}`, [`x² + ${a * a}`, `x² + ${a}x + ${a * a}`, `x² + ${2 * a}x + ${2 * a}`], `The middle term is x·${a} twice. It is the one people forget.`); }],
      [2, () => { const p = int(1, 6), q = int(p + 1, 9); return ask(`Factor x² − ${p + q}x + ${p * q}.`, `(x − ${p})(x − ${q})`, [`(x + ${p})(x + ${q})`, `(x − ${p})(x + ${q})`, `(x + ${p})(x − ${q})`], `You need two numbers that multiply to ${p * q} and add to −${p + q}.`); }],
      [2, () => { const b = pick([2, 3, 5]), k = int(2, 4); return ask(`What is log base ${b} of ${b ** k}?`, k, [k + 1, k - 1, b * k + 1, b ** k / b + 2], `${b}${sup(k)} = ${b ** k}, and a log asks for the exponent.`); }],
      [2, () => { const a = int(3, 7), b = int(2, 5); return ask(`Simplify x${sup(a)} · x${sup(b)}.`, `x${sup(a + b)}`, [`x${sup(a * b)}`, `2x${sup(a + b)}`, `x${sup(a + b + 1)}`, `x${sup(a + b - 1)}`], `Multiplying adds the exponents: ${a} + ${b} = ${a + b}.`); }],
      [3, () => { const p = int(1, 6), q = int(p + 1, 9), a = int(2, 5); return ask(`The solutions of ${a}x² − ${a * (p + q)}x + ${a * p * q} = 0 add up to what?`, p + q, [a * (p + q), -(p + q), p * q + a * 20], `Divide by ${a}: x² − ${p + q}x + ${p * q}. The solutions are ${p} and ${q}.`); }],
      [3, () => { const u = int(1, 7), v = int(1, 7); return ask(`x + y = ${u + v} and x − y = ${neg(u - v)}. What is x · y?`, u * v, [u * v + u, u * v - 1, u * v + v + u, (u + v) * 2 + 50], `Add the equations to get 2x = ${2 * u}. So x = ${u} and y = ${v}.`); }],
    ],
    calculus: [
      [1, () => { const a = int(2, 9), n = int(2, 6); return ask(`What is the derivative of ${a}x${sup(n)}?`, `${a * n}${x(n - 1)}`, [`${a * n}x${sup(n)}`, `${a}${x(n - 1)}`, `${a + n}${x(n - 1)}`, `${a * n}${x(n - 1)} + ${a}`], `Bring the ${n} down and lower the power by one.`); }],
      [1, () => { const a = int(2, 6), c = int(3, 12); return ask(`What is the derivative of ${a}x² + ${c}?`, `${2 * a}x`, [`${2 * a}x + ${c}`, `${a}x`, `${2 * a}x²`], `A constant lifts the curve without changing its slope, so the ${c} goes away.`); }],
      [2, () => { const k = int(2, 9); return ask(`What is the derivative of sin(${k}x)?`, `${k} cos(${k}x)`, [`cos(${k}x)`, `−${k} cos(${k}x)`, `${k} cos(x)`], `Chain rule: the derivative of the outside, times ${k} from the inside.`); }],
      [2, () => { const k = int(1, 5), b = int(2, 5); return ask(`What is the integral of ${2 * k}x from 0 to ${b}?`, k * b * b, [2 * k * b, 2 * k * b * b, k * b + 100], `An antiderivative is ${times(k, "x²")}. At ${b} it is ${k * b * b}, and at 0 it is 0.`); }],
      [3, () => { const a = int(1, 9), b = pick([2, 3, 4, 5, 7].filter(n => n !== a)); return ask(`As x → ∞, where does (${times(a, "x²")} + x) / (${b}x² + 1) go?`, frac(a, b), ["0", "∞", frac(b, a), frac(a + b, b)], `Divide the top and bottom by x². Everything but ${a} and ${b} fades away.`); }],
      [3, () => { const r = int(2, 6); return ask(`What does 1 + 1/${r} + 1/${r * r} + 1/${r ** 3} + … add up to?`, frac(r, r - 1), [frac(r + 1, r), "∞", frac(r + 2, r - 1), frac(2 * r + 1, r)], `A geometric series adds up to 1/(1 − ratio), here 1/(1 − 1/${r}).`); }],
      [3, () => { const c = int(1, 6), k = int(2, 9); return ask(`For the sum of (x − ${c})ⁿ / ${k}ⁿ, what is the radius of convergence?`, k, [`1/${k}`, "∞", 0, k + c], `The ratio is |x − ${c}|/${k}, and it is below 1 when |x − ${c}| < ${k}.`); }],
    ],
    geometry: [
      [1, () => { const [a, b, c] = pick([[3, 4, 5], [6, 8, 10], [5, 12, 13], [8, 15, 17], [9, 12, 15]]); return ask(`A right triangle has legs ${a} and ${b}. How long is the hypotenuse?`, c, [a + b, c + 1, c - 1], `${a}² + ${b}² = ${c * c} = ${c}².`); }],
      [1, () => { const a = int(35, 80), b = int(35, 80); return ask(`Two angles of a flat triangle are ${a}° and ${b}°. What is the third?`, `${180 - a - b}°`, [`${190 - a - b}°`, `${360 - a - b}°`, `${170 - a - b}°`], `The three add up to 180°.`); }],
      [2, () => { const r = int(3, 9); return ask(`What is the area of a circle with radius ${r}?`, `${r * r}π`, [`${2 * r}π`, `${4 * r * r}π`, `${r * r * 2}π`], `Area is πr². The 2πr formula gives the distance around.`); }],
      [2, () => { const m = pick([-3, -2, 2, 3, 4]), a = int(0, 4), d = int(2, 4), y = int(0, 5); return ask(`What is the slope of the line through (${a}, ${y}) and (${a + d}, ${neg(y + m * d)})?`, m, [-m, m + 1, m * d, `1/${Math.abs(m) + 3}`], `Up ${neg(m * d)} over ${d}.`); }],
      [3, () => { const k = int(2, 5); return ask(`Make a solid ${k} times as long, wide and tall. How many times the volume does it have?`, k ** 3, [k * k, 3 * k + 1, k ** 4, 6 * k * k], `Each of the three directions gives a factor of ${k}: ${k}³ = ${k ** 3}.`); }],
      [3, () => { const [a, v, w] = pick([["30°", "1/2", ["√3/2", "√2/2", "√3"]], ["45°", "√2/2", ["1/2", "√3/2", "1"]], ["60°", "√3/2", ["1/2", "√2/2", "√3"]], ["150°", "1/2", ["−1/2", "√3/2", "−√3/2"]]]); return ask(`What is sin ${a}?`, v, w, `It is the height of the point at ${a} on a circle of radius 1.`); }],
    ],
    logic: [
      [1, () => ask("When is “p → q” false?", "p true, q false", ["p false, q true", "both false", "both true"], "An if–then is broken only when the first part happens and the second doesn’t.")],
      [1, () => { const [s, r, w] = pick([["p ∧ q", "both are true", ["at least one is true", "exactly one is true", "neither is true"]], ["p ∨ q", "at least one is true", ["both are true", "exactly one is true", "neither is true"]], ["¬p ∧ ¬q", "neither is true", ["both are true", "exactly one is true", "at least one is false"]]]); return ask(`Complete the rule: ${s} is true exactly when …`, r, w, "∧ needs both sides. ∨ needs one side or more. ¬ turns a side around."); }],
      [2, () => { const [s, r, w] = pick([["p → q", "p ∧ ¬q", ["¬p → ¬q", "p → ¬q", "¬p ∧ q"]], ["p ∧ q", "¬p ∨ ¬q", ["¬p ∧ ¬q", "p ∨ q", "¬p ∧ q"]], ["p ∨ q", "¬p ∧ ¬q", ["¬p ∨ ¬q", "p ∧ q", "p ∧ ¬q"]]]); return ask(`Which one is the same as ¬(${s})?`, r, w, `It has to be true exactly when ${s} is false.`); }],
      [2, () => ask("Which one always agrees with “p → q”?", "¬q → ¬p", ["q → p", "¬p → ¬q", "p ∧ q"], "That is the contrapositive. The converse, q → p, is a different claim.")],
      [2, () => { const n = int(2, 6); return ask(`How many rows does a truth table with ${n} letters have?`, 2 ** n, [2 * n + 1, n * n + 1, 2 ** (n + 1)], `Each letter doubles the rows: 2${sup(n)}.`); }],
      [3, () => { const [s, r, w] = pick([["Every x has a y with x < y", "Some x has no y with x < y", ["Every x has no y with x < y", "Some x has a y with x < y", "No x has a y with x < y"]], ["Some prime is even", "Every prime is odd", ["Some prime is odd", "Every prime is even", "No prime is odd"]]]); return ask(`What is the exact opposite of “${s}”?`, r, w, "“Every” turns into “some”, “some” into “every”, and the claim inside flips."); }],
      [3, () => ask("Which one is true in every row?", "(p ∧ q) → p", ["(p ∨ q) → p", "p → (p ∧ q)", "(p → q) → q"], "If both are true, then p is. Each of the others fails in some row.")],
      [3, () => { const n = int(3, 5); return ask(`How many subsets does a set of ${n} things have?`, 2 ** n, [n * n + 1, 2 ** n - 1, 2 * n], "Each thing is in or out. The empty set counts too."); }],
    ],
    numbers: [
      [1, () => { const m = int(4, 11), q = int(4, 12), r = int(1, m - 1); return ask(`What is the remainder when ${m * q + r} is divided by ${m}?`, r, [r + 1, (r + 2) % m, q + m], `${m} × ${q} = ${m * q}, and ${r} is left.`); }],
      [1, () => { const g = int(2, 9), [a, b] = pick([[2, 3], [3, 4], [3, 5], [4, 5], [5, 6]]); return ask(`What is the greatest common divisor of ${a * g} and ${b * g}?`, g, [g * a, g + 1, 1, g * b], `${a * g} = ${g} × ${a} and ${b * g} = ${g} × ${b}, and ${a} and ${b} share nothing more.`); }],
      [2, () => { const p = pick([53, 59, 61, 67, 71, 73, 79, 83, 89, 97]), w = shuffle([51, 57, 87, 91, 77, 93, 69]).slice(0, 3); return ask("Which one is prime?", p, w, `The others split up: ${w.map(n => { const d = [3, 7].find(d => n % d === 0); return `${n} = ${d} × ${n / d}`; }).join(", ")}.`); }],
      [2, () => { const a = int(2, 5), m = pick([7, 11, 13]), k = int(3, 5), r = a ** k % m; return ask(`What is ${a}${sup(k)} mod ${m}?`, r, [(r + 1) % m, (r + 3) % m, a * k + m], `${a}${sup(k)} = ${a ** k} = ${Math.floor(a ** k / m)} × ${m} + ${r}.`); }],
      [3, () => { const m = pick([7, 11, 13]), a = int(2, m - 2), i = Array.from({ length: m }, (_, n) => n).find(n => a * n % m === 1); return ask(`Which number times ${a} leaves 1 when divided by ${m}?`, i, [(i + 1) % m, (i + 2) % m, (i + 4) % m], `${a} × ${i} = ${a * i} = ${(a * i - 1) / m} × ${m} + 1.`); }],
      [3, () => { const [p, q] = pick([[2, 3], [2, 5], [3, 5], [2, 7]]), a = int(2, 3), b = int(1, 2); return ask(`How many divisors does ${p ** a * q ** b} have?`, (a + 1) * (b + 1), [a * b, a + b, (a + 1) * (b + 1) + 2], `${p ** a * q ** b} = ${p}${sup(a)} × ${q}${b > 1 ? sup(b) : ""}. Choose a power of each: ${a + 1} × ${b + 1}.`); }],
      [3, () => { const n = pick([20, 30, 40, 50, 60]); return ask(`What is 1 + 2 + 3 + … + ${n}?`, n * (n + 1) / 2, [n * n / 2, n * (n - 1) / 2, n * (n + 1)], `Pair the ends: ${n / 2} pairs of ${n + 1}.`); }],
    ],
    physics: [
      [1, () => { const v = int(3, 9) * 10, t = int(2, 5); return ask(`A train goes ${v} km/h for ${t} hours. How far does it get?`, `${v * t} km`, [`${v + t} km`, `${v * t / 2} km`, `${v * (t + 1)} km`], "Distance is speed times time."); }],
      [1, () => { const m = int(2, 9), a = int(2, 6); return ask(`What force gives ${m} kg an acceleration of ${a} m/s²?`, `${m * a} N`, [`${m + a + 30} N`, `${m * a * 2} N`, `${m * a + m} N`], "F = ma."); }],
      [2, () => { const k = int(2, 6); return ask(`Move ${k} times as far from a lamp. How bright does it look?`, `1/${k * k} as bright`, [`1/${k} as bright`, `1/${k * k * k} as bright`, `1/${k * k + 1} as bright`], `The light spreads over ${k}² = ${k * k} times the area.`); }],
      [2, () => { const n = int(2, 5), h = pick([5, 8, 10, 12]); return ask(`Half of a sample decays every ${h} years. How much is left after ${n * h} years?`, `1/${2 ** n}`, [`1/${n + 1 + (n === 3 ? 3 : 0)}`, `1/${2 ** (n + 1)}`, "nothing"], `That is ${n} halvings.`); }],
      [2, () => { const t = int(2, 6); return ask(`A stone falls 5t² meters in t seconds. How fast is it going at t = ${t}?`, `${10 * t} m/s`, [`${5 * t * t + 1} m/s`, `${5 * t} m/s`, `${10 * t + 10} m/s`], "Speed is the derivative of distance: 10t."); }],
      [3, () => { const k = int(2, 5); return ask(`Go ${k} times as fast. How many times the energy of motion do you have?`, k * k, [k, k ** 3, 2 * k + 1], `Energy is ½mv², so it grows by ${k}² = ${k * k}.`); }],
      [3, () => { const [a, t] = pick([[4, 8], [9, 27], [16, 64], [25, 125]]); return ask(`T² = a³, in years and Earth-distances. How long is a year at distance ${a}?`, `${t} years`, [`${a} years`, `${a * a} years`, `${t * 2} years`], `${a}³ = ${a ** 3} = ${t}².`); }],
    ],
    chemistry: [
      [1, () => { const k = int(2, 9); return ask(`How many hydrogen atoms are in ${k} molecules of water, H₂O?`, 2 * k, [k, 3 * k, 2 * k + 2], `Each molecule has 2, so ${k} × 2.`); }],
      [1, () => { const [n, p, m] = pick([["Carbon", 6, 14], ["Sodium", 11, 23], ["Iron", 26, 56], ["Gold", 79, 197], ["Oxygen", 8, 18]]); return ask(`${n} has ${p} protons. An atom of it has mass number ${m}. How many neutrons does it have?`, m - p, [m, p, m + p], `The mass number counts both: ${m} − ${p}.`); }],
      [2, () => { const [n, w, how, bad] = pick([["water, H₂O", 18, "2 × 1 + 16", [17, 33, 20]], ["carbon dioxide, CO₂", 44, "12 + 2 × 16", [28, 40, 56]], ["methane, CH₄", 16, "12 + 4 × 1", [13, 52, 20]], ["ammonia, NH₃", 17, "14 + 3 × 1", [15, 43, 20]]]); return ask(`With H = 1, C = 12, N = 14 and O = 16, what does a mole of ${n} weigh in grams?`, w, bad, `${how} = ${w}.`); }],
      [2, () => { const n = int(2, 6); return ask(`An acid has a hydrogen ion concentration of 10⁻${sup(n)}. What is its pH?`, n, [-n, 14 - n, 10 * n], "pH is −log₁₀ of the concentration, so it is the exponent without its minus sign."); }],
      [2, () => { const k = int(2, 5); return ask(`At a steady temperature, squeeze a gas to 1/${k} of its volume. What happens to its pressure?`, `${k} times as high`, [`1/${k} as high`, `${k * k} times as high`, "it stays the same"], "Pressure × volume stays the same."); }],
      [3, () => { const k = int(2, 9); return ask(`N₂ + 3H₂ → 2NH₃. How many moles of H₂ make ${2 * k} moles of NH₃?`, 3 * k, [2 * k, k, 6 * k], `Every 2 of NH₃ need 3 of H₂: ${2 * k} ÷ 2 × 3.`); }],
      [3, () => { const a = int(2, 4), d = int(2, 3); return ask(`One drink has pH ${a} and another has pH ${a + d}. How many times more acidic is the first?`, 10 ** d, [d, 10 * d + 1, 10 ** (d + 1)], `Each step of pH is a factor of 10: 10${sup(d)}.`); }],
      [3, () => { const v = pick([50, 100, 200]), k = int(2, 5), c = int(1, 3); return ask(`Dilute ${v} mL of a ${k * c} mol/L solution to ${v * k} mL. What is the new concentration?`, `${c} mol/L`, [`${k * c * k} mol/L`, `${c + 4} mol/L`, `${k * c + 20} mol/L`], `The same amount in ${k} times the volume: ${k * c} ÷ ${k}.`); }],
    ],
  };
  return (field, level) => {
    const open = BANK[field].filter(([l]) => l === Math.max(1, Math.min(3, level))), draw = () => { q = pick(open)[1](); wrong = [...new Set(q.wrong)].filter(w => w !== q.right); }; let q, wrong; draw();
    while (wrong.length < 3 && !Number.isFinite(+q.right.replace("−", "-"))) draw();   // two wrong answers came out the same: take other numbers
    for (let n = 1; wrong.length < 3 && Number.isFinite(+q.right.replace("−", "-")); n++) { const near = neg(+q.right.replace("−", "-") + n); if (!wrong.includes(near)) wrong.push(near); }
    const choices = shuffle([q.right, ...wrong.slice(0, 3)]); return { ask: q.text, choices, right: choices.indexOf(q.right), why: q.why };
  };
})();
if (typeof module !== "undefined") module.exports = { makeQuestion };
