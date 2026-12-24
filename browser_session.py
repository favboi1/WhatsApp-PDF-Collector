from __future__ import annotations

from pathlib import Path

from playwright.sync_api import BrowserContext, Page, Playwright, TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from config import BROWSER_PROFILE_DIR, DOWNLOAD_DIR, ensure_directories


class WhatsAppBrowserSession:
    """Own a dedicated local Chrome profile for manual WhatsApp authentication."""

    def __init__(self, profile_dir: Path = BROWSER_PROFILE_DIR) -> None:
        self.profile_dir = profile_dir
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    @property
    def page(self) -> Page | None:
        return self._page

    @property
    def connected(self) -> bool:
        return self._context is not None and self._page is not None and not self._page.is_closed()

    def is_authenticated(self) -> bool:
        if not self.connected or self._page is None:
            return False
        try:
            visible_text = self._page.locator("body").inner_text(timeout=2_000)
        except PlaywrightError:
            return False
        return "Search or start a new chat" in visible_text

    def connect(self) -> Page:
        if self.connected:
            return self._page  # type: ignore[return-value]

        ensure_directories()
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()
        try:
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir),
                channel="chrome",
                headless=False,
                accept_downloads=True,
                downloads_path=str(DOWNLOAD_DIR),
                args=["--no-first-run", "--disable-default-apps"],
            )
            self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
            try:
                self._page.goto("https://web.whatsapp.com/", wait_until="domcontentloaded", timeout=60_000)
            except PlaywrightTimeoutError:
                if not self._page.url.startswith("https://web.whatsapp.com/"):
                    raise
            return self._page
        except PlaywrightError as exc:
            self.close()
            raise RuntimeError(
                "Could not open WhatsApp Web in Chrome. Close any Chrome window using this "
                "project profile, check your internet connection, and try again."
            ) from exc

    def close(self) -> None:
        if self._context is not None:
            self._context.close()
            self._context = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
        self._page = None