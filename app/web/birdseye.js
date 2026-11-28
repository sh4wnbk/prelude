/* The bird's-eye renderer: marks and flags on an SVG surface, drawn up to a time.
 *
 * It knows these primitives and nothing about what they stand for:
 *
 *   dot     an actor: a filled circle, plain or with an embedded X
 *           (`crossed`)
 *   object  an object path: a solid straight line from `at` to `to`, with an
 *           arrowhead; with `endBurst` it ends in an attempt burst at `to`
 *   actor   an actor path: a dashed straight line from `at` to `to`, with an
 *           arrowhead
 *   burst   an attempt burst at `at`
 *   ring    a beat ring at `at`, with an embedded X when `crossed`
 *   flag    a name on a dark pill, on a thin stem, at an actor's latest mark
 *   pulse   a ring that grows and fades where a step ends, once per step
 *
 * `create(svg, {steps, marks, flags})`. `steps` are the start times of the
 * steps, in milliseconds and in order. A mark is {id, kind, at, to, crossed,
 * endBurst, tone, step, actor, actorAt}: it is drawn from `steps[step]` on,
 * in `tone`. A flag is {actor, text, tone, fromStep}: it is drawn from
 * `steps[fromStep]` on, at the `actorAt` of that actor's latest drawn mark.
 *
 * Sizes are screen pixels, turned into the surface's units each time a
 * picture is drawn, so a 1px border is one pixel at any size. Every line and
 * ring has a thin dark outline. A line that ends on a drawn node stops at
 * the node's radius plus 4px, so its arrowhead sits outside the node.
 *
 * `picture(ms)` redraws with every mark whose step has started, and answers
 * {drawn, current}: the ids drawn, and the latest step started (-1 before
 * the first). The current step's marks, and the flags of the actors in it,
 * are drawn at full opacity and everything earlier at 40%. When the current
 * step changes and it has marks, a pulse grows on the node it ends at, except
 * under prefers-reduced-motion.
 *
 * A flag goes above its mark; where its box would meet another flag, a node
 * or the edge of the surface, it goes below, then the stem lengthens in steps
 * of 8px, above then below, until it meets nothing. Only if no length works
 * is the flag moved sideways and the same lengths tried again.
 *
 * The surface is the adapter's. This file adds its layers to it and changes
 * nothing else there.
 */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var OUTLINE = "#0b140d";
  var PILL = "#111813";
  var DIM = 0.4;

  // In screen pixels.
  var LINE = 2;
  var RIM = 1;
  var HEAD_LENGTH = 8;
  var HEAD_WIDTH = 7;
  var CLEARANCE = 4;
  var RADIUS = { dot: 5, ring: 9, burst: 10 };
  var FONT = 11;
  var PAD_X = 6;
  var PILL_HEIGHT = 17;
  var STEM = 12;
  var STEM_STEP = 8;
  var STEM_TRIES = 14;
  var PULSE_GROWTH = 14;
  var PULSE_MS = 900;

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

  function create(svg, plan) {
    var steps = plan.steps;
    var marks = plan.marks;
    var flags = plan.flags || [];

    marks.forEach(function (mark) {
      if (["dot", "object", "actor", "burst", "ring"].indexOf(mark.kind) < 0) {
        throw new Error("no primitive called " + mark.kind);
      }
      if (!(mark.step >= 0 && mark.step < steps.length)) {
        throw new Error("mark " + mark.id + " has no step");
      }
    });

    var layers = {};
    ["paths", "nodes", "flags", "pulse"].forEach(function (name) {
      layers[name] = el("g", { "data-layer": name });
      svg.appendChild(layers[name]);
    });
    var lastCurrent = -1;

    function box() {
      var view = svg.viewBox.baseVal;
      return { x: view.x, y: view.y, w: view.width, h: view.height };
    }

    // Surface units per screen pixel, as preserveAspectRatio "meet" fits it.
    function unitsPerPixel(view) {
      var rect = svg.getBoundingClientRect();
      if (!rect.width || !rect.height) return view.w / 844;
      return Math.max(view.w / rect.width, view.h / rect.height);
    }

    // Where a mark's node is, and its kind, or null for a bare line.
    function nodeOf(mark) {
      if (mark.kind === "dot" || mark.kind === "ring" || mark.kind === "burst") {
        return { at: mark.at, kind: mark.kind };
      }
      if (mark.endBurst) return { at: mark.to, kind: "burst" };
      return null;
    }

    // The point a step ends at: the end of its last mark.
    function endOf(mark) {
      return mark.kind === "object" || mark.kind === "actor" ? mark.to : mark.at;
    }

    function clear(layer) {
      while (layer.firstChild) layer.removeChild(layer.firstChild);
    }

    function current(ms) {
      var found = -1;
      steps.forEach(function (start, n) { if (start <= ms) found = n; });
      return found;
    }

    function picture(ms) {
      var view = box();
      var u = unitsPerPixel(view);
      var now = current(ms);
      ["paths", "nodes", "flags"].forEach(function (name) { clear(layers[name]); });

      var drawn = marks.filter(function (mark) { return steps[mark.step] <= ms; });
      var nodes = [];
      drawn.forEach(function (mark) {
        var node = nodeOf(mark);
        if (node) {
          nodes.push({
            at: node.at, kind: node.kind, mark: mark,
            r: (RADIUS[node.kind] + RIM) * u,
          });
        }
      });

      function opacity(step) { return step === now ? 1 : DIM; }

      function group(layer, mark) {
        var g = el("g", {
          "data-mark": mark.id, "data-kind": mark.kind,
          "data-step": mark.step, opacity: opacity(mark.step),
        });
        layers[layer].appendChild(g);
        return g;
      }

      function line(mark) {
        var g = group("paths", mark);
        var x1 = mark.at[0], y1 = mark.at[1], x2 = mark.to[0], y2 = mark.to[1];
        // A line ending on a node aims at the node's centre and stops short
        // of it; where two nodes sit there, the larger one decides.
        var stop = 0;
        nodes.forEach(function (node) {
          var ex = node.at[0] - mark.to[0], ey = node.at[1] - mark.to[1];
          if (Math.sqrt(ex * ex + ey * ey) < 0.6 &&
              node.r + CLEARANCE * u > stop) {
            stop = node.r + CLEARANCE * u;
            x2 = node.at[0];
            y2 = node.at[1];
          }
        });
        var dx = x2 - x1, dy = y2 - y1;
        var length = Math.sqrt(dx * dx + dy * dy) || 1;
        var ux = dx / length, uy = dy / length;
        var tipX = x2 - ux * stop, tipY = y2 - uy * stop;
        g.setAttribute("data-tip", tipX + " " + tipY);
        var head = HEAD_LENGTH * u;
        var baseX = tipX - ux * head, baseY = tipY - uy * head;
        var width = LINE * u;
        var dash = mark.kind === "actor" ? (5 * u) + " " + (3.5 * u) : null;
        var under = {
          x1: x1, y1: y1, x2: baseX, y2: baseY, stroke: OUTLINE,
          "stroke-width": width + 2 * RIM * u, "stroke-linecap": "butt",
        };
        var over = {
          x1: x1, y1: y1, x2: baseX, y2: baseY, stroke: mark.tone,
          "stroke-width": width, "stroke-linecap": "butt",
        };
        if (dash) { under["stroke-dasharray"] = dash; over["stroke-dasharray"] = dash; }
        g.appendChild(el("line", under));
        g.appendChild(el("line", over));
        var side = HEAD_WIDTH * u / 2;
        g.appendChild(el("polygon", {
          points: [
            tipX + "," + tipY,
            (baseX - uy * side) + "," + (baseY + ux * side),
            (baseX + uy * side) + "," + (baseY - ux * side),
          ].join(" "),
          fill: mark.tone, stroke: OUTLINE, "stroke-width": RIM * u,
          "stroke-linejoin": "round", "data-head": "",
        }));
      }

      function cross(g, x, y, r, tone, rim) {
        var d = r * 0.6;
        [[x - d, y - d, x + d, y + d], [x - d, y + d, x + d, y - d]].forEach(function (p) {
          if (rim) {
            g.appendChild(el("line", {
              x1: p[0], y1: p[1], x2: p[2], y2: p[3], stroke: OUTLINE,
              "stroke-width": (1.6 + 2 * RIM) * u, "stroke-linecap": "round",
            }));
          }
          g.appendChild(el("line", {
            x1: p[0], y1: p[1], x2: p[2], y2: p[3], stroke: tone,
            "stroke-width": 1.6 * u, "stroke-linecap": "round",
          }));
        });
      }

      function node(entry) {
        var mark = entry.mark;
        var g = group("nodes", mark);
        var x = entry.at[0], y = entry.at[1];
        g.setAttribute("data-node", entry.kind);
        g.setAttribute("data-cx", String(x));
        g.setAttribute("data-cy", String(y));
        g.setAttribute("data-r", String(entry.r));
        if (entry.kind === "dot") {
          g.appendChild(el("circle", {
            cx: x, cy: y, r: RADIUS.dot * u, fill: mark.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          if (mark.crossed) cross(g, x, y, RADIUS.dot * u, OUTLINE, false);
        } else if (entry.kind === "ring") {
          var r = RADIUS.ring * u;
          g.appendChild(el("circle", {
            cx: x, cy: y, r: r, fill: "none", stroke: OUTLINE,
            "stroke-width": (LINE + 2 * RIM) * u,
          }));
          g.appendChild(el("circle", {
            cx: x, cy: y, r: r, fill: "none", stroke: mark.tone,
            "stroke-width": LINE * u,
          }));
          if (mark.crossed) cross(g, x, y, RADIUS.dot * u, mark.tone, true);
        } else {
          g.appendChild(el("circle", {
            cx: x, cy: y, r: 3 * u, fill: mark.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          for (var n = 0; n < 8; n += 1) {
            var a = (Math.PI / 4) * n;
            var ray = {
              x1: x + Math.cos(a) * 5 * u, y1: y + Math.sin(a) * 5 * u,
              x2: x + Math.cos(a) * RADIUS.burst * u,
              y2: y + Math.sin(a) * RADIUS.burst * u,
              "stroke-linecap": "round",
            };
            g.appendChild(el("line", Object.assign({}, ray, {
              stroke: OUTLINE, "stroke-width": (LINE + 2 * RIM) * u,
            })));
            g.appendChild(el("line", Object.assign({}, ray, {
              stroke: mark.tone, "stroke-width": LINE * u,
            })));
          }
        }
      }

      drawn.forEach(function (mark) {
        if (mark.kind === "object" || mark.kind === "actor") line(mark);
      });
      nodes.forEach(node);

      // Flags: each actor at its latest drawn mark, earliest flag placed first.
      var latest = {};
      var inStep = {};
      drawn.forEach(function (mark) {
        if (!mark.actor) return;
        latest[mark.actor] = mark;
        if (mark.step === now) inStep[mark.actor] = true;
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

      shown.forEach(function (flag) {
        var mark = latest[flag.actor];
        var anchor = mark.actorAt;
        var g = el("g", {
          "data-flag": flag.actor,
          opacity: inStep[flag.actor] || flag.fromStep === now ? 1 : DIM,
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

        function place(below, stem, shift) {
          var x = anchor[0] - w / 2 + shift;
          x = Math.min(Math.max(x, view.x), view.x + view.w - w);
          var y = below ? anchor[1] + stem : anchor[1] - stem - h;
          return { x: x, y: y, w: w, h: h, below: below };
        }

        function free(candidate) {
          if (candidate.y < view.y || candidate.y + candidate.h > view.y + view.h) {
            return false;
          }
          return !taken.some(function (other) { return meets(candidate, other); }) &&
                 !obstacles.some(function (other) { return meets(candidate, other); });
        }

        var chosen = null;
        [0, -1, 1].some(function (side) {
          for (var k = 0; k < STEM_TRIES && !chosen; k += 1) {
            var stem = (STEM + STEM_STEP * k) * u;
            var shift = side * (w / 2 + CLEARANCE * u);
            var above = place(false, stem, shift);
            var under = place(true, stem, shift);
            if (free(above)) chosen = above;
            else if (free(under)) chosen = under;
          }
          return !!chosen;
        });
        if (!chosen) {
          chosen = place(false, STEM * u, 0);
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

      if (now !== lastCurrent && now >= 0 && !reducedMotion()) {
        var ending = drawn.filter(function (mark) { return mark.step === now; });
        if (ending.length) {
          var last = ending[ending.length - 1];
          var at = endOf(last);
          var r0 = RADIUS.ring * u;
          var ring = el("circle", {
            cx: at[0], cy: at[1], r: r0, fill: "none", stroke: last.tone,
            "stroke-width": LINE * u, "data-pulse": "",
          });
          ring.appendChild(el("animate", {
            attributeName: "r", from: r0, to: r0 + PULSE_GROWTH * u,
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
      }
      lastCurrent = now;

      return { drawn: drawn.map(function (mark) { return mark.id; }), current: now };
    }

    return { picture: picture, marks: marks, flags: flags, steps: steps };
  }

  window.Prelude = window.Prelude || {};
  window.Prelude.birdseye = create;
})();
