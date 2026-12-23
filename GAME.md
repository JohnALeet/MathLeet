# Great Minds: the game version

This branch is Math_Reps with a game built in. Everything the study version does is here too. The [README](README.md) describes that, and how the agents work.

**Resting for now.** Work goes into the study version until the helper does its job properly. Finished work from there is merged into this branch, never the other way round.

## How it plays

- **Choose a starter.** Twelve founders of mathematics, from Ahmes and Thales to Archimedes and Descartes.
- **Your starter explores by itself** and meets the slips everybody makes. It fights them and finds gear.
- **Gear** goes in nine places, from helmet to shield, and comes in five qualities, from Common to Legendary. Better ones are rarer.
- **The named thinkers are the big duels.** Mathematicians, physicists, chemists and logicians. You out-argue them by answering questions: win a good chest, or win them over to your team.
- **Real work is the fuel.** Each problem, fix or quiz answer you get right gives your team energy. A tired team needs a real problem, not more clicking.

## What this branch adds

| File | What |
|---|---|
| `home/minds.html` | the page, and everything you see |
| `home/gear.js` | the rules: starters, gear, slips, and the fights that run by themselves |
| `home/questions.js` | the questions in a duel, made with fresh numbers each time |
| `home/people.js` | more about each person than in the study version |
| `home/home.html`, `app/server.py`, `tests/test.py` | small additions, so that the game opens from the menu and is tested |

Start it like the other version: `make`, then choose Great Minds in the menu.
