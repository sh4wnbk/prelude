# Tasks 3, 3b and 3c: the renderer, the football adapter, the picture as designed and making it read

This is a record of what was true when Tasks 3, 3b and 3c closed. Present
tense here means that day. `HANDOFF.md` is the file that describes the repo
now.

**What Shawn asked for on 2026-11-28.** Task 3: a renderer that knows only
primitives and names no sport, a football adapter that turns each slot's
records into them in one frame, browser tests from a test page outside
`app/web/`, and no screen wired yet. Task 3b: the picture as designed, which
Current state carries under The bird's-eye view: the pitch, flags with the
narration's names, dimming, the pulse, the shot drawn to the goal frame, and
review renders committed. Task 3c: make the picture read: the current
segment always one that draws, flags at the words that name the player, a
circle per record, flags clear of lines, grass edge to edge, and the goal
burst larger and glowing.

**What changed.** `app/play_segments.py` has `names(text, facts, persona,
side)`. `scripts/write_play_segments.py` writes `names` and `flag_from` per
slot, a Shot's `outcome` and a completed pass's `recipient`, and
`app/web/play_segments.json` is regenerated; `--check` exits 0. Task 3 had
written a `label` per record from the lineups file; 3b removed it and its
tests, because a flag shows the words the narration said.
`app/web/birdseye.js` and `app/web/birdseye-football.js` are new, and so are
`tests/browser/pages/birdseye.html`, `tests/browser/test_birdseye.py`,
`scripts/render_birdseye.py` and the eight renders in
`docs/images/birdseye/`.

**Deviations from Task 3c, agreed with Shawn before they were built.**

1. Item 2's test, Di María's flag at "set up Di María", could not pass
   under item 2's own rule: his only record is the Shot, drawn one segment
   later, and "set up Di María" draws only MacAllister's pass 1176. Shawn
   chose to draw the recipient: each Pass record now carries the raw
   `pass.recipient.name`, and the adapter draws that player's circle at the
   pass's `end_location`, so a completed pass to a player draws them. It
   applies to every pass, not only 1176.
2. Only for a completed pass. StatsBomb leaves `pass.outcome` out when a pass
   is complete, so a recipient is copied only where there is no outcome; the
   raw data has incomplete passes that still name a recipient (114 in 1986,
   120 in 2022), and those get none. Every pass in the records today is
   complete. A unit test runs the writer over every incomplete pass with a
   recipient in the 2022 file, and a browser test holds that a pass without
   one draws no circle at its end.

**Choices the specs left open.**

1. A flag that finds no free place above or below at any stem length is
   moved sideways and the lengths tried again. A flag that found no place at
   all would carry `data-unplaced`, and the test fails on one; none does in
   the six finished pictures or at any segment start at 844 by 390.
2. A flag's name text is drawn in the side's colour, like its border.
3. The pitch keeps a margin of 4 units at each end and 3 at each side inside
   the view, so the goal frames and touchlines are never at the edge.

**The evidence.** At the start of Task 3, on a clean tree: `2177 passed` and
all five gates at exit 0. At the end of 3c: `2184 passed`, all five gates at
exit 0, the browser suite passing and the tree clean after it. The figures
and the CI run are in the report for this commit.

**Found, not fixed.**

- "Under pressure from X" does not name a player for a flag, because only a
  free name, "past X" and a chain do; in the six slots every drawn player is
  named another way, so no flag is missing today.
- Flag placement is checked at 844 by 390 only. At 390 by 844 the pitch is
  smaller against the same pixel sizes, and Task 4 decides which way up the
  overlay is.
- 1986 `buddy_scored` draws no actor path: none of its segments claims a
  Carry. That is the segments, not the renderer.
- A player can have two circles side by side where a pass ends and their next
  record starts a little away from it; each is a record's own location.
- The renderer sets no font family; the test page sets sans-serif.
