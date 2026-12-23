---
name: find-mistake
description: Make a "find the mistake" quiz of worked solutions that each hide one error, based on the user's own past slips.
---

Read COACH.md in the project folder and follow it.

1. Read `python3 log/mistakes.py list --days 30`. If it is empty, use slips seen in their work and common errors for the current topic, and say so.
2. Write 4 to 8 `find` items to `data/quizzes/NAME.json` (format: `quiz/make_quiz.py`). Each has exactly one wrong step, of a kind the user makes, with new numbers. Later lines must follow correctly from the wrong one. Vary which line is wrong. Put a geometric reading in `why` when there is one.
3. Check every line of every item: one unplanned error spoils the exercise.
4. Run `python3 quiz/make_quiz.py data/quizzes/NAME.json`, and open the page.
