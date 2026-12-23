---
name: myweek
description: Write new problems for this week's slips, for the My week page. Use when the menu asks for new problems for My week, or for "/myweek", "problems for my week" or "practice this week's slips".
---

Read COACH.md in the project folder and follow it.

1. **See what is needed:** `python3 quiz/myweek.py needs`. Each slip has its kind, topic, the old problem, what happened, how many problems to write, and how many of them need the spot marked (`with watch`). An empty list means nothing is needed: say so and go to step 5.
2. **Write them** in a file in a `mktemp -d` folder. `quiz/myweek.py` starts with the format. For each slip:
   - **The same idea, other numbers,** and another letter or setting now and then. Never the old problem with one number changed. Two problems for one slip shouldn't look alike either.
   - **In order:** the first with `watch`, plain. The second as hard as the old one. The third a little different on the outside, so they have to recognize it. If a slip keeps going back, `needs` asks for more: `used` has the ones already given.
   - **`watch`** boxes the spot with `\x{}` and says in one sentence what to look at. It never says what comes out.
   - **Choose:** the wrong choices are the slip itself and its neighbors. Put the right one in a different place each time. **Paper** when the writing is the point, such as a slip in the middle of several lines. The hint says where to look, not what to write.
   - **`why` and `turn`:** the one step where this slip lives. Box what changes in both lines. If something outside the boxes changes, say it in `also`. Nothing changes silently.
   - **Work every problem out twice,** the second time another way or with a number put in. Then fill in `check`. Use `unchecked` only for what numbers can't check, such as a proof, and say why.
   - **Words:** calm, plain, short. Talk about the line, never the person. Never "you got this wrong", and nothing that gives away a line still open on their page.
3. **Keep them:** `python3 quiz/myweek.py add FILE`. It refuses the whole file if one problem has a flaw. Fix the problem, never the check. Then delete the folder.
4. **For a menu request** (`plan/ask.py wait` printed its ID): `python3 plan/ask.py done ID`. The page shows the problems by itself. If you can't write them, `python3 plan/ask.py sorry ID "why, in one plain sentence"`. If they typed /myweek, open the page with `python3 app/server.py --open myweek`.
5. In the same turn, start `python3 plan/ask.py wait` in the background again, unless one is running. If it hands over "My week: new problems" that you have just written, finish it with `done`. Say in one line how many problems are ready.

**On paper with a double tap:** `python3 quiz/myweek.py now` lists the problem each slip is at. After the check, if the whole problem holds, `python3 quiz/myweek.py answer KEY ID right`. If a line of the same kind slipped, `again`. Don't record an unfinished one.
