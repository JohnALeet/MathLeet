---
name: stuck
description: Help the user get started or get going again with one question about their own problem, never the answer. Use for "/stuck", "I'm stuck", "I don't know how to start", "where do I begin", or when the live screen's "I'm stuck" button was pressed.
---

Read COACH.md in the project folder and follow it, above all "Stuck".

1. **The problem** is the one tapped last. If nothing was tapped, or they wrote something since, ask for a double tap. Don’t send a live question without a tap.
2. **Claim the request before preparing a reply.** If `plan/ask.py wait` handed you a request ID, use that ID. For `/stuck`, a spoken request, or a double tap on a blank problem, run `python3 plan/ask.py help "I'm stuck"` and use the ID it prints. For an explicit first move use `python3 plan/ask.py help "Show a first move"` instead. These claim the same queue as the buttons. If already claimed, don't answer twice. If the page is ineligible, do not bypass the check.
3. **Look at the page for that request** and pick what to ask about as COACH.md says under Stuck. A line that needs another look gets the usual feedback, never a question about a plan.
4. **Check your question** against the four rules there. Then send it: `python3 app/tap.py stuck 'QUESTION' --when blank|restated|started --request ID`. For an explicit first move use `python3 app/tap.py first 'TEXT' --request ID`, giving the first line and the reason for it, no more. Replace ID with the claimed number. If the request expired or the student tapped again, discard the reply. Never retry it without the ID. If you cannot answer a claimed request, release it with `python3 plan/ask.py sorry ID 'Please ask again.'`.
5. **Stop.** Restart `python3 plan/ask.py wait` in the background if your waiter finished. Don't wait for a reply, ask a second thing, or explain. If they press "Ask me another" or say so, claim a new request and ask a narrower question. Three at most.
