"""The play view on the moment card: the button, the view and its controls.

`app/web/play-view.js` puts the bird's-eye picture full screen over the
card, with the card's own recording behind its controls. What is held here:

* the button is named "Open the play view", its icon hidden from a reader;
  it is disabled until the narration is shown, and stays disabled when the
  narration never arrives;
* the view opens and closes by its button and by Escape, is a modal dialog
  named "Play view", and closing gives focus back to the button with the
  recording still playing;
* opening never plays, pauses or seeks: the position and the paused state
  are the same before and after, paused and playing;
* the content is turned 90 degrees in a portrait viewport, 390 by 844, and
  not in a landscape one, 844 by 390, and the picture is drawn for the time
  the recording is at;
* the bar hides 2 s after the last tap while playing, comes back on a tap,
  and does not hide while paused or while it has keyboard focus;
* the flags use the app's body font, and in the rotated view no flag meets a
  line, a node or another flag at any segment start, for all six slots;
* no "Verified from play data" anywhere in the view.

The full matrix, every match and listener and narrator in every state, is
the next task's; this is what Task 4 asked for.
"""

import json

import pytest

from tests.browser.conftest import (
    AUDIO_SHIM, MOMENT_CARD, PICKER, VIEWPORT, WEB, track_reads,
)
from tests.browser.test_birdseye import READ, clashes, meets

LANDSCAPE = {"width": 844, "height": 390}
LABEL = "Verified from play data"

SEGMENTS = json.loads((WEB / "play_segments.json").read_text(encoding="utf-8"))
TIMINGS = json.loads((WEB / "segment_timings.json").read_text(encoding="utf-8"))

#: The fan who hears each slot: the side they are with and the narrator they
#: chose. `hero.voice_for` in matches.json sends team_a to `buddy_scored`
#: and team_b to `buddy_conceded` once Buddy is chosen, and a neutral fan
#: with no narrator to `storyteller_neutral`; the test checks the card
#: resolved the slot it expects rather than trusting this table.
FAN_FOR_SLOT = {
    "buddy_scored": ("team_a", "buddy"),
    "buddy_conceded": ("team_b", "buddy"),
    "storyteller_neutral": ("neutral", None),
}

EVERY_SLOT = tuple(
    (match_id, slot)
    for match_id in sorted(SEGMENTS["matches"])
    for slot in sorted(SEGMENTS["matches"][match_id]["slots"])
)

OPEN_OFFERED = (
    "() => { const b = document.getElementById('playViewOpen'); "
    "return !!b && !b.disabled; }"
)

#: The card's recording, read through the controls the view is handed.
AUDIO = """() => new Promise((done) => Prelude.whenCardPlayer((card) => done({
  at: card.controls.audio.currentTime,
  paused: card.controls.audio.paused,
  slot: card.slot,
})))"""

ACTIVE = "() => document.activeElement && document.activeElement.id"

VIEW_STATE = """() => {
  const view = document.getElementById('playView');
  const stage = view.querySelector('.pv-stage');
  return {
    hidden: view.hidden,
    shown: !view.hidden && getComputedStyle(view).display !== 'none',
    transform: getComputedStyle(stage).transform,
    barHidden: document.getElementById('playViewBar').hasAttribute('data-hidden'),
    drawnAt: Number(document.getElementById('playViewSurface')
                      .getAttribute('data-drawn-at')),
  };
}"""


#: The bar's and the close button's boxes in the surface's own units, the
#: units `READ` answers in, so a flag or a node can be held clear of them.
CONTROLS = """() => {
  const s = document.getElementById('playViewSurface');
  const v = s.viewBox.baseVal;
  const u = Math.max(v.width / s.clientWidth, v.height / s.clientHeight);
  const box = (el) => ({x: v.x + el.offsetLeft * u, y: v.y + el.offsetTop * u,
                        w: el.offsetWidth * u, h: el.offsetHeight * u});
  return {bar: box(document.getElementById('playViewBar')),
          close: box(document.getElementById('playViewClose'))};
}"""


def under_a_control(drawn, controls):
    """Every flag or node whose box meets the bar or the close button."""
    found = []
    for flag in drawn["flags"]:
        for name, box in controls.items():
            if meets(flag["box"], box):
                found.append((flag["actor"], name))
    for node in drawn["nodes"]:
        for name, box in controls.items():
            if meets(node["box"], box):
                found.append((node["kind"], node["id"], name))
    return found


def starts(match_id, slot):
    return [one["start_ms"] for one in TIMINGS["matches"][match_id][slot]["segments"]]


@pytest.fixture
def card(playwright_browser, web_server, plan):
    """A moment card for one fan, at a viewport, settled with the button
    released. `plan` is asked for so a delayed or failed fetch is cleared."""
    contexts = []

    def open_card(match_id, listener="neutral", narrator=None,
                  viewport=VIEWPORT, wait=True):
        context = playwright_browser.new_context(
            viewport=viewport, has_touch=True, is_mobile=True,
            device_scale_factor=2,
        )
        context.add_init_script(AUDIO_SHIM)
        contexts.append(context)
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        page.goto(web_server.url(PICKER), wait_until="domcontentloaded")
        page.evaluate(
            """([matchId, listener, narrator]) => {
                 sessionStorage.setItem('prelude.listener.' + matchId, listener);
                 if (narrator) localStorage.setItem('prelude.narrator', narrator);
               }""",
            [match_id, listener, narrator],
        )
        page.goto(web_server.url(MOMENT_CARD, match=match_id), wait_until="commit")
        if wait:
            page.wait_for_function(OPEN_OFFERED)
            page.wait_for_function(track_reads("valuemax", "v > 0"))
        return page

    yield open_card
    for context in contexts:
        context.close()


def play_to(page, seconds):
    """Press play on the card and let the recording run past `seconds`."""
    page.click("#playBtn")
    page.wait_for_function(track_reads("valuenow", "v > %s" % seconds))


def opened(page):
    page.click("#playViewOpen")
    page.wait_for_function(
        "() => !document.getElementById('playView').hidden && "
        "document.getElementById('playViewSurface').hasAttribute('data-drawn-at')"
    )
    return page.evaluate(VIEW_STATE)


def seek_view_to(page, ms):
    """Seek the card's recording to just past `ms`, paused, and wait for the
    view to draw that time."""
    page.evaluate(
        """(ms) => new Promise((done) => Prelude.whenCardPlayer((card) => {
             card.controls.seek((ms + 5) / 1000 / card.controls.length());
             done();
           }))""",
        ms,
    )
    page.wait_for_function(
        "(ms) => Number(document.getElementById('playViewSurface')"
        ".getAttribute('data-drawn-at')) >= ms",
        arg=ms,
    )


# --- the button --------------------------------------------------------------


def test_the_button_is_named_and_its_icon_hidden(card):
    page = card("3750191")
    button = page.locator("#playViewOpen")
    assert button.get_attribute("aria-label") == "Open the play view"
    icons = page.evaluate(
        "() => Array.from(document.querySelectorAll('#playViewOpen span'))"
        ".map((s) => s.getAttribute('aria-hidden'))"
    )
    assert icons == ["true"]
    assert '- button "Open the play view"' in page.locator("main").aria_snapshot()


def test_the_button_waits_for_the_narration(card, plan):
    plan.delay["narrations.json"] = 2.0
    page = card("3750191", wait=False)
    page.wait_for_function(track_reads("valuemax", "v > 0"))
    state = page.evaluate(
        "() => ({open: document.getElementById('playViewOpen').disabled, "
        "play: document.getElementById('playBtn').disabled, "
        "words: getComputedStyle(document.querySelector("
        "'[data-field=\"hero_narration\"]')).display})"
    )
    assert state == {"open": True, "play": True, "words": "none"}
    page.wait_for_function(OPEN_OFFERED, timeout=10000)
    assert page.evaluate("() => document.getElementById('playBtn').disabled") is False


def test_the_button_stays_disabled_when_the_narration_fails(card, plan):
    plan.status["narrations.json"] = 503
    page = card("3750191", wait=False)
    page.wait_for_function(track_reads("valuemax", "v > 0"))
    page.wait_for_timeout(1000)
    assert page.evaluate("() => document.getElementById('playViewOpen').disabled")


# --- opening and closing -----------------------------------------------------


@pytest.mark.parametrize("match_id", sorted(SEGMENTS["matches"]))
def test_the_view_opens_and_closes_by_its_buttons(card, match_id):
    page = card(match_id)
    play_to(page, 7)
    state = opened(page)
    assert state["shown"]
    assert page.evaluate(ACTIVE) == "playViewClose"
    dialog = page.locator("#playView")
    assert dialog.get_attribute("role") == "dialog"
    assert dialog.get_attribute("aria-modal") == "true"
    assert dialog.get_attribute("aria-label") == "Play view"
    assert page.locator("#playViewClose").get_attribute("aria-label") == (
        "Close the play view"
    )
    snapshot = page.locator("body").aria_snapshot()
    assert '- dialog "Play view"' in snapshot
    assert '- button "Close the play view"' in snapshot
    page.click("#playViewClose")
    page.wait_for_function("() => document.activeElement.id === 'playViewOpen'")
    assert page.evaluate(VIEW_STATE)["hidden"]
    assert page.evaluate(AUDIO)["paused"] is False
    assert page.errors == []


@pytest.mark.parametrize("match_id", sorted(SEGMENTS["matches"]))
def test_escape_closes_the_view(card, match_id):
    page = card(match_id)
    play_to(page, 7)
    opened(page)
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    page.wait_for_function("() => document.activeElement.id === 'playViewOpen'")
    assert page.evaluate(AUDIO)["paused"] is False
    assert page.errors == []


def test_opening_while_paused_changes_nothing_about_the_recording(card):
    page = card("3750191")
    play_to(page, 9)
    page.click("#playBtn")
    page.wait_for_function("() => document.getElementById('playIcon')"
                           ".textContent === 'play_arrow'")
    before = page.evaluate(AUDIO)
    opened(page)
    after = page.evaluate(AUDIO)
    assert before["paused"] is True
    assert after == before
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    assert page.evaluate(AUDIO) == before


def test_opening_while_playing_neither_pauses_nor_seeks(card):
    page = card("3750191")
    play_to(page, 9)
    before = page.evaluate(AUDIO)
    state = opened(page)
    after = page.evaluate(AUDIO)
    assert before["paused"] is False and after["paused"] is False
    # Still running from where it was: forward, by the moments that passed.
    assert 0 <= after["at"] - before["at"] < 1.0
    # And the picture was drawn for that time.
    assert abs(state["drawnAt"] / 1000 - before["at"]) < 1.0


def test_opening_before_any_play_does_not_start_it(card):
    page = card("3750191")
    before = page.evaluate(AUDIO)
    opened(page)
    after = page.evaluate(AUDIO)
    assert before == after and after["paused"] is True


# --- which way up ------------------------------------------------------------


def test_the_view_is_turned_in_a_portrait_viewport(card):
    page = card("3750191", viewport=VIEWPORT)
    state = opened(page)
    assert state["transform"].startswith("matrix(0, 1, -1, 0"), state
    sizes = page.evaluate(
        "() => { const s = document.getElementById('playViewSurface'); "
        "return [s.clientWidth, s.clientHeight]; }"
    )
    assert sizes == [VIEWPORT["height"], VIEWPORT["width"]]


def test_the_view_is_not_turned_in_a_landscape_viewport(card):
    page = card("3750191", viewport=LANDSCAPE)
    state = opened(page)
    assert state["transform"] == "none", state
    sizes = page.evaluate(
        "() => { const s = document.getElementById('playViewSurface'); "
        "return [s.clientWidth, s.clientHeight]; }"
    )
    assert sizes == [LANDSCAPE["width"], LANDSCAPE["height"]]


# --- the bar -----------------------------------------------------------------


def test_the_bar_hides_while_playing_and_a_tap_brings_it_back(card):
    page = card("3750191")
    play_to(page, 3)
    assert opened(page)["barHidden"] is False
    page.wait_for_timeout(2600)
    assert page.evaluate(VIEW_STATE)["barHidden"] is True
    page.locator("#playViewSurface").click(position={"x": 200, "y": 200})
    assert page.evaluate(VIEW_STATE)["barHidden"] is False


def test_the_bar_does_not_hide_while_paused(card):
    page = card("3750191")
    play_to(page, 3)
    opened(page)
    page.click("#playViewPlay")
    page.wait_for_function("() => document.getElementById('playViewIcon')"
                           ".textContent === 'play_arrow'")
    assert page.evaluate(AUDIO)["paused"] is True
    page.wait_for_timeout(2600)
    assert page.evaluate(VIEW_STATE)["barHidden"] is False


def test_the_bar_does_not_hide_while_it_has_keyboard_focus(card):
    page = card("3750191")
    play_to(page, 3)
    opened(page)
    page.keyboard.press("Tab")
    assert page.evaluate(ACTIVE) == "playViewPlay"
    page.wait_for_timeout(2600)
    assert page.evaluate(AUDIO)["paused"] is False
    assert page.evaluate(VIEW_STATE)["barHidden"] is False


def test_the_bar_plays_the_cards_own_recording(card):
    page = card("3750191")
    opened(page)
    page.click("#playViewPlay")
    page.wait_for_function(track_reads("valuenow", "v > 1"))
    assert page.evaluate("() => document.getElementById('playIcon').textContent") == (
        "pause"
    )
    # One recording on the page: the card's, which the view has no copy of.
    assert len(page.evaluate("() => window.__preludeAudio")) == 1


# --- the picture -------------------------------------------------------------


def test_the_flags_use_the_body_font(card):
    page = card("3750191")
    play_to(page, 9)
    opened(page)
    fonts = page.evaluate(
        "() => Array.from(document.querySelectorAll('#playViewSurface [data-flag] text'))"
        ".map((t) => getComputedStyle(t).fontFamily)"
    )
    assert fonts and set(fonts) == {'"Hanken Grotesk", sans-serif'}


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_flag_meets_a_line_a_node_or_a_flag_in_the_turned_view(
    card, match_id, slot,
):
    listener, narrator = FAN_FOR_SLOT[slot]
    page = card(match_id, listener=listener, narrator=narrator, viewport=VIEWPORT)
    assert page.evaluate(AUDIO)["slot"] == slot
    state = opened(page)
    assert state["transform"].startswith("matrix(0, 1, -1, 0"), state
    times = starts(match_id, slot)
    for ms in times:
        seek_view_to(page, ms)
        assert clashes(page.evaluate(READ)) == [], ms
    finished = page.evaluate(READ)
    assert finished["flags"]


@pytest.mark.parametrize("viewport", [VIEWPORT, LANDSCAPE])
@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_nothing_drawn_sits_under_the_bar_or_the_close_button(
    card, match_id, slot, viewport,
):
    """Paused, the bar never hides, so the picture is fitted above it and
    no flag is placed on it or on the close button, at any segment start."""
    listener, narrator = FAN_FOR_SLOT[slot]
    page = card(match_id, listener=listener, narrator=narrator, viewport=viewport)
    assert opened(page)["barHidden"] is False
    controls = page.evaluate(CONTROLS)
    for ms in starts(match_id, slot):
        seek_view_to(page, ms)
        assert under_a_control(page.evaluate(READ), controls) == [], ms


@pytest.mark.parametrize("viewport", [VIEWPORT, LANDSCAPE])
def test_no_verified_label_in_the_view(card, viewport):
    page = card("3750191", viewport=viewport)
    opened(page)
    seek_view_to(page, starts("3750191", "storyteller_neutral")[-1])
    shown = page.evaluate(
        "() => { const v = document.getElementById('playView'); "
        "return v.innerText + ' ' + v.textContent + ' ' + "
        "Array.from(v.querySelectorAll('[aria-label]'))"
        ".map((e) => e.getAttribute('aria-label')).join(' '); }"
    )
    assert LABEL.lower() not in shown.lower()
