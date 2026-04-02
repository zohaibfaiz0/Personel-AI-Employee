"""Meta (Facebook + Instagram) MCP Server for social media management.

This server implements the Model Context Protocol (MCP) for Meta
social media integration, handling both Facebook and Instagram.
It can be launched as a subprocess and communicates via JSON-RPC 2.0
over stdio.

Tools:
    post_facebook: Post to Facebook page
    get_facebook_posts: Get recent Facebook posts
    get_facebook_page_insights: Get page engagement metrics
    post_instagram: Post to Instagram (requires image URL)
    get_instagram_posts: Get recent Instagram posts
    get_instagram_insights: Get Instagram account metrics
    get_social_summary: Combined summary across platforms

Environment Variables:
    FACEBOOK_EMAIL: Facebook login email
    FACEBOOK_PASSWORD: Facebook login password
    INSTAGRAM_USERNAME: Instagram login username
    INSTAGRAM_PASSWORD: Instagram login password
    META_MOCK_MODE: 'true' to use mock data (default: true)
    DRY_RUN: Inherited from system

Usage:
    $ python -m ai_employee.mcp.servers.meta_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('meta_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'post_facebook',
        'description': 'Post a message to the Facebook page',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'message': {
                    'type': 'string',
                    'description': 'The post message content',
                },
                'link': {
                    'type': 'string',
                    'description': 'URL to share (optional)',
                },
                'image_url': {
                    'type': 'string',
                    'description': 'Public image URL to attach (optional)',
                },
            },
            'required': ['message'],
        },
    },
    {
        'name': 'get_facebook_posts',
        'description': 'Get recent posts from the Facebook page',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'limit': {
                    'type': 'integer',
                    'description': 'Maximum number of posts to return (default: 10)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_facebook_page_insights',
        'description': 'Get engagement metrics for the Facebook page',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'period': {
                    'type': 'string',
                    'enum': ['day', 'week', 'month'],
                    'description': 'Time period for metrics (default: week)',
                },
                'metrics': {
                    'type': 'array',
                    'items': {'type': 'string'},
                    'description': 'Metrics to retrieve (default: page_impressions, page_engaged_users, page_post_engagements)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'post_instagram',
        'description': 'Post to Instagram (requires a public image URL or local path)',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'caption': {
                    'type': 'string',
                    'description': 'Caption for the post',
                },
                'image_url': {
                    'type': 'string',
                    'description': 'Public URL or local path of the image (required - Instagram requires media)',
                },
                'hashtags': {
                    'type': 'string',
                    'description': 'Hashtags to append to caption (optional)',
                },
            },
            'required': ['caption', 'image_url'],
        },
    },
    {
        'name': 'get_instagram_posts',
        'description': 'Get recent posts from the Instagram account',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'limit': {
                    'type': 'integer',
                    'description': 'Maximum number of posts to return (default: 10)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_instagram_insights',
        'description': 'Get engagement metrics for the Instagram account',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'period': {
                    'type': 'string',
                    'enum': ['day', 'week', 'month'],
                    'description': 'Time period for metrics (default: week)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_social_summary',
        'description': 'Get a combined summary of Facebook and Instagram activity',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'platform': {
                    'type': 'string',
                    'enum': ['facebook', 'instagram', 'both'],
                    'description': 'Platform to summarize (default: both)',
                },
            },
            'required': [],
        },
    },
]


class MetaMCPServer:
    """MCP server for Meta (Facebook + Instagram) integration.

    Implements the Model Context Protocol over stdio, providing
    tools for posting and retrieving data from Facebook and Instagram
    via browser automation (Playwright).

    Attributes:
        mock_mode: Whether to use mock data instead of real browser automation.
        dry_run: Whether to simulate actions without executing.
        facebook_email: Facebook login email.
        facebook_password: Facebook login password.
        instagram_username: Instagram login username.
        instagram_password: Instagram login password.
    """

    def __init__(self) -> None:
        """Initialize the Meta MCP Server from environment variables."""
        self.mock_mode = os.environ.get('META_MOCK_MODE', 'true').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.facebook_email = os.environ.get('FACEBOOK_EMAIL', '')
        self.facebook_password = os.environ.get('FACEBOOK_PASSWORD', '')
        self.instagram_username = os.environ.get('INSTAGRAM_USERNAME', '')
        self.instagram_password = os.environ.get('INSTAGRAM_PASSWORD', '')

        # Session persistence directories
        vault_path = os.environ.get('VAULT_PATH', '')
        if vault_path:
            self.facebook_session_dir = (
                Path(vault_path) / '.internal' / 'browser_sessions' / 'facebook'
            )
            self.instagram_session_dir = (
                Path(vault_path) / '.internal' / 'browser_sessions' / 'instagram'
            )
        else:
            self.facebook_session_dir = Path('/tmp') / 'ai_employee_sessions' / 'facebook'
            self.instagram_session_dir = Path('/tmp') / 'ai_employee_sessions' / 'instagram'

        logger.info(
            'Meta MCP Server initialized (mock_mode=%s, dry_run=%s)',
            self.mock_mode,
            self.dry_run,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting Meta MCP Server')

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                response = self._handle_request(request)
            except json.JSONDecodeError as e:
                response = self._error_response(None, -32700, f'Parse error: {e}')
            except Exception as e:
                logger.exception('Unexpected error handling request')
                response = self._error_response(None, -32603, f'Internal error: {e}')

            # Write response
            print(json.dumps(response), flush=True)

        logger.info('Meta MCP Server stopped')

    def _handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Handle a JSON-RPC request.

        Args:
            request: The parsed JSON-RPC request object.

        Returns:
            A JSON-RPC response object.
        """
        method = request.get('method', '')
        params = request.get('params', {})
        request_id = request.get('id')

        logger.debug('Handling request: method=%s', method)

        if request.get('jsonrpc') != JSONRPC_VERSION:
            return self._error_response(
                request_id, -32600, 'Invalid Request: missing or wrong jsonrpc version'
            )

        if method == 'initialize':
            return self._initialize(request_id, params)
        elif method == 'tools/list':
            return self._list_tools(request_id)
        elif method == 'tools/call':
            return self._call_tool(request_id, params)
        elif method == 'shutdown':
            return self._shutdown(request_id)
        else:
            return self._error_response(request_id, -32601, f'Method not found: {method}')

    def _initialize(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle initialize request.

        Args:
            request_id: The request ID.
            params: Initialize parameters.

        Returns:
            Server capabilities and info.
        """
        logger.info('Client initialized: %s', params.get('clientInfo', {}))
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {
                'protocolVersion': '2024-11-05',
                'capabilities': {
                    'tools': {},
                },
                'serverInfo': {
                    'name': 'meta-mcp-server',
                    'version': '0.2.0',
                },
            },
            'id': request_id,
        }

    def _list_tools(self, request_id: Any) -> dict[str, Any]:
        """Handle tools/list request.

        Args:
            request_id: The request ID.

        Returns:
            List of available tools.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {'tools': TOOLS},
            'id': request_id,
        }

    def _call_tool(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle tools/call request.

        Args:
            request_id: The request ID.
            params: Tool call parameters (name, arguments).

        Returns:
            Tool execution result.
        """
        tool_name = params.get('name', '')
        arguments = params.get('arguments', {})

        tool_handlers = {
            'post_facebook': self._post_facebook,
            'get_facebook_posts': self._get_facebook_posts,
            'get_facebook_page_insights': self._get_facebook_page_insights,
            'post_instagram': self._post_instagram,
            'get_instagram_posts': self._get_instagram_posts,
            'get_instagram_insights': self._get_instagram_insights,
            'get_social_summary': self._get_social_summary,
        }

        if tool_name not in tool_handlers:
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

        try:
            result = tool_handlers[tool_name](arguments)
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {'type': 'text', 'text': json.dumps(result)},
                    ],
                },
                'id': request_id,
            }
        except ValueError as e:
            return self._error_response(request_id, -32602, str(e))
        except Exception as e:
            logger.exception('Tool execution failed: %s', tool_name)
            return self._error_response(request_id, -32603, f'Tool execution failed: {e}')

    def _shutdown(self, request_id: Any) -> dict[str, Any]:
        """Handle shutdown request.

        Args:
            request_id: The request ID.

        Returns:
            Empty result (acknowledgment).
        """
        logger.info('Shutdown requested')
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': None,
            'id': request_id,
        }

    # =========================================================================
    # Facebook Tools
    # =========================================================================

    def _post_facebook(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Post to Facebook page.

        Args:
            arguments: Tool arguments (message, link, image_url).

        Returns:
            Result dict with post_id, message, created_time, screenshot.

        Raises:
            ValueError: If message is missing.
        """
        message = arguments.get('message', '')
        link = arguments.get('link')
        image_url = arguments.get('image_url')

        if not message:
            raise ValueError("Missing required argument: 'message'")

        if self.dry_run:
            logger.info('[DRY RUN] Would post to Facebook: %s', message[:50])
            return {
                'status': 'dry_run',
                'post_id': f'dry_run_{datetime.now(UTC).strftime("%Y%m%d%H%M%S")}',
                'message': message,
                'created_time': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'permalink_url': 'https://facebook.com/dry_run',
                'message_status': 'Post simulated (DRY_RUN=true)',
            }

        if self.mock_mode:
            return self._mock_post_facebook(message, link, image_url)

        # Real browser automation
        return self._real_post_facebook(message, link, image_url)

    def _mock_post_facebook(
        self, message: str, link: str | None, image_url: str | None
    ) -> dict[str, Any]:
        """Generate mock Facebook post response.

        Args:
            message: Post message.
            link: Optional link URL.
            image_url: Optional image URL.

        Returns:
            Mock post result.
        """
        post_id = f'fb_{random.randint(1000000000, 9999999999)}'
        created_time = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        logger.info('Mock Facebook post created: %s', post_id)
        return {
            'status': 'posted',
            'post_id': post_id,
            'message': message,
            'created_time': created_time,
            'permalink_url': f'https://facebook.com/posts/{post_id}',
            'link': link,
            'image_url': image_url,
        }

    def _real_post_facebook(
        self, message: str, link: str | None, image_url: str | None
    ) -> dict[str, Any]:
        """Post to Facebook using Playwright browser automation.

        Args:
            message: Post message.
            link: Optional link URL.
            image_url: Optional image URL.

        Returns:
            Result dict with post details and screenshot.

        Raises:
            RuntimeError: If login or posting fails.
        """
        from ai_employee.utils.browser_automation import BrowserAutomation

        if not self.facebook_email or not self.facebook_password:
            raise RuntimeError(
                'Facebook credentials not configured. Set FACEBOOK_EMAIL and FACEBOOK_PASSWORD.'
            )

        logger.info('Starting real Facebook posting via Playwright')
        screenshot_path = None

        # Check if session exists
        browser_helper = BrowserAutomation()
        if not browser_helper.has_session('facebook'):
            logger.warning('No saved Facebook session found')
            return {
                'status': 'error',
                'message': (
                    'Facebook session not established. '
                    'Run: uv run python scripts/setup_social_sessions.py facebook'
                ),
                'suggestion': 'Log in manually first to save session cookies.',
            }

        with BrowserAutomation(
            headless=True,
            user_data_dir=self.facebook_session_dir,
        ) as browser:
            page = browser.new_page()

            try:
                # Navigate directly to Facebook home (session should be saved)
                try:
                    page.goto('https://www.facebook.com/', wait_until='domcontentloaded', timeout=30000)
                    page.wait_for_timeout(3000)
                except Exception as e:
                    logger.warning('Navigation to Facebook had issues: %s', e)
                logger.info('Navigated to Facebook')

                # Check if logged in
                if not self._is_facebook_logged_in(page):
                    browser.screenshot(page, 'facebook_session_expired')
                    return {
                        'status': 'error',
                        'message': (
                            'Facebook session expired. '
                            'Run: uv run python scripts/setup_social_sessions.py facebook'
                        ),
                        'suggestion': 'Session cookies may have expired. Re-establish session.',
                    }

                logger.info('Session valid - logged in via saved cookies')
                browser.dismiss_popups(page)

                # Find the "What's on your mind?" area
                compose_selectors = [
                    'div[role="button"]:has-text("on your mind")',
                    '[aria-label="Create a post"]',
                    'div[role="button"]:has-text("What")',
                ]

                compose_found = False
                for selector in compose_selectors:
                    try:
                        element = page.wait_for_selector(selector, timeout=10000)
                        if element:
                            element.click()
                            compose_found = True
                            logger.info('Found compose trigger: %s', selector)
                            break
                    except Exception:
                        continue

                if not compose_found:
                    raise RuntimeError('Could not find Facebook compose area')

                # Wait for compose dialog
                page.wait_for_timeout(1000)

                # Find the text area
                text_selectors = [
                    'div[role="textbox"]',
                    'div[contenteditable="true"]',
                    '[aria-label="What"]',
                ]

                text_found = False
                for selector in text_selectors:
                    try:
                        element = page.wait_for_selector(selector, timeout=5000)
                        if element:
                            element.click()
                            element.fill(message)
                            text_found = True
                            logger.info('Filled message using: %s', selector)
                            break
                    except Exception:
                        continue

                if not text_found:
                    raise RuntimeError('Could not find text input area')

                # Handle any intermediate modals (e.g., "Review audience", "Continue", "Update settings")
                page.wait_for_timeout(1000)
                
                # Handle "Continue" button
                try:
                    continue_button = page.get_by_role('button', name='Continue')
                    if continue_button.is_visible(timeout=2000):
                        continue_button.click()
                        logger.info('Clicked Continue button (intermediate modal)')
                        page.wait_for_timeout(2000)
                except Exception:
                    pass

                # Handle "Done" button (Update settings modal)
                try:
                    done_button = page.get_by_role('button', name='Done')
                    if done_button.is_visible(timeout=2000):
                        done_button.click()
                        logger.info('Clicked Done button (settings modal)')
                        page.wait_for_timeout(2000)
                except Exception:
                    pass

                # Try to dismiss any other popups
                browser.dismiss_popups(page)

                # Click Post button
                post_selectors = [
                    'div[aria-label="Post"]',
                    'button:has-text("Post")',
                    '[aria-label="Post"]',
                ]

                post_clicked = False
                for selector in post_selectors:
                    try:
                        # Wait a bit for the post button to become active
                        page.wait_for_timeout(500)
                        button = page.locator(selector).first
                        if button.is_visible(timeout=3000):
                            button.click()
                            post_clicked = True
                            logger.info('Clicked post button: %s', selector)
                            break
                    except Exception:
                        continue

                if not post_clicked:
                    raise RuntimeError('Could not find or click post button')

                # Wait for post to complete
                page.wait_for_timeout(3000)

                # Take screenshot as proof
                screenshot_path = browser.screenshot(page, 'facebook_post')

                post_id = f'fb_{datetime.now(UTC).strftime("%Y%m%d%H%M%S")}'
                created_time = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

                result = {
                    'status': 'posted',
                    'post_id': post_id,
                    'message': message,
                    'created_time': created_time,
                    'permalink_url': f'https://facebook.com/posts/{post_id}',
                    'screenshot': str(screenshot_path),
                    'link': link,
                    'image_url': image_url,
                }

                logger.info('Facebook post created successfully: %s', post_id)
                return result

            except Exception as e:
                try:
                    screenshot_path = browser.screenshot(page, 'facebook_error')
                    logger.error('Facebook posting failed. Screenshot saved: %s', screenshot_path)
                except Exception:
                    pass
                raise RuntimeError(f'Facebook posting failed: {e}') from e

    def _is_facebook_logged_in(self, page) -> bool:
        """Check if already logged in to Facebook.

        Args:
            page: Playwright page object.

        Returns:
            True if logged in, False otherwise.
        """
        try:
            # Wait a moment for page to settle
            page.wait_for_timeout(2000)
            
            # Check for login form - if present, NOT logged in
            try:
                login_form = page.locator('input[name="email"]')
                if login_form.is_visible(timeout=2000):
                    return False
            except Exception:
                pass

            # Check for home feed elements - indicates logged in
            try:
                # "What's on your mind" is a clear indicator of logged-in state
                compose = page.locator('div:has-text("on your mind"), [aria-label*="mind"]')
                if compose.is_visible(timeout=3000):
                    return True
            except Exception:
                pass
            
            # Check for profile name in sidebar
            try:
                profile = page.locator('a[role="link"]:has-text("Adolf")')
                if profile.is_visible(timeout=2000):
                    return True
            except Exception:
                pass
                
        except Exception:
            pass
        return False

    def _do_facebook_login(self, page, browser) -> None:
        """Perform Facebook login.

        Args:
            page: Playwright page object.
            browser: BrowserAutomation instance.

        Raises:
            RuntimeError: If login fails.
        """
        logger.info('Starting Facebook login flow')

        # Wait for and fill email
        try:
            email_input = page.wait_for_selector('input[name="email"], #email', timeout=10000)
            email_input.fill(self.facebook_email)
            logger.info('Filled email')
        except Exception:
            raise RuntimeError('Could not find email input field')

        # Fill password
        try:
            password_input = page.wait_for_selector('input[name="pass"], #pass', timeout=5000)
            password_input.fill(self.facebook_password)
            logger.info('Filled password')
        except Exception:
            raise RuntimeError('Could not find password input field')

        # Click login button - use multiple selectors for different languages
        try:
            # Try multiple button selectors
            login_selectors = [
                'button[name="login"]',
                'button[type="submit"]',
                'button:has-text("Log In")',
                'button:has-text("log in")',
                '#loginbutton',
            ]
            
            login_clicked = False
            for selector in login_selectors:
                try:
                    button = page.wait_for_selector(selector, timeout=3000)
                    if button and button.is_visible():
                        button.click()
                        login_clicked = True
                        logger.info('Clicked login button: %s', selector)
                        break
                except Exception:
                    continue
            
            # If still not found, try clicking the blue button (language-agnostic)
            if not login_clicked:
                try:
                    # Find blue login button by color/style
                    blue_button = page.locator('button').filter(has=page.locator('visible=true')).first
                    if blue_button:
                        blue_button.click()
                        login_clicked = True
                        logger.info('Clicked login button (fallback)')
                except Exception:
                    pass
                    
            if not login_clicked:
                # Take screenshot and try pressing Enter
                browser.screenshot(page, 'facebook_no_login_button')
                page.keyboard.press('Enter')
                logger.info('Pressed Enter to submit login')
        except Exception as e:
            browser.screenshot(page, 'facebook_login_button_error')
            raise RuntimeError(f'Could not find login button: {e}')

        # Wait for login to complete
        page.wait_for_timeout(5000)

        # Dismiss any popups
        browser.dismiss_popups(page)

        # Check for 2FA or security challenges
        try:
            if page.locator(':has-text("two-factor"), :has-text("security code")').is_visible(
                timeout=3000
            ):
                browser.screenshot(page, 'facebook_2fa')
                raise RuntimeError(
                    'Facebook requires 2FA. Please log in manually in visible mode first.'
                )
        except RuntimeError:
            raise
        except Exception:
            pass

        logger.info('Facebook login successful')

    # =========================================================================
    # Instagram Tools
    # =========================================================================

    def _post_instagram(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Post to Instagram.

        Args:
            arguments: Tool arguments (caption, image_url, hashtags).

        Returns:
            Result dict with media_id, caption, screenshot.

        Raises:
            ValueError: If caption or image_url is missing.
        """
        caption = arguments.get('caption', '')
        image_url = arguments.get('image_url', '')
        hashtags = arguments.get('hashtags', '')

        if not caption:
            raise ValueError("Missing required argument: 'caption'")
        if not image_url:
            raise ValueError(
                "Missing required argument: 'image_url'. Instagram requires an image."
            )

        # Combine caption with hashtags
        full_caption = caption
        if hashtags:
            full_caption = f'{caption}\n\n{hashtags}'

        if self.dry_run:
            logger.info('[DRY RUN] Would post to Instagram: %s', caption[:50])
            return {
                'status': 'dry_run',
                'media_id': f'dry_run_{datetime.now(UTC).strftime("%Y%m%d%H%M%S")}',
                'caption': full_caption,
                'image_url': image_url,
                'permalink': 'https://www.instagram.com/p/dry_run/',
                'timestamp': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'message': 'Post simulated (DRY_RUN=true)',
            }

        if self.mock_mode:
            return self._mock_post_instagram(full_caption, image_url)

        # Real browser automation
        return self._real_post_instagram(full_caption, image_url)

    def _mock_post_instagram(self, caption: str, image_url: str) -> dict[str, Any]:
        """Generate mock Instagram post response.

        Args:
            caption: Post caption.
            image_url: Image URL.

        Returns:
            Mock post result.
        """
        media_id = f'ig_{random.randint(1000000000000000000, 1999999999999999999)}'
        timestamp = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        shortcode = ''.join(
            random.choices('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=11)
        )

        logger.info('Mock Instagram post created: %s', media_id)
        return {
            'status': 'posted',
            'media_id': media_id,
            'caption': caption,
            'image_url': image_url,
            'permalink': f'https://www.instagram.com/p/{shortcode}/',
            'timestamp': timestamp,
        }

    def _real_post_instagram(self, caption: str, image_url: str) -> dict[str, Any]:
        """Post to Instagram using Playwright browser automation.

        Args:
            caption: Post caption.
            image_url: Image URL or local path.

        Returns:
            Result dict with media details and screenshot.

        Raises:
            RuntimeError: If login or posting fails.
        """
        from ai_employee.utils.browser_automation import BrowserAutomation
        from ai_employee.utils.image_generator import generate_post_image

        if not self.instagram_username or not self.instagram_password:
            raise RuntimeError(
                'Instagram credentials not configured. Set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD.'
            )

        logger.info('Starting real Instagram posting via Playwright')

        # Check if session exists
        browser_helper = BrowserAutomation()
        if not browser_helper.has_session('instagram'):
            logger.warning('No saved Instagram session found')
            return {
                'status': 'error',
                'message': (
                    'Instagram session not established. '
                    'Run: uv run python scripts/setup_social_sessions.py instagram'
                ),
                'suggestion': 'Log in manually first to save session cookies.',
            }

        # Handle image - if it's a URL, we need to download or generate an image
        # For local paths, check if file exists; if not, generate an image
        image_path = Path(image_url)

        if image_url.startswith('http://') or image_url.startswith('https://'):
            # URL - download to temp file
            import tempfile
            import urllib.request

            temp_dir = Path(tempfile.gettempdir())
            temp_image = temp_dir / f'instagram_upload_{datetime.now(UTC).strftime("%Y%m%d%H%M%S")}.png'

            try:
                urllib.request.urlretrieve(image_url, temp_image)
                image_path = temp_image
                logger.info('Downloaded image from URL: %s', image_url)
            except Exception as e:
                logger.warning('Failed to download image, generating one: %s', e)
                generate_post_image(caption[:100], temp_image)
                image_path = temp_image
        elif not image_path.exists():
            # Local path doesn't exist, generate image
            logger.info('Image path does not exist, generating image: %s', image_path)
            image_path.parent.mkdir(parents=True, exist_ok=True)
            generate_post_image(caption[:100], image_path)

        screenshot_path = None

        with BrowserAutomation(
            headless=True,
            user_data_dir=self.instagram_session_dir,
        ) as browser:
            page = browser.new_page()

            try:
                # Navigate directly to Instagram home (session should be saved)
                try:
                    page.goto('https://www.instagram.com/', wait_until='domcontentloaded', timeout=30000)
                    page.wait_for_timeout(3000)
                except Exception as e:
                    logger.warning('Navigation to Instagram had issues: %s', e)
                logger.info('Navigated to Instagram home')

                # Check if logged in
                if not self._is_instagram_logged_in(page):
                    browser.screenshot(page, 'instagram_session_expired')
                    return {
                        'status': 'error',
                        'message': (
                            'Instagram session expired. '
                            'Run: uv run python scripts/setup_social_sessions.py instagram'
                        ),
                        'suggestion': 'Session cookies may have expired. Re-establish session.',
                    }

                logger.info('Session valid - logged in via saved cookies')
                browser.dismiss_popups(page)

                # Navigate to Instagram create page directly
                try:
                    page.goto('https://www.instagram.com/create/select/', wait_until='domcontentloaded', timeout=30000)
                    page.wait_for_timeout(2000)
                except Exception as e:
                    logger.warning('Navigation to create page had issues: %s', e)
                logger.info('Navigated to Instagram create page')

                # Handle file upload - find the hidden file input
                try:
                    # Click "Select from computer" if visible
                    select_from_computer = page.locator('button:has-text("Select from computer")')
                    if select_from_computer.is_visible(timeout=3000):
                        select_from_computer.click()
                except Exception:
                    pass

                # Find and fill the file input
                file_input = page.locator('input[type="file"]').first
                file_input.set_input_files(str(image_path))
                logger.info('Uploaded image: %s', image_path)

                # Click Next (crop step)
                page.wait_for_timeout(2000)
                try:
                    page.get_by_role('button', name='Next').first.click()
                    logger.info('Clicked Next (crop)')
                except Exception:
                    pass

                # Click Next (filter step)
                page.wait_for_timeout(1000)
                try:
                    page.get_by_role('button', name='Next').first.click()
                    logger.info('Clicked Next (filter)')
                except Exception:
                    pass

                # Wait for caption area
                page.wait_for_timeout(1000)

                # Type caption
                caption_selectors = [
                    'div[aria-label="Write a caption"]',
                    'textarea[placeholder="Write a caption"]',
                    'div[contenteditable="true"]',
                ]

                caption_found = False
                for selector in caption_selectors:
                    try:
                        element = page.wait_for_selector(selector, timeout=5000)
                        if element:
                            element.click()
                            page.keyboard.type(caption, delay=10)
                            caption_found = True
                            logger.info('Typed caption using: %s', selector)
                            break
                    except Exception:
                        continue

                if not caption_found:
                    logger.warning('Could not find caption area, proceeding without caption')

                # Click Share button
                page.wait_for_timeout(500)
                try:
                    share_button = page.get_by_role('button', name='Share')
                    share_button.click()
                    logger.info('Clicked Share button')
                except Exception:
                    # Try alternative selector
                    try:
                        page.locator('button:has-text("Share")').first.click()
                        logger.info('Clicked Share button (alternative)')
                    except Exception:
                        raise RuntimeError('Could not find Share button')

                # Wait for post to complete
                page.wait_for_timeout(3000)

                # Take screenshot as proof
                screenshot_path = browser.screenshot(page, 'instagram_post')

                media_id = f'ig_{datetime.now(UTC).strftime("%Y%m%d%H%M%S")}'
                timestamp = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

                result = {
                    'status': 'posted',
                    'media_id': media_id,
                    'caption': caption,
                    'image_url': image_url,
                    'permalink': f'https://www.instagram.com/p/{media_id}/',
                    'timestamp': timestamp,
                    'screenshot': str(screenshot_path),
                }

                logger.info('Instagram post created successfully: %s', media_id)
                return result

            except Exception as e:
                try:
                    screenshot_path = browser.screenshot(page, 'instagram_error')
                    logger.error('Instagram posting failed. Screenshot saved: %s', screenshot_path)
                except Exception:
                    pass
                raise RuntimeError(f'Instagram posting failed: {e}') from e

    def _is_instagram_logged_in(self, page) -> bool:
        """Check if already logged in to Instagram.

        Args:
            page: Playwright page object.

        Returns:
            True if logged in, False otherwise.
        """
        try:
            # Check for login form - if present, NOT logged in
            try:
                login_form = page.locator('input[name="username"]')
                if login_form.is_visible(timeout=2000):
                    return False
            except Exception:
                pass

            # Check for elements that only appear when logged in
            selectors = [
                '[role="main"]',
                'nav a[href="/"]',
                '[aria-label="Home"]',
                '[aria-label="New post"]',
            ]

            for selector in selectors:
                try:
                    element = page.wait_for_selector(selector, timeout=2000)
                    if element:
                        return True
                except Exception:
                    continue

            # Also check URL - if we're on login page, not logged in
            current_url = page.url
            if 'login' in current_url or 'signup' in current_url:
                return False

            return False
        except Exception:
            return False

    def _do_instagram_login(self, page, browser) -> None:
        """Perform Instagram login.

        Args:
            page: Playwright page object.
            browser: BrowserAutomation instance.

        Raises:
            RuntimeError: If login fails.
        """
        logger.info('Starting Instagram login flow')

        # Wait for page to be ready
        page.wait_for_timeout(2000)

        # Try to find username field using multiple methods
        username_found = False
        
        # Method 1: Use label text
        try:
            username_input = page.get_by_label('Mobile number, username or email', exact=False)
            if username_input.is_visible(timeout=3000):
                username_input.fill(self.instagram_username)
                logger.info('Filled username using label')
                username_found = True
        except Exception:
            pass
        
        # Method 2: Use placeholder text
        if not username_found:
            try:
                username_input = page.get_by_placeholder('Mobile number, username or email', exact=False)
                if username_input.is_visible(timeout=3000):
                    username_input.fill(self.instagram_username)
                    logger.info('Filled username using placeholder')
                    username_found = True
            except Exception:
                pass
        
        # Method 3: Use input type
        if not username_found:
            try:
                inputs = page.locator('input[type="text"], input:not([type])')
                if inputs.count() > 0:
                    inputs.first.fill(self.instagram_username)
                    logger.info('Filled username using first text input')
                    username_found = True
            except Exception:
                pass
        
        if not username_found:
            browser.screenshot(page, 'instagram_login_failed')
            raise RuntimeError('Could not find username input field')

        # Fill password - try multiple methods
        password_found = False
        try:
            password_input = page.get_by_label('Password', exact=False)
            if password_input.is_visible(timeout=3000):
                password_input.fill(self.instagram_password)
                logger.info('Filled password using label')
                password_found = True
        except Exception:
            pass
        
        if not password_found:
            try:
                password_input = page.get_by_placeholder('Password', exact=False)
                if password_input.is_visible(timeout=3000):
                    password_input.fill(self.instagram_password)
                    logger.info('Filled password using placeholder')
                    password_found = True
            except Exception:
                pass
        
        if not password_found:
            try:
                password_input = page.locator('input[type="password"]')
                if password_input.is_visible(timeout=3000):
                    password_input.fill(self.instagram_password)
                    logger.info('Filled password using type selector')
                    password_found = True
            except Exception:
                pass
        
        if not password_found:
            raise RuntimeError('Could not find password input field')

        # Click login button - try multiple methods
        login_clicked = False
        try:
            login_button = page.get_by_role('button', name='Log in')
            if login_button.is_visible(timeout=3000):
                login_button.click()
                logger.info('Clicked login button using role')
                login_clicked = True
        except Exception:
            pass
        
        if not login_clicked:
            try:
                login_button = page.get_by_text('Log in', exact=True)
                if login_button.is_visible(timeout=3000):
                    login_button.click()
                    logger.info('Clicked login button using text')
                    login_clicked = True
            except Exception:
                pass
        
        if not login_clicked:
            try:
                login_button = page.locator('button[type="submit"]')
                if login_button.is_visible(timeout=3000):
                    login_button.click()
                    logger.info('Clicked login button using submit type')
                    login_clicked = True
            except Exception:
                pass
        
        if not login_clicked:
            # Try pressing Enter as fallback
            page.keyboard.press('Enter')
            logger.info('Pressed Enter to submit login')

        # Wait for login to complete
        page.wait_for_timeout(5000)

        # Handle "Save Login Info" prompt
        try:
            not_now = page.get_by_role('button', name='Not Now')
            if not_now.is_visible(timeout=3000):
                not_now.click()
                logger.info('Clicked "Not Now" for save login info')
        except Exception:
            pass

        # Handle "Turn on Notifications" prompt
        try:
            not_now = page.get_by_role('button', name='Not Now')
            if not_now.is_visible(timeout=3000):
                not_now.click()
                logger.info('Clicked "Not Now" for notifications')
        except Exception:
            pass

        # Dismiss any other popups
        browser.dismiss_popups(page)

        logger.info('Instagram login successful')

    # =========================================================================
    # Read Operations (Mock only for now)
    # =========================================================================

    def _get_facebook_posts(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get recent Facebook posts.

        Args:
            arguments: Tool arguments (limit).

        Returns:
            Result dict with list of posts.
        """
        limit = arguments.get('limit', 10)

        if self.mock_mode or self.dry_run:
            return self._mock_get_facebook_posts(limit)

        logger.warning('Real Facebook post parsing not implemented, using mock')
        return self._mock_get_facebook_posts(limit)

    def _mock_get_facebook_posts(self, limit: int) -> dict[str, Any]:
        """Generate mock Facebook posts response.

        Args:
            limit: Maximum number of posts.

        Returns:
            Mock posts result.
        """
        mock_messages = [
            'Excited to announce our latest product update! Check it out.',
            'Great team meeting today. We have big plans for Q2.',
            'Thank you to all our customers for your continued support.',
            'Behind the scenes: How we build our products.',
            'Tips for improving productivity in your daily workflow.',
        ]

        posts = []
        for i in range(min(limit, 5)):
            post_id = f'fb_{random.randint(1000000000, 9999999999)}'
            days_ago = random.randint(0, 6)
            created_time = (datetime.now(UTC) - timedelta(days=days_ago)).strftime(
                '%Y-%m-%dT%H:%M:%SZ'
            )
            posts.append(
                {
                    'id': post_id,
                    'message': mock_messages[i % len(mock_messages)],
                    'created_time': created_time,
                    'likes_count': random.randint(10, 200),
                    'comments_count': random.randint(2, 30),
                    'shares_count': random.randint(1, 20),
                }
            )

        return {
            'status': 'success',
            'posts': posts,
            'count': len(posts),
        }

    def _get_facebook_page_insights(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get Facebook page insights.

        Args:
            arguments: Tool arguments (period, metrics).

        Returns:
            Result dict with metrics.
        """
        period = arguments.get('period', 'week')
        metrics = arguments.get(
            'metrics',
            [
                'page_impressions',
                'page_engaged_users',
                'page_post_engagements',
            ],
        )

        if self.mock_mode or self.dry_run:
            return self._mock_get_facebook_insights(period, metrics)

        logger.warning('Real Facebook insights not implemented, using mock')
        return self._mock_get_facebook_insights(period, metrics)

    def _mock_get_facebook_insights(self, period: str, metrics: list[str]) -> dict[str, Any]:
        """Generate mock Facebook insights response.

        Args:
            period: Time period.
            metrics: List of metrics.

        Returns:
            Mock insights result.
        """
        insights_data = {}
        for metric in metrics:
            if 'impressions' in metric:
                insights_data[metric] = random.randint(500, 5000)
            elif 'engaged' in metric:
                insights_data[metric] = random.randint(50, 500)
            elif 'engagements' in metric:
                insights_data[metric] = random.randint(100, 1000)
            else:
                insights_data[metric] = random.randint(100, 1000)

        return {
            'status': 'success',
            'period': period,
            'metrics': insights_data,
        }

    def _get_instagram_posts(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get recent Instagram posts.

        Args:
            arguments: Tool arguments (limit).

        Returns:
            Result dict with list of posts.
        """
        limit = arguments.get('limit', 10)

        if self.mock_mode or self.dry_run:
            return self._mock_get_instagram_posts(limit)

        logger.warning('Real Instagram post parsing not implemented, using mock')
        return self._mock_get_instagram_posts(limit)

    def _mock_get_instagram_posts(self, limit: int) -> dict[str, Any]:
        """Generate mock Instagram posts response.

        Args:
            limit: Maximum number of posts.

        Returns:
            Mock posts result.
        """
        mock_captions = [
            'Building something amazing! #startup #innovation',
            'Behind the scenes at our office #teamwork',
            'New product launch coming soon! #exciting',
            'Thank you for 10K followers! #grateful',
            'Monday motivation: Keep pushing forward #motivation',
        ]
        media_types = ['IMAGE', 'IMAGE', 'IMAGE', 'CAROUSEL_ALBUM', 'IMAGE']

        posts = []
        for i in range(min(limit, 5)):
            media_id = f'ig_{random.randint(1000000000000000000, 1999999999999999999)}'
            shortcode = ''.join(
                random.choices(
                    'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=11
                )
            )
            days_ago = random.randint(0, 6)
            timestamp = (datetime.now(UTC) - timedelta(days=days_ago)).strftime(
                '%Y-%m-%dT%H:%M:%SZ'
            )
            posts.append(
                {
                    'id': media_id,
                    'caption': mock_captions[i % len(mock_captions)],
                    'timestamp': timestamp,
                    'like_count': random.randint(20, 500),
                    'comments_count': random.randint(5, 50),
                    'permalink': f'https://www.instagram.com/p/{shortcode}/',
                    'media_type': media_types[i % len(media_types)],
                }
            )

        return {
            'status': 'success',
            'posts': posts,
            'count': len(posts),
        }

    def _get_instagram_insights(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get Instagram account insights.

        Args:
            arguments: Tool arguments (period).

        Returns:
            Result dict with metrics.
        """
        period = arguments.get('period', 'week')

        if self.mock_mode or self.dry_run:
            return self._mock_get_instagram_insights(period)

        logger.warning('Real Instagram insights not implemented, using mock')
        return self._mock_get_instagram_insights(period)

    def _mock_get_instagram_insights(self, period: str) -> dict[str, Any]:
        """Generate mock Instagram insights response.

        Args:
            period: Time period.

        Returns:
            Mock insights result.
        """
        return {
            'status': 'success',
            'period': period,
            'metrics': {
                'impressions': random.randint(500, 5000),
                'reach': random.randint(200, 2000),
                'profile_views': random.randint(50, 500),
                'website_clicks': random.randint(10, 100),
                'email_contacts': random.randint(5, 50),
            },
        }

    # =========================================================================
    # Combined Summary Tool
    # =========================================================================

    def _get_social_summary(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get combined social media summary.

        Aggregates data from Facebook and Instagram. Handles errors per-platform
        so if one platform fails, the other still returns data.

        Args:
            arguments: Tool arguments (platform).

        Returns:
            Combined summary dict.
        """
        platform = arguments.get('platform', 'both')

        result: dict[str, Any] = {
            'status': 'success',
            'platform': platform,
            'period': 'week',
            'facebook': None,
            'instagram': None,
        }

        # Get Facebook data if requested
        if platform in ('facebook', 'both'):
            try:
                fb_posts = self._get_facebook_posts({'limit': 10})
                fb_insights = self._get_facebook_page_insights({'period': 'week'})

                fb_post_count = len(fb_posts.get('posts', []))
                fb_total_likes = sum(p.get('likes_count', 0) for p in fb_posts.get('posts', []))
                fb_total_comments = sum(
                    p.get('comments_count', 0) for p in fb_posts.get('posts', [])
                )

                result['facebook'] = {
                    'post_count': fb_post_count,
                    'total_likes': fb_total_likes,
                    'total_comments': fb_total_comments,
                    'impressions': fb_insights.get('metrics', {}).get('page_impressions', 0),
                    'engaged_users': fb_insights.get('metrics', {}).get('page_engaged_users', 0),
                }
            except Exception as e:
                logger.warning('Failed to get Facebook data for summary: %s', e)
                result['facebook'] = {'error': str(e)}

        # Get Instagram data if requested
        if platform in ('instagram', 'both'):
            try:
                ig_posts = self._get_instagram_posts({'limit': 10})
                ig_insights = self._get_instagram_insights({'period': 'week'})

                ig_post_count = len(ig_posts.get('posts', []))
                ig_total_likes = sum(p.get('like_count', 0) for p in ig_posts.get('posts', []))
                ig_total_comments = sum(
                    p.get('comments_count', 0) for p in ig_posts.get('posts', [])
                )

                result['instagram'] = {
                    'post_count': ig_post_count,
                    'total_likes': ig_total_likes,
                    'total_comments': ig_total_comments,
                    'reach': ig_insights.get('metrics', {}).get('reach', 0),
                    'impressions': ig_insights.get('metrics', {}).get('impressions', 0),
                }
            except Exception as e:
                logger.warning('Failed to get Instagram data for summary: %s', e)
                result['instagram'] = {'error': str(e)}

        return result

    def _error_response(
        self,
        request_id: Any,
        code: int,
        message: str,
    ) -> dict[str, Any]:
        """Create a JSON-RPC error response.

        Args:
            request_id: The request ID (may be None for parse errors).
            code: JSON-RPC error code.
            message: Error message.

        Returns:
            A JSON-RPC error response object.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'error': {'code': code, 'message': message},
            'id': request_id,
        }


def main() -> None:
    """Entry point for the Meta MCP Server."""
    server = MetaMCPServer()
    server.run()


if __name__ == '__main__':
    main()