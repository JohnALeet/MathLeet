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
