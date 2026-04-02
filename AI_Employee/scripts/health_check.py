"""Pre-flight health check script for the AI Employee system.

Verifies all prerequisites and configuration before system startup.
Each check reports PASS/FAIL/INFO with remediation instructions.

Usage:
    # Basic health check (reads VAULT_PATH from environment):
    uv run python scripts/health_check.py

    # With explicit vault path:
    uv run python scripts/health_check.py --vault-path /path/to/vault

Exit Codes:
    0 — All checks passed
    1 — One or more checks failed
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


def _get_imports():
    """Dynamically import required modules after adding src to path."""
    _project_root = Path(__file__).resolve().parent.parent
    if str(_project_root / 'src') not in sys.path:
        sys.path.insert(0, str(_project_root / 'src'))

    from ai_employee.utils.logging_config import setup_logging
    from ai_employee.utils.vault import FOLDER_NAMES, VaultManager

    return VaultManager, FOLDER_NAMES, setup_logging


@dataclass
class CheckResult:
    """Result of a single health check.

    Attributes:
        name: Short display name of the check.
        passed: Whether the check passed (None for info-only checks).
        message: Description of the result.
        remediation: Instructions to fix if failed (optional).
        is_info: Whether this is informational only (not pass/fail).
    """

    name: str
    passed: bool | None = None
    message: str = ''
    remediation: str | None = None
    is_info: bool = False


def check_python_version() -> CheckResult:
    """Check that Python version is >= 3.13.

    Returns:
        CheckResult with pass/fail and version info.
    """
    version_info = sys.version_info
    major, minor = version_info.major, version_info.minor
    passed = major >= 3 and minor >= 13
    message = f'{major}.{minor}.{version_info.micro} (>= 3.13 required)'

    if passed:
        return CheckResult(name='Python version', passed=True, message=message)
    else:
        return CheckResult(
            name='Python version',
            passed=False,
            message=message,
            remediation='Install Python 3.13+: https://www.python.org/downloads/',
        )


def check_uv() -> CheckResult:
    """Check that UV package manager is available.

    Returns:
        CheckResult with pass/fail and version info.
    """
    try:
        result = subprocess.run(['uv', '--version'], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            version = result.stdout.strip()
            return CheckResult(name='UV package manager', passed=True, message=version)
        else:
            return CheckResult(
                name='UV package manager',
                passed=False,
                message='uv --version returned non-zero exit code',
                remediation='Install UV: https://docs.astral.sh/uv/getting-started/installation/',
            )
    except FileNotFoundError:
        return CheckResult(
            name='UV package manager',
            passed=False,
            message='NOT FOUND',
            remediation='Install UV: https://docs.astral.sh/uv/getting-started/installation/',
        )
    except subprocess.TimeoutExpired:
        return CheckResult(
            name='UV package manager',
            passed=False,
            message='Timeout while running uv --version',
            remediation='Check UV installation and try again',
        )
    except Exception as e:
        return CheckResult(
            name='UV package manager',
            passed=False,
            message=f'Error running uv: {e}',
            remediation='Install UV: https://docs.astral.sh/uv/getting-started/installation/',
        )


def check_claude() -> CheckResult:
    """Check that Claude Code CLI is available.

    Returns:
        CheckResult with pass/fail and version info.
    """
    # Use shutil.which to find the full path (handles Windows npm paths)
    claude_path = shutil.which('claude')
    if not claude_path:
        return CheckResult(
            name='Claude Code CLI',
            passed=False,
            message='NOT FOUND',
            remediation='Install Claude Code: https://claude.ai/code',
        )

    try:
        result = subprocess.run(
            [claude_path, '--version'], capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            version = result.stdout.strip()
            return CheckResult(name='Claude Code CLI', passed=True, message=version)
        else:
            return CheckResult(
                name='Claude Code CLI',
                passed=False,
                message='claude --version returned non-zero exit code',
                remediation='Install Claude Code: https://claude.ai/code',
            )
    except FileNotFoundError:
        return CheckResult(
            name='Claude Code CLI',
            passed=False,
            message='NOT FOUND',
            remediation='Install Claude Code: https://claude.ai/code',
        )
    except subprocess.TimeoutExpired:
        return CheckResult(
            name='Claude Code CLI',
            passed=False,
            message='Timeout while running claude --version',
            remediation='Check Claude installation and try again',
        )
    except Exception as e:
        return CheckResult(
            name='Claude Code CLI',
            passed=False,
            message=f'Error running claude: {e}',
            remediation='Install Claude Code: https://claude.ai/code',
        )


def check_vault_path() -> CheckResult:
    """Check that VAULT_PATH environment variable is set and valid.

    Returns:
        CheckResult with pass/fail and path info.
    """
    vault_path_str = os.environ.get('VAULT_PATH')
    if not vault_path_str:
        return CheckResult(
            name='VAULT_PATH',
            passed=False,
            message='Not set',
            remediation='Set VAULT_PATH environment variable: export VAULT_PATH=/path/to/vault',
        )

    vault_path = Path(vault_path_str)
    if not vault_path.exists():
        return CheckResult(
            name='VAULT_PATH',
            passed=False,
            message=f'Path does not exist: {vault_path}',
            remediation='Create the vault directory or run: uv run python scripts/setup_vault.py',
        )

    if not vault_path.is_dir():
        return CheckResult(
            name='VAULT_PATH',
            passed=False,
            message=f'Path exists but is not a directory: {vault_path}',
            remediation='VAULT_PATH must point to a directory, not a file',
        )

    return CheckResult(name='VAULT_PATH', passed=True, message=str(vault_path))


def check_vault_structure(vault_path: Path) -> CheckResult:
    """Check that all required vault folders exist.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail and details of missing folders.
    """
    # Get required imports
    vault_manager_cls, folder_names, _ = _get_imports()

    vault_manager = vault_manager_cls(vault_path)
    missing_folders = vault_manager.validate_structure()

    if not missing_folders:
        return CheckResult(
            name='Vault structure', passed=True, message=f'All {len(folder_names)} folders present'
        )
    else:
        return CheckResult(
            name='Vault structure',
            passed=False,
            message=f'Missing: {", ".join(missing_folders)}',
            remediation='Run: uv run python scripts/setup_vault.py',
        )


def check_dashboard(vault_path: Path) -> CheckResult:
    """Check that Dashboard.md exists in the vault.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
    dashboard_path = vault_path / 'Dashboard.md'
    exists = dashboard_path.exists()
    return CheckResult(
        name='Dashboard.md',
        passed=exists,
        message='Found' if exists else 'NOT FOUND',
        remediation='Run: uv run python scripts/setup_vault.py',
    )


def check_company_handbook(vault_path: Path) -> CheckResult:
    """Check that Company_Handbook.md exists in Config/.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
    handbook_path = vault_path / 'Config' / 'Company_Handbook.md'
    exists = handbook_path.exists()
    return CheckResult(
        name='Company Handbook',
        passed=exists,
        message='Found' if exists else 'NOT FOUND',
        remediation='Run: uv run python scripts/setup_vault.py',
    )


def check_gmail_credentials() -> CheckResult:
    """Check that Gmail credential environment variables are set.

    Supports two modes:
    1. GMAIL_CREDENTIALS_PATH - path to OAuth2 credentials.json file
    2. Individual env vars: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN

    Does NOT validate the actual credentials (that would require network access).

    Returns:
        CheckResult with pass/fail.
    """
    # Check for individual env vars first (newer method)
    client_id = os.environ.get('GMAIL_CLIENT_ID')
    client_secret = os.environ.get('GMAIL_CLIENT_SECRET')
    refresh_token = os.environ.get('GMAIL_REFRESH_TOKEN')

    if client_id and client_secret and refresh_token:
        return CheckResult(
            name='Gmail credentials',
            passed=True,
            message='Found (individual env vars)',
        )

    # Fall back to credentials file path (legacy method)
    creds_path_str = os.environ.get('GMAIL_CREDENTIALS_PATH')
    if not creds_path_str:
        return CheckResult(
            name='Gmail credentials',
            passed=False,
            message='Gmail credentials not configured',
            remediation='Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN '
            'or GMAIL_CREDENTIALS_PATH',
        )

    creds_path = Path(creds_path_str)
    if not creds_path.exists():
        return CheckResult(
            name='Gmail credentials',
            passed=False,
            message=f'Credentials file not found: {creds_path}',
            remediation=f'Credentials file not found: {creds_path}',
        )

    return CheckResult(name='Gmail credentials', passed=True, message='Found (credentials file)')


def report_dry_run_status() -> CheckResult:
    """Report the current DRY_RUN mode status.

    This is informational only — not a pass/fail check.

    Returns:
        CheckResult with is_info=True.
    """
    dry_run_value = os.environ.get('DRY_RUN', 'true').lower()
    if dry_run_value in {'true', '1', 'yes'}:
        message = 'ENABLED (safe mode)'
    else:
        message = 'DISABLED (live mode — actions will execute!)'

    return CheckResult(name='DRY_RUN mode', passed=None, message=message, is_info=True)


def check_disk_space(vault_path: Path, min_gb: float = 1.0) -> CheckResult:
    """Check that sufficient disk space is available.

    Args:
        vault_path: Path to check disk space for.
        min_gb: Minimum required free space in GB.

    Returns:
        CheckResult with pass/fail and free space info.
    """
    try:
        usage = shutil.disk_usage(vault_path)
        free_gb = usage.free / (1024**3)  # Convert bytes to GB

        if free_gb >= min_gb:
            return CheckResult(
                name='Disk space',
                passed=True,
                message=f'{free_gb:.1f} GB free (> {min_gb} GB required)',
            )
        else:
            return CheckResult(
                name='Disk space',
                passed=False,
                message=f'{free_gb:.1f} GB free (< {min_gb} GB required)',
                remediation='Free up disk space or choose a different vault location',
            )
    except OSError as e:
        return CheckResult(
            name='Disk space',
            passed=False,
            message=f'Error checking disk space: {e}',
            remediation='Check that the vault path is accessible',
        )


def check_log_writable(vault_path: Path) -> CheckResult:
    """Check that the Logs directory is writable.

    Attempts to create the Logs directory and write a test file,
    then cleans up.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
    log_dir = vault_path / 'Logs'
    test_file = log_dir / '.health_check_test'

    try:
        # Create the Logs directory if it doesn't exist
        log_dir.mkdir(exist_ok=True)

        # Try to write a test file
        test_file.write_text('test', encoding='utf-8')

        # Clean up the test file
        test_file.unlink()

        return CheckResult(name='Log directory', passed=True, message='Writable')
    except OSError as e:
        return CheckResult(
            name='Log directory',
            passed=False,
            message=f'Not writable: {e}',
            remediation='Check permissions on the vault Logs directory',
        )


def format_check_result(result: CheckResult) -> str:
    """Format a single check result for console display.

    Args:
        result: The check result to format.

    Returns:
        Formatted string with indicator and details.
    """
    name = result.name
    message = result.message

    # Format based on the result type
    if result.is_info:
        formatted = f'  [INFO] {name:<25s} {message}'
    elif result.passed:
        formatted = f'  [PASS] {name:<25s} {message}'
    else:
        formatted = f'  [FAIL] {name:<25s} {message}'

    # Add remediation if present
    if result.remediation:
        formatted += f'\n     → {result.remediation}'

    return formatted


def run_all_checks(vault_path: Path | None = None) -> list[CheckResult]:
    """Run all health checks and return results.

    Runs environment checks first (Python, UV, Claude, vault path),
    then vault-dependent checks if vault_path is valid.

    Args:
        vault_path: Path to the vault. If None, vault-dependent
            checks are skipped.

    Returns:
        List of all CheckResult objects.
    """
    results: list[CheckResult] = []

    # Run environment checks first
    results.append(check_python_version())
    results.append(check_uv())
    results.append(check_claude())
    results.append(check_vault_path())

    # Determine vault_path from environment if not provided
    effective_vault_path = vault_path
    if not effective_vault_path and results[3].passed:
        effective_vault_path = Path(os.environ.get('VAULT_PATH', ''))

    # Run vault-dependent checks if we have a valid vault path
    if effective_vault_path and effective_vault_path.exists() and effective_vault_path.is_dir():
        results.append(check_vault_structure(effective_vault_path))
        results.append(check_dashboard(effective_vault_path))
        results.append(check_company_handbook(effective_vault_path))
        results.append(check_disk_space(effective_vault_path))
        results.append(check_log_writable(effective_vault_path))

    # Run credential/mode checks (always)
    results.append(check_gmail_credentials())
    results.append(report_dry_run_status())

    return results


def display_results(results: list[CheckResult]) -> bool:
    """Display all check results and return overall pass/fail.

    Args:
        results: List of check results to display.

    Returns:
        True if all non-info checks passed, False otherwise.
    """
    # Print header
    print(
        '╔══════════════════════════════════════════════════════╗'
    )  # print() used intentionally for CLI display
    print(
        '║          AI Employee — Pre-flight Health Check       ║'
    )  # print() used intentionally for CLI display
    print(
        '╚══════════════════════════════════════════════════════╝'
    )  # print() used intentionally for CLI display

    # Print each result
    for result in results:
        formatted = format_check_result(result)
        print(formatted)  # print() used intentionally for CLI display

    # Count results
    passed = sum(1 for r in results if r.passed is True)
    failed = sum(1 for r in results if r.passed is False)
    info = sum(1 for r in results if r.is_info)
    total_non_info = len(results) - info

    # Print separator and summary
    print(
        '──────────────────────────────────────────────────────'
    )  # print() used intentionally for CLI display
    print(
        f'  Result: {passed}/{total_non_info} checks passed, {failed} failed, {info} info'
    )  # print() used intentionally for CLI display

    if failed == 0:
        print('  Status: ✅ ALL CHECKS PASSED')  # print() used intentionally for CLI display
        overall_success = True
    else:
        print(
            '  Status: ❌ SOME CHECKS FAILED — fix issues above'
        )  # print() used intentionally for CLI display
        overall_success = False

    print(
        '──────────────────────────────────────────────────────'
    )  # print() used intentionally for CLI display

    return overall_success


def main() -> None:
    """Entry point for the health check script.

    Runs all checks, displays results, and exits with
    appropriate exit code (0 = all pass, 1 = failures).
    """
    # Get required imports
    _, _, setup_logging = _get_imports()

    # Load .env file if present (supports python-dotenv)
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass  # dotenv not installed, use existing env vars

    # Setup logging to console only (no file output for health checks)
    setup_logging(level=logging.INFO)

    # Parse arguments
    parser = argparse.ArgumentParser(description='AI Employee Health Check')
    parser.add_argument(
        '--vault-path', help='Path to the vault directory (alternative to VAULT_PATH env var)'
    )
    args = parser.parse_args()

    # Determine vault path from arg or environment
    vault_path = None
    if args.vault_path:
        vault_path = Path(args.vault_path)
    elif 'VAULT_PATH' in os.environ:
        vault_path = Path(os.environ['VAULT_PATH'])

    # Print a header before running checks
    print()  # print() used intentionally for CLI display
    logger = logging.getLogger(__name__)
    logger.info('Starting health checks...')

    # Run checks and display results
    results = run_all_checks(vault_path)
    success = display_results(results)

    # Exit with appropriate code
    if success:
        logger.info('Health checks completed: all passed')
        sys.exit(0)
    else:
        logger.error('Health checks completed: some failed')
        sys.exit(1)


if __name__ == '__main__':
    main()
