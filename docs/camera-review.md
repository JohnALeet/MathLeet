# Where a real desk tap can still be lost (REQ-101, REQ-102, REQ-117)

Try these on the Mac, most important first. The recordings start **after** Vision has found
fingertips. Replaying them cannot test the camera, exposure or the quick paper check.

1. **Shadow before recognition.** `watchForTap` calls `looksLikePaper` when a touch is proposed and
   again when it is returned. Move the notebook from light into shade, then tap before the
   background finder has learned the new position. Check whether a gesture ever reaches the decision
   log.
2. **A hand hides the first or second touch.** The live path drops fingertips at confidence 0.35 or
   lower. Cross the resting hand over the tapping hand; then try a tap near the bottom of the
   picture with the wrist out of view. Check for missing tips or a switch between hands in the
   numeric trace.
3. **No safe outline in any frame.** Try faint pencil on cream paper, a curled leaf with a hand over
   the gutter, then glare across the outer edge. Tap each leaf. Inspect the full JPEG, close-up and
   gray page copy for lost strokes and background. If a face overlaps the page, refusal is safer
   than guessing a crop.
4. **Frames missed during a quick tap.** Vision may not sample the lift between touches. A gap over
   half a second resets tracking. Try a quick tap while the Mac is busy, then the same tap slowly;
   compare frame times near the lift.
5. **The wrong hand posture.** Pointing uses the median finger reach over 1.5 seconds. Write with a
   pen and immediately tap with the index finger, then try after setting the pen down. Two fingers
   together or a very shallow lift may still look like ordinary writing.
6. **Page or camera turned.** A stale page orientation can make the expected lift point the wrong
   way. Rotate the notebook and tap at once; repeat on a sideways webcam and a phone, including in
   the upper half of the frame.
7. **A second request too soon.** The detector has a two-second quiet period and stops watching
   while a photo is being checked. Tap again at the same spot while the first photo is pending, then
   once more when the camera is ready. Count photos and refusals separately.

For each refusal, compare `refused.txt` with what the window tells the student. Remove the notebook
and repeat against a bare desk and a printed shirt: no JPEG, close-up or new gray copy should
appear. Use disposable math and keep real camera images out of git.
