# Who does what

Each agent has one job, one place to write, and one boss. The chain is made by **forking**: a new role starts as a copy of the one before it, with everything that one learned, and gets a narrower job. Workers start fresh on purpose: they get `docs/WORKER.md` and one task, not the history.

    IT engineer  →  Senior engineer  →  Orchestration engineer  →  Workers (fresh, one task each)

| Role | Start it | Owns | Never touches | Asks |
|---|---|---|---|---|
| Direction | John | what gets built, `02-requirements.md`, the last word | | |
| Coach | `make` | helping John with math, the camera, lessons | the app: it only notes what John asks for | John |
| Lead | `claude` in the project folder | the app, merging, the final look at the result | the desk camera, a worker's files while it works | John |
| IT engineer | `make it` | the machine: disk, tools, versions, `org/SYSTEM.md` | project code | John |
| Senior engineer | `make senior`, a fork of IT | `docs/`, the task graph, tasks that are unclear | the machine, feature code | John |
| Orchestration engineer | `make orchestrator`, a fork of the senior | starting workers, reviewing and merging (`docs/MERGE.md`) | feature code | senior |
| Worker | `make helper NAME=...`, or started by the orchestrator | exactly one task, in its own copy | everything else | writes on its task |
| Lesson writer and second reader | `algebra/kiro.py write 1.3`, `review 1.2`: GPT 6.2 Astra through Kiro | drafts of lessons, and findings on finished ones | code, `data/`, the final say | lead |

An empty chair's work falls to the lead.

## Problems go up, not sideways
| What happens | Who solves it | How it gets there |
|---|---|---|
| A worker is stuck, or its task is unclear | senior | one line on the task, then the worker stops |
| A tool, an update or disk space is needed | IT | `bd create "..." -l for-it`; the asking task waits for it |
| A merge conflict, or a worker that goes in circles | orchestrator | the task's notes |
| Requirements contradict each other, or the direction changes | John | `bd create "..." -l needs-john` |

Agents don't message each other. They read the task graph and write back to it.

## Rules for the chain
- Fork from a clean point: when the parent has just finished something, not in the middle of a hard bug. Mistakes are inherited too.
- Anything that must be known tomorrow goes into a file today. Long sessions get shortened and forget.
- Running a command again goes back to the same session. `app/org.sh new ROLE` makes a new one from its parent as it is now.
- **Adding workers:** one, then two. Three to five only after two have worked a full day without anybody repairing something.
- **No unattended loops that skip permission questions** on this Mac: it holds private work.
