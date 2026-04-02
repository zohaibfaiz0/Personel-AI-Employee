# Current Task: 1.13 — Health Check Script

## Objective
Create the pre-flight health check script that verifies all prerequisites and configuration before the AI Employee system starts. This script is run by the user to diagnose issues — it checks Python version, tool availability, vault structure, credentials, disk space, and more. Each check reports PASS/FAIL/INFO with clear remediation instructions on failure.

This is the LAST task in Phase 1 (Foundation). After this, the Phase 1 Gate Checklist should be verified.

## Files to Create

### 1. Script File
**Path:** `scripts/health_check.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_health_check.py`
**Action:** Create new file

---

## Dependencies

```python
import argparse
import logging
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ai_employee.exceptions import ConfigurationError
from ai_employee.utils.vault import VaultManager, FOLDER_NAMES
from ai_employee.utils.logging_config import setup_logging
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/security.py`
- `specs/bronze-tier/breakdown/refs/vault.py`

---

## Script Overview

The health check script runs a series of independent checks and reports results with visual indicators:

```
╔══════════════════════════════════════════════════════╗
║          AI Employee — Pre-flight Health Check       ║
╚══════════════════════════════════════════════════════╝

  ✅ Python version ........... 3.13.2 (>= 3.13 required)
  ✅ UV package manager ....... v0.5.1
  ❌ Claude Code CLI .......... NOT FOUND
     → Install Claude Code: https://claude.ai/code
     → Or: npm install -g @anthropic-ai/claude-code
  ✅ VAULT_PATH ............... /Users/me/vault
  ✅ Vault structure .......... All 10 folders present
  ✅ Dashboard.md ............. Found
  ✅ Company Handbook ......... Found
  ❌ Gmail credentials ........ GMAIL_CREDENTIALS_PATH not set
     → Set GMAIL_CREDENTIALS_PATH to your OAuth2 credentials.json
  ℹ️  DRY_RUN mode ............ ENABLED (safe mode)
  ✅ Disk space ............... 45.2 GB free (> 1 GB required)
  ✅ Log directory ............ Writable

──────────────────────────────────────────────────────
  Result: 8/10 checks passed, 2 failed, 1 info
  Status: ❌ SOME CHECKS FAILED — fix issues above
──────────────────────────────────────────────────────
```

---

## Data Model

```python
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
```

---

## Check Functions to Implement

### 1. check_python_version

```python
def check_python_version() -> CheckResult:
    """Check that Python version is >= 3.13.

    Returns:
        CheckResult with pass/fail and version info.
    """
```

**Behavior:**
- Get `sys.version_info`
- Pass if major >= 3 AND minor >= 13
- Message: `f'{major}.{minor}.{micro} (>= 3.13 required)'`
- Remediation on fail: `'Install Python 3.13+: https://www.python.org/downloads/'`

---

### 2. check_uv

```python
def check_uv() -> CheckResult:
    """Check that UV package manager is available.

    Returns:
        CheckResult with pass/fail and version info.
    """
```

**Behavior:**
- Run `subprocess.run(['uv', '--version'], capture_output=True, text=True, timeout=10)`
- Pass if return code is 0
- Message: stdout.strip() (contains version)
- On `FileNotFoundError`: fail, remediation `'Install UV: https://docs.astral.sh/uv/getting-started/installation/'`
- On timeout or other error: fail with appropriate message

---

### 3. check_claude

```python
def check_claude() -> CheckResult:
    """Check that Claude Code CLI is available.

    Returns:
        CheckResult with pass/fail and version info.
    """
```

**Behavior:**
- Run `subprocess.run(['claude', '--version'], capture_output=True, text=True, timeout=10)`
- Pass if return code is 0
- Message: stdout.strip()
- On `FileNotFoundError`: fail, remediation `'Install Claude Code: https://claude.ai/code'`
- On timeout or other error: fail

---

### 4. check_vault_path

```python
def check_vault_path() -> CheckResult:
    """Check that VAULT_PATH environment variable is set and valid.

    Returns:
        CheckResult with pass/fail and path info.
    """
```

**Behavior:**
- Read `os.environ.get('VAULT_PATH')`
- If not set: fail, remediation `'Set VAULT_PATH environment variable: export VAULT_PATH=/path/to/vault'`
- If set but path doesn't exist: fail, remediation `'Create the vault directory or run: uv run python scripts/setup_vault.py'`
- If set but not a directory: fail, remediation `'VAULT_PATH must point to a directory, not a file'`
- If valid: pass, message shows the path

---

### 5. check_vault_structure

```python
def check_vault_structure(vault_path: Path) -> CheckResult:
    """Check that all required vault folders exist.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail and details of missing folders.
    """
```

**Behavior:**
- Create `VaultManager(vault_path)` and call `validate_structure()`
- If no missing folders: pass, `f'All {len(FOLDER_NAMES)} folders present'`
- If missing: fail, message lists missing folders, remediation `'Run: uv run python scripts/setup_vault.py'`

---

### 6. check_dashboard

```python
def check_dashboard(vault_path: Path) -> CheckResult:
    """Check that Dashboard.md exists in the vault.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
```

**Behavior:**
- Check `(vault_path / 'Dashboard.md').exists()`
- Pass/fail accordingly
- Remediation: `'Run: uv run python scripts/setup_vault.py'`

---

### 7. check_company_handbook

```python
def check_company_handbook(vault_path: Path) -> CheckResult:
    """Check that Company_Handbook.md exists in Config/.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
```

**Behavior:**
- Check `(vault_path / 'Config' / 'Company_Handbook.md').exists()`
- Pass/fail accordingly
- Remediation: `'Run: uv run python scripts/setup_vault.py'`

---

### 8. check_gmail_credentials

```python
def check_gmail_credentials() -> CheckResult:
    """Check that Gmail credential environment variables are set.

    Checks for GMAIL_CREDENTIALS_PATH env var. Does NOT validate
    the actual credentials (that would require network access).

    Returns:
        CheckResult with pass/fail.
    """
```

**Behavior:**
- Check `os.environ.get('GMAIL_CREDENTIALS_PATH')`
- If not set: fail, remediation `'Set GMAIL_CREDENTIALS_PATH to your OAuth2 credentials.json file'`
- If set but file doesn't exist: fail, remediation `f'Credentials file not found: {path}'`
- If set and file exists: pass

---

### 9. report_dry_run_status

```python
def report_dry_run_status() -> CheckResult:
    """Report the current DRY_RUN mode status.

    This is informational only — not a pass/fail check.

    Returns:
        CheckResult with is_info=True.
    """
```

**Behavior:**
- Read `os.environ.get('DRY_RUN', 'true')`
- If value is in `{'true', '1', 'yes'}` (case-insensitive): message = `'ENABLED (safe mode)'`
- Otherwise: message = `'DISABLED (live mode — actions will execute!)'`
- Return with `is_info=True`, `passed=None`

---

### 10. check_disk_space

```python
def check_disk_space(vault_path: Path, min_gb: float = 1.0) -> CheckResult:
    """Check that sufficient disk space is available.

    Args:
        vault_path: Path to check disk space for.
        min_gb: Minimum required free space in GB.

    Returns:
        CheckResult with pass/fail and free space info.
    """
```

**Behavior:**
- Use `shutil.disk_usage(vault_path)`
- Calculate free GB: `usage.free / (1024 ** 3)`
- Pass if `free_gb >= min_gb`
- Message: `f'{free_gb:.1f} GB free (> {min_gb} GB required)'`
- Remediation on fail: `'Free up disk space or choose a different vault location'`

---

### 11. check_log_writable

```python
def check_log_writable(vault_path: Path) -> CheckResult:
    """Check that the Logs directory is writable.

    Attempts to create the Logs directory and write a test file,
    then cleans up.

    Args:
        vault_path: Path to the vault root.

    Returns:
        CheckResult with pass/fail.
    """
```

**Behavior:**
- Build log dir path: `vault_path / 'Logs'`
- Try: create directory, write a small test file, delete test file
- Pass if all succeed
- Fail on any `OSError` with remediation: `'Check permissions on the vault Logs directory'`

---

## Display and Orchestration

### 12. format_check_result

```python
def format_check_result(result: CheckResult) -> str:
    """Format a single check result for console display.

    Args:
        result: The check result to format.

    Returns:
        Formatted string with indicator and details.
    """
```

**Behavior:**
- Info checks: `f'  ℹ️  {name:<25s} {message}'`
- Passed checks: `f'  ✅ {name:<25s} {message}'`
- Failed checks: `f'  ❌ {name:<25s} {message}'`
- If remediation exists, add: `f'\n     → {remediation}'`

---

### 13. run_all_checks

```python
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
```

**Behavior:**
1. Run environment checks (always):
   - `check_python_version()`
   - `check_uv()`
   - `check_claude()`
   - `check_vault_path()`
2. Determine vault_path from check_vault_path result or parameter
3. If vault_path is valid, run vault-dependent checks:
   - `check_vault_structure(vault_path)`
   - `check_dashboard(vault_path)`
   - `check_company_handbook(vault_path)`
   - `check_disk_space(vault_path)`
   - `check_log_writable(vault_path)`
4. Run credential/mode checks (always):
   - `check_gmail_credentials()`
   - `report_dry_run_status()`
5. Return all results

---

### 14. display_results

```python
def display_results(results: list[CheckResult]) -> bool:
    """Display all check results and return overall pass/fail.

    Args:
        results: List of check results to display.

    Returns:
        True if all non-info checks passed, False otherwise.
    """
```

**Behavior:**
- Print header box
- Print each formatted result
- Count passed, failed, info
- Print separator
- Print summary line: `f'Result: {passed}/{total} checks passed, {failed} failed, {info} info'`
- Print status: `'✅ ALL CHECKS PASSED'` or `'❌ SOME CHECKS FAILED — fix issues above'`
- Return `failed == 0`

**IMPORTANT:** This is the ONE function in this module that MAY use `print()`. 
All check functions use `logging` for debug output. Only `display_results()` and the header display use `print()` because this is a CLI output script — the display IS the purpose.

Actually, per project rules, we should use `logging` even here. Let's use a dedicated logger and configure it with a simple format for CLI output. OR, since this is a script (not library code), we can use `print()` in `main()` and `display_results()` only. The CHEATSHEET says "NEVER print()" but the convention is for library code — scripts that are CLI tools can print for user display.

**Decision:** Use `print()` ONLY in `display_results()` and the banner display in `main()`. All check functions use `logger.debug()` for internal tracing. Add a comment: `# print() used intentionally for CLI output display`

---

### 15. main

```python
def main() -> None:
    """Entry point for the health check script.

    Runs all checks, displays results, and exits with
    appropriate exit code (0 = all pass, 1 = failures).
    """
```

**Behavior:**
1. Setup logging (console only, INFO level)
2. Parse optional `--vault-path` argument
3. Determine vault_path from arg → env var → None
4. Run `run_all_checks(vault_path)`
5. Display results with `display_results()`
6. `sys.exit(0)` if all passed, `sys.exit(1)` if any failed

---

## Module Structure

```python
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

_project_root = Path(__file__).resolve().parent.parent
if str(_project_root / 'src') not in sys.path:
    sys.path.insert(0, str(_project_root / 'src'))

from ai_employee.utils.vault import VaultManager, FOLDER_NAMES
from ai_employee.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """Result of a single health check."""
    name: str
    passed: bool | None = None
    message: str = ''
    remediation: str | None = None
    is_info: bool = False


def check_python_version() -> CheckResult: ...
def check_uv() -> CheckResult: ...
def check_claude() -> CheckResult: ...
def check_vault_path() -> CheckResult: ...
def check_vault_structure(vault_path: Path) -> CheckResult: ...
def check_dashboard(vault_path: Path) -> CheckResult: ...
def check_company_handbook(vault_path: Path) -> CheckResult: ...
def check_gmail_credentials() -> CheckResult: ...
def report_dry_run_status() -> CheckResult: ...
def check_disk_space(vault_path: Path, min_gb: float = 1.0) -> CheckResult: ...
def check_log_writable(vault_path: Path) -> CheckResult: ...
def format_check_result(result: CheckResult) -> str: ...
def run_all_checks(vault_path: Path | None = None) -> list[CheckResult]: ...
def display_results(results: list[CheckResult]) -> bool: ...
def main() -> None: ...


if __name__ == '__main__':
    main()
```

---

## Tests to Implement

### tests/unit/test_health_check.py

```python
"""Tests for health check script."""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

_scripts_dir = Path(__file__).resolve().parent.parent.parent / 'scripts'
if str(_scripts_dir) not in sys.path:
    sys.path.insert(0, str(_scripts_dir))

from health_check import (
    CheckResult,
    check_claude,
    check_company_handbook,
    check_dashboard,
    check_disk_space,
    check_gmail_credentials,
    check_log_writable,
    check_python_version,
    check_uv,
    check_vault_path,
    check_vault_structure,
    display_results,
    format_check_result,
    report_dry_run_status,
    run_all_checks,
)
```

### Test Classes and Methods

```python
class TestCheckResult:
    """Tests for CheckResult dataclass."""

    def test_create_passed_result(self) -> None:
        """Test creating a passing check result."""

    def test_create_failed_result_with_remediation(self) -> None:
        """Test creating a failing result with remediation."""

    def test_create_info_result(self) -> None:
        """Test creating an info-only result."""

    def test_default_values(self) -> None:
        """Test default field values."""


class TestCheckPythonVersion:
    """Tests for check_python_version."""

    def test_passes_on_current_python(self) -> None:
        """Test that check passes on the current Python (must be >= 3.13)."""

    def test_result_includes_version_string(self) -> None:
        """Test that result message includes version numbers."""

    def test_result_name_is_set(self) -> None:
        """Test that the check has a descriptive name."""


class TestCheckUv:
    """Tests for check_uv."""

    @patch('subprocess.run')
    def test_passes_when_uv_available(self, mock_run: MagicMock) -> None:
        """Test that check passes when uv command succeeds."""

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_fails_when_uv_missing(self, mock_run: MagicMock) -> None:
        """Test that check fails when uv is not installed."""

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_remediation_on_failure(self, mock_run: MagicMock) -> None:
        """Test that failure includes installation instructions."""


class TestCheckClaude:
    """Tests for check_claude."""

    @patch('subprocess.run')
    def test_passes_when_claude_available(self, mock_run: MagicMock) -> None:
        """Test that check passes when claude command succeeds."""

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_fails_when_claude_missing(self, mock_run: MagicMock) -> None:
        """Test that check fails when claude is not installed."""

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_remediation_on_failure(self, mock_run: MagicMock) -> None:
        """Test that failure includes installation URL."""


class TestCheckVaultPath:
    """Tests for check_vault_path."""

    def test_passes_when_valid_directory(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check passes when VAULT_PATH is a valid directory."""

    def test_fails_when_not_set(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when VAULT_PATH is not set."""

    def test_fails_when_path_not_exists(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when VAULT_PATH points to nonexistent dir."""

    def test_remediation_when_not_set(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that failure includes export instructions."""


class TestCheckVaultStructure:
    """Tests for check_vault_structure."""

    def test_passes_with_complete_structure(self, sample_vault: Path) -> None:
        """Test that check passes when all folders exist."""

    def test_fails_with_missing_folders(self, tmp_path: Path) -> None:
        """Test that check fails when folders are missing."""

    def test_message_lists_missing_folders(self, tmp_path: Path) -> None:
        """Test that failure message identifies missing folders."""


class TestCheckDashboard:
    """Tests for check_dashboard."""

    def test_passes_when_exists(self, sample_vault: Path) -> None:
        """Test that check passes when Dashboard.md exists."""

    def test_fails_when_missing(self, tmp_path: Path) -> None:
        """Test that check fails when Dashboard.md is missing."""


class TestCheckCompanyHandbook:
    """Tests for check_company_handbook."""

    def test_passes_when_exists(self, sample_vault: Path) -> None:
        """Test that check passes when handbook exists."""

    def test_fails_when_missing(self, tmp_path: Path) -> None:
        """Test that check fails when handbook is missing."""


class TestCheckGmailCredentials:
    """Tests for check_gmail_credentials."""

    def test_passes_when_set_and_file_exists(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check passes when creds path is set and file exists."""

    def test_fails_when_not_set(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when env var is not set."""

    def test_fails_when_file_missing(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when creds file doesn't exist."""


class TestReportDryRunStatus:
    """Tests for report_dry_run_status."""

    def test_reports_enabled_when_true(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN=true is reported as enabled."""

    def test_reports_disabled_when_false(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN=false is reported as disabled."""

    def test_reports_enabled_when_unset(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that unset DRY_RUN defaults to enabled."""

    def test_is_info_check(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that result has is_info=True."""


class TestCheckDiskSpace:
    """Tests for check_disk_space."""

    def test_passes_with_sufficient_space(self, tmp_path: Path) -> None:
        """Test that check passes when enough space is available."""

    def test_message_includes_free_space(self, tmp_path: Path) -> None:
        """Test that message shows free GB amount."""


class TestCheckLogWritable:
    """Tests for check_log_writable."""

    def test_passes_when_writable(self, sample_vault: Path) -> None:
        """Test that check passes when Logs dir is writable."""

    def test_cleans_up_test_file(self, sample_vault: Path) -> None:
        """Test that test file is cleaned up after check."""


class TestFormatCheckResult:
    """Tests for format_check_result."""

    def test_passed_result_has_checkmark(self) -> None:
        """Test that passed result shows ✅."""

    def test_failed_result_has_x(self) -> None:
        """Test that failed result shows ❌."""

    def test_info_result_has_info_icon(self) -> None:
        """Test that info result shows ℹ️."""

    def test_failed_with_remediation_shows_arrow(self) -> None:
        """Test that remediation is shown with → prefix."""


class TestDisplayResults:
    """Tests for display_results."""

    def test_returns_true_when_all_pass(self) -> None:
        """Test that True is returned when all checks pass."""

    def test_returns_false_when_any_fail(self) -> None:
        """Test that False is returned when any check fails."""

    def test_info_checks_dont_affect_result(self) -> None:
        """Test that info-only checks don't count as failures."""


class TestRunAllChecks:
    """Tests for run_all_checks."""

    def test_returns_list_of_check_results(self, sample_vault: Path) -> None:
        """Test that function returns a list of CheckResult objects."""

    def test_includes_python_version_check(self, sample_vault: Path) -> None:
        """Test that Python version is checked."""

    def test_includes_vault_checks_when_path_provided(
        self, sample_vault: Path,
    ) -> None:
        """Test that vault-dependent checks run when vault_path provided."""

    def test_skips_vault_checks_when_no_path(self) -> None:
        """Test that vault checks are skipped when no vault_path."""
```

---

## Completion Checklist

- [ ] `scripts/health_check.py` has module-level docstring with usage examples
- [ ] `CheckResult` dataclass defined with name, passed, message, remediation, is_info
- [ ] 11 individual check functions implemented
- [ ] `check_python_version()` checks >= 3.13
- [ ] `check_uv()` runs `uv --version` subprocess
- [ ] `check_claude()` runs `claude --version` subprocess
- [ ] `check_vault_path()` validates VAULT_PATH env var
- [ ] `check_vault_structure()` uses VaultManager.validate_structure()
- [ ] `check_dashboard()` checks Dashboard.md exists
- [ ] `check_company_handbook()` checks Config/Company_Handbook.md exists
- [ ] `check_gmail_credentials()` checks GMAIL_CREDENTIALS_PATH env var
- [ ] `report_dry_run_status()` reports info-only DRY_RUN status
- [ ] `check_disk_space()` checks >= 1 GB free
- [ ] `check_log_writable()` tests write access to Logs/
- [ ] `format_check_result()` formats with ✅/❌/ℹ️ indicators
- [ ] `run_all_checks()` orchestrates all checks in order
- [ ] `display_results()` prints formatted output and returns bool
- [ ] `main()` handles CLI args and exit codes
- [ ] Failed checks include remediation instructions
- [ ] `if __name__ == '__main__': main()` at bottom
- [ ] All functions have type hints and Google-style docstrings
- [ ] Subprocess calls are mocked in tests (no real `claude` or `uv` invocation in tests)
- [ ] Environment variable tests use `monkeypatch`
- [ ] `encoding='utf-8'` on any file operations
- [ ] Single quotes used throughout
- [ ] `tests/unit/test_health_check.py` created with module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] All tests pass: `uv run pytest tests/unit/test_health_check.py -v`
- [ ] Linting passes: `uv run ruff check scripts/health_check.py tests/unit/test_health_check.py`
- [ ] Type checking passes: `uv run pyright scripts/health_check.py`
- [ ] Git commit: `feat(health): pre-flight health check script`