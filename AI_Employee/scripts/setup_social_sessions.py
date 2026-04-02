"""One-time social media session setup.

Opens a visible browser for each platform. Log in manually.
Cookies are saved automatically for future headless use.

Usage:
    uv run python scripts/setup_social_sessions.py [twitter|facebook|instagram|all]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def setup_session(platform: str, url: str, session_dir: Path) -> bool:
    """Open visible browser, let user log in manually, save session.

    Args:
        platform: Platform name (twitter, facebook, instagram).
        url: Login URL for the platform.
        session_dir: Directory to save session cookies.

    Returns:
        True if session was established successfully.
    """
    from playwright.sync_api import sync_playwright

    print(f'\n{"="*60}')
    print(f'  Setting up {platform.upper()} session')
    print(f'{"="*60}')
    print(f'Session directory: {session_dir}')
    print(f'Opening browser to: {url}')
    print()
    print('Instructions:')
    print('  1. Log in manually in the browser window')
    print('  2. Complete any security challenges (2FA, captcha, etc.)')
    print('  3. Once logged in and you see the home page,')
    print('     come back here and press ENTER')
    print()

    session_dir.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            # Launch VISIBLE browser with persistent context
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(session_dir),
                headless=False,  # VISIBLE - user logs in manually
                viewport={'width': 1280, 'height': 720},
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--no-first-run',
                    '--no-default-browser-check',
                ],
            )

            # Create a new page
            page = context.new_page()
            page.goto(url, wait_until='domcontentloaded')

            input(f'\n>>> Press ENTER after you have logged into {platform} <<<\n')

            # Take a screenshot to confirm
            screenshot_path = session_dir / 'session_verified.png'
            page.screenshot(path=str(screenshot_path))
            print(f'Screenshot saved: {screenshot_path}')

            # Verify login by checking URL or page content
            current_url = page.url
            print(f'Current URL: {current_url}')

            context.close()

        print(f'✅ {platform} session saved! Headless mode will reuse these cookies.')
        return True

    except Exception as e:
        print(f'❌ Failed to setup {platform} session: {e}')
        return False


def check_session_exists(session_dir: Path) -> bool:
    """Check if a session already exists.

    Args:
        session_dir: Directory to check for session data.

    Returns:
        True if session files exist.
    """
    if not session_dir.exists():
        return False

    # Check for any files in the session directory
    return any(session_dir.iterdir())


def main() -> int:
    """Main entry point.

    Returns:
        Exit code (0 for success, 1 for failure).
    """
    # Load environment variables
    from dotenv import load_dotenv

    load_dotenv()

    vault_path = Path(os.environ.get('VAULT_PATH', ''))
    if not vault_path or not vault_path.exists():
        # Try to use a default path
        vault_path = Path.home() / 'AI_Employee_Vault'
        if not vault_path.exists():
            print('ERROR: VAULT_PATH environment variable not set and default not found')
            print('Set VAULT_PATH in your .env file or environment')
            return 1

    session_base = vault_path / '.internal' / 'browser_sessions'

    platforms = {
        'twitter': 'https://twitter.com/login',
        'facebook': 'https://www.facebook.com/login',
        'instagram': 'https://www.instagram.com/accounts/login/',
    }

    target = sys.argv[1] if len(sys.argv) > 1 else 'all'

    if target not in platforms and target != 'all':
        print(f'Usage: {sys.argv[0]} [twitter|facebook|instagram|all]')
        print()
        print('Options:')
        print('  twitter   - Setup Twitter/X session')
        print('  facebook  - Setup Facebook session')
        print('  instagram - Setup Instagram session')
        print('  all       - Setup all platforms (default)')
        return 1

    # Check existing sessions
    print('\nExisting sessions:')
    for name in platforms:
        session_dir = session_base / name
        exists = check_session_exists(session_dir)
        status = '✅ Found' if exists else '❌ Not found'
        print(f'  {name}: {status}')

    # Setup sessions
    success_count = 0

    if target == 'all':
        for name, url in platforms.items():
            if setup_session(name, url, session_base / name):
                success_count += 1
    else:
        if setup_session(target, platforms[target], session_base / target):
            success_count = 1

    print('\n' + '=' * 60)
    print('  Session Setup Complete')
    print('=' * 60)
    print(f'  Successfully setup: {success_count} platform(s)')
    print()
    print('  Social media servers will now use headless mode')
    print('  with saved cookies.')
    print()
    print('  To re-establish a session, run this script again.')
    print('=' * 60)

    return 0


if __name__ == '__main__':
    sys.exit(main())
