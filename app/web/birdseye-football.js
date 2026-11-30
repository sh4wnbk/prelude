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
 * **The join.** The player on the ball is the actor of a Pass, Carry,
 * Dribble, Shot, Ball Receipt* or Ball Recovery, and after a completed pass
 * its recipient. Where two drawn records in a row put the same player on the
 * ball more than 1 unit apart and nothing drawn joins them, the second
 * carries a `join` from the first position, which the renderer draws as a
 * dashed line when the second is drawn. Pressure and Dribbled Past are a
 * defender's records and are not on the ball.
 *
 * **The surface.** A grass pitch with mowing stripes and the standard white
 * markings on StatsBomb's 120 by 80, with a goal frame at each end. The pitch
 * keeps its true shape, one scale on both axes, and is drawn as large as its
 * box allows with a verge of grass beyond the lines, 3.5 units behind each
 * goal line and 2 beyond each touchline; the grass fills the rest of the box
 * edge to edge. `below`, the pixels a control covers along the bottom, is
 * kept out of the fit, so the pitch and its verge sit above the play view's
 * bar while the grass still runs under it. The box is watched with a
 * ResizeObserver: wider than tall, the pitch runs left to right; taller than
 * wide, it runs top to bottom, the scoring side attacking upwards. That is the axes swapped in `place`, not a
 * rotation, so the text stays upright.
 *
 * **Zoom.** `zoomTo(k, unit, pixel)` shows the pitch k times larger with the
 * surface point `unit` under the screen point `pixel`, kept inside the
 * fitted view; `resetZoom()` goes back to the fit. The marks keep their
 * screen size.
 *
 * **One frame.** StatsBomb records each team attacking left to right, so
 * every record of the side that did not score is turned to
 * (120 - x, 80 - y). The scoring side is the team of the one Shot whose
 * outcome is Goal; anything other than exactly one such Shot throws.
 *
 * **Sides and colour.** Amber is the play: every line, every arrowhead, the
 * burst and, once the Shot is drawn, its goal frame are amber for every
 * listener. The circles carry the side instead: the scoring side's are
 * plain and the other side's carry an X, and a circle is filled amber for
 * the listener's own side and chalk white for everyone else, so a neutral
 * listener, `null`, gets chalk circles. A flag keeps its side-tinted
 * border. Nothing in the repo records a team's colours, so none are used.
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
  //: The verge: grass beyond the goal lines and beyond the touchlines.
  var VERGE_END = 3.5;
  var VERGE_SIDE = 2;
  var STRIPE = 10;
  var STRIPES = ["#1e5b29", "#1a5124"];
  var LINES = "#eef1ea";
  var CHALK = "#ece8dc";
  var AMBER = "#f2b33d";
  //: A join is drawn only between positions further apart than this.
  var JOIN_MIN = 1;
  var MAX_ZOOM = 4;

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

  var ON_BALL = {
    "Pass": true, "Carry": true, "Dribble": true, "Shot": true,
    "Ball Receipt*": true, "Ball Recovery": true,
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

  function apart(a, b) {
    var dx = a[0] - b[0], dy = a[1] - b[1];
    return Math.sqrt(dx * dx + dy * dy);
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
    // Who was last on the ball, and where.
    var ball = null;
    var marks = ids.map(function (id) {
      var record = match.records[id];
      var kind = KIND[record.type];
      if (!kind) throw new Error("no mark for a " + record.type + " record");
      var turned = record.team !== scorer;
      var tone = toneFor(record.team, listenerTeam);
      var at = frame(record.location, turned);
      var line = null;
      var end = null;
      var join = null;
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
      if (ON_BALL[record.type]) {
        if (ball && ball.actor === record.player && apart(ball.at, at) > JOIN_MIN) {
          join = [ball.at[0], ball.at[1]];
        }
        if (end) ball = { actor: end.actor, at: line.to };
        else if (line && line.dashed) ball = { actor: record.player, at: line.to };
        else if (line) ball = null;
        else ball = { actor: record.player, at: at };
      }
      return {
        id: id,
        step: cut.draw_from[id],
        at: at,
        tone: tone,
        crossed: turned,
        actor: record.player,
        ring: kind === "ring",
        line: line,
        end: end,
        join: join,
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
      // Amber is the play: every line, arrowhead and burst, and the scoring
      // side's goal frame once the Shot is drawn, whoever is listening.
      lineTone: AMBER,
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

  function sizeOf(svg) {
    var width = svg.clientWidth, height = svg.clientHeight;
    if (!width || !height) {
      var rect = svg.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
    }
    return { w: width, h: height };
  }

  // The surface, which lays the pitch out for its box and keeps a zoom.
  // `below` answers the pixels a control covers along the bottom of the box,
  // which the fit keeps clear.
  function surface(svg, below) {
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    var ground = add(svg, "g", { "data-layer": "surface" });
    var grass = add(ground, "g", { "data-grass": "" });
    var lines = add(ground, "g", {
      fill: "none", stroke: LINES, "stroke-width": 0.35, "data-markings": "",
    });
    var spots = add(ground, "g", { fill: LINES });
    var frames = {};
    var down = false;
    var base = null;
    var shown = null;

    // A pitch point on the surface: as recorded when the box is wider than
    // tall, and with the axes swapped when it is taller, so the far goal
    // (x = 120) is at the top.
    function place(point) {
      return down ? [point[1], WIDTH - point[0]] : [point[0], point[1]];
    }

    function clear(node) {
      while (node.firstChild) node.removeChild(node.firstChild);
    }

    function rect(parent, x, y, w, h, attrs) {
      var a = place([x, y]), b = place([x + w, y + h]);
      var out = {
        x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]),
        width: Math.abs(a[0] - b[0]), height: Math.abs(a[1] - b[1]),
      };
      for (var key in attrs || {}) out[key] = attrs[key];
      return add(parent, "rect", out);
    }

    function arc(parent, from, to, sweep) {
      var a = place(from), b = place(to);
      var r = apart(from, to) > 3 ? 10 : 1;
      return add(parent, "path", {
        d: "M" + a[0] + "," + a[1] + " A" + r + "," + r + " 0 0 " + sweep + " " +
           b[0] + "," + b[1],
      });
    }

    function markings() {
      clear(lines);
      clear(spots);
      rect(lines, 0, 0, WIDTH, HEIGHT, { "data-pitch": "" });
      var h1 = place([60, 0]), h2 = place([60, HEIGHT]);
      add(lines, "line", { x1: h1[0], y1: h1[1], x2: h2[0], y2: h2[1] });
      var c = place([60, 40]);
      add(lines, "circle", { cx: c[0], cy: c[1], r: 10 });
      rect(lines, 0, 18, 18, 44);
      rect(lines, 102, 18, 18, 44);
      rect(lines, 0, 30, 6, 20);
      rect(lines, 114, 30, 6, 20);
      arc(lines, [18, 32], [18, 48], 1);
      arc(lines, [102, 32], [102, 48], 0);
      arc(lines, [1, 0], [0, 1], 1);
      arc(lines, [119, 0], [120, 1], 0);
      arc(lines, [0, 79], [1, 80], 1);
      arc(lines, [120, 79], [119, 80], 0);
      [[60, 40], [12, 40], [108, 40]].forEach(function (spot) {
        var p = place(spot);
        add(spots, "circle", { cx: p[0], cy: p[1], r: 0.45 });
      });
      ["left", "right"].forEach(function (end) {
        if (frames[end] && frames[end].parentNode) {
          frames[end].parentNode.removeChild(frames[end]);
        }
        frames[end] = rect(ground, end === "left" ? -2.4 : WIDTH, 36, 2.4, 8, {
          fill: "#ffffff", "fill-opacity": 0.12, stroke: LINES,
          "stroke-width": 0.35, "data-goal-frame": end,
        });
      });
    }

    // The view box that shows the whole pitch and its verge, centred in
    // what the bottom control leaves, at the SVG's own aspect, one scale on
    // both axes. The box still covers the whole SVG, so the grass runs under
    // the control; only the pitch and its verge are held above it.
    function fit(px) {
      var needW = (down ? HEIGHT + 2 * VERGE_SIDE : WIDTH + 2 * VERGE_END);
      var needH = (down ? WIDTH + 2 * VERGE_END : HEIGHT + 2 * VERGE_SIDE);
      var centre = place([WIDTH / 2, HEIGHT / 2]);
      if (!px.w || !px.h) {
        return { x: centre[0] - needW / 2, y: centre[1] - needH / 2, w: needW, h: needH };
      }
      var clear = Math.max(1, px.h - Math.max(0, Math.min(below(), px.h - 1)));
      var unit = Math.max(needW / px.w, needH / clear);
      var w = px.w * unit, h = px.h * unit;
      return { x: centre[0] - w / 2, y: centre[1] - clear * unit / 2, w: w, h: h };
    }

    function stripes(box) {
      clear(grass);
      var along = down ? "y" : "x";
      var start = along === "x" ? box.x : box.y;
      var span = along === "x" ? box.w : box.h;
      var first = Math.floor(start / STRIPE);
      var last = Math.ceil((start + span) / STRIPE);
      for (var n = first; n < last; n += 1) {
        var band = along === "x"
          ? { x: n * STRIPE, y: box.y, width: STRIPE, height: box.h }
          : { x: box.x, y: n * STRIPE, width: box.w, height: STRIPE };
        band.fill = STRIPES[((n % 2) + 2) % 2];
        add(grass, "rect", band);
      }
    }

    function show(box) {
      shown = box;
      svg.setAttribute("viewBox", [box.x, box.y, box.w, box.h].join(" "));
      stripes(box);
    }

    // Lays the pitch out for the box as it is now, at the fit.
    function lay() {
      var px = sizeOf(svg);
      var wasDown = down;
      down = px.h > px.w;
      if (wasDown !== down || !lines.firstChild) markings();
      svg.setAttribute("data-orientation", down ? "down" : "across");
      base = fit(px);
      show(base);
    }

    function unitAt(pixel) {
      var px = sizeOf(svg);
      return [shown.x + pixel[0] * shown.w / px.w, shown.y + pixel[1] * shown.h / px.h];
    }

    function zoomTo(k, unit, pixel) {
      var px = sizeOf(svg);
      var scale = Math.max(1, Math.min(MAX_ZOOM, k));
      var w = base.w / scale, h = base.h / scale;
      var x = unit[0] - pixel[0] * w / px.w;
      var y = unit[1] - pixel[1] * h / px.h;
      x = Math.min(Math.max(x, base.x), base.x + base.w - w);
      y = Math.min(Math.max(y, base.y), base.y + base.h - h);
      show({ x: x, y: y, w: w, h: h });
      return scale;
    }

    function zoom() {
      return base ? base.w / shown.w : 1;
    }

    lay();
    return {
      frames: frames, lay: lay, place: place, unitAt: unitAt, zoomTo: zoomTo,
      reset: function () { show(base); }, zoom: zoom,
      isDown: function () { return down; },
    };
  }

  // `options`, optional: `keepOut()` answers the boxes, in screen pixels
  // from the surface's top left, that a flag must not be placed on; it is
  // asked again each time a picture is drawn.
  function mount(svg, data, matchId, slot, listenerTeam, options) {
    var made = plan(data, matchId, slot, listenerTeam || null);
    var ground = surface(svg, (options && options.below) ||
                              function () { return 0; });
    made.keepOut = (options && options.keepOut) || function () { return []; };
    made.place = ground.place;
    var frames = ground.frames;
    var view = window.Prelude.birdseye(svg, made);
    var goalMark = made.marks.filter(function (mark) { return mark.id === made.goal; })[0];
    var target = goalMark && goalMark.line.to[0] < WIDTH / 2 ? "left" : "right";
    var lastMs = null;
    // The size the pitch was last laid out for. An observer's first report
    // is of the size it was mounted at, which must not undo a zoom made since.
    var mounted = sizeOf(svg);
    var lastSize = mounted.w && mounted.h ? mounted.w + "x" + mounted.h : "";

    // `options` is the renderer's: {still: true} for a picture shown at once,
    // every spoken line in full, and {again: true} for the same one redrawn.
    function picture(ms, options) {
      lastMs = ms;
      var answer = view.picture(ms, options);
      var scored = answer.drawn.indexOf(made.goal) >= 0;
      ["left", "right"].forEach(function (end) {
        var lit = scored && end === target;
        frames[end].setAttribute("stroke", lit ? made.lineTone : LINES);
        frames[end].setAttribute("stroke-width", lit ? "0.8" : "0.35");
        if (lit) frames[end].setAttribute("data-highlighted", "");
        else frames[end].removeAttribute("data-highlighted");
      });
      return answer;
    }

    // Every line still drawing itself, at its length at `ms`.
    function grow(ms) {
      lastMs = ms;
      return view.grow(ms);
    }

    function redraw() {
      if (lastMs !== null) picture(lastMs, { again: true });
    }

    // The pitch laid out again for the box as it is now, at the fit, and the
    // last picture drawn again on it, with no pulse and each line at the
    // length it had: a resize is not a step starting.
    function refit() {
      var px = sizeOf(svg);
      if (!px.w || !px.h) return;
      lastSize = px.w + "x" + px.h;
      ground.lay();
      redraw();
    }

    if (window.ResizeObserver) {
      new ResizeObserver(function () {
        var px = sizeOf(svg);
        if (px.w && px.h && px.w + "x" + px.h !== lastSize) refit();
      }).observe(svg);
    } else {
      window.addEventListener("resize", refit);
    }

    return {
      picture: picture, grow: grow, refit: refit, calm: view.calm, redraw: redraw,
      zoomTo: function (k, unit, pixel) {
        var scale = ground.zoomTo(k, unit, pixel);
        redraw();
        return scale;
      },
      resetZoom: function () { ground.reset(); redraw(); },
      zoom: ground.zoom, unitAt: ground.unitAt, isDown: ground.isDown,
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
