# Math_Reps

A study aid for people who do math on paper. You write as usual. When you want a check, you double tap the page with a finger. A camera takes one picture, Claude reads it, and the screen shows each of your lines and which one to look at again. You get a hint before you get an answer.

It also has algebra lessons where every change is shown in color, a trainer for legal rewrites, and new problems made from your own slips of the week.

This repository is also an experiment in **building software with several AI agents at once**: agents that inherit from each other, agents that deliberately start fresh, a model from another company that drafts and reviews, and one shared task graph in [Beads](https://github.com/gastownhall/beads) that all of them read from and write to. Most of this page is about that.

- [Two versions: study and game](#two-versions-study-and-game)
- [Run it](#run-it)
- [How the agents work together](#how-the-agents-work-together)
  - [The chain: each role is a fork of the one before](#1-the-chain-each-role-is-a-fork-of-the-one-before)
  - [Beads: how the work passes from agent to agent](#2-beads-how-the-work-passes-from-agent-to-agent)
  - [One task from start to finish](#3-one-task-from-start-to-finish)
  - [A model from another company](#4-a-model-from-another-company)
  - [Watching the agents](#5-watching-the-agents)
  - [What keeps them honest](#6-what-keeps-them-honest)
  - [What went wrong](#7-what-went-wrong)
- [Where things are](#where-things-are)
- [Privacy](#privacy)
- [Where it stands](#where-it-stands)

## Two versions: study and game

| | Branch | What it is |
|---|---|---|
| **Study** | [`main`](../../tree/main) | The helper alone: the camera, checking, lessons, practice. **This is the one being worked on.** |
| **Game** | [`game`](../../tree/game) | The same program with *Great Minds* built in, a game about famous mathematicians and scientists that you play by doing problems. See `GAME.md` on that branch. |

The game has its own branch so that it can't get in the way of the helper. Changes go one way: finished work on study is merged into game, never the other way round. To see exactly what the game adds, compare the branches: [`main...game`](../../compare/main...game).

    git clone -b game git@github.com:JohnALeet/Math_Reps.git Math_Reps-game

## Run it

A Mac with macOS 14 or newer, Apple's command line tools, and [Claude Code](https://claude.com/claude-code). Then:

    make build     # three small Swift programs
    make           # the home page opens, and Claude starts in Terminal
    make test      # all tests, without a camera

[docs/SETUP.md](docs/SETUP.md) goes through it step by step, with the camera, a first problem to try, and what to do when something doesn't work.

## How the agents work together

Three ideas carry it:

1. **Fork what should be remembered, start fresh what should be focused.** Roles that need the whole picture inherit it from the role before. Workers get one task and a one-page brief.
2. **Agents don't talk to each other. They read and write one task graph.** What one agent finishes is what the next one starts from.
3. **No agent approves its own work.** Programs check first, then an agent that didn't write it, then a person.

### 1. The chain: each role is a fork of the one before

"Concatenating" agents means this here: a new role isn't started from nothing. It is a **copy of the previous agent's whole conversation**, which then gets a narrower job. So the senior engineer already knows this machine, and the orchestrator already knows this machine *and* the requirements, without anybody explaining it again.

```mermaid
flowchart LR
    IT["IT engineer<br/>knows the machine"] -- fork --> SR["Senior engineer<br/>+ requirements, design,<br/>task graph"]
    SR -- fork --> OR["Orchestration engineer<br/>+ who does what now"]
    OR -. "starts fresh, with one task" .-> W1["Worker"]
    OR -. "starts fresh, with one task" .-> W2["Worker"]
```

| Role | Start it | Inherits | Owns | Never touches |
|---|---|---|---|---|
| IT engineer | `make it` | nothing | the machine: tools, versions, disk space | project code |
| Senior engineer | `make senior` | IT engineer | `docs/` and the task graph | the machine, feature code |
| Orchestration engineer | `make orchestrator` | senior engineer | starting workers, reviewing, merging | feature code |
| Worker | `make helper NAME=...` | **nothing, on purpose** | exactly one task, in its own copy of the code | everything else |
| Lesson writer and second reader | `algebra/kiro.py` | nothing | drafts of lessons, findings on finished ones | code, private data, the final say |
| Coach and lead | `make` | the project's memory | helping the student, the last look at the result | a worker's files while it works |

**How a fork is made.** [`app/org.sh`](app/org.sh) uses Claude Code's own sessions. In short:

    claude --resume PARENT_SESSION --fork-session --session-id NEW_ID "the new role's brief"

- `--resume` loads everything the parent has seen and said.
- `--fork-session` continues in a new session, so the parent stays exactly as it was and can be forked again.
- The brief is one short file for each role: [it](docs/roles/it.md), [senior](docs/roles/senior.md), [orchestrator](docs/roles/orchestrator.md). It says what the agent now owns and what is no longer its job.
- The session's number is saved. The same command later goes back to the same agent instead of making another one.
- The script refuses to fork the IT engineer before it has written down what it found. There would be nothing to inherit.

To check that a fork really inherits, we told one small session a code word, forked it, and asked the fork. It knew the word.

**Why workers don't inherit.** A long history costs money with every message and pulls attention to old problems. A worker gets [docs/WORKER.md](docs/WORKER.md), its task and the requirements the task cites. It works in its own folder (`git worktree`) on its own branch, makes one thing, writes down what it did, and stops. The next task gets a new worker.

**The risk of a chain** is that mistakes are inherited too. So we fork when the parent has just finished something, not in the middle of a hard bug, and anything that must be known tomorrow is written to a file today.

### 2. Beads: how the work passes from agent to agent

Forking passes on *knowledge*. [Beads](https://github.com/gastownhall/beads) passes on *work*. It is a small issue tracker that lives in the project and is made for agents: a command line program (`bd`), tasks with short ids such as `mr-oag`, and real dependencies between them.

All copies of the code share one task graph. An agent never has to ask another one what to do or whether something is finished.

| Need | How | Why it matters with several agents |
|---|---|---|
| What can be started now? | `bd ready` | shows only tasks whose dependencies are closed |
| This one is mine | `bd update ID --claim` | refused if another agent has it, so nobody does the same work twice |
| Who am I? | `BEADS_ACTOR=NAME` | each agent has its own name in the history |
| B needs A first | `bd create ... --deps A` | closing A makes B ready **by itself** |
| I found something else | `bd create ... --deps discovered-from:ID` | the finding is kept, and the agent stays with its own task |
| What did you do? | `bd update ID --append-notes "..."` | the next agent reads the notes, not a long conversation |
| Done, and how we know | `bd close ID --reason "..."` | the reason says what was checked |
| Only a person can decide | label `needs-john` | agents skip it, the person has one list |
| The machine needs something | label `for-it` | goes to the IT engineer |

So the output of one agent becomes the input of the next, without a message between them:

```mermaid
sequenceDiagram
    participant S as Senior engineer
    participant B as Beads
    participant W as Worker or lesson writer
    participant L as Lead or orchestrator
    participant J as John
    S->>B: tasks that cite requirement numbers
    W->>B: bd ready, then claim one
    B-->>W: the task, its brief and earlier notes
    Note over W: works alone, own branch, tests
    W->>B: notes, commit, what is untested
    W->>B: a new task for anything else it found
    B-->>L: finished, not closed yet
    Note over L: reads, runs, looks, merges
    L->>B: close, with a reason
    Note over B: tasks that waited become ready
    B-->>J: needs-john, only a person can decide
    J->>S: decision, the requirements change
```

**Every task points back to a requirement.** [docs/02-requirements.md](docs/02-requirements.md) has one numbered behavior per line, and each says how it is proven: a test, something to look at by hand, or the open task that will build it. A test makes sure that every test named there exists. So you can follow any line of the project: requirement → task → commit → test.

**Problems go up, not sideways.** A stuck worker writes one line on its task and stops. It doesn't guess and doesn't ask another worker. [docs/roles/README.md](docs/roles/README.md) says who solves what.

### 3. One task from start to finish

This is a real one, `mr-go0.4`, the lesson on exponent rules:

1. **Brief.** The lead writes on the task what the lesson must show, what it must warn about, and which requirements it serves (REQ-201 to 208).
2. **Claim.** `python3 algebra/kiro.py write 0.4` finds the task with `bd ready` and claims it as `astra`.
3. **Draft.** The model writes the lesson as data, not as a web page. 54 seconds.
4. **Machine check.** The builder works out every line with numbers and refuses the lesson if one line doesn't follow from the line before, or if anything changes without being marked. It writes its verdict on the task.
5. **Review.** The lead solves every problem and reads it as a student would. The math was right, but one example was a wall of nested parentheses, so it became two short examples.
6. **Look.** The page is opened in a browser at desktop and phone width.
7. **Test, commit, close.** `bd close mr-go0.4 --reason "Drafted by Astra, 6.88 credits. Example on negative exponents replaced by two short ones. Lead solved every problem."`
8. **The next one.** Tasks that waited for this one show up in `bd ready`.

Another real one, `mr-gss`: a fresh worker wrote the setup guide in its own copy. While it checked its own claims against the code, it found that a small gray copy of the last page stays on the disk, although a requirement said that photos are deleted. It didn't fix that and didn't hide it. It opened `mr-ejl`, linked it, and finished its own task. It also listed six places where its brief was unclear, and the brief was repaired for the next worker.

### 4. A model from another company

Claude writes most of the code. Lessons are now drafted by **GPT 6.2 Astra** through Kiro's command line, and reviewed by Claude. For the first lessons it was the other way round. The reason is simple: a model tends to miss the kind of mistake it makes itself.

[`algebra/kiro.py`](algebra/kiro.py) gives it jobs from the same task graph:

    python3 algebra/kiro.py jobs          # lessons that are open and ready
    python3 algebra/kiro.py write 1.4     # claim the task, write a draft, check it, note the result
    python3 algebra/kiro.py review 1.2    # read a finished lesson and list problems

It runs in an empty folder with every tool switched off. It gets the lesson format, the rules, an example and the brief, and never anything a student wrote.

The first eight lessons it drafted:

| Lesson | Credits | First check by the builder | What the reviewer changed |
|---|---|---|---|
| 0.1 Signs and Parentheses | 5.40 | refused | smaller steps, one more example |
| 1.3 Elimination | 8.35 | passed | one problem showed other numbers than it checked, and one question had two defensible answers |
| 0.2 Fractions | 6.98 | passed | wording |
| 0.3 Distributing and Collecting | 6.63 | passed | four problems reworded |
| 0.4 Exponent Rules | 6.88 | passed | one example replaced by two |
| 0.5 Roots | 6.43 | refused | a simpler first example |
| 0.6 What an Equals Sign Allows | 6.40 | passed | wording |
| 1.4 Larger Systems of Linear Equations | 9.33 | passed | labels |

After the first two, everything that had to be repaired went into the instructions, and the next drafts needed less. The table also shows why the builder isn't enough: 1.3 passed it and still had two faults that only a reader found.

### 5. Watching the agents

`app/agents.command` opens a window that refreshes every five seconds and only looks. It shows which agent holds which task, and what each copy of the code changed last. This is real output, from just before the setup guide's task was closed:

    Who is working on what   15:12:43

    BEADS: claimed right now
      readme         mr-gss  Write a README for students

    Math_Reps  (branch game)
      last saved: Merge study: Chapter 0, 1.3 Elimination, README, lessons drafted through Kiro, 4 minutes ago

    Math_Reps-page-edge  (branch readme)
      last saved: Write a README for students: setup, cameras, a first problem and privacy (REQ-504), 17 minutes ago

    Math_Reps-study  (branch study)
      last saved: Lesson 1.4 Larger Systems, drafted by GPT 6.2 Astra; more room around a boxed fraction

While an agent is working, the files it changed last are listed under its copy, with how long ago.

Other ways to look:

| Question | Command |
|---|---|
| What is everybody doing? | `bd list --status=in_progress` |
| What could start now? | `bd ready` |
| What waits for a person? | `bd list -l needs-john` |
| What happened on one task? | `bd show ID` |
| What waits for what? | `bd dep tree ID` |
| How far are we? | `bd stats` |
| Which roles have a session? | `app/org.sh list` |

Each new Claude session also starts with the tasks in progress and the next three that are ready. A hook in [`.claude/settings.json`](.claude/settings.json) prints them, so no agent has to be told where the project stands.

### 6. What keeps them honest

- **The builder refuses, and nobody weakens it.** A lesson, a check page or a quiz with a line that doesn't follow isn't built. The rule is: fix the content, never the check.
- **Tests come with the work.** `make test` runs all of them. A new behavior needs a requirement and a test that fails without it.
- **Somebody looks.** Tests can't see that two equations ran together on one line. That one was found by opening the page.
- **One lead merges, one branch at a time.** [docs/MERGE.md](docs/MERGE.md)
- **Own folder, own branch, own tests.** Two agents never edit the same copy.
- **Limits that don't move.** No agent pushes, installs, or stops a program it didn't start, unless John asks for it. No unattended loop skips the permission questions.
- **Few agents.** One worker, then two. Three to five only after two have worked a full day without anybody repairing something. Reviewing is the bottleneck, not writing.
- **"Untested" is written down.** Every finished task says what was not checked.

### 7. What went wrong

- An agent tested the page finder only on made-up pictures. Requirements now say "By hand" where a real desk is needed.
- The lead once stopped the student's camera by mistake. Programs are now stopped only by their own id.
- A script that made many tasks left out three without a word. Now they are counted afterwards.
- Colors were swapped inside fractions for a while: the top of a fraction had the color of the note about the bottom. The tests were all green. It was found by looking at a lesson, and now a test covers it.
- The page finder once took a T-shirt with large letters for a page (`mr-8q7`, still open).

## Where things are

| Folder | What |
|---|---|
| `camera/` | finds the page and the finger gestures, takes the picture (Swift) |
| `app/` | the local server, the live check, and the scripts that start agents |
| `facet/`, `modes/`, `quiz/`, `drill/`, `plan/` | a JSON file goes in, a checked HTML page comes out |
| `algebra/` | lessons, the line checker, legal rewrites, the lesson writer |
| `home/` | the menu, progress and memory |
| `docs/` | [vision](docs/01-vision.md), [requirements](docs/02-requirements.md), [design](docs/03-design.md), [checks](docs/04-qa.md), [setup](docs/SETUP.md), [roles](docs/roles/README.md) |
| `.claude/skills/` | what the coach can do, one file for each skill |
| `COACH.md` | how the coach helps: a hint before an answer, and no jokes about a mistake |

Python's own library, plain HTML and JavaScript, and Swift. [KaTeX](https://katex.org) draws the math and comes with the project.

## Privacy

Page photos go to Claude to be read. Everything a student makes is kept in `data/` on their own Mac, and git ignores that folder. [docs/SETUP.md](docs/SETUP.md#privacy) has the details, also about what Claude Code itself keeps.

This repository starts from a clean copy of the files. The earlier history, the Beads database and the agents' sessions stay on the Mac where they were made. To use the same workflow in your own copy, install Beads and run `bd init`.

## Where it stands

Works: checking a page with Desk View, all of Chapter 0 and Chapter 1 of the algebra lessons, legal rewrites, My week.

Not tried yet: real webcams and iPhones, Intel Macs, and somebody new following the setup guide from the start. The IT and senior roles have been started. The orchestrator hasn't, so the lead still does its job. Chapters 2 to 20 are listed in the menu and have no lessons yet.
