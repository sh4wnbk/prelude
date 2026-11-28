r"""Draw the bird's-eye review renders into `docs/images/birdseye/`.

Eight PNGs of the picture alone at 844 by 390, the phone on its side: each
slot's finished picture, at its last segment's `start_ms`; 1986
`storyteller_neutral` at the start of "Butcher", which shows the current
segment at full opacity over the earlier ones dimmed; and 2022
`storyteller_neutral` at the start of "set up Di María", where Di María's
flag first appears. They are taken on `tests/browser/pages/birdseye.html`,
served from a temporary directory beside copies of `app/web/birdseye.js`,
`app/web/birdseye-football.js` and the two files they read, exactly as
`tests/browser/test_birdseye.py` serves it. Each listener is the slot's own
`listener_side` from `app/web/narrations.json`.

Then two PNGs of the play view on the moment card, served from `app/web/`
itself: a neutral fan with no narrator, so 1986 `storyteller_neutral`, with
the recording playing from the start of "Butcher" and the view opened on it,
once at 844 by 390, where the pitch runs left to right, and once at 390 by
844, where it runs top to bottom.

Reduced motion is on throughout, so no pulse is caught half grown.

Run it:

    .\.venv-prelude\Scripts\python.exe scripts\render_birdseye.py
    .\.venv-prelude\Scripts\python.exe scripts\render_birdseye.py --out DIR

It prints one line per file. Reaches nothing outside the repo; never run by
CI or a test.
"""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.browser import server  # noqa: E402

WEB = ROOT / "app" / "web"
PAGE = ROOT / "tests" / "browser" / "pages" / "birdseye.html"
SERVED = (
    "birdseye.js",
    "birdseye-football.js",
    "play_segments.json",
    "segment_timings.json",
)
VIEWPORT = {"width": 844, "height": 390}
PORTRAIT = {"width": 390, "height": 844}
PLAY_VIEW_MATCH = "3750191"
PLAY_VIEW_SLOT = "storyteller_neutral"
PLAY_VIEW_AT = "Butcher"
_DEFAULT_OUT = ROOT / "docs" / "images" / "birdseye"


def wanted() -> list[tuple[str, str, int, str]]:
    """(match, slot, ms, file name) for each render."""
    segments = json.loads((WEB / "play_segments.json").read_text(encoding="utf-8"))
    timings = json.loads((WEB / "segment_timings.json").read_text(encoding="utf-8"))
    out = []
    for match_id, match in segments["matches"].items():
        for slot in match["slots"]:
            timed = timings["matches"][match_id][slot]["segments"]
            out.append((match_id, slot, timed[-1]["start_ms"], f"{match_id}_{slot}.png"))
    for match_id, said, name in (
        ("3750191", "Butcher", "3750191_storyteller_neutral_at_butcher.png"),
        ("3869685", "set up Di María",
         "3869685_storyteller_neutral_at_set_up_di_maria.png"),
    ):
        timed = timings["matches"][match_id]["storyteller_neutral"]["segments"]
        found = [one["start_ms"] for one in timed if one["said"] == said]
        if len(found) != 1:
            raise SystemExit(f"expected one {said!r} segment, found {len(found)}")
        out.append((match_id, "storyteller_neutral", found[0], name))
    return out


def play_view_at() -> int:
    """The `start_ms` of the segment the play view renders are taken at."""
    timings = json.loads((WEB / "segment_timings.json").read_text(encoding="utf-8"))
    timed = timings["matches"][PLAY_VIEW_MATCH][PLAY_VIEW_SLOT]["segments"]
    found = [one["start_ms"] for one in timed if one["said"] == PLAY_VIEW_AT]
    if len(found) != 1:
        raise SystemExit(f"expected one {PLAY_VIEW_AT!r} segment, found {len(found)}")
    return found[0]


def render_play_view(browser, running, out: Path) -> None:
    """The play view opened mid-play, at both sizes, on the real card."""
    ms = play_view_at()
    for viewport in (VIEWPORT, PORTRAIT):
        name = (f"play_view_{PLAY_VIEW_MATCH}_{PLAY_VIEW_SLOT}_"
                f"{viewport['width']}x{viewport['height']}.png")
        context = browser.new_context(
            viewport=viewport, has_touch=True, is_mobile=True,
            device_scale_factor=2, reduced_motion="reduce",
        )
        page = context.new_page()
        page.goto(running.url("prelude_01_picker.html"), wait_until="domcontentloaded")
        page.evaluate(
            "(m) => sessionStorage.setItem('prelude.listener.' + m, 'neutral')",
            PLAY_VIEW_MATCH,
        )
        page.goto(running.url("prelude_03_moment_card.html", match=PLAY_VIEW_MATCH))
        page.wait_for_function(
            "() => { const b = document.getElementById('playViewOpen'); "
            "const t = document.getElementById('scrubTrack'); "
            "return !!b && !b.disabled && Number(t.getAttribute('aria-valuemax')) > 0; }"
        )
        page.click("#playBtn")
        page.evaluate(
            """(ms) => new Promise((done) => Prelude.whenCardPlayer((card) => {
                 card.controls.seek((ms + 5) / 1000 / card.controls.length());
                 done(card.slot);
               }))""",
            ms,
        )
        page.click("#playViewOpen")
        page.wait_for_function(
            "(ms) => Number(document.getElementById('playViewSurface')"
            ".getAttribute('data-drawn-at')) >= ms",
            arg=ms,
        )
        state = page.evaluate(
            """() => new Promise((done) => Prelude.whenCardPlayer((card) => done({
                 slot: card.slot, paused: card.controls.audio.paused,
                 drawnAt: document.getElementById('playViewSurface')
                   .getAttribute('data-drawn-at'),
                 flags: document.querySelectorAll('#playViewSurface [data-flag]').length,
                 orientation: document.getElementById('playViewSurface')
                   .getAttribute('data-orientation'),
               })))"""
        )
        page.screenshot(path=str(out / name))
        print(
            f"{name}: {state['slot']}, playing {not state['paused']}, drawn at "
            f"{state['drawnAt']} ms ({PLAY_VIEW_AT!r} starts at {ms}), "
            f"{state['flags']} flags, pitch {state['orientation']}"
        )
        context.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=_DEFAULT_OUT)
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    narrations = json.loads((WEB / "narrations.json").read_text(encoding="utf-8"))[
        "narrations"
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp())
    try:
        shutil.copy(PAGE, root / "index.html")
        for name in SERVED:
            shutil.copy(WEB / name, root / name)
        running = server.serve(root)
        try:
            with sync_playwright() as driver:
                browser = driver.chromium.launch()
                for match_id, slot, ms, name in wanted():
                    context = browser.new_context(
                        viewport=VIEWPORT, reduced_motion="reduce"
                    )
                    page = context.new_page()
                    listener = narrations[match_id]["slots"][slot]["listener_side"]
                    page.goto(running.url(
                        "index.html", match=match_id, slot=slot, listener=listener
                    ))
                    page.wait_for_function(
                        "() => document.documentElement.hasAttribute('data-mounted')"
                    )
                    answer = page.evaluate("(ms) => window.__view.picture(ms)", ms)
                    page.screenshot(path=str(args.out / name))
                    print(
                        f"{name}: {ms} ms, segment {answer['current']}, "
                        f"{len(answer['drawn'])} marks, listener {listener}"
                    )
                    context.close()
                app = server.serve(WEB)
                try:
                    render_play_view(browser, app, args.out)
                finally:
                    app.shutdown()
                    app.server_close()
                browser.close()
        finally:
            running.shutdown()
            running.server_close()
    finally:
        shutil.rmtree(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
