# Opening a mode for the user's line

Follow COACH.md too, especially Modes.

1. Use the piece or line just dragged over, tapped or discussed. If there isn't one, run a check first. Say how you read it.
2. Pick the mode they asked for. If they didn't name one: an expression with known values is Collapse, a repeated or nested chunk is Substitute, "what does this mean" is Relate or Symbols, "how does this fit" is the floor plan.
3. Open it with `python3 app/server.py --open 'modes#...'`, in single quotes:
   - `modes#collapse=(p∧q)→¬r&p=T&q=F&r=T&ask=1` for logic (¬ ∧ ∨ → ↔, T, F) or `modes#collapse=2(x+1)^2-5&x=3` for arithmetic. Variables are single lowercase letters. `ask=1` makes them give each value first. Leave it off only at level 4 or when they ask to see it.
   - `modes#sub=(x+1)^2-5(x+1)+6` finds a repeated chunk. For anything else, such as an integral, write the steps yourself: `modes#sub&step=∫ 2x cos(x^2) dx~Look for a chunk whose derivative is there too.&step=∫ cos([x^2]) {2x dx}~...`. In a line, `[ ]` marks the chunk and its letter, `{ }` marks a second one such as du, and `^2` is a power. After `~` comes the reason. End by swapping back.
   - `modes#relate=` polar, derivative, implies or integral.
   - `modes#symbols=` slope, sum, undo, both or bars.
   - `modes#map=` alg, fun, log, geo, calc, de, pro, num, lin, phy or cs.
   Write `%26` for & and `%23` for # inside a value.
4. For collapse, sub and relate, add how the topic builds on what they have done: `&now=u-substitution&from=Chain rule~This runs it backwards.` Repeat `from` for up to three. Take earlier modules from `python3 home/study.py show`, using their exact titles so finished ones are marked. Each connection must be true and specific. For example, the derivative is slope and the integral is area, and each undoes the other.
5. Check custom steps yourself before opening them. Substitution must leave no old variable behind.
6. In `/desk`, if they asked for a mode to go with their taps ("collapse what I tap"), open it for each tapped line as well as giving feedback, until they say stop.
