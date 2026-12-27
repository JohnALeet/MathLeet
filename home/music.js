// Background music, played live by the browser: J. S. Bach, Prelude in C major, BWV 846 (opening bars), looped.
// The piece is in the public domain and there is no recording, so there is nothing to license.
"use strict";
try { for (const k of Object.keys(localStorage)) if (k.startsWith("mathreps:")) { const n = k.replace("mathreps:", "mathleet:"); if (localStorage.getItem(n) === null) localStorage.setItem(n, localStorage.getItem(k)); } } catch {}   // what was saved under the old name, Math_Reps
function musicButton(button, onByDefault = false, hall = false) {
  // Each bar is five notes, played 1 2 3 4 5 3 4 5, twice. Numbers are MIDI pitches.
  const BARS = [[60, 64, 67, 72, 76], [60, 62, 69, 74, 77], [59, 62, 67, 74, 77], [60, 64, 67, 72, 76], [60, 64, 69, 76, 81], [60, 62, 66, 69, 74],
    [59, 62, 67, 74, 79], [59, 60, 64, 67, 72], [57, 60, 64, 67, 72], [50, 57, 62, 66, 72], [55, 59, 62, 67, 71]], ORDER = [0, 1, 2, 3, 4, 2, 3, 4], STEP = hall ? 0.36 : 0.23;
  let ctx = null, out = null, timer = null, next = 0, at = 0;
  const remember = v => { try { localStorage.setItem("mathleet:music", v); } catch {} };
  const saved = () => { try { return localStorage.getItem("mathleet:music"); } catch { return null; } };
  function pluck(midi, time, long) {
    const f = 440 * 2 ** ((midi - 69) / 12);
    for (const [m, v] of [[1, 0.07], [2, 0.022], [3, 0.008]]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "triangle"; o.frequency.value = f * m;
      g.gain.setValueAtTime(0, time); g.gain.linearRampToValueAtTime(v, time + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, time + long);
      o.connect(g).connect(out); o.start(time); o.stop(time + long);
    }
  }
  // Slow organ-like chords under the melody.
  function swell(bar, time) {
    for (const midi of [bar[0] - 12, bar[2] - 12, bar[3]]) for (const drift of [-3, 3]) {
      const o = ctx.createOscillator(), g = ctx.createGain(), long = STEP * 20;
      o.frequency.value = 440 * 2 ** ((midi - 69) / 12); o.detune.value = drift;
      g.gain.setValueAtTime(0, time); g.gain.linearRampToValueAtTime(0.02, time + long * 0.4); g.gain.linearRampToValueAtTime(0, time + long);
      o.connect(g).connect(out); o.start(time); o.stop(time + long);
    }
  }
  function ahead() {
    if (next < ctx.currentTime) next = ctx.currentTime + 0.05;   // after the tab was asleep, carry on from now
    while (next < ctx.currentTime + 1.5) {
      const bar = BARS[Math.floor(at / 16) % BARS.length], i = ORDER[at % 8];
      if (hall && at % 16 === 0) swell(bar, next);
      pluck(bar[i], next, (i < 2 ? 2.4 : 1.1) * (hall ? 1.7 : 1)); next += STEP; at++;
    }
  }
  function set(on) {
    clearInterval(timer);
    if (on) {
      if (!ctx) (() => { ctx = new AudioContext(); out = ctx.createGain(); const echo = ctx.createDelay(1), back = ctx.createGain(); echo.delayTime.value = 0.31; back.gain.value = 0.32; out.connect(ctx.destination); if (hall) { const room = ctx.createConvolver(), n = ctx.sampleRate * 5, tail = ctx.createBuffer(2, n, ctx.sampleRate), wet = ctx.createGain(); for (let c = 0; c < 2; c++) { const d = tail.getChannelData(c); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 3.2; } room.buffer = tail; wet.gain.value = 0.9; out.connect(room).connect(wet).connect(ctx.destination); return; } out.connect(echo); echo.connect(back).connect(echo); back.connect(ctx.destination); })();
      ctx.resume(); out.gain.cancelScheduledValues(0); out.gain.setTargetAtTime(0.55, ctx.currentTime, 0.4); next = ctx.currentTime + 0.1; ahead(); timer = setInterval(ahead, 400);
    } else if (ctx) out.gain.setTargetAtTime(0, ctx.currentTime, 0.12);
    button.textContent = on ? "♪ Music on" : "♪ Music off"; button.setAttribute("aria-pressed", on);
  }
  button.addEventListener("click", () => { const on = button.getAttribute("aria-pressed") !== "true"; set(on); remember(on ? "on" : "off"); });
  // Browsers allow sound only after a click, so the page calls this from one.
  return () => { if ((saved() ?? (onByDefault ? "on" : "off")) === "on") set(true); };
}
