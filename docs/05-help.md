# What good help looks like

John's list, 2026-12-28. The theme: **nothing changes, appears or is used without you seeing where it came from and what it connects to.**
`/connect` applies it to a problem. Anyone who changes a help page checks it against this list.

## Color and symbols

- Words in the explanation match the color of their piece of the equation.
- Every symbol is labeled: what it is, its job here, and how to calculate it.
- Any symbol or jargon Ava mentions is also on the screen.
- A table of symbols, plus a glossary of what they mean in other subjects.
- Everything is typeset in LaTeX.

## Making changes obvious

- Every step is written out, with nothing skipped.
- When a piece is replaced, you see what it was, what it became and why that's legal.
- A variable is highlighted when it goes from just sitting there to being used or changed.
- You see what a change does to the rest of the statement.
- Logic works from the inside out, with each T or F dropping into the larger statement.
- Σ opens up into the terms it stands for.
- Trig shows what the argument does to the angle.
- Modulus and number theory get their own picture.

## Understanding why

- How the pieces relate: "if you have this, you can get that."
- "Why is this useful, and when do I use it?" for every expression, right or wrong.
- A graph or picture every time, with each symbol labeled on it.
- Notes on how to generalize the idea.
- Math you can change yourself.
- A Lean version you can learn to read.
- The identity behind a step, next to that step: its general form, then which of your pieces plays each part.

## Checking your work

- Your equation is shown as you wrote it, with every line confirmed.
- Skipped steps and clumsy notation are pointed out.
- For a mistake: the exact place it breaks, and a small hint that fixes only one part.
- No answer unless you ask, with adjustable help.
- A live view of each step as it's checked.
- Mistakes are logged and turned into new problems and a weekly test.
- One idea behind several slips is tested before it is named, and what else it could be stays in view.

## Where each part is

- **Quick check:** under each line, what changed since the line above, in matching colors (REQ-125).
- **Identities:** next to the step that uses them, on the quick check and on the full page. On the menu, the search finds all of them.
- **Proofs:** `facet/examples/proof.json` is the example to copy.
- **Missing piece:** `/missing`, from Fix under Today or from “Behind your slips” (REQ-437 to REQ-441).
- **Moving math yourself:** `/move`, for numbers, letters and whole powers (REQ-411).

## Still missing

- `/move` can't take sums in a denominator, roots, trig, logs or inequalities.
- A line whose whole form changes at once, such as integration by parts, shows no color on the quick check.

## The menu

A calm first screen with depth below it: ⌘K finds any tool, lesson, formula or symbol; tools can be pinned; the last problem is live, so a piece, its word, its symbol and its place on the graph light up together; the subject map, recent mistakes, formulas, cards and progress are further down.
