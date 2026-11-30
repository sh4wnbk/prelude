# Tasks 5 and 5b: the lines, the browser suite and the visible screen

This is a record of what was true when Tasks 5 and 5b closed, on the
`birds-eye` branch. Present tense here means that day. `HANDOFF.md` is the
file that describes the repo now.

**What Shawn asked for on 2026-11-28.** Each line growing from `location`
to `end_location` over the shorter of 700 ms and the time to the next
segment, its arrowhead when it completes, a segment's records one after
another in record order and finished before the next segment; everything
already spoken in full on opening, after a scrub and under reduced motion;
the defender's X drawn on top at a duel; then the matrix (both matches by
team_a, team_b and neutral by the narrator unset, Storyteller and Buddy,
each opening the view at the start, mid-narration, paused and after the
end) in Chromium and WebKit; the states (reduced motion, a slow network, a
failed drawing file, a refresh, a closed and reopened tab); the drawing
tests; the docs and the handoff.

**What changed.** `app/web/birdseye.js` times every line of a segment when
it is created, grows each one in `picture` and in a new `grow(ms)`, hides
the arrowhead until the line is complete, keeps the time of the last still
picture so a seek draws everything spoken in full, draws the same picture
again with `{again: true}`, and draws circles with an X after plain ones.
`app/web/birdseye-football.js` passes `grow` on and redraws with `again`.
`app/web/play-view.js` grows the lines every frame while playing, stops them
on a pause, redraws for the bar and the font with `again`, and hides the
button when `play_segments.json` or `segment_timings.json` fails.
`tests/browser/test_every_fan_opens_the_play_view.py` is new: the matrix,
the states and the drawing in the view, in both engines.
`tests/browser/test_birdseye.py` draws its finished pictures still, keeps a
`PLAYED` helper for the pulse, and gains the drawing and duel tests;
`tests/browser/test_the_play_view.py`'s `card` fixture takes reduced motion,
a stored state and init scripts.

**Choices the spec left open.**

1. A segment's lines share its time to the next segment equally: each takes
   the shorter of 700 ms and that time divided by how many lines it has. The
   last segment, with no next one, gives each 700 ms.
2. A join is a line: it draws before its own record's line. A join too short
   to show still has its share of the time, because the timing is set before
   the picture's size is known.
3. Circles, rings, bursts, flags and the pulse still appear as the segment
   starts; only lines grow. A pause stops a line where it is, and playing on
   continues it.
4. The duel rule is general: every circle with an X is drawn above every
   plain circle.
5. "No expand button" on a failed drawing file reverses Task 4's choice to
   leave the button disabled; Current state says so.
6. The matrix runs each fan's four openings in order on one page, one test
   per fan per engine. Mid-narration is a seek to 300 ms before the middle
   segment and then playing past it; after the end is a seek to 400 ms
   before the end and playing until the recording ends.

**What the work found.**

1. The renderer's new `grow(ms)` first shadowed the file's `grow(box, by)`,
   which places flags, so every flag in the play view came back unplaced.
   The play view's flag tests caught it, and the inner one is `growTo`.
2. A line that ends on a circle is stopped outside it, so a line's full
   length depends on which circles are drawn: a circle drawn later at its end
   shortens it. The drawing tests read a line's full length at the same time
   as its growth.
3. When a segment's lines share all of its time, the last one completes
   exactly as the next segment starts, so the rule holds by the time the next
   segment starts, which is how Current state words it.
4. WebKit reports `ended` a moment before `paused` and settles the position
   as it pauses, so the after-the-end opening waits for both.
5. Current state said nine files in `tests/browser/` where ten were
   committed; it now says eleven.
6. The first CI run failed 19 of the new file's WebKit tests: Playwright's
   waits poll on animation frames by default, and headless WebKit on the
   runner gives them slowly, so a recording that played its last 400 ms and
   stopped was never seen playing, and a line's growth was never caught half
   way. The waits that matter poll on a timer, and the part-drawn test pauses
   from inside the page on a 5 ms timer. Locally WebKit also answers a seek
   with the position asked for and settles on a slightly different one (and
   `ended` with it) about 100 ms later, and reports an earlier position as it
   pauses; the tests wait for a seek to finish and for the position to hold,
   and `grow` never takes back what a line has drawn.
7. The second CI run failed the part-drawn test in WebKit on both matches:
   the line was not on the surface at all. The view drew a newly started
   segment only on an animation frame, so when play and pause both came
   before the runner's next frame, the paused view lacked that segment. That
   was the app's fault, not the test's: on a pause the view now draws the
   picture at the pause time when a segment has started since the last
   frame, and otherwise brings the growing lines up to that time. The test's
   assertion is unchanged.
8. The third CI run, 46222771191 on `c5e65ba`, failed the same test in
   WebKit on both matches, `2 failed, 431 passed`. The fix in item 7 held:
   the paused view matched the pause time. The test's premise did not: on
   the runner's WebKit the pause aimed at half way through the line landed
   past its end, at 1.063 of its draw on 3750191 and 1.051 on 3869685, so the
   line was full and its arrowhead shown. A real pause cannot be made to land
   half way through a 700 ms line there. The view now takes a time directly,
   `Prelude.playViewPausedAt(ms)`, which draws what a pause at `ms` draws
   (the pause handler calls the same function) and leaves the recording
   alone. The part-drawn test gives it the line's start plus half its draw
   and keeps the assertion, 0 < grown < 1 with the arrowhead hidden, and
   then the end of its draw, full with the arrowhead. A separate test,
   `test_a_real_pause_shows_the_picture_at_the_pause_time`, plays and pauses
   the recording for real and holds the line to where the pause landed,
   clamped to none and full, with the arrowhead shown exactly when it is
   full, and then plays on until it completes.

**Task 5b: what the second phone test found, asked for on 2026-11-29.**
Fit the view to the visible screen, the visual viewport, with dvh and svh
as fallback, so browser toolbars never push it off screen; a close button
that never hides, inside the insets in both orientations, with a 44 by
44 px target on a solid dark background; back to close, with one history
entry pushed on opening and taken away by any other close; and the line
style after a reference GIF Shawn shared, with the growth left as it is.

**What changed in Task 5b.** `app/web/play-view.js` sets the view's box
from `window.visualViewport` on opening and on its `resize` and `scroll`,
and clears it on closing; it pushes `{preludePlayView: true}` on opening,
closes on a `popstate` that leaves it, and calls `history.back()` when
closed any other way. `app/web/play-view.css` gives the view `100svh` then
`100dvh` in place of `inset: 0`, and the close button a solid `#101319`
background above the rest. `app/web/index.html` does the same for the
frame while the view is open, from its own visual viewport.
`app/web/birdseye.js` sizes lines from the short side, adds round caps, the
larger solid head, proportional dashes and the glow on the current
segment's lines, hides a line not yet started, and keeps flags off a line's
stroke as drawn. The ten review renders in `docs/images/birdseye/` are drawn
again by `scripts/render_birdseye.py` with the new lines. Current state
carries each rule.

**Choices Task 5b left open.**

1. The width's share is 1.2% exactly, so 4.68 px at 390 rather than 5; the
   floor of 4 px applies below a short side of 334 px.
2. Dashes 2.2 and gaps 2.6 times the width, because a round cap adds half
   a width at each end of a dash: what shows is about 3.2 and 1.6.
3. The glow is a copy twice the width at 60% opacity under the blur the
   circles already use, and it grows with its line.
4. Rings and the pulse keep their 2 px stroke; the spec named lines.
5. The shell fits its frame to its own visual viewport as well as the card
   fitting the view to its own, because inside the shell the card's visual
   viewport is only ever the frame.
6. Closing by Escape and by leaving full screen take the history entry away
   as the button does.

**What Task 5b found.**

1. Thicker lines broke `test_no_flag_meets_a_line_a_node_or_a_flag` on 1986
   `storyteller_neutral` at "Butcher": a line shorter than its stop and its
   head runs backwards past its start, and flags kept off only the start to
   the tip. Flags now keep off the stroke as drawn too. The folded line
   itself is listed below.
2. In headless Chromium and WebKit the visual viewport is the window, so the
   plain check at 414 by 715 passes on the old code as well. The test that
   fails on the old code, and passes now, stubs a visual viewport 715 tall
   in a window 896 tall; the shell has its own such test. Run against the
   committed view and shell, 16 of the 18 new view and shell tests failed;
   the 2 that passed are that plain check, in each engine.

**The evidence.** At the start, on a clean tree at `137e5c7`: `2184 passed`
and all five gates at exit 0. At the end of the work before item 8:
`2184 passed`, all five gates at exit 0, and the browser suite `433 passed`.
For item 8, at the start on a clean tree at `c5e65ba`: `2184 passed` and all
five gates at exit 0. The three bird's-eye browser files
(`tests/browser/test_birdseye.py`, `tests/browser/test_the_play_view.py` and
`tests/browser/test_every_fan_opens_the_play_view.py`), in Chromium and
WebKit, `282 passed`. By file, from `pytest tests/browser --collect-only`,
437 in all:

| File | Collected |
| ---- | --------- |
| `tests/browser/test_birdseye.py` | 105 |
| `tests/browser/test_every_fan_opens_the_play_view.py` | 70 |
| `tests/browser/test_every_screen.py` | 14 |
| `tests/browser/test_sharing.py` | 8 |
| `tests/browser/test_the_accessible_names.py` | 9 |
| `tests/browser/test_the_fan_hears_their_own.py` | 20 |
| `tests/browser/test_the_first_load.py` | 19 |
| `tests/browser/test_the_label_waits.py` | 10 |
| `tests/browser/test_the_launch_screen.py` | 63 |
| `tests/browser/test_the_play_view.py` | 107 |
| `tests/browser/test_the_player_works.py` | 12 |

The new file's 70 are 35 in each engine. No tracked file changed by the run.
CI for item 8 is the CI workflow's push run on `birds-eye` for the commit
titled "birdseye: the part-drawn test gives the view a time directly". The
three runs before it failed: 46213968637 on `a92dde1`, 46217491543 on
`4f02329` and 46222771191 on `c5e65ba`, as items 6, 7 and 8 above record.

For Task 5b, at the start on a clean tree at `0fc9b01`: `2184 passed` and
all five gates at exit 0. At the end: `2184 passed`, all five gates at exit
0, and the browser suite `462 passed`. By file, from
`pytest tests/browser --collect-only`, 462 in all:

| File | Collected |
| ---- | --------- |
| `tests/browser/test_birdseye.py` | 112 |
| `tests/browser/test_every_fan_opens_the_play_view.py` | 70 |
| `tests/browser/test_every_screen.py` | 14 |
| `tests/browser/test_sharing.py` | 8 |
| `tests/browser/test_the_accessible_names.py` | 9 |
| `tests/browser/test_the_fan_hears_their_own.py` | 20 |
| `tests/browser/test_the_first_load.py` | 19 |
| `tests/browser/test_the_label_waits.py` | 10 |
| `tests/browser/test_the_launch_screen.py` | 63 |
| `tests/browser/test_the_play_view.py` | 125 |
| `tests/browser/test_the_player_works.py` | 12 |

`tests/browser/test_birdseye.py` gains 7 (the style for each of the six
slots, and the 4 px floor), in Chromium only like the rest of that file;
`tests/browser/test_the_play_view.py` gains 18, 9 in each engine. No
tracked file changed by the run. CI for Task 5b is the CI workflow's push
run on `birds-eye` for the commit titled "birdseye: the view fits the
visible screen, back closes it, and the lines are wider".

**Serving it for the phone.** From the worktree, the suite's own handler,
which answers byte ranges as GitHub Pages does, bound to every interface on
port 8000:

```
.\.venv\Scripts\python.exe -c "import socketserver, pathlib, sys; sys.path.insert(0, '.'); from tests.browser import server as s; srv = s.Server.__new__(s.Server); srv.directory = pathlib.Path('app/web'); srv.plan = s.Plan(); socketserver.ThreadingTCPServer.__init__(srv, ('0.0.0.0', 8000), s.Handler); print('serving app/web on port 8000', flush=True); srv.serve_forever()"
```

The phone opens `http://<this machine's address on the network>:8000/index.html`.
Windows may ask to let Python through the firewall the first time.

**Found, not fixed.**

- A line that ends on a circle shortens when a later segment draws a circle
  at its end. That was so before Task 5; growth now makes the moment visible.
- The phone test of the drawing has not happened; Playwright's WebKit is
  still not Safari on an iPhone, and the openings in the matrix are a
  Playwright tap.
- One local run of the three bird's-eye files, made while the unit suite's
  gates were still running beside it, failed
  `test_after_a_scrub_every_spoken_line_is_full_in_the_first_picture` once,
  in Chromium on 3750191: the first picture after the scrub had a spoken
  line not full. It then passed 16 times, alone and in the whole file, and
  in the clean run above. Neither the test nor the seek path changed in
  item 8. A frame that reads the new position before the seek is reported
  could draw that picture growing rather than still; that is a guess, not
  a finding, and it was not chased.
- The review images in `docs/images/birdseye/` are rendered under reduced
  motion, so they show every line in full; Task 5b drew them again with the
  new line style.
- A line shorter than its stop and its arrowhead (a short line onto a
  circle) puts its tip behind its start, so its stroke runs backwards past
  the start and the head points at the target from the far side; it shows
  near Beardsley in the 1986 `storyteller_neutral` renders. It was so
  before Task 5b; the larger head makes it plainer. Flags now keep off it.
- Headless WebKit is not Safari with toolbars: the toolbar case is held
  with a stubbed visual viewport, and the third phone test is what shows it
  on an iPhone.
- A refresh with the view open leaves its history entry behind; the view
  comes back closed, and one back after the refresh changes nothing a fan
  can see.
- The glow is held as present on the current segment's lines and absent on
  earlier ones, and wider than the line; how soft it looks is not tested.
