---
name: exam
description: Set up an exam countdown with a daily plan of reps and review, or update it.
---

Read COACH.md in the project folder and follow it.

1. You need the date, the topics and roughly how much time per day. Ask only for what is missing.
2. Look at the mistake log, `data/progress/` and the study plan to find weak topics.
3. Run `python3 home/study.py exam --name NAME --date YYYY-MM-DD`, then `day DATE "plan"` for each day. Weak topics first and more than once, with gaps between; mixed reps from the middle on; a timed practice test 2 or 3 days before; light review the day before. Name the drill or quiz to use, and keep each day within their time.
4. When they finish a day, run `day-done DATE`. If they miss one, spread the work out again instead of piling it up.
