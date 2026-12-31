---
name: flashcards
description: Write flashcards from what the user got wrong plus the key ideas of what they have worked on, for the Flashcards page and for paper. Use for "/flashcards", "make flashcards", or when the menu asks for better cards.
---

Read COACH.md in the project folder and follow it.

The page `/cards` makes its deck by itself (`cards/deck.py`): cards from drills, from the question saved with a mistake, and from formulas they have used. You write what a program can't.

1. **See what is missing:** `python3 cards/deck.py needs` lists mistakes and types of problem without a good card. If they named a topic, start with that one. If nothing is missing, take what they are working on (`python3 home/study.py show`). Only what they have met: their pages, their slips, their drills.
2. **Write them** in `data/drills/NAME.json`, one file for each topic (format: `drill/make_drill.py`; example: any file already there). Add to the file that is there and keep the ids of its cards, because their reviews hang on them. Up to 15 cards.
   - **A mistake** (`"from": "mistake"`, `"slips": [its id in the log]`, `"sure": true` if the log says so): the idea behind the slip. Never the slip itself or the same numbers. Then slips seen in their work (`"work"`), then key ideas (`"key"`).
   - **The front makes them do or say something:** why this holds, when it may be used, what comes next, which of two ideas fits. Not only "state the rule". One thing for each card.
   - **The back is short:** one line of math or two short sentences. On paper a card is 4.25 by 2.75 inches. A long one is printed on a large card, and one that doesn't fit there is left out.
   - Math is LaTeX between dollar signs. Nothing on a front gives away a line that is still open on their page.
3. **Check every answer** a second way. Add `graph` where a picture helps on the screen. Paper can't show it, so the card must work without it.
4. **Build:** `python3 drill/make_drill.py data/drills/NAME.json`. Then run `python3 cards/deck.py needs` again: what you covered is gone from the list.
5. **For a menu request** (`plan/ask.py wait` printed its ID): `python3 plan/ask.py done ID`, and the page shows the new cards. If you can't write any, `python3 plan/ask.py sorry ID "why, in one plain sentence"`. Then start `python3 plan/ask.py wait` in the background again, unless one is running. If they typed /flashcards, open the page with `python3 app/server.py --open cards`, and say in one line how many cards are new.
