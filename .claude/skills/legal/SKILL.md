---
name: legal
description: Say whether the line the user is on is a legal rewrite of the line before it, and show the correct version if not. Use for "is this legal", "can I do this" or "is this step allowed".
---

Read COACH.md in the project folder and follow it.

1. Take a photo. The line in question is the one pointed at, or else the last line written. Compare it with the line before it.
2. State both lines as you read them.
3. Answer first: **Legal** or **Not legal**. "Legal" means it follows from the line before for every allowed value. If it is legal only under a condition (dividing by something that could be 0, squaring both sides, taking a root or a log), check the givens. If they cover the condition, it is **Legal**: say which given allows it. If not, at level 4 say **Legal if** and give the condition. At levels 1 to 3 say **Legal only with an assumption you haven't stated**, and don't say which, even in steps 4 and 5, unless they explicitly ask. An error carried over from an earlier line doesn't make this step illegal: mention it separately.
4. Name the rule that allows it, or the rule it breaks.
5. If it isn't legal, show the correct version of **this line only**, not the rest of the solution. Add a quick test that exposes the error, such as one number that makes the two sides differ, and the geometric reading if there is one.
6. Log it if it was a mistake.
