---
name: check
description: Check the handwritten math on the desk with the desk camera (Desk View, a webcam or a phone), or from a photo. Use when the user asks to check their work, asks if something is right, or says they think they made a mistake.
---

Read COACH.md in the project folder and follow it.

If they give you a photo of their page instead, from any phone, use `bin/deskshot --file PHOTO FOLDER/page.jpg` in place of the camera.

Take a photo and read the new work before judging it. For tiny or ambiguous symbols, follow “A symbol you can't read” in COACH.md. Give feedback at the current level. If the user points at a line, focus on it. If the problem is finished, ask "Sure or not sure?" before you say whether it is right, and pass the reply to the log with `--sure yes|no`. Skip that if they already said. If everything so far is right, say so briefly and stop.
