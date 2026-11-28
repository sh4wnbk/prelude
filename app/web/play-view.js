/* The play view: the bird's-eye picture of the play, full screen, on the
 * moment card.
 *
 * **The button.** `#playViewOpen` sits in the corner of the card's narration
 * player and ships disabled. It is released in the same step that reveals
 * the narration and offers the play button (`Prelude.whenNarrationShown`),
 * once the card has a recording and `play_segments.json` has segments for its
 * slot; it waits for the segments if they land later. A slot with no
 * segments has no button: it is hidden. A segments file that fails leaves the
 * button disabled, as the play button is left when the narration fails.
 *
 * **One playback.** The view has no audio of its own. It is handed the card's
 * player through `Prelude.whenCardPlayer` (app/web/narration-player.js): its
 * play button goes through the card's own play handler and its scrubber
 * seeks through the card's own seek, so the card follows the view and the
 * view follows the card. Opening and closing never play, pause or seek.
 *
 * **The picture.** On opening, `picture(currentTime)` is drawn at once and
 * still, with no pulse. While the recording plays, it is drawn again as each
 * segment starts, which is when a pulse grows. A pause stops that and takes
 * away a pulse still growing; a seek draws the picture at the new time,
 * still. Under prefers-reduced-motion the renderer draws no pulse, so the
 * picture only ever jumps.
 *
 * **The screen.** The view asks for full screen and then for landscape, each
 * in its own try and catch, which is what an Android phone gives. Where
 * either is missing, as on an iPhone, play-view.css turns the view's content
 * 90 degrees in a portrait viewport and leaves it alone in a landscape one.
 * Leaving full screen from outside, by the back gesture or Escape, closes the
 * view.
 *
 * **The bar.** Play and pause and the scrubber, at the bottom. While the
 * recording plays it hides 2 s after the last tap and a tap brings it back;
 * it never hides while paused or while a control in it has keyboard focus.
 * The collapse icon closes the view, so does Escape, and closing gives focus
 * back to the button that opened it. The recording goes on playing.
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

    var loading = adapter.load("", VERSION).then(function (both) {
      data = both;
      return both;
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
        /* No segments to draw, so the button stays as it ships: disabled. */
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
    function draw(ms, still) {
      view.picture(ms, { still: still });
      started = startedAt(ms);
      surface.setAttribute("data-drawn-at", String(Math.round(ms)));
    }

    function tick() {
      frame = 0;
      if (!isOpen || audio().paused) return;
      var ms = nowMs();
      if (startedAt(ms) !== started) draw(ms, false);
      frame = window.requestAnimationFrame(tick);
    }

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
                             below: function () { return bar.offsetHeight; },
                             keepOut: function () {
                               return [{
                                 x: closeBtn.offsetLeft, y: closeBtn.offsetTop,
                                 w: closeBtn.offsetWidth, h: closeBtn.offsetHeight,
                               }];
                             },
                           });
      steps = view.steps;
      // The flags are measured as they are drawn, so once the body font has
      // loaded the picture is drawn again, still, with the widths it has.
      if (document.fonts && document.fonts.load) {
        document.fonts.load("11px 'Hanken Grotesk'").then(function () {
          if (isOpen) draw(nowMs(), true);
        }, function () {});
      }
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

    function showBar() {
      bar.removeAttribute("data-hidden");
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
          bar.setAttribute("data-hidden", "");
        }
      }, HIDE_MS);
    }

    // --- opening and closing ----------------------------------------------

    function others() {
      return Array.prototype.filter.call(document.body.children, function (el) {
        return el !== dialog && el.tagName !== "SCRIPT";
      });
    }

    function open() {
      if (isOpen || !released || !data || !card) return;
      isOpen = true;
      dialog.hidden = false;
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
      draw(nowMs(), true);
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
      if (wentFullscreen) {
        wentFullscreen = false;
        attempt(function () {
          return screen.orientation && screen.orientation.unlock &&
                 screen.orientation.unlock();
        });
        if (document.fullscreenElement) {
          leaving = attempt(function () { return document.exitFullscreen(); });
        }
      }
      others().forEach(function (el) { el.inert = false; });
      dialog.hidden = true;
      document.documentElement.classList.remove("pv-open-page");
      showBar();
      returnFocus();
      if (leaving) leaving.then(returnFocus);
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

    window.addEventListener("resize", function () {
      if (isOpen && view) view.refit();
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
      // The track's own frame: in a rotated view the finger's position is
      // turned back into it, so a drag along the bar scrubs along the bar.
      var rect = track.getBoundingClientRect();
      var rotated = rect.height > rect.width;
      var along = rotated ? e.clientY - rect.top : e.clientX - rect.left;
      var length = rotated ? rect.height : rect.width;
      return length ? Math.max(0, Math.min(1, along / length)) : 0;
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

    // --- following the recording ------------------------------------------

    function follow() {
      var element = audio();
      element.addEventListener("play", function () {
        paintBar();
        armHide();
        run();
      });
      element.addEventListener("pause", function () {
        paintBar();
        stop();
        armHide();
      });
      element.addEventListener("seeking", function () {
        if (!isOpen) return;
        draw(nowMs(), true);
        paintBar();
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
