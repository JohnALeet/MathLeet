# Paper first
A student should be able to work a whole session without touching the computer. There is one gesture to learn, and one more for answers: **a double tap means "look at my page"**. What is written on the page says what they want. (John, 2026-12-23)

| They want | On paper | What they hear |
|---|---|---|
| A check | double tap | which lines hold, and which one to look at again |
| A hint | **?** beside the line, double tap | one hint about that line, as it reads now |
| A way to start | **?** beside the problem, double tap | one hint for the first line |
| A stronger hint | another **?** beside it, double tap | the next hint |
| To know what they can do | **help**, double tap | what to write for what |
| A new problem | **next** under their work, double tap | a problem to copy down |
| To hear it again | **again**, double tap | the last words, slower |
| The answer | double tap, slide along the line, hold | the answer (as before) |

## Rules
1. A tap checks the newest work before it gives a hint. A line that holds now gets "it holds" or a hint for the next step, never an old hint. "next", "again" and "help" need no check first.
2. Each mark counts once. Marks stay on the paper, so the program lists the ones it has answered, by the line they stand beside, and only new ones are passed on. Hints follow the line's math, not its number.
3. A symbol that can't be read is asked about. The student writes it again and taps, and a hint they had asked for is still owed. When a line runs out of the picture, they are asked to move the page first.
4. New problems come from their own recent slips first, then from the bank. They are short enough to follow by ear. Longer ones go on a sheet printed beforehand.
5. What they copied is compared with what was read out, before their work is checked. If it differs, name the first difference and read it again: that is not a mistake in their math.
6. Ava says at once, in a few words, that the tap was seen. Her lines vary, and never guess how the work went.
7. No microphone, and no new hand gestures: a raised palm kept going off by accident.

## Who builds what
- **Marks** (lead): `app/tap.py`, `facet/waiting.html`, Ava's lines, COACH.md and the desk skill.
- **The next problem** (second Claude): `quiz/next.py` and its tests, and the printed sheet.
- **The bank** (Kiro): `quiz/spoken.json`, first as a draft in `org/drafts/spoken.json`. Kiro gets this page, the format and the wording that students hear. Never app code, never `data/`.
- Each part is checked by somebody who didn't make it: the second Claude checks the marks and the bank, the lead checks the next problem, Kiro checks the wording.

## How the parts meet
`quiz/spoken.json` is a list of `{"id": "distribute-1", "skill": "distributing", "level": 1 to 3, "math": LaTeX without dollar signs, "do": "Solve for x.", "say": how it is read out, "slow": the same in short pieces with commas, "check": one line of LaTeX, "answers": [{"x": "4"}]}`. For an expression, `check` is two lines that say the same: `[problem, answer]`, without `answers`.

`quiz/next.py`, also as functions for `app/tap.py`:
- `give(now=None)` chooses a problem, keeps it in `data/next.json` and returns `{"id", "source": "slip"|"bank", "skill", "math", "do", "say", "slow"}`. If the last one was given and nothing has come of it, it gives a new one only when called again on purpose. The answer is never in what it returns.
- `now()` returns the one that is waiting to be worked on, or None.
- `result(right, now=None)` keeps what came of it (`True` or `False`), also for My week when it came from a slip, and clears it.
- `sheet(out, n=8)` writes a printable page with room to work, without answers. Longer problems may go there.
- On the command line: `next.py give | now | right | again | sheet OUT.html [N]`.
