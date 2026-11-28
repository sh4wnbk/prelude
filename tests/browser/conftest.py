"""Fixtures for the browser suite, and the facts it checks the app against.

Every check in this directory drives a real browser over a real server, so it
is slower than the unit suite and it needs a browser installed. It is kept out
of the default run by `norecursedirs` in `pyproject.toml` and is run by naming
it:

    .\\.venv-prelude\\Scripts\\python.exe -m pytest tests/browser

Every test collected here is marked `browser`, so `-m browser` and
`-m "not browser"` both mean what they say inside this path.

**What the expectations come from.** Nothing here writes down which words or
which file a fan should get. The slot rule is `app.api.slot_for`, which is the
Python copy of `Prelude.slotFor`, and the words and the files come from
`app/web/narrations.json` and `hero.audio` in `app/web/matches.json`. So a
check reads what the browser resolved and compares it with what those three
answer. A rule changed in one language and not the other fails here as well as
in `tests/test_api.py`.

**Storage.** `prelude.listener.<match>` and `prelude.name` are session values
and `prelude.narrator` is a standing one in localStorage, which is why the
narrator survives a closed tab. The fixtures write them through the page the
way the app does, from a URL on the same origin, and `fresh` is a context with
neither.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
WEB = ROOT / "app" / "web"

sys.path.insert(0, str(ROOT))

from tests.browser import server as local_server   # noqa: E402

#: The phone the screens are designed for, which every HANDOFF browser run
#: used: 390 by 844.
VIEWPORT = {"width": 390, "height": 844}

#: The answers to "Who are you with", and the narrator states a fan can be in.
#: `None` is a fan who has chosen no narrator, which is how the app ships.
LISTENERS = ("team_a", "team_b", "neutral")
NARRATORS = (None, "storyteller", "buddy")

#: The screens that are about one match, so reaching one with no match chosen
#: sends the fan to the list. The same five `MATCH_REQUIRED` names in
#: `app/web/match-content.js`.
MATCH_REQUIRED = (
    "prelude_02_live_seated.html",
    "prelude_03_moment_card.html",
    "prelude_04_moments.html",
    "prelude_06_ticket.html",
    "prelude_07_profile.html",
)

PICKER = "prelude_01_picker.html"
SCANNER = "prelude_05_scan.html"
MOMENT_CARD = "prelude_03_moment_card.html"
MOMENTS = "prelude_04_moments.html"
LIVE = "prelude_02_live_seated.html"
PROFILE = "prelude_07_profile.html"

ALL_SCREENS = tuple(sorted(path.name for path in WEB.glob("prelude_*.html")))

#: There used to be one 404 a load was allowed: `/favicon.ico`, which a
#: browser asks for on its own when a page declares no icon. Task 32 gave the
#: app a mark, and every screen declares it, so the browser stops guessing and
#: nothing 404s at all. The allowance is gone and `unexpected_404s` is every
#: 404 there was.
EXPECTED_404 = None

#: The screens used to load Tailwind from `cdn.tailwindcss.com` and their
#: fonts from Google, and this was the list of hosts a failure was not counted
#: against: the suite serves `app/web/` and not those, so a blocked CDN was not
#: the screens being broken. Task 30 recorded the allowance under "Found, not
#: fixed", because a run without those hosts still failed.
#:
#: Task 32 compiled the stylesheet into `app/web/tailwind.css` and put the font
#: files in `app/web/assets/fonts/`, so there is nothing left to allow. The
#: list is now the opposite thing: `Fan.offsite` collects every request that
#: left this suite's own origin, and `test_every_screen.py` asserts there are
#: none. A screen that reaches for a CDN again fails rather than being
#: forgiven.
def offsite_url(url, origin):
    """True when `url` is not served by the suite's own server."""
    if not url:
        return False
    if url.startswith(("data:", "blob:", "about:")):
        return False
    return not url.startswith(origin)


#: Predicates for `wait_for_function`, written to answer false rather than
#: throw. `wait_for_function` tries a false predicate again on the next frame
#: and gives up at once on one that throws, and every one of these runs while
#: the page may still be navigating: `document.documentElement` is null then,
#: and the elements are not there yet. The first CI run failed 38 checks on
#: exactly that, on a runner faster than the machine they were written on.
RENDERED = (
    "() => !!document.documentElement && "
    "document.documentElement.hasAttribute('data-match-rendered')"
)

PLAY_OFFERED = (
    "() => { const b = document.getElementById('playBtn'); "
    "return !!b && !b.disabled; }"
)


def track_reads(attribute, comparison):
    """A null-safe predicate about one of the scrubber's aria values.

    `comparison` is written against `v`, the number the attribute holds, for
    example `track_reads("valuenow", "v > 1.2")`.
    """
    return (
        "() => { const t = document.getElementById('scrubTrack'); "
        "if (!t) return false; "
        "const v = Number(t.getAttribute('aria-" + attribute + "')); "
        "return " + comparison + "; }"
    )


def claims_line(count):
    """The count as the card says it, which `claimsLine` in the renderer
    builds. Written here so a check compares a sentence with a sentence, and
    so a change to the wording in one language fails against the other."""
    return "%d %s checked against the play data" % (
        count, "claim" if count == 1 else "claims",
    )


def pytest_collection_modifyitems(items):
    """Mark everything here `browser`, so the mark and the path agree."""
    for item in items:
        item.add_marker(pytest.mark.browser)


@pytest.fixture(scope="session")
def matches():
    doc = json.loads((WEB / "matches.json").read_text(encoding="utf-8"))
    return {entry["match_id"]: entry for entry in doc["matches"]}


@pytest.fixture(scope="session")
def narrations():
    doc = json.loads((WEB / "narrations.json").read_text(encoding="utf-8"))
    return doc["narrations"]


@pytest.fixture(scope="session")
def narrators():
    doc = json.loads((WEB / "narrators.json").read_text(encoding="utf-8"))
    return doc["narrators"]


@pytest.fixture(scope="session")
def match_ids(matches):
    return tuple(sorted(matches))


@pytest.fixture(scope="session")
def slot_rule():
    """`app.api.slot_for`, the Python copy of the rule the browser applies."""
    from app.api import slot_for

    return slot_for


@pytest.fixture(scope="session")
def expected(matches, narrations, slot_rule):
    """What a fan should get, by (match, listener, narrator).

    The slot from the rule, the words from `narrations.json`, the count from
    the verdict recorded beside those words and the file from `hero.audio`,
    which is the three sources the app reads and none of them written down
    here. `claims_line` is the one sentence the renderer builds out of the
    count, and it is assembled here from the recorded number rather than read
    off the screen.
    """

    def answer(match_id, listener, narrator=None):
        hero = matches[match_id]["hero"]
        slot = slot_rule(hero["voice_for"], listener, narrator)
        assert slot, (match_id, listener, narrator)
        frozen = narrations[str(match_id)]["slots"][slot]
        return {
            "slot": slot,
            "text": frozen["text"],
            "claims": frozen["check"]["claims_checked"],
            "claims_line": claims_line(frozen["check"]["claims_checked"]),
            "file": hero["audio"][slot],
        }

    return answer


@pytest.fixture(scope="session")
def web_server():
    """One server for the whole run, serving the working tree's `app/web/`."""
    running = local_server.serve(WEB)
    yield running
    running.shutdown()
    running.server_close()


@pytest.fixture
def plan(web_server):
    """The server's answering plan, emptied before and after each test."""
    web_server.plan.clear()
    yield web_server.plan
    web_server.plan.clear()


@pytest.fixture(scope="session")
def playwright_driver():
    """One Playwright driver for the run, which every browser is launched
    from: the sync API allows one per thread."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:   # pragma: no cover - only without the dev group
        pytest.skip("playwright is not installed; it is in the dev group")
    driver = sync_playwright().start()
    yield driver
    driver.stop()


def launch(driver, engine):
    """A headless browser of one engine, or a skip that says what is missing.

    Playwright is in the dev group, so `uv sync` installs the package; the
    browsers themselves are a separate download (`playwright install chromium
    webkit`) and a machine without one should say so rather than fail as
    though the app were broken.
    """
    try:
        return getattr(driver, engine).launch()
    except Exception as error:   # pragma: no cover - only without the browser
        pytest.skip(
            "%s is not installed for playwright. Run "
            "'python -m playwright install %s'. (%s)" % (engine, engine, error)
        )


@pytest.fixture(scope="session")
def playwright_browser(playwright_driver):
    """Headless Chromium, which every file in this suite drives."""
    browser = launch(playwright_driver, "chromium")
    yield browser
    browser.close()


@pytest.fixture(scope="session")
def webkit_browser(playwright_driver):
    """Headless WebKit, Safari's engine, which `test_the_play_view.py` drives
    as well as Chromium. With `is_mobile` it offers no full screen and no
    orientation lock, as an iPhone does not."""
    browser = launch(playwright_driver, "webkit")
    yield browser
    browser.close()


#: Records the file of every audio element a page builds, in order, so a test
#: can see which recording the player loaded without reaching into a closure.
#: A real element comes back, so the player behaves exactly as it does without
#: this, the Web Audio analyser included. Installed once per tab in `Fan`,
#: because adding it twice would wrap the wrapper and count every element
#: twice.
AUDIO_SHIM = """
window.__preludeAudio = [];
(function () {
  const Real = window.Audio;
  function Shim(src) {
    const element = src === undefined ? new Real() : new Real(src);
    window.__preludeAudio.push(element.getAttribute('src'));
    return element;
  }
  Shim.prototype = Real.prototype;
  window.Audio = Shim;
})();
"""


class Fan:
    """One browser context: one tab's worth of a fan, and its storage.

    A context is what a tab's storage belongs to, so closing one and opening
    another is a fan closing the tab and coming back: `sessionStorage` goes
    and `localStorage` stays. `reopen` is that, and it is how the narrator's
    outliving the tab is checked.
    """

    def __init__(self, browser, server):
        self.browser = browser
        self.server = server
        self.context = None
        self.page = None
        self.errors = []
        self.console = []
        self.requests_404 = []
        #: Every request that left this suite's origin, asserted on rather
        #: than forgiven: the screens carry their own stylesheet and their own
        #: fonts, so this is empty.
        self.offsite = []
        self.open()

    def open(self):
        self.context = self.browser.new_context(
            viewport=VIEWPORT, has_touch=True, is_mobile=True,
            device_scale_factor=3,
        )
        self.context.add_init_script(AUDIO_SHIM)
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("console", self.note_console)
        self.page.on("response", self.note_response)
        self.page.on("request", self.note_request)

    def reopen(self):
        """Close the tab and open a new one, keeping what localStorage holds."""
        state = self.context.storage_state()
        self.context.close()
        self.context = self.browser.new_context(
            viewport=VIEWPORT, has_touch=True, is_mobile=True,
            device_scale_factor=3, storage_state=state,
        )
        self.context.add_init_script(AUDIO_SHIM)
        self.page = self.context.new_page()
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        return self.page

    def goto(self, screen, **query):
        self.page.goto(self.server.url(screen, **query), wait_until="commit")
        return self.page

    def visit(self, screen, **query):
        """Open a screen and wait for the match to be rendered."""
        self.goto(screen, **query)
        self.page.wait_for_function(RENDERED)
        return self.page

    def remember(self, match_id=None, listener=None, name=None, narrator=None):
        """Write the fan's answers, from a page on the server's own origin.

        The picker is the page used for it, because it needs no match and
        renders nothing, so nothing is painted on the way past.
        """
        self.goto(PICKER)
        self.page.wait_for_load_state("domcontentloaded")
        self.page.evaluate(
            """([matchId, listener, name, narrator]) => {
                 if (listener) {
                   sessionStorage.setItem('prelude.listener.' + matchId, listener);
                 }
                 if (name) sessionStorage.setItem('prelude.name', name);
                 if (narrator) localStorage.setItem('prelude.narrator', narrator);
               }""",
            [match_id, listener, name, narrator],
        )
        return self

    def note_request(self, request):
        if offsite_url(request.url, self.server.base):
            self.offsite.append(request.url)

    def note_console(self, message):
        if message.type != "error":
            return
        self.console.append((message.type, message.text))

    def note_response(self, response):
        if response.status != 404:
            return
        self.requests_404.append(response.url)

    def audio_loaded(self):
        """The files the page's audio elements were built with, in order."""
        return self.page.evaluate("() => window.__preludeAudio")

    def unexpected_404s(self):
        if EXPECTED_404 is None:
            return list(self.requests_404)
        return [url for url in self.requests_404 if EXPECTED_404 not in url]

    def close(self):
        self.context.close()


@pytest.fixture
def fan(playwright_browser, web_server, plan):
    """A fan with nothing stored. `plan` is asked for so it is cleared first."""
    one = Fan(playwright_browser, web_server)
    yield one
    one.close()


# The card's three elements, read together, because the rule they are held to
# is about all of them at once: the words, the label over them and the count
# of the claims the label stands on.
CARD_STATE = """() => {
  const words = document.querySelector('[data-field="hero_narration"]');
  const label = document.querySelector('[data-field="hero_label"]');
  const claims = document.querySelector('[data-field="hero_claims"]');
  const block = document.querySelector('[data-field="hero_narration_block"]');
  const play = document.getElementById('playBtn');
  return {
    text: words ? words.textContent : null,
    wordsShown: words ? getComputedStyle(words).display !== 'none' : false,
    labelShown: label ? getComputedStyle(label).display !== 'none' : false,
    claims: claims ? claims.textContent : null,
    claimsShown: claims ? getComputedStyle(claims).display !== 'none' : false,
    blockHeight: block ? Math.round(block.getBoundingClientRect().height) : null,
    playDisabled: play ? play.disabled : null,
    header: (document.querySelector('[data-field="hero_header"]') || {}).textContent,
  };
}"""

#: Installed before any of the page's own scripts run, so every state the card
#: passes through is recorded rather than sampled. Task 29 found the states
#: that matter are the ones between two frames.
WATCH_THE_CARD = """
window.__preludeFrames = [];
(function () {
  function read() {
    const words = document.querySelector('[data-field="hero_narration"]');
    const label = document.querySelector('[data-field="hero_label"]');
    const claims = document.querySelector('[data-field="hero_claims"]');
    const play = document.getElementById('playBtn');
    if (!words) return;
    window.__preludeFrames.push({
      text: words.textContent,
      wordsShown: getComputedStyle(words).display !== 'none',
      labelShown: label ? getComputedStyle(label).display !== 'none' : false,
      claims: claims ? claims.textContent : null,
      claimsShown: claims ? getComputedStyle(claims).display !== 'none' : false,
      playDisabled: play ? play.disabled : null,
    });
  }
  const observer = new MutationObserver(read);
  document.addEventListener('DOMContentLoaded', function () {
    read();
    observer.observe(document.documentElement, {
      subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ['style', 'disabled'],
    });
  });
})();
"""
