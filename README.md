# MathLeet

A calm study aid for people who do math on paper. Write as usual, and double tap the page when you want a check. The camera takes a picture, Claude reads it, and you hear which line to look at again. It names the line, not the mistake, and gives a hint only when you ask.

![The menu: the last problem, and twenty-one subjects, each with a small drawing of its own math. Physics is pointed at, and what it is built on is lit](docs/menu.png)

## What it does

- **Checks your steps.** Fix a line, double tap again, and it checks again.
- **Asks how ideas belong together.** When every line holds, you get one question about two ideas. You explain, compare, and decide for yourself whether you had it.
- **Brings your slips back** as new problems, and once a week as a quiz.
- **Shows how math is built.** Twenty-one subjects, from algebra to physics and machine learning. Each topic says what it needs, why, and whether you are ready. A slip can be traced back to the piece that is missing.
- **Prints flashcards,** front and back, from what you have worked on.
- **Teaches.** There are 98 algebra lessons, or name any topic and get a lesson on it.

![Calculus 3: every topic is a button with a small drawing of its idea and one sentence about it](docs/subject.png)

![A checked problem: line 1 holds, line 2 needs another look](docs/check.png)

![Two formulas and one question about how they belong together](docs/connect.png)

*The pictures show made-up work.*

## Run it

You need a Mac with macOS 14 or newer, Apple's command line tools, and [Claude Code](https://claude.com/claude-code).

    make           # the menu opens, and Claude starts in Terminal
    make app       # or: puts MathLeet in your Applications folder

[The setup guide](docs/SETUP.md) goes through it step by step. The [`game`](../../tree/game) branch adds *Great Minds*, a game you play by doing problems.

## Good to know

- **It's a prototype.** Only its maker has used it so far, and how well it reads real handwriting hasn't been measured.
- **Privacy:** page photos go to Claude to be read, also now and then when you pause while the camera is on. Your work stays in `data/` on your Mac. [Details](docs/SETUP.md#privacy)
- **It's built by several AI agents** that share one task list and check each other's work. [Who does what](docs/roles/README.md) · [Requirements](docs/02-requirements.md)
