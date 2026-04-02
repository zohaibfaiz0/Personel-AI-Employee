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


class TestCheckResult:
    """Tests for CheckResult dataclass."""

    def test_create_passed_result(self) -> None:
        """Test creating a passing check result."""
        result = CheckResult(name='Test', passed=True, message='OK')
        assert result.name == 'Test'
        assert result.passed is True
        assert result.message == 'OK'

    def test_create_failed_result_with_remediation(self) -> None:
        """Test creating a failing result with remediation."""
        result = CheckResult(name='Test', passed=False, message='Failed', remediation='Fix it')
        assert result.passed is False
        assert result.remediation == 'Fix it'

    def test_create_info_result(self) -> None:
        """Test creating an info-only result."""
        result = CheckResult(name='Test', passed=None, message='Info', is_info=True)
        assert result.is_info is True
        assert result.passed is None

    def test_default_values(self) -> None:
        """Test default field values."""
        result = CheckResult(name='Test')
        assert result.message == ''
        assert result.remediation is None
        assert result.is_info is False
        assert result.passed is None


class TestCheckPythonVersion:
    """Tests for check_python_version."""

    def test_passes_on_current_python(self) -> None:
        """Test that check passes on the current Python (must be >= 3.13)."""
        result = check_python_version()
        assert result.passed is True
        assert result.name == 'Python version'
        assert '3.13' in result.message

    def test_result_includes_version_string(self) -> None:
        """Test that result message includes version numbers."""
        result = check_python_version()
        assert result.message.startswith('3.')
        assert 'required' in result.message

    def test_result_name_is_set(self) -> None:
        """Test that the check has a descriptive name."""
        result = check_python_version()
        assert result.name == 'Python version'


class TestCheckUv:
    """Tests for check_uv."""

    @patch('subprocess.run')
    def test_passes_when_uv_available(self, mock_run: MagicMock) -> None:
        """Test that check passes when uv command succeeds."""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = 'uv 0.5.1'
        mock_run.return_value = mock_result

        result = check_uv()
        assert result.passed is True
        assert result.message == 'uv 0.5.1'

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_fails_when_uv_missing(self, mock_run: MagicMock) -> None:
        """Test that check fails when uv is not installed."""
        result = check_uv()
        assert result.passed is False
        assert result.message == 'NOT FOUND'

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_remediation_on_failure(self, mock_run: MagicMock) -> None:
        """Test that failure includes installation instructions."""
        result = check_uv()
        assert 'Install UV' in result.remediation


class TestCheckClaude:
    """Tests for check_claude."""

    @patch('subprocess.run')
    def test_passes_when_claude_available(self, mock_run: MagicMock) -> None:
        """Test that check passes when claude command succeeds."""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = 'claude/0.1.0 win32-x64 node-v20.10.0'
        mock_run.return_value = mock_result

        result = check_claude()
        assert result.passed is True
        assert result.message == 'claude/0.1.0 win32-x64 node-v20.10.0'

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_fails_when_claude_missing(self, mock_run: MagicMock) -> None:
        """Test that check fails when claude is not installed."""
        result = check_claude()
        assert result.passed is False
        assert result.message == 'NOT FOUND'

    @patch('subprocess.run', side_effect=FileNotFoundError)
    def test_remediation_on_failure(self, mock_run: MagicMock) -> None:
        """Test that failure includes installation URL."""
        result = check_claude()
        assert 'Install Claude Code' in result.remediation


class TestCheckVaultPath:
    """Tests for check_vault_path."""

    def test_passes_when_valid_directory(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check passes when VAULT_PATH is a valid directory."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        result = check_vault_path()
        assert result.passed is True
        assert str(tmp_path) == result.message

    def test_fails_when_not_set(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when VAULT_PATH is not set."""
        if 'VAULT_PATH' in os.environ:
            monkeypatch.delenv('VAULT_PATH')
        result = check_vault_path()
        assert result.passed is False
        assert result.message == 'Not set'

    def test_fails_when_path_not_exists(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when VAULT_PATH points to nonexistent dir."""
        nonexistent_path = '/nonexistent/path'
        monkeypatch.setenv('VAULT_PATH', nonexistent_path)
        result = check_vault_path()
        assert result.passed is False
        assert 'does not exist' in result.message.lower()

    def test_remediation_when_not_set(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that failure includes export instructions."""
        if 'VAULT_PATH' in os.environ:
            monkeypatch.delenv('VAULT_PATH')
        result = check_vault_path()
        assert 'Set VAULT_PATH' in result.remediation


class TestCheckVaultStructure:
    """Tests for check_vault_structure."""

    def test_passes_with_complete_structure(self, sample_vault: Path) -> None:
        """Test that check passes when all folders exist."""
        result = check_vault_structure(sample_vault)
        assert result.passed is True
        assert 'All' in result.message and 'folders present' in result.message

    def test_fails_with_missing_folders(self, tmp_path: Path) -> None:
        """Test that check fails when folders are missing."""
        result = check_vault_structure(tmp_path)
        assert result.passed is False
        assert 'Missing:' in result.message

    def test_message_lists_missing_folders(self, tmp_path: Path) -> None:
        """Test that failure message identifies missing folders."""
        result = check_vault_structure(tmp_path)
        # Should mention at least some of the expected folders
        assert 'Inbox' in result.message or 'Needs_Action' in result.message


class TestCheckDashboard:
    """Tests for check_dashboard."""

    def test_passes_when_exists(self, sample_vault: Path) -> None:
        """Test that check passes when Dashboard.md exists."""
        result = check_dashboard(sample_vault)
        assert result.passed is True
        assert result.message == 'Found'

    def test_fails_when_missing(self, tmp_path: Path) -> None:
        """Test that check fails when Dashboard.md is missing."""
        result = check_dashboard(tmp_path)
        assert result.passed is False
        assert result.message == 'NOT FOUND'


class TestCheckCompanyHandbook:
    """Tests for check_company_handbook."""

    def test_passes_when_exists(self, sample_vault: Path) -> None:
        """Test that check passes when handbook exists."""
        result = check_company_handbook(sample_vault)
        assert result.passed is True
        assert result.message == 'Found'

    def test_fails_when_missing(self, tmp_path: Path) -> None:
        """Test that check fails when handbook is missing."""
        result = check_company_handbook(tmp_path)
        assert result.passed is False
        assert result.message == 'NOT FOUND'


class TestCheckGmailCredentials:
    """Tests for check_gmail_credentials."""

    def test_passes_when_set_and_file_exists(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check passes when creds path is set and file exists."""
        creds_file = tmp_path / 'creds.json'
        creds_file.write_text('{}', encoding='utf-8')
        monkeypatch.setenv('GMAIL_CREDENTIALS_PATH', str(creds_file))

        result = check_gmail_credentials()
        assert result.passed is True
        assert 'Found' in result.message

    def test_fails_when_not_set(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when env vars are not set."""
        # Unset all Gmail-related env vars
        for var in [
            'GMAIL_CREDENTIALS_PATH',
            'GMAIL_CLIENT_ID',
            'GMAIL_CLIENT_SECRET',
            'GMAIL_REFRESH_TOKEN',
        ]:
            monkeypatch.delenv(var, raising=False)

        result = check_gmail_credentials()
        assert result.passed is False
        assert 'not configured' in result.message.lower()

    def test_fails_when_file_missing(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that check fails when creds file doesn't exist."""
        # Unset individual env vars first to force file path check
        for var in ['GMAIL_CLIENT_ID', 'GMAIL_CLIENT_SECRET', 'GMAIL_REFRESH_TOKEN']:
            monkeypatch.delenv(var, raising=False)

        nonexistent_file = '/nonexistent/creds.json'
        monkeypatch.setenv('GMAIL_CREDENTIALS_PATH', nonexistent_file)

        result = check_gmail_credentials()
        assert result.passed is False
        assert 'not found' in result.message.lower()


class TestReportDryRunStatus:
    """Tests for report_dry_run_status."""

    def test_reports_enabled_when_true(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN=true is reported as enabled."""
        monkeypatch.setenv('DRY_RUN', 'true')
        result = report_dry_run_status()
        assert result.is_info is True
        assert result.passed is None
        assert 'ENABLED' in result.message

    def test_reports_disabled_when_false(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN=false is reported as disabled."""
        monkeypatch.setenv('DRY_RUN', 'false')
        result = report_dry_run_status()
        assert result.is_info is True
        assert 'DISABLED' in result.message

    def test_reports_enabled_when_unset(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that unset DRY_RUN defaults to enabled."""
        if 'DRY_RUN' in os.environ:
            monkeypatch.delenv('DRY_RUN')
        result = report_dry_run_status()
        assert 'ENABLED' in result.message

    def test_is_info_check(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that result has is_info=True."""
        result = report_dry_run_status()
        assert result.is_info is True
        assert result.passed is None


class TestCheckDiskSpace:
    """Tests for check_disk_space."""

    def test_passes_with_sufficient_space(self, sample_vault: Path) -> None:
        """Test that check passes when enough space is available."""
        result = check_disk_space(sample_vault, min_gb=0.0001)  # Very small requirement
        assert result.passed is True
        assert 'GB free' in result.message

    def test_message_includes_free_space(self, sample_vault: Path) -> None:
        """Test that message shows free GB amount."""
        result = check_disk_space(sample_vault, min_gb=0.0001)
        assert 'GB free' in result.message


class TestCheckLogWritable:
    """Tests for check_log_writable."""

    def test_passes_when_writable(self, sample_vault: Path) -> None:
        """Test that check passes when Logs dir is writable."""
        result = check_log_writable(sample_vault)
        assert result.passed is True
        assert result.message == 'Writable'

    def test_cleans_up_test_file(self, sample_vault: Path) -> None:
        """Test that test file is cleaned up after check."""
        # Before the check
        log_dir = sample_vault / 'Logs'
        test_file_before = log_dir / '.health_check_test'
        assert not test_file_before.exists()  # Should not exist initially

        # Run the check
        result = check_log_writable(sample_vault)

        # After the check
        assert result.passed is True
        assert not test_file_before.exists()  # Should be cleaned up


class TestFormatCheckResult:
    """Tests for format_check_result."""

    def test_passed_result_has_checkmark(self) -> None:
        """Test that passed result shows [PASS]."""
        result = CheckResult(name='Test', passed=True, message='OK')
        formatted = format_check_result(result)
        assert '[PASS]' in formatted

    def test_failed_result_has_x(self) -> None:
        """Test that failed result shows [FAIL]."""
        result = CheckResult(name='Test', passed=False, message='Failed')
        formatted = format_check_result(result)
        assert '[FAIL]' in formatted

    def test_info_result_has_info_icon(self) -> None:
        """Test that info result shows [INFO]."""
        result = CheckResult(name='Test', passed=None, message='Info', is_info=True)
        formatted = format_check_result(result)
        assert '[INFO]' in formatted

    def test_failed_with_remediation_shows_arrow(self) -> None:
        """Test that remediation is shown with → prefix."""
        result = CheckResult(name='Test', passed=False, message='Failed', remediation='Fix it')
        formatted = format_check_result(result)
        assert '→ Fix it' in formatted


class TestDisplayResults:
    """Tests for display_results."""

    def test_returns_true_when_all_pass(self) -> None:
        """Test that True is returned when all checks pass."""
        results = [
            CheckResult(name='Check 1', passed=True, message='OK'),
            CheckResult(name='Check 2', passed=True, message='OK'),
        ]
        success = display_results(results)
        assert success is True

    def test_returns_false_when_any_fail(self) -> None:
        """Test that False is returned when any check fails."""
        results = [
            CheckResult(name='Check 1', passed=True, message='OK'),
            CheckResult(name='Check 2', passed=False, message='Failed'),
            CheckResult(name='Check 3', passed=True, message='OK'),
        ]
        success = display_results(results)
        assert success is False

    def test_info_checks_dont_affect_result(self) -> None:
        """Test that info-only checks don't count as failures."""
        results = [
            CheckResult(name='Check 1', passed=True, message='OK'),
            CheckResult(name='Check 2', passed=None, message='Info', is_info=True),
            CheckResult(name='Check 3', passed=None, message='Info', is_info=True),
        ]
        success = display_results(results)
        assert success is True


class TestRunAllChecks:
    """Tests for run_all_checks."""

    def test_returns_list_of_check_results(self, sample_vault: Path) -> None:
        """Test that function returns a list of CheckResult objects."""
        results = run_all_checks(sample_vault)
        assert isinstance(results, list)
        assert all(isinstance(r, CheckResult) for r in results)

    def test_includes_python_version_check(self, sample_vault: Path) -> None:
        """Test that Python version is checked."""
        results = run_all_checks(sample_vault)
        python_checks = [r for r in results if r.name == 'Python version']
        assert len(python_checks) == 1

    def test_includes_vault_checks_when_path_provided(
        self,
        sample_vault: Path,
    ) -> None:
        """Test that vault-dependent checks run when vault_path provided."""
        results = run_all_checks(sample_vault)
        # Should include vault structure check
        vault_checks = [r for r in results if r.name == 'Vault structure']
        assert len(vault_checks) == 1

    def test_skips_vault_checks_when_no_path(self) -> None:
        """Test that vault checks are skipped when no vault_path."""
        # With no path provided, vault checks will be skipped based on path validation
        # If VAULT_PATH env var is not set, they won't run
