// In the Facet window, a gesture shows at once on any page, and the answer replaces whatever is open. In a browser tab this does nothing.
"use strict";
if (window.webkit?.messageHandlers?.front) {
  let turn = null, busy = null; const front = () => window.webkit.messageHandlers.front.postMessage("");
  const note = document.createElement("div"); note.setAttribute("role", "status"); note.hidden = true;
  note.style.cssText = "position:fixed;z-index:30;top:16px;left:50%;transform:translateX(-50%);background:var(--ink,#191c20);color:var(--bg,#f4f5f6);border-radius:9px;padding:10px 20px;font:600 16px system-ui,sans-serif";
  document.body.append(note);
  const follow = async () => {
    try {
      const now = await (await fetch("/now")).json();
      if (turn !== null && now.turn !== turn && now.page) { front(); const [page, after] = now.page.split("#"); location.href = `/${page}?turn=${now.turn}${after ? "#" + after : ""}`; }
      if (busy !== null && now.busy && now.busyTurn !== busy) { front(); location.href = "/facet"; return; }   // the live screen shows how the check goes
      note.hidden = !now.busy; note.style.display = now.busy ? "" : "none"; note.textContent = now.busy ? { tap: "Got your double tap", palm: "Got your raised palm", drag: "Got your slide" }[now.busy] + ". Checking your page…" : "";
      turn = now.turn; busy = now.busyTurn;
    } catch {}
  };
  follow(); setInterval(follow, 700);
}
