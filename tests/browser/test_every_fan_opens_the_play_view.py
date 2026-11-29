"""The play view for every fan and in every state, in Chromium and in WebKit.

`tests/browser/test_the_play_view.py` holds what the view is; this file
holds it for everyone who can open it. Every test runs twice, once in
headless Chromium and once in headless WebKit, at 390 by 844.

**The matrix.** Both matches, for team_a, team_b and neutral, with the
narrator unset, Storyteller and Buddy. Each fan opens the view four times:
at the start, mid-narration while playing, while paused, and after the
end. Each time:

* the recording's `currentTime` and paused state are the same after
  opening as before it (while playing, it has only moved on by the time
  that passed), and again after closing;
* the marks drawn are exactly the records `draw_from` gives to the
  segments started by the time the picture is drawn for, and nothing else;
  every line of a segment started before opening is drawn in full;
* no "Verified from play data" anywhere in the view.

**The states.** Reduced motion draws the finished picture with no
animation; a slow network (matches.json and narrations.json each 2 s late)
never offers the button before the narration shows; a failed fetch of
play_segments.json or segment_timings.json leaves no button and nothing
broken on the card; a refresh with the view open brings the card back with
the view closed; a closed and reopened tab brings the card back for a new
listener with the view closed and working.

**The drawing.** While playing, a line is seen part drawn, between zero and
full; after a scrub, every spoken line is full in the first picture drawn;
at the 1986 Butcher duel, Butcher's X is above Maradona's circle.

The rule that "Verified from play data" waits for the frozen narration is
`tests/browser/test_the_label_waits.py`, which this file leaves as it is.
"""

import json

import pytest

from tests.browser.conftest import (
    LISTENERS, NARRATORS, PLAY_OFFERED, VIEWPORT, WEB, track_reads,
)
from tests.browser.test_birdseye import READ
from tests.browser.test_the_play_view import (  # noqa: F401  fixtures
    LABEL, OPEN_OFFERED, card, engine, starts,
)

SEGMENTS = json.loads((WEB / "play_segments.json").read_text(encoding="utf-8"))
MATCHES = tuple(sorted(SEGMENTS["matches"]))

EVERY_FAN = tuple(
    (match_id, listener, narrator)
    for match_id in MATCHES
    for listener in LISTENERS
    for narrator in NARRATORS
)

#: Keeps the card's player on the page as `window.__card`.
HOLD = """() => new Promise((done) => Prelude.whenCardPlayer((card) => {
  window.__card = card; done(card.slot);
}))"""

#: The recording, and the wall clock it was read at.
NOW = """() => ({at: window.__card.controls.audio.currentTime,
               paused: window.__card.controls.audio.paused,
               ended: window.__card.controls.audio.ended,
               wall: performance.now()})"""

DRAWN_ONCE = (
    "() => !document.getElementById('playView').hidden && "
    "document.getElementById('playViewSurface').hasAttribute('data-drawn-at')"
)

#: What the view shows: the time its picture is drawn for, the marks, any
#: other element in the renderer's layers, each line's segment and how far
#: it is drawn, and every word a fan or a reader can get from the view.
PICTURE = """() => {
  const surface = document.getElementById('playViewSurface');
  const view = document.getElementById('playView');
  const drawn = (%s)();
  return {
    drawnAt: Number(surface.getAttribute('data-drawn-at')),
    marks: drawn.marks, other: drawn.other,
    lines: Array.from(surface.querySelectorAll('[data-line]')).map((g) => ({
      mark: g.getAttribute('data-mark'), step: Number(g.getAttribute('data-step')),
      grown: Number(g.getAttribute('data-grown'))})),
    words: view.innerText + ' ' + view.textContent + ' ' +
      Array.from(view.querySelectorAll('[aria-label]'))
        .map((e) => e.getAttribute('aria-label')).join(' '),
  };
}""" % READ

#: Installed once the view is open: every value `data-grown` takes, with the
#: rendered length of its line, every pulse, and for each picture drawn
#: (each change of `data-drawn-at`) every line as it stands in that
#: picture, read before the next frame.
WATCH_THE_VIEW = """() => {
  const surface = document.getElementById('playViewSurface');
  window.__seen = {grown: [], pulses: 0, pictures: []};
  const length = (g) => { const l = g.querySelector('line:not([data-under])');
    const n = (k) => Number(l.getAttribute(k));
    return Math.hypot(n('x2') - n('x1'), n('y2') - n('y1')); };
  new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === 'attributes' && r.attributeName === 'data-grown') {
        window.__seen.grown.push({value: Number(r.target.getAttribute('data-grown')),
                                  length: length(r.target)});
      }
      if (r.type === 'attributes' && r.attributeName === 'data-drawn-at') {
        window.__seen.pictures.push({
          at: Number(surface.getAttribute('data-drawn-at')),
          lines: Array.from(surface.querySelectorAll('[data-line]')).map((g) => ({
            step: Number(g.getAttribute('data-step')),
            grown: Number(g.getAttribute('data-grown'))}))});
      }
      for (const added of r.addedNodes || []) {
        if (added.nodeType === 1 && added.hasAttribute('data-pulse')) window.__seen.pulses += 1;
      }
    }
  }).observe(surface, {subtree: true, childList: true, attributes: true,
                      attributeFilter: ['data-grown', 'data-drawn-at']});
}"""

#: Installed before the page's scripts: every state of the expand button
#: beside whether the narration is shown, at every mutation.
WATCH_THE_BUTTON = """
window.__buttonFrames = [];
(function () {
  function read() {
    const button = document.getElementById('playViewOpen');
    const words = document.querySelector('[data-field="hero_narration"]');
    if (!button || !words) return;
    window.__buttonFrames.push({
      usable: !button.disabled && !button.hidden,
      hidden: button.hidden,
      words: getComputedStyle(words).display !== 'none',
    });
  }
  const observer = new MutationObserver(read);
  document.addEventListener('DOMContentLoaded', function () {
    read();
    observer.observe(document.documentElement, {
      subtree: true, childList: true, characterData: true, attributes: true,
      attributeFilter: ['style', 'class', 'disabled', 'hidden'],
    });
  });
})();
"""

#: The card as a fan reads it.
CARD = """() => {
  const words = document.querySelector('[data-field="hero_narration"]');
  const label = document.querySelector('[data-field="hero_label"]');
  return {
    text: words ? words.textContent : null,
    wordsShown: !!words && getComputedStyle(words).display !== 'none',
    labelShown: !!label && getComputedStyle(label).display !== 'none',
    play: document.getElementById('playBtn').disabled,
    button: (({hidden, disabled}) => ({hidden, disabled}))(
      document.getElementById('playViewOpen')),
  };
}"""

#: Anything the open view leaves on the page after it is gone.
LEFT_OVER = """() => ({
  hidden: document.getElementById('playView').hidden,
  pageClass: document.documentElement.classList.contains('pv-open-page'),
  inert: Array.from(document.querySelectorAll('[inert]')).map((e) => e.tagName + '#' + e.id),
})"""


def seek(page, ms):
    """Seek the card's recording to `ms`, through the card's own seek."""
    page.evaluate(
        "(ms) => window.__card.controls.seek(ms / 1000 / window.__card.controls.length())",
        ms,
    )
    page.wait_for_function(
        "(ms) => Math.abs(window.__card.controls.audio.currentTime * 1000 - ms) < 250",
        arg=ms,
    )


def toggle(page):
    """Press play or pause: the card's button, or with the view open (and the
    card inert behind it) the handler the view's own button goes through."""
    if page.evaluate("() => document.getElementById('playView').hidden"):
        page.click("#playBtn")
    else:
        page.evaluate("() => window.__card.controls.toggle()")


def play(page):
    toggle(page)
    page.wait_for_function("() => !window.__card.controls.audio.paused")


def pause(page):
    toggle(page)
    page.wait_for_function("() => window.__card.controls.audio.paused")


def spoken(match_id, slot, ms):
    """The records `draw_from` gives to the segments started by `ms`."""
    times = starts(match_id, slot)
    draw_from = SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"]
    return {one for one, at in draw_from.items() if times[at] <= ms}


def open_and_check(page, match_id, slot):
    """Open the view and hold what it shows, then close it; answers the
    picture it opened on."""
    before = page.evaluate(NOW)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    after = page.evaluate(NOW)
    seen = page.evaluate(PICTURE)
    assert after["paused"] == before["paused"], (before, after)
    if before["paused"]:
        assert after["at"] == before["at"], (before, after)
    else:
        elapsed = (after["wall"] - before["wall"]) / 1000
        assert 0 <= after["at"] - before["at"] <= elapsed + 0.25, (before, after)
    assert set(seen["marks"]) == spoken(match_id, slot, seen["drawnAt"]), seen["drawnAt"]
    assert seen["other"] == []
    times = starts(match_id, slot)
    spoken_lines = [one for one in seen["lines"] if times[one["step"]] <= before["at"] * 1000]
    assert all(one["grown"] == 1 for one in spoken_lines), spoken_lines
    if before["paused"]:
        assert all(one["grown"] == 1 for one in seen["lines"]), seen["lines"]
    assert LABEL.lower() not in seen["words"].lower()
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    closed = page.evaluate(NOW)
    assert closed["paused"] == before["paused"]
    if before["paused"]:
        assert closed["at"] == before["at"]
    return seen


# --- the matrix --------------------------------------------------------------


@pytest.mark.parametrize("match_id,listener,narrator", EVERY_FAN)
def test_every_fan_opens_the_view_at_the_start_mid_way_paused_and_after_the_end(
    card, expected, match_id, listener, narrator,
):
    page = card(match_id, listener=listener, narrator=narrator)
    slot = page.evaluate(HOLD)
    assert slot == expected(int(match_id), listener, narrator)["slot"]
    times = starts(match_id, slot)

    # At the start, before any play.
    at_start = open_and_check(page, match_id, slot)
    assert at_start["drawnAt"] < times[0] and at_start["marks"] == []

    # Mid-narration, playing.
    middle = times[len(times) // 2]
    seek(page, middle - 300)
    play(page)
    page.wait_for_function(track_reads("valuenow", "v > %s" % ((middle + 200) / 1000)))
    mid = open_and_check(page, match_id, slot)
    assert mid["drawnAt"] >= middle

    # Paused.
    pause(page)
    paused = open_and_check(page, match_id, slot)
    assert paused["drawnAt"] >= mid["drawnAt"]

    # After the end.
    length = page.evaluate("() => window.__card.controls.length()")
    seek(page, length * 1000 - 400)
    play(page)
    # WebKit reports `ended` a moment before `paused`, and settles the
    # position as it pauses, so both are waited for and then a little more.
    page.wait_for_function(
        "() => window.__card.controls.audio.ended && window.__card.controls.audio.paused",
        timeout=15000)
    page.wait_for_timeout(300)
    ended = open_and_check(page, match_id, slot)
    assert set(ended["marks"]) == set(
        SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"])
    assert page.errors == []


# --- the states --------------------------------------------------------------


@pytest.mark.parametrize("match_id", MATCHES)
def test_under_reduced_motion_the_picture_jumps_and_ends_finished(card, match_id):
    page = card(match_id, reduced=True)
    slot = page.evaluate(HOLD)
    times = starts(match_id, slot)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    page.evaluate(WATCH_THE_VIEW)
    seek(page, times[1] - 200)
    play(page)
    page.wait_for_function(track_reads("valuenow", "v > %s" % ((times[3] + 800) / 1000)))
    pause(page)
    seen = page.evaluate("() => window.__seen")
    assert seen["pulses"] == 0
    assert seen["grown"] and all(one["value"] == 1 for one in seen["grown"]), seen["grown"]
    assert all(line["grown"] == 1 for picture in seen["pictures"] for line in picture["lines"])
    seek(page, page.evaluate("() => window.__card.controls.length()") * 1000)
    page.wait_for_function(
        "(ms) => Number(document.getElementById('playViewSurface')"
        ".getAttribute('data-drawn-at')) >= ms", arg=times[-1])
    finished = page.evaluate(PICTURE)
    assert set(finished["marks"]) == set(
        SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"])
    assert all(one["grown"] == 1 for one in finished["lines"])
    assert page.evaluate("() => window.__seen.pulses") == 0
    assert page.errors == []


@pytest.mark.parametrize("match_id", MATCHES)
def test_a_slow_network_never_offers_the_button_before_the_narration(
    card, plan, expected, match_id,
):
    plan.delay["matches.json"] = 2.0
    plan.delay["narrations.json"] = 2.0
    page = card(match_id, wait=False, scripts=(WATCH_THE_BUTTON,))
    page.wait_for_function(OPEN_OFFERED, timeout=20000)
    frames = page.evaluate("() => window.__buttonFrames")
    assert frames
    assert [one for one in frames if one["usable"] and not one["words"]] == []
    slot = page.evaluate(HOLD)
    assert slot == expected(int(match_id), "neutral")["slot"]
    seen = open_and_check(page, match_id, slot)
    assert seen["drawnAt"] < starts(match_id, slot)[0] and seen["marks"] == []
    assert page.errors == []


@pytest.mark.parametrize("failing", ["play_segments.json", "segment_timings.json"])
def test_a_failed_drawing_file_leaves_no_button_and_the_card_whole(
    card, plan, expected, failing,
):
    plan.status[failing] = 503
    page = card("3750191", wait=False, scripts=(WATCH_THE_BUTTON,))
    page.wait_for_function(PLAY_OFFERED, timeout=15000)
    page.wait_for_function("() => document.getElementById('playViewOpen').hidden")
    state = page.evaluate(CARD)
    want = expected(3750191, "neutral")
    assert state["text"] == want["text"]
    assert state["wordsShown"] and state["labelShown"] and state["play"] is False
    assert state["button"]["hidden"] is True
    assert page.locator("#playViewOpen").is_visible() is False
    assert not any(one["usable"] for one in page.evaluate("() => window.__buttonFrames"))
    page.evaluate(HOLD)
    play(page)
    page.wait_for_function(track_reads("valuenow", "v > 0.5"))
    assert page.evaluate("() => document.getElementById('playView').hidden")
    assert page.errors == []


@pytest.mark.parametrize("match_id", MATCHES)
def test_a_refresh_with_the_view_open_brings_the_card_back_closed(card, match_id):
    page = card(match_id)
    slot = page.evaluate(HOLD)
    seek(page, starts(match_id, slot)[2] + 10)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    page.reload(wait_until="commit")
    page.wait_for_function(OPEN_OFFERED)
    assert page.evaluate(LEFT_OVER) == {"hidden": True, "pageClass": False, "inert": []}
    state = page.evaluate(CARD)
    assert state["wordsShown"] and state["labelShown"] and state["play"] is False
    assert page.evaluate(HOLD) == slot
    seen = open_and_check(page, match_id, slot)
    assert seen["drawnAt"] < starts(match_id, slot)[0] and seen["marks"] == []
    assert page.errors == []


@pytest.mark.parametrize("match_id", MATCHES)
def test_a_closed_and_reopened_tab_brings_the_card_back_closed(
    card, expected, match_id,
):
    page = card(match_id, listener="team_a", narrator="storyteller")
    page.evaluate(HOLD)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    stored = page.context.storage_state()
    page.context.close()
    again = card(match_id, storage_state=stored)
    # A new tab is a new listener; the narrator is a standing choice.
    slot = again.evaluate(HOLD)
    assert slot == expected(int(match_id), "neutral", "storyteller")["slot"]
    assert again.evaluate(LEFT_OVER) == {"hidden": True, "pageClass": False, "inert": []}
    seen = open_and_check(again, match_id, slot)
    assert seen["drawnAt"] < starts(match_id, slot)[0] and seen["marks"] == []
    assert again.errors == []


# --- the drawing -------------------------------------------------------------


def first_step_with_a_line(match_id, slot):
    """The first segment that draws a record with a line, with time before
    the next segment for the line to be seen growing."""
    records = SEGMENTS["matches"][match_id]["records"]
    draw_from = SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"]
    times = starts(match_id, slot)
    for step in range(len(times) - 1):
        if times[step + 1] - times[step] < 300:
            continue
        if any(at == step and records[one]["type"] in ("Pass", "Carry", "Shot")
               for one, at in draw_from.items()):
            return step
    raise AssertionError("no segment draws a line")


@pytest.mark.parametrize("match_id", MATCHES)
def test_while_playing_a_line_is_seen_part_drawn(card, match_id):
    page = card(match_id)
    slot = page.evaluate(HOLD)
    times = starts(match_id, slot)
    step = first_step_with_a_line(match_id, slot)
    seek(page, times[step] - 300)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    page.evaluate(WATCH_THE_VIEW)
    play(page)
    page.wait_for_function(track_reads("valuenow", "v > %s" % ((times[step + 1] + 100) / 1000)))
    pause(page)
    grown = page.evaluate("() => window.__seen.grown")
    part = [one for one in grown if 0 < one["value"] < 1]
    assert part, grown
    assert all(one["length"] > 0 for one in part)
    mine = [one for one in page.evaluate(PICTURE)["lines"] if one["step"] == step]
    assert mine and all(one["grown"] == 1 for one in mine), mine
    assert page.errors == []


@pytest.mark.parametrize("match_id", MATCHES)
def test_after_a_scrub_every_spoken_line_is_full_in_the_first_picture(card, match_id):
    page = card(match_id)
    slot = page.evaluate(HOLD)
    times = starts(match_id, slot)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    page.evaluate(WATCH_THE_VIEW)
    play(page)
    target = times[-2] + 50
    seek(page, target)
    page.wait_for_function(
        "(ms) => window.__seen.pictures.some((p) => p.at >= ms)", arg=target - 60)
    pause(page)
    pictures = page.evaluate("() => window.__seen.pictures")
    first = [p for p in pictures if p["at"] >= target - 60][0]
    assert first["lines"]
    spoken_lines = [one for one in first["lines"] if times[one["step"]] <= first["at"]]
    assert spoken_lines and all(one["grown"] == 1 for one in spoken_lines), first
    assert page.errors == []


#: The actor of the dot drawn on top at a point on the surface.
ON_TOP_IN_VIEW = """([x, y]) => {
  const svg = document.getElementById('playViewSurface');
  const p = svg.createSVGPoint(); p.x = x; p.y = y;
  const s = p.matrixTransform(svg.getScreenCTM());
  const node = document.elementsFromPoint(s.x, s.y)
    .map((el) => el.closest('[data-node="dot"]')).find(Boolean);
  return node ? node.getAttribute('data-actor') : null;
}"""


def test_at_the_1986_butcher_duel_the_x_is_above_maradonas_circle_in_the_view(card):
    page = card("3750191")
    slot = page.evaluate(HOLD)
    assert slot == "storyteller_neutral"
    seek(page, starts("3750191", slot)[4] + 10)
    page.click("#playViewOpen")
    page.wait_for_function(DRAWN_ONCE)
    butcher = page.evaluate(
        "() => { const g = document.querySelector('#playViewSurface "
        "[data-node=\"dot\"][data-actor=\"Terry Butcher\"]'); "
        "return [Number(g.getAttribute('data-cx')), Number(g.getAttribute('data-cy'))]; }"
    )
    assert page.evaluate(ON_TOP_IN_VIEW, butcher) == "Terry Butcher"
