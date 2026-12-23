// Great Minds, the rules: starters, gear, wandering slips and the fights that run by themselves. The page draws them.
// To add a kind of gear, copy a row. "does" must say exactly what the numbers do. A story that may not be true says so.
"use strict";
const STARTERS = ["Ahmes", "Baudhayana", "Thales of Miletus", "Pythagoras", "Apastamba", "Zeno of Elea", "Hippocrates of Chios", "Archytas", "Eudoxus of Cnidus", "Euclid", "Archimedes", "René Descartes"];

// Better ones are rarer: "odds" is how often each comes up before luck, and "times" is how much stronger it is.
const QUALITY = [{ name: "Common", color: "#c3c6d6", times: 1, odds: 60, extra: 0 }, { name: "Fine", color: "#7fd6a4", times: 1.35, odds: 27, extra: 1 }, { name: "Rare", color: "#7db4ff", times: 1.8, odds: 9.5, extra: 1 },
  { name: "Epic", color: "#c9a0ff", times: 2.4, odds: 3, extra: 2 }, { name: "Legendary", color: "#ffb75e", times: 3.2, odds: .5, extra: 3 }];
const STATS = { power: "Power", energy: "Energy", guard: "Guard", block: "Block %", swift: "Swift %", shot: "Opening shot", luck: "Luck" };
// Each place has one main stat, and how much of it a Common one of level 1 gives.
const SLOTS = { head: ["Helmet", "energy", 10], chest: ["Chest piece", "energy", 16], cloak: ["Cloak", "luck", 4], legs: ["Leggings", "guard", 5], feet: ["Footwear", "swift", 4], hands: ["Gauntlets", "power", 2], weapon: ["Main weapon", "power", 4], ranged: ["Ranged weapon", "shot", 8], shield: ["Shield", "block", 5] };
const EXTRA = { power: 1, energy: 5, guard: 2, luck: 2 };   // what the extra stats of better gear give
const KINDS = {
  // What a founder's weapon does in a duel. hit(c) is what it adds to an idea that lands. c: deep (a deep idea?), run (right answers in a row in this duel, this one included),
  // first (the first that lands in this duel?), foe (their energy now), mine (your energy, from 0 to 1), edge (1 yours, -1 theirs, 0 nobody's), base (the hit without it)
  pen: { name: "Reed pen", slot: "weapon", of: "Ahmes", does: "Quick ideas hit 4 harder.", hit: c => c.deep ? 0 : 4, story: "Ahmes copied the Rhind papyrus with a pen like this: more than 80 worked problems, and he signed it.", art: "M5 19L16 6L19 9L8 21ZM14 8L17 11M5 19L4 22L8 21" },
  cord: { name: "Measuring cord", slot: "weapon", of: "Baudhayana", does: "Deep ideas hit 5 harder.", hit: c => c.deep ? 5 : 0, story: "“Sulba” means cord. Stretched between pegs, it laid out the right angles of an altar.", art: "M4 20V9M20 20V9M4 11C9 17 15 5 20 11M2 20H6M18 20H22" },
  shadow: { name: "Shadow stick", slot: "weapon", of: "Thales of Miletus", does: "Hits 7 harder when they have the edge.", hit: c => c.edge < 0 ? 7 : 0, story: "The story goes that Thales found a pyramid’s height from its shadow, with similar triangles.", art: "M7 4V19M3 19H21M7 4L19 19" },
  monochord: { name: "Monochord", slot: "weapon", of: "Pythagoras", does: "Every second right answer in a row hits 9 harder.", hit: c => c.run % 2 ? 0 : 9, story: "Halve a string and the note rises an octave. Simple ratios sound good together.", art: "M3 17H21V20H3ZM4 13L20 9M8 17V12M16 17V10" },
  bricks: { name: "Altar bricks", slot: "weapon", of: "Apastamba", does: "Hits 5 harder while you have more than half your energy.", hit: c => c.mine > .5 ? 5 : 0, story: "Altars changed shape but had to keep their area, which led to a very good value for √2.", art: "M3 15H21V21H3ZM12 15V21M7 9H17V15M12 3V9M9 3H15V9H9Z" },
  arrow: { name: "Half-way arrow", slot: "weapon", of: "Zeno of Elea", does: "Also takes an eighth of the energy they have left.", hit: c => Math.ceil(c.foe / 8), story: "Before it arrives, an arrow must go half the way, then half of the rest, and so on without end. It still arrives.", art: "M3 21L20 4M13 4H20V11M7 17L4 16M7 17L8 20" },
  lune: { name: "Lune", slot: "weapon", of: "Hippocrates of Chios", does: "Hits 8 harder while you have less than half your energy.", hit: c => c.mine < .5 ? 8 : 0, story: "He showed that a moon shape between two arcs has exactly the area of a triangle.", art: "M15 3A9.5 9.5 0 1 0 15 21A12 12 0 0 1 15 3Z" },
  cube: { name: "Doubled cube", slot: "weapon", of: "Archytas", does: "Your first idea that lands in a duel hits twice as hard.", hit: c => c.first ? c.base : 0, story: "To double a cube he let three surfaces meet in space, and read the length off the point they share.", art: "M4 9L12 5L20 9V17L12 21L4 17ZM4 9L12 13L20 9M12 13V21" },
  slices: { name: "Method of exhaustion", slot: "weapon", of: "Eudoxus of Cnidus", does: "Hits 2 harder for each right answer in a row, up to 10.", hit: c => Math.min(10, 2 * c.run), story: "Fill a curved shape with straight pieces until what is left is smaller than any amount you name.", art: "M12 3A9 9 0 1 0 12 21A9 9 0 1 0 12 3ZM12 3L19.8 16.5H4.2ZM12 21L4.2 7.5H19.8Z" },
  compass: { name: "Compass and straightedge", slot: "weapon", of: "Euclid", does: "Quick ideas hit 2 harder, deep ideas 4 harder.", hit: c => c.deep ? 4 : 2, story: "With only these two, the Elements builds hundreds of results from five postulates.", art: "M12 3V6M12 6L6 20M12 6L18 20M8 15Q12 18 16 15M3 22H21" },
  lever: { name: "Lever", slot: "weapon", of: "Archimedes", does: "Deep ideas hit 8 harder, quick ideas 2 softer.", hit: c => c.deep ? 8 : -2, story: "“Give me a place to stand, and I will move the Earth,” he is said to have told a king.", art: "M3 19L21 8M12 14L8 21H16ZM3 14V19H7" },
  grid: { name: "Coordinate grid", slot: "weapon", of: "René Descartes", does: "Hits 2 harder, or 7 harder when you have the edge.", hit: c => c.edge > 0 ? 7 : 2, story: "Put numbers on two axes, and every curve becomes an equation you can solve.", art: "M4 3V20H21M9 3V20M15 3V20M4 9H21M4 14H21" },

  laurel: { name: "Laurel wreath", slot: "head", story: "Winners at the Pythian Games in Delphi wore laurel.", art: "M12 21C5 19 3 12 6 5M12 21C19 19 21 12 18 5M5 9L9 10M5 14L9 13M19 9L15 10M19 14L15 13" },
  lamp: { name: "Lamp helmet", slot: "head", does: "Right answers in the study hall give your starter 6 more energy.", hall: 6, story: "For everyone who has ever studied after dark.", art: "M4 16A8 8 0 0 1 20 16ZM2 16H22V19H2ZM12 8V4M9 5L12 2L15 5" },
  dome: { name: "Dome of the sphere", slot: "head", story: "A half sphere has exactly twice the area of the circle it stands on.", art: "M3 17A9 9 0 0 1 21 17ZM3 17Q12 21 21 17M12 8Q8 12 8 18M12 8Q16 12 16 18" },
  papyrus: { name: "Papyrus vest", slot: "chest", does: "Every answer back in a duel takes 3 less from you.", back: 3, story: "Work that is written down is hard to knock over.", art: "M6 4L9 3Q12 6 15 3L18 4L20 9L17 10V21H7V10L4 9ZM10 12H14M10 15H14" },
  bronze: { name: "Bronze breastplate", slot: "chest", story: "Copper and tin in about nine parts to one: a ratio you can wear.", art: "M6 4L9 3Q12 6 15 3L18 4L20 9L17 11V18L12 21L7 18V11L4 9ZM12 9V20M8 13H16" },
  proof: { name: "Tunic of proof", slot: "chest", does: "Your first wrong answer in each duel costs nothing.", second: true, story: "Every step has a reason, so there is nowhere to push.", art: "M6 4L9 3H15L18 4L21 9L17 11V21H7V11L3 9ZM10 14L12 16L15 12" },
  stars: { name: "Star chart cloak", slot: "cloak", does: "Invitations are 10% likelier to be accepted.", charm: 10, story: "Hipparchus listed the places of hundreds of stars, more than two thousand years ago.", art: "M8 3H16L21 21H3ZM12 3V21M8 13L9 15M16 9L15 12M7 18H9M15 17L17 18" },
  infinity: { name: "Endless cloak", slot: "cloak", story: "Its edge is a curve with no last wiggle, so nobody has measured the hem.", art: "M8 3H16L20 20Q18 22 16 20Q14 22 12 20Q10 22 8 20Q6 22 4 20ZM8 12Q10 9 12 12T16 12T12 12T8 12" },
  pi: { name: "Cloak of π", slot: "cloak", story: "The pattern never repeats. People have checked it to trillions of digits.", art: "M8 3H16L21 21H3ZM8 11H16M10 11V17M14 11V16Q14 17 16 17" },
  steps: { name: "Pyramid leggings", slot: "legs", story: "Each layer rests on a wider one. So does most of mathematics.", art: "M7 3H17V9L18 21H13L12 11L11 21H6L7 9ZM7 6H17" },
  tiles: { name: "Tiled leggings", slot: "legs", story: "Only three regular shapes tile a floor by themselves: triangles, squares and hexagons.", art: "M7 3H17L18 21H13L12 10L11 21H6ZM7 8H17M7 13H11M13 13H17M6 17H11M13 17H18" },
  sand: { name: "Sand walkers", slot: "legs", does: "Each right answer in a duel gives you back 3 energy.", mend: 3, story: "Greek geometers drew in sand. Archimedes was at it, the story says, when the soldiers came.", art: "M7 3H17L18 18H13L12 10L11 18H6ZM3 21Q8 19 12 21T21 21" },
  tortoise: { name: "Tortoise sandals", slot: "feet", story: "With a head start, Zeno argued, the tortoise can’t be caught. Achilles caught it anyway.", art: "M3 18H21M5 18Q6 12 12 12L17 15Q20 16 20 18M8 13L6 6M12 12L10 5" },
  winged: { name: "Winged sandals", slot: "feet", story: "Myth lent them to Hermes. Your speed is the slope of where you are over time.", art: "M3 19H20Q20 15 15 14L11 11L4 13ZM11 11Q14 5 21 5Q19 8 21 9Q18 12 15 14" },
  bridge: { name: "Seven bridges boots", slot: "feet", story: "Euler proved that nobody can cross all seven bridges of Königsberg exactly once.", art: "M6 3H12V13L20 16V20H6ZM6 8H12M6 20V17H20" },
  abacus: { name: "Abacus gauntlets", slot: "hands", does: "Once in each duel, take away two wrong answers.", narrow: true, story: "Counters on a board did the sums for merchants all round the ancient world.", art: "M6 21V12L4 7L7 6L9 11V3H12V10V2H15V10L16 4H18V14L16 21ZM7 17H16M10 15V19M13 15V19" },
  fingers: { name: "Ten-finger gloves", slot: "hands", story: "We count in tens because we have ten of them.", art: "M6 21V13L3 9L5 7L8 11V4H10V10L11 2H13V10L15 3H17V11L18 6H20V15L17 21Z" },
  potter: { name: "Potter’s gauntlets", slot: "hands", story: "A turning wheel makes every cut a circle.", art: "M7 21V13L4 9L6 7L9 11V4H16V14L15 21ZM9 7H16M7 17H15" },
  sling: { name: "Sling of parabolas", slot: "ranged", story: "Galileo showed that everything thrown follows this curve, if the air doesn’t get in the way.", art: "M3 20Q8 2 14 6T21 19M19 17A2 2 0 1 0 22 20A2 2 0 1 0 19 17" },
  bow: { name: "Chord bow", slot: "ranged", story: "“Sine” goes back to an Indian word for a bowstring: half of the chord of an arc.", art: "M6 3Q20 12 6 21ZM3 12H21M18 9L21 12L18 15" },
  catapult: { name: "Catapult", slot: "ranged", story: "To throw a stone twice as heavy, Greek engineers needed cube roots.", art: "M3 20H21M6 20L10 12L14 20M10 12L19 4M17 3L21 6M8 16H12" },
  mirror: { name: "Bronze mirror", slot: "shield", does: "When they answer back in a duel, 4 of it returns to them.", mirror: 4, story: "Legend says Archimedes set ships on fire with mirrors. It probably never happened.", art: "M12 2A9 9 0 1 0 12 20A9 9 0 1 0 12 2ZM12 6A5 5 0 1 0 12 16A5 5 0 1 0 12 6M12 20V23" },
  gears: { name: "Antikythera shield", slot: "shield", does: "One more invitation in each duel.", cards: 1, story: "Modelled on a Greek machine from a shipwreck, with bronze gears that predicted eclipses.", art: "M12 3A9 9 0 1 0 12 21A9 9 0 1 0 12 3ZM12 8A4 4 0 1 0 12 16A4 4 0 1 0 12 8M12 1V3M12 21V23M1 12H3M21 12H23M5 5L6 6M18 18L19 19M19 5L18 6M6 18L5 19" },
  triangle: { name: "Triangle shield", slot: "shield", story: "The only polygon that can’t be pushed out of shape. Look for it in bridges.", art: "M12 21L3 4H21ZM12 15L8 8H16Z" },
};

// The wandering ones are the slips everybody makes. "beat" is how to keep each from coming back.
const SLIPS = [
  { name: "Stray Minus", sign: "−", beat: "Put brackets round what you subtract, and hand the minus to every piece inside." }, { name: "Lost Constant", sign: "+C", beat: "An integral without ends needs its + C." }, { name: "Loose Bracket", sign: "(", beat: "Count them: as many closed as opened." },
  { name: "Off-by-One", sign: "±1", beat: "Try the first and the last case by hand." }, { name: "Divide by Zero", sign: "÷0", beat: "Before you divide by something, ask when it could be zero." }, { name: "Hasty Copy", sign: "≈?", beat: "Compare each new line with the one above, sign by sign." },
  { name: "Freshman’s Dream", sign: "(a+b)²", beat: "(a + b)² is a² + 2ab + b². The middle part is real." }, { name: "Forgotten Root", sign: "±√", beat: "x² = 9 has two answers, 3 and −3." }, { name: "Endless Loop", sign: "∞", beat: "Ask what gets smaller each time round. If nothing does, it won’t stop." },
  { name: "Rounding Error", sign: "3.1", beat: "Keep the exact form until the last line." }, { name: "Flipped Fraction", sign: "b/a", beat: "Dividing by a/b means multiplying by b/a, and only the second one flips." }, { name: "Missing Chain", sign: "f(g)", beat: "Take the derivative of the outside, then multiply by the derivative of the inside." },
];

const needs = level => Math.round(60 * level ** 1.4);   // hero XP from this level to the next
function levelOf(xp) { let level = 1; while (level < 60 && xp >= needs(level)) { xp -= needs(level); level++; } return { level, into: xp, of: needs(level) }; }
const worth = g => Object.entries(g.stats).reduce((n, [k, v]) => n + v / ({ ...EXTRA, block: 2.5, swift: 2, shot: 4 })[k], 0) + (KINDS[g.kind].does ? 1 : 0);
/// Everything the starter has, from their level and what they wear.
function sum(level, on) {
  const s = { power: 6 + 2 * level, energy: 60 + 12 * level, guard: level, block: 0, swift: 0, shot: 0, luck: 0 };
  for (const g of Object.values(on)) if (g) for (const [k, v] of Object.entries(g.stats)) s[k] += v;
  s.block = Math.min(50, s.block); s.swift = Math.min(50, s.swift); return s;
}
/// Luck moves the odds toward better gear: 100 of it doubles the odds of Fine, makes Rare 4 times as likely, and so on. "least" is the lowest quality that can come out.
function odds(luck, least = 0) { const w = QUALITY.map((q, i) => i < least ? 0 : q.odds * (1 + luck / 100) ** i), all = w.reduce((a, b) => a + b); return w.map(x => x / all); }
function roll({ level, luck = 0, least = 0, slot, kind, quality, rnd = Math.random }) {
  const pick = list => list[Math.floor(rnd() * list.length)];
  if (quality == null) { let r = rnd(); quality = QUALITY.length - 1; for (const [i, p] of odds(luck, least).entries()) { if (p && (r -= p) < 0) { quality = i; break; } } }
  kind ||= pick(Object.keys(KINDS).filter(k => KINDS[k].slot === (slot || (slot = pick(Object.keys(SLOTS)))))); slot = KINDS[kind].slot;
  const q = QUALITY[quality], [, main, base] = SLOTS[slot], grow = main === "block" || main === "swift" ? 1 + .02 * (level - 1) : 1 + .14 * (level - 1), stats = { [main]: Math.max(1, Math.round(base * grow * q.times * (.9 + .2 * rnd()))) };
  for (let i = 0; i < q.extra; i++) { const k = pick(Object.keys(EXTRA)); stats[k] = (stats[k] || 0) + Math.max(1, Math.round(EXTRA[k] * (1 + .14 * (level - 1)) * q.times * (.8 + .4 * rnd()))); }
  return { id: Math.floor(rnd() * 1e12).toString(36), kind, quality, level, stats };
}
const slipAt = (wave, rnd = Math.random) => { const big = wave % 5 === 0; return { kind: Math.floor(rnd() * SLIPS.length), big, max: Math.round((12 + 4 * wave) * 1.06 ** wave * (big ? 1.6 : 1)), power: Math.round((3 + .8 * wave) * 1.05 ** wave * (big ? 1.25 : 1)) }; };
/// One whole fight, blow by blow, decided before it is shown: [who, amount, "" | "swift" | "block" | "shot"]. hp is the starter's energy when it begins.
function fight(me, hp, foe, rnd = Math.random) {
  const blows = []; let left = foe.max; const soften = 100 / (100 + 4 * me.guard), near = n => Math.max(1, Math.round(n * (.85 + .3 * rnd())));
  const strike = (n, how) => { n = Math.min(left, near(n)); left -= n; blows.push(["me", n, how]); };
  if (me.shot) strike(me.shot, "shot");
  while (left > 0 && hp > 0 && blows.length < 200) {
    strike(me.power, ""); if (left > 0 && rnd() * 100 < me.swift) strike(me.power, "swift"); if (left <= 0) break;
    if (rnd() * 100 < me.block) { blows.push(["foe", 0, "block"]); continue; }
    const n = Math.min(hp, near(foe.power * soften)); hp -= n; blows.push(["foe", n, ""]);
  }
  return { blows, hp, won: left <= 0 };
}
const spoils = (wave, big) => ({ xp: 5 + 2 * wave + (big ? 6 + wave : 0), chance: big ? .6 : .2 });
// How lucky an exploration is so far: going further and answering well both count, so a longer one finds better things.
const runLuck = (run, luck) => Math.round(200 * (1 - Math.exp(-(luck + 2 * run.wave + 6 * run.right) / 200)));   // always rising, never past 200
const badge = kind => `<svg viewBox="-1 0 26 24" width="40" height="40" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${KINDS[kind].art}"/></svg>`;
if (typeof module !== "undefined") module.exports = { STARTERS, QUALITY, STATS, SLOTS, KINDS, SLIPS, needs, levelOf, worth, sum, odds, roll, slipAt, fight, spoils, runLuck, badge };
