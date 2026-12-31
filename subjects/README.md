# Subjects

- `map.json`: every subject and topic, and which topics each one needs first. Ids never change.
- `words/SUBJECT.json`: what is said about each topic of that subject, by topic id:

```json
{"chain-rule": {
  "says": "One plain sentence: what this is and what it lets you do.",
  "why": {"derivative-rules": "What exactly this topic uses from that one, in one sentence.", "functions": "..."},
  "match": ["chain rule", "derivative of a composite"],
  "check": [{"q": "Text with $LaTeX$", "choices": ["$..$", "$..$", "$..$", "I don't know yet"], "answer": 0, "because": "One or two sentences.", "wrong": {"1": "The slip behind this choice."}}]
}}
```

- `why` has exactly the ids in `needs`. `match` are lower-case phrases that would show up in the name of a problem type or lesson about this topic, and in no other topic's.
- `check` has two questions that somebody who knows the topic answers in under a minute, and somebody who doesn't can't guess from the form of the choices. The last choice is always "I don't know yet".
- `names.json`: the topic of a section of Algebra Reps or a formula whose name doesn't say it. `python3 home/subjects.py check` names any that has none.
- `stations/SUBJECT.json`: the lesson behind each station of the subject's road map, by topic id. All text is plain words with `$LaTeX$`, no HTML and no `$$`:

```json
{"by-parts": {
  "when": "The signs in a problem that mean this station. One or two sentences.",
  "eq": ["$\\int u\\,dv = uv-\\int v\\,du$"],
  "say": "The main formula or idea as one spoken sentence, with no symbols that a listener would have to see.",
  "reason": "Why it is true, from something already known. Two to four sentences. Nothing falls from the sky: here, that it is the product rule read backward.",
  "steps": ["What to do first, and why that comes first.", "..."],
  "symbols": [["$dv$", "What it is here", "The step where you use it"]],
  "example": {"q": "A worked problem", "lines": [["$x\\,e^x-\\int e^x\\,dx$", "What was done, and why it is allowed"]], "check": "How to see that the answer is right"},
  "slip": "The slip people really make here, the step it happens in, and how to notice it.",
  "which": {"q": "A new problem, not saying the method", "not": ["two-other", "topic-ids"], "because": "The sign that gives it away, and why the other two don't fit."},
  "paper": ["A problem to do by hand, without an answer", "...", "..."]
}}
```

- `eq` 1 to 4, `steps` 3 to 6, `symbols` 2 to 5 (letters that change meaning come first), `lines` 3 to 7 with one change in each, `paper` 3 from easy to exam level. `not` has two topics of the same subject that somebody could really mix up with this one.
- `python3 home/subjects.py stations SUBJECT ...` checks the form, the ids and every formula.

## Lines of a road map: `lines.json`

    {"maps": {"calc2": {"lines": [{"name": "Integration", "stations": ["by-parts", "…"]}],
                        "again": [{"from": "partial-fractions", "to": "telescoping", "why": "…"}]}}}

- Every topic of the subject stands on exactly one line, in the order it is learned: nothing comes before what it needs on the same line.
- A need that crosses from one line to another becomes a numbered transfer by itself, with the reason from `words/`.
- `again` holds transfers that aren't needs: a place where an earlier idea comes back. Each one says why.
- `python3 home/subjects.py stations` checks the lines and every lesson.
