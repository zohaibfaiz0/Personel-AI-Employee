"""Browser automation utility using Playwright.

Provides a managed browser context for social media automation.
Handles browser lifecycle, screenshots, and common patterns.
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import BrowserContext, Page, Playwright

logger = logging.getLogger(__name__)


class BrowserAutomation:
    """Browser automation utility using Playwright.

    Provides a managed browser context for social media automation.
    Handles browser lifecycle, screenshots, and common patterns.

    Attributes:
        headless: Whether to run in headless mode.
        screenshot_dir: Directory for saving screenshots.
        timeout: Default timeout for page operations (ms).
        user_data_dir: Directory for persistent browser sessions.
    """

    def __init__(
        self,
        headless: bool = True,
        screenshot_dir: Path | None = None,
        timeout: int = 30000,
        user_data_dir: Path | None = None,
    ) -> None:
        """Initialize the BrowserAutomation instance.

        Args:
            headless: Whether to run in headless mode (default: True).
            screenshot_dir: Directory for screenshots. Defaults to
                vault/Logs/screenshots/ if VAULT_PATH is set, else /tmp.
            timeout: Default timeout for page operations in milliseconds.
            user_data_dir: Directory for persistent browser sessions.
                When set, cookies and sessions persist between runs.
        """
        self.headless = headless
        self.timeout = timeout
        self.user_data_dir = user_data_dir

        # Set screenshot directory
        if screenshot_dir is None:
            vault_path = os.environ.get('VAULT_PATH')
            if vault_path:
                self.screenshot_dir = Path(vault_path) / 'Logs' / 'screenshots'
            else:
                self.screenshot_dir = Path('/tmp') / 'ai_employee_screenshots'
        else:
            self.screenshot_dir = screenshot_dir

        # Ensure screenshot directory exists
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)

        # Browser state
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None

        logger.debug(
            'BrowserAutomation initialized (headless=%s, timeout=%dms)',
            headless,
            timeout,
        )

    def start(self) -> None:
        """Start the browser.

        Launches Playwright and creates a browser context.
        Uses persistent context if user_data_dir is set.
        """
        from playwright.sync_api import sync_playwright

        if self._playwright is not None:
            logger.warning('Browser already started')
            return

        logger.info('Starting browser (headless=%s)', self.headless)
        self._playwright = sync_playwright().start()

        # User agent for realistic browsing
        user_agent = (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/131.0.0.0 Safari/537.36'
        )

        # Anti-detection arguments
        args = [
            '--disable-blink-features=AutomationControlled',
            '--no-first-run',
            '--no-default-browser-check',
        ]

        if self.user_data_dir:
            # Persistent context (saves cookies/sessions)
            logger.info('Using persistent context: %s', self.user_data_dir)
            self.user_data_dir.mkdir(parents=True, exist_ok=True)
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.user_data_dir),
                headless=self.headless,
                viewport={'width': 1280, 'height': 720},
                user_agent=user_agent,
                timeout=self.timeout,
                args=args,
            )
        else:
            # Regular context with anti-detection
            browser = self._playwright.chromium.launch(
                headless=self.headless,
                args=args,
            )
            self._context = browser.new_context(
                viewport={'width': 1280, 'height': 720},
                user_agent=user_agent,
            )

        logger.info('Browser started successfully')

    def stop(self) -> None:
        """Stop the browser.

        Closes the browser context and stops Playwright.
        """
        if self._context is not None:
            try:
                self._context.close()
            except Exception as e:
                logger.warning('Error closing context: %s', e)
            self._context = None

        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception as e:
                logger.warning('Error stopping Playwright: %s', e)
            self._playwright = None

        logger.info('Browser stopped')

    def new_page(self) -> Page:
        """Create a new page in the browser context.

        Returns:
            A new Playwright Page object.

        Raises:
            RuntimeError: If browser is not started.
        """
        if self._context is None:
            raise RuntimeError('Browser not started. Call start() first.')

        page = self._context.new_page()
        page.set_default_timeout(self.timeout)
        return page

    def screenshot(self, page: Page, name: str) -> Path:
        """Take a screenshot of the current page.

        Args:
            page: The Playwright Page to screenshot.
            name: A descriptive name for the screenshot.

        Returns:
            Path to the saved screenshot file.
        """
        timestamp = datetime.now(UTC).strftime('%Y%m%d_%H%M%S')
        filename = f'{name}_{timestamp}.png'
        filepath = self.screenshot_dir / filename

        try:
            page.screenshot(path=str(filepath))
            logger.info('Screenshot saved: %s', filepath)
        except Exception as e:
            logger.error('Failed to take screenshot: %s', e)
            raise

        return filepath

    def wait_and_click(
        self,
        page: Page,
        selector: str,
        timeout: int | None = None,
    ) -> None:
        """Wait for an element and click it.

        Args:
            page: The Playwright Page.
            selector: CSS selector for the element.
            timeout: Optional timeout in milliseconds.
        """
        timeout = timeout or self.timeout
        page.wait_for_selector(selector, timeout=timeout)
        page.click(selector)
        logger.debug('Clicked: %s', selector)

    def wait_and_fill(
        self,
        page: Page,
        selector: str,
        text: str,
        timeout: int | None = None,
    ) -> None:
        """Wait for an input element and fill it with text.

        Args:
            page: The Playwright Page.
            selector: CSS selector for the input element.
            text: Text to fill in.
            timeout: Optional timeout in milliseconds.
        """
        timeout = timeout or self.timeout
        page.wait_for_selector(selector, timeout=timeout)
        page.fill(selector, text)
        logger.debug('Filled: %s', selector)

    def wait_for_navigation(self, page: Page, timeout: int | None = None) -> None:
        """Wait for page navigation to complete.

        Args:
            page: The Playwright Page.
            timeout: Optional timeout in milliseconds.
        """
        timeout = timeout or self.timeout
        page.wait_for_load_state('networkidle', timeout=timeout)
        logger.debug('Navigation complete')

    def dismiss_popups(self, page: Page) -> None:
        """Attempt to dismiss common popups.

        Tries to click buttons with common dismiss text.
        Useful for cookie consent, notification prompts, etc.

        Args:
            page: The Playwright Page.
        """
        dismiss_texts = [
            'Not Now',
            'Dismiss',
            'Maybe Later',
            'Accept All',
            'Allow',
            'Allow all',
            'Accept',
            'Got it',
            'Close',
            'No thanks',
            'Decline',
        ]

        for text in dismiss_texts:
            try:
                # Try to find and click button with this text
                button = page.get_by_text(text, exact=True)
                if button.is_visible(timeout=1000):
                    button.click()
                    logger.info('Dismissed popup: %s', text)
                    page.wait_for_timeout(500)  # Brief pause after dismissing
            except Exception:
                # Button not found or not visible, continue
                pass

    def has_session(self, platform: str) -> bool:
        """Check if a saved session exists for the platform.

        Args:
            platform: Platform name (twitter, facebook, instagram).

        Returns:
            True if session files exist.
        """
        session_dir = self._get_session_dir(platform)
        return session_dir.exists() and any(session_dir.iterdir())

    def _get_session_dir(self, platform: str) -> Path:
        """Get the session directory for a platform.

        Args:
            platform: Platform name (twitter, facebook, instagram).

        Returns:
            Path to the platform's session directory.
        """
        if self.user_data_dir:
            return self.user_data_dir

        vault_path = Path(os.environ.get('VAULT_PATH', ''))
        if vault_path:
            return vault_path / '.internal' / 'browser_sessions' / platform

        return Path('/tmp') / 'ai_employee_sessions' / platform

    @staticmethod
    def get_session_dir_for_platform(platform: str) -> Path:
        """Get the session directory for a platform (static method).

        Args:
            platform: Platform name (twitter, facebook, instagram).

        Returns:
            Path to the platform's session directory.
        """
        vault_path = Path(os.environ.get('VAULT_PATH', ''))
        if vault_path:
            return vault_path / '.internal' / 'browser_sessions' / platform

        return Path('/tmp') / 'ai_employee_sessions' / platform

    def __enter__(self) -> BrowserAutomation:
        """Context manager entry.

        Returns:
            self for use in with statement.
        """
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit.

        Args:
            exc_type: Exception type if an error occurred.
            exc_val: Exception value if an error occurred.
            exc_tb: Exception traceback if an error occurred.
        """
        self.stop()
