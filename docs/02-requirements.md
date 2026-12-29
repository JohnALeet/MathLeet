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
- REQ-119 A student who asks gets one question at a time about their own problem, three at most, and the first move only on request. Never while a line needs another look, and never the answer. Test: Stuck.test_blank_page, Stuck.test_what_may_be_asked, Stuck.test_queue. By hand: COACH.md, Stuck
- REQ-120 After a finished problem the check page may offer one closed question for looking back. It isn't spoken and delays nothing. Test: Stuck.test_look_back
- REQ-121 My week counts what the next tap on a stuck problem showed, and doesn't say that the help was the reason. No tap within a day is not a failure. Test: Stuck.test_counts, Stuck.test_same_page_again
- REQ-109 A page photo is deleted as soon as it has been read. The server lets go of its copy then too. Only a small gray copy of the last page stays, to find new writing, until the camera or the session ends. Test: Server.test_server, Progress.test_replaced_photo, Tap.test_gray_copy_goes. By hand: COACH.md, Seeing the page. Open: what Claude Code itself keeps, mr-ejl
- REQ-117 A gesture with no sheet of paper in view saves no picture, and the window asks for the page. Test: Tap.test_no_paper. By hand: with a real shirt, desk and page
- REQ-118 The student chooses how to ask the desk camera for a check: double tap (default, with an optional raised palm), raised palm only, or Space only after clicking the window. Test: Tap.test_trigger, Server.test_server. By hand: Ava’s greeting, the camera window and the Space bar on a Mac
- REQ-124 Fingers on the trackpad, a mouse or the keyboard are not taken for a double tap. Test: RealDesk.test_trackpad_is_no_tap, RealDesk.test_tap_right_after_the_trackpad. By hand: with a real trackpad
- REQ-125 Under each written line the check page shows what changed since the line above, in the color it has in the line, and the identity it uses, with the part each piece plays. The lines stay as written, the change is never judged there, and a line that doesn't hold names no identity. Test: Changes.test_between, Changes.test_page, Changes.test_no_rule_on_a_mistake
- REQ-122 While the student works, the voice says nothing about where the page lies. The window may show it, and a gesture that can't be read says why. Test: RealDesk.test_no_page_advice_while_working
- REQ-123 When a hand has worked on the page for a while and left it, and there is new writing, the coach may read ahead. Nothing is said, shown, judged or counted until the student asks, and the picture is removed once it is read. Test: RealDesk.test_read_ahead, RealDesk.test_read_ahead_waits_for_the_hand, RealDesk.test_no_picture_without_writing, Progress.test_read_ahead_steps. By hand: that it makes an answer faster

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
- REQ-213 At most one exam or contest problem of a lesson has "Think it through": four questions about that very problem, from understanding it to looking back, each with one way to answer that opens on its own. Test: Stuck.test_lesson_part. By hand: the lead reads each one
- REQ-212 A lesson can end with a short, closed part that teaches how to read its claim in Lean, with one word to fill in. It counts for nothing, says whether Lean checked it, and a claim that Lean refuses doesn't build. Test: SectionLean.test_render, SectionLean.test_error
- REQ-211 No explanation or problem is taken from the book. By hand: whoever writes the lesson

## 3. My week
- REQ-301 The slips of the last 7 days are grouped by kind, most frequent first, each counted once. Test: MyWeek.test_grouping, MyWeek.test_page_first_logged_later
- REQ-302 Each slip gets three new problems: with the spot marked, alone, and again at least 3 days later. Test: MyWeek.test_stages, MyWeek.test_rewrites. By hand: a real double tap on a paper problem, and problems written by Claude
- REQ-303 A slip counts as fixed after the third one is right. A wrong answer goes back one stage. Test: MyWeek.test_stages, MyWeek.test_going_back

## 4. Lessons, pages and progress
- REQ-401 A topic typed into the menu becomes a lesson plan: an overview if it is broad, steps if it is narrow. Test: Progress.test_plans, Server.test_server, Server.test_damaged_study_requests
- REQ-402 A page refuses to build when a step changes something without showing it. Test: Pages.test_facet_refuses
- REQ-403 Progress is worked out from saved answers, never typed in. Test: Progress.test_xp, Progress.test_solved_once, Progress.test_interrupted_done, Pages.test_drill_keeps_unsaved_reps, Pages.test_lesson_retries_unsaved_answer
- REQ-404 Each Monday there is a quiz made from the week's misses. Test: Pages.test_weekly_quiz
- REQ-405 Pages work at 390 px wide without sideways scrolling. By hand: in a browser
- REQ-406 What to study next shows an equation and a picture of the idea, with numbers of their own, and one piece that is gold in both. An idea without a match gets no picture. Test: Ideas.test_numbers, Ideas.test_shown, Ideas.test_match, Ideas.test_suggestions
- REQ-407 MathLeet opens from the Dock or Spotlight, without a terminal, and what it started stops with it. Only the student's own click on Start opens a session, which turns the camera on. Test: Server.test_old_address, Server.test_session_from_the_menu, Server.test_app_and_session_share_a_server. By hand: `make app`, open it, press Start
- REQ-408 All pages share one look from `home/theme.css`, light and dark: type, space, hairlines and one ink. Every page has the mark and the way around at the top, one large title, open sections divided by a hairline, and one ink button. The Cathedral and the ten fingers are always night, with the same type and buttons; gold in the Cathedral is only for what work has lit. Test: Look.test_theme_everywhere. By hand: in a browser
- REQ-409 One field on the menu finds every tool, lesson, equation, sign, word and command, and asks for a lesson when nothing fits. ⌘K goes there from every tab. What is found can be pinned. Test: Look.test_finder
- REQ-410 The last explained problem is live on the menu: a piece, its word and its place in the picture light up together. What a closed step works out stays out. Test: Look.test_last_problem
- REQ-411 An equation can be rearranged by hand. Each move does the same to both sides, is written down with its reason, and names what may not be 0. Test: Look.test_moves_keep_the_answers. By hand: dragging with a mouse and a finger
- REQ-412 The look is calm at first sight and rewards a closer one. Fine details are true mathematics, never decoration alone, and nobody needs them to use the app. The icon and the mark on every page are one curve, y = 2x² − x⁴. Beside a page's title stands a small drawing from `home/figures.py`, worked out from its own rule, which says what it is when pointed at. Test: Look.test_mark, Look.test_figures. By hand: `make app`, and point at the name on the menu
- REQ-413 The menu has four places: Learn, Practice, Look up and Me. Its first screen has one ink button, one field, and Today: at most one thing each to fix, learn, connect and remember, and nothing that has nothing to offer. What was done today is worked out from saved answers, and the line under Today takes the ink by that part. Older addresses still lead to the right place. Test: Connect.test_done_today, Connect.test_places, Pages.test_flashcard_review_target. By hand: in a browser
- REQ-414 When every line of a problem holds, the live screen offers one question about how two of its ideas belong together. Never while a line is open, never aloud, and nothing if the problem's formulas aren't known. Test: Connect.test_offered_after_it_holds, Connect.test_about. By hand: a real double tap
- REQ-415 They explain first, then compare with an answer, and say themselves whether the link was there. Nothing grades it. What was missing comes back the next day, what was there after 3, 7, 21 and 60 days, with what they said before. Every link in the library has its question and answer. Test: Connect.test_every_link, Connect.test_coming_back, Connect.test_server
- REQ-416 The web of formulas shows every link as a hairline. A thread takes the ink only when they could explain it, never from right answers. Test: Connect.test_web
- REQ-417 Every formula says what it is built from, what it leads to, what it connects to and why, and what it is easily confused with, with a way to tell them apart. Test: Connect.test_kin. By hand: in a browser

## 5. Privacy and safety
- REQ-501 The study version has no game in it. What is made there reaches the game version by merging, never the other way. By hand: docs/MERGE.md
- REQ-502 The server answers this Mac only, and refuses changes that another web page sends. Test: Server.test_server
- REQ-503 Another company's model may get lessons from `algebra/sections`, the rules for lessons and the brief on a lesson's task, and nothing from `data/`. Test: Kiro.test_limits
- REQ-504 Students are told that page photos go to Claude to be read. By hand: docs/SETUP.md, Privacy
- REQ-505 No text for students jokes about them, or about a mistake. By hand: COACH.md, Tone
