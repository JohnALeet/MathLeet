// Pointing at a thread names the two ideas it joins; pointing at a dot shows every thread it holds. Used by the menu and /connect.
"use strict";
function threads(box, names, says) {
  const rest = says.textContent, tell = t => { const a = t?.closest?.("[data-ends]"), d = t?.closest?.("[data-of]"), ids = a ? a.dataset.ends.split(" ") : d ? [d.dataset.of] : [];
    box.classList.toggle("on", ids.length > 0); for (const e of box.querySelectorAll("[data-ends]")) e.classList.toggle("near", a ? e === a : ids.length > 0 && e.dataset.ends.split(" ").includes(ids[0])); for (const e of box.querySelectorAll("[data-of]")) e.classList.toggle("near", ids.includes(e.dataset.of));
    says.textContent = ids.length ? ids.map(i => names[i]).join(" ↔ ") : rest; };
  box.onmouseover = box.onfocusin = e => tell(e.target); box.onmouseleave = box.onfocusout = () => tell(null);
}
