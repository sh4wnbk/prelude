# Task 4b: what the phone test found

This is a record of what was true when Task 4b closed. Present tense here
means that day. `HANDOFF.md` is the file that describes the repo now.

**What Shawn asked for on 2026-11-28.** After trying the view on his phone:
the CSS rotation and all orientation guessing out, the pitch fitted to the
view's own box either way up with upright text; Android's full screen and
landscape lock on opening and both undone on closing; the pitch at its true
shape as large as fits with a thin verge and grass to the edges; the shell's
safe-area padding dropped while the view is open; larger circles, earlier
marks at 60% and lines at 40%, a glow on the current circle; a dashed line
joining a player's positions where nothing else does; pinch zoom, drag and
double tap; the play view's tests in WebKit as well as Chromium, locally
and in CI; the review images again; and the handoff. Then, the same day:
the 501 px breakpoint left as it is, and the shell dropping its bezel while
the view is open, at any width, with a WebKit test at 844 by 390 without
full screen.

**What changed.** `app/web/birdseye-football.js` lays the pitch out for its
own box under a ResizeObserver, with the axes swapped in `place` when the
box is taller than wide, fits the pitch and its verge, keeps a zoom on the
view box, and gives a mark a `join`. `app/web/birdseye.js` places every
point through `place`, sizes circles from the short side, draws joins and
the current circles' glow, and dims earlier circles and lines by kind.
`app/web/play-view.js` and `app/web/play-view.css` lose the rotation and
gain the shell messages, the insets, the zoom gestures and the bar as an
obstacle only while it shows; `body` gives up `phone-frame.css`'s
transform while the view is open. `app/web/index.html` answers the card,
gives up its padding and its bezel while the view is open, and reads the
insets off a hidden box padded by them.
`tests/browser/conftest.py` launches WebKit beside Chromium from one driver,
`tests/browser/test_the_play_view.py` is rewritten for both engines, and
`tests/browser/test_birdseye.py` reads lines with no arrowhead and checks
the join, the glow and the new opacities. `.github/workflows/ci.yml`
installs WebKit. All ten review images are drawn again.

**The review images.** `scripts/render_birdseye.py` printed, for the two of
the view:

```
play_view_3750191_storyteller_neutral_844x390.png: storyteller_neutral, playing True, drawn at 15218 ms ('Butcher' starts at 15160), 5 flags, pitch across
play_view_3750191_storyteller_neutral_390x844.png: storyteller_neutral, playing True, drawn at 15224 ms ('Butcher' starts at 15160), 5 flags, pitch down
```

**What the work found.**

1. The CSS rotation was hiding a second problem. Above 501 px wide
   `phone-frame.css` puts a transform on `body`, and a transformed ancestor
   holds a fixed element, so without full screen (WebKit, and an iPhone) the
   view was laid out inside the 390 by 844 bezel at 844 by 390. `body` gives
   that transform up while the view is open, and the test that nothing is
   left transformed after closing compares before with after.
2. In WebKit the ResizeObserver's first report came after a pinch and reset
   the zoom. The adapter records the size it mounted at, so a first report
   of the same size does nothing.
3. A window that is full screen cannot be resized by Playwright, so the
   resize test takes `requestFullscreen` away first, which is the iPhone's
   case.

**Choices the spec left open.**

1. The verge is 3.5 units behind each goal line, room for the goal frame,
   and 2 beyond each touchline.
2. A circle is 3% of the short side, 11.7 px at 390; a ring 1.7 times it and
   the burst 2.6 times.
3. A join needs the same player at both ends and more than 1 unit between
   them, has no arrowhead, and is not drawn when it would not show outside
   the two circles.
4. Zoom goes up to 4 times; a resize and closing put it back.
5. Item 8 asks for "the stretch" to be recorded. Item 2 keeps the pitch's
   true shape, so it is recorded as the fit: as large as the box allows,
   never stretched.

**The evidence.** At the start, on a clean tree at `56992ab`: `2184 passed`
and all five gates at exit 0. At the end: `2184 passed`, all five gates at exit 0, and the browser suite `348
passed`, with `tests/browser/test_the_play_view.py` its 107: 53 in each
engine and the bezel test in WebKit alone. No tracked file changed by the
run. The CI run is in the
report for this commit.

**Found, not fixed.**

- Every screen but the open play view still gets the desktop bezel on a
  phone held on its side, because the 501 px breakpoint is unchanged, as
  Shawn decided.
- The bar covers the bottom of the pitch while it shows, as the spec has
  it; flags keep off it and circles do not.
- Playwright's WebKit is not Safari on an iPhone: no safe areas, no home
  indicator, no real pinch. The pinch is tested with synthetic pointer
  events, which is what the code listens to.
- Headless Chromium grants full screen and refuses the landscape lock, so a
  granted lock is still only checked on a phone.
