---
name: reps
description: Math_Reps mode: build muscle memory for the current topic by writing definitions and chunked procedures again and again. Use when the user asks for reps, drills, fluency or math_reps mode.
---

Read COACH.md in the project folder and follow it.

1. Pick the topic: the one named, or else what the user is working on, or else the next module. See `python3 home/study.py show`.
2. Look at `python3 log/mistakes.py list --days 30` and what you've seen on their pages.
3. Write or update `data/drills/NAME.json` (format: `drill/make_drill.py`; example: any file already there). Chunks are the heart of it: pieces of a procedure small enough to write in under 30 seconds, in the order they are used, each with a short cue to say aloud. Put the ones behind recent mistakes first. Include the definitions the topic needs.
`data/progress/NAME.json` has their timed reps (`s` seconds, `ok`, `peeked`): split chunks that often fail to match, and retire ones that are fast and always match.
4. Check that every chunk is correct. Don't make a chunk out of a homework problem the user hasn't finished.
5. Run `python3 drill/make_drill.py data/drills/NAME.json`. If a module matches, run `python3 home/study.py edit ID --reps "what to drill" --drill NAME`. Open the page.
When you add a module to the plan, always give it suggested reps.
