# Set up and use Math_Reps

You work on paper, as usual. When you want a check, you double tap the page with a finger. A camera takes one picture, Claude reads it, and the screen shows each line you wrote and which one to look at again. You get a hint before you get an answer.

It also has algebra lessons, short practice sets, and new problems made from your own slips.

## What you need

- A Mac with macOS 14 or newer.
- Apple's command line tools. They include Python 3 and the Swift compiler.
- [Claude Code](https://claude.com/claude-code), signed in to an account that can use it, and an internet connection.
- A camera that can see your page. Desk View, a webcam or an iPhone near the Mac can do it. Without one, you can use photos from any phone.

Optional: Lean, which checks the logic on some pages. Without it, those pages say "not checked".

**What has been tried:** a Mac with Apple silicon, macOS 26 and Desk View. Webcams and iPhones have only been tested with saved pictures. Older versions of macOS and Intel Macs have not been tried yet. The programs can be compiled for them, but following a finger may be too slow on an older Mac. If double taps are missed there, use photos.

## Set it up

1. Open Terminal. Type `xcode-select --install` and follow the window. If it says the tools are already installed, go on.
2. Install Claude Code from the link above. Type `claude` once, sign in, then type `/exit`.
3. Put the Math_Reps folder where you want to keep it. In Terminal, type `cd`, a space, drag the folder in, and press Return.
4. Type `make build`. It builds three small programs, which takes a little while the first time.
5. Type `make`. The home page opens in its own window, and Claude starts in Terminal.

The first time, Claude Code asks whether you trust the folder, and asks before it runs commands. Read each question, then allow it if it fits what you asked for. The Mac also asks whether Terminal may use the camera. Say yes.

## Place the camera

- **Desk View:** keep the lid open and put the page in front of the Mac.
- **A webcam or iPhone:** put it beside the page or across from it, about 40 cm up, tilted down so the whole page is in the picture. Not straight above, because taps are hard to see from there. The picture is turned the right way by itself.
- **Which one is used:** Desk View first, or else the only webcam. To choose another, open Settings on the home page. An iPhone, or the camera that faces you, is used only if you choose it. A new choice counts the next time the camera starts.

Good light and dark ink help.

## Your first problem

1. Write this on a blank page, one line under the other, with the mistake in it:

   ```
   2x + 6 = 14
   2x = 20
   x = 10
   ```
2. Type `make`, if it isn't running. A camera window opens. Your whole page should be in it.
3. Double tap the page with your finger, not with the pen. Then move your hand away.
4. A window shows your photo, then each line as it is checked. It should tell you to look at line 2 again.
5. Fix the line on paper. Double tap again.

Every double tap is a new check. Stuck? Press **Get a hint** on the screen. To get the answer for one line, double tap, slide along the line, and hold still.

In Settings, "How much help" goes from 1, only whether you are on track, to 4, which explains the idea. It starts at 2, which names the line.

**With a photo instead:** get the photo onto the Mac. Type `check this photo` to Claude, drag the file into Terminal, and press Return.

To stop, close the camera window and type `/exit`. Next time, open Terminal in the folder and type `make`.

## The Practice tab

- **Algebra Reps:** pick a chapter, then a section. A lesson shows worked examples, then you do the first line, then two lines, then whole problems. Chapter 0 (foundations) and Chapter 1 (linear equations and systems) are ready, with a short mixed set. For the others you can ask Claude to write the lesson.
- **Legal rewrites:** you see two lines and decide whether the second follows from the first, and by which rule.
- **My week:** the slips of your last 7 days, with new problems like them. Each comes three times, the last one at least 3 days later. It is empty until you have had something checked.

Type `/duck` to Claude to see every command.

## Privacy

- **Page photos go to Claude to be read.** So does what you type. Keep anything private off the page.
- Claude is told to delete each photo from the Mac once it has been read. One small gray picture of your last page stays in `data/`, so that new writing can be found. `bin/deskshot --new-page` deletes it.
- Your answers, mistakes, settings and pages are kept in `data/` on this Mac. There is no Math_Reps account or server. Claude reads what it needs from there to coach you, such as your recent mistakes and where you stopped.
- **Claude Code keeps its own history of your conversations on this Mac**, outside this folder, in `~/.claude/projects`. The page pictures it has read are in there too, also after the photo itself is deleted. It clears old conversations by itself after a while.
- If you explain a step out loud, the sound is turned into text on this Mac. Only the text goes to Claude.
- **The second writer** is an optional tool for the people who write the lessons. It sends lessons, and the rules for writing them, to another company's model, which drafts new ones and reviews them. It never gets your photos, your work or anything in `data/`. You don't need it.

To erase your work, close the study tabs, quit Math_Reps, then delete the `data` folder (or the folder set by `MATHREPS_DATA`). Older quizzes and quizzes opened as files can also keep answers in your browser. In each browser profile you used, clear site data for the local Math_Reps addresses and any quiz files you opened. To erase the pictures too, delete this project's folder in `~/.claude/projects`. That removes your past conversations with Claude about it.

## When something doesn't work

| What you see | What to do |
|---|---|
| `make` says Claude Code isn't installed | Do step 2 of the setup, then open a new Terminal window. |
| The build stops with an error | Check that you have macOS 14 or newer. Do step 1 again, then type `make clean` and `make build`. `make clean` keeps your work. |
| Camera access is off | Open System Settings, Privacy & Security, Camera. Turn on Terminal, then quit Terminal and open it again. |
| No camera that can see the desk | Open the lid, or connect a webcam. `bin/deskshot --camera` lists what the Mac can see, without turning a camera on. |
| Taps are missed | Lift the finger clearly between the two taps. Move the camera to the side. Or click the camera window and press Space: it takes a photo after 3 seconds. |
| The page isn't found, or its top is cut off | Move the page fully into the picture and add light. Paper on a desk of another color is easiest. |
| The camera turned itself off | It stops after an hour without seeing a hand. Type `/desk` to Claude. |
| You closed the home page | Type `make home` in a second Terminal window, in the same folder. |
