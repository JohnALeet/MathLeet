---
name: level
description: Show or change how much help the coach gives, from 1 (nudge) to 4 (teach).
---

Read COACH.md in the project folder and follow it.

The level is the file `level` in the settings folder: `MATHLEET_DATA` if it is set, otherwise `data/`. The Settings screen uses the same file.

With a number N from 1 to 4, save it from the project folder with `echo N > "${MATHLEET_DATA:-data}/level"` and confirm in one line. Without one, read that file (2 if missing), and say the current level and what each means.
