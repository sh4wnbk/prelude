/* The play view: the bird's-eye picture of the play, full screen, on the
 * moment card.
 *
 * **The button.** `#playViewOpen` sits in the corner of the card's narration
 * player and ships disabled. It is released in the same step that reveals
 * the narration and offers the play button (`Prelude.whenNarrationShown`),
 * once the card has a recording and `play_segments.json` has segments for its
 * slot; it waits for the segments if they land later. A slot with no
 * segments has no button: it is hidden. So does a card whose
 * `play_segments.json` or `segment_timings.json` fails to load: the button
 * is hidden, and the rest of the card is left as it is.
 *
 * **One playback.** The view has no audio of its own. It is handed the card's
 * player through `Prelude.whenCardPlayer` (app/web/narration-player.js): its
 * play button goes through the card's own play handler and its scrubber
 * seeks through the card's own seek, so the card follows the view and the
 * view follows the card. Opening and closing never play, pause or seek.
 *
 * **The picture.** On opening, `picture(currentTime)` is drawn at once and
 * still, with no pulse. While the recording plays, it is drawn again as each
 * segment starts, which is when a pulse grows, and every frame in between
 * draws the segment's lines a little further, so each line draws itself
 * from its start to its end. A pause stops that where it is and takes away
 * a pulse still growing; a seek draws the picture at the new time, still,
 * every spoken line in full, and draws it again when the engine reports the
 * position it landed on, which some report as the seek lands rather than as
 * it starts. No frame draws while the recording is seeking. Under
 * prefers-reduced-motion the renderer draws no pulse and every line in
 * full, so the picture only ever jumps.
 *
 * **The screen.** The view asks for full screen and then for landscape, each
 * in its own try and catch, which is what an Android phone gives, and on
 * closing it unlocks the orientation and leaves full screen, each in its own
 * try and catch. Nothing is turned and nothing guesses the phone's way up:
 * the adapter fits the pitch to the view's own box, left to right when the
 * box is wider than tall and top to bottom when it is taller. The box is
 * the visual viewport, the part of the screen a browser's toolbars leave
 * visible, set while the view is open and again as it changes. Leaving full
 * screen from outside, by the back gesture or Escape, closes the view.
 *
 * **Back.** Opening adds one history entry, so the back gesture, which on
 * a phone without full screen leaves the page, closes the view instead,
 * with the recording left as it is. Closing any other way takes that entry
 * away again, so a later back does not open the view. A refresh with the
 * view open leaves that entry behind, and the view comes back closed, so an
 * entry of the view's own is replaced on load: without that, opening the
 * view again would push a second entry over it, and the back from there
 * would land on an entry the view reads as its own and close nothing.
 *
 * **The shell.** Inside `index.html` the card is in an iframe, where the
 * safe-area insets read 0, and the shell pads the frame by them. Opening
 * tells the shell (`prelude:play-view`, open), which drops that padding so
 * the grass reaches the screen's edges and answers with the insets
 * (`prelude:safe-area`); the view keeps its buttons and bar inside them.
 * Closing tells the shell, which puts the padding back.
 *
 * **Zoom.** Two fingers pinch the pitch larger or smaller, one finger drags
 * it while it is larger, and a double tap puts it back.
 *
 * **The bar.** Play and pause and the scrubber, at the bottom. It never
 * covers the play: the pitch and its verge are fitted into what the bar
 * leaves above it, while the grass still runs under it. While the
 * recording plays it hides 2 s after the last tap and a tap brings it back;
 * it never hides while paused or while a control in it has keyboard focus.
 * The collapse icon closes the view, so does Escape, and closing gives focus
 * back to the button that opened it. The recording goes on playing. The
 * collapse icon never hides with the bar: it stays in its corner inside the
 * insets, on a solid dark disc, while the recording plays.
 */
(function () {
  "use strict";

  //: How long the bar stays after the last tap while the recording plays.
  var HIDE_MS = 2000;
  //: Each arrow key on the view's scrubber moves the position this far, as
  //: the card's scrubber does.
  var ARROW_SECONDS = 5;

  function deployVersion() {
    var src = (document.currentScript && document.currentScript.src) || "";
    var m = /[?&]v=([^&]*)/.exec(src);
    return m && m[1] !== "__V__" ? m[1] : null;
  }

  var VERSION = deployVersion();

  function attempt(action) {
    try {
      var answer = action();
      if (answer && typeof answer.then === "function") {
        return answer.then(function () { return true; }, function () { return false; });
      }
      return Promise.resolve(answer !== false);
    } catch (err) {
      return Promise.resolve(false);
    }
  }

  // The fan's own side, as a team name the records carry, or null for a
  // neutral fan or one who has not said.
  function listenerTeam(match) {
    var side = Prelude.listenerFor ? Prelude.listenerFor(match.match_id) : null;
    if (side === "team_a") return match.home_team || null;
    if (side === "team_b") return match.away_team || null;
    return null;
  }

  function start() {
    var openBtn = document.getElementById("playViewOpen");
    var dialog = document.getElementById("playView");
    var surface = document.getElementById("playViewSurface");
    var closeBtn = document.getElementById("playViewClose");
    var bar = document.getElementById("playViewBar");
    var playBtn = document.getElementById("playViewPlay");
    var playIcon = document.getElementById("playViewIcon");
    var track = document.getElementById("playViewTrack");
    var fill = document.getElementById("playViewFill");
    var thumb = document.getElementById("playViewThumb");
    var adapter = window.Prelude && Prelude.birdseyeFootball;
    if (!openBtn || !dialog || !surface || !closeBtn || !bar || !playBtn ||
        !playIcon || !track || !fill || !thumb || !adapter || !Prelude.whenCardPlayer) {
      return;
    }
    openBtn.disabled = true;

    var data = null;
    var card = null;
    var view = null;
    var steps = [];
    var isOpen = false;
    var wentFullscreen = false;
    var frame = 0;
    var started = -1;
    var hideTimer = null;
    var scrubPointer = null;
    var released = false;
    var pushed = false;

    var loading = adapter.load("", VERSION).then(function (both) {
      data = both;
      return both;
    });
    // With nothing to draw there is no view to open, so no button.
    loading.then(null, function () {
      openBtn.hidden = true;
    });

    function hasSegments() {
      var match = data && data.segments.matches[String(card.match.match_id)];
      var cut = match && match.slots[card.slot];
      return !!(cut && cut.segments && cut.segments.length);
    }

    function audio() {
      return card.controls.audio;
    }

    // --- releasing the button -------------------------------------------

    Prelude.whenCardPlayer(function (one) {
      card = one;
      loading.then(function () {
        if (!hasSegments()) {
          openBtn.hidden = true;
          return;
        }
        Prelude.whenNarrationShown(function () {
          released = true;
          openBtn.disabled = false;
        });
      }, function () {
        /* No segments to draw: the button is hidden above. */
      });
    });

    // --- the picture ----------------------------------------------------

    function nowMs() {
      return audio().currentTime * 1000;
    }

    function startedAt(ms) {
      var count = 0;
      for (var i = 0; i < steps.length; i++) {
        if (steps[i] <= ms) count = i + 1;
      }
      return count;
    }

    // `data-drawn-at` on the surface is the time the picture on it was drawn
    // for, which is what a test waits on after a seek.
    // `how` is the renderer's: {still: true} for a picture shown at once,
    // {again: true} for the same picture redrawn, or nothing as a step starts.
    function draw(ms, how) {
      view.picture(ms, how);
      started = startedAt(ms);
      surface.setAttribute("data-drawn-at", String(Math.round(ms)));
    }

    function tick() {
      frame = 0;
      if (!isOpen || audio().paused) return;
      var ms = nowMs();
      // Mid-seek the position is unsettled and the seek draws its own
      // picture, so a frame now would grow a line at a time the recording is
      // about to leave.
      if (!audio().seeking) {
        if (startedAt(ms) !== started) draw(ms);
        else view.grow(ms);
      }
      frame = window.requestAnimationFrame(tick);
    }

    // The paused view at `ms`: a segment that started since the last picture
    // is drawn now, and otherwise the growing lines are brought up to `ms`.
    function pausedAt(ms) {
      if (startedAt(ms) !== started) draw(ms);
      else view.grow(ms);
    }

    // The same, given a time directly rather than read from the recording,
    // so a test can stop the picture at an exact point in a line's draw.
    // It changes only the picture: the recording is not played, paused or
    // moved, and the next frame or seek draws from the recording again.
    Prelude.playViewPausedAt = function (ms) {
      if (isOpen && view) pausedAt(ms);
    };

    function run() {
      if (isOpen && !frame && !audio().paused) {
        frame = window.requestAnimationFrame(tick);
      }
    }

    function stop() {
      if (frame) {
        window.cancelAnimationFrame(frame);
        frame = 0;
      }
      if (view) view.calm();
    }

    function mountOnce() {
      if (view) {
        view.refit();
        return;
      }
      view = adapter.mount(surface, data, card.match.match_id, card.slot,
                           listenerTeam(card.match), {
                             // The controls over the picture, while they show.
                             keepOut: function () {
                               var boxes = [boxOf(closeBtn)];
                               if (!bar.hasAttribute("data-hidden")) boxes.push(boxOf(bar));
                               return boxes;
                             },
                             // The pixels the bar covers along the bottom, so
                             // the pitch and its verge fit above it. Its box
                             // is there whether it shows or has faded out, so
                             // the pitch does not resize each time it hides.
                             below: barHeight,
                           });
      steps = view.steps;
      // The flags are measured as they are drawn, so once the body font has
      // loaded the picture is drawn again, still, with the widths it has.
      if (document.fonts && document.fonts.load) {
        document.fonts.load("11px 'Hanken Grotesk'").then(function () {
          if (isOpen) draw(nowMs(), { again: true });
        }, function () {});
      }
    }

    // The pixels the bar covers along the bottom of the surface.
    function barHeight() {
      var box = boxOf(bar);
      if (!box.h) return 0;
      return Math.max(0, surface.clientHeight - box.y);
    }

    function boxOf(el) {
      var outer = surface.getBoundingClientRect();
      var inner = el.getBoundingClientRect();
      return {
        x: inner.left - outer.left, y: inner.top - outer.top,
        w: inner.width, h: inner.height,
      };
    }

    // --- the bar ----------------------------------------------------------

    function paintBar() {
      var total = card.controls.length();
      var at = audio().currentTime;
      var fraction = total ? Math.max(0, Math.min(1, at / total)) : 0;
      fill.style.width = (fraction * 100) + "%";
      thumb.style.left = (fraction * 100) + "%";
      track.setAttribute("aria-valuemax", total ? total.toFixed(1) : "0");
      track.setAttribute("aria-valuenow", at.toFixed(1));
      var paused = audio().paused;
      playIcon.textContent = paused ? "play_arrow" : "pause";
    }

    function keyboardInBar() {
      var active = document.activeElement;
      if (!active || !bar.contains(active)) return false;
      try {
        return active.matches(":focus-visible");
      } catch (err) {
        return true;
      }
    }

    // The flags keep off the bar only while it shows, so the picture is
    // drawn again when it comes and goes.
    function setBarHidden(hidden) {
      if (bar.hasAttribute("data-hidden") === hidden) return;
      if (hidden) bar.setAttribute("data-hidden", "");
      else bar.removeAttribute("data-hidden");
      if (isOpen && view) draw(nowMs(), { again: true });
    }

    function showBar() {
      setBarHidden(false);
    }

    function armHide() {
      if (hideTimer) {
        window.clearTimeout(hideTimer);
        hideTimer = null;
      }
      if (!isOpen || audio().paused) {
        showBar();
        return;
      }
      hideTimer = window.setTimeout(function () {
        hideTimer = null;
        if (isOpen && !audio().paused && !keyboardInBar()) {
          setBarHidden(true);
        }
      }, HIDE_MS);
    }

    // --- opening and closing ----------------------------------------------

    function others() {
      return Array.prototype.filter.call(document.body.children, function (el) {
        return el !== dialog && el.tagName !== "SCRIPT";
      });
    }

    // --- the shell ---------------------------------------------------------

    function inShell() {
      try {
        return window.parent && window.parent !== window;
      } catch (err) {
        return false;
      }
    }

    function tellShell(opened) {
      if (!inShell()) return;
      try {
        window.parent.postMessage({ type: "prelude:play-view", open: opened },
                                  window.location.origin);
      } catch (err) {
        // A shell that cannot be told keeps its padding, which is safe.
      }
    }

    window.addEventListener("message", function (e) {
      if (e.origin !== window.location.origin || !e.data ||
          e.data.type !== "prelude:safe-area") {
        return;
      }
      ["top", "right", "bottom", "left"].forEach(function (side) {
        var value = Number(e.data[side]) || 0;
        dialog.style.setProperty("--pv-safe-" + side, value + "px");
      });
      if (isOpen && view) view.refit();
    });

    // The view's box is the visible part of the screen: the visual
    // viewport, so a browser's toolbars never cover the pitch, the bar or
    // the close button. Without it the stylesheet's dvh and svh stand in.
    function fit() {
      var seen = window.visualViewport;
      if (!seen) return;
      dialog.style.top = seen.offsetTop + "px";
      dialog.style.left = seen.offsetLeft + "px";
      dialog.style.width = seen.width + "px";
      dialog.style.height = seen.height + "px";
    }

    function unfit() {
      ["top", "left", "width", "height"].forEach(function (side) {
        dialog.style.removeProperty(side);
      });
    }

    if (window.visualViewport) {
      ["resize", "scroll"].forEach(function (name) {
        window.visualViewport.addEventListener(name, function () {
          if (isOpen) fit();
        });
      });
    }

    // The back gesture closes the view: opening adds one history entry,
    // and leaving it closes the view with the recording left as it is.
    // Closing any other way takes the entry away again.
    function ours(state) {
      return !!(state && state.preludePlayView);
    }

    window.addEventListener("popstate", function (e) {
      if (isOpen && pushed && !ours(e.state)) {
        pushed = false;
        close();
      }
    });

    // A refresh with the view open leaves its entry behind, and the view
    // comes back closed. Opening again would push a second entry over it,
    // and the back from there would land on an entry this view reads as its
    // own and close nothing, so the one the refresh left is replaced here.
    try {
      if (ours(window.history.state)) window.history.replaceState(null, "");
    } catch (err) {
      // An engine that refuses leaves the entry, which is what it was.
    }

    function open() {
      if (isOpen || !released || !data || !card) return;
      isOpen = true;
      tellShell(true);
      fit();
      dialog.hidden = false;
      try {
        window.history.pushState({ preludePlayView: true }, "");
        pushed = true;
      } catch (err) {
        // With no entry the back gesture leaves the card, as it did before.
      }
      document.documentElement.classList.add("pv-open-page");
      // The rest of the page is out of reach while the view is up: no focus
      // and no reader moves behind it.
      others().forEach(function (el) { el.inert = true; });
      wentFullscreen = false;
      if (dialog.requestFullscreen) {
        attempt(function () {
          return dialog.requestFullscreen({ navigationUI: "hide" });
        }).then(function (ok) {
          if (!ok) return;
          if (!isOpen) {
            // Closed before full screen arrived, so it is left again.
            if (document.fullscreenElement) {
              attempt(function () { return document.exitFullscreen(); });
            }
            return;
          }
          wentFullscreen = true;
          attempt(function () {
            return screen.orientation && screen.orientation.lock &&
                   screen.orientation.lock("landscape");
          });
        });
      }
      mountOnce();
      draw(nowMs(), { still: true });
      paintBar();
      showBar();
      armHide();
      run();
      closeBtn.focus();
    }

    function close() {
      if (!isOpen) return;
      isOpen = false;
      stop();
      if (hideTimer) {
        window.clearTimeout(hideTimer);
        hideTimer = null;
      }
      var leaving = null;
      wentFullscreen = false;
      attempt(function () {
        return screen.orientation && screen.orientation.unlock &&
               screen.orientation.unlock();
      });
      if (document.fullscreenElement) {
        leaving = attempt(function () { return document.exitFullscreen(); });
      }
      others().forEach(function (el) { el.inert = false; });
      dialog.hidden = true;
      tellShell(false);
      if (view) view.resetZoom();
      document.documentElement.classList.remove("pv-open-page");
      unfit();
      showBar();
      returnFocus();
      if (leaving) leaving.then(returnFocus);
      if (pushed) {
        pushed = false;
        if (ours(window.history.state)) window.history.back();
      }
    }

    // While an element is full screen the engine holds everything outside it
    // out of reach, the button included, and it lets go a frame after full
    // screen has been left. So the focus is given back now, and again on the
    // next frame if it did not take.
    // Only while the focus is still nowhere, or still in the closed view: a
    // fan who has already moved it elsewhere keeps it there.
    function owed() {
      var active = document.activeElement;
      return !isOpen && (!active || active === document.body || dialog.contains(active));
    }

    function returnFocus() {
      if (!owed()) return;
      openBtn.focus();
      if (document.activeElement !== openBtn) {
        window.requestAnimationFrame(function () {
          if (owed()) openBtn.focus();
        });
      }
    }

    openBtn.addEventListener("click", open);
    closeBtn.addEventListener("click", close);

    document.addEventListener("fullscreenchange", function () {
      if (isOpen && wentFullscreen && !document.fullscreenElement) {
        wentFullscreen = false;
        close();
      } else if (!isOpen && !document.fullscreenElement) {
        returnFocus();
      }
    });

    dialog.addEventListener("pointerdown", function () {
      showBar();
      armHide();
    });

    dialog.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
        return;
      }
      showBar();
      armHide();
      if (e.key === "Tab") {
        // Focus stays in the view while it is open.
        var stops = [closeBtn, playBtn, track];
        var at = stops.indexOf(document.activeElement);
        var next = e.shiftKey ? at - 1 : at + 1;
        if (at === -1) next = 0;
        if (next < 0) next = stops.length - 1;
        if (next >= stops.length) next = 0;
        e.preventDefault();
        stops[next].focus();
      }
    });

    bar.addEventListener("focusin", showBar);
    bar.addEventListener("focusout", function () {
      window.setTimeout(armHide, 0);
    });

    // --- the controls -----------------------------------------------------

    playBtn.addEventListener("click", function () {
      card.controls.toggle();
    });

    function seekTo(fraction) {
      card.controls.seek(fraction);
    }

    function fractionAt(e) {
      var rect = track.getBoundingClientRect();
      return rect.width ? Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) : 0;
    }

    track.addEventListener("pointerdown", function (e) {
      scrubPointer = e.pointerId;
      try {
        track.setPointerCapture(e.pointerId);
      } catch (err) {
        // An engine may refuse the capture; the drag then ends at the edge.
      }
      e.preventDefault();
      seekTo(fractionAt(e));
    });

    track.addEventListener("pointermove", function (e) {
      if (scrubPointer === null || e.pointerId !== scrubPointer) return;
      e.preventDefault();
      seekTo(fractionAt(e));
    });

    function endScrub(e) {
      if (scrubPointer === null || e.pointerId !== scrubPointer) return;
      scrubPointer = null;
      try {
        track.releasePointerCapture(e.pointerId);
      } catch (err) {
        // Already released, which is the outcome either way.
      }
    }

    track.addEventListener("pointerup", endScrub);
    track.addEventListener("pointercancel", endScrub);

    track.addEventListener("keydown", function (e) {
      var step = 0;
      if (e.key === "ArrowRight") step = ARROW_SECONDS;
      else if (e.key === "ArrowLeft") step = -ARROW_SECONDS;
      else return;
      var total = card.controls.length();
      if (!total) return;
      e.preventDefault();
      seekTo((audio().currentTime + step) / total);
    });

    // --- zoom --------------------------------------------------------------

    //: A tap moves less than this and lifts within TAP_MS; two taps within
    //: DOUBLE_MS and DOUBLE_PX of each other put the zoom back.
    var TAP_PX = 10;
    var TAP_MS = 300;
    var DOUBLE_MS = 350;
    var DOUBLE_PX = 30;
    var touching = {};
    var pinch = null;
    var drag = null;
    var tap = null;
    var lastTap = null;
    var pending = null;
    var pendingFrame = 0;

    function local(e) {
      var rect = surface.getBoundingClientRect();
      return [e.clientX - rect.left, e.clientY - rect.top];
    }

    function count() {
      return Object.keys(touching).length;
    }

    function two() {
      var ids = Object.keys(touching);
      return [touching[ids[0]], touching[ids[1]]];
    }

    function distance(a, b) {
      return Math.sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]));
    }

    function middle(a, b) {
      return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    }

    // One zoom a frame, the latest asked for.
    function soon(action) {
      pending = action;
      if (pendingFrame) return;
      pendingFrame = window.requestAnimationFrame(function () {
        pendingFrame = 0;
        var next = pending;
        pending = null;
        if (next && isOpen && view) next();
      });
    }

    function startPinch() {
      var both = two();
      var mid = middle(both[0], both[1]);
      pinch = {
        from: distance(both[0], both[1]) || 1, zoom: view.zoom(),
        unit: view.unitAt(mid),
      };
      drag = null;
      tap = null;
    }

    function startDrag(point) {
      drag = { unit: view.unitAt(point) };
    }

    surface.addEventListener("pointerdown", function (e) {
      if (!view) return;
      touching[e.pointerId] = local(e);
      try {
        surface.setPointerCapture(e.pointerId);
      } catch (err) {
        // A pointer the engine does not know is not captured; moves still come.
      }
      if (count() === 1) {
        startDrag(touching[e.pointerId]);
        tap = { id: e.pointerId, at: touching[e.pointerId], t: Date.now() };
      } else if (count() === 2) {
        startPinch();
      }
    });

    surface.addEventListener("pointermove", function (e) {
      if (!(e.pointerId in touching) || !view) return;
      var point = local(e);
      touching[e.pointerId] = point;
      if (tap && tap.id === e.pointerId && distance(point, tap.at) > TAP_PX) tap = null;
      if (pinch && count() >= 2) {
        var both = two();
        var scale = pinch.zoom * distance(both[0], both[1]) / pinch.from;
        var mid = middle(both[0], both[1]);
        var unit = pinch.unit;
        soon(function () { view.zoomTo(scale, unit, mid); });
      } else if (drag && count() === 1 && view.zoom() > 1) {
        var held = drag.unit;
        soon(function () { view.zoomTo(view.zoom(), held, point); });
      }
    });

    function lift(e) {
      if (!(e.pointerId in touching)) return;
      var point = touching[e.pointerId];
      delete touching[e.pointerId];
      try {
        surface.releasePointerCapture(e.pointerId);
      } catch (err) {
        // Already released, which is the outcome either way.
      }
      var now = Date.now();
      if (e.type === "pointerup" && tap && tap.id === e.pointerId && now - tap.t < TAP_MS) {
        if (lastTap && now - lastTap.t < DOUBLE_MS && distance(point, lastTap.at) < DOUBLE_PX) {
          lastTap = null;
          soon(function () { view.resetZoom(); });
        } else {
          lastTap = { t: now, at: point };
        }
      }
      tap = null;
      if (count() === 1) {
        pinch = null;
        startDrag(touching[Object.keys(touching)[0]]);
      } else if (count() === 0) {
        pinch = null;
        drag = null;
      }
    }

    surface.addEventListener("pointerup", lift);
    surface.addEventListener("pointercancel", lift);
    // Safari's own pinch gesture would zoom the page instead of the pitch.
    dialog.addEventListener("gesturestart", function (e) { e.preventDefault(); });

    // --- following the recording ------------------------------------------

    function follow() {
      var element = audio();
      element.addEventListener("play", function () {
        paintBar();
        armHide();
        run();
      });
      element.addEventListener("pause", function () {
        // A paused view shows exactly the segments started by the pause
        // time, whatever the frame rate: a segment that started since the
        // last frame is drawn now, and otherwise a line drawing itself stops
        // where the recording stopped.
        if (isOpen && view) pausedAt(nowMs());
        paintBar();
        stop();
        armHide();
      });
      // A seek draws the picture at the new time, still, every line spoken
      // by it in full. An engine may report the position as the seek lands
      // rather than as it starts, so the settled position is drawn again:
      // `seeking` can carry the position the recording is leaving.
      ["seeking", "seeked"].forEach(function (name) {
        element.addEventListener(name, function () {
          if (!isOpen) return;
          draw(nowMs(), { still: true });
          paintBar();
        });
      });
      ["timeupdate", "durationchange", "ended"].forEach(function (name) {
        element.addEventListener(name, function () {
          if (isOpen) paintBar();
        });
      });
    }

    Prelude.whenCardPlayer(follow);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
