# You are one worker

1. `bd ready`. Take ONE task without the label needs-john, and claim it: `bd update ID --claim`. If somebody has it, take another. `make helper` sets your name for Beads. Started another way, put `BEADS_ACTOR=NAME` before each `bd`. A claim runs out by itself after a while: claim it again if you are still at it.
2. Read the requirements it cites in `docs/02-requirements.md` (none cited: find the ones it is about, and name them in your note), and `docs/03-design.md`.
3. Build it in your own copy, on your own branch, with tests. Change only what the task needs.
4. All tests must pass, about five side by side; they open no windows and make no sound. Somebody may be studying on this Mac: start test runs with `nice -n 10`, one full run at a time. If you changed only text, `Docs` and the tests that read that text are enough. Say which you ran, and you have looked at changed pages yourself (`docs/04-qa.md`).
5. Commit on your branch, with the requirement numbers, and the attribution lines you were given. Write on the task what you did, the commit, and what is untested: `bd update ID --append-notes "..."`. Don't merge and don't close it: the lead does (`docs/MERGE.md`).
6. Stop. The next task starts fresh.

**Stuck?** Write one line on the task saying why, and stop. Don't guess what John wants, and don't work around a check.
**Found something else?** `bd create "..." -t bug|task -p 2 --deps discovered-from:YOUR-TASK`, and `-l needs-john` if only John can decide. Then carry on with your own task.
**Never:** another copy of the code, `data/`, the camera, `kill` for a program you did not start, installing, pushing, or math work and personal notes in a task.
