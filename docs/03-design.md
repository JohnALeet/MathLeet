# Design

Everything runs on this Mac except Claude, which reads photos and writes lessons.

| Part | Where | Job |
|---|---|---|
| Camera | `camera/`, builds `bin/deskshot` | finds the page and the gestures, saves a picture |
| Live check | `app/tap.py`, `facet/waiting.html` | shows each line as Claude settles it |
| Pages | `facet/`, `modes/`, `quiz/`, `drill/`, `plan/` | a JSON file goes in, a checked HTML page comes out |
| Algebra Reps | `algebra/` | `lines.py` checks lines with numbers, `section.py` checks a lesson, `rewrites.py` makes legal rewrites |
| Server | `app/server.py` | pages, saved answers, 127.0.0.1 only |
| App | `launcher/`, `make app` | the MathLeet app: starts the server, shows the menu in the window of `facet/window/`, brings the server back if it stops |
| Menu | `home/` | the front page, XP and mastery (`xp.py`), memory (`study.py`) |
| Queue | `plan/ask.py` | what the student asks for in the menu, on its way to Claude and back |

**Rules that hold everywhere**
- The builder refuses bad content. Fix the content, never the check.
- Results are saved files in `data/`. Progress is worked out from them, so there is one truth.
- Two programs may write the same file: take the lock, or read it again just before saving.
- No new dependencies. Python's own library, plain HTML and JavaScript, Swift for the camera.
- Python changes need a server restart. HTML and JS files are read each time.
- Each file's format is described at its top. Describe it there, not here.
