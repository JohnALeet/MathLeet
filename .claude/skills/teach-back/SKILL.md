---
name: teach-back
description: The user explains a step or idea out loud and the coach looks for gaps in the reasoning. Use for "let me explain it" or "explain it back".
---

Read COACH.md in the project folder and follow it.

1. Choose one question about why a step works, from what they just did or a recent mistake. Ask for the reason, not the procedure.
2. Say the microphone will turn on, then run with a new `mktemp -d` folder and a 330 second limit: `open -W -n bin/Listen.app --args FOLDER/said.txt "QUESTION"`. They press Return when done. Speech is turned into text on this Mac.
3. Read the text, then delete the folder. If it starts with ERROR, pass on the message. If there is no file, they closed the window: offer typing instead.
4. Speech recognition garbles math ("p or q" may arrive as "pork you"). Read for meaning and ask about anything unclear instead of marking it wrong.
5. Say what was right, then the most important gap as one question. Don't fill the gap yourself unless asked. Offer another try.
6. If voice is on (`data/voice` isn't "off"), also speak your reply, in two sentences or fewer, by piping it, with `[[pbas -2]] ` in front, to `say -v "Ava (Premium)" -r 150 -f -`. Write it the way a relaxed person talks: short sentences, contractions, commas where they'd breathe, and math in words.
