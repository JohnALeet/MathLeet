---
name: explain
description: Open Facet, the voice window: Ava explains a mistake with a picture and step-by-step solution. Use when the user asks for an explanation, a walkthrough or voice mode.
---

Read COACH.md in the project folder and follow it.

1. Use the mistake just discussed. If there isn't one, run a check first.
2. Write the page as JSON in `data/lessons/`, like `facet/examples/by_parts.json` (see Show everything in COACH.md). The picture should show why the mistake can't be right: where it helps, plot the user's version beside the correct one and label both. `geometry` puts that in words. Keep each `say` short and natural to hear, with symbols spelled out.
3. Check every step and the final answer yourself, numerically where possible.
4. Run `python3 facet/make_facet.py FILE.json data/lessons/NAME.html` and open the result.
