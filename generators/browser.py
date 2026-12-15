"""Playwright driver with three action styles, shared by scripted browser bots and LLM agents.

  instant  - page.fill / page.click: no keystrokes, pointer jumps straight to element centres
  jitter   - fixed-ish random delays, key-by-key typing at near-uniform speed, small click offsets
  mimic    - hard mode: curved multi-step mouse paths, log-normal key timing, reading pauses,
             webdriver flag hidden and a normal user-agent
"""
from __future__ import annotations
import math, random, time
from contextlib import contextmanager
from playwright.sync_api import sync_playwright, Page
from common.config import BANK_URL, BANK_HOST

REAL_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/131.0.0.0 Safari/537.36")
STEALTH_JS = """Object.defineProperty(navigator,'webdriver',{get:()=>false});
Object.defineProperty(navigator,'plugins',{get:()=>[1,2,3]});
Object.defineProperty(navigator,'languages',{get:()=>['en-IN','en']});"""


def _launch(pw, headless: bool):
    """Bundled Chromium; for a visible demo window fall back to installed Edge/Chrome, which some
    Windows security policies allow when they block Playwright's unsigned chrome.exe."""
    try:
        return pw.chromium.launch(headless=headless)
    except Exception:
        if headless:
            # the separate headless-shell binary can be briefly locked (e.g. by an antivirus scan):
            # retry once, then fall back to the full Chromium build in headless mode
            time.sleep(2)
            try:
                return pw.chromium.launch(headless=True)
            except Exception:
                return pw.chromium.launch(headless=True, channel="chromium")
        for channel in ("msedge", "chrome"):
            try:
                return pw.chromium.launch(headless=False, channel=channel)
            except Exception:
                continue
        raise


@contextmanager
def browser_session(session_id: str, style: str, mandate: str | None = None, headless: bool = True, seed: int = 0):
    with sync_playwright() as pw:
        b = _launch(pw, headless)
        kw = {"viewport": {"width": random.Random(seed).choice([1280, 1366, 1440, 1536]), "height": 800}}
        if style == "mimic":
            kw["user_agent"] = REAL_UA
        ctx = b.new_context(**kw)
        if style == "mimic":
            ctx.add_init_script(STEALTH_JS)
        if mandate:
            ctx.set_extra_http_headers({"X-Agent-Mandate": mandate})
        ctx.add_cookies([{"name": "ap_sid", "value": session_id, "domain": BANK_HOST, "path": "/"}])
        page = ctx.new_page()
        try:
            yield Driver(page, style, random.Random(seed))
        finally:
            ctx.close()
            b.close()


class Driver:
    def __init__(self, page: Page, style: str, rng: random.Random):
        self.page, self.style, self.rng = page, style, rng
        self.mx, self.my = rng.uniform(100, 600), rng.uniform(100, 500)

    # -- navigation ----------------------------------------------------------
    def goto(self, path: str):
        self.page.goto(BANK_URL + path if path.startswith("/") else path)
        self._settle()

    def _settle(self):
        self.page.wait_for_load_state("domcontentloaded")
        if self.style == "mimic":
            time.sleep(self.rng.uniform(0.8, 2.5))         # "reading"
        elif self.style == "jitter":
            time.sleep(self.rng.uniform(0.2, 0.6))

    # -- pointer -------------------------------------------------------------
    def _move_to(self, x: float, y: float):
        if self.style == "mimic":
            # cubic bezier with random control points, ease-in-out, slight overshoot noise
            x0, y0 = self.mx, self.my
            c1 = (x0 + (x - x0) * self.rng.uniform(0.2, 0.4) + self.rng.uniform(-80, 80),
                  y0 + (y - y0) * self.rng.uniform(0.2, 0.4) + self.rng.uniform(-80, 80))
            c2 = (x0 + (x - x0) * self.rng.uniform(0.6, 0.8) + self.rng.uniform(-50, 50),
                  y0 + (y - y0) * self.rng.uniform(0.6, 0.8) + self.rng.uniform(-50, 50))
            n = max(12, int(math.dist((x0, y0), (x, y)) / 18))
            for i in range(1, n + 1):
                t = i / n
                t = t * t * (3 - 2 * t)
                bx = (1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * c1[0] + 3 * (1 - t) * t ** 2 * c2[0] + t ** 3 * x
                by = (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * c1[1] + 3 * (1 - t) * t ** 2 * c2[1] + t ** 3 * y
                self.page.mouse.move(bx + self.rng.gauss(0, 0.8), by + self.rng.gauss(0, 0.8))
                time.sleep(self.rng.uniform(0.006, 0.018))
        elif self.style == "jitter":
            self.page.mouse.move(x, y, steps=4)
        self.mx, self.my = x, y

    def click(self, selector: str):
        loc = self.page.locator(selector).first
        loc.scroll_into_view_if_needed()
        if self.style == "instant":
            loc.click()
        else:
            bb = loc.bounding_box()
            ox = self.rng.uniform(-0.3, 0.3) * bb["width"] if self.style == "mimic" else self.rng.uniform(-3, 3)
            oy = self.rng.uniform(-0.25, 0.25) * bb["height"] if self.style == "mimic" else self.rng.uniform(-2, 2)
            x, y = bb["x"] + bb["width"] / 2 + ox, bb["y"] + bb["height"] / 2 + oy
            self._move_to(x, y)
            if self.style == "mimic":
                time.sleep(self.rng.uniform(0.05, 0.25))
            self.page.mouse.down()
            time.sleep(self.rng.uniform(0.04, 0.12) if self.style == "mimic" else 0.01)
            self.page.mouse.up()
        self._after_action()

    def type(self, selector: str, text: str):
        if self.style == "instant":
            self.page.locator(selector).first.fill(text)
        else:
            self.click(selector)
            for ch in text:
                if self.style == "mimic":
                    self.page.keyboard.down(ch if len(ch) == 1 and ch.isalnum() else ch)
                    time.sleep(max(0.03, self.rng.lognormvariate(math.log(0.09), 0.35)))
                    self.page.keyboard.up(ch if len(ch) == 1 and ch.isalnum() else ch)
                    time.sleep(max(0.02, self.rng.lognormvariate(math.log(0.12), 0.6)))
                else:
                    self.page.keyboard.type(ch, delay=self.rng.uniform(25, 45))
        self._after_action()

    def select(self, selector: str, value: str):
        if self.style != "instant":
            self.click(selector)
        self.page.select_option(selector, value)
        self._after_action()

    def submit(self, selector: str):
        """Click a submit button and wait for the next page."""
        with self.page.expect_navigation(wait_until="domcontentloaded"):
            self.click(selector)
        self._settle()

    def _after_action(self):
        if self.style == "mimic":
            time.sleep(self.rng.uniform(0.15, 0.9))
        elif self.style == "jitter":
            time.sleep(self.rng.uniform(0.05, 0.25))

    def text(self) -> str:
        return self.page.inner_text("body")
