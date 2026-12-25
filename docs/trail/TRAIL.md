# The Trail · owner proposal

A new student solves three problems on paper this week and leaves Great Minds closed. Ahmes still reaches starter level 2, gets his study gear, and has three paper-backed walks waiting alongside the welcome loan. If the student visits, Crooked Balance can come waddling up with one pan low. A win leaves Ahmes comparing his sandals with hinged boots: walk swiftly in them, or fold the soles to block a blow. At the shelter he puts his map away. **Done for now** ends the visit, even if another walk is waiting. Nothing expires.

**Try [the walkthrough](trail.html).** This invented returning save opens just before Crooked Balance. Compare the boots, try either answer at the ferry, then walk to the shelter. The real paper coach stays unchanged. The preview reads no records and resets on reload.

### What pays, and when

- Each distinct result in `xp.py`’s `finds` banks one leg, one Fine-or-better piece and **20 starter XP**, including with the game closed. Keep solve/fix keys; resolve quiz IDs against the saved question. Freeze task kind, normalized problem and prompt at credit; include the worked lines for a find-the-slip question and answer content where it defines the task. Ignore file names, option order and attempt times. Two different prompts about the same expression are different questions. If the source is missing, hold the raw receipt for reconciliation rather than minting a new identity from its timestamp. A repeat can still earn existing *study* XP, but never a second result chest, leg or direct starter XP. Existing study-rank entitlements remain separate. Memory reps and game answers fund nothing. Keep Rare-or-better study-level chests separately; keep team heals and overnight rest.
- Snapshot the item level and random seeds after credit. Settle rank gear first, then the result piece, favoring never-filled slots. Worn luck improves paper quality only. Every third result may substitute a reed pen (+4 on quick ideas) or cord (+5 on deep ideas) with the same weapon stats. One award, original weapon kept; doing nothing keeps the default.
- One welcome leg per new student save (not per starter selection, browser or device) uses loan gear: no permanent loot, XP or collection credit. Each leg starts rested and resolves **three attempts**, not three wins. Count attempts across legs, including welcome and losses. Draw ordinary faces uniformly. At every fifth attempt use Great strength; every tenth replaces it with a boss. Never show odds, droughts or possible finds before a fight.

|Victory|Drop|Starter XP|
|---|---|---:|
|Ordinary|20%, Common|2|
|Great|60%; of drops, ¾ Common, ¼ Fine|3|
|Boss|Always one Common signature, no second roll|4|

After five dry wins, the next win drops; losses leave that count alone. Non-boss drops favor the enemy’s slot two-thirds of the time. Bosses rotate: **Crooked Balance** drops hinged boots (speed or block); **Cancel Moth**, a fan (opening shot or first-hit protection); **Converse Heron**, a veil (native or opponent’s duel field). Show quality by word and color. Keep wearing the old piece if preferred.

Terrain starts at 1. A win raises it by 1, capped at 15. A loss lowers it by 4, floored at 1; refill energy and keep every find. Use existing combat at terrain depth, Great/boss ×1.6 energy and ×1.25 power before rounding. Each face changes a blow in one specified way; the Balance can carry damage from one reply to the next. New gear affects later legs. Level-up refills energy and shows power +2, maximum energy +12, guard +1. Starter level cost changes from round(60L¹·⁴) to 60L; cap stays 60.

### What changes for students

Mean starter level, **today → Trail**, taking every funded outing. Last column: week 12 without opening the game.

|Distinct paper solves/week|Week 1|Week 4|Week 12|Closed|
|---|---|---|---|---|
|Light · 3|2→2|3→3|5→6|1→5|
|Steady · 10|3→3|5→6|8→10|1→9|
|Heavy · 25|4→5|7→9|11→16|1→14|

At week 12, permanent mob pieces average **22.09→29.65**, **72.54→109.47**, **180.87→293.35** respectively. Result chests average **3.43×, 3.29×, 3.16×** the existing gear score of *all drops from their leg combined*, excluding rank pieces. A lucky leg can still win. A flat Fine floor failed a level-60 footwear stress check (23.65 chest versus 42.49 leg bound). Raise the paper quality floor by slot and level using [the checked table](treasure.json); leave fight drops alone.

[Simulation](sim.js): 2,000 paired seeds per rate, 9.56 seconds. Fresh Ahmes, distinct same-skill solves across five weekdays, immediate chests, default fits and modes, fill empty slots only; no duels or salvage. Both get an initial outing plus one per solve; today voluntarily leave at the first fork or loss. These are scenarios, not observed habits. [All assumptions](../work/design2/lead/method.md) · [all checkpoints](../work/design2/lead/results.txt).

### If approved: independently testable steps

1. **Pay paper first** (`app/server.py` and the chest list in `home/minds.html`; largest change). Reconcile saved work in order on study save, recover missed keys on startup. Back up old saves; retain XP, gear, worn slots, team, wins, pending guests/chests, paused progress and legacy salvage value. Backfill leg/XP once per distinct historical result; honor every pre-migration chest entitlement, including unopened daily quiz repeats, exactly once without duplicating pieces. In that transaction mark every raw find alias, including repeat-quiz timestamps, handled in `opened`; switch the old chest button to read the saved award, never roll it. Ship paper delivery without a Trail screen. Test opening twice, migration twice, and identical study summaries with game disabled.
2. **Test combat without a screen** (`home/gear.js`, [bestiary](bestiary.json), treasure table). Give the rules a standalone invented ticket and loadout: it must return three outcomes and the same item IDs on replay, without a ledger or UI. For live integration only: under the save lock, compare revisions and atomically replace spent key, outcomes, item IDs, XP, terrain and drought together. Request the specific leg key: a stale tab must never spend the next waiting leg. Reveal only the acknowledged report. The current page’s `save()` can return true after a network failure; that is not an acknowledgement. Retry reads the saved report. Test disconnect, restart and simultaneous tabs; disable old unlimited payouts. Use the funding key and crossing index as the permanent mob-drop ID, never a browser-generated award.
3. **Show one walk** (`home/minds.html`): the page can ship for owner review with a fixed report and no save endpoint. Accept it when retry, skip and quiet exit work at both widths without changing the fixture. For live play, render the same report format: static report or short animation, optional fork, stop. Group spares by kind; pin favorites, never auto-dismantle. At each new study level reserve an unowned thinker while any remain. A correct duel answer can advance the conversation to recruitment; leaving or missing keeps the invitation. No extra duel XP or chest. Replace the old unconditional welcome guest, raw-find invitations and road-visitor queue for new saves; the loan is their only free outing. Honor already-reserved guests on migrated saves. New spare gear gives no salvage XP. Practice pays nothing. A miss in fork, hall or duel changes no resources: name a next step, allow retry or exit. No available leg: “Your starter is resting. Everything is kept.”

**Decisions.** Approve the paper quality guard? **Yes:** it protects students who never play. Use Great strength for bosses? **Yes:** in matched test fights, heavier tuning cut wins from 894 to 168 per 2,000. Keep the shelter exit even for a large backlog? **Yes:** never start another leg automatically or display a debt. No timers, streaks, purchases or reminders. Keep Trail rewards, counts and invitations off the paper check and quiz screens; do not suggest quicker tasks. See the [student-side check](guardian.md) for the remaining pace trade-off.

[Phone and desktop screenshots](shots/). No production changes proposed for `home/xp.py`.
