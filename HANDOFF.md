# HANDOFF

The state of the repo, not its history. **Current state** is everything still
in force. **Next first action** is what to do first. **Last task** is the most
recent record in full. Every record before that one is in `docs/history/`,
unchanged, and `docs/history/README.md` says where each of its decisions now
lives.

A session orients by reading `CLAUDE.md`, then Current state, Next first action
and Last task here. `docs/history/` is for when the reasoning behind one
decision is needed, not for orientation.

Every number below came from a command that ran.

## Current state

### Before any Orchestrate test, demo recording or judging

**Standing, kept until submission.** The hosted API is at
<https://prelude-api.onrender.com>. Render spins the free service down after
fifteen minutes without traffic, and a cold wake took 82 seconds on the
keepalive run of 2026-11-07. A tool call that is the first traffic in a quarter
of an hour waits that long, and Orchestrate gives it less.

1. **Until the repository variable `PRELUDE_KEEPALIVE` reads `on`**, open
   <https://prelude-api.onrender.com/health> yourself and wait for
   `{"status": "ok"}` before testing a tool, recording the demo or handing the
   URL to a judge. The service is warm for fifteen minutes after that.
2. **Turn `PRELUDE_KEEPALIVE` on before judging**, under Settings, Secrets and
   variables, Actions, Variables. Do it after the repository goes public, where
   Actions minutes are not metered; on a private repository the schedule bills
   144 minutes a day. Then nothing has to be woken by hand.

### What exists

**The app is seven screens and a shell**, static files under `app/web/`,
deployed from `main` to <https://sh4wnbk.github.io/prelude/> by
`.github/workflows/pages.yml`, which stamps the commit into every `__V__`
placeholder. `index.html` holds each screen in an iframe and carries the
launch screen. The screens are the event list (`01`), Live (`02`), the moment
card (`03`), Moments (`04`), the scanner (`05`), the ticket (`06`) and Profile
(`07`). `app/web/match-content.js` is the renderer all of them share, with
`listener-card.js`, `manual-entry.js` and `narration-player.js` beside it, and
`matches.json`, `narrations.json` and `narrators.json` as its data.

**Nothing is loaded from anywhere else.** `tailwind.css` is compiled from the
config block the screens share, `fonts.css` and `assets/fonts/` are the four
families, `assets/vendor/jsQR.js` is the scanner's reader, `assets/brand/` is
the mark, `assets/icon/` is the icon set drawn from it and `assets/launch/` is
the eleven iPhone startup images drawn from the same layout, all committed and
all served from this repo.
`tests/browser/test_every_screen.py` asserts that no screen leaves its own
origin and that nothing 404s.

**Twenty-two modules in `app/`.** Standard library only, with one exception:
`app/api.py` takes FastAPI, and
`tests/test_api.py::TestWhatItDoesNotReach::test_the_only_module_in_app_that_takes_a_third_party_package`
is what keeps it the only one.

**Thirty-four scripts**, each runnable on its own: thirty-three directly under
`scripts/` and `scripts/brand/build_svg.py` beside the two fonts it reads.
Five are gates: `data_check.py`, `scan_copy.py`, `check_match_copy.py`,
`check_vocabulary.py` and `check_docs.py`. `docs/HARNESS.md` carries the table
of all thirty-four, what each writes and what each reaches, and a row for every
file in `tests/`.

**The hosted API** is `app/api.py` on Render at
<https://prelude-api.onrender.com>, three GET endpoints (`/health`,
`/moments`, `/buildup`), read only, holding no credentials and making no paid
call. Its whole job is to give watsonx Orchestrate a stable public URL.
`orchestrate/prelude_tools.yaml` is the OpenAPI file Orchestrate imports, and
`docs/orchestrate_agent.md` is the block pasted into the agent.

**The data** is StatsBomb open event data for two matches, 1986 Argentina vs
England (`3750191`) and the 2022 final (`3869685`). `data/raw/` is gitignored
and absent from a fresh clone, so `scripts/fetch_statsbomb.py` is the first
command in one.

**Six narrations and six recordings.** `app/web/narrations.json` holds the six
frozen narrations, one per match per listener slot (`buddy_scored`,
`buddy_conceded`, `storyteller_neutral`), and
`app/web/assets/audio/<match_id>_<slot>.mp3` holds the recording that reads
each one. The words on the card and the words the voice reads are one text,
resolved by one lookup.

**The test harness** is 45 files of tests in `tests/` and eleven in `tests/browser/`. The
unit suite is run by `pytest`, which leaves the browser suite out through
`norecursedirs`; the browser suite is run by naming it, `pytest tests/browser`,
and drives headless Chromium at 390 by 844 over a local server;
`tests/browser/test_the_play_view.py` and
`tests/browser/test_every_fan_opens_the_play_view.py` run in headless WebKit
as well.

**The build** is four workflows. `ci.yml` runs on every push and pull request:
install, Chromium and WebKit for Playwright, fetch the data, the unit
suite, the five gates one step each, the browser suite, and a step that fails
if the run changed a tracked file.
`pages.yml` deploys on a push that touches `app/web/`. `smoke.yml` runs after
a Pages deploy succeeds and checks the deployed site and the hosted API.
`keepalive.yml` pings `/health` on a schedule, behind the `PRELUDE_KEEPALIVE`
switch. Render rebuilds the API only when `app/`, `pyproject.toml`, `uv.lock`
or `render.yaml` change, which is the build filter in `render.yaml`.

**The play segments, on the `birds-eye` branch only.** `app/play_segments.py`
cuts each frozen narration into the spans of its words that say an event
happened and points each span at the events that hold it.
`scripts/write_play_segments.py` writes them for the six slots into
`app/web/play_segments.json`, with a `records` map of the fields each named
event carries in `data/raw/` and a `draw_from` table per slot, and `--check`
compares without writing. `scripts/align_segments.py`, offline, times each
segment in its recording and writes `app/web/segment_timings.json`, which
`tests/test_segment_timings.py` holds to the segments and to the committed
MP3s. Each slot also carries `names`, the words the narration first used for
each player it names, and `flag_from`; each Shot record carries its
`outcome`, and each completed pass its `recipient`.
`app/web/birdseye.js` is the renderer, which draws marks and name flags on an
SVG surface up to a time and names no sport, and
`app/web/birdseye-football.js` is the adapter, which draws the pitch, reads
both files and turns each record a slot draws into a mark.
`app/web/play-view.js` and `app/web/play-view.css` are the play view: a
button on the moment card's narration player that opens the picture full
screen, with play and pause and a scrubber that drive the card's own
recording, and pinch zoom on the pitch; each line draws itself as its
segment is spoken. The moment card is the one screen
that loads the three scripts, and `index.html` drops its safe-area padding
while the view is open.
`tests/browser/test_birdseye.py` checks the renderer and the adapter on a
test page outside `app/web/`, `tests/browser/test_the_play_view.py` checks
the play view on the card,
`tests/browser/test_every_fan_opens_the_play_view.py` checks it for every
fan and in every state, and `scripts/render_birdseye.py` draws the review
renders in `docs/images/birdseye/`. `main` does not have any of it, so the
deployed site and the hosted API are unchanged.

### The interfaces

Code is written against these rather than against each other. The first three
are the seams that let a module be replaced or be someone else's to build.

| Interface | Declared in | Satisfied by |
| --------- | ----------- | ------------ |
| `EventFeed`, `Moment`, `Buildup` | `app/event_feed.py` | `app/statsbomb_event_feed.py`, which is Bob's |
| the orchestrator: `transition`, `header`, `phase`, `score_state`, `outcome`, `default_persona` | `app/orchestrator_contract.py` | `app/orchestrator.py`, which is Bob's |
| `NarrationProvider` and `Transport` | `app/narration_provider.py` | `OllamaProvider` and `WatsonxProvider` |
| the grounding check | `app/grounding.py` | read by `app/narration.py` and by every script that writes a narration |
| the goal-call grammar | `app/narration_grammar.py` | read by `app/grounding.py` for a narration that cites nothing |
| the play segments: `segments(text, facts, persona, side)` | `app/play_segments.py` | read by `scripts/write_play_segments.py`, on `birds-eye` |
| the bird's-eye renderer: `Prelude.birdseye(svg, {steps, marks, flags, keepOut, place})`, whose `picture(ms)` answers the ids drawn and the current segment, and `picture(ms, {still: true})` draws with no pulse | `app/web/birdseye.js` | `app/web/birdseye-football.js`, on `birds-eye`, mounted by `app/web/play-view.js` on the moment card |
| the shell and the play view: `prelude:play-view` from the card with `open`, and `prelude:safe-area` back from the shell with the four insets in pixels | `app/web/play-view.js` and `app/web/index.html` | the two pages, same origin only, on `birds-eye` |
| the card's player, for the play view: `Prelude.whenCardPlayer(callback)`, answering `{controls: {audio, toggle, seek, length}, match, slot}` | `app/web/narration-player.js` | read by `app/web/play-view.js`, on `birds-eye` |
| the slot rule, as one table | `tests/slot_rows.json` | `Prelude.slotFor` in `app/web/match-content.js` and `slot_for` in `app/api.py` |
| the speech request | `app/tts.py` | Watson Text to Speech, with the delivery from `app/delivery.py` |
| the Orchestrate tool contract | `orchestrate/prelude_tools.yaml` | checked against `app.openapi()` by `tests/test_orchestrate_spec.py` |

**The EventFeed and moment-detection module is reserved for IBM Bob**, which
`CLAUDE.md` states as a rule. Code that needs moments is written against
`app/event_feed.py` and left waiting for it.

### Decisions still in force

Every one of these was settled in a task whose record is now in
`docs/history/`. The statement here is the decision; the record is the
evidence and the reasoning behind it. Changing one of them changes what the
app claims.

**The grounding check, and what may be said**

- The failure rule is whole-narration. A failing narration is not patched and
  not shown unlabelled: it fails together, is regenerated up to twice, and
  falls back to a narration assembled by code out of the facts. If even that
  failed, `narrate` raises rather than returning something unverified.
- A narration cites its facts, and each sentence is read against the facts it
  cited and nothing else. Pairing every name with every action inside one
  cited fact is what catches a true-sounding misdescription, and the cost is
  that some true sentences are refused, which is why the prompt asks for one
  action a sentence.
- Narration is past tense. A present-tense verb is refused rather than
  grounded.
- There is no closer. The last sentence cites the goal's own shot fact, and
  nothing follows it.
- The second person is refused everywhere. So are force words, editorial
  epithets, claims about the score or the result, and markup: the check
  refuses any narration holding `<` or `>` outright.
- "Won a foul" stays sayable because it is a `Foul Won` record; "won the
  match" is refused.
- A clock is checked against the cited fact's own clock, so a per-second
  clock is groundable.
- A persona is a register and changes nothing about what may be said. A check
  that loosened for one listener would make the label mean different things to
  different people.
- The partisan voice may say "we", "our" and "us" only in a sentence whose
  cited facts are recorded against the listener's own side. Nothing asks a
  model for the word any more, so the rule is a guard.
- A reaction is the second layer and is not a claim: at most `REACTION_WORDS`
  words, no digit, no player, team or pronoun, no claim about a recorded
  field, standing once at the goal after the finish has landed. Everything
  else still applies to it.
- "Under pressure" is a claim about the player on the ball, whoever is named
  beside it. "Under pressure from X" is a second claim, that X has a
  `Pressure` record in the passage.
- A place on the pitch is a claim, read off the attacking side's own record,
  and about the move it was said beside. A side is said only where the ball is
  clear of the middle.
- The pass rate counts first attempts only. Coverage is reported and never
  enforced, and is split by what wrote the narration, because a template
  fallback reaches every beat by construction.

**The play segments**

- A segment is a claim that an event happened: an action, a chain, "past X",
  a touch, a long pass, the pressure and the presser, the first-time flag and
  the body part. Names, teams and the pattern are left out because a name is
  held by every record that player has; places and directions are left out
  because each describes a move that is already a segment. A final reaction
  is skipped, because the check traced none of its moves.
- Only a narration the check passes is cut, and the text has to be plain with
  straight apostrophes already, so every offset is an offset into the stored
  text. Anything else raises.
- Where a move's words are is computed from the numbers the reader built it
  from, never searched for, and the text there has to read exactly as the
  move said it. A chain and "under pressure from X" are placed by
  `receiver_said`, because their `at` is the receiver's name; a long ball
  merged with its chain is placed by `long_said` and `chain_at` and is the one
  span whose words are not the move's `said`.
- `SPAN_KEYS` in `app/narration_grammar.py` are position data only. No claim,
  refusal or count reads them, and `tests/test_play_segments.py` holds that
  removing them changes no record a move stands on.
- Claims said over the same words are one segment, and a `pressured` span
  wholly inside one `pressed_by` span is folded into it. Any other overlap
  raises.
- `draw_from` gives each record the segment it is first drawn at, in clock
  order: the earliest segment from the previous record's onwards that claims
  it, or that floor where none does. It never goes back in time.
- The segments live in their own file, `app/web/play_segments.json`, and not
  in `app/web/narrations.json`, which `scripts/freeze_narrations.py` writes.
- A segment's time is when its first word is spoken, as a position in the
  file, so it includes the half-second lead-in. It is the start of the
  recognised word that word was matched to, word by word with `difflib`, and
  a segment whose first word matched nothing gets no time: the script reports
  it and writes nothing. Nothing is interpolated.
- Each recognised token is one word. The only split is a recognised "onto"
  where the text says "on to", which is read as both words at the token's
  start, and every such split is printed. Any other merged or split word
  fails.
- `faster-whisper` is a dev dependency only and never runs in CI, a test or
  the app. Render installs with `--no-dev`, so it never reaches the API.
- Shawn listened to the Task 2 timings on 2026-11-28 and they stand. Nothing
  in `app/web/segment_timings.json` was changed by hand.

**The bird's-eye view, on the `birds-eye` branch only**

The design was settled with Shawn on 2026-11-28 and replaced the first
picture's dark chalkboard.

- Surface: each sport's playing surface drawn as fans know it. Football is a
  deep natural grass pitch with mowing stripes and the standard white
  markings on StatsBomb's 120 by 80, with a goal frame at each end.
- Fit to the box, settled in Task 4b: the pitch keeps its true shape, one
  scale on both axes and StatsBomb's 120 by 80 for the markings, so a mark
  the check placed in the box is drawn inside the box. It is drawn as large
  as its box allows with a verge of grass of 3.5 units behind each goal line
  and 2 beyond each touchline, centred, and the grass fills the rest of the
  box edge to edge. The adapter watches its own box with a ResizeObserver:
  wider than tall, the pitch runs left to right; taller than wide, it runs
  top to bottom with the scoring side attacking upwards. That is the axes
  swapped in the adapter's `place`, a proper rotation of the points and not a
  mirror, and nothing is rotated: no CSS transform, no SVG transform, and the
  text upright. Nothing guesses the phone's way up.
- Zoom: two fingers pinch the pitch up to 4 times larger about the point
  between them, one finger drags it while it is larger, and a double tap
  puts it back; the view box is what changes, so the marks keep their
  screen size. A resize, and closing, put it back too. Nothing outside the
  view blocks a pinch: no viewport lock and no `touch-action` outside it.
- The renderer knows its primitives (actor dot, plain or with an X; object
  path, solid; actor path, dashed; join, dashed with no arrowhead; attempt
  burst; beat ring; flag; pulse) and no sport, and `tests/browser/test_birdseye.py` holds that none of pitch,
  ball, goal, shot, player, football or soccer is in the file. Everything
  about football is in the adapter.
- One mark per record a slot's `draw_from` names, from the `start_ms` of the
  segment `draw_from` gives it, so the finished picture is exactly
  `draw_from`.
- A circle per record: every record draws its player's circle at its
  `location`, plain or with an X by side and amber or chalk by listener, and
  then its own shape. Pass adds an object path, and the recipient's circle at
  `end_location` for a completed pass; Carry adds an actor path; Dribble and
  Dribbled Past add a beat ring around the circle; Shot adds an object path
  that runs into the net, to the attempt burst at `end_location`. Ball
  Receipt*, Ball Recovery and Pressure are the circle alone. Lines are
  straight, x and y only.
- The join, settled in Task 4b: where two drawn records in a row put the same
  player on the ball more than 1 unit apart and nothing drawn joins them, a
  dashed line runs from the first position to the second, from outside one
  circle to outside the other, drawn when the second is drawn. On the ball
  means the actor of a Pass, Carry, Dribble, Shot, Ball Receipt* or Ball
  Recovery, and after a completed pass its recipient; Pressure and Dribbled
  Past are a defender's. In 1986 `buddy_scored` it joins each of Maradona's
  four dribbles to the next, because none of its segments claims a Carry.
- A recipient is copied only for a completed pass. StatsBomb leaves
  `pass.outcome` out when a pass is complete, and an incomplete pass can
  still name a recipient in the raw record, so a pass with an outcome draws
  no recipient circle.
- One frame: every record of the side that did not score is turned to
  (120 - x, 80 - y). The scoring side is the team of the one Shot whose
  outcome is Goal, and anything else throws.
- Colour by side: the listener's side amber, everything else chalk white,
  and a neutral listener gets no amber. No team colours, because nothing in
  the repo records them. Line style by kind. Every line and ring has a thin
  dark outline so it reads on grass. The burst is larger than every other
  mark and glows in the scoring side's colour, and once the Shot is drawn
  its goal frame takes that colour too: amber only for a fan of the scoring
  side, chalk white otherwise.
- A line that ends on a circle or ring aims at its centre and stops at its
  radius plus 4px, so the arrowhead sits outside it. The Shot's line is the
  exception and runs into the burst. Sizes are screen pixels, turned into
  the surface's units each time a picture is drawn. A circle's radius is 3%
  of the view's short side and never less than 10 px; a ring is 1.7 times
  it and the burst 2.6 times.
- Line style, settled in Task 5b after a reference GIF Shawn shared: a line
  is 1.2% of the view's short side wide (4.68 px at 390) and never under
  4 px, with round caps and the dark outline kept, one pixel each side. Its
  arrowhead is a solid filled triangle three times the line's width long
  and wide. A dashed line (an actor path or a join) has the same width, and
  its dashes and gaps are 2.2 and 2.6 times the width, which round caps show
  as about 3.2 and 1.6. The current segment's lines glow: a copy twice the
  width at 60% opacity, blurred behind the line and growing with it, under
  a filter measured over the whole view because a level line's own box has
  no height. Earlier lines are at 40% at the same width. A line not yet
  started is hidden, because a round cap on a line of no length is a dot.
  How lines grow is unchanged. Flags keep off a line's stroke as drawn as
  well as from its start to its tip.
- Flags: one per player the narration names, showing the words it used, on
  a dark pill with a 1px border tinted by side and a 1px faint stem, at the
  player's most recently drawn circle, from the segment `flag_from` gives. A
  flag goes above; on a collision below, then the stem lengthens in 8px steps,
  until it meets no drawn line, no circle, ring or burst, no other flag, no
  control's box and no edge; only if no length works is it moved sideways and
  the lengths tried again. In the play view the controls' boxes are the
  close button, always, and the bar while it shows; the picture is drawn
  again when the bar comes and goes. The name is drawn in the side's colour, in the app's
  body font, Hanken Grotesk, from `fonts.css`. No jersey numbers. A player
  the narration never names has no flag.
- `names` come from `app.play_segments.names`: a free name, "past X" and a
  chain name a player, and the first saying wins. `flag_from` is the first
  segment whose span holds that saying, or where none does the first
  starting after it, and never earlier than the player's first drawn
  segment, where a completed pass to the player draws them.
- The current segment is the latest one started that draws at least one
  record; a segment that draws none never becomes current, so the finished
  picture is current at the Shot. It is drawn at full opacity with its
  players' flags, and its circles and lines glow. Earlier circles, rings,
  bursts and flags are at 60% in their own colours, and earlier lines at
  40% at the same width. When a
  segment starts, a pulse grows on the node it ends at, and there is none
  under prefers-reduced-motion.
- Lines draw themselves, settled in Task 5: as a segment starts while the
  recording plays, each of its lines grows from its `location` end to its
  `end_location` end over the shorter of 700 ms and the segment's time to
  the next segment's start shared among its lines, so they draw one after
  another in record order (a record's join before its own line) and all of
  them finish by the time the next segment starts. The last segment, with no
  next one, gives each line 700 ms. A line's arrowhead appears when the
  line is complete. Circles, rings, bursts and flags appear at the
  segment's start, as before, and flags are placed against every line's
  full length, so they do not move while a line grows. A pause stops a line
  where it is, and within one picture a line never gets shorter, even when an
  engine reports an earlier position as it pauses. A paused view shows
  exactly the segments started by the pause time, whatever the frame rate:
  a segment that started since the last frame is drawn as the recording
  pauses. `Prelude.playViewPausedAt(ms)` draws that same paused view for a
  time given directly, without playing, pausing or moving the recording;
  the browser suite uses it to stop a line at an exact point in its draw.
- On opening, after a seek and under prefers-reduced-motion, every line of
  every segment already started is drawn in full at once. A resize, a zoom,
  the bar coming and going and the body font arriving draw the same picture
  again with each line at the length it had.
- A duel, settled in Task 5: a circle with an X is drawn above every plain
  circle, so where an attacker's circle and a defender's X lie at one spot,
  as Maradona's and Butcher's do in 1986, the X shows when the attacker's
  circle is current.

The play view, settled in Task 4 on 2026-11-28:

- The button is an expand icon, four outward corners, in the top corner of
  the card's narration player, named "Open the play view" with its icon
  hidden from a reader. It ships disabled and is released by the same
  `Prelude.whenNarrationShown` step that reveals the narration and the play
  button, once `play_segments.json` has segments for the slot; it waits for
  that file if it lands later. A slot with no segments has no button, and,
  settled in Task 5, neither does a card whose `play_segments.json` or
  `segment_timings.json` fails to load: the button is hidden and the rest of
  the card is left as it is.
- The view is a dialog, `aria-modal`, named "Play view", with the rest of
  the page `inert` while it is open. Its box, settled in Task 5b, is the
  visible part of the screen, the visual viewport: set from
  `window.visualViewport` on opening and again on its `resize` and `scroll`,
  so a browser's toolbars never cover the pitch, the bar or the close
  button. Without a visual viewport the stylesheet's `100svh` then `100dvh`
  stand in. Closing takes the box away. It asks for
  full screen and then for a landscape lock on opening, and on closing it
  unlocks the orientation and leaves full screen, each in its own try and
  catch. Leaving full screen from outside closes the view. While it is open,
  `body` gives up the transform `phone-frame.css` puts on it above 501 px,
  which would otherwise hold the view inside the bezel.
- The shell, settled in Task 4b: opening posts `prelude:play-view` to
  `index.html`, which drops the frame's safe-area padding and, at any width,
  its bezel: the frame takes the visible part of the screen, so a phone on
  its side, past the 501 px breakpoint, gets the whole of it for the
  picture. Settled in Task 5b, that is the shell's visual viewport, kept so
  as it changes, with `100svh` then `100dvh` standing in without it, because
  the card's own visual viewport is only ever the frame. The
  breakpoint itself is unchanged. The shell answers with the insets, read
  off a hidden box padded by `--safe-*`, since inside the bezel the frame's
  own padding is 0; the view keeps the close button and the bar's controls
  inside them, and the bar lies over the grass, translucent. Closing posts
  again, and the bezel, the frame's size and the padding come back.
- One playback: the view has no audio of its own. Its play button goes
  through the card's own play handler and its scrubber through the card's own
  seek, both handed over by `Prelude.whenCardPlayer`. Opening and closing
  never play, pause or seek.
- On opening the picture is drawn at once for the recording's position, with
  no pulse. While playing it is drawn again as each segment starts, which is
  the only time a pulse grows. A pause stops that and takes away a pulse
  still growing, and a seek draws the new time with no pulse.
- The bar is slim and translucent: play and pause and the scrubber. While
  playing it hides 2 s after the last tap and a tap brings it back; it never
  hides while paused or while a control in it has keyboard focus, read as
  `:focus-visible`, so a finger's tap does not hold it up. The collapse icon
  in the top corner is named "Close the play view"; Escape closes too, and
  closing gives focus back to the expand button with the recording still
  playing. Settled in Task 5b, the collapse icon never hides, not with the
  bar and not while playing: it sits inside the safe-area insets in both
  orientations, a 44 by 44 px target on a solid dark disc (`#101319`).
- Back, settled in Task 5b: opening pushes one history entry, so the back
  gesture, which on an iPhone with no full screen would leave the card,
  closes the view instead, with the recording left playing or paused as it
  was. Closing any other way (the collapse icon, Escape, leaving full
  screen) takes that entry away with `history.back()`, so a later back does
  not open the view. While an element is full screen Chromium holds the rest of the
  page out of reach, so the focus is given back again once full screen has
  been left.
- The listener's amber is the fan's own answer, `team_a` as the home team
  and `team_b` as the away team, not the slot's: a fan with a side who hears
  the neutral storyteller still sees their side in amber.
- No "Verified from play data" anywhere in the view.
- `tests/browser/test_the_play_view.py` runs every test in Chromium and in
  WebKit. With `is_mobile`, WebKit offers no full screen and no orientation
  lock, which is the iPhone's case.

**The narration, as it ships**

- One narration style for every persona. Three models were asked three ways
  for three registers and gave one register back each time, so the personas
  are separated by sound and not by text.
- `openai/gpt-oss-120b` is the active candidate, on the chat endpoint at
  `reasoning_effort` low. The endpoint and the effort travel with the
  candidate in `app/narration_config.py`, because a model id alone does not
  reach a model.
- The six narrations were written by the team and verified by the grounding
  check exactly as a model's would be. The authorship is disclosed beside each
  one and in `README.md`; the label is about whether the claims trace to the
  records, not about who put the words in that order.
- A telling opens on a name, and places the move at least `PLACES_WANTED`
  times. Both are acceptance rules in `scripts/narrator_candidates.py` and not
  in the check, because a narration that opens on "We" makes no false claim.
- A run against a paid model is capped in tokens and refuses to start without
  a cap, and the cap is tested before each call rather than after it.
- Copy the review file aside before any rerun. This is still not automated,
  and a run has already overwritten candidates it was meant to keep.
- What judges hear is recorded, never live. The six recordings are the
  fallback whether or not the API is up.

**The header, and the fan**

- The header says what the goal did to the score. It is the same line for a
  fan of either side and for a listener with none; allegiance picks the
  persona through `default_persona` and changes no word of the header.
- `ScoringMoment` carries the score before the moment as well as after it,
  passed by the caller and never derived, and a transition is read out of
  those two numbers and nothing earlier in the match.
- The header is never labelled. It is built from the kickoff time, the score
  and the listener's own answer, none of which is event data.
- The phase is a share of regulation time, so the rule outlives football.
  `tests/test_orchestrator.py::TestAnotherSport` is a sport that does not
  exist, and it fails if a 90 is ever written into the rule.
- A neutral listener has no score state and no outcome. Both raise rather than
  returning a third value.
- The name a fan types stays on the phone. It is added to the header after the
  narration has been generated, and is never sent to a model or a server.
- Prelude does not choose the match for the fan. There is no default match:
  the screens on `MATCH_REQUIRED` send a fan with no match to the list, and
  the header pill stays hidden until a match is chosen.
- The narrator outlives the tab, in `localStorage`. The allegiance and the
  name are answers about tonight and stay per session.

**The label**

- "Verified from play data" may appear only over narration whose claims trace
  back to the event data, exactly as written, with no partial credit and no
  softened variant. `CLAUDE.md` is where that rule lives.
- The narration is the one field on the moment card with no inline fallback
  copy, because it arrives under a label that says the data proves it. The
  paragraph and the label ship hidden and are revealed together by
  `showNarration`, and the block reserves its space so nothing moves.
- The play button ships disabled and is released by the same step that reveals
  the words.
- A data file records `"labelled": true`, the permission rather than the
  words. The label has one definition, `GROUNDING_LABEL` in
  `app/grounding.py`, which everything else imports, and the moment card's
  markup is the only other place the words are written as copy.
  `scripts/scan_copy.py` refuses them in a copy file.
- The claim count stands under the label and never apart from it. It is
  `check.claims_checked` out of `app/web/narrations.json`, which the freeze
  wrote and `tests/test_frozen_narrations.py` re-checks against `data/raw/`,
  so the number is the check's own. `showNarration` reveals the words, the
  label, the count and the play button in one step, and a slot with no usable
  count shows none of them.
- The agent's answer is the narration text exactly as `/buildup` returns it
  and nothing else: nothing before it, and after it no signature, no
  narrator's name, no label, no link and no closing sentence of its own. It
  never summarises, and if it cannot give the words in full it says so and
  gives none of them.

**The voice**

- `<prosody>` is ignored by Natural voices, pitch moves up and not down, and
  `<break>` works on one of the three voices. Those were measured, not
  inferred: an ignored control returns byte-identical audio.
- A delivery is per request, in `app/delivery.py`, keyed by persona and
  situation, because one voice does not read a goal for the listener's side
  and one against it the same way. The Buddy is never brighter or quicker when
  the other side scored, written as a comparison between its own two rows so
  it survives any pair of numbers picked by ear.
- The pronunciation table reaches the speech request and nothing else, and the
  guard is structural because neither failure announces itself.
- Vocabulary is looked up before it is heard. A spelling the dictionary gives
  more than one pronunciation for must be in `PRONUNCIATIONS` or on
  `CHECKED_NO_ENTRY_NEEDED`, so new words cannot reach a voice unreviewed.
- IBM bills the submitted length less its whitespace, which is
  `billed_characters`, and every budget is set on that count.
- The audio map is written from the files on disk rather than from the plan,
  so a run that stops part way leaves a map pointing only at real files.
- Each recording opens with half a second of silence, added by copying MP3
  frames rather than re-encoding, so the spoken samples are untouched.

**The ticket, the site and the type**

- The seats are settled: 1986 is Sec 108, Row 14, Seat 8, and 2022 is Sec 215,
  Row 9, Seat 6. They are demo fixture data, not play data, and carry no
  grounding obligation and no fourth input.
- A ticket code is a URL, `<site>/?ticket=<match>:<section>:<row>:<seat>`,
  built from the structured fields in `app/web/matches.json` so the code and
  the copy cannot drift, and each PNG is read back with a real decoder before
  it is written.
- A scanned code is a ticket only when the whole payload matches one this app
  holds. A typed seat is accepted as given, because where someone is sitting
  is theirs to state.
- There is one manual entry form, built in `app/web/manual-entry.js` and
  mounted by both screens. Reading a code does not start the match: Enter
  match on the ticket screen does.
- The camera needs a secure context, so the scanner works on the live site and
  on `localhost` and not off the filesystem.
- The label type scale is 13, 14 and 16 px, the manual entry fields are 16 px
  so iOS does not zoom on focus, and `user-scalable=no` and
  `maximum-scale=1.0` are gone from every screen because either one alone
  blocks pinch to zoom.
- The `<script id="tailwind-config">` block is one block and stays
  byte-identical across the screens; the design system rests on that. It
  carries `type="text/tailwind-config"`, so a browser parses it and does not
  run it, and `scripts/build_tailwind.py` compiles `app/web/tailwind.css` from
  it with Tailwind 3.4.17 and the forms and container queries plugins. The
  compiled file is committed, CI does not build it, and the step that fails on
  a dirty tree is what catches a stylesheet that no longer matches its config.
- Nothing a screen loads comes from another origin. The stylesheet, the four
  font families with every subset, jsQR and the icon set are committed, and
  `scripts/fetch_fonts.py` and `scripts/fetch_vendor.py` are the two scripts
  that reach outside to refresh them. jsQR's Subresource Integrity hash is
  checked at fetch time rather than at load time, because the script is same
  origin now.
- The tagline is one constant, `TAG` in `scripts/brand/build_svg.py`, and
  every file that carries it is drawn from there: the wordmark, the eleven
  startup images and `prelude_launch.svg`'s title. The shell's visible line
  and its `aria-label` are the two places it exists as text, and they are
  changed together. The retired phrase is a banned pattern in
  `scripts/scan_copy.py`, so it cannot come back to a screen.
- The mark is "Prelude." in Syne ExtraBold, white, with the "u" drawn as seven
  amber bars and the full stop amber. The icon is those seven bars alone, and
  they are outlines rather than text: an icon is rendered with no font
  loading. `scripts/brand/build_svg.py` draws every brand file from one set of
  numbers, with the two variable fonts committed beside it, and
  `scripts/make_icons.py` writes the icon set from two of them, reaching
  nothing. Both compare with `--check`, which `tests/test_the_mark.py` runs,
  and the two colours are read back out of the config block there. A PNG is
  compared pixel by pixel and not byte by byte, because Pillow encodes the
  same image a few bytes differently on Windows and on the Linux runner.
- The launch screen is the first frame of every load of the shell. The markup
  ships visible and the mark is inline, so it is up before any script has run
  and before any request of its own has been answered; it is one `role="img"`
  named "Prelude. Leave your seat. Not the game." that claims nothing, and
  the shell reads no storage at all. It is held 1.5 seconds on every full
  load, and it is off the screen by 2.5 seconds whatever the list did: the cap
  bounds the screen rather than the start of the fade, so the fade begins at
  2.2 seconds.
- Then the mark and the event list cross: the mark fades out over 300 ms while
  the list fades in over the same 300 ms, opacity and nothing else, and the
  list is revealed in the step that starts the fade rather than before it. A
  list already up behind a fading mark is a fade and not a crossfade.
- Ready is two things and the fade waits for both. `data-matches-loaded` is
  the renderer saying matches.json was answered; `data-painted` is the framed
  screen's own, set two animation frames after its `DOMContentLoaded`, and
  says one frame has been drawn with the app background and its stylesheet
  applied. The second is what keeps the list from being revealed white.
- A request for less motion keeps the fade. An opacity fade is not motion:
  nothing on either screen moves, scales, slides or spins, so the preference
  has nothing here to be about, and what it got instead was a hard cut from
  the mark to the list, which is the one thing in the sequence that reads as a
  jolt. There is no `prefers-reduced-motion` rule in the shell and no
  `matchMedia` branch in its script; anything added later that moves belongs
  behind that query. Task 34 specified no fade under `reduce` and that was
  wrong.
- Every Material Symbols span in `app/web/` is `aria-hidden="true"`, so a
  control's accessible name is the label a fan reads and never the glyph's
  own name. The rule is asked of the browser rather than of the markup:
  `tests/browser/test_the_accessible_names.py` reads the ligatures off the
  live DOM and the names out of `aria_snapshot`, on every screen, both
  matches, three listeners and three narrator states.
- No frame of a load is white, and the three things that make it so are in
  markup rather than in script, because the frames before any script has run
  are a state a fan can see. Every page sets the app background on `html` and
  `body` in its own head in front of every `<link>` it carries, the same bytes
  in all eight. The shell's iframe carries the same colour on the element,
  because the element is painted by the shell and the head by the screen. And
  the iframe is invisible until that screen says it has painted. The top of
  the screen is sampled across the launch in five states, the worst near-white
  share measured being the light text in the list's own header, and the
  sampler is itself checked against the defect forced on purpose.
- The launch screen is also eleven PNGs, one per iPhone screen in portrait,
  linked by the shell as `apple-touch-startup-image` behind a media query
  naming the screen's CSS size, its pixel ratio and portrait. iOS takes one
  only where the file is exactly that screen's own pixel size, and shows it
  while a web app opened from the home screen is starting. They are drawn by
  the brand script from `launch_layout`, which is the shell's own CSS rules as
  numbers, rather than from `prelude_launch.svg`: a screen that is not 390 by
  844 is not that file stretched, because the mark stays 300 CSS px wide and
  the CSS does not scale it. The two copies of those rules are held to each
  other by eleven screenshots: `tests/browser/test_the_launch_screen.py`
  renders the shell at each screen's own CSS size and pixel ratio and measures
  the drawing in it against that screen's own image. The eleven rather than
  one, because the layout is not a share of the screen, so one screen agreeing
  says nothing about the arithmetic on the other ten.
- The shell says it is a web app, in `apple-mobile-web-app-capable` and
  `mobile-web-app-capable`, without which iOS opens the home-screen icon in
  Safari's chrome and shows no startup image at all. Its status bar is
  `black-translucent` and its viewport carries `viewport-fit=cover`, so the
  page is the whole screen. That is what makes the startup image and the
  screen behind it one drawing: an opaque bar gives the page the area below it
  and leaves iOS to fit the full-screen image into that smaller area, so the
  mark comes up smaller in the image than the page draws it and then moves as
  the app takes over.
- The safe-area insets are the shell's to apply. iOS reports them to the shell
  and not to the screens, which are inside its iframe where `env()` is zero,
  so the shell reads the four into `--safe-top`, `--safe-right`,
  `--safe-bottom` and `--safe-left` and pads `#frame` by them: all seven
  screens clear the clock and the home indicator at once, and the desktop
  frame takes none. The launch screen is deliberately not inset, because it is
  the drawing the startup image has to match and that image is drawn for the
  whole screen; what is asked of it instead is that the mark and the tagline
  clear insets forced to 64 px at the top and 48 px at the bottom, measured on
  all eleven screens and at an Android viewport.
- Android opens the same way, and it is Chrome that draws the first screen
  there: the icon centred on the manifest's `background_color` with the name
  under it, for a `standalone` display. All three fields are asserted and so
  is the absence of white, both icon PNGs being drawn on `#101319` and holding
  no white pixel. The browser suite runs the launch at 412 by 915 as well as
  at the eleven iPhone sizes.
- The desktop stadium backdrop applies only above 501 px, and `body` is
  transparent above that breakpoint or the shell's base layer paints over it.
- The repo is private and the site is public. Pages from a private repo is a
  paid-plan feature, so anything `README.md` offers as evidence has to be
  runnable from a clone rather than from a GitHub link.
- No screen claims a sensor, a feed or a connection the code does not have.
  Four lines did, and two pills said the play data was connected and
  synchronising; `scripts/scan_copy.py` holds a pattern for each so none can
  return, and `scripts/check_match_copy.py` fails on any screen carrying the
  GPS badge. Both pills read "PLAY-BY-PLAY DATA" now, which is the phrase the
  list card already used for what the app holds.
- The share button sends a link and a line of text, and says so. It offered a
  clip, and there is no clip in this repo and no code that cuts one; the old
  label is a banned string in `scripts/scan_copy.py`. With a share sheet the
  sheet is handed the title, the match's own line and the card's URL. Without
  one the link goes to the clipboard and the button says "LINK COPIED" only
  once that write has resolved: `navigator.clipboard` is undefined outside a
  secure context and `writeText` can be refused, and neither says anything.
- A Material Symbol span holds a ligature, not a word, so one inside a control
  whose name comes from its contents is read out before the label. The two
  buttons in the moment card's deck were named "ios_share SHARE" and
  "replay_10 REPLAY 10S"; both icons carry `aria-hidden` now, and since
  Task 37 every other icon span in the app does too.
- A line of match copy that describes the play carries a `grounding` block,
  and the block is a claim about those words rather than about the goal:
  every key in it is read against `data/raw/`, every key has to be said in the
  words beside it, and every claim in the words has to have a key.
  `scripts/check_match_copy.py` holds all three, and a line anywhere else in
  `app/web/matches.json` that makes one of those claims fails for having no
  block behind it. The moment card's broadcast quote was the copy this came
  out of: nothing read it out of the data, and the 2022 one said a pass went
  "back to Mac Allister" where the feed records it going 36 yards forward.

**Credentials, and what nothing may read**

- The live credentials are outside the repo, at `~/.prelude/.env` or wherever
  `PRELUDE_ENV_FILE` points, read by `app/credentials.py` and nothing else. A
  path inside the working directory is refused rather than read, nothing
  prints a value, and the process environment wins over the file. `CLAUDE.md`
  carries the rule.
- The `.env` entry in `.gitignore`, the one in `.bobignore` and the
  `Read(./.env)` deny rule in `.claude/settings.json` stay as a second layer,
  for a file created at the repo root by habit. None of them is the live
  location.
- The hosted service reads no credentials and no environment variable. The
  commit `/health` reports arrives as a file the build writes.
- The tests make no network call. `tests/conftest.py` replaces `urlopen` and
  `socket.connect` with functions that raise, and loopback is the one
  exception, recorded in `LOOPBACK_HOSTS` with the reason.

**How work is checked**

- A task is not done until CI is green on its last commit, and green CI is
  necessary and not sufficient. `CLAUDE.md`'s "Before you report" says which
  of its items CI runs and which are read by hand.
- The slot rule is written twice, so the seven rows live in
  `tests/slot_rows.json` and both copies are held to that one table. Any rule
  written twice is held to the first copy by a table or by a read.
- A test value is a literal written next to the check, never derived from
  another value. Derived test data once made a passing run read as a defect.
- `tests/browser/` writes down no expected words and no expected file: the
  slot comes from `app.api.slot_for`, the words from
  `app/web/narrations.json` and the file from `hero.audio`. Three rules are
  asked of every frame a `MutationObserver` recorded, not only of the state
  the card settled in.
- A path a doc names before it is written goes on `DELIBERATELY_ABSENT` in
  `scripts/check_docs.py`, and the check runs both ways: when the file
  appears, the gate fails until the plan entry is rewritten as built work.
  The same list carries the other direction, for a path a task record names
  because the file existed when the record was written and a later task
  removed, and `SINCE_REMOVED` does the same for a line of screen copy. A
  record is not edited as the code moves on, so the list moves instead.
- Four of the five gates have no test of their own: their evidence is the
  counts they print and their exit code, and `docs/VERIFICATION.md` says so.
  `scripts/check_match_copy.py` is the exception, because its three rules
  about the words are a reading of the feed rather than a string comparison:
  `tests/test_match_copy_claims.py` moves one value at a time off the feed
  and asserts the gate reports it.
- `README.md` is the page a judge reads: pictures first, short sentences and
  a link wherever depth belongs, at most 150 lines and no sentence over 25
  words. Everything longer lives in `docs/` with one link from the README,
  and `docs/DOCUMENTS.md` is the index of all of it. A section moved out of
  the README goes into `scripts/check_docs.py`'s `DOCS` list in the same
  commit, so it keeps every check it had while it was in the README.
- The pictures in `README.md` are drawn by `scripts/make_docs_images.py` from
  the running app, not taken by hand. It serves `app/web/` itself and reaches
  each screen by tapping, so a state that cannot be reached by tapping cannot
  be photographed, and `--check` says whether the committed files are still
  what the app draws. It needs a browser, so it is not one of the five gates
  and CI does not run it.
- Shawn is asked whether to continue at the end of each task, after the exit
  commands have run.

**What is reserved or left alone**

- The EventFeed and moment-detection module is Bob's. Further work on moment
  detection is his, including the three orchestrator functions with no caller
  (`phase`, `score_state` and `outcome`), which stay where they are.
- The fan is the user and the venue operator is the customer, and
  `README.md` says so under "Who it's for". The operator's benefit is stated
  as a mechanism with no figure: spreading the rush on concessions and
  restrooms is for a pilot to measure. Nothing in the repo is built for an
  operator.
- The code is all rights reserved under a custom notice in `LICENSE`, chosen
  on 2026-11-21 over PolyForm Noncommercial because it also withholds
  modification and redistribution. It allows viewing, cloning and running to
  evaluate, judges named, and personal non-commercial learning. StatsBomb data
  and narration derived from it stay under StatsBomb's terms.
- Bob's part of Prelude is closed. Shawn took the Bobalytics export on
  2026-11-19, and one read-only session ran after it, a score against the lab
  rubric, whose 1.02 Bobcoins come from its screenshot. No further Bob session
  is planned. The module stays Bob's, and nothing replaces it. The Nov 19 row
  of the export was taken while that UTC day was in progress, so a later
  export could show a different figure for it; nothing retakes it.
- 2022 defining moments are periods 1 to 4 only, because a shootout has no
  buildup to narrate. `Moment` carries no period field.
- A set piece is narrated from `buildup`, which reaches back a possession, not
  from a widened `event_window`. A penalty's own possession holds one event,
  the kick.
- Match and season ids are resolved at runtime from the data, never hardcoded
  from memory.

### Settled decisions: the session model

These are decided, not open. Changing any of them changes what the app claims.

#### The app is always live

No screen says "demo", "historical", "archive" or "replay". The app presents a
match in progress, and `scripts/scan_copy.py` keeps those words out of the
screens and `matches.json`.

**That framing covers the clock and the LIVE tag, which describe the match,
and it covers nothing else.** It did not cover a badge claiming a satellite
fix, a button offering to sync live audio, a status line claiming a connection
and a readiness, or a confirm button saying it had connected to a venue feed.
Those four are gone and are in `scan_copy.py`'s banned list.

#### Two stages, then a single event

**Stage 1 is a list of today's events.** Both matches appear as pre-match
cards: teams, stadium, kickoff time and 0-0. Nothing from after kickoff is on
it, so no clock, no GPS badge and no date. Kickoff times are read from the
match index, 19:00 for 1986 and 17:00 for 2022, and `check_match_copy.py`
verifies them and the 0-0 against it.

**Stage 2 is one event for the session.** Confirming a card, or scanning a
ticket, fixes the match for the rest of the session; Live, the moment card and
Moments then show only that match. The match travels in the query string, for
example `?match=3869685`, and with none in the URL the default is 1986. Scan
ticket opens the scanner rather than the list, because a scanned ticket names
its own event. A
small "Change event" link on Live goes back to the list.

**The seat belongs to the ticket screen and to Live.** It is the fan's own
ticket rather than a claim about the match, which is why it carries no data
obligation. The badge that read "AT VENUE, GPS" beside it is gone from every
screen: `CLAUDE.md` names GPS presence as one of the three inputs and no code
in this repo reads a position.

#### One session clock

Each match has a `session_clock` sitting at its hero moment: the 55th minute
goal for 1986, Di Maria's for 2022. It is the single "now" for the session, and
no screen shows anything after it.

#### Live has two states

| | Before heading out | After the moment |
| --- | --- | --- |
| 1986 | 2H 52', ARG 1-0 ENG (was 48', 0-0; Bob's Task 8) | 2H 55', ARG 2-0 ENG |
| 2022 | 1H 35', ARG 1-0 FRA | 1H 36', ARG 2-0 FRA |
| Prompt | READY FOR BUILDUP, HEADING OUT | BUILDUP READY, OPEN THE BUILDUP |

Heading out is what moves the clock: it marks the moment reached and opens the
moment card. Returning to Live keeps the advanced clock and score, and the
step-away prompt has become a way back into the buildup. The state lives in
`sessionStorage` keyed by match, so it survives navigation without riding in
the URL; blocked storage degrades to the pre-moment state rather than throwing.

Both scores are recomputed from the events rather than trusted: the after score
counts goals at or before the clock, the before score counts goals strictly
earlier.

#### Moments stops at the clock

Moments lists only what has happened by the session clock, chronologically,
with the count following the list and the subtitle "Tonight so far".

| Match | Shown | Left off |
| ----- | ----- | -------- |
| 1986 | 2H 51', 2H 55' | Lineker's 81' |
| 2022 | 1H 23', 1H 36' | 2H 80', 2H 81', ET 108', ET 118' |

Chronological order is deliberate. Leading with the hero would rank one goal
above the others, and that is a verdict the app does not get to make.
`check_match_copy.py` fails if any entry falls after the clock.

#### The repo is private, the site is not

`github.com/sh4wnbk/prelude` is private. GitHub Pages is still enabled and the
site is still public: `https://sh4wnbk.github.io/prelude/` serves 200 to an
unauthenticated request, and the Pages config reports `public: true`.

Two consequences worth knowing. Pages from a private repo is a paid-plan
feature, so losing that plan would take the site down without any commit
causing it. And the source is no longer browsable alongside the demo, so the
live URL is the only thing a reader can reach: anything the README promises as
evidence has to be runnable from a clone, not a GitHub link.

### Verifying the app in a browser

`tests/browser/` is the standing answer and is run by naming it. What follows
is what a hand run still needs to know, because none of it is derivable from
the screens.

**Serve it, do not open the files.** `match-content.js` fetches
`app/web/matches.json`, so a screen opened off the filesystem fails that fetch
and falls back to inline copy. The fallback is deliberate and quiet, which
means a filesystem run looks like a working app while confirming almost
nothing. Serve `app/web/` instead:

    ..\..\.venv-prelude\Scripts\python.exe -I -m http.server 8099 --bind 127.0.0.1

The `?v=__V__` placeholder stays literal when the app is served this way,
since CI substitutes it only on deploy. The server ignores query strings, so
every asset still resolves.

**`data-match-rendered` on `documentElement` is the signal** that a screen
rendered from `matches.json` rather than falling back. Wait for it before
reading any value. It is not enough on the moment card: the narration arrives
in a second fetch of `narrations.json` that lands after that attribute is set,
so wait for the narration to equal the served slot's text by value.

**The state keys.** The step-away state is `sessionStorage` under
`prelude.moment.<match_id>`, set to `"1"`; a typed seat is JSON under
`prelude.ticket.<match_id>`; the allegiance and the name are
`prelude.listener.<match_id>` and `prelude.name`, per session; and the
narrator is `prelude.narrator` in `localStorage`, which outlives the tab.

**A delay has to be the server's, not the driver's.** A `time.sleep` inside a
Playwright route handler blocks the driver's own event loop, so a check
written that way reports a state that has already moved on.
`tests/browser/server.py` is where a delay, a refusal or a silence is set per
file, and it answers byte ranges `206` the way GitHub Pages does.

**Driving the scanner.** A camera cannot be clicked, so a QR image becomes a
`.y4m` clip and Chromium is launched with
`--use-fake-device-for-media-stream` and `--use-file-for-fake-video-capture`.
Edge on Windows ships no usable `BarcodeDetector`, so a real browser here
always takes the jsQR path; that branch is covered by substituting a stub
detector, one that works and one that fails. A denied camera is simulated by
making `getUserMedia` reject with the error name the browser would use.

**Four measurements that look like defects and are not.** Each one produced a
false failure before being run down, and each will recur:

- **Decorative glows read as horizontal overflow.** Each card carries an
  absolutely positioned blur outside its own box and clips it with
  `overflow-x: hidden`, while `getBoundingClientRect()` reports the unclipped
  geometry. The claim that matters is whether the document scrolls at all.
- **The framed body measures 422 px, not 390.** Above the 501 px breakpoint
  `phone-frame.css` sets `box-sizing: content-box` with a 16 px bezel, so the
  border box is 390 plus 32 while the screen area is exactly 390. Read
  `body.clientWidth`, not the bounding rect.
- **An icon in a downscaled screenshot reads as a missing glyph.** At 390 px
  the Live icons are 13 and 14 px, and a review copy scaled down turns them
  into featureless boxes. Judge an icon from the rendered file at full
  resolution.
- **A `wait_for_function` predicate that throws fails the wait outright.** A
  predicate reaching through `document.documentElement` or `getElementById`
  runs while the page is still navigating, so it must answer false rather than
  throw. A faster machine hits a window a slower one never does.

One further non-defect: the Moments filter row clips its last chip at 390 px,
because that row scrolls. The browser's own `/favicon.ico` request used to be
the second; every screen declares the mark now, so the browser stops guessing
and nothing 404s.

### Open items

Nothing here is blocking, and each item says what it would take. The groups
are the doc pass, Shawn's listening pass over the six recordings, the two
narrow readings a tuning pass would widen, where the fallback six and the
candidate runs are, the two accessibility items from Phase 2, what the build
does not say, and what the merge of `birds-eye` into `main` has to fix. The
headings say whose each one is.

#### For Phase 7's doc pass

Found while clearing the register and deliberately not fixed, because the
sweep stops here. Each one is a sentence or two, and none of them is wrong
about anything a fan or a judge touches:

| Where | What to settle |
| ----- | -------------- |
| `docs/VOICE.md`, "The four prosody fields are empty and marked unconfirmed" | `Persona` no longer carries those four fields: the delivery moved to `app/delivery.py`, eight rows, and all three personas carry `prosody_confirmed` true |
| `docs/VOICE.md`, "the only thing that can be stated while the table is empty" | the delivery table is full, so the sentence should say that the comparison is the right shape now that it is, not that it is all that can be said |
| "holds no values" in four more places | `.env.example` line 1, `docs/bob_brief.md`, `docs/IBM_STACK.md` and `README.md` still say it; the two Shawn approved are changed and these four are not |

#### Still open from Phase 5: Shawn listens to the six

**The six recordings are in the repo and the moment card plays them.** No
prosody is tuned until they have been heard. What to listen for, which is the
last line of Task 15: Di María, Álvarez, MacAllister, Cuciuffo and Beardsley,
and the pacing.

| File | Voice | Who hears it |
| ---- | ----- | ------------ |
| `3750191_storyteller_neutral.mp3` | Emma | a listener with no side, 1986 |
| `3750191_buddy_scored.mp3` | Ethan | a fan of Argentina, 1986 |
| `3750191_buddy_conceded.mp3` | Ethan | a fan of England, 1986 |
| `3869685_storyteller_neutral.mp3` | Emma | a listener with no side, 2022 |
| `3869685_buddy_scored.mp3` | Ethan | a fan of Argentina, 2022 |
| `3869685_buddy_conceded.mp3` | Ethan | a fan of France, 2022 |

They are in `app/web/assets/audio/` and can be played from there, or in the
app: open the moment card, answer "Who are you with" to hear that listener's
own telling, and the text on the card is the words the voice reads.

**What a retake would cost.** The six are 2,403 billed characters, so a full
rerun of all six is that again against the monthly allowance, and one slot
alone is 324 to 485. `scripts/tts_hero.py --plan` prints the figure without
sending anything, and a rerun of one file is not built: the script sends all
six. Re-recording after a wording change means the words change first, which
is `scripts/authored_narrations.py` and then
`scripts/freeze_narrations.py --authored --confirm`.

**The pronunciation table is the first thing a listening pass reaches.** It
holds `lead`, `minute`, `close` and `di`, and "minute" has still never been
spoken: the header says no minute, so nothing in these six says that word.
`app/pronunciation.py` has the reasoning and `scripts/check_vocabulary.py`
collects the six, so a word added to a narration arrives for review before it
reaches a voice.

#### What the reading of the six left open, if a tuning pass follows

Two readings in `app/narration_grammar.py` are narrower than the words a
writer naturally reaches for, and both were found by the six rather than
argued about:

| Said | What happens | What it would take |
| ---- | ------------ | ------------------ |
| "past Beardsley, on into the final third" | the place is read as being about the dribble past Beardsley, which is thirty yards short of it | `_about` may look at the move after a place when the move before it does not hold |
| "beat Butcher on the right" | "beat" is not a dribble claim, so Butcher is a bare name and the place is read off England's record | "beat" joins `PAST_MARKERS`, which makes it a claim everywhere it is said |

Both are Shawn's call and neither is needed by the six as they stand: the two
1986 lines say "past Butcher in the final third on the right" instead, which
is the same claim about the same records in words the reading can pair. The
wordings that met those refusals are kept in
`tests/test_authored_narrations.py`, so a change to either reading fails there
first.

**Rule 18 and the eight references.** The opener rule asks the first word to
name a player, a team or a country the records hold, and four of the eight
references open elsewhere: the 1986 and 2022 Argentina Buddies on "We", the
1986 Caller on "It" and the 2022 France Buddy on "In". They are still the
standard for the writing and are still checked word for word. Whether rule 18
should reach them is open and nothing has changed them.

**The Caller has a style and no recording.** `hero.voice_for` sends no
listener to it, so there are six slots rather than eight. Its style is in
`app/goal_call_prompt.py` and its two reference narrations are in
`tests/test_reference_narrations.py`, so adding the recording later is a
change to `hero.voice_for`, one more narration per goal and two more calls,
and not to the writing.

#### The fallback six and the model runs, which are not these

`scripts/fallback_narrations.py` holds the six Shawn kept from the first run
of 2026-11-05 and `docs/narration_runs/fallback_2026-11-05.md` is their
re-check. All six of those ground and none of them places the move, which is
what Task 14 built the places rule for; they are the earlier answer to the
same question and are kept because a run is never the only copy of a
narration.

`docs/narration_runs/authored_2026-11-07.md` is the six that are frozen, read
against the records, and the per-goal narration `openai/gpt-oss-120b` wrote is
still in `app/web/narrations.json` beside them and still re-checked by
`tests/test_frozen_narrations.py`.

#### The candidate runs, and where they are

**No watsonx call was sent in Task 15.** The review files outside the repo are
as Task 14 left them:

| Where | What is in it |
| ----- | ------------- |
| `C:\Users\shawn\prelude-review\narrator_candidates_2026-11-05.md` | Task 14's one kept candidate (2022 `buddy_conceded`) and the carried 2022 Storyteller |
| `C:\Users\shawn\prelude-review\narrator_candidates_2026-11-05.before-task14-20261105T2027.md` | the zones run's eight, including the five 1986 ones Task 14's run replaced |

**Copy both aside before any rerun.** It is still not automated.

**The rerun command, if a slot is to be asked again.** A slot a run produces
replaces its older self and a slot it does not touch is carried across:

```
.\.venv-prelude\Scripts\python.exe -I scripts\narrator_candidates.py --confirm --match 3750191 --slot buddy_scored --reasoning-effort low --per-slot 3 --max-retries 2 --max-total-tokens 20000
```

`--plan` prints what it would spend and sends nothing; `--confirm` sends it.
A run now also refuses a grounded telling that does not open on a name, which
is rule 18 and `opener_missing`.

#### Phase 5 backlog
Items found during Phase 2 that belong with the wiring, not before it:

- **Keyboard focus states.** `docs/DESIGN.md` records that focus is defined only
  on the picker's text inputs. Every button in the system has no focus style,
  and the toggle at `prelude_04_moments.html:263` sets `focus:outline-none` with
  no replacement, so it has no visible keyboard focus. This is a real
  accessibility gap and a cheap win on the design and usability axis.
- **The empty placeholders, what is left of them.** The moment card's
  `#timerReadout` fills while the recording plays, and so does the Moments
  hero card's clock, since Task 32 gave both screens one player. The Moments
  meta badges are still present and empty, and so is the clock on a card with
  no recording, which is correct: there is no time to show.

#### Still open: what the build does not say

- **`scripts/make_docs_images.py` is not run by CI.** A screen that changes
  leaves the README's pictures stale until someone runs `--check` by hand. It
  needs a browser, which is why it is not one of the gates.
- **The README's top row is three 780-pixel screenshots** in a three-column
  table, so GitHub shows them small. A narrower render, or two rows, would
  read better on a phone.
- **CI does not run on a schedule.** A push is the only thing that runs it, so
  a dependency that breaks under a new release is found by the next push
  rather than by a nightly run. That is a decision about Actions minutes on a
  repository that is still private.
- **The smoke workflow cannot be made to fail by a failing deploy.** It is
  skipped when the Pages job did not succeed, which is right, but that means a
  deploy that succeeded and published the wrong thing is the only case it
  catches. A Pages job that fails is already red on its own.
- **The smoke subset now opens the launch screen.** Task 35 added the mark,
  the web-app meta tags, the eleven startup images, the white sampling and the
  list up once the mark is gone, and the run after `061e2ee` held all eight
  against <https://sh4wnbk.github.io/prelude/>. What it still cannot say is
  anything about iOS: it drives headless Chromium, the same as the suite.

#### On `birds-eye`: what the picture leaves open

Carried from Tasks 3 to 3c; none is wrong about anything drawn.

- "Under pressure from X" does not name a player for a flag, because only a
  free name, "past X" and a chain do; in the six slots every drawn player is
  named another way, so no flag is missing today.
- 1986 `buddy_scored` draws no actor path: none of its segments claims a
  Carry. That is the segments, not the renderer.
- A player can have two circles side by side where a pass ends and their next
  record starts a little away from it; each is a record's own location.
- The test page `tests/browser/pages/birdseye.html` sets sans-serif, so the
  eight picture-only renders are not in the app's body font; the play view
  and its two renders are.
- The bar lies over the grass, so while it shows it can cover the bottom of
  the pitch and a circle there; flags keep off it, circles and lines do not.

#### For Task 6, the merge of `birds-eye` into `main`

- **`main`'s Next first action and the submission checklist are stale.**
  Prelude was submitted on 2026-11-19, and both still read as though it is
  waiting to be: the next action points at item 2 of the checklist, and the
  checklist says it is kept until submission. Fix both in the merge commit.

## Next first action

**On the `birds-eye` branch, Shawn's third phone test is next.** Task 5,
lines that draw themselves and the browser suite for the play view, and
Task 5b, what the second phone test found (the view fitted to the visible
screen, a close button that never hides, back to close, and the new line
style), are done and pushed; their record is Last task below. The first
action is Shawn opening the view on his phone, served from this worktree
as Last task gives it, with the browser's toolbars showing, and trying the
close button and the back gesture. **Then Task 6, the merge of `birds-eye` into
`main`, and only on Shawn's go-ahead**: nothing on the branch reaches `main`
or the deployed site before he says so. Open items, under "For Task 6", carries
what the merge has to do. `main` is unchanged by the branch, so everything
that follows in this section still describes `main`.
**The app is finished for the demo, it claims only what the code does, the
build checks it, and `README.md` is now the page a judge reads.** Every
overclaiming line is gone, every line that describes the play is held to the
feed both ways, the moment card says how many claims the check traced, the
screens carry their own stylesheet, fonts, icon and QR reader, the shell opens
on the mark and crossfades into the event list with no white frame, and every
icon is hidden from a screen reader so a control is named by its label. CI
runs both suites and the five gates on every push, and the smoke workflow
checks the deployed site and the hosted API after every deploy.

**The first action is item 2 of the submission checklist below.** Item 1 is
done. Nothing in the app is waiting on a change; what is left is the four
things only Shawn can do, in the order they have to happen.

**Then the rest of Phase 7**, which `docs/history/the_plan_as_agreed.md`
carries in full: Shawn records the film and finishes the deck, and Claude Code
does a final recon from a fresh session.

**Still open from Phase 5**, and unchanged by the README pass: Shawn listens
to the six recordings, and the tuning pass that would follow if one of them is
wrong. The open items above carry what each one would need.

## The submission checklist

**Kept here until Prelude is submitted, then deleted in the same commit.**
Five things, in this order, and the first two have to happen before the last
three mean anything.

| # | What | Who | Done when |
| - | ---- | --- | --------- |
| 1 | Export Bobalytics once, from User scope over the full lab period, and commit the CSV | Shawn | done on 2026-11-19: both CSVs are in `bob_sessions/`, and every row of its table has a figure; the export totals by day, so ten of them are day totals |
| 2 | Make the repository public | Shawn | <https://github.com/sh4wnbk/prelude> opens signed out |
| 3 | Turn `PRELUDE_KEEPALIVE` on, under Settings, Secrets and variables, Actions, Variables | Shawn | the variable reads `on`, and the keepalive workflow has a green run after it |
| 4 | Check the live API and the Orchestrate agent after the flip | Shawn | `/health` answers without a cold wait, and the agent answers on both matches |
| 5 | Add the demo video link to `README.md` | Shawn, or Claude Code given the link | done on 2026-11-19: the video and the slides are linked under the live demo link, both on Google Drive |

**Why that order.** The keepalive is metered on a private repository, 144
minutes a day, which is why item 3 waits for item 2. The agent check in item 4
is what proves the keepalive works, so it comes after the flip rather than
before it. The Bobalytics export is first because it is the one item whose
timing is not Shawn's: it is taken once, at the end of the lab period.

**Until item 3 is done**, the standing note at the top of Current state still
applies: open `/health` by hand and wait for the ok before testing a tool,
recording the demo or handing the URL to a judge.

## Last task: lines that draw themselves, the browser suite, and the second phone test (Tasks 5 and 5b, `birds-eye`)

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
## History

`docs/history/` holds every task record before the one above, unchanged.
`docs/history/README.md` is the index and the ledger of where each archived
decision now lives.

| File | What is in it |
| ---- | ------------- |
| `docs/history/task_4_the_button_and_the_play_view.md` | the button and the play view: the dialog, one playback, the bar, the CSS rotation Task 4b took out and the pitch above the bar it replaced |
| `docs/history/tasks_3_3b_and_3c_the_renderer.md` | the renderer and the football adapter, the picture as designed and making it read: the two scripts, the test page, the eight renders, the recipient drawn for a completed pass and the deviations agreed with Shawn |
| `docs/history/task_2_the_segment_timings.md` | when each segment is spoken: the alignment script, its three deviations, the timings file and the test that needs no audio tools |
| `docs/history/tasks_1_and_1b_the_play_segments.md` | the play segments: the module, the three deviations from its spec, the segments file, the records and `draw_from` |
| `docs/history/the_readme_claims_and_the_bobalytics_export.md` | the README's three corrected claims, and the Bobalytics export that closed Bob's part |
| `docs/history/task_37_the_readme.md` | the README cut to a page a judge skims, six sections moved into `docs/`, the pictures drawn from the running app, and every icon hidden from a screen reader |
| `docs/history/task_36_the_tagline.md` | the tagline changed in one constant, every brand file redrawn from it, and the old phrase made banned copy |
| `docs/history/task_35_the_launch_on_a_phone.md` | the status bar, the safe-area insets, all eleven startup images checked, the no-white guarantee and the crossfade |
| `docs/history/task_34_the_share_button_and_the_launch_screen.md` | the share button that offered a clip, the accessible name a Material Symbol was inside, the launch screen's hold, fade and cap, and the eleven startup images |
| `docs/history/task_32_what_the_app_claims.md` | the four lines that claimed more than the code does, the claim count under the label, the compiled stylesheet and the committed fonts, one player for both screens, the first mark and the first launch screen |
| `docs/history/task_33_the_brand.md` | the brand given to the build, the icon set drawn from it, the launch screen, the broadcast quote removed and the six lines of match copy that were not held to the feed |
| `docs/history/phase1-3_scaffold_data_and_eventfeed.md` | the scaffold, the fetch, the data check, and Bob's EventFeed |
| `docs/history/phase4_narration_and_orchestrator.md` | the provider layer, the prompt, the grounding check, the personas, the model comparison and the orchestrator |
| `docs/history/phase5_voice_and_the_six.md` | the Text to Speech probe, the pronunciation table, the hero run that was refused, and the freeze |
| `docs/history/task_30_the_browser_suite_and_the_build.md` | the play button that waits for its words, the Moments hero card's recording, `tests/browser/`, CI on every push and the smoke workflow |
| `docs/history/data_check_and_screen_scan.md` | what the data said, and the copy claims that did not survive it |
| `docs/history/deviations.md` | where Phases 1 and 2 departed from the task list |
| `docs/history/the_ticket_flow_and_the_published_site.md` | the tickets, the scanner, the ticket screen, the deploy, the type scale and the backdrop |
| `docs/history/verifying_the_app_in_a_browser.md` | the hand-rolled browser method `tests/browser/` replaced |
| `docs/history/the_plan_as_agreed.md` | the Plan, task by task, and the Phase 5 to 7 outlines |
| `docs/history/tasks_11_to_29.md` | Task 29 back to the second Task 11 list |
| `docs/history/phase6_handover_and_the_doc_sweep.md` | the Orchestrate handover and the sweep that closed Phase 5 |
| `docs/history/tasks_7_to_10_and_bob_sessions.md` | the candidate runs later runs replaced, and every Bob session with its brief |
