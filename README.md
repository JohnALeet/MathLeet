# MathLeet

A calm study aid for people who do math on paper. You write as usual. When you want a check, you double tap the page with a finger. The camera takes a picture, Claude reads it, and you hear and see which line to look at again. Finding out what went wrong stays with you, and a hint comes only when you ask for one.

![The menu: the last problem you worked on, a search field, and the same problem live, with its formula and its graph](docs/menu.png)

## How a check works

1. **Write** the problem and your steps on paper.
2. **Double tap** the page.
3. **Hear where to look:** "Line one holds. Take another look at line two." It names the line, not the mistake. You choose how much it says, from 1 to 4.
4. **Fix the line and double tap again.** Every double tap is a new check.
5. **Stuck?** Ask for a hint, mildest first. For the answer to one line, double tap, slide along the line, and hold still.

Until you ask, it stays quiet. If it can't read a symbol, it asks you instead of guessing. You can also hold up an open palm or press Space instead of tapping.

![A checked problem: line 1 holds, line 2 needs another look, and the piece where it breaks down is boxed](docs/check.png)

## What else is in it

- **Algebra lessons:** 98 lessons in 21 chapters. In the worked examples, every change has a color and a reason.
- **Study anything:** type a topic, and get a map of it or a lesson in small steps.
- **My week:** your recent slips come back as new problems, three times each.
- **Legal rewrites:** two lines of algebra. Is the second one allowed, and which rule says so?
- **Rearrange an equation:** drag a term across the equals sign, and see why the move is allowed.
- **Search:** ⌘K finds every tool, lesson, equation, sign and word.
- **I’m stuck:** one question about your own problem to get you going, never the answer.

![A lesson from Algebra Reps, with its sections and what the idea is good for](docs/lesson.png)

**The look** is quiet, and it rewards a closer one. The M is a real curve, y = 2x² − x⁴. Point at it, or at the small drawing beside a page's title, and it tells you something true.

![Fourteen small line drawings, each a piece of mathematics with one sentence about it](docs/drawings.png)

*The pictures show made-up work.*

## Run it

You need a Mac with macOS 14 or newer, Apple's command line tools, and [Claude Code](https://claude.com/claude-code).

    make           # the menu opens, and Claude starts in Terminal
    make app       # or: puts MathLeet in your Applications folder
    make test      # all tests, without a camera (about 15 minutes)

[docs/SETUP.md](docs/SETUP.md) goes through it step by step: the camera, a first problem, and what to do when something doesn't work.

There are two versions. [`main`](../../tree/main) is the study aid alone. [`game`](../../tree/game) is the same with *Great Minds* built in, a game you play by doing problems.

## Where it stands

A working prototype on one Mac. **No student other than its maker has used it yet.**

- A check took about half a minute, in only five timed checks (25 to 61 seconds).
- Not tested yet: how often it reads real handwriting right, real webcams and phones, and Intel Macs.
- The line checker accepts a few wrong steps, such as $\sin(x)^2 \to \sin(x^2)$.
- A second double tap within about two seconds of the first is ignored.

## Privacy

Page photos go to Claude to be read: one for each check, and now and then one when you pause after new writing, at most every 75 seconds. MathLeet removes each photo once it has been read, unless you ask to keep a session. Claude Code's own history on your Mac may still keep the pictures it read. Everything you make stays in `data/` on your Mac, and git ignores that folder. [More about privacy](docs/SETUP.md#privacy)

## Built by several AI agents

MathLeet is also an experiment in building software with several AI agents at once.

- **They share one task list,** [Beads](https://github.com/gastownhall/beads), instead of talking to each other. What one agent finishes is what the next one starts from.
- **Each worker gets one task** and its own copy of the code. Roles that need the whole picture start as a copy of an earlier agent's conversation.
- **No agent approves its own work.** Tests check it first, then another agent, then a person. Most lessons were drafted by a model from another company and reviewed by Claude.
- **Every behavior has a number** in the [requirements](docs/02-requirements.md), with the test that proves it.

[Who does what](docs/roles/README.md) · [How work is merged, and what went wrong](docs/MERGE.md) · [Design](docs/03-design.md) · [How the coach helps](COACH.md)
