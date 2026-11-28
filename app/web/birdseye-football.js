/* The football adapter for the bird's-eye renderer in birdseye.js.
 *
 * It reads `play_segments.json` (each match's records, and each slot's
 * segments, `draw_from`, `names` and `flag_from`) and `segment_timings.json`
 * (when each segment starts in that slot's recording), and turns every
 * record a slot draws into one mark for `Prelude.birdseye`. Every record
 * draws its player's circle at its `location`, and then:
 *
 *   Pass                  an object path to `end_location`, and the
 *                         recipient's circle there when the record names a
 *                         `recipient`, which only a completed pass does
 *   Carry                 an actor path to `end_location`
 *   Dribble, Dribbled Past  a beat ring around the circle
 *   Shot                  an object path into the net, ending in the attempt
 *                         burst at `end_location`
 *   Ball Receipt*, Ball Recovery, Pressure  the circle alone
 *
 * Lines are straight, x and y only. A mark's step is the segment `draw_from`
 * names for its record, and the steps start at the segments' `start_ms`.
 *
 * **The surface.** A grass pitch with mowing stripes and the standard white
 * markings on StatsBomb's 120 by 80, with a goal frame at each end. The grass
 * fills the whole SVG edge to edge; the pitch is scaled to fit, centred, with
 * the same scale on both axes, and is refitted when the window resizes.
 *
 * **One frame.** StatsBomb records each team attacking left to right, so
 * every record of the side that did not score is turned to
 * (120 - x, 80 - y). The scoring side is the team of the one Shot whose
 * outcome is Goal; anything other than exactly one such Shot throws.
 *
 * **Sides.** The scoring side's circles are plain and the other side's carry
 * an X. The listener's side is amber and everything else is chalk white; a
 * neutral listener, `null`, gets no amber. The burst glows in the scoring
 * side's colour, and once the Shot is drawn its goal frame is drawn in that
 * colour too, so both are amber only when the listener is on the scoring
 * side. Nothing in the repo records a team's colours, so none are used.
 *
 * **Names.** One flag per player in the slot's `names`, showing the words the
 * narration used for that player, from the segment `flag_from` gives. A
 * player the narration never names has no flag. No numbers.
 *
 * The moment card's play view (app/web/play-view.js) is the one screen that
 * mounts it.
 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var WIDTH = 120;
  var HEIGHT = 80;
  var MARGIN_X = 4;
  var MARGIN_Y = 3;
  var STRIPE = 10;
  var STRIPES = ["#1e5b29", "#1a5124"];
  var LINES = "#eef1ea";
  var CHALK = "#ece8dc";
  var AMBER = "#f2b33d";

  var KIND = {
    "Pass": "object",
    "Carry": "actor",
    "Dribble": "ring",
    "Dribbled Past": "ring",
    "Shot": "object",
    "Ball Receipt*": "circle",
    "Ball Recovery": "circle",
    "Pressure": "circle",
  };

  // `version`, when given, is asked for as `?v=`, the way the screens ask for
  // their other files, so a deploy is never answered from an older copy.
  function load(base, version) {
    var root = base || "";
    var suffix = version ? "?v=" + encodeURIComponent(version) : "";
    function get(name) {
      return fetch(root + name + suffix).then(function (response) {
        if (!response.ok) throw new Error(name + " answered " + response.status);
        return response.json();
      });
    }
    return Promise.all([get("play_segments.json"), get("segment_timings.json")])
      .then(function (both) { return { segments: both[0], timings: both[1] }; });
  }

  function theGoal(records) {
    var found = Object.keys(records).filter(function (id) {
      return records[id].type === "Shot" && records[id].outcome === "Goal";
    });
    if (found.length !== 1) {
      throw new Error("expected one Shot with outcome Goal, found " + found.length);
    }
    return found[0];
  }

  function scoringTeam(records) {
    return records[theGoal(records)].team;
  }

  // The one frame: the scoring side as recorded, the other side turned.
  function frame(point, turned) {
    if (!point) return null;
    return turned ? [WIDTH - point[0], HEIGHT - point[1]] : [point[0], point[1]];
  }

  function toneFor(team, listenerTeam) {
    return listenerTeam && team === listenerTeam ? AMBER : CHALK;
  }

  function plan(data, matchId, slot, listenerTeam) {
    var match = data.segments.matches[String(matchId)];
    if (!match || !match.slots[slot]) {
      throw new Error("no segments for " + matchId + " " + slot);
    }
    var cut = match.slots[slot];
    var timed = data.timings.matches[String(matchId)][slot].segments;
    if (timed.length !== cut.segments.length) {
      throw new Error(slot + ": " + timed.length + " timings for " +
                      cut.segments.length + " segments");
    }
    cut.segments.forEach(function (segment, n) {
      if (timed[n].said !== segment.said) {
        throw new Error(slot + " segment " + n + " is timed as " + timed[n].said);
      }
    });
    var goal = theGoal(match.records);
    var scorer = match.records[goal].team;
    var ids = Object.keys(cut.draw_from).sort(function (a, b) {
      return match.records[a].index - match.records[b].index;
    });
    var teamOf = {};
    var marks = ids.map(function (id) {
      var record = match.records[id];
      var kind = KIND[record.type];
      if (!kind) throw new Error("no mark for a " + record.type + " record");
      var turned = record.team !== scorer;
      var tone = toneFor(record.team, listenerTeam);
      var line = null;
      var end = null;
      if (kind === "object" || kind === "actor") {
        var to = frame(record.end_location, turned);
        if (!to) throw new Error(record.type + " " + record.index + " has no end_location");
        line = {
          to: [to[0], to[1]],
          dashed: kind === "actor",
          burst: record.type === "Shot",
        };
      }
      if (record.type === "Pass" && record.recipient) {
        end = { actor: record.recipient, tone: tone, crossed: turned };
        teamOf[record.recipient] = record.team;
      }
      if (record.player) teamOf[record.player] = record.team;
      return {
        id: id,
        step: cut.draw_from[id],
        at: frame(record.location, turned),
        tone: tone,
        crossed: turned,
        actor: record.player,
        ring: kind === "ring",
        line: line,
        end: end,
      };
    });
    var flags = Object.keys(cut.names).map(function (player) {
      if (!(player in cut.flag_from)) throw new Error(player + " has no flag_from");
      return {
        actor: player,
        text: cut.names[player],
        tone: toneFor(teamOf[player], listenerTeam),
        fromStep: cut.flag_from[player],
      };
    });
    return {
      steps: timed.map(function (one) { return one.start_ms; }),
      marks: marks,
      flags: flags,
      goal: goal,
      goalTone: toneFor(scorer, listenerTeam),
    };
  }

  function add(parent, name, attrs) {
    var node = document.createElementNS(NS, name);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        node.setAttribute(key, String(attrs[key]));
      }
    }
    parent.appendChild(node);
    return node;
  }

  // The view box that shows the whole pitch, centred, at the SVG's own
  // aspect, so the grass reaches every edge and the scale is equal. The
  // aspect is the layout size's, which a CSS rotation leaves alone, rather
  // than the bounding box's, which it swaps.
  //
  // `below` is a band of screen pixels along the bottom that a control
  // covers. The pitch is fitted into the part above it and centred there; the
  // grass still runs under the band to the edge.
  function fit(svg, below) {
    var width = svg.clientWidth, height = svg.clientHeight;
    if (!width || !height) {
      var rect = svg.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
    }
    var needW = WIDTH + 2 * MARGIN_X;
    var needH = HEIGHT + 2 * MARGIN_Y;
    var band = width && height ? Math.max(0, Math.min(below || 0, height / 2)) : 0;
    var room = height - band;
    if (!width || !room) {
      return { x: WIDTH / 2 - needW / 2, y: HEIGHT / 2 - needH / 2, w: needW, h: needH };
    }
    var unit = Math.max(needW / width, needH / room);
    var w = width * unit;
    return {
      x: WIDTH / 2 - w / 2, y: HEIGHT / 2 - room * unit / 2,
      w: w, h: height * unit,
    };
  }

  // The pitch, on StatsBomb's 120 by 80, and a goal frame at each end.
  function surface(svg, below) {
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    var ground = add(svg, "g", { "data-layer": "surface" });
    var grass = add(ground, "g", { "data-grass": "" });
    var ink = { fill: "none", stroke: LINES, "stroke-width": 0.35 };
    var lines = add(ground, "g", ink);
    add(lines, "rect", { x: 0, y: 0, width: WIDTH, height: HEIGHT });
    add(lines, "line", { x1: 60, y1: 0, x2: 60, y2: HEIGHT });
    add(lines, "circle", { cx: 60, cy: 40, r: 10 });
    add(lines, "rect", { x: 0, y: 18, width: 18, height: 44 });
    add(lines, "rect", { x: 102, y: 18, width: 18, height: 44 });
    add(lines, "rect", { x: 0, y: 30, width: 6, height: 20 });
    add(lines, "rect", { x: 114, y: 30, width: 6, height: 20 });
    add(lines, "path", { d: "M18,32 A10,10 0 0 1 18,48" });
    add(lines, "path", { d: "M102,32 A10,10 0 0 0 102,48" });
    add(lines, "path", { d: "M1,0 A1,1 0 0 1 0,1" });
    add(lines, "path", { d: "M119,0 A1,1 0 0 0 120,1" });
    add(lines, "path", { d: "M0,79 A1,1 0 0 1 1,80" });
    add(lines, "path", { d: "M120,79 A1,1 0 0 0 119,80" });
    [[60, 40], [12, 40], [108, 40]].forEach(function (spot) {
      add(ground, "circle", { cx: spot[0], cy: spot[1], r: 0.45, fill: LINES });
    });
    var frames = {};
    [["left", -2.4], ["right", WIDTH]].forEach(function (end) {
      frames[end[0]] = add(ground, "rect", {
        x: end[1], y: 36, width: 2.4, height: 8, fill: "#ffffff",
        "fill-opacity": 0.12, stroke: LINES, "stroke-width": 0.35,
        "data-goal-frame": end[0],
      });
    });

    function lay() {
      var box = fit(svg, below());
      svg.setAttribute("viewBox", [box.x, box.y, box.w, box.h].join(" "));
      while (grass.firstChild) grass.removeChild(grass.firstChild);
      var first = Math.floor(box.x / STRIPE);
      var last = Math.ceil((box.x + box.w) / STRIPE);
      for (var n = first; n < last; n += 1) {
        add(grass, "rect", {
          x: n * STRIPE, y: box.y, width: STRIPE, height: box.h,
          fill: STRIPES[((n % 2) + 2) % 2],
        });
      }
    }

    lay();
    return { frames: frames, lay: lay };
  }

  // `options`, optional: `below()` answers the band of screen pixels along
  // the bottom that a control covers, and `keepOut()` the boxes, in screen
  // pixels from the surface's top left, that a flag must not be placed on.
  // Both are asked again each time the pitch is laid or a picture drawn.
  function mount(svg, data, matchId, slot, listenerTeam, options) {
    var made = plan(data, matchId, slot, listenerTeam || null);
    var below = (options && options.below) || function () { return 0; };
    var keepOut = (options && options.keepOut) || function () { return []; };
    made.keepOut = function () {
      var boxes = keepOut().slice();
      var band = below();
      if (band > 0) boxes.push({ x: -1e6, y: svg.clientHeight - band, w: 2e6, h: 1e6 });
      return boxes;
    };
    var ground = surface(svg, below);
    var frames = ground.frames;
    var view = window.Prelude.birdseye(svg, made);
    var goalMark = made.marks.filter(function (mark) { return mark.id === made.goal; })[0];
    var target = goalMark && goalMark.line.to[0] < WIDTH / 2 ? frames.left : frames.right;
    var lastMs = null;

    // `options` is the renderer's: {still: true} for a picture shown at once.
    function picture(ms, options) {
      lastMs = ms;
      var answer = view.picture(ms, options);
      var scored = answer.drawn.indexOf(made.goal) >= 0;
      ["left", "right"].forEach(function (end) {
        var lit = scored && frames[end] === target;
        frames[end].setAttribute("stroke", lit ? made.goalTone : LINES);
        frames[end].setAttribute("stroke-width", lit ? "0.8" : "0.35");
        if (lit) frames[end].setAttribute("data-highlighted", "");
        else frames[end].removeAttribute("data-highlighted");
      });
      return answer;
    }

    // The pitch laid again for the surface's size now, and the last picture
    // drawn again on it, still: a resize is not a step starting.
    function refit() {
      ground.lay();
      if (lastMs !== null) picture(lastMs, { still: true });
    }

    window.addEventListener("resize", refit);

    return {
      picture: picture, refit: refit, calm: view.calm,
      marks: view.marks, flags: view.flags, steps: view.steps,
    };
  }

  window.Prelude = window.Prelude || {};
  window.Prelude.birdseyeFootball = {
    load: load,
    plan: plan,
    mount: mount,
    frame: frame,
    scoringTeam: scoringTeam,
    AMBER: AMBER,
    CHALK: CHALK,
  };
})();
