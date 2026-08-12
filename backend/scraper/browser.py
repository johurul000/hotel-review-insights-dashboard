"""Playwright browser session management: stealth flags, optional proxy
round-robin (SCRAPER_PROXIES env var), and human-ish delays between actions.
"""

import itertools
import os
import random
import time

from playwright.sync_api import sync_playwright

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Trims the most obvious automation tells before Booking.com's bot detection
# gets a look at the page.
STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
window.chrome = { runtime: {} };
Object.defineProperty(navigator, 'languages', { get: () => ['en-AU', 'en'] });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
"""

_proxy_cycle = None


def _proxy_pool():
    raw = os.environ.get("SCRAPER_PROXIES", "").strip()
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


def next_proxy():
    """Round-robin over SCRAPER_PROXIES (comma-separated proxy server URLs).
    Returns a Playwright `proxy` dict, or None when unset (off by default)."""
    global _proxy_cycle
    pool = _proxy_pool()
    if not pool:
        return None
    if _proxy_cycle is None:
        _proxy_cycle = itertools.cycle(pool)
    return {"server": next(_proxy_cycle)}


def human_delay(min_s=2.0, max_s=5.0):
    time.sleep(random.uniform(min_s, max_s))


class BrowserSession:
    """Owns one Playwright browser + context + page for a single scrape
    attempt. Use as a context manager so the browser is always closed even
    if the attempt raises."""

    def __init__(self, headless=True):
        self.headless = headless
        self._playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def __enter__(self):
        self._playwright = sync_playwright().start()
        self.browser = self._playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled"],
            proxy=next_proxy(),
        )
        self.context = self.browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 900},
            locale="en-AU",
            timezone_id="Australia/Sydney",
        )
        self.context.add_init_script(STEALTH_INIT_SCRIPT)
        self.page = self.context.new_page()
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if self.context:
                self.context.close()
        finally:
            if self.browser:
                self.browser.close()
            if self._playwright:
                self._playwright.stop()
        return False
