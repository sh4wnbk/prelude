# Task 4: the button and the play view

This is a record of what was true when Task 4 closed. Present tense here
means that day. `HANDOFF.md` is the file that describes the repo now.

**What Shawn asked for on 2026-11-28.** An expand button in the corner of the
moment card's narration player, released with the narration; a full-screen
play view holding the bird's-eye picture, with full screen and a landscape
lock where the phone gives them and a CSS rotation where it does not; one
playback, driven from the view's own bar and the card alike; a bar that hides
while playing; a collapse icon and Escape; the flags in the app's body font;
no "Verified from play data" in the view; tests for each; two review images;
and the docs and the handoff.

**What changed.** `app/web/play-view.js` and `app/web/play-view.css` are new,
and the moment card loads them with `birdseye.js` and `birdseye-football.js`.
The card carries the button and the dialog's markup. `app/web/index.html`
allows `fullscreen` in the shell's iframe. `app/web/narration-player.js`
answers `wirePlayer` with the card's controls and hands them over through
`Prelude.whenCardPlayer`; its play handler and its scrubber are unchanged.
`app/web/birdseye.js` has `picture(ms, {still: true})`, `calm()`, a
`keepOut` box list for flags, and reads the surface's layout size rather than
its bounding box. `app/web/birdseye-football.js` fits the pitch above a band
`below()` answers, passes `keepOut` through, has `refit()`, and asks for its
two files with `?v=`. `tests/browser/test_the_play_view.py` is new, and
`tests/browser/test_birdseye.py` splits `READ` out of `DRAWN` so the new file
reads the view the same way. `scripts/render_birdseye.py` also draws the two
play view images.

**The review images.** `scripts/render_birdseye.py` printed, for the two it
added:

```
play_view_3750191_storyteller_neutral_844x390.png: storyteller_neutral, playing True, drawn at 15218 ms ('Butcher' starts at 15160), 5 flags, turned False
play_view_3750191_storyteller_neutral_390x844.png: storyteller_neutral, playing True, drawn at 15229 ms ('Butcher' starts at 15160), 5 flags, turned True
```

The eight picture-only renders came out byte for byte the same as before.

**A deviation, and why.** The first render of the view at "Butcher" had the
current flags, Maradona's and Butcher's, under the bar, and while paused the
bar never hides. So in the play view the pitch is fitted into the part above
the bar and centred there, with the grass still running under it, and no flag
is placed on the bar or the close button. The spec said the pitch is centred
in the view; it is centred above the bar instead. A test holds it for every
slot at both sizes, and with the band and the boxes turned off the same test
failed in 12 of its 12 cases.

**Choices the spec left open.**

1. The view's scrubber is its own slim element wired to the card's seek,
   rather than the card's waveform moved into the view. "Shared" is read as
   one position: a scrub in either moves both.
2. The view's play button is named "Play buildup narration", as the card's
   is, and like the card's it keeps that name while playing.
3. Opening focuses the close button, so the bar is not holding keyboard
   focus after a finger opens the view.
4. The amber side is the fan's own answer rather than the slot's.

**The evidence.** At the start, on a clean tree at `c44669f`:
`2184 passed` and all five gates at exit 0. At the end: `2184 passed`, all five gates at exit 0, the browser suite `275 passed`
with `tests/browser/test_the_play_view.py` its 37, and no tracked file
changed by the run. The CI run is in the report for this commit.

**Found, not fixed.**

- Headless Chromium grants full screen and refuses the landscape lock, so the
  suite exercises full screen with the CSS rotation, never a granted lock.
  The Android path where the lock is granted is checked only on a phone.
- On an iPhone in portrait the view is rotated by CSS, but
  `env(safe-area-inset-*)` names the phone's physical edges, so the bar's and
  the close button's safe-area padding apply to the edges the content is not
  next to. Nothing is cut off at 390 by 844; a notch in the rotated view is
  not checked.
- On a desktop browser the view asks for full screen too, so the whole
  screen goes to the picture. Escape leaves full screen and closes the view
  in one press, because leaving full screen closes it.
- In 1986 `storyteller_neutral` at "Butcher" the Butcher flag sits below
  Maradona's, both on the same circle, as the placement rule puts them.
- The full matrix of matches, listeners, narrators and states is Task 5.
