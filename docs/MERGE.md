# Merging

Only the lead merges, one branch at a time.

1. Read the task's notes and the whole difference: `git diff study...BRANCH`.
2. Does it do what its requirements say, and nothing else? Try it, don't only read it.
3. `git merge BRANCH` in the study copy. A conflict: keep what both sides meant, and ask the worker's notes if that isn't clear.
4. All tests. If they fail and the fix isn't small, undo the merge and write on the task what broke.
5. In `docs/02-requirements.md`, replace "Open" with the test. Close the task with a reason. Tasks that waited for it become ready by themselves.
6. The next worker starts from the merged version.

**Direction:** worker's branch → `study` → `game`. Never `game` → `study`.
**Into the game folder:** when John says so. Turn the camera off, merge, `make build`, all tests, restart the server.

## What went wrong, and who catches it now
Add a line whenever something slips through.
- A worker's task with no word about real desks passed on made-up pictures only: requirements now say "By hand" where that matters.
- The lead turned the student's camera off by mistake: stop programs only by their own id.
- A script that made many tasks left out three: count them with `bd ready` afterwards.
- Two test pictures were .jpg, which git ignores here, so a test passed only in the folder where they were made: run the tests on a clean checkout before closing a task.
