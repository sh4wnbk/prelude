"""The bird's-eye renderer and its football adapter, on a test page.

`app/web/birdseye.js` draws primitives up to a time and `app/web/birdseye-
football.js` turns a slot's records into them on a pitch. They are checked
here apart from any screen, on `tests/browser/pages/birdseye.html`, served
from a temporary directory beside copies of the two scripts and the two files
they read. Nothing is written into the repo.

The pictures are drawn at 844 by 390, the phone on its side, which is the
size the review renders in `docs/images/birdseye/` are taken at.

What is held, for every slot of both matches:

* the finished picture draws exactly the records in `draw_from`, nothing is
  drawn before its segment starts, and the finished picture's current segment
  is the Shot's, at full opacity with the burst and the goal frame;
* every record's player has a circle at its location, a completed pass a
  circle for its recipient and an incomplete one none, every 2022 pass starts
  at its passer's circle, and the frame, the sides and the colours follow the
  records, with the 1986 shot and Butcher's Dribbled Past as literals;
* amber is the play: in every slot every line, arrowhead, glow and burst is
  amber, and the goal frame with them, while a circle is plain for the
  scoring side and crossed for the other, filled amber for the listener's own
  side and chalk for everyone else, so a neutral listener gets chalk circles.
  Every colour here is the one the browser reports for the drawn element,
  through `getComputedStyle`, not the attribute it was given, so a stylesheet
  that paints over it fails the test;
* no arrowhead tip lies behind its line's start, in any slot;
* one flag per named player, its text the slot's `names` with no digit, and
  no flag meeting a line, a node or another flag, finished or at any segment
  start; Di María's flag at "set up Di María";
* earlier circles and flags at 60% and earlier lines at 40%, the current
  circles glowing, and a dashed join from each 1986 `buddy_scored` dribble
  to the next, with none in 2022;
* the grass covering the viewport at one scale on both axes;
* a pulse when a segment starts except under reduced motion;
* each segment's lines drawing themselves one after another in record order,
  half drawn half way through with no arrowhead, and all full by the time the
  next segment starts; every spoken line full at once after a scrub and as
  its segment starts under reduced motion;
* at the 1986 Butcher duel, Butcher's X above Maradona's circle;
* for every slot at every segment start, each line 1.2% of the short side
  wide (never under 4 px, held at 300 by 240) with round caps and its dark
  outline, each arrowhead solid and three times the width long and wide,
  dashed lines the same width with dashes and gaps 2.2 and 2.6 times it,
  the current segment's lines glowing and earlier ones at 40% at the same
  width;
* no sport word in the renderer and no "Verified from play data" in the view.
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
DI_MARIA = "Ángel Fabián Di María Hernández"

#: The adapter's two colours, read off the page rather than written here:
#: the values it hands the renderer.
TONES = "() => [Prelude.birdseyeFootball.AMBER, Prelude.birdseyeFootball.CHALK]"

#: The same two as the browser reports them once drawn, which is what every
#: check of a drawn colour is held to. A rect is painted with each and read
#: back through `getComputedStyle`, so the comparison is the browser's own
#: form (`rgb(...)`) and no colour is written down here.
DRAWN_TONES = """() => {
  const svg = document.querySelector('svg');
  const probe = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
  svg.appendChild(probe);
  const asDrawn = (colour) => {
    probe.setAttribute('fill', colour);
    return getComputedStyle(probe).fill;
  };
  const seen = [asDrawn(Prelude.birdseyeFootball.AMBER),
                asDrawn(Prelude.birdseyeFootball.CHALK)];
  probe.remove();
  return seen;
}"""

#: What one picture drew, read off the DOM: every element carrying a mark id,
#: each node with its centre and the box it draws in, each line with its
#: drawn segment, half its outlined width and its arrowhead's box, each flag
#: with its pill's box, and anything in the renderer's layers that is none of
#: those.
#: `READ` reads whatever picture is on the page, and `DRAWN` draws one at a
#: time first. `tests/browser/test_the_play_view.py` reads the play view
#: with `READ`.
READ = """() => {
  const layer = (name) => document.querySelector('[data-layer="' + name + '"]');
  const boxOf = (el) => { const b = el.getBBox();
    return {x: b.x, y: b.y, w: b.width, h: b.height}; };
  const marks = new Set(), other = [], nodes = [], lines = [], flags = [];
  const opacity = {};
  for (const name of ['paths', 'nodes']) {
    for (const child of layer(name).children) {
      if (!child.hasAttribute('data-mark')) { other.push(child.outerHTML); continue; }
      const id = child.getAttribute('data-mark');
      marks.add(id);
      (opacity[id] = opacity[id] || []).push(Number(child.getAttribute('opacity')));
      if (child.hasAttribute('data-node')) {
        nodes.push({id, kind: child.getAttribute('data-node'),
                    actor: child.getAttribute('data-actor'),
                    crossed: child.getAttribute('data-crossed'),
                    tone: child.getAttribute('data-tone'),
                    fill: (() => {
                      const shape = child.querySelector('circle:not([data-glow])');
                      return shape ? getComputedStyle(shape).fill : null;
                    })(),
                    opacity: Number(child.getAttribute('opacity')),
                    cx: Number(child.getAttribute('data-cx')),
                    cy: Number(child.getAttribute('data-cy')),
                    r: Number(child.getAttribute('data-r')),
                    box: boxOf(child)});
      } else {
        const under = child.querySelector('[data-under]');
        lines.push({id, kind: child.getAttribute('data-line'),
                    opacity: Number(child.getAttribute('opacity')),
                    tip: child.getAttribute('data-tip').split(' ').map(Number),
                    segment: ['x1', 'y1', 'x2', 'y2'].map(
                      (k) => Number(under.getAttribute(k))),
                    half: Number(under.getAttribute('stroke-width')) / 2,
                    head: child.querySelector('[data-head]')
                      ? boxOf(child.querySelector('[data-head]')) : null});
      }
    }
  }
  for (const child of layer('flags').children) {
    if (!child.hasAttribute('data-flag')) { other.push(child.outerHTML); continue; }
    flags.push({actor: child.getAttribute('data-flag'),
                text: child.querySelector('text').textContent,
                opacity: Number(child.getAttribute('opacity')),
                unplaced: child.hasAttribute('data-unplaced'),
                box: boxOf(child.querySelector('[data-pill]'))});
  }
  return {marks: [...marks], other, nodes, lines, flags, opacity,
          pulses: document.querySelectorAll('[data-pulse]').length};
}"""

#: `DRAWN` draws a still picture, every spoken line in full, which is what a
#: picture shown at once is; `PLAYED` draws one as a segment starts while
#: the recording plays, which is when a pulse grows and a line starts to
#: draw itself.
DRAWN = """(ms) => {
  const answer = window.__view.picture(ms, {still: true});
  return Object.assign((%s)(), {current: answer.current, drawn: answer.drawn});
}""" % READ

PLAYED = """(ms) => {
  const answer = window.__view.picture(ms);
  return Object.assign((%s)(), {current: answer.current, drawn: answer.drawn});
}""" % READ

FRAMES = """() => Object.fromEntries(
  [...document.querySelectorAll('[data-goal-frame]')].map((frame) => [
    frame.getAttribute('data-goal-frame'),
    {stroke: getComputedStyle(frame).stroke,
     lit: frame.hasAttribute('data-highlighted'),
     opacity: getComputedStyle(frame).opacity}]))"""


def listener_for(match_id, slot):
    return NARRATIONS[match_id]["slots"][slot]["listener_side"]


def starts(match_id, slot):
    return [one["start_ms"] for one in TIMINGS["matches"][match_id][slot]["segments"]]


def the_goal(match_id):
    records = SEGMENTS["matches"][match_id]["records"]
    found = [i for i, r in records.items()
             if r["type"] == "Shot" and r["outcome"] == "Goal"]
    assert len(found) == 1
    return found[0]


def meets(a, b):
    return (a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"]
            and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"])


def crosses(segment, box):
    """Whether a segment touches a box: the Liang-Barsky clip."""
    x1, y1, x2, y2 = segment
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - box["x"]), (dx, box["x"] + box["w"] - x1),
                 (-dy, y1 - box["y"]), (dy, box["y"] + box["h"] - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return True


def grown(box, by):
    return {"x": box["x"] - by, "y": box["y"] - by,
            "w": box["w"] + 2 * by, "h": box["h"] + 2 * by}


def clashes(drawn):
    """Every flag that meets another flag, a node or a line, by name."""
    found = []
    flags = drawn["flags"]
    for n, one in enumerate(flags):
        if one["unplaced"]:
            found.append((one["actor"], "unplaced"))
        for other in flags[n + 1:]:
            if meets(one["box"], other["box"]):
                found.append((one["actor"], other["actor"]))
        for node in drawn["nodes"]:
            if meets(one["box"], node["box"]):
                found.append((one["actor"], node["kind"], node["id"]))
        for line in drawn["lines"]:
            if (crosses(line["segment"], grown(one["box"], line["half"]))
                    or (line["head"] and meets(one["box"], line["head"]))):
                found.append((one["actor"], "line", line["id"]))
    return found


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
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    expected = set(SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"])
    assert set(drawn["marks"]) == expected
    assert sorted(drawn["drawn"]) == sorted(expected)
    assert drawn["other"] == []
    assert page.errors == []


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_the_finished_picture_is_current_at_the_shot(mount, match_id, slot):
    draw_from = SEGMENTS["matches"][match_id]["slots"][slot]["draw_from"]
    goal = the_goal(match_id)
    page = mount(match_id, slot)
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    assert drawn["current"] == draw_from[goal]
    assert drawn["opacity"][goal] and set(drawn["opacity"][goal]) == {1}
    bursts = [n for n in drawn["nodes"] if n["kind"] == "burst"]
    assert [(n["id"], n["opacity"]) for n in bursts] == [(goal, 1)]
    frames = page.evaluate(FRAMES)
    assert frames["right"]["lit"] and frames["right"]["opacity"] == "1"


def test_a_segment_that_draws_nothing_never_becomes_current(mount):
    slot_doc = SEGMENTS["matches"]["3869685"]["slots"]["storyteller_neutral"]
    used = set(slot_doc["draw_from"].values())
    empty = [n for n in range(len(slot_doc["segments"])) if n not in used]
    assert empty
    page = mount("3869685", "storyteller_neutral")
    times = starts("3869685", "storyteller_neutral")
    for n in empty:
        current = page.evaluate(DRAWN, times[n])["current"]
        assert current == max(m for m in used if m <= n), n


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


def test_the_1986_shot_runs_into_the_net_to_a_larger_burst(mount):
    goal = the_goal("3750191")
    page = mount("3750191", "storyteller_neutral")
    mark = page.evaluate(
        "(id) => window.__view.marks.find((one) => one.id === id)", goal
    )
    assert mark["at"] == [113.4, 49.5]
    assert mark["line"] == {"to": [120.0, 41.7], "dashed": False, "burst": True}
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    bursts = [n for n in drawn["nodes"] if n["kind"] == "burst"]
    assert [(n["id"], n["cx"], n["cy"]) for n in bursts] == [(goal, 120.0, 41.7)]
    others = [n["r"] for n in drawn["nodes"] if n["kind"] != "burst"]
    assert bursts[0]["r"] > max(others)
    line = [one for one in drawn["lines"] if one["id"] == goal]
    assert len(line) == 1 and line[0]["tip"] == [120.0, 41.7]


@pytest.mark.parametrize("listener", ["Argentina", "England", None])
def test_the_burst_and_the_goal_frame_are_amber_for_every_listener(
    mount, listener,
):
    page = mount("3750191", "storyteller_neutral", listener=listener)
    amber, chalk = page.evaluate(DRAWN_TONES)
    times = starts("3750191", "storyteller_neutral")
    page.evaluate(DRAWN, times[0])
    before = page.evaluate(FRAMES)
    assert not before["left"]["lit"] and not before["right"]["lit"]
    assert before["right"]["stroke"] != amber
    drawn = page.evaluate(DRAWN, times[-1])
    assert [n["fill"] for n in drawn["nodes"] if n["kind"] == "burst"] == [amber]
    frames = page.evaluate(FRAMES)
    assert (frames["right"]["stroke"], frames["right"]["lit"]) == (amber, True)
    assert frames["left"]["lit"] is False


def test_butchers_dribbled_past_is_turned_into_the_one_frame(mount):
    records = SEGMENTS["matches"]["3750191"]["records"]
    found = [(i, r) for i, r in records.items() if r["index"] == 1961]
    assert len(found) == 1
    event_id, record = found[0]
    assert (record["type"], record["player"]) == ("Dribbled Past", "Terry Butcher")
    assert record["location"] == [33.0, 11.5]
    page = mount("3750191", "storyteller_neutral")
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    mine = sorted(
        ((n["kind"], n["cx"], n["cy"], n["actor"] or "", n["crossed"] or "")
         for n in drawn["nodes"] if n["id"] == event_id)
    )
    assert mine == [
        ("dot", 87.0, 68.5, "Terry Butcher", "true"),
        ("ring", 87.0, 68.5, "", ""),
    ]


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_every_mark_is_its_record_in_the_one_frame(mount, match_id, slot):
    match = SEGMENTS["matches"][match_id]
    scorer = match["records"][the_goal(match_id)]["team"]
    page = mount(match_id, slot)
    amber, chalk = page.evaluate(TONES)
    listener = listener_for(match_id, slot)
    draw_from = match["slots"][slot]["draw_from"]
    marks = page.evaluate("() => window.__view.marks")
    assert {mark["id"] for mark in marks} == set(draw_from)
    for mark in marks:
        record = match["records"][mark["id"]]
        turned = record["team"] != scorer

        def framed(point):
            x, y = point[0], point[1]
            return [120 - x, 80 - y] if turned else [x, y]

        tone = amber if record["team"] == listener else chalk
        assert mark["at"] == framed(record["location"])
        assert (mark["actor"], mark["crossed"], mark["tone"]) == (
            record["player"], turned, tone,
        )
        assert mark["step"] == draw_from[mark["id"]]
        assert mark["ring"] is (record["type"] in ("Dribble", "Dribbled Past"))
        if record["type"] in ("Pass", "Carry", "Shot"):
            assert mark["line"] == {
                "to": framed(record["end_location"]),
                "dashed": record["type"] == "Carry",
                "burst": record["type"] == "Shot",
            }
        else:
            assert mark["line"] is None
        if record.get("recipient"):
            assert mark["end"] == {
                "actor": record["recipient"], "tone": tone, "crossed": turned,
            }
        else:
            assert mark["end"] is None


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_every_record_draws_its_players_circle(mount, match_id, slot):
    match = SEGMENTS["matches"][match_id]
    slot_doc = match["slots"][slot]
    page = mount(match_id, slot)
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    circles = [n for n in drawn["nodes"] if n["kind"] == "dot"]
    for event_id in slot_doc["draw_from"]:
        record = match["records"][event_id]
        mine = [n for n in circles if n["id"] == event_id]
        own = [n for n in mine if n["actor"] == record["player"]]
        assert len(own) >= 1, event_id
        assert len(mine) == (2 if record.get("recipient") else 1), event_id
    assert set(slot_doc["names"]) <= {n["actor"] for n in circles}


def test_every_2022_pass_starts_at_its_passers_circle(mount):
    match = SEGMENTS["matches"]["3869685"]
    records = match["records"]
    for slot in match["slots"]:
        page = mount("3869685", slot)
        drawn = page.evaluate(DRAWN, starts("3869685", slot)[-1])
        passes = [i for i in match["slots"][slot]["draw_from"]
                  if records[i]["type"] == "Pass"]
        assert passes
        for event_id in passes:
            line = [one for one in drawn["lines"] if one["id"] == event_id][0]
            circle = [n for n in drawn["nodes"] if n["id"] == event_id
                      and n["kind"] == "dot"
                      and n["actor"] == records[event_id]["player"]]
            assert len(circle) == 1, event_id
            assert line["segment"][:2] == [circle[0]["cx"], circle[0]["cy"]]


def test_an_incomplete_pass_draws_no_recipient_circle(mount):
    """The writer gives only a completed pass a `recipient`; a pass without
    one, which is how an incomplete pass is written, draws its passer's
    circle and its line and no circle at the line's end."""
    records = SEGMENTS["matches"]["3869685"]["records"]
    passes = [i for i, r in records.items() if r["type"] == "Pass"]
    page = mount("3869685", "storyteller_neutral")
    counts = page.evaluate("""(passes) => {
      const data = JSON.parse(JSON.stringify(window.__data));
      const records = data.segments.matches['3869685'].records;
      const before = {};
      for (const id of passes) before[id] = !!records[id].recipient;
      for (const id of passes) delete records[id].recipient;
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.style.width = '844px'; svg.style.height = '390px';
      document.body.appendChild(svg);
      const view = Prelude.birdseyeFootball.mount(
        svg, data, '3869685', 'storyteller_neutral', null);
      view.picture(1e9);
      const out = {};
      for (const id of passes) {
        out[id] = {before: before[id],
                   end: view.marks.find((m) => m.id === id).end,
                   circles: svg.querySelectorAll(
                     '[data-node="dot"][data-mark="' + id + '"]').length};
      }
      return out;
    }""", passes)
    for event_id, seen in counts.items():
        assert seen == {"before": True, "end": None, "circles": 1}, event_id


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_a_line_ending_on_a_node_stops_outside_it(mount, match_id, slot):
    page = mount(match_id, slot)
    drawn = page.evaluate(DRAWN, starts(match_id, slot)[-1])
    u = page.evaluate("""() => {
      const svg = document.getElementById('surface');
      const rect = svg.getBoundingClientRect(), view = svg.viewBox.baseVal;
      return Math.max(view.width / rect.width, view.height / rect.height);
    }""")
    marks = {m["id"]: m for m in page.evaluate("() => window.__view.marks")}
    checked = 0
    for line in drawn["lines"]:
        if line["kind"] == "join":
            continue
        to = marks[line["id"]]["line"]["to"]
        if marks[line["id"]]["line"]["burst"]:
            continue
        near = [n for n in drawn["nodes"] if n["kind"] != "burst"
                and ((n["cx"] - to[0]) ** 2 + (n["cy"] - to[1]) ** 2) ** 0.5 < 0.6]
        if not near:
            continue
        node = max(near, key=lambda n: n["r"])
        tip = line["tip"]
        gap = ((node["cx"] - tip[0]) ** 2 + (node["cy"] - tip[1]) ** 2) ** 0.5
        assert gap == pytest.approx(node["r"] + 4 * u, abs=1e-6)
        checked += 1
    assert checked


def test_a_dashed_line_joins_each_1986_buddy_scored_dribble_to_the_next(mount):
    """Maradona's four dribbles in 1986 `buddy_scored` claim no Carry, so
    nothing drawn joins one ring to the next; each later ring carries a join
    from the one before, dashed, from outside the first circle to outside the
    second."""
    records = SEGMENTS["matches"]["3750191"]["records"]
    slot_doc = SEGMENTS["matches"]["3750191"]["slots"]["buddy_scored"]
    dribbles = sorted(
        (i for i in slot_doc["draw_from"] if records[i]["type"] == "Dribble"),
        key=lambda i: records[i]["index"],
    )
    assert len(dribbles) == 4
    page = mount("3750191", "buddy_scored")
    drawn = page.evaluate(DRAWN, starts("3750191", "buddy_scored")[-1])
    joins = {line["id"]: line for line in drawn["lines"] if line["kind"] == "join"}
    rings = {n["id"]: n for n in drawn["nodes"] if n["kind"] == "ring"}
    dots = {n["id"]: n for n in drawn["nodes"] if n["kind"] == "dot"}
    for first, second in zip(dribbles, dribbles[1:]):
        assert second in joins, (first, second)
        x1, y1, x2, y2 = joins[second]["segment"]
        a, b = rings[first], dots[second]
        start = ((x1 - a["cx"]) ** 2 + (y1 - a["cy"]) ** 2) ** 0.5
        end = ((x2 - b["cx"]) ** 2 + (y2 - b["cy"]) ** 2) ** 0.5
        assert start >= b["r"] and end >= b["r"], (first, second)
        # And it runs from the first towards the second.
        assert (x2 - x1) * (b["cx"] - a["cx"]) + (y2 - y1) * (b["cy"] - a["cy"]) > 0
        dashed = page.evaluate(
            "(id) => document.querySelector('[data-line=\"join\"][data-mark=\"' + id + '\"] line')"
            ".getAttribute('stroke-dasharray')", second)
        assert dashed
        assert joins[second]["opacity"] in (0.4, 1)


def test_a_join_is_drawn_only_between_one_players_positions(mount):
    """No join between two players: in 2022 every pass draws its own line,
    so there is nothing to join."""
    for slot in SEGMENTS["matches"]["3869685"]["slots"]:
        page = mount("3869685", slot)
        drawn = page.evaluate(DRAWN, starts("3869685", slot)[-1])
        assert [line for line in drawn["lines"] if line["kind"] == "join"] == [], slot


def test_the_current_circles_glow(mount):
    page = mount("3750191", "storyteller_neutral")
    ms = starts("3750191", "storyteller_neutral")[4]
    page.evaluate(DRAWN, ms)
    glows = page.evaluate(
        "() => Array.from(document.querySelectorAll('[data-node=\"dot\"]'))"
        ".map((g) => [Number(g.getAttribute('data-step')), !!g.querySelector('[data-glow]')])"
    )
    assert glows and all(glow is (step == 4) for step, glow in glows)

@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_flag_meets_a_line_a_node_or_a_flag(mount, match_id, slot):
    page = mount(match_id, slot)
    times = starts(match_id, slot)
    for ms in times:
        drawn = page.evaluate(DRAWN, ms)
        assert clashes(drawn) == [], ms
    finished = page.evaluate(DRAWN, times[-1])
    assert finished["flags"] and clashes(finished) == []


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
def test_a_flag_is_shown_once_its_flag_from_is_current(mount, match_id, slot):
    slot_doc = SEGMENTS["matches"][match_id]["slots"][slot]
    page = mount(match_id, slot)
    for start in starts(match_id, slot):
        drawn = page.evaluate(DRAWN, start)
        assert {flag["actor"] for flag in drawn["flags"]} == {
            player for player, at in slot_doc["flag_from"].items()
            if at <= drawn["current"]
        }, start


@pytest.mark.parametrize("slot", sorted(SEGMENTS["matches"]["3869685"]["slots"]))
def test_di_marias_flag_appears_at_set_up_di_maria(mount, slot):
    slot_doc = SEGMENTS["matches"]["3869685"]["slots"][slot]
    at = [n for n, s in enumerate(slot_doc["segments"])
          if s["said"] == "set up Di María"]
    assert len(at) == 1
    times = starts("3869685", slot)
    page = mount("3869685", slot)
    before = page.evaluate(DRAWN, times[at[0]] - 1)
    assert DI_MARIA not in {flag["actor"] for flag in before["flags"]}
    drawn = page.evaluate(DRAWN, times[at[0]])
    assert drawn["current"] == at[0]
    flags = {flag["actor"]: flag for flag in drawn["flags"]}
    assert flags[DI_MARIA]["text"] == "Di María"
    assert flags[DI_MARIA]["opacity"] == 1


def test_mid_play_earlier_circles_are_at_60_and_earlier_lines_at_40(mount):
    slot_doc = SEGMENTS["matches"]["3750191"]["slots"]["storyteller_neutral"]
    butcher = [n for n, s in enumerate(slot_doc["segments"]) if s["said"] == "Butcher"]
    assert butcher == [4]
    page = mount("3750191", "storyteller_neutral")
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[4])
    assert drawn["current"] == 4
    steps = slot_doc["draw_from"]
    assert {steps[i] for i in drawn["marks"]} >= {0, 4}
    for node in drawn["nodes"]:
        assert node["opacity"] == (1 if steps[node["id"]] == 4 else 0.6), node["id"]
    for line in drawn["lines"]:
        assert line["opacity"] == (1 if steps[line["id"]] == 4 else 0.4), line["id"]
    assert any(steps[line["id"]] < 4 for line in drawn["lines"])
    flags = {flag["actor"]: flag["opacity"] for flag in drawn["flags"]}
    assert flags["Terry Butcher"] == 1
    assert flags["José Luis Cuciuffo"] == 0.6


def test_the_grass_covers_the_viewport_at_one_scale(mount):
    page = mount("3750191", "storyteller_neutral")
    page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    seen = page.evaluate("""() => {
      const svg = document.getElementById('surface');
      const grass = svg.querySelector('[data-grass]').getBoundingClientRect();
      const m = svg.getScreenCTM();
      const pitch = svg.querySelector('[data-layer="surface"] g:not([data-grass]) rect')
        .getBoundingClientRect();
      return {grass: [grass.left, grass.top, grass.right, grass.bottom],
              scale: [m.a, m.d, m.b, m.c],
              pitch: [pitch.left, pitch.top, pitch.right, pitch.bottom],
              inner: [innerWidth, innerHeight]};
    }""")
    assert seen["inner"] == [844, 390]
    left, top, right, bottom = seen["grass"]
    # Half a pixel for the float error of a scaled box; a margin is far more.
    assert left <= 0.5 and top <= 0.5 and right >= 843.5 and bottom >= 389.5
    a, d, b, c = seen["scale"]
    assert a == pytest.approx(d) and b == 0 and c == 0
    p_left, p_top, p_right, p_bottom = seen["pitch"]
    assert (p_right - p_left) / (p_bottom - p_top) == pytest.approx(120 / 80, rel=1e-2)
    assert (p_left + p_right) / 2 == pytest.approx(422, abs=1)
    assert p_top > 0 and p_bottom < 390


def test_a_pulse_marks_a_segment_starting(mount):
    page = mount("3750191", "storyteller_neutral")
    assert page.evaluate(PLAYED, starts("3750191", "storyteller_neutral")[0])["pulses"] == 1


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_pulse_under_reduced_motion(mount, match_id, slot):
    page = mount(match_id, slot, reduced=True)
    for start in starts(match_id, slot):
        assert page.evaluate(PLAYED, start)["pulses"] == 0


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_verified_label_in_the_view(mount, match_id, slot):
    page = mount(match_id, slot)
    page.evaluate(DRAWN, starts(match_id, slot)[-1])
    shown = page.evaluate(
        "() => document.body.innerText + ' ' + "
        "document.getElementById('surface').textContent"
    )
    assert LABEL.lower() not in shown.lower()


# --- lines that draw themselves ----------------------------------------------

#: Every drawn line's rendered length, by mark id and kind, read off its own
#: stroke, with its arrowhead's visibility and its `data-grown`.
LENGTHS = """() => Object.fromEntries(Array.from(
  document.querySelectorAll('[data-layer="paths"] [data-line]')).map((g) => {
    const line = g.querySelector('line:not([data-under]):not([data-glow])');
    const n = (k) => Number(line.getAttribute(k));
    const head = g.querySelector('[data-head]');
    return [g.getAttribute('data-mark') + ' ' + g.getAttribute('data-line'),
            {length: Math.hypot(n('x2') - n('x1'), n('y2') - n('y1')),
             step: Number(g.getAttribute('data-step')),
             grown: Number(g.getAttribute('data-grown')),
             head: head ? head.getAttribute('visibility') : null}];
  }))"""

GROW_MS = 700


def line_parts(marks, step):
    """A segment's lines in the order they draw: its marks in record order,
    each mark's join before its own line."""
    parts = []
    for mark in marks:
        if mark["step"] != step:
            continue
        if mark["join"]:
            parts.append(mark["id"] + " join")
        if mark["line"]:
            parts.append(mark["id"] + (" actor" if mark["line"]["dashed"] else " object"))
    return parts


def line_timing(match_id, slot, marks):
    """When each line starts to draw and for how long, worked out here from
    the rule rather than read off the renderer."""
    times = starts(match_id, slot)
    order = {one: n for n, one in enumerate(
        sorted(SEGMENTS["matches"][match_id]["records"],
               key=lambda i: SEGMENTS["matches"][match_id]["records"][i]["index"]))}
    marks = sorted(marks, key=lambda m: order[m["id"]])
    timing = {}
    for step, start in enumerate(times):
        parts = line_parts(marks, step)
        if not parts:
            continue
        gap = times[step + 1] - start if step + 1 < len(times) else float("inf")
        each = min(GROW_MS, gap / len(parts))
        for k, key in enumerate(parts):
            timing[key] = (step, start + k * each, each)
    return timing


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_each_line_draws_itself_in_record_order_before_the_next_segment(
    mount, match_id, slot,
):
    """Mid-way through a line's draw its length is between zero and full and
    its arrowhead is not shown; the segment's lines before it are full and
    the ones after it not started; all of them are full by the time the
    next segment starts."""
    page = mount(match_id, slot)
    marks = page.evaluate("() => window.__view.marks")
    timing = line_timing(match_id, slot, marks)
    times = starts(match_id, slot)
    checked = 0
    for step in sorted({s for s, _, _ in timing.values()}):
        # A line's full length is read at the same time: a circle drawn
        # later at its end would stop it shorter.
        page.evaluate("(ms) => window.__view.picture(ms, {still: true})", times[step])
        full = page.evaluate(LENGTHS)
        assert all(one["grown"] == 1 for one in full.values())
        parts = [key for key, (s, _, _) in sorted(timing.items(), key=lambda kv: kv[1][1])
                 if s == step]
        assert sum(timing[key][2] for key in parts) <= (
            times[step + 1] - times[step] if step + 1 < len(times) else float("inf"))
        for k, key in enumerate(parts):
            if key not in full:
                continue   # a join too short to show outside its circles
            _, begin, each = timing[key]
            # Seek to just before the segment, then play into it.
            page.evaluate("(ms) => window.__view.picture(ms, {still: true})", times[step] - 1)
            page.evaluate("(ms) => window.__view.picture(ms)", times[step])
            page.evaluate("(ms) => window.__view.grow(ms)", begin + each / 2)
            now = page.evaluate(LENGTHS)
            assert 0 < now[key]["length"] < full[key]["length"], key
            assert now[key]["length"] == pytest.approx(full[key]["length"] / 2, rel=1e-6), key
            assert now[key]["head"] in (None, "hidden"), key
            for before in parts[:k]:
                if before in now:
                    assert now[before]["length"] == pytest.approx(full[before]["length"]), before
            for after in parts[k + 1:]:
                if after in now:
                    assert now[after]["length"] == 0, after
            checked += 1
        if step + 1 < len(times):
            page.evaluate("(ms) => window.__view.grow(ms)", times[step + 1])
            now = page.evaluate(LENGTHS)
            for key in parts:
                if key in now:
                    assert now[key]["grown"] == 1 and now[key]["head"] in (None, "visible"), key
    assert checked
    assert page.errors == []


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_after_a_scrub_every_spoken_line_is_full_at_once(mount, match_id, slot):
    page = mount(match_id, slot)
    times = starts(match_id, slot)
    for ms in (times[len(times) // 2], times[-1]):
        page.evaluate("(ms) => window.__view.picture(ms, {still: true})", ms)
        full = page.evaluate(LENGTHS)
        # Back to the start, playing into the first segments, then a scrub.
        page.evaluate("(ms) => window.__view.picture(ms, {still: true})", times[0] - 1)
        page.evaluate("(ms) => window.__view.picture(ms)", times[1])
        page.evaluate("(ms) => window.__view.picture(ms, {still: true})", ms)
        now = page.evaluate(LENGTHS)
        assert now
        for key, one in now.items():
            assert one["grown"] == 1, key
            assert one["length"] == pytest.approx(full[key]["length"]), key
            assert one["head"] in (None, "visible"), key


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_under_reduced_motion_every_line_is_full_as_its_segment_starts(
    mount, match_id, slot,
):
    page = mount(match_id, slot, reduced=True)
    for ms in starts(match_id, slot):
        page.evaluate("(ms) => window.__view.picture(ms)", ms)
        now = page.evaluate(LENGTHS)
        assert all(one["grown"] == 1 for one in now.values()), ms


#: The mark drawn on top at a surface point, by its record id.
ON_TOP = """([x, y]) => {
  const svg = document.getElementById('surface');
  const p = svg.createSVGPoint(); p.x = x; p.y = y;
  const s = p.matrixTransform(svg.getScreenCTM());
  const node = document.elementsFromPoint(s.x, s.y)
    .map((el) => el.closest('[data-node="dot"]')).find(Boolean);
  return node ? {mark: node.getAttribute('data-mark'),
                 actor: node.getAttribute('data-actor')} : null;
}"""


def test_at_the_1986_butcher_duel_the_x_is_above_maradonas_circle(mount):
    """Butcher's Dribbled Past and Maradona's next Dribble are at one spot,
    both drawn at "Butcher". In record order Maradona's circle would cover
    the X; a circle with an X is drawn above every plain circle."""
    records = SEGMENTS["matches"]["3750191"]["records"]
    by_index = {r["index"]: i for i, r in records.items()}
    butcher, maradona = by_index[1961], by_index[1962]
    assert (records[maradona]["type"], records[maradona]["player"]) == (
        "Dribble", "Diego Armando Maradona")
    slot_doc = SEGMENTS["matches"]["3750191"]["slots"]["storyteller_neutral"]
    assert slot_doc["draw_from"][butcher] == slot_doc["draw_from"][maradona] == 4
    page = mount("3750191", "storyteller_neutral")
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[4])
    assert drawn["current"] == 4
    dots = {n["id"]: n for n in drawn["nodes"] if n["kind"] == "dot"}
    x, b = dots[butcher], dots[maradona]
    assert x["crossed"] == "true" and b["crossed"] == "false"
    assert ((x["cx"] - b["cx"]) ** 2 + (x["cy"] - b["cy"]) ** 2) ** 0.5 < x["r"]
    assert page.evaluate(ON_TOP, [x["cx"], x["cy"]]) == {
        "mark": butcher, "actor": "Terry Butcher"}
    order = page.evaluate(
        "() => Array.from(document.querySelectorAll('[data-node=\"dot\"]'))"
        ".map((g) => g.getAttribute('data-crossed'))"
    )
    assert order == sorted(order, key=lambda crossed: crossed == "true")


# --- the line style ----------------------------------------------------------

#: The line style the renderer is held to, in screen pixels: a share of the
#: surface's short side with a floor, the arrowhead a multiple of the width,
#: and a dash and a gap multiples of it.
LINE_SHARE = 0.012
LINE_MIN = 4
HEAD_TIMES = 3
DASH_TIMES = (2.2, 2.6)

#: Every line on the surface in screen pixels: its step, kind and opacity;
#: each stroke's width, cap and dashes; the glow, if any; and its head's
#: length and width, read off the polygon's points.
LINE_STYLE = """() => {
  const svg = document.querySelector('svg');
  const k = svg.getScreenCTM().a;
  const stroke = (l) => l && {
    width: Number(l.getAttribute('stroke-width')) * k,
    cap: l.getAttribute('stroke-linecap'),
    stroke: getComputedStyle(l).stroke,
    dash: (l.getAttribute('stroke-dasharray') || '').split(' ').filter(Boolean)
      .map((d) => Number(d) * k)};
  const box = svg.getBoundingClientRect();
  return {short: Math.min(box.width, box.height),
    lines: Array.from(document.querySelectorAll('[data-line]')).map((g) => {
      const head = g.querySelector('[data-head]');
      let shape = null;
      if (head) {
        const p = head.getAttribute('points').split(' ').map((q) => q.split(',').map(Number));
        const mid = [(p[1][0] + p[2][0]) / 2, (p[1][1] + p[2][1]) / 2];
        shape = {length: Math.hypot(p[0][0] - mid[0], p[0][1] - mid[1]) * k,
                 width: Math.hypot(p[1][0] - p[2][0], p[1][1] - p[2][1]) * k,
                 fill: getComputedStyle(head).fill};
      }
      const body = g.querySelector('line:not([data-under]):not([data-glow])');
      const tip = (g.getAttribute('data-tip') || '').split(' ').map(Number);
      const from = [Number(body.getAttribute('x1')), Number(body.getAttribute('y1'))];
      return {step: Number(g.getAttribute('data-step')), kind: g.getAttribute('data-line'),
              opacity: Number(g.getAttribute('opacity')),
              span: Math.hypot(tip[0] - from[0], tip[1] - from[1]) * k,
              over: stroke(body),
              under: stroke(g.querySelector('line[data-under]')),
              glow: stroke(g.querySelector('line[data-glow]')),
              head: shape};
    })};
}"""


def expected_width(short):
    return max(LINE_MIN, LINE_SHARE * short)


def check_line_style(seen, current):
    width = expected_width(seen["short"])
    assert seen["lines"]
    for line in seen["lines"]:
        over, under = line["over"], line["under"]
        assert over["width"] == pytest.approx(width, abs=0.01), line
        # The dark outline is kept: one pixel each side of the line.
        assert under["width"] == pytest.approx(width + 2, abs=0.01), line
        assert over["cap"] == "round" and under["cap"] == "round", line
        if line["kind"] in ("actor", "join"):
            assert over["dash"] == pytest.approx(
                [DASH_TIMES[0] * width, DASH_TIMES[1] * width], abs=0.01), line
        else:
            assert over["dash"] == [], line
        if line["kind"] == "join":
            assert line["head"] is None, line
        elif line["span"] < HEAD_TIMES * width - 0.01:
            # What the clearance left is shorter than the arrowhead, so the
            # line is drawn without one rather than pointing back at itself.
            assert line["head"] is None, line
        else:
            head = line["head"]
            assert head["length"] == pytest.approx(HEAD_TIMES * width, abs=0.01), line
            assert head["width"] == pytest.approx(HEAD_TIMES * width, abs=0.01), line
            assert head["fill"] == over["stroke"], line
        if line["step"] == current:
            assert line["opacity"] == 1 and line["glow"] is not None, line
            assert line["glow"]["width"] > width and line["glow"]["cap"] == "round", line
        else:
            assert line["opacity"] == 0.4 and line["glow"] is None, line


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_the_lines_are_wide_round_and_the_current_ones_glow(mount, match_id, slot):
    """At 844 by 390 a line is 1.2% of the short side wide with round caps
    and its dark outline; an arrowhead is solid, three times the width long
    and wide; a dashed line has the same width and dashes in proportion; the
    current segment's lines glow, and earlier ones are at 40% at the same
    width."""
    page = mount(match_id, slot)
    for ms in starts(match_id, slot):
        drawn = page.evaluate(DRAWN, ms)
        seen = page.evaluate(LINE_STYLE)
        if seen["lines"]:
            check_line_style(seen, drawn["current"])
    assert expected_width(seen["short"]) == pytest.approx(4.68)
    assert page.errors == []


def test_a_line_is_never_under_4_px(mount):
    """On a surface whose short side gives under 4 px, the line is 4 px."""
    page = mount("3750191", "buddy_scored")
    page.set_viewport_size({"width": 300, "height": 240})
    page.wait_for_function("() => document.querySelector('svg').clientHeight === 240")
    drawn = page.evaluate(DRAWN, starts("3750191", "buddy_scored")[-1])
    seen = page.evaluate(LINE_STYLE)
    assert seen["short"] == 240 and LINE_SHARE * 240 < LINE_MIN
    check_line_style(seen, drawn["current"])
    assert page.errors == []


# --- amber is the play -------------------------------------------------------


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_every_drawn_line_is_amber(mount, match_id, slot):
    """Every line, arrowhead and glow is amber, whoever is listening, and so
    are the burst and the goal frame once the Shot is drawn."""
    page = mount(match_id, slot)
    amber, chalk = page.evaluate(DRAWN_TONES)
    seen = None
    for ms in starts(match_id, slot):
        drawn = page.evaluate(DRAWN, ms)
        seen = page.evaluate(LINE_STYLE)
        for line in seen["lines"]:
            assert line["over"]["stroke"] == amber, (ms, line)
            if line["head"]:
                assert line["head"]["fill"] == amber, (ms, line)
            if line["glow"]:
                assert line["glow"]["stroke"] == amber, (ms, line)
        bursts = [node["fill"] for node in drawn["nodes"] if node["kind"] == "burst"]
        assert set(bursts) <= {amber}, ms
    assert seen["lines"]
    assert [node["fill"] for node in drawn["nodes"] if node["kind"] == "burst"] == [amber]
    frames = page.evaluate(FRAMES)
    assert (frames["right"]["stroke"], frames["right"]["lit"]) == (amber, True)
    assert page.errors == []


@pytest.mark.parametrize("listener", ["Argentina", "England", None])
def test_the_circles_carry_the_side_and_the_lines_stay_amber(mount, listener):
    """A circle is plain for the scoring side and crossed for the other, and
    filled amber for the listener's own side and chalk for everyone else; a
    neutral listener gets chalk circles. The lines are amber either way."""
    records = SEGMENTS["matches"]["3750191"]["records"]
    scorer = records[the_goal("3750191")]["team"]
    page = mount("3750191", "storyteller_neutral", listener=listener)
    amber, chalk = page.evaluate(DRAWN_TONES)
    drawn = page.evaluate(DRAWN, starts("3750191", "storyteller_neutral")[-1])
    dots = [node for node in drawn["nodes"] if node["kind"] == "dot"]
    assert dots
    sides = set()
    for dot in dots:
        team = records[dot["id"]]["team"]
        sides.add(team)
        assert dot["crossed"] == ("false" if team == scorer else "true"), dot
        wanted = amber if listener and team == listener else chalk
        assert dot["fill"] == wanted, dot
    assert sides == {"Argentina", "England"}
    lines = page.evaluate(LINE_STYLE)["lines"]
    assert lines and {line["over"]["stroke"] for line in lines} == {amber}


@pytest.mark.parametrize("match_id,slot", EVERY_SLOT)
def test_no_arrowhead_tip_lies_behind_its_lines_start(mount, match_id, slot):
    """What the clearance leaves at both ends is what is drawn: a line
    shorter than its arrowhead is drawn without one, and where the two
    circles touch no line is drawn, so no tip is ever behind its own start.
    The surface is laid out across at 844 by 390, where a mark's point is its
    point on the pitch."""
    page = mount(match_id, slot)
    marks = {mark["id"]: mark for mark in page.evaluate("() => window.__view.marks")}
    checked = 0
    for ms in starts(match_id, slot):
        drawn = page.evaluate(DRAWN, ms)
        for line in drawn["lines"]:
            if line["kind"] == "join":
                continue
            to = marks[line["id"]]["line"]["to"]
            x1, y1 = line["segment"][0], line["segment"][1]
            towards = (to[0] - x1, to[1] - y1)
            along = (line["tip"][0] - x1, line["tip"][1] - y1)
            forward = towards[0] * along[0] + towards[1] * along[1]
            assert forward > 0, (ms, line["id"], line["tip"], to)
            checked += 1
    assert checked
    assert page.errors == []
