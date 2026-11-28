/* The bird's-eye renderer: marks and flags on an SVG surface, drawn up to a time.
 *
 * It knows these primitives and nothing about what they stand for:
 *
 *   actor circle   a filled circle at a mark's `at`, plain or with an
 *                  embedded X (`crossed`); every mark has one
 *   object path    a solid straight line from `at` to `line.to`, with an
 *                  arrowhead
 *   actor path     the same line dashed (`line.dashed`)
 *   end circle     a second actor circle at `line.to` (`end`)
 *   beat ring      a ring around the actor circle (`ring`)
 *   attempt burst  a larger burst that glows, at `line.to` (`line.burst`);
 *                  its line runs on into it rather than stopping short
 *   flag           a name on a dark pill, on a thin stem, at an actor's
 *                  latest circle
 *   pulse          a ring that grows and fades where a step ends
 *
 * `create(svg, {steps, marks, flags, keepOut})`. `steps` are the start times
 * of the steps, in milliseconds and in order. `keepOut`, optional, is a
 * function answering boxes {x, y, w, h} in screen pixels from the surface's
 * top left, where a control sits over the surface and no flag may go. A mark is {id, step, at, tone,
 * crossed, actor, ring, line, end}, with `line` null or {to, dashed, burst}
 * and `end` null or {actor, tone, crossed}. A flag is {actor, text, tone,
 * fromStep}.
 *
 * Sizes are screen pixels, turned into the surface's units each time a
 * picture is drawn. Every line, ring and circle has a thin dark outline. A
 * line that ends on a drawn circle or ring stops at its radius plus 4px, so
 * the arrowhead sits outside it.
 *
 * **The current step** is the latest step started that has at least one
 * mark: a step with none never becomes current. `picture(ms)` answers
 * {drawn, current}, and `picture(ms, {still: true})` draws it with no
 * pulse, for a picture shown at once rather than a step starting; `calm()`
 * takes away a pulse still growing. The current step's marks, and the flags
 * of the actors in it, are at full opacity and everything earlier at 40%.
 * When the current step changes, a pulse grows on the point it ends at,
 * except in a still picture and under prefers-reduced-motion.
 *
 * **A flag** goes above its actor's latest circle; where its box would meet
 * a drawn line, a circle, a ring, a burst, another flag, a control's box or
 * the edge of the surface, it goes below, then the stem lengthens in 8px steps, above then
 * below. Only if no length works is it moved sideways and the lengths tried
 * again.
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
  var made = 0;

  // In screen pixels.
  var LINE = 2;
  var RIM = 1;
  var HEAD_LENGTH = 8;
  var HEAD_WIDTH = 7;
  var CLEARANCE = 4;
  var RADIUS = { dot: 5, ring: 9, burst: 16 };
  var GLOW = 4;
  var FONT = 11;
  var PAD_X = 6;
  var PILL_HEIGHT = 17;
  var STEM = 12;
  var STEM_STEP = 8;
  var STEM_TRIES = 20;
  var SHIFTS = [0, -1, 1, -2, 2];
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
    svg.appendChild(defs);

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
    // The layout size, not the bounding box: a surface turned on its side by
    // a CSS rotation keeps its own width and height, and its bounding box
    // swaps them.
    function unitsPerPixel(view) {
      var width = svg.clientWidth, height = svg.clientHeight;
      if (!width || !height) {
        var rect = svg.getBoundingClientRect();
        width = rect.width;
        height = rect.height;
      }
      if (!width || !height) return view.w / 844;
      return Math.max(view.w / width, view.h / height);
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

    // `options.still` draws the picture with no pulse and takes away any
    // pulse still growing: a picture drawn at once, on opening or after a
    // seek, rather than a step starting as it plays.
    function picture(ms, options) {
      var still = !!(options && options.still);
      if (still) calm();
      var view = box();
      var u = unitsPerPixel(view);
      var now = current(ms);
      ["paths", "nodes", "flags"].forEach(function (name) { clear(layers[name]); });
      blur.setAttribute("stdDeviation", String(GLOW * u));

      var drawn = marks.filter(function (mark) { return steps[mark.step] <= ms; });

      // Every node drawn: circles, rings and bursts, with the extent each
      // claims, outline included.
      var nodes = [];
      drawn.forEach(function (mark) {
        nodes.push({ kind: "dot", at: mark.at, mark: mark, actor: mark.actor,
                     tone: mark.tone, crossed: mark.crossed });
        if (mark.ring) nodes.push({ kind: "ring", at: mark.at, mark: mark, tone: mark.tone });
        if (mark.end) {
          nodes.push({ kind: "dot", at: mark.line.to, mark: mark, actor: mark.end.actor,
                       tone: mark.end.tone, crossed: mark.end.crossed });
        }
        if (mark.line && mark.line.burst) {
          nodes.push({ kind: "burst", at: mark.line.to, mark: mark, tone: mark.tone });
        }
      });
      nodes.forEach(function (node) {
        node.r = (RADIUS[node.kind] + RIM) * u;
      });

      function opacity(step) { return step === now ? 1 : DIM; }

      function group(layer, mark, extra) {
        var g = el("g", {
          "data-mark": mark.id, "data-step": mark.step, opacity: opacity(mark.step),
        });
        for (var key in extra) {
          if (Object.prototype.hasOwnProperty.call(extra, key)) g.setAttribute(key, extra[key]);
        }
        layers[layer].appendChild(g);
        return g;
      }

      var segments = [];

      function line(mark) {
        var g = group("paths", mark, { "data-line": mark.line.dashed ? "actor" : "object" });
        var x1 = mark.at[0], y1 = mark.at[1];
        var x2 = mark.line.to[0], y2 = mark.line.to[1];
        var stop = 0;
        if (!mark.line.burst) {
          nodes.forEach(function (node) {
            if (node.kind === "burst") return;
            var ex = node.at[0] - mark.line.to[0], ey = node.at[1] - mark.line.to[1];
            if (Math.sqrt(ex * ex + ey * ey) < 0.6 && node.r + CLEARANCE * u > stop) {
              stop = node.r + CLEARANCE * u;
              x2 = node.at[0];
              y2 = node.at[1];
            }
          });
        }
        var dx = x2 - x1, dy = y2 - y1;
        var length = Math.sqrt(dx * dx + dy * dy) || 1;
        var ux = dx / length, uy = dy / length;
        var tipX = x2 - ux * stop, tipY = y2 - uy * stop;
        g.setAttribute("data-tip", tipX + " " + tipY);
        var head = HEAD_LENGTH * u;
        var baseX = tipX - ux * head, baseY = tipY - uy * head;
        var width = LINE * u;
        var dash = mark.line.dashed ? (5 * u) + " " + (3.5 * u) : null;
        var under = {
          x1: x1, y1: y1, x2: baseX, y2: baseY, stroke: OUTLINE,
          "stroke-width": width + 2 * RIM * u, "data-under": "",
        };
        var over = {
          x1: x1, y1: y1, x2: baseX, y2: baseY, stroke: mark.tone,
          "stroke-width": width,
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
        segments.push([x1, y1, tipX, tipY]);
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
        var x = entry.at[0], y = entry.at[1];
        var g = group("nodes", entry.mark, {
          "data-node": entry.kind, "data-cx": String(x), "data-cy": String(y),
          "data-r": String(entry.r),
        });
        if (entry.kind === "dot") {
          g.setAttribute("data-actor", entry.actor || "");
          g.setAttribute("data-crossed", entry.crossed ? "true" : "false");
          g.setAttribute("data-tone", entry.tone);
          g.appendChild(el("circle", {
            cx: x, cy: y, r: RADIUS.dot * u, fill: entry.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          if (entry.crossed) cross(g, x, y, RADIUS.dot * u, OUTLINE, false);
        } else if (entry.kind === "ring") {
          var r = RADIUS.ring * u;
          g.appendChild(el("circle", {
            cx: x, cy: y, r: r, fill: "none", stroke: OUTLINE,
            "stroke-width": (LINE + 2 * RIM) * u,
          }));
          g.appendChild(el("circle", {
            cx: x, cy: y, r: r, fill: "none", stroke: entry.tone,
            "stroke-width": LINE * u,
          }));
        } else {
          g.setAttribute("data-tone", entry.tone);
          g.appendChild(el("circle", {
            cx: x, cy: y, r: RADIUS.burst * u, fill: entry.tone,
            "fill-opacity": 0.6, filter: "url(#" + prefix + "glow)", "data-glow": "",
          }));
          g.appendChild(el("circle", {
            cx: x, cy: y, r: 5 * u, fill: entry.tone,
            stroke: OUTLINE, "stroke-width": RIM * u,
          }));
          for (var n = 0; n < 10; n += 1) {
            var a = (Math.PI / 5) * n;
            var ray = {
              x1: x + Math.cos(a) * 8 * u, y1: y + Math.sin(a) * 8 * u,
              x2: x + Math.cos(a) * RADIUS.burst * u,
              y2: y + Math.sin(a) * RADIUS.burst * u,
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

      drawn.forEach(function (mark) { if (mark.line) line(mark); });
      ["ring", "dot", "burst"].forEach(function (kind) {
        nodes.forEach(function (entry) { if (entry.kind === kind) node(entry); });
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
      var reach = (Math.max(HEAD_WIDTH, LINE + 2 * RIM) / 2 + 1) * u;
      // The controls' boxes, turned from screen pixels into surface units.
      var covered = keepOut().map(function (one) {
        return { x: view.x + one.x * u, y: view.y + one.y * u, w: one.w * u, h: one.h * u };
      });

      shown.forEach(function (flag) {
        var anchor = latest[flag.actor].at;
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
          var wide = grow(candidate, reach);
          return !taken.some(function (other) { return meets(candidate, other); }) &&
                 !covered.some(function (other) { return meets(candidate, other); }) &&
                 !obstacles.some(function (other) { return meets(candidate, other); }) &&
                 !segments.some(function (one) { return crosses(one, wide); });
        }

        var chosen = null;
        SHIFTS.some(function (side) {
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

      if (now !== lastCurrent && now >= 0 && !still && !reducedMotion()) {
        var ending = drawn.filter(function (mark) { return mark.step === now; });
        var last = ending[ending.length - 1];
        var at = last.line ? last.line.to : last.at;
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
      lastCurrent = now;

      return { drawn: drawn.map(function (mark) { return mark.id; }), current: now };
    }

    return { picture: picture, calm: calm, marks: marks, flags: flags, steps: steps };
  }

  window.Prelude = window.Prelude || {};
  window.Prelude.birdseye = create;
})();
