/* The bird's-eye renderer: marks and flags on an SVG surface, drawn up to a time.
 *
 * It knows these primitives and nothing about what they stand for:
 *
 *   actor circle   a filled circle at a mark's `at`, plain or with an
 *                  embedded X (`crossed`); every mark has one, and the
 *                  current step's circles glow
 *   object path    a solid straight line from `at` to `line.to`, with an
 *                  arrowhead
 *   actor path     the same line dashed (`line.dashed`)
 *   join           a dashed line with no arrowhead from `join` to `at`,
 *                  where the same actor was last drawn and nothing joins the
 *                  two
 *   end circle     a second actor circle at `line.to` (`end`)
 *   beat ring      a ring around the actor circle (`ring`)
 *   attempt burst  a larger burst that glows, at `line.to` (`line.burst`);
 *                  its line runs on into it rather than stopping short
 *   flag           a name on a dark pill, on a thin stem, at an actor's
 *                  latest circle
 *   pulse          a ring that grows and fades where a step ends
 *
 * `create(svg, {steps, marks, flags, lineTone, keepOut, place})`. `steps`
 * are the start times of the steps, in milliseconds and in order. A mark is
 * {id, step, at, tone, crossed, actor, ring, line, end, join}, with `line`
 * null or {to, dashed, burst}, `end` null or {actor, tone, crossed} and
 * `join` null or a point. A flag is {actor, text, tone, fromStep}.
 * `lineTone`, optional, is the one colour every line, arrowhead and burst
 * takes, whatever the mark's own tone; without it each takes its mark's own.
 * `keepOut`, optional, is a function answering boxes {x, y, w, h} in screen
 * pixels from the surface's top left, where a control sits over the surface
 * and no flag may go.
 * `place`, optional, turns a mark's point into a point on the surface; it is
 * how the adapter lays the same marks out either way up, and the text stays
 * upright because only points are turned.
 *
 * Sizes are screen pixels, turned into the surface's units each time a
 * picture is drawn. The circles are sized from the surface's short side, and
 * never smaller than 10 px in radius; rings, bursts and pulses follow them.
 * A line is 2% of the short side wide (7.8 px at 390), and never under
 * 6 px, with round caps; its arrowhead is solid, three times its width long
 * and wide; a dashed line has the same width, and its dashes and gaps are
 * multiples of it. Every line, ring and circle has a thin dark outline. A
 * line that ends on a drawn circle or ring stops at its radius plus 4px, so
 * the arrowhead sits outside it. What is left after the clearance at both
 * ends is what is drawn: shorter than the arrowhead, the line is drawn
 * without one, and where the two circles touch no line is drawn at all.
 *
 * **The current step** is the latest step started that has at least one
 * mark: a step with none never becomes current. `picture(ms)` answers
 * {drawn, current}, and `picture(ms, {still: true})` draws it with no
 * pulse and every line of every step started by `ms` at full length, for a
 * picture shown at once rather than a step starting. `picture(ms, {again:
 * true})` draws the same picture again, for a resize or a zoom: no pulse,
 * and each line at the length it has at `ms`. `calm()` takes away a pulse
 * still growing. The current step's marks, and the flags
 * of the actors in it, are at full opacity, and its lines glow; earlier
 * circles, rings, bursts and flags at 60%, in their own colours, and earlier
 * lines at 60% as well, at the same width. When the
 * current step changes, a pulse grows on the point it ends at, except in a
 * still picture and under prefers-reduced-motion.
 *
 * **A line draws itself.** A step's lines (its marks' joins and paths, in
 * mark order, a mark's join before its path) grow one after another from
 * their start to their end, each over the shorter of GROW_MS and the step's
 * time to the next step's start shared among them, so all of them finish
 * by the time the next step starts. A line's arrowhead appears when it is
 * complete. `grow(ms)` sets every line still growing to its length at `ms`,
 * never shorter than it already is, and answers whether any still is. A
 * still picture, and every picture under
 * prefers-reduced-motion, draws every line in full at once; a step that
 * starts after a still picture's time grows its lines as it starts.
 *
 * **Circles.** A circle with an X is drawn above every plain circle, so
 * where an actor's circle and an X lie at one spot the X shows.
 *
 * **A flag** goes above its actor's latest circle; where its box would meet
 * a drawn line, a circle, a ring, a burst, another flag, a control's box or
 * the edge of the surface, it goes below, then the stem lengthens in 8px
 * steps, above then below. Only if no length works is it moved sideways and
 * the lengths tried again.
 *
 * The surface is the adapter's. This file adds its layers to it and changes
 * nothing else there.
 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var OUTLINE = "#0b140d";
  var PILL = "#111813";
  //: Earlier lines, and earlier circles, rings, bursts and flags: one
  //: opacity for everything drawn before the current step.
  var LINES_EARLIER = 0.6;
  var NODES_EARLIER = 0.6;
  var made = 0;

  // In screen pixels.
  //: A line's width is this share of the surface's short side, and never
  //: less than LINE_MIN; its arrowhead is HEAD_TIMES its width long and
  //: wide, and a dashed line's dashes and gaps are these multiples of it
  //: (with round caps a dash shows one width longer and a gap one shorter).
  var LINE_SHARE = 0.02;
  var LINE_MIN = 6;
  var HEAD_TIMES = 3;
  var DASH_TIMES = 2.2;
  var GAP_TIMES = 2.6;
  //: The current step's lines glow: a copy this many times the line's
  //: width, at this opacity, blurred behind it.
  var LINE_GLOW_TIMES = 2;
  var LINE_GLOW_OPACITY = 0.6;
  //: Rings and the pulse.
  var RING_LINE = 2;
  var RIM = 1;
  var CLEARANCE = 4;
  //: A circle's radius is this share of the surface's short side, and never
  //: less than DOT_MIN; a ring and a burst are these multiples of it.
  var DOT_SHARE = 0.03;
  var DOT_MIN = 10;
  var RING_TIMES = 1.7;
  var BURST_TIMES = 2.6;
  var GLOW = 4;
  var FONT = 11;
  var PAD_X = 6;
  var PILL_HEIGHT = 17;
  var STEM = 12;
  var STEM_STEP = 8;
  var STEM_TRIES = 20;
  var SHIFTS = [0, -1, 1, -2, 2];
  var PULSE_MS = 900;
  //: The longest a line takes to draw itself.
  var GROW_MS = 700;

  function el(name, attrs) {
    var node = document.createElementNS(NS, name);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        node.setAttribute(key, String(attrs[key]));
      }
    }
    return node;
  }

  function reducedMotion() {
    return !!(window.matchMedia &&
              window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function meets(a, b) {
    return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  }

  // Whether the segment from (x1, y1) to (x2, y2) touches the box, which is
  // the Liang-Barsky clip run only as far as its answer.
  function crosses(segment, box) {
    var x1 = segment[0], y1 = segment[1];
    var dx = segment[2] - x1, dy = segment[3] - y1;
    var p = [-dx, dx, -dy, dy];
    var q = [x1 - box.x, box.x + box.w - x1, y1 - box.y, box.y + box.h - y1];
    var t0 = 0, t1 = 1;
    for (var i = 0; i < 4; i += 1) {
      if (p[i] === 0) {
        if (q[i] < 0) return false;
      } else {
        var t = q[i] / p[i];
        if (p[i] < 0) {
          if (t > t1) return false;
          if (t > t0) t0 = t;
        } else {
          if (t < t0) return false;
          if (t < t1) t1 = t;
        }
      }
    }
    return true;
  }

  function grow(box, by) {
    return { x: box.x - by, y: box.y - by, w: box.w + 2 * by, h: box.h + 2 * by };
  }

  function create(svg, plan) {
    var steps = plan.steps;
    var marks = plan.marks;
    var flags = plan.flags || [];
    var keepOut = plan.keepOut || function () { return []; };
    // The one colour every line, arrowhead and burst takes; without it each
    // takes its mark's own tone.
    var lineTone = plan.lineTone || null;
    var place = plan.place || function (point) { return point; };
    var prefix = "birdseye" + (made += 1) + "-";

    var marked = {};
    marks.forEach(function (mark) {
      if (!(mark.step >= 0 && mark.step < steps.length)) {
        throw new Error("mark " + mark.id + " has no step");
      }
      if ((mark.end || (mark.line && mark.line.burst)) && !mark.line) {
        throw new Error("mark " + mark.id + " has an end but no line");
      }
      marked[mark.step] = true;
    });

    var defs = el("defs", {});
    var glow = el("filter", {
      id: prefix + "glow", x: "-100%", y: "-100%", width: "300%", height: "300%",
    });
    var blur = el("feGaussianBlur", { stdDeviation: 1 });
    glow.appendChild(blur);
    defs.appendChild(glow);
    // The lines' glow is measured in the surface's own units over the whole
    // view, because a level line's own box has no height and a filter
    // measured against it would not draw.
    var lineGlow = el("filter", { id: prefix + "lineglow", filterUnits: "userSpaceOnUse" });
    var lineBlur = el("feGaussianBlur", { stdDeviation: 1 });
    lineGlow.appendChild(lineBlur);
    defs.appendChild(lineGlow);
    svg.appendChild(defs);

    var layers = {};
    ["paths", "nodes", "flags", "pulse"].forEach(function (name) {
      layers[name] = el("g", { "data-layer": name });
      svg.appendChild(layers[name]);
    });
    var lastCurrent = -1;

    // When each line starts to draw itself and how long it takes, by mark id
    // and part: a step's lines one after another, in mark order.
    var timing = {};
    steps.forEach(function (start, n) {
      var parts = [];
      marks.forEach(function (mark) {
        if (mark.step !== n) return;
        if (mark.join) parts.push(mark.id + " join");
        if (mark.line) parts.push(mark.id + " line");
      });
      if (!parts.length) return;
      var gap = n + 1 < steps.length ? steps[n + 1] - start : Infinity;
      var each = Math.min(GROW_MS, gap / parts.length);
      parts.forEach(function (key, k) {
        timing[key] = { from: start + k * each, ms: each };
      });
    });
    // The time of the last still picture: every step started by then is
    // drawn in full.
    var settled = -Infinity;
    // The lines on the surface that have not yet reached their full length.
    var growing = [];

    function grownAt(entry, ms) {
      if (reducedMotion() || steps[entry.step] <= settled) return 1;
      var t = timing[entry.key];
      if (!t || !(t.ms > 0)) return 1;
      return Math.max(0, Math.min(1, (ms - t.from) / t.ms));
    }

    // A line drawn `f` of the way from its start to its end; its arrowhead
    // shows only once it is complete.
    function extend(entry, f) {
      var x = entry.x1 + (entry.x2 - entry.x1) * f;
      var y = entry.y1 + (entry.y2 - entry.y1) * f;
      entry.strokes.forEach(function (one) {
        one.setAttribute("x2", String(x));
        one.setAttribute("y2", String(y));
        // A round cap on a line of no length is a dot, so a line not yet
        // started shows nothing.
        one.setAttribute("visibility", f > 0 ? "visible" : "hidden");
      });
      if (entry.head) entry.head.setAttribute("visibility", f >= 1 ? "visible" : "hidden");
      entry.g.setAttribute("data-grown", String(f));
      entry.f = f;
    }

    // A line only ever grows within one picture: an engine that reports an
    // earlier time as it pauses does not take back what was drawn.
    function growTo(ms) {
      growing = growing.filter(function (entry) {
        var f = Math.max(entry.f, grownAt(entry, ms));
        extend(entry, f);
        return f < 1;
      });
      return growing.length > 0;
    }

    function box() {
      var view = svg.viewBox.baseVal;
      return { x: view.x, y: view.y, w: view.width, h: view.height };
    }

    function size() {
      var width = svg.clientWidth, height = svg.clientHeight;
      if (!width || !height) {
        var rect = svg.getBoundingClientRect();
        width = rect.width;
        height = rect.height;
      }
      return { w: width, h: height };
    }

    // Surface units per screen pixel, as preserveAspectRatio "meet" fits it.
    function unitsPerPixel(view, px) {
      if (!px.w || !px.h) return view.w / 844;
      return Math.max(view.w / px.w, view.h / px.h);
    }

    function clear(layer) {
      while (layer.firstChild) layer.removeChild(layer.firstChild);
    }

    function current(ms) {
      var found = -1;
      steps.forEach(function (start, n) {
        if (start <= ms && marked[n]) found = n;
      });
      return found;
    }

    // Takes away any pulse still growing.
    function calm() {
      clear(layers.pulse);
    }

    // `options.still` draws the picture with no pulse, takes away any pulse
    // still growing and draws every line started by `ms` in full: a picture
    // drawn at once, on opening or after a seek, rather than a step starting
    // as it plays. `options.again` draws the same picture again with no pulse
    // and each line at its length at `ms`.
    function picture(ms, options) {
      var again = !!(options && options.again);
      var still = !!(options && options.still) || again;
      if (still) calm();
      if (still && !again) settled = ms;
      growing = [];
      var lines = [];
      var view = box();
      var px = size();
      var u = unitsPerPixel(view, px);
      var dotPx = Math.max(DOT_MIN, DOT_SHARE * Math.min(px.w || 390, px.h || 390));
      var radius = { dot: dotPx, ring: dotPx * RING_TIMES, burst: dotPx * BURST_TIMES };
      var now = current(ms);
      ["paths", "nodes", "flags"].forEach(function (name) { clear(layers[name]); });
      blur.setAttribute("stdDeviation", String(GLOW * u));
      lineBlur.setAttribute("stdDeviation", String(GLOW * u));
      lineGlow.setAttribute("x", String(view.x));
      lineGlow.setAttribute("y", String(view.y));
      lineGlow.setAttribute("width", String(view.w));
      lineGlow.setAttribute("height", String(view.h));
      var linePx = Math.max(LINE_MIN, LINE_SHARE * Math.min(px.w || 390, px.h || 390));

      var drawn = marks.filter(function (mark) { return steps[mark.step] <= ms; });

      // Each drawn mark's points, placed on the surface.
      var at = {};
      drawn.forEach(function (mark) {
        at[mark.id] = {
          at: place(mark.at),
          to: mark.line ? place(mark.line.to) : null,
          join: mark.join ? place(mark.join) : null,
        };
      });

      // Every node drawn: circles, rings and bursts, with the extent each
      // claims, outline included.
      var nodes = [];
      drawn.forEach(function (mark) {
        var p = at[mark.id];
        nodes.push({ kind: "dot", at: p.at, mark: mark, actor: mark.actor,
                     tone: mark.tone, crossed: mark.crossed });
        if (mark.ring) nodes.push({ kind: "ring", at: p.at, mark: mark, tone: mark.tone });
        if (mark.end) {
          nodes.push({ kind: "dot", at: p.to, mark: mark, actor: mark.end.actor,
                       tone: mark.end.tone, crossed: mark.end.crossed });
        }
        if (mark.line && mark.line.burst) {
          nodes.push({ kind: "burst", at: p.to, mark: mark,
                       tone: lineTone || mark.tone });
        }
      });
      nodes.forEach(function (node) {
        node.r = (radius[node.kind] + RIM) * u;
      });

      function group(layer, mark, extra) {
        var earlier = layer === "paths" ? LINES_EARLIER : NODES_EARLIER;
        var g = el("g", {
          "data-mark": mark.id, "data-step": mark.step,
          opacity: mark.step === now ? 1 : earlier,
        });
        for (var key in extra) {
          if (Object.prototype.hasOwnProperty.call(extra, key)) g.setAttribute(key, extra[key]);
        }
        layers[layer].appendChild(g);
        return g;
      }

      var segments = [];

      // The node a point lands on, or null, ignoring bursts.
      function landing(point) {
        var found = null;
        nodes.forEach(function (node) {
          if (node.kind === "burst") return;
          var ex = node.at[0] - point[0], ey = node.at[1] - point[1];
          if (Math.sqrt(ex * ex + ey * ey) < 0.6 && (!found || node.r > found.r)) {
            found = node;
          }
        });
        return found;
      }

      // A line's strokes: in the current step a glow behind it, then the
      // dark outline, then the line itself, all with round caps.
      function stroke(g, x1, y1, x2, y2, dashed, step) {
        var width = linePx * u;
        var dash = dashed ? (DASH_TIMES * width) + " " + (GAP_TIMES * width) : null;
        var ends = { x1: x1, y1: y1, x2: x2, y2: y2, "stroke-linecap": "round" };
        var under = Object.assign({}, ends, {
          stroke: OUTLINE, "stroke-width": width + 2 * RIM * u, "data-under": "",
        });
        var over = Object.assign({}, ends, { stroke: g.tone, "stroke-width": width });
        if (dash) { under["stroke-dasharray"] = dash; over["stroke-dasharray"] = dash; }
        var strokes = [el("line", under), el("line", over)];
        if (step === now) {
          strokes.unshift(el("line", Object.assign({}, ends, {
            stroke: g.tone, "stroke-width": width * LINE_GLOW_TIMES,
            "stroke-opacity": LINE_GLOW_OPACITY,
            filter: "url(#" + prefix + "lineglow)", "data-glow": "",
          })));
        }
        strokes.forEach(function (one) { g.node.appendChild(one); });
        return strokes;
      }

      // A line to draw itself: its strokes, its full extent and its head.
      function grows(g, mark, part, strokes, x1, y1, x2, y2, head) {
        lines.push({
          g: g, key: mark.id + " " + part, step: mark.step, strokes: strokes,
          x1: x1, y1: y1, x2: x2, y2: y2, head: head,
        });
      }

      // A line from the mark's circle to its end, stopped outside whatever
      // circle or ring it ends on. What the clearance leaves is what is
      // drawn: where the two circles touch there is nothing between them, so
      // no line is drawn, and a line shorter than its arrowhead is drawn
      // without one rather than pointing back at its own start.
      function line(mark) {
        var p = at[mark.id];
        var tone = lineTone || mark.tone;
        var x1 = p.at[0], y1 = p.at[1];
        var x2 = p.to[0], y2 = p.to[1];
        var stop = 0;
        var mine = (radius.dot + RIM) * u;
        var onto = mark.line.burst ? null : landing(p.to);
        if (onto) {
          stop = onto.r + CLEARANCE * u;
          x2 = onto.at[0];
          y2 = onto.at[1];
        }
        var dx = x2 - x1, dy = y2 - y1;
        var span = Math.sqrt(dx * dx + dy * dy);
        if (onto && span <= mine + onto.r) return;
        var left = span - stop;
        if (!(left > 0)) return;
        var ux = dx / span, uy = dy / span;
        var tipX = x1 + ux * left, tipY = y1 + uy * left;
        var head = HEAD_TIMES * linePx * u;
        var headed = left >= head;
        var baseX = headed ? tipX - ux * head : tipX;
        var baseY = headed ? tipY - uy * head : tipY;
        var g = group("paths", mark, { "data-line": mark.line.dashed ? "actor" : "object" });
        g.setAttribute("data-tip", tipX + " " + tipY);
        var strokes = stroke({ node: g, tone: tone }, x1, y1, baseX, baseY,
                             mark.line.dashed, mark.step);
        var arrow = null;
        if (headed) {
          var side = head / 2;
          arrow = g.appendChild(el("polygon", {
            points: [
              tipX + "," + tipY,
              (baseX - uy * side) + "," + (baseY + ux * side),
              (baseX + uy * side) + "," + (baseY - ux * side),
            ].join(" "),
            fill: tone, stroke: OUTLINE, "stroke-width": RIM * u,
            "stroke-linejoin": "round", "data-head": "",
          }));
        }
        grows(g, mark, "line", strokes, x1, y1, baseX, baseY, arrow);
        // What the flags keep off: the start to the tip, which holds the
        // stroke as drawn and the arrowhead.
        segments.push([x1, y1, tipX, tipY]);
      }

      // The join: from where the actor was last drawn to this mark's circle,
      // starting and stopping outside the two circles. Too short to show
      // outside them, it is not drawn.
      function join(mark) {
        var p = at[mark.id];
        var from = p.join, to = p.at;
        var dx = to[0] - from[0], dy = to[1] - from[1];
        var length = Math.sqrt(dx * dx + dy * dy);
        var gap = (radius.dot + RIM + CLEARANCE / 2) * u;
        if (length <= 2 * gap + 2 * u) return;
        var ux = dx / length, uy = dy / length;
        var x1 = from[0] + ux * gap, y1 = from[1] + uy * gap;
        var x2 = to[0] - ux * gap, y2 = to[1] - uy * gap;
        var g = group("paths", mark, { "data-line": "join" });
        g.setAttribute("data-tip", x2 + " " + y2);
        grows(g, mark, "join",
              stroke({ node: g, tone: lineTone || mark.tone }, x1, y1, x2, y2, true,
                     mark.step),
              x1, y1, x2, y2, null);
        segments.push([x1, y1, x2, y2]);
      }

      function cross(g, x, y, r, tone) {
        var d = r * 0.6;
        [[x - d, y - d, x + d, y + d], [x - d, y + d, x + d, y - d]].forEach(function (q) {
          g.appendChild(el("line", {
            x1: q[0], y1: q[1], x2: q[2], y2: q[3], stroke: tone,
            "stroke-width": Math.max(1.6, radius.dot * 0.3) * u, "stroke-linecap": "round",
          }));
        });
      }

      function node(entry) {
        var x = entry.at[0], y = entry.at[1];
        var g = group("nodes", entry.mark, {
          "data-node": entry.kind, "data-cx": String(x), "data-cy": String(y),
          "data-r": String(entry.r),
        });
        if (entry.kind === "dot") {
          var r = radius.dot * u;
          g.setAttribute("data-actor", entry.actor || "");
          g.setAttribute("data-crossed", entry.crossed ? "true" : "false");
          g.setAttribute("data-tone", entry.tone);
          if (entry.mark.step === now) {
            // The current circle's glow: the same circle blurred behind it,
            // so it claims no more room than the circle itself.
            g.appendChild(el("circle", {
              cx: x, cy: y, r: r, fill: entry.tone, "fill-opacity": 0.75,
              filter: "url(#" + prefix + "glow)", "data-glow": "",
            }));
          }
          g.appendChild(el("circle", {
            cx: x, cy: y, r: r, fill: entry.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          if (entry.crossed) cross(g, x, y, r, OUTLINE);
        } else if (entry.kind === "ring") {
          var rr = radius.ring * u;
          g.appendChild(el("circle", {
            cx: x, cy: y, r: rr, fill: "none", stroke: OUTLINE,
            "stroke-width": (RING_LINE + 2 * RIM) * u,
          }));
          g.appendChild(el("circle", {
            cx: x, cy: y, r: rr, fill: "none", stroke: entry.tone,
            "stroke-width": RING_LINE * u,
          }));
        } else {
          var big = radius.burst * u;
          var inner = radius.dot * u;
          g.setAttribute("data-tone", entry.tone);
          g.appendChild(el("circle", {
            cx: x, cy: y, r: big, fill: entry.tone,
            "fill-opacity": 0.6, filter: "url(#" + prefix + "glow)", "data-glow": "",
          }));
          g.appendChild(el("circle", {
            cx: x, cy: y, r: inner, fill: entry.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          for (var n = 0; n < 10; n += 1) {
            var a = (Math.PI / 5) * n;
            var ray = {
              x1: x + Math.cos(a) * inner * 1.5, y1: y + Math.sin(a) * inner * 1.5,
              x2: x + Math.cos(a) * big, y2: y + Math.sin(a) * big,
              "stroke-linecap": "round",
            };
            g.appendChild(el("line", Object.assign({}, ray, {
              stroke: OUTLINE, "stroke-width": (2.5 + 2 * RIM) * u,
            })));
            g.appendChild(el("line", Object.assign({}, ray, {
              stroke: entry.tone, "stroke-width": 2.5 * u,
            })));
          }
        }
      }

      drawn.forEach(function (mark) {
        if (mark.join) join(mark);
        if (mark.line) line(mark);
      });
      // Each line at its length at `ms`; the ones not yet full are left for
      // `grow`. Flags are placed against the lines' full extent, so they do
      // not move while a line draws itself.
      lines.forEach(function (entry) {
        var f = grownAt(entry, ms);
        extend(entry, f);
        if (f < 1) growing.push(entry);
      });
      // Rings, then plain circles, then circles with an X, then bursts.
      ["ring", "plain", "crossed", "burst"].forEach(function (kind) {
        nodes.forEach(function (entry) {
          var as = entry.kind === "dot" ? (entry.crossed ? "crossed" : "plain") : entry.kind;
          if (as === kind) node(entry);
        });
      });

      // Flags: each actor at its latest drawn circle, earliest flag first.
      var latest = {};
      var inStep = {};
      nodes.forEach(function (entry) {
        if (entry.kind !== "dot" || !entry.actor) return;
        latest[entry.actor] = entry;
        if (entry.mark.step === now) inStep[entry.actor] = true;
      });
      var shown = flags.filter(function (flag) {
        return now >= flag.fromStep && latest[flag.actor];
      }).sort(function (a, b) { return a.fromStep - b.fromStep; });

      var taken = [];
      var obstacles = nodes.map(function (entry) {
        return {
          x: entry.at[0] - entry.r, y: entry.at[1] - entry.r,
          w: 2 * entry.r, h: 2 * entry.r,
        };
      });
      var reach = (Math.max(HEAD_TIMES * linePx, linePx + 2 * RIM) / 2 + 1) * u;
      // The controls' boxes, turned from screen pixels into surface units.
      var covered = keepOut().map(function (one) {
        return { x: view.x + one.x * u, y: view.y + one.y * u, w: one.w * u, h: one.h * u };
      });

      shown.forEach(function (flag) {
        var anchor = latest[flag.actor].at;
        var g = el("g", {
          "data-flag": flag.actor,
          opacity: inStep[flag.actor] || flag.fromStep === now ? 1 : NODES_EARLIER,
        });
        layers.flags.appendChild(g);
        var text = el("text", {
          "font-size": FONT * u, fill: flag.tone, "text-anchor": "middle",
          "dominant-baseline": "central",
        });
        text.textContent = flag.text;
        g.appendChild(text);
        var w = text.getComputedTextLength() + 2 * PAD_X * u;
        var h = PILL_HEIGHT * u;

        function placeAt(below, stem, shift) {
          var x = anchor[0] - w / 2 + shift;
          x = Math.min(Math.max(x, view.x), view.x + view.w - w);
          var y = below ? anchor[1] + stem : anchor[1] - stem - h;
          return { x: x, y: y, w: w, h: h, below: below };
        }

        function free(candidate) {
          if (candidate.y < view.y || candidate.y + candidate.h > view.y + view.h) {
            return false;
          }
          var wide = grow(candidate, reach);
          return !taken.some(function (other) { return meets(candidate, other); }) &&
                 !covered.some(function (other) { return meets(candidate, other); }) &&
                 !obstacles.some(function (other) { return meets(candidate, other); }) &&
                 !segments.some(function (one) { return crosses(one, wide); });
        }

        var chosen = null;
        SHIFTS.some(function (side) {
          for (var k = 0; k < STEM_TRIES && !chosen; k += 1) {
            var stem = (radius.dot + STEM + STEM_STEP * k) * u;
            var shift = side * (w / 2 + CLEARANCE * u);
            var above = placeAt(false, stem, shift);
            var under = placeAt(true, stem, shift);
            if (free(above)) chosen = above;
            else if (free(under)) chosen = under;
          }
          return !!chosen;
        });
        if (!chosen) {
          chosen = placeAt(false, (radius.dot + STEM) * u, 0);
          g.setAttribute("data-unplaced", "");
        }
        taken.push(chosen);

        var join = chosen.below ? chosen.y : chosen.y + chosen.h;
        var stemX = Math.min(Math.max(anchor[0], chosen.x + h / 2), chosen.x + w - h / 2);
        g.insertBefore(el("line", {
          x1: anchor[0], y1: anchor[1], x2: stemX, y2: join,
          stroke: flag.tone, "stroke-opacity": 0.45, "stroke-width": 1 * u,
          "data-stem": "",
        }), text);
        g.insertBefore(el("rect", {
          x: chosen.x, y: chosen.y, width: w, height: h, rx: h / 2, ry: h / 2,
          fill: PILL, "fill-opacity": 0.88, stroke: flag.tone,
          "stroke-width": 1 * u, "data-pill": "",
        }), text);
        text.setAttribute("x", String(chosen.x + w / 2));
        text.setAttribute("y", String(chosen.y + h / 2));
      });

      if (now !== lastCurrent && now >= 0 && !still && !reducedMotion()) {
        var ending = drawn.filter(function (mark) { return mark.step === now; });
        var last = ending[ending.length - 1];
        var spot = last.line ? at[last.id].to : at[last.id].at;
        var r0 = radius.ring * u;
        var ring = el("circle", {
          cx: spot[0], cy: spot[1], r: r0, fill: "none", stroke: last.tone,
          "stroke-width": RING_LINE * u, "data-pulse": "",
        });
        ring.appendChild(el("animate", {
          attributeName: "r", from: r0, to: r0 + radius.dot * 2.8 * u,
          dur: PULSE_MS + "ms", fill: "freeze",
        }));
        ring.appendChild(el("animate", {
          attributeName: "opacity", from: 0.9, to: 0,
          dur: PULSE_MS + "ms", fill: "freeze",
        }));
        layers.pulse.appendChild(ring);
        window.setTimeout(function () {
          if (ring.parentNode) ring.parentNode.removeChild(ring);
        }, PULSE_MS + 50);
      }
      lastCurrent = now;

      return { drawn: drawn.map(function (mark) { return mark.id; }), current: now };
    }

    return {
      picture: picture, grow: growTo, calm: calm, marks: marks, flags: flags, steps: steps,
    };
  }

  window.Prelude = window.Prelude || {};
  window.Prelude.birdseye = create;
})();
