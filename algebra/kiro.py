#!/usr/bin/env python3
"""Jobs for GPT 6.2 Astra, through Kiro's command line (kiro-cli). It uses credits of the account signed in there.

  kiro.py jobs                 lessons that are open in Beads and could be given to it
  kiro.py write 1.3            it claims the task "Lesson 1.3 ...", follows the brief in it, and writes a draft to org/drafts/. The builder checks the draft
  kiro.py review 1.2           it reads a finished lesson and lists problems. They are kept on a Beads task
  kiro.py bank                 it drafts problems worded to be heard, into org/drafts/spoken.json (docs/05-paper-first.md)
  kiro.py wording FILE         it reads the plan for paper first and the lines that students hear, one on each row, and lists problems
  Add --model NAME for another one. kiro-cli chat --list-models shows what each costs.

It works in an empty folder with every tool switched off, and gets only the text sent here: lessons from algebra/sections, the rules for lessons,
the brief on the task, docs/05-paper-first.md and the lines that students hear. Never app code, never anything from data/. The lead checks everything it makes: solve each problem, then move the draft to algebra/sections.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import section  # noqa: E402

REVIEW = """You are reviewing one lesson of a calm algebra study aid for students. You have no tools: everything you need is below. Another program has already checked with numbers that each line of the worked examples and starting reps follows from the one before, so look hardest at what numbers can't show.

1. Solve every problem yourself (examples, starts, paper, final) and compare. Check that exactly one choice in each question is right.
2. Is every reason ("legal", "why", "move", "how", "means") true as stated, with the conditions it needs? Is any sentence misleading, or true only in some cases?
3. Would a student who finds algebra hard follow it? Where is a step too big, a word unexplained, or the order wrong?
4. Do hints give the answer away, or fail to help? Are wrong choices slips people really make?
5. Are the real cases in "useful" correct and concrete?

Report only real problems, not taste or praise. An empty list is a fine answer. Reply with JSON only, no code fence:
{"findings": [{"where": "example 3, step 6", "severity": "wrong" | "misleading" | "unclear" | "minor", "problem": "what is wrong, one or two sentences", "fix": "the exact replacement or change"}], "solved": how many problems you solved yourself, "summary": "one sentence"}
"""

WRITE = """Write one lesson for a calm algebra study aid for students. You have no tools: everything you need is below, and your whole reply is the lesson as one JSON object, no code fence and nothing around it. Escape every backslash for JSON (\\\\x{...}, \\\\frac).

A program refuses the lesson unless all of this holds:
- Each step starts from exactly the line the step before ended on. Everything outside the boxes \\x{...} is the same in both lines, character for character. If more changes, box it too, or use a step of its own. Both lines have the same number of boxes when the pieces match one to one.
- "both sides": the old line has no boxes, the new one has a box on each side, and op says what was done.
- Every line follows from the one before when numbers are put in, and the answers solve the problem. Two equations that hold together are written with \\\\ between them. Keep both in every line.
- Every piece used in \\p{id}{...}, the ladder and back is in "pieces". A link goes to a section in the list below. "skill" is a few plain words.
Work out every problem twice before you write it down. Every wrong choice is a slip people really make, and exactly one choice is right: check the others too.

What reviews of earlier lessons found, so avoid it: a reason that is true only under a condition it doesn't name; a method question where several methods work; a hint that gives the answer away or doesn't help with where a student is stuck; a real case that leaves out an assumption; a step that jumps over the hard line.
What drafts got wrong before: a paper problem whose numbers differ from its check line; only one rung on the ladder (at least 2); a start marked unchecked because of labels under braces (leave the labels out); the first new line of a start without \\x{...} around what is new; an example that only states the rule in one step, when the rule is what the lesson is about (show why it works, with every line between); a capital letter or a period in "legal", which follows the words "Allowed because".
Voice: plain, warm, short sentences, speaking to the student as "you". No exclamation marks, no jokes, no dashes used as punctuation, nothing about people being good or bad at math. The example lesson shows the size of the steps, the length and the tone to match. Use your own problems, never ones from a textbook, and don't reuse its problems or numbers.
"""


BANK = """Write a bank of short algebra problems for a calm study aid. A voice reads a problem out, and the student copies it onto paper and works it there, without looking at a screen. You have no tools: everything you need is below, and your whole reply is one JSON object, {"problems": [...]}, no code fence and nothing around it. Escape every backslash for JSON.

Write 60 problems: 5 for each of these 12 skills, in this order: signs and parentheses, distributing, collecting like terms, fractions, exponent rules, square roots, linear equations, linear equations with fractions, linear inequalities, factoring quadratics, systems of two equations, function values.
The five of a skill go from level 1 to level 3. No two look alike: change the letter, the side, the order or the form, not only the numbers. Answers are whole numbers or simple fractions.

Each problem is {"id", "skill", "level", "math", "do", "say", "slow", "check", "answers"}:
- id: the skill in one or two words with dashes, then a number, such as "distribute-1". skill: exactly as listed above.
- math: LaTeX without dollar signs. do: what to do, in one short sentence, such as "Solve for x." or "Simplify." or "Find f of 3."
- say: the whole problem in words, as a teacher would dictate it, including what to do. No digits next to letters, no symbols and no LaTeX: "Solve for x. Three times the quantity x plus two, end quantity, equals eighteen."
- It must be impossible to write down something else. Say where a parenthesis, a fraction, a root or an exponent begins and ends. "Two over x plus three" is not clear: say "the fraction with two on top, and x plus three on the bottom". Say "negative" for a sign and "minus" for subtracting.
- slow: the same, in pieces short enough to write down one at a time, with a comma or a period after each.
- Keep it short enough to hold in the ear: at most about 30 words in say.
- check and answers, for a program that checks them with numbers. An equation: check is that one equation in LaTeX, answers is a list with every solution, such as [{"x": "4"}] or [{"x": "-1/2"}, {"x": "3"}]. A system: both equations with \\\\ between them, answers [{"x": "2", "y": "5"}]. An expression, a function value or an inequality: check is a list of two lines that mean the same, [the problem, its answer], and no answers.
Work out every problem twice before you write it down. Then read each "say" as if you couldn't see "math", write down what you hear, and compare.
"""

WORDING = """A calm study aid checks a student's handwritten math. The student hears it and never looks at a screen. You have no tools: everything you need is below, the plan and then the lines a voice says. Look for: a rule that leaves the student stuck or unsure what to do next, two rules that conflict, a case nobody thought of, a line that could be heard as something else, that gives an answer away, that blames the student, or that is longer than it needs to be.

Report only real problems. Reply with JSON only, no code fence: {"findings": [{"where": "rule 2" or the line, "severity": "wrong" | "unclear" | "minor", "problem": "one or two sentences", "fix": "the exact replacement or change"}]}
"""


def beads(*command, actor="astra"):
    """Beads lives in the main folder and is only a notebook here: the job still counts without it."""
    main = Path(subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=HERE, capture_output=True, text=True).stdout.strip()).parent
    try:
        r = subprocess.run(["bd", *command], cwd=main, env={**os.environ, "BEADS_ACTOR": actor}, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def lessons():
    """The open tasks called "Lesson 1.3 ..."."""
    try:
        rows = json.loads(beads("ready", "--json", "--limit", "0") or "[]")
    except ValueError:
        return {}
    return {m[1]: r for r in rows if (m := re.match(r"Lesson (\d+\.\d+)\b", r["title"]))}


def answer(text, key):
    """The JSON object with this key in what came back, whatever is printed around it."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    for m in re.finditer(r"\{", text):
        try:
            found = json.JSONDecoder().raw_decode(text[m.start():])[0]
        except ValueError:
            continue
        if isinstance(found, dict) and isinstance(found.get(key), list):
            return found


def ask(prompt, key, model):
    """(its answer, what it cost)"""
    if not shutil.which("kiro-cli"):
        raise SystemExit("kiro-cli isn't installed")
    with tempfile.TemporaryDirectory() as empty:
        try:
            r = subprocess.run(["kiro-cli", "chat", "--no-interactive", "--model", model, "--trust-tools=", "--wrap", "never", prompt], cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1500)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"{model} didn't finish in 25 minutes")
    cost = re.search(r"[Cc]redits?[^\n]*", re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", r.stderr + r.stdout))
    found = answer(r.stdout, key)
    if not found:
        kept = ROOT / "org" / "drafts" / "no-answer.txt"
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(r.stdout + r.stderr, encoding="utf-8")
        raise SystemExit(f"no usable answer came back (exit {r.returncode}). It is in {kept}. {cost[0] if cost else ''}\n{(r.stdout + r.stderr)[-600:]}")
    return found, cost[0].strip() if cost else "cost not shown"


def review(number, model):
    here = section.book().get(number)
    source = here and HERE / "sections" / f"{here['name']}.json"
    if not source or not source.is_file():
        raise SystemExit(f"there is no finished lesson {number} in algebra/sections")
    task = beads("create", f"Second opinion on {number} {here['title']}", "-t", "task", "-p", "2", "-l", "review", "-d", f"{model} reads the lesson and lists problems. The lead checks each one.", "--silent", actor="lead")
    if task:
        beads("update", task, "--claim")
    found, cost = ask(f"{REVIEW}\nTHE FORMAT AND RULES\n{section.__doc__}\nTHE LESSON\n{source.read_text(encoding='utf-8')}", "findings", model)
    rows = [f"{n}. [{f.get('severity')}] {f.get('where')}: {f.get('problem')} FIX: {f.get('fix')}" for n, f in enumerate(found["findings"], 1)]
    if task:
        beads("update", task, "--append-notes", "\n".join([cost, found.get("summary", ""), *rows]))
    print("\n".join([f"{model} on {number}, task {task or 'not kept in Beads'}. Solved {found.get('solved')} problems. {cost}", found.get("summary", ""), *rows]))


def write(number, model):
    here, task = section.book().get(number), lessons().get(number)
    if not here or (HERE / "sections" / f"{here['name']}.json").is_file():
        raise SystemExit(f"{number} is written already, or isn't in book.json")
    if not task:
        raise SystemExit(f"no task \"Lesson {number}\" is ready in Beads")
    if not beads("update", task["id"], "--claim"):
        raise SystemExit(f"somebody has {task['id']} already")
    rules = (ROOT / ".claude" / "skills" / "study" / "SKILL.md").read_text(encoding="utf-8").split("## A section of Algebra Reps")[1].split("**Second opinion.**")[0]
    kinds = "\n".join(f"{k}: {v['name']}" for k, v in section.rewrites.KINDS.items())
    listed = "\n".join(f"{n} {s['title']}" for n, s in section.book().items())
    prompt = "\n".join([WRITE, f"THE LESSON TO WRITE: section {number}, {here['title']}, in the chapter {here['chapter']}", f"THE BRIEF\n{task.get('description', '')}", f"THE FORMAT\n{section.__doc__}", f"THE RULES (the commands in them are not for you)\n{rules}",
                        f"THE MATH THE CHECKER READS\n{section.lines.__doc__}", f"KINDS OF REWRITES\n{kinds}", f"ALL SECTIONS\n{listed}", f"AN EXAMPLE LESSON, 1.2\n{(HERE / 'sections' / 'algebra-1-2.json').read_text(encoding='utf-8')}"])
    try:
        found, cost = ask(prompt, "examples", model)
    except SystemExit as e:
        beads("update", task["id"], "--append-notes", f"{model}: {str(e)[:300]}")
        beads("update", task["id"], "--status", "open", "--assignee", "")
        raise
    draft = ROOT / "org" / "drafts" / f"{here['name']}.json"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    said = check(draft)
    beads("update", task["id"], "--append-notes", f"{model} wrote a draft: org/drafts/{draft.name} in the study folder. {cost}. The builder: {said[:600]}")
    print(f"{model} wrote {number}, task {task['id']}. {cost}\n{draft}\nThe builder: {said}")


def bank(model):
    found, cost = ask(BANK, "problems", model)
    draft = ROOT / "org" / "drafts" / "spoken.json"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(json.dumps(found["problems"], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{model} wrote {len(found['problems'])} problems. {cost}\n{draft}")


def wording(lines_, model):
    plan = (ROOT / "docs" / "05-paper-first.md").read_text(encoding="utf-8").split("## Who builds what")[0]
    found, cost = ask(f"{WORDING}\nTHE PLAN\n{plan}\nTHE LINES\n{Path(lines_).read_text(encoding='utf-8')}", "findings", model)
    print("\n".join([cost, *(f"{n}. [{f.get('severity')}] {f.get('where')}: {f.get('problem')} FIX: {f.get('fix')}" for n, f in enumerate(found["findings"], 1))]))


def check(draft):
    with tempfile.TemporaryDirectory() as empty:
        r = subprocess.run([sys.executable, str(ROOT / "plan" / "make_plan.py"), str(draft)], env={**os.environ, "MATHLEET_DATA": empty}, capture_output=True, text=True)
    if r.returncode == 0:   # what the builder can't know: a check line that says something else than the problem on the page
        d, tight = json.loads(draft.read_text(encoding="utf-8")), lambda t: re.sub(r"[\s$]", "", section.lines.bare(t))
        odd = [f"paper {n} shows {x['problem']} but checks {x['check']}" for n, x in enumerate(d["paper"], 1) if x.get("check") and any(tight(row) not in tight(x["problem"]) for row in (x["check"][:1] if isinstance(x["check"], list) else re.split(r"\\\\", x["check"])))]
        odd += [f"start {n} is unchecked" for n, x in enumerate(d["starts"], 1) if x.get("unchecked")]
        odd += [f"example {n}, step {i} is unchecked" for n, e in enumerate(d["examples"], 1) for i, s in enumerate(e["steps"], 1) if s.get("unchecked")]
        return "\n".join(["every line holds", *(["LOOK AT:", *odd] if odd else [])])
    return (r.stderr.strip().splitlines() or ["refused"])[-1] if "Traceback" in r.stderr else r.stderr.strip()


if __name__ == "__main__":
    a, model = sys.argv[1:], "gpt-6.2-astra"
    if "--model" in a[:-1]:
        i = a.index("--model")
        model = a[i + 1]
        del a[i:i + 2]
    if a == ["jobs"]:
        print("\n".join(f"{n}  {r['id']}  {r['title']}" for n, r in sorted(lessons().items())) or "no lesson is ready")
    elif a == ["bank"]:
        bank(model)
    elif len(a) == 2 and a[0] == "wording":
        wording(a[1], model)
    elif len(a) == 2 and a[0] in ("write", "review"):
        {"write": write, "review": review}[a[0]](a[1], model)
    else:
        raise SystemExit(__doc__)
