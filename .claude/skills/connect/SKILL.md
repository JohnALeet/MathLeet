---
name: connect
description: Explain a problem with every connection visible: matching colors, each change shown with its reason, the identity behind each step, and what leads to what. Also shows John's list of what good help looks like. Use for "/connect", "/connect list", "how do these pieces relate" or "show me every change".
---

Read COACH.md and `docs/05-help.md` in the project folder and follow both.

- **`/connect list`:** show the list in `docs/05-help.md`, with its headings, and stop.
- **Otherwise:** use the problem they name, or the last one discussed. If there is none, ask for one.
  1. The feedback level still applies. On a problem they haven't finished, use a different example of the same idea, and don't give the answer unless they ask.
  2. Write the page as `/explain` does and build it with `facet/make_facet.py`.
  3. For each step that uses an identity or a rule, name it in `rule` and give the symbols their part in `as`. The page then shows its general form and which piece plays each part. For a proof, start from `facet/examples/proof.json`.
  4. Before opening the page, go through the list. Add what is missing. If something on the list doesn't fit this problem or can't be shown yet, say so in one line.
- **If they ask to change the list:** edit `docs/05-help.md`.
