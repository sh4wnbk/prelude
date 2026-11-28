"""The bird's-eye renderer and its football adapter, on a test page.

`app/web/birdseye.js` draws primitives up to a time and `app/web/birdseye-
football.js` turns a slot's records into them on a pitch. Neither is on a
screen yet, so the page they are checked on is
`tests/browser/pages/birdseye.html`, served from a temporary directory beside
copies of the two scripts and the two files they read. Nothing is written into
the repo.

The pictures are drawn at 844 by 390, the phone on its side, which is the
size the review renders in `docs/images/birdseye/` are taken at.

What is held, for every slot of both matches:

* the finished picture, at the last segment's `start_ms`, draws exactly the
  records in `draw_from`, and nothing is drawn before its segment starts;
* the frame, the sides, the listener's colour and the goal frame, from the
  records, with the 1986 shot and Butcher's Dribbled Past as literals;
* one flag per named player, its text the slot's `names` entry and no digit,
  no two flags meeting and no flag over a node;
* the current segment at full opacity and everything earlier at 0.4, and a
  pulse when a segment starts except under reduced motion;
* the renderer names no sport, and no "Verified from play data" appears.
"""

import json
import re
import shutil
from pathlib import Path

import pytest

from tests.browser import server as local_server
from tests.browser.conftest import WEB

PAGE = Path(__file__).resolve().parent / "pages" / "birdseye.html"
SERVED = (
    "birdseye.js",
    "birdseye-football.js",
    "play_segments.json",
    "segment_timings.json",
)
LANDSCAPE = {"width": 844, "height": 390}

SEGMENTS = json.loads((WEB / "play_segments.json").read_text(encoding="utf-8"))
TIMINGS = json.loads((WEB / "segment_timings.json").read_text(encoding="utf-8"))
NARRATIONS = json.loads((WEB / "narrations.json").read_text(encoding="utf-8"))[
    "narrations"
]

EVERY_SLOT = tuple(
    (match_id, slot)
    for match_id in sorted(SEGMENTS["matches"])
    for slot in sorted(SEGMENTS["matches"][match_id]["slots"])
)

SPORT_WORDS = ("pitch", "ball", "goal", "shot", "player", "football", "soccer")
LABEL = "Verified from play data"

#: The adapter's two colours, read off the page rather than written here.
TONES = "() => [Prelude.birdseyeFootball.AMBER, Prelude.birdseyeFootball.CHALK]"

#: What one picture drew, read off the DOM: every element carrying a mark id,
#: each node's centre and the extent it claims, each flag's pill and text,
#: and anything in the renderer's layers that is none of those.
DRAWN = """(ms) => {
  const answer = window.__view.picture(ms);
  const layer = (name) => document.querySelector('[data-layer="' + name + '"]');
  const marks = new Set(), other = [], nodes = [], flags = [], opacity = {};
  for (const name of ['paths', 'nodes']) {
    for (const child of layer(name).children) {
      if (!child.hasAttribute('data-mark')) { other.push(child.outerHTML); continue; }
      const id = child.getAttribute('data-mark');
      marks.add(id);
      opacity[id] = Number(child.getAttribute('opacity'));
      if (child.hasAttribute('data-node')) {
        const box = child.getBBox();
        nodes.push({id, kind: child.getAttribute('data-node'),
                    cx: Number(child.getAttribute('data-cx')),
                    cy: Number(child.getAttribute('data-cy')),
                    box: {x: box.x, y: box.y, w: box.width, h: box.height}});
      }
    }
  }
  for (const child of layer('flags').children) {
    if (!child.hasAttribute('data-flag')) { other.push(child.outerHTML); continue; }
    const pill = child.querySelector('[data-pill]').getBBox();
    flags.push({actor: child.getAttribute('data-flag'),
                text: child.querySelector('text').textContent,
                opacity: Number(child.getAttribute('opacity')),
                unplaced: child.hasAttribute('data-unplaced'),
                box: {x: pill.x, y: pill.y, w: pill.width, h: pill.height}});
  }
  return {current: answer.current, drawn: answer.drawn, marks: [...marks],
          other, nodes, flags, opacity,
          pulses: document.querySelectorAll('[data-pulse]').length};
}"""

FRAMES = """() => Object.fromEntries(
  [...document.querySelectorAll('[data-goal-frame]')].map((frame) => [
    frame.getAttribute('data-goal-frame'),
    {stroke: frame.getAttribute('stroke'),
     lit: frame.hasAttribute('data-highlighted')}]))"""


def listener_for(match_id, slot):
    return NARRATIONS[match_id]["slots"][slot]["listener_side"]


def starts(match_id, slot):
    return [one["start_ms"] for one in TIMINGS["matches"][match_id][slot]["segments"]]


def meets(a, b):
    return (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
            and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])


@pytest.fixture(scope="module")
def birdseye_server(tmp_path_factory):
    root = tmp_path_factory.mktemp("birdseye")
    shutil.copy(PAGE, root / "index.html")
    for name in SERVED:
        shutil.copy(WEB / name, root / name)
    running = local_server.serve(root)
    yield running
    running.shutdown()
    running.server_close()


@pytest.fixture
def mount(playwright_browser, birdseye_server):
    contexts = []

    def open_slot(match_id, slot, listener="from-slot", reduced=False):
        if listener == "from-slot":
            listener = listener_for(match_id, slot)
        context = playwright_browser.new_context(
            viewport=LANDSCAPE,
            reduced_motion="reduce" if reduced else "no-preference",
        )
        contexts.append(context)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(birdseye_server.url(
            "index.html", match=match_id, slot=slot, listener=listener,
        ))
        page.wait_for_function(
            "() => document.documentElement.hasAttribute('data-mounted') || "
            "document.documentElement.hasAttribute('data-failed')"
        )
        failed = page.evaluate(
            "() => document.documentElement.getAttribute('data-failed')"
        )
        assert failed is None, failed
        page.errors = errors
        return page

    yield open_slot
    for context in contexts:
        context.close()


def test_the_renderer_names_no_sport():
    text = (WEB / "birdseye.js").read_text(encoding="utf-8").lower()
    found = [word for word in SPORT_WORDS if word in text]
    assert found == []


def test_neither_script_carries_the_label():
    for name in ("birdseye.js", "birdseye-football.js"):
        assert LABEL.lower() not in (WEB / name).read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_the_finished_picture_is_exactly_draw_from(mount, match_id, slot):
    page = mount(match_id, slot)
    times = starts(match_id, slot)
    drawn = page.evaluate(DRAWN, times[-1])
    expected = set(SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"])
    assert set(drawn["marks"]) == expected
    assert sorted(drawn["drawn"]) == sorted(expected)
    assert drawn["other"] == []
    assert drawn["current"] == len(times) - 1
    assert page.errors == []


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_nothing_is_drawn_before_its_segment_starts(mount, match_id, slot):
    page = mount(match_id, slot)
    draw_from = SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"]
    times = starts(match_id, slot)
    first = page.evaluate(DRAWN, times[0] - 1)
    assert (first["marks"], first["flags"], first["current"]) == ([], [], -1)
    for number, start in enumerate(times):
        drawn = set(page.evaluate(DRAWN, start - 1)["marks"])
        assert all(draw_from[one] < number for one in drawn), (number, drawn)
        assert drawn == {
            one for one, at in draw_from.items() if times[at] <= start - 1
        }, number


def test_the_1986_shot_runs_to_the_goal_line_with_the_burst_at_its_end(mount):
    records = SEGMENTS["matches"]["3750191"]["records"]
    shots = [i for i, r in records.items() if r["type"] == "Shot"]
    assert len(shots) == 1
    page = mount("3750191", "storyteller_neutral")
    mark = page.evaluate(
        "(id) => window.__view.marks.find((one) => one.id === id)", shots[0]
    )
    assert (mark["kind"], mark["endBurst"]) == ("object", True)
    assert mark["at"] == [113.4, 49.5]
    assert mark["to"] == [120.0, 41.7]
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    bursts = [n for n in drawn["nodes"] if n["id"] == shots[0]]
    assert [(n["kind"], n["cx"], n["cy"]) for n in bursts] == [("burst", 120.0, 41.7)]


def test_butchers_dribbled_past_is_turned_into_the_one_frame(mount):
    records = SEGMENTS["matches"]["3750191"]["records"]
    found = [(i, r) for i, r in records.items() if r["index"] == 1961]
    assert len(found) == 1
    event_id, record = found[0]
    assert (record["type"], record["player"]) == ("Dribbled Past", "Terry Butcher")
    assert record["location"] == [33.0, 11.5]
    page = mount("3750191", "storyteller_neutral")
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    ring = [n for n in drawn["nodes"] if n["id"] == event_id]
    assert [(n["kind"], n["cx"], n["cy"]) for n in ring] == [("ring", 87.0, 68.5)]


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_every_mark_is_its_record_in_the_one_frame(mount, match_id, slot):
    match = SEGMENTS["matches"][match_id]
    goals = [r for r in match["records"].values()
             if r["type"] == "Shot" and r["outcome"] == "Goal"]
    assert len(goals) == 1
    scorer = goals[0]["team"]
    kinds = {
        "Pass": "object", "Carry": "actor", "Dribble": "ring",
        "Dribbled Past": "ring", "Shot": "object", "Ball Receipt*": "dot",
        "Ball Recovery": "dot", "Pressure": "dot",
    }
    page = mount(match_id, slot)
    amber, chalk = page.evaluate(TONES)
    listener = listener_for(match_id, slot)
    draw_from = match["slots"][slot]["draw_from"]
    for mark in page.evaluate("() => window.__view.marks"):
        record = match["records"][mark["id"]]
        turned = record["team"] != scorer

        def framed(point):
            if point is None:
                return None
            x, y = point[0], point[1]
            return [120 - x, 80 - y] if turned else [x, y]

        assert mark["kind"] == kinds[record["type"]]
        assert mark["at"] == framed(record["location"])
        if mark["kind"] in ("object", "actor"):
            assert mark["to"] == framed(record["end_location"])
        else:
            assert mark["to"] is None
        assert mark["crossed"] is turned
        assert mark["tone"] == (amber if record["team"] == listener else chalk)
        assert mark["step"] == draw_from[mark["id"]]


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_a_line_ending_on_a_node_stops_outside_it(mount, match_id, slot):
    page = mount(match_id, slot)
    page.evaluate(DRAWN, starts(match_id, slot)[-1])
    gaps = page.evaluate("""() => {
      const rect = document.getElementById('surface').getBoundingClientRect();
      const view = document.getElementById('surface').viewBox.baseVal;
      const u = Math.max(view.width / rect.width, view.height / rect.height);
      const nodes = [...document.querySelectorAll('[data-node]')].map((n) => ({
        x: Number(n.getAttribute('data-cx')), y: Number(n.getAttribute('data-cy')),
        r: Number(n.getAttribute('data-r'))}));
      const out = [];
      for (const path of document.querySelectorAll('[data-layer="paths"] [data-mark]')) {
        const mark = window.__view.marks.find((m) => m.id === path.getAttribute('data-mark'));
        const [tx, ty] = path.getAttribute('data-tip').split(' ').map(Number);
        const near = nodes.filter(
          (n) => Math.hypot(n.x - mark.to[0], n.y - mark.to[1]) < 0.6);
        if (!near.length) continue;
        const n = near.reduce((a, b) => (b.r > a.r ? b : a));
        out.push([Math.hypot(n.x - tx, n.y - ty), n.r + 4 * u]);
      }
      return out;
    }""")
    assert gaps
    for distance, wanted in gaps:
        assert distance == pytest.approx(wanted, abs=1e-6)


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_the_finished_flags_meet_nothing(mount, match_id, slot):
    page = mount(match_id, slot)
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    flags = drawn["flags"]
    assert flags and not any(flag["unplaced"] for flag in flags)
    for n, one in enumerate(flags):
        for other in flags[n + 1:]:
            assert not meets(one["box"], other["box"]), (one["actor"], other["actor"])
        for node in drawn["nodes"]:
            assert not meets(one["box"], node["box"]), (one["actor"], node["id"])


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_each_flag_is_the_name_the_narration_used(mount, match_id, slot):
    slot_doc = SEGMENTS["matches"][match_id]["slots"][slot]
    page = mount(match_id, slot)
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    shown = {flag["actor"]: flag["text"] for flag in drawn["flags"]}
    assert shown == slot_doc["names"]
    assert not any(re.search(r"\d", text) for text in shown.values())


def test_a_player_the_narration_never_names_has_no_flag(mount):
    records = SEGMENTS["matches"]["3750191"]["records"]
    slot_doc = SEGMENTS["matches"]["3750191"]["slots"]["buddy_scored"]
    assert "Peter Reid" in {r["player"] for r in records.values()}
    assert "Peter Reid" not in slot_doc["names"]
    page = mount("3750191", "buddy_scored")
    drawn = page.evaluate(DRAWN, starts("3750191", "buddy_scored")[-1])
    assert "Peter Reid" not in {flag["actor"] for flag in drawn["flags"]}


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_a_flag_is_shown_from_its_flag_from(mount, match_id, slot):
    slot_doc = SEGMENTS["matches"][match_id]["slots"][slot]
    times = starts(match_id, slot)
    page = mount(match_id, slot)
    for number, start in enumerate(times):
        drawn = page.evaluate(DRAWN, start)
        assert {flag["actor"] for flag in drawn["flags"]} == {
            player for player, at in slot_doc["flag_from"].items() if at <= number
        }, number


def test_mid_play_earlier_marks_are_dimmed(mount):
    slot_doc = SEGMENTS["matches"]["3750191"]["slots"]["storyteller_neutral"]
    butcher = [n for n, s in enumerate(slot_doc["segments"]) if s["said"] == "Butcher"]
    assert butcher == [4]
    page = mount("3750191", "storyteller_neutral")
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[4])
    assert drawn["current"] == 4
    steps = slot_doc["draw_from"]
    assert {steps[i] for i in drawn["marks"]} >= {0, 4}
    for event_id, value in drawn["opacity"].items():
        assert value == (1 if steps[event_id] == 4 else 0.4), event_id
    flags = {flag["actor"]: flag["opacity"] for flag in drawn["flags"]}
    assert flags["Terry Butcher"] == 1
    assert flags["José Luis Cuciuffo"] == 0.4


@pytest.mark.parametrize("listener,expected", [
    ("Argentina", "amber"), ("England", "chalk"), (None, "chalk"),
])
def test_the_goal_frame_takes_the_scoring_sides_colour(mount, listener, expected):
    page = mount("3750191", "storyteller_neutral", listener=listener)
    amber, chalk = page.evaluate(TONES)
    times = starts("3750191", "storyteller_neutral")
    page.evaluate(DRAWN, times[0])
    before = page.evaluate(FRAMES)
    assert not before["left"]["lit"] and not before["right"]["lit"]
    page.evaluate(DRAWN, times[-1])
    frames = page.evaluate(FRAMES)
    assert frames["right"] == {
        "stroke": amber if expected == "amber" else chalk, "lit": True,
    }
    assert frames["left"]["lit"] is False


def test_a_pulse_marks_a_segment_starting(mount):
    page = mount("3750191", "storyteller_neutral")
    assert page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[0])["pulses"] == 1


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_pulse_under_reduced_motion(mount, match_id, slot):
    page = mount(match_id, slot, reduced=True)
    for start in starts(match_id, slot):
        assert page.evaluate(DRAWN, start)["pulses"] == 0


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_verified_label_in_the_view(mount, match_id, slot):
    page = mount(match_id, slot)
    page.evaluate(DRAWN, starts(match_id, slot)[-1])
    shown = page.evaluate(
        "() => document.body.innerText + ' ' + "
        "document.getElementById('surface').textContent"
    )
    assert LABEL.lower() not in shown.lower()
