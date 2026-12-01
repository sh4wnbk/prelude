"""The play view on the moment card, in Chromium and in WebKit.

`app/web/play-view.js` puts the bird's-eye picture full screen over the
card, with the card's own recording behind its controls. Every test here
runs twice, once in headless Chromium and once in headless WebKit, Safari's
engine; with `is_mobile`, WebKit offers no full screen and no orientation
lock, which is the iPhone's case. What is held:

* the button is named "Open the play view", its icon hidden from a reader;
  it is disabled until the narration is shown, and stays disabled when the
  narration never arrives;
* the view opens and closes by its button and by Escape, is a modal dialog
  named "Play view", and closing gives focus back to the button with the
  recording still playing; opening never plays, pauses or seeks;
* the pitch fits the view's own box: top to bottom at 390 by 844, left to
  right at 844 by 390, with upright text and no rotation anywhere; a resize
  lays it out again without reopening; after closing no transform is left
  on the card that was not there before;
* the pitch keeps its true shape and is as large as fits with its verge in
  what the bar leaves above it, the grass covers the view, and every circle
  is round; at the start of "Butcher" on 1986 `storyteller_neutral`, paused,
  no circle, line or flag reaches into the bar, while the grass still runs
  under it; inside the shell the frame's safe-area padding is dropped while
  the view is open, the view's controls sit inside the insets, and the
  padding comes back on closing; and
  in WebKit at 844 by 390 with no full screen the shell drops its bezel, the
  view's box is the viewport, and the bezel comes back on closing;
* the circles are at least 10 px in radius, sized from the short side, and
  the current ones glow;
* the bar hides 2 s after the last tap while playing, comes back on a tap,
  and does not hide while paused or while it has keyboard focus;
* two fingers zoom the pitch, one drags it, a double tap puts it back, and
  nothing outside the view stops a pinch;
* the flags use the body font, and for all six slots at both sizes no flag
  meets a line, a node, another flag, the bar or the close button at any
  segment start; every drawn line shows a shaft or an arrowhead, with a
  visible stroke;
* no "Verified from play data" anywhere in the view;
* open and playing for 3 s, the only request that leaves the page is the
  recording;
* the view's box is the visible part of the screen: at 414 by 715 the
  pitch's outline, the bar, the scrubber and the close button are inside the
  viewport, and with a visual viewport 715 tall in a window 896 tall (the
  browser's toolbars) the view, and in the shell the frame, are 715 tall,
  and the view follows it as it changes;
* with 47 px insets, upright and on its side, the close button is inside
  them, 44 by 44 px on a solid dark disc, and still there and tappable 3 s
  into playback after the bar has hidden;
* back closes the view with the recording playing on, and closing by the
  button or by Escape takes the view's history entry away, so a later back
  does not open it; a refresh with the view open leaves an entry behind,
  which is replaced on load, so the first back after a refresh closes the
  view.
"""

import json
import re

import pytest

from tests.browser.conftest import (
    AUDIO_SHIM, MOMENT_CARD, PICKER, VIEWPORT, WEB, track_reads,
)
from tests.browser.test_birdseye import READ, clashes, crosses, grown, meets

LANDSCAPE = {"width": 844, "height": 390}
SIZES = (VIEWPORT, LANDSCAPE)
ENGINES = ("chromium", "webkit")
LABEL = "Verified from play data"
SHELL = "index.html"

#: The verge the adapter keeps beyond the lines, in pitch units, and the
#: smallest circle radius in screen pixels. Written down here because they
#: are what this file holds the code to.
VERGE_END = 3.5
VERGE_SIDE = 2
DOT_MIN = 10
DOT_SHARE = 0.03

SEGMENTS = json.loads((WEB / "play_segments.json").read_text(encoding="utf-8"))
TIMINGS = json.loads((WEB / "segment_timings.json").read_text(encoding="utf-8"))

#: The fan who hears each slot: the side they are with and the narrator they
#: chose. The test checks the card resolved the slot it expects rather than
#: trusting this table.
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
  const surface = document.getElementById('playViewSurface');
  const pitch = surface.querySelector('[data-pitch]');
  const box = pitch ? pitch.getBoundingClientRect() : null;
  return {
    hidden: view.hidden,
    shown: !view.hidden && getComputedStyle(view).display !== 'none',
    orientation: surface.getAttribute('data-orientation'),
    pitch: box ? {x: box.left, y: box.top, w: box.width, h: box.height} : null,
    size: [surface.clientWidth, surface.clientHeight],
    barHidden: document.getElementById('playViewBar').hasAttribute('data-hidden'),
    drawnAt: Number(surface.getAttribute('data-drawn-at')),
    viewBox: (surface.getAttribute('viewBox') || '').split(' ').map(Number),
  };
}"""

#: Every element whose computed transform is not `none`, by a path that
#: names it, so two readings can be compared.
TRANSFORMED = """() => Array.from(document.querySelectorAll('*'))
  .filter((el) => getComputedStyle(el).transform !== 'none')
  .map((el) => el.tagName + '#' + el.id + '.' + (el.getAttribute('class') || ''))"""

#: Any rotation anywhere: a computed CSS transform, an SVG transform
#: attribute, or a flag's text drawn other than upright.
ROTATION = """() => {
  const turned = [];
  const parse = (m) => (m.match(/-?[\\d.e]+/g) || []).map(Number);
  for (const el of document.querySelectorAll('*')) {
    const t = getComputedStyle(el).transform;
    if (t && t !== 'none') {
      const [a, b, c, d] = parse(t);
      if (Math.abs(b) > 1e-6 || Math.abs(c) > 1e-6) turned.push('css ' + el.tagName + '#' + el.id);
    }
    const attr = el.getAttribute && el.getAttribute('transform');
    if (attr && /rotate|matrix/.test(attr)) turned.push('attr ' + el.tagName);
  }
  for (const text of document.querySelectorAll('#playViewSurface [data-flag] text')) {
    const m = text.getScreenCTM();
    if (Math.abs(m.b) > 1e-6 || Math.abs(m.c) > 1e-6 || m.a <= 0 || m.d <= 0) {
      turned.push('text ' + text.textContent);
    }
  }
  return turned;
}"""

#: The surface's scale on each axis, every circle's drawn width and height,
#: the grass's extent and the radius of the circles, in screen pixels.
GEOMETRY = """() => {
  const surface = document.getElementById('playViewSurface');
  const m = surface.getScreenCTM();
  const outer = surface.getBoundingClientRect();
  const circles = Array.from(surface.querySelectorAll('circle'))
    .filter((c) => !c.closest('[data-layer="pulse"]'))
    .map((c) => { const b = c.getBoundingClientRect(); return [b.width, b.height]; });
  const grass = Array.from(surface.querySelectorAll('[data-grass] rect'))
    .map((r) => r.getBoundingClientRect());
  const dots = Array.from(surface.querySelectorAll('[data-node="dot"]')).map((g) => {
    const c = g.querySelector('circle:not([data-glow])');
    return {r: Number(c.getAttribute('r')) * m.a,
            step: Number(g.getAttribute('data-step')),
            glow: !!g.querySelector('[data-glow]')};
  });
  return {
    scale: [m.a, m.d, m.b, m.c],
    circles,
    grass: {left: Math.min(...grass.map((r) => r.left)) - outer.left,
            top: Math.min(...grass.map((r) => r.top)) - outer.top,
            right: Math.max(...grass.map((r) => r.right)) - outer.left,
            bottom: Math.max(...grass.map((r) => r.bottom)) - outer.top},
    dots,
  };
}"""

#: The bar's and the close button's boxes in the surface's own units, the
#: units `READ` answers in.
CONTROLS = """() => {
  const s = document.getElementById('playViewSurface');
  const v = s.viewBox.baseVal;
  const u = Math.max(v.width / s.clientWidth, v.height / s.clientHeight);
  const outer = s.getBoundingClientRect();
  const box = (el) => { const b = el.getBoundingClientRect();
    return {x: v.x + (b.left - outer.left) * u, y: v.y + (b.top - outer.top) * u,
            w: b.width * u, h: b.height * u}; };
  return {bar: box(document.getElementById('playViewBar')),
          close: box(document.getElementById('playViewClose'))};
}"""

#: The pixels the bar covers along the bottom of the surface, and the
#: pitch's and the bar's own edges on the page.
BAR_COVERS = """() => {
  const s = document.getElementById('playViewSurface');
  const bar = document.getElementById('playViewBar').getBoundingClientRect();
  return Math.max(0, s.getBoundingClientRect().bottom - bar.top);
}"""

EDGES = """() => {
  const edge = (sel) => { const r = document.querySelector(sel).getBoundingClientRect();
    return {top: r.top, bottom: r.bottom}; };
  return {pitch: edge('#playViewSurface [data-pitch]'), bar: edge('#playViewBar')};
}"""

#: Every drawn line's rendered shaft, the arrowhead on its group if there is
#: one, and whether its stroke can be seen. The shaft runs from the line's
#: start to the arrowhead's base, so a line only a little longer than its own
#: head has almost no shaft left and the head is what shows.
LINES_SEEN = """() => Array.from(
  document.querySelectorAll('#playViewSurface [data-line] line')
).map((line) => {
  const box = line.getBoundingClientRect();
  const style = getComputedStyle(line);
  const head = line.parentNode.querySelector('[data-head]');
  const headBox = head ? head.getBoundingClientRect() : null;
  return {
    kind: line.parentNode.getAttribute('data-line'),
    length: Math.hypot(box.width, box.height),
    head: headBox ? Math.hypot(headBox.width, headBox.height) : 0,
    stroke: style.stroke,
    width: parseFloat(style.strokeWidth),
    opacity: parseFloat(style.strokeOpacity) * parseFloat(getComputedStyle(line.parentNode).opacity),
    display: style.display, visibility: style.visibility,
  };
})"""

#: Synthetic touch pointers on the surface: [type, id, x, y] in pixels from
#: its top left.
POINTERS = """(events) => {
  const s = document.getElementById('playViewSurface');
  const r = s.getBoundingClientRect();
  for (const [type, id, x, y] of events) {
    s.dispatchEvent(new PointerEvent(type, {
      pointerId: id, pointerType: 'touch', isPrimary: id === 1,
      clientX: r.left + x, clientY: r.top + y, bubbles: true, cancelable: true,
    }));
  }
}"""


#: A browser with no element full screen, which is the iPhone's case: a
#: window that is full screen cannot be resized by the test.
NO_FULLSCREEN = "delete Element.prototype.requestFullscreen; "                 "Element.prototype.requestFullscreen = undefined;"


def starts(match_id, slot):
    return [one["start_ms"] for one in TIMINGS["matches"][match_id][slot]["segments"]]


def remember(page, server, match_id, listener, narrator):
    page.goto(server.url(PICKER), wait_until="domcontentloaded")
    page.evaluate(
        """([matchId, listener, narrator]) => {
             sessionStorage.setItem('prelude.listener.' + matchId, listener);
             if (narrator) localStorage.setItem('prelude.narrator', narrator);
           }""",
        [match_id, listener, narrator],
    )


@pytest.fixture(params=ENGINES)
def engine(request, playwright_browser):
    """The browser for this run of a test: Chromium, then WebKit."""
    if request.param == "chromium":
        return playwright_browser
    return request.getfixturevalue("webkit_browser")


@pytest.fixture
def card(engine, web_server, plan):
    """A moment card for one fan, at a viewport, settled with the button
    released. `plan` is asked for so a delayed or failed fetch is cleared."""
    contexts = []

    def open_card(match_id, listener="neutral", narrator=None,
                  viewport=VIEWPORT, wait=True, fullscreen=True, reduced=False,
                  storage_state=None, scripts=()):
        context = engine.new_context(
            viewport=viewport, has_touch=True, is_mobile=True,
            device_scale_factor=2, storage_state=storage_state,
            reduced_motion="reduce" if reduced else "no-preference",
        )
        context.add_init_script(AUDIO_SHIM)
        if not fullscreen:
            context.add_init_script(NO_FULLSCREEN)
        for script in scripts:
            context.add_init_script(script)
        contexts.append(context)
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        if storage_state is None:
            remember(page, web_server, match_id, listener, narrator)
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
    """Seek the card's recording to just past `ms` and wait for the view to
    draw that time."""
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


def fitted_scale(size, orientation, below=0):
    """Screen pixels per pitch unit when the pitch and its verge just fit in
    what the bar leaves above them."""
    w, h = size
    clear = max(1, h - below)
    if orientation == "across":
        return min(w / (120 + 2 * VERGE_END), clear / (80 + 2 * VERGE_SIDE))
    return min(w / (80 + 2 * VERGE_SIDE), clear / (120 + 2 * VERGE_END))


def flags_under_a_control(drawn, controls):
    return [(flag["actor"], name) for flag in drawn["flags"]
            for name, box in controls.items() if meets(flag["box"], box)]


def over_the_box(drawn, box):
    """Everything drawn that reaches into `box`, in the surface's own units:
    a circle, ring or burst by its radius, a line by its outlined stroke and
    its arrowhead, a flag by its pill."""
    found = []
    for node in drawn["nodes"]:
        around = {"x": node["cx"] - node["r"], "y": node["cy"] - node["r"],
                  "w": 2 * node["r"], "h": 2 * node["r"]}
        if meets(around, box):
            found.append((node["kind"], node["id"]))
    for line in drawn["lines"]:
        if crosses(line["segment"], grown(box, line["half"])) or (
                line["head"] and meets(line["head"], box)):
            found.append((line["kind"], line["id"]))
    for flag in drawn["flags"]:
        if meets(flag["box"], box):
            found.append(("flag", flag["actor"]))
    return found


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
    assert 0 <= after["at"] - before["at"] < 1.0
    assert abs(state["drawnAt"] / 1000 - before["at"]) < 1.0


def test_opening_before_any_play_does_not_start_it(card):
    page = card("3750191")
    before = page.evaluate(AUDIO)
    opened(page)
    after = page.evaluate(AUDIO)
    assert before == after and after["paused"] is True


# --- which way the pitch runs ------------------------------------------------


def test_the_pitch_runs_top_to_bottom_in_a_tall_view(card):
    page = card("3750191", viewport=VIEWPORT)
    play_to(page, 16)
    state = opened(page)
    assert state["orientation"] == "down"
    assert state["pitch"]["h"] > state["pitch"]["w"]
    assert page.evaluate("() => document.querySelectorAll("
                         "'#playViewSurface [data-flag]').length") > 0
    assert page.evaluate(ROTATION) == []


def test_the_pitch_runs_left_to_right_in_a_wide_view(card):
    page = card("3750191", viewport=LANDSCAPE)
    play_to(page, 16)
    state = opened(page)
    assert state["orientation"] == "across"
    assert state["pitch"]["w"] > state["pitch"]["h"]
    assert page.evaluate(ROTATION) == []


def test_a_resize_lays_the_pitch_out_again_without_reopening(card):
    page = card("3750191", viewport=VIEWPORT, fullscreen=False)
    play_to(page, 16)
    assert opened(page)["orientation"] == "down"
    page.evaluate("() => { window.__reopened = 0; document.getElementById('playViewOpen')"
                  ".addEventListener('click', () => { window.__reopened += 1; }); }")
    page.set_viewport_size(LANDSCAPE)
    page.wait_for_function(
        "() => document.getElementById('playViewSurface')"
        ".getAttribute('data-orientation') === 'across'"
    )
    state = page.evaluate(VIEW_STATE)
    assert state["shown"] and state["pitch"]["w"] > state["pitch"]["h"]
    assert state["size"] == [LANDSCAPE["width"], LANDSCAPE["height"]]
    assert page.evaluate("() => window.__reopened") == 0
    assert page.evaluate(ROTATION) == []


@pytest.mark.parametrize("viewport", SIZES)
def test_closing_leaves_no_transform_behind(card, viewport):
    page = card("3750191", viewport=viewport)
    before = page.evaluate(TRANSFORMED)
    opened(page)
    page.click("#playViewClose")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    assert page.evaluate(TRANSFORMED) == before


# --- the fit -----------------------------------------------------------------


@pytest.mark.parametrize("viewport", SIZES)
def test_the_pitch_keeps_its_shape_and_fills_the_view(card, viewport):
    page = card("3750191", viewport=viewport)
    play_to(page, 16)
    state = opened(page)
    geometry = page.evaluate(GEOMETRY)
    a, d, b, c = geometry["scale"]
    assert a == pytest.approx(d) and b == 0 and c == 0
    below = page.evaluate(BAR_COVERS)
    assert below > 0
    scale = fitted_scale(state["size"], state["orientation"], below)
    long_px, short_px = 120 * scale, 80 * scale
    pitch = state["pitch"]
    if state["orientation"] == "across":
        assert (pitch["w"], pitch["h"]) == (pytest.approx(long_px, abs=1),
                                            pytest.approx(short_px, abs=1))
    else:
        assert (pitch["w"], pitch["h"]) == (pytest.approx(short_px, abs=1),
                                            pytest.approx(long_px, abs=1))
    # The verge: the pitch is inside what the bar leaves, with grass beyond
    # its lines, and the grass itself still fills the view.
    assert pitch["x"] > 0 and pitch["y"] > 0
    assert pitch["x"] + pitch["w"] < state["size"][0]
    assert pitch["y"] + pitch["h"] < state["size"][1] - below
    grass = geometry["grass"]
    assert grass["left"] <= 0.5 and grass["top"] <= 0.5
    assert grass["right"] >= state["size"][0] - 0.5
    assert grass["bottom"] >= state["size"][1] - 0.5
    assert geometry["circles"]
    for width, height in geometry["circles"]:
        assert width == pytest.approx(height, abs=0.5)


@pytest.mark.parametrize("viewport", SIZES)
def test_the_circles_are_large_and_the_current_ones_glow(card, viewport):
    page = card("3750191", viewport=viewport)
    play_to(page, 16)
    opened(page)
    page.click("#playViewPlay")
    geometry = page.evaluate(GEOMETRY)
    short = min(viewport["width"], viewport["height"])
    wanted = max(DOT_MIN, DOT_SHARE * short)
    assert geometry["dots"]
    current = max(dot["step"] for dot in geometry["dots"])
    for dot in geometry["dots"]:
        assert dot["r"] >= DOT_MIN - 0.01
        assert dot["r"] == pytest.approx(wanted, abs=0.01)
        assert dot["glow"] is (dot["step"] == current)


# --- the shell ---------------------------------------------------------------


def test_the_shell_gives_up_its_insets_while_the_view_is_open(engine, web_server):
    context = engine.new_context(viewport=VIEWPORT, has_touch=True, is_mobile=True)
    try:
        page = context.new_page()
        remember(page, web_server, "3750191", "neutral", None)
        page.goto(web_server.url(SHELL))
        page.wait_for_function("() => document.getElementById('launch').hidden")
        page.add_style_tag(content=":root { --safe-top: 47px !important; "
                                   "--safe-bottom: 34px !important; }")
        padding = "() => getComputedStyle(document.getElementById('frame')).paddingTop"
        assert page.evaluate(padding) == "47px"
        page.evaluate("() => { document.getElementById('screen').src = "
                      "'prelude_03_moment_card.html?match=3750191'; }")
        page.wait_for_function(
            "() => { const d = document.getElementById('screen').contentDocument; "
            "const b = d && d.getElementById('playViewOpen'); return !!b && !b.disabled; }"
        )
        frame = page.frame_locator("#screen")
        frame.locator("#playViewOpen").click()
        page.wait_for_function(
            "() => getComputedStyle(document.getElementById('frame')).paddingTop === '0px'"
        )
        inside = page.frame(url=re.compile(r"prelude_03_moment_card"))
        inside.wait_for_function(
            "() => document.getElementById('playView').style"
            ".getPropertyValue('--pv-safe-top') === '47px'"
        )
        placed = inside.evaluate(
            "() => ({close: document.getElementById('playViewClose')"
            ".getBoundingClientRect().top, "
            "bar: parseFloat(getComputedStyle(document.getElementById('playViewBar'))"
            ".paddingBottom), height: innerHeight})"
        )
        assert placed["height"] == VIEWPORT["height"]
        assert placed["close"] >= 47
        assert placed["bar"] >= 34
        frame.locator("#playViewClose").click()
        page.wait_for_function(
            "() => getComputedStyle(document.getElementById('frame')).paddingTop === '47px'"
        )
        assert page.evaluate(
            "() => getComputedStyle(document.getElementById('frame')).paddingBottom"
        ) == "34px"
    finally:
        context.close()


#: The shell's frame: its box on the page and the bezel it draws.
FRAME = """() => { const f = document.getElementById('frame');
  const b = f.getBoundingClientRect(); const st = getComputedStyle(f);
  return {x: b.left, y: b.top, w: b.width, h: b.height,
          border: st.borderTopWidth, radius: st.borderTopLeftRadius,
          bodyPadding: getComputedStyle(document.body).paddingTop}; }"""


def test_the_shell_drops_its_bezel_while_the_view_is_open(webkit_browser, web_server):
    """WebKit at 844 by 390, past the shell's 501 px breakpoint, with no full
    screen: a phone on its side. Open, the frame is the whole viewport and so
    is the view's box; closed, the bezel and the frame's size come back."""
    context = webkit_browser.new_context(
        viewport=LANDSCAPE, has_touch=True, is_mobile=True,
    )
    context.add_init_script(NO_FULLSCREEN)
    try:
        page = context.new_page()
        remember(page, web_server, "3750191", "neutral", None)
        page.goto(web_server.url(SHELL))
        page.wait_for_function("() => document.getElementById('launch').hidden")
        page.evaluate("() => { document.getElementById('screen').src = "
                      "'prelude_03_moment_card.html?match=3750191'; }")
        page.wait_for_function(
            "() => { const d = document.getElementById('screen').contentDocument; "
            "const b = d && d.getElementById('playViewOpen'); return !!b && !b.disabled; }"
        )
        frame = page.frame_locator("#screen")
        # The page scrolls to bring the button up, so the bezel is read after.
        frame.locator("#playViewOpen").scroll_into_view_if_needed()
        bezel = page.evaluate(FRAME)
        assert (bezel["w"], bezel["h"]) == (390 + 2 * 16, 844 + 2 * 16)
        assert bezel["border"] == "16px"
        frame.locator("#playViewOpen").click()
        inside = page.frame(url=re.compile(r"prelude_03_moment_card"))
        assert inside.evaluate("() => !document.fullscreenElement")
        inside.wait_for_function(
            "([w, h]) => { const s = document.getElementById('playViewSurface'); "
            "return s.clientWidth === w && s.clientHeight === h; }",
            arg=[LANDSCAPE["width"], LANDSCAPE["height"]],
        )
        whole = page.evaluate(FRAME)
        assert (whole["x"], whole["y"], whole["w"], whole["h"]) == (
            0, 0, LANDSCAPE["width"], LANDSCAPE["height"])
        assert whole["border"] == "0px" and whole["radius"] == "0px"
        state = inside.evaluate(VIEW_STATE)
        assert state["size"] == [LANDSCAPE["width"], LANDSCAPE["height"]]
        assert state["orientation"] == "across"
        frame.locator("#playViewClose").click()
        page.wait_for_function(
            "() => !document.documentElement.hasAttribute('data-play-view')"
        )
        assert page.evaluate(FRAME) == bezel
    finally:
        context.close()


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


# --- zoom --------------------------------------------------------------------


def test_two_fingers_zoom_one_drags_and_a_double_tap_resets(card):
    page = card("3750191")
    play_to(page, 16)
    page.click("#playBtn")
    fitted = opened(page)["viewBox"]
    page.evaluate(POINTERS, [
        ["pointerdown", 1, 150, 400], ["pointerdown", 2, 240, 400],
        ["pointermove", 2, 330, 400], ["pointermove", 1, 60, 400],
        ["pointerup", 2, 330, 400], ["pointerup", 1, 60, 400],
    ])
    page.wait_for_function(
        "(w) => Number(document.getElementById('playViewSurface')"
        ".getAttribute('viewBox').split(' ')[2]) < w * 0.5",
        arg=fitted[2],
    )
    zoomed = page.evaluate(VIEW_STATE)["viewBox"]
    assert zoomed[2] == pytest.approx(fitted[2] / 3, rel=0.02)
    assert zoomed[2] / zoomed[3] == pytest.approx(fitted[2] / fitted[3], rel=1e-6)
    page.evaluate(POINTERS, [
        ["pointerdown", 3, 200, 400], ["pointermove", 3, 200, 300],
        ["pointerup", 3, 200, 300],
    ])
    page.wait_for_function(
        "(y) => Number(document.getElementById('playViewSurface')"
        ".getAttribute('viewBox').split(' ')[1]) !== y",
        arg=zoomed[1],
    )
    assert page.evaluate(VIEW_STATE)["viewBox"][2] == pytest.approx(zoomed[2])
    page.evaluate(POINTERS, [
        ["pointerdown", 4, 200, 400], ["pointerup", 4, 200, 400],
        ["pointerdown", 5, 202, 401], ["pointerup", 5, 202, 401],
    ])
    page.wait_for_function(
        "(w) => Math.abs(Number(document.getElementById('playViewSurface')"
        ".getAttribute('viewBox').split(' ')[2]) - w) < 1e-6",
        arg=fitted[2],
    )
    assert page.evaluate(VIEW_STATE)["viewBox"] == pytest.approx(fitted)
    assert page.errors == []


def test_nothing_outside_the_view_stops_a_pinch(card):
    page = card("3750191")
    for name in (MOMENT_CARD, SHELL):
        meta = re.search(
            r'<meta content="([^"]*)" name="viewport"',
            (WEB / name).read_text(encoding="utf-8"),
        ).group(1)
        assert "user-scalable" not in meta and "maximum-scale" not in meta, name
    opened(page)
    outside = page.evaluate(
        "() => [document.documentElement, document.body, document.querySelector('main')]"
        ".map((el) => getComputedStyle(el).touchAction)"
    )
    assert set(outside) <= {"auto", "manipulation"}, outside
    assert page.evaluate(
        "() => getComputedStyle(document.getElementById('playView')).touchAction"
    ) == "none"


# --- the picture -------------------------------------------------------------


def test_the_flags_use_the_body_font(card):
    page = card("3750191")
    play_to(page, 9)
    opened(page)
    fonts = page.evaluate(
        "() => Array.from(document.querySelectorAll('#playViewSurface [data-flag] text'))"
        ".map((t) => getComputedStyle(t).fontFamily)"
    )
    # Chromium quotes the family name and WebKit does not.
    assert fonts and {re.sub("[\"']", "", f) for f in fonts} == {"Hanken Grotesk, sans-serif"}


@pytest.mark.parametrize("viewport", SIZES)
@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_flag_meets_a_line_a_node_a_flag_or_a_control(
    card, match_id, slot, viewport,
):
    """Paused, so the bar shows and is one of the boxes a flag keeps off."""
    listener, narrator = FAN_FOR_SLOT[slot]
    page = card(match_id, listener=listener, narrator=narrator, viewport=viewport)
    assert page.evaluate(AUDIO)["slot"] == slot
    assert opened(page)["barHidden"] is False
    controls = page.evaluate(CONTROLS)
    for ms in starts(match_id, slot):
        seek_view_to(page, ms)
        drawn = page.evaluate(READ)
        assert clashes(drawn) == [], ms
        assert flags_under_a_control(drawn, controls) == [], ms
    assert page.evaluate(READ)["flags"]


@pytest.mark.parametrize("viewport", SIZES)
@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_every_drawn_line_has_a_length_and_a_visible_stroke(
    card, match_id, slot, viewport,
):
    listener, narrator = FAN_FOR_SLOT[slot]
    page = card(match_id, listener=listener, narrator=narrator, viewport=viewport)
    opened(page)
    seek_view_to(page, starts(match_id, slot)[-1])
    lines = page.evaluate(LINES_SEEN)
    assert lines
    for line in lines:
        # A shaft a fan can see, or an arrowhead where the clearance left
        # barely more than one: the head is three times the line's width
        # long, so a short line is drawn as an arrow with almost no shaft.
        assert line["length"] > 1 or line["head"] > 1, line
        assert line["stroke"] not in ("none", "", "transparent"), line
        assert line["width"] > 0 and line["opacity"] > 0, line
        assert line["display"] != "none" and line["visibility"] == "visible", line
    assert any(line["length"] > 1 for line in lines)


@pytest.mark.parametrize("viewport", SIZES)
def test_the_bar_never_covers_the_play(card, viewport):
    """At the start of "Butcher", paused so the bar shows, nothing drawn
    reaches into it: the pitch and its verge are fitted into what the bar
    leaves above them, and only the grass runs under it."""
    page = card("3750191", listener="neutral", viewport=viewport)
    assert page.evaluate(AUDIO)["slot"] == "storyteller_neutral"
    assert opened(page)["barHidden"] is False
    butcher = [n for n, one in
               enumerate(SEGMENTS["matches"]["3750191"]["slots"]
                         ["storyteller_neutral"]["segments"])
               if one["said"] == "Butcher"]
    assert butcher == [4]
    seek_view_to(page, starts("3750191", "storyteller_neutral")[4])
    drawn = page.evaluate(READ)
    assert drawn["nodes"] and drawn["lines"] and drawn["flags"]
    assert over_the_box(drawn, page.evaluate(CONTROLS)["bar"]) == []
    edges = page.evaluate(EDGES)
    assert edges["pitch"]["bottom"] < edges["bar"]["top"]
    # The grass still runs under the bar, to the bottom of the view.
    assert page.evaluate(GEOMETRY)["grass"]["bottom"] >= viewport["height"] - 0.5
    assert page.evaluate(AUDIO)["paused"] is True
    assert page.errors == []


@pytest.mark.parametrize("viewport", SIZES)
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


# --- what the view asks for --------------------------------------------------


#: The recording the card is playing, as the browser resolved it.
RECORDING = """() => new Promise((done) => Prelude.whenCardPlayer((card) => done(
  card.controls.audio.currentSrc || card.controls.audio.src)))"""


def test_the_open_view_asks_the_network_for_nothing_but_the_recording(card):
    """The view's own data loads with the card, so once it is open there is
    nothing left for it to fetch: open and playing for 3 s, the only request
    that leaves the page is the recording."""
    page = card("3750191")
    asked = []
    page.on("request", lambda request: asked.append(request.url))
    opened(page)
    page.click("#playViewPlay")
    page.wait_for_function(
        "() => document.getElementById('playViewIcon').textContent === 'pause'",
        polling=50)
    page.wait_for_timeout(3000)
    assert page.evaluate(AUDIO)["paused"] is False
    recording = page.evaluate(RECORDING).split("?")[0]
    assert recording.endswith(".mp3")
    other = [url for url in asked if url.split("?")[0] != recording]
    assert other == [], other
    assert page.errors == []


# --- the visible screen, the close button and back ---------------------------

#: An iPhone with the browser's toolbars showing: what is left of the screen.
WITH_TOOLBARS = {"width": 414, "height": 715}

#: The boxes a fan must be able to see, in the page's pixels: the pitch's
#: outline, the bar, the scrubber and the close button, and the view's box.
VISIBLE_PARTS = """() => {
  const box = (el) => { const b = el.getBoundingClientRect();
    return {left: b.left, top: b.top, right: b.right, bottom: b.bottom,
            w: b.width, h: b.height}; };
  return {
    pitch: box(document.querySelector('#playViewSurface [data-pitch]')),
    bar: box(document.getElementById('playViewBar')),
    scrubber: box(document.getElementById('playViewTrack')),
    close: box(document.getElementById('playViewClose')),
    view: box(document.getElementById('playView')),
  };
}"""


def shorter_visual_viewport(height):
    """A visual viewport shorter than the window, which is what a browser's
    toolbars make: the page is told the visible part is `height` tall, and
    `window.__seen.set(h)` changes it as a toolbar would."""
    return """(() => {
  const seen = new EventTarget();
  let h = %d;
  Object.defineProperty(seen, 'width', {get: () => innerWidth});
  Object.defineProperty(seen, 'height', {get: () => h});
  for (const k of ['offsetTop', 'offsetLeft', 'pageTop', 'pageLeft']) {
    Object.defineProperty(seen, k, {get: () => 0});
  }
  Object.defineProperty(seen, 'scale', {get: () => 1});
  seen.set = (next) => { h = next; seen.dispatchEvent(new Event('resize')); };
  Object.defineProperty(window, 'visualViewport', {get: () => seen, configurable: true});
  window.__seen = seen;
})();""" % height


def inside(part, width, height, margin=0):
    return (part["left"] >= margin - 0.5 and part["top"] >= margin - 0.5
            and part["right"] <= width - margin + 0.5
            and part["bottom"] <= height - margin + 0.5)


def check_all_visible(page, width, height):
    parts = page.evaluate(VISIBLE_PARTS)
    for name in ("pitch", "bar", "scrubber", "close"):
        assert inside(parts[name], width, height), (name, parts)
    assert parts["scrubber"]["w"] > 0
    return parts


def test_the_view_fits_an_iphone_screen_with_its_toolbars(card):
    """At 414 by 715 with no full screen: the pitch's outline, the bar, the
    scrubber's end and the close button lie wholly inside the viewport."""
    page = card("3750191", viewport=WITH_TOOLBARS, fullscreen=False)
    opened(page)
    parts = check_all_visible(page, WITH_TOOLBARS["width"], WITH_TOOLBARS["height"])
    assert (parts["view"]["w"], parts["view"]["h"]) == (414, 715)
    assert page.errors == []


def test_the_view_is_the_visual_viewport_not_the_window(card):
    """A window 414 by 896 whose visible part is 715 tall, as when toolbars
    cover the rest: the view is 715 tall and everything is inside it; when
    the visible part changes, the view follows it; closing leaves no box
    set on the view."""
    page = card("3750191", viewport={"width": 414, "height": 896}, fullscreen=False,
                scripts=(shorter_visual_viewport(715),))
    opened(page)
    page.wait_for_function(
        "() => document.getElementById('playViewSurface').clientHeight === 715")
    parts = check_all_visible(page, 414, 715)
    assert (parts["view"]["w"], parts["view"]["h"]) == (414, 715)
    page.evaluate("() => window.__seen.set(640)")
    page.wait_for_function(
        "() => document.getElementById('playViewSurface').clientHeight === 640")
    check_all_visible(page, 414, 640)
    page.click("#playViewClose")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    style = page.evaluate("() => document.getElementById('playView').style")
    assert page.evaluate(
        "() => ['top', 'left', 'width', 'height'].map("
        "(k) => document.getElementById('playView').style.getPropertyValue(k))"
    ) == ["", "", "", ""], style
    assert page.errors == []


#: The insets a notch takes, sent to the view as the shell sends them.
NOTCH = 47
SEND_INSETS = """(n) => window.postMessage({type: 'prelude:safe-area',
  top: n, right: n, bottom: n, left: n}, location.origin)"""

#: The close button as a fan meets it: its box, its target, its colour, and
#: whether a tap at its centre lands on it.
CLOSE_SEEN = """() => {
  const b = document.getElementById('playViewClose');
  const r = b.getBoundingClientRect();
  const style = getComputedStyle(b);
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return {left: r.left, top: r.top, right: r.right, bottom: r.bottom,
          w: r.width, h: r.height, background: style.backgroundColor,
          opacity: style.opacity, visibility: style.visibility,
          display: style.display, hit: !!hit && b.contains(hit)};
}"""


def check_close(page, width, height):
    seen = page.evaluate(CLOSE_SEEN)
    assert inside(seen, width, height, margin=NOTCH), seen
    assert seen["w"] >= 44 and seen["h"] >= 44, seen
    assert seen["background"] == "rgb(16, 19, 25)", seen
    assert seen["opacity"] == "1" and seen["visibility"] == "visible", seen
    assert seen["display"] != "none" and seen["hit"], seen


@pytest.mark.parametrize("viewport", SIZES)
def test_the_close_button_is_inside_the_notch_and_never_hides(card, viewport):
    """47 px insets on every side, upright and on its side: the close button
    is wholly inside them, 44 by 44 px on a solid dark disc, and still there
    and tappable 3 s into playback, after the bar has hidden."""
    page = card("3750191", viewport=viewport, fullscreen=False)
    opened(page)
    page.evaluate(SEND_INSETS, NOTCH)
    page.wait_for_function(
        "(n) => document.getElementById('playView').style"
        ".getPropertyValue('--pv-safe-top') === n + 'px'", arg=NOTCH)
    check_close(page, viewport["width"], viewport["height"])
    page.click("#playViewPlay")
    page.wait_for_function("() => document.getElementById('playViewIcon')"
                           ".textContent === 'pause'", polling=50)
    page.wait_for_timeout(3000)
    assert page.evaluate(AUDIO)["paused"] is False
    page.wait_for_function(
        "() => document.getElementById('playViewBar').hasAttribute('data-hidden')",
        polling=50)
    check_close(page, viewport["width"], viewport["height"])
    assert page.errors == []


#: Waits for the next popstate, or answers false after `ms` if none comes.
NEXT_POPSTATE = """(ms) => { window.__popped = new Promise((done) => {
  const t = setTimeout(() => done(false), ms);
  addEventListener('popstate', () => { clearTimeout(t); done(true); }, {once: true});
}); }"""
POPPED = "() => window.__popped"


@pytest.mark.parametrize("match_id", sorted(SEGMENTS["matches"]))
def test_back_closes_the_view_and_the_recording_plays_on(card, match_id):
    page = card(match_id)
    play_to(page, 3)
    length = page.evaluate("() => history.length")
    opened(page)
    assert page.evaluate("() => history.length") == length + 1
    before = page.evaluate(AUDIO)
    page.evaluate("() => history.back()")
    page.wait_for_function("() => document.getElementById('playView').hidden")
    after = page.evaluate(AUDIO)
    assert after["paused"] is False and after["slot"] == before["slot"]
    assert after["at"] >= before["at"]
    assert "prelude_03_moment_card" in page.url
    assert page.errors == []


@pytest.mark.parametrize("how", ("button", "escape"))
def test_closing_takes_the_entry_away_so_back_does_not_reopen(card, how):
    """Closed by its button or by Escape, the view's history entry goes, so
    the entry before it is current again, and a back after that does not
    open the view."""
    page = card("3750191")
    page.evaluate("() => history.pushState({before: true}, '')")
    opened(page)
    assert page.evaluate("() => history.state") == {"preludePlayView": True}
    page.evaluate(NEXT_POPSTATE, 3000)
    if how == "button":
        page.click("#playViewClose")
    else:
        page.keyboard.press("Escape")
    assert page.evaluate(POPPED) is True
    assert page.evaluate("() => history.state") == {"before": True}
    assert page.evaluate(VIEW_STATE)["hidden"]
    page.evaluate(NEXT_POPSTATE, 3000)
    page.evaluate("() => history.back()")
    assert page.evaluate(POPPED) is True
    page.wait_for_timeout(300)
    assert page.evaluate("() => history.state") is None
    assert page.evaluate(VIEW_STATE)["hidden"]
    assert "prelude_03_moment_card" in page.url
    assert page.errors == []


def test_a_refresh_leaves_no_entry_that_swallows_the_first_back(card):
    """A refresh with the view open leaves the view's history entry behind,
    and the view comes back closed. That entry is replaced on load, so
    opening the view again and going back closes it, rather than landing on
    the entry the refresh left and changing nothing a fan can see."""
    page = card("3750191")
    opened(page)
    assert page.evaluate("() => history.state") == {"preludePlayView": True}
    page.reload()
    page.wait_for_function(OPEN_OFFERED)
    page.wait_for_function(track_reads("valuemax", "v > 0"))
    assert page.evaluate("() => history.state") is None
    assert page.evaluate(VIEW_STATE)["hidden"]
    opened(page)
    assert page.evaluate("() => history.state") == {"preludePlayView": True}
    page.evaluate(NEXT_POPSTATE, 3000)
    page.evaluate("() => history.back()")
    assert page.evaluate(POPPED) is True
    page.wait_for_function("() => document.getElementById('playView').hidden")
    assert page.evaluate("() => history.state") is None
    assert "prelude_03_moment_card" in page.url
    assert page.errors == []


def test_in_the_shell_the_frame_is_the_visual_viewport(engine, web_server):
    """The shell in a window 414 by 896 whose visible part is 715 tall: open,
    the frame is the visible part, and the pitch's outline, the bar, the
    scrubber and the close button are inside it on the page; closed, the
    frame's box is the stylesheet's again."""
    context = engine.new_context(
        viewport={"width": 414, "height": 896}, has_touch=True, is_mobile=True,
    )
    context.add_init_script(NO_FULLSCREEN)
    context.add_init_script(shorter_visual_viewport(715))
    try:
        page = context.new_page()
        remember(page, web_server, "3750191", "neutral", None)
        page.goto(web_server.url(SHELL))
        page.wait_for_function("() => document.getElementById('launch').hidden")
        page.evaluate("() => { document.getElementById('screen').src = "
                      "'prelude_03_moment_card.html?match=3750191'; }")
        page.wait_for_function(
            "() => { const d = document.getElementById('screen').contentDocument; "
            "const b = d && d.getElementById('playViewOpen'); return !!b && !b.disabled; }"
        )
        closed = page.evaluate(FRAME)
        frame = page.frame_locator("#screen")
        frame.locator("#playViewOpen").click()
        page.wait_for_function(
            "() => document.getElementById('frame').getBoundingClientRect().height === 715")
        inside_card = page.frame(url=re.compile(r"prelude_03_moment_card"))
        inside_card.wait_for_function(
            "() => document.getElementById('playViewSurface').clientHeight === 715")
        whole = page.evaluate(FRAME)
        assert (whole["x"], whole["y"], whole["w"], whole["h"]) == (0, 0, 414, 715)
        offset = page.evaluate(
            "() => document.getElementById('screen').getBoundingClientRect().top")
        parts = inside_card.evaluate(VISIBLE_PARTS)
        for name in ("pitch", "bar", "scrubber", "close"):
            part = dict(parts[name])
            part["top"] += offset
            part["bottom"] += offset
            assert inside(part, 414, 715), (name, part)
        frame.locator("#playViewClose").click()
        page.wait_for_function(
            "() => !document.documentElement.hasAttribute('data-play-view')")
        assert page.evaluate(FRAME) == closed
        assert page.evaluate(
            "() => ['top', 'left', 'width', 'height'].map("
            "(k) => document.getElementById('frame').style.getPropertyValue(k))"
        ) == ["", "", "", ""]
    finally:
        context.close()
