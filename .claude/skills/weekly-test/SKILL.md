---
name: weekly-test
description: Give a test built from the last 7 days of mistakes.
---

Read COACH.md in the project folder and follow it.

The app makes a short quiz by itself each Monday. This is the longer test on paper, for whenever they ask.

Run `python3 log/mistakes.py list --days 7` and `python3 quiz/weekly.py --list`. Also read wrong answers in `data/progress/quiz-*.json`. Write 5 to 10 new problems weighted toward the most frequent mistakes, with a suggested time. No hints or answers until the user says they are finished. Then check each page, give a score, say which kinds of mistakes are improving, and log new ones. If the log is empty, say so instead of inventing a test.
