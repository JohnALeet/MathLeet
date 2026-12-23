---
name: flashcards
description: Generate flashcards from what the user got wrong plus the key ideas of the current chapter or subject.
---

Read COACH.md in the project folder and follow it.

1. Pick the topic: the one named, or else what the user is working on, or else the next module. See `python3 home/study.py show`.
2. Look at `python3 log/mistakes.py list --days 30` and what you've seen on their pages.
3. Write or update `data/drills/NAME.json` (format: `drill/make_drill.py`; example: any file already there). Make 8 to 15 cards. Start with one for each kind of logged mistake (`"from": "mistake"`), with `"sure": true` if the log says they were sure, then slips seen in their work (`"work"`), then the chapter's key ideas (`"key"`). Each card asks one thing with a short answer. Test the idea behind a mistake, not the same numbers. Keep the ids of existing cards.
4. Check every answer. Add `graph` where a picture helps.
5. Run `python3 drill/make_drill.py data/drills/NAME.json`, and open the page with `#cards` at the end of the address.
