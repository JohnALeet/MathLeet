# Math_Reps

A study aid for students: it reads their paper with a camera and coaches the math.

- **Helping someone with math:** follow `COACH.md`.
- **Working on the app:** `docs/roles/README.md` says who does what. You are the lead unless you were started as another role, or as a worker by `make helper`. Then read `docs/02-requirements.md`. A worker follows `docs/WORKER.md`.
- Tasks are in Beads (`bd ready`). Each cites requirement numbers.
- Build: `make build`. Test: `make test`. Start: `make`.
- `data/` is the student's private work. It never goes into git, a task, or anybody else's model.
- Finished means that the tests pass and you have looked at the result. Say what you did not test.
