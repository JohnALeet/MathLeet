# Requirements

One behavior each, and each can be checked alone. Tasks and tests cite the numbers. A number is never used again.
After each one: **Test** names the test that proves it, **By hand** what has to be looked at, **Open** the task that will build it. `tests/test.py Docs` checks that the tests named here exist.

## 1. Checking work on paper
- REQ-101 A double tap with a finger saves one picture of the page, turned upright. Test: Tap.test_tap, Tap.test_turned_page
- REQ-102 Writing, resting a hand or drumming fingers does not count as a double tap. Test: Tap.test_recorded_taps, Tap.test_recorded_posture
- REQ-103 A tap that slides on picks out part of the page, and that part gets the answer. Test: Tap.test_drag, Tap.test_recorded_drags
- REQ-104 Every double tap is a new check, also on the same spot and when no change was noticed. A hint comes only when the student asks for one. Test: Tap.test_always_checks, Progress.test_tap_steps
- REQ-105 The page is found on a desk of its own color, and the program says when the top may be missing. Test: Tap.test_same_color
- REQ-106 Desk View, a webcam or an iPhone can be the camera, and the student chooses which. Test: Tap.test_webcam, Tap.test_choose_camera. By hand: with real ones, mr-dqr
- REQ-107 The live screen shows the photo at once, then each line as it is settled. Test: Progress.test_tap_steps. By hand: with a real double tap, mr-uph
- REQ-108 Feedback names the line to recheck, and says no more than the chosen level allows. By hand: COACH.md, Feedback level
- REQ-110 A symbol that can't be read is asked about by line, and its line stays unjudged: not right, not wrong, and not in the quiz. Test: Progress.test_unclear_symbol. By hand: with real handwriting
- REQ-109 A page photo is deleted as soon as it has been read. Only a small gray copy of the last page stays, to find new writing. By hand: COACH.md, Seeing the page. Open: what Claude Code itself keeps, mr-ejl
- REQ-111 A ? beside a line gets one hint about that line as it reads now, and another ? gets the next one. A line that holds gets "it holds", or a hint for the next step. A ? beside the problem gets a hint for the start. A mark is used up only once it was answered. Test: Marks.test_hints, Marks.test_hint_belongs_to_its_line, Marks.test_refused
- REQ-112 "next" on the page gets a new problem read out, from the student's own slips first. "again" repeats the last words, slower. Test: Marks.test_next_and_again, NextProblem.test_order
- REQ-113 What was copied down is compared with the problem that was read out. Test: Marks.test_copied. By hand: with a real page
- REQ-114 Every problem in the bank has one right answer, checked with numbers, and is worded to be heard. Test: NextProblem.test_bank
- REQ-115 Ava says at once that a tap was seen, in varied words, unless the voice is off. By hand: with a real tap
- REQ-116 A problem sheet can be printed before a session. Test: NextProblem.test_sheet

## 2. Algebra Reps
- REQ-201 The Practice tab lists every chapter and section, with progress, and each section opens its lesson or asks for it. Test: Progress.test_algebra_sections, Server.test_server
- REQ-202 A lesson says why it is useful with at least three real cases, and what you would be stuck on without it. Test: Progress.test_algebra_sections
- REQ-203 A lesson shows which pieces give which other piece, and how the section is related to others. Test: Progress.test_algebra_sections
- REQ-204 In a worked example each step changes one thing. The piece that changes has one color in both lines, and the reason is given. Test: Progress.test_algebra_sections
- REQ-205 Every line of an example and a rep is checked with numbers against the line before. Test: Progress.test_algebra_lines
- REQ-206 Starting reps ask for the first line only, then two lines, then the whole problem. By hand: open a lesson
- REQ-207 Legal rewrites show two lines and ask whether the second is allowed, and by which rule. Test: Rewrites.test_every_kind, Rewrites.test_route
- REQ-208 Paper problems go from easy to contest level, with hints before the answer. Test: Progress.test_algebra_sections
- REQ-209 A skill is mastered after three different problems right, one of them on paper, one 3 days after the first, the method picked first, and the last three right. Test: Progress.test_mastery. Open: is explaining it needed too, mr-c7n
- REQ-210 A chapter ends with a mixed set, in a new order each time, where the student chooses the way to go first. Test: Progress.test_algebra_sections
- REQ-211 No explanation or problem is taken from the book. By hand: whoever writes the lesson

## 3. My week
- REQ-301 The slips of the last 7 days are grouped by kind, most frequent first, each counted once. Test: MyWeek.test_grouping, MyWeek.test_page_first_logged_later
- REQ-302 Each slip gets three new problems: with the spot marked, alone, and again at least 3 days later. Test: MyWeek.test_stages, MyWeek.test_rewrites. By hand: a real double tap on a paper problem, and problems written by Claude
- REQ-303 A slip counts as fixed after the third one is right. A wrong answer goes back one stage. Test: MyWeek.test_stages, MyWeek.test_going_back

## 4. Lessons, pages and progress
- REQ-401 A topic typed into the menu becomes a lesson plan: an overview if it is broad, steps if it is narrow. Test: Progress.test_plans, Server.test_server
- REQ-402 A page refuses to build when a step changes something without showing it. Test: Pages.test_facet_refuses
- REQ-403 Progress is worked out from saved answers, never typed in. Test: Progress.test_xp, Progress.test_solved_once
- REQ-404 Each Monday there is a quiz made from the week's misses. Test: Pages.test_weekly_quiz
- REQ-405 Pages work at 390 px wide without sideways scrolling. By hand: in a browser

## 5. Privacy and safety
- REQ-501 The study version has no game in it. What is made there reaches the game version by merging, never the other way. By hand: docs/MERGE.md
- REQ-502 The server answers this Mac only, and refuses changes that another web page sends. Test: Server.test_server
- REQ-503 Another company's model may get lessons from `algebra/sections`, the rules for lessons and the brief on a lesson's task, and nothing from `data/`. Test: Kiro.test_limits
- REQ-504 Students are told that page photos go to Claude to be read. By hand: docs/SETUP.md, Privacy
- REQ-505 No text for students jokes about them, or about a mistake. By hand: COACH.md, Tone
