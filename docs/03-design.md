# Design

Everything runs on this Mac except Claude, which reads photos and writes lessons.

| Part | Where | Job |
|---|---|---|
| Camera | `camera/`, builds `bin/deskshot` | finds the page and the gestures, saves a picture |
| Fast check | `app/quick.py`, rules in `app/quick.md` | a waiting Claude checks a double tap in one round, and hands the rest to the coach |
| Live check | `app/tap.py`, `facet/waiting.html` | shows each line as Claude settles it |
| Pages | `facet/`, `modes/`, `quiz/`, `drill/`, `plan/` | a JSON file goes in, a checked HTML page comes out |
| Algebra Reps | `algebra/` | `lines.py` checks lines with numbers, `section.py` checks a lesson, `rewrites.py` makes legal rewrites |
| Flashcards | `cards/`, builds `bin/cardpress` | `deck.py` works the deck out from saved work, `sheet.html` lays it out for paper, WebKit draws the PDF without a window |
| Server | `app/server.py` | pages, saved answers, 127.0.0.1 only |
| App | `launcher/`, `make app` | the MathLeet app: starts the server, shows the menu in the window of `facet/window/`, brings the server back if it stops |
| Subjects | `subjects/`, `home/subjects.py` | the map, what each topic needs, how ready the student is, the quick look |
| Tracing slips | `home/trace_slips.py`, `log/mistakes.py block` | the block behind several slips, the way back to it, and what happened after a rebuild |
| Menu | `home/` | the front page, XP and mastery (`xp.py`), memory (`study.py`) |
| Queue | `plan/ask.py` | what the student asks for in the menu, on its way to Claude and back |

**How ready somebody is for a topic** (`home/subjects.py`, REQ-419)
- A right problem on paper is 2 points. A right quiz or lesson answer, a rep from memory and an explained link are 1, a quick look ½. The same problem counts once. After 30 days half is left, after 180 a quarter.
- **Shown** is 3 points with at least one solved problem. What a shown topic is built on was used in it, which counts as a little evidence.
- A **slip** is a miss, or a logged mistake that isn't fixed, from the last 90 days. Two different right answers close it, or one for a quick look. Slips with signs, arithmetic, copying or notation don't count against a topic. One open slip means "look at this", two if the topic is shown.
- For a topic, the first of these that fits: it is shown. The nearest slip in what it needs, and in what that needs, up to what they have shown: look at that first. A slip in the topic itself. At least two thirds of its needs shown: ready. A little evidence for every need: worth a try. For some: partly seen. For none: not seen yet.
- A lesson from a book chapter with several topics counts as shown only for a topic it names.

**Rules that hold everywhere**
- The builder refuses bad content. Fix the content, never the check.
- Results are saved files in `data/`. Progress is worked out from them, so there is one truth.
- Two programs may write the same file: take the lock, or read it again just before saving.
- No new dependencies. Python's own library, plain HTML and JavaScript, Swift for the camera.
- Python changes need a server restart. HTML and JS files are read each time.
- Each file's format is described at its top. Describe it there, not here.
