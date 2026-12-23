---
name: mixed
description: Make mixed reps: shuffled problem types where the user must choose the method first.
---

Read COACH.md in the project folder and follow it.

1. Pick 3 or more topics the user has studied: finished modules, topics in the log and drills. Lean toward older ones.
2. Write 6 to 10 `method` items to `data/quizzes/NAME.json` (format: `quiz/make_quiz.py`). Use the same choices across items where you can, so wording gives nothing away. Include pairs that look alike but need different methods. Exactly one choice must be clearly best.
3. Check them, run `python3 quiz/make_quiz.py data/quizzes/NAME.json`, then open the page. Suggest solving each on paper after choosing.
