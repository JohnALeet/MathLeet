{
  const {lines, checked, blank, words} = P.lean;
  const panel = el("details", "card lean-reading", el("summary", "", "Read it in Lean (extra)"));
  const labels = ["On paper", "In Lean", "Read it as"];
  const body = el("tbody"), table = el("table", "", el("thead", "", el("tr", "", ...labels.map(s => el("th", "", s)))), body);
  for (const line of lines) {
    const cells = [line.paper, line.ask || line.html, line.means].map((html, i) => {
      const cell = rich("td", "", html); cell.dataset.label = labels[i]; return cell;
    });
    body.append(el("tr", "", ...cells));
  }
  const hint = rich("p", "", `Fill in one word. ${blank.hint}`), reply = el("p", "small");
  reply.setAttribute("role", "status");
  const input = table.querySelector("input");
  hint.id = "lean-hint"; input.setAttribute("aria-describedby", hint.id); input.closest("td").append(reply);
  input.oninput = () => { reply.textContent = input.value.trim() === blank.word ? "Yes, that fits." : ""; };
  input.onchange = () => { if (input.value.trim() && input.value.trim() !== blank.word) reply.textContent = "Try the hint and read the line again."; };
  for (const token of table.querySelectorAll("[data-lean]")) token.title = words[token.dataset.lean].means;
  panel.append(el("p", "", "Lean is a language for writing math and checking proofs."), hint, table,
    el("details", "", el("summary", "", "See the complete example"), el("pre", "", P.lean.raw)),
    el("p", "small muted", checked === "ok" ? "Lean accepted the complete example." : "Not checked by Lean yet."));
  app.append(panel);
}
