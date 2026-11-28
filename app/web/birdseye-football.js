/* The football adapter for the bird's-eye renderer in birdseye.js.
 *
 * It reads `play_segments.json` (each match's records, and each slot's
 * segments, `draw_from`, `names` and `flag_from`) and `segment_timings.json`
 * (when each segment starts in that slot's recording), and turns every
 * record a slot draws into one mark for `Prelude.birdseye`:
 *
 *   Pass                                       object path
 *   Carry                                      actor path
 *   Dribble, Dribbled Past                     beat ring
 *   Shot                                       object path ending in an
 *                                              attempt burst
 *   Ball Receipt*, Ball Recovery, Pressure     actor dot
 *
 * A path runs straight from `location` to `end_location`, x and y only. A
 * mark's step is the segment `draw_from` names for its record, and the steps
 * start at the segments' `start_ms`.
 *
 * **The surface.** A grass pitch with mowing stripes and the standard white
 * markings, laid out on StatsBomb's 120 by 80, with a goal frame at each end.
 *
 * **One frame.** StatsBomb records each team attacking left to right, so
 * every record of the side that did not score is turned to
 * (120 - x, 80 - y). The scoring side is the team of the one Shot whose
 * outcome is Goal; anything other than exactly one such Shot throws.
 *
 * **Sides.** The scoring side's actors are plain and the other side's carry
 * an X. The listener's side is amber and everything else is chalk white; a
 * neutral listener, `null`, gets no amber. Once the Shot is drawn, the goal
 * frame it ends at is drawn in the scoring side's colour, so it is amber only
 * when the listener is on the scoring side. Nothing in the repo records a
 * team's colours, so none are used.
 *
 * **Names.** One flag per player in the slot's `names`, showing the words the
 * narration used for that player, from the segment `flag_from` gives. A player the
 * narration never names has no flag. No numbers.
 *
 * Not wired into any screen yet.
 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var WIDTH = 120;
  var HEIGHT = 80;
  var MARGIN = 4;
  var GRASS = "#2f6f35";
  var STRIPES = ["#3a8740", "#347c3a"];
  var LINES = "#f1f3ec";
  var CHALK = "#ece8dc";
  var AMBER = "#f2b33d";

  var KIND = {
    "Pass": "object",
    "Carry": "actor",
    "Dribble": "ring",
    "Dribbled Past": "ring",
    "Shot": "object",
    "Ball Receipt*": "dot",
    "Ball Recovery": "dot",
    "Pressure": "dot",
  };

  function load(base) {
    var root = base || "";
    function get(name) {
      return fetch(root + name).then(function (response) {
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
      var at = frame(record.location, turned);
      var to = frame(record.end_location, turned);
      if (kind === "object" || kind === "actor") {
        if (!to) throw new Error(record.type + " " + record.index + " has no end_location");
        to = [to[0], to[1]];
      } else {
        to = null;
      }
      if (record.player) teamOf[record.player] = record.team;
      return {
        id: id,
        kind: kind,
        at: at,
        to: to,
        crossed: turned,
        endBurst: record.type === "Shot",
        tone: toneFor(record.team, listenerTeam),
        step: cut.draw_from[id],
        actor: record.player,
        actorAt: kind === "actor" ? to : at,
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

  // The pitch, on StatsBomb's 120 by 80, and a goal frame at each end.
  function surface(svg) {
    svg.setAttribute("viewBox", [-MARGIN, -MARGIN, WIDTH + 2 * MARGIN,
                                 HEIGHT + 2 * MARGIN].join(" "));
    var ground = add(svg, "g", { "data-layer": "surface" });
    add(ground, "rect", {
      x: -MARGIN, y: -MARGIN, width: WIDTH + 2 * MARGIN,
      height: HEIGHT + 2 * MARGIN, fill: GRASS,
    });
    for (var n = 0; n < 12; n += 1) {
      add(ground, "rect", {
        x: n * 10, y: 0, width: 10, height: HEIGHT, fill: STRIPES[n % 2],
      });
    }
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
    var frames = {
      left: add(ground, "rect", {
        x: -2.4, y: 36, width: 2.4, height: 8, fill: "#ffffff",
        "fill-opacity": 0.12, stroke: LINES, "stroke-width": 0.35,
        "data-goal-frame": "left",
      }),
      right: add(ground, "rect", {
        x: WIDTH, y: 36, width: 2.4, height: 8, fill: "#ffffff",
        "fill-opacity": 0.12, stroke: LINES, "stroke-width": 0.35,
        "data-goal-frame": "right",
      }),
    };
    return frames;
  }

  function mount(svg, data, matchId, slot, listenerTeam) {
    var made = plan(data, matchId, slot, listenerTeam || null);
    var frames = surface(svg);
    var view = window.Prelude.birdseye(svg, made);
    var goalMark = made.marks.filter(function (mark) { return mark.id === made.goal; })[0];
    var target = goalMark && goalMark.to[0] < WIDTH / 2 ? frames.left : frames.right;

    function picture(ms) {
      var answer = view.picture(ms);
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

    return {
      picture: picture, marks: view.marks, flags: view.flags, steps: view.steps,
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
