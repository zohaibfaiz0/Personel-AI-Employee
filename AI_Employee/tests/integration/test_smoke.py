"""Final integration smoke test for Bronze Tier v0.1.0.

This module provides end-to-end smoke testing of the running AI Employee
system. It runs the full system in a separate thread with mocked external
dependencies (Claude CLI), verifies startup, file processing, and
dashboard generation.

The test is designed to be robust:
- Uses daemon threads that won't block exit on failure
- Mocks ClaudeInterface to ensure deterministic behavior
- Verifies core functionality without testing shutdown complexity
"""

import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_employee.reasoning.claude_interface import ReasoningResult
from ai_employee.utils.vault import VaultManager

# Timeout for the smoke test startup in seconds
STARTUP_TIMEOUT = 5

# Time to wait for processing after file drop
PROCESSING_WAIT = 3


class TestBronzeTierSmoke:
    """End-to-end smoke test of the running system.

    Tests the complete system lifecycle from startup through file
    processing, mocking only external dependencies (Claude CLI).
    Uses daemon threads to ensure tests can complete even if
    the system encounters errors.
    """

    def test_day_in_the_life(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Simulate a running system processing a file.

        This test:
        1. Creates a temp vault and drop folder
        2. Configures environment via monkeypatch
        3. Starts main() in a background daemon thread
        4. Waits for Dashboard.md creation (startup verification)
        5. Drops a file into the watched folder
        6. Verifies file pickup and processing
        7. Verifies Dashboard contains system status

        Args:
            tmp_path: Pytest temporary directory.
            monkeypatch: Pytest monkeypatch for environment variables.
        """
        # 1. Setup Environment
        vault_path = tmp_path / 'vault'
        drop_folder = tmp_path / 'drop'
        drop_folder.mkdir(parents=True, exist_ok=True)

        # Configure via environment variables
        monkeypatch.setenv('VAULT_PATH', str(vault_path))
        monkeypatch.setenv('DROP_FOLDER', str(drop_folder))
        monkeypatch.setenv('SCAN_INTERVAL', '1')
        monkeypatch.setenv('CHECK_INTERVAL', '1')
        monkeypatch.setenv('DASHBOARD_INTERVAL', '1')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')  # Disable web dashboard in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')  # Disable MCP clients in tests

        # Create mock reasoning result
        mock_reasoning = ReasoningResult(
            analysis='File detected in drop folder for processing.',
            priority_assessment='Medium priority — routine file processing.',
            recommended_actions='1. Analyze file content.\n2. Process as needed.',
            approval_requests=[
                {
                    'action_type': 'create_file',
                    'description': 'Create output file from input',
                    'risk_level': 'low',
                    'reasoning': 'Routine file processing task.',
                },
            ],
            raw_response='### Analysis\nFile detected...',
            duration_ms=1500,
            used_fallback=False,
        )

        # Track if main() crashed
        main_exception: list[Exception | None] = [None]

        def run_system() -> None:
            """Run main() in background thread with error tracking."""
            try:
                # Import inside thread to pick up env vars
                from ai_employee.__main__ import main

                main()
            except SystemExit:
                # Normal exit, not an error
                pass
            except Exception as e:
                # Track any unexpected exceptions
                main_exception[0] = e

        # 2. Start System in Thread with mocks
        with (
            patch(
                'ai_employee.reasoning.claude_interface.ClaudeInterface.reason_about_task',
                return_value=mock_reasoning,
            ),
            patch(
                'ai_employee.reasoning.claude_interface.ClaudeInterface.is_available',
                return_value=True,
            ),
        ):
            system_thread = threading.Thread(target=run_system, daemon=True)
            system_thread.start()

            # 3. Wait for Startup (Dashboard creation)
            dashboard_path = vault_path / 'Dashboard.md'
            startup_deadline = time.monotonic() + STARTUP_TIMEOUT

            while not dashboard_path.exists():
                if time.monotonic() > startup_deadline:
                    # Check if main() crashed
                    if main_exception[0] is not None:
                        pytest.fail(f'main() crashed during startup: {main_exception[0]}')
                    pytest.fail(
                        f'Dashboard.md not created within {STARTUP_TIMEOUT}s timeout',
                    )
                time.sleep(0.1)

        # Verify SYSTEM_HEALTH.md also created
        assert (vault_path / 'SYSTEM_HEALTH.md').exists(), (
            'SYSTEM_HEALTH.md should be created on startup'
        )

        # 4. Drop a File into the watched folder
        input_file = drop_folder / 'test_input.txt'
        input_file.write_text('This is test input data for processing.\n', encoding='utf-8')

        # 5. Wait for Processing
        time.sleep(PROCESSING_WAIT)

        # Check if main() crashed during processing
        if main_exception[0] is not None:
            pytest.fail(f'main() crashed during processing: {main_exception[0]}')

        # 6. Verify file was picked up (no longer in drop folder)
        # Note: FilesystemWatcher COPIES files, doesn't move them
        # So we check if it was processed into the vault

        # Initialize vault manager to check state
        vm = VaultManager(vault_path)

        # Check vault state - file should have entered the system
        # It might be in various stages depending on timing
        inbox_count = vm.count_files('Inbox')
        needs_action_count = vm.count_files('Needs_Action')
        plans_count = vm.count_files('Plans')
        pending_approval_count = vm.count_files('Pending_Approval')

        total_in_pipeline = inbox_count + needs_action_count + plans_count + pending_approval_count

        # The file should have been detected and a task created
        # Either in Inbox (just detected) or further along
        assert total_in_pipeline >= 1, (
            f'Expected at least 1 file in pipeline, found: '
            f'Inbox={inbox_count}, Needs_Action={needs_action_count}, '
            f'Plans={plans_count}, Pending_Approval={pending_approval_count}'
        )

        # 7. Verify Dashboard Updated
        dashboard_content = dashboard_path.read_text(encoding='utf-8')
        assert 'System Status' in dashboard_content or 'Dashboard' in dashboard_content, (
            'Dashboard should contain system status information'
        )

    def test_system_startup_creates_vault_structure(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that system creates vault structure on startup.

        Verifies that all required vault folders are created
        when the system starts for the first time.

        Args:
            tmp_path: Pytest temporary directory.
            monkeypatch: Pytest monkeypatch for environment variables.
        """
        vault_path = tmp_path / 'vault'

        monkeypatch.setenv('VAULT_PATH', str(vault_path))
        monkeypatch.setenv('SCAN_INTERVAL', '1')
        monkeypatch.setenv('CHECK_INTERVAL', '1')
        monkeypatch.setenv('DASHBOARD_INTERVAL', '1')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')  # Disable web dashboard in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')  # Disable MCP clients in tests

        main_exception: list[Exception | None] = [None]

        def run_system() -> None:
            """Run main() in background thread with error tracking."""
            try:
                from ai_employee.__main__ import main

                main()
            except SystemExit:
                pass
            except Exception as e:
                main_exception[0] = e

        with patch(
            'ai_employee.reasoning.claude_interface.ClaudeInterface.is_available',
            return_value=True,
        ):
            system_thread = threading.Thread(target=run_system, daemon=True)
            system_thread.start()

            # Wait for vault structure creation
            deadline = time.monotonic() + STARTUP_TIMEOUT
            while not (vault_path / 'Inbox').exists():
                if time.monotonic() > deadline:
                    if main_exception[0] is not None:
                        pytest.fail(f'main() crashed: {main_exception[0]}')
                    pytest.fail('Vault structure not created within timeout')
                time.sleep(0.1)

        # Verify all required folders exist
        required_folders = [
            'Inbox',
            'Needs_Action',
            'Plans',
            'Pending_Approval',
            'Approved',
            'In_Progress',
            'Done',
            'Rejected',
            'Logs',
            'Config',
        ]

        for folder in required_folders:
            folder_path = vault_path / folder
            assert folder_path.exists(), f'Required folder {folder} should exist'
            assert folder_path.is_dir(), f'{folder} should be a directory'

        # Verify Inbox/attachments exists
        assert (vault_path / 'Inbox' / 'attachments').exists(), 'Inbox/attachments should exist'

    def test_dashboard_generated_on_startup(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that Dashboard.md is generated on system startup.

        Args:
            tmp_path: Pytest temporary directory.
            monkeypatch: Pytest monkeypatch for environment variables.
        """
        vault_path = tmp_path / 'vault'

        monkeypatch.setenv('VAULT_PATH', str(vault_path))
        monkeypatch.setenv('SCAN_INTERVAL', '1')
        monkeypatch.setenv('CHECK_INTERVAL', '1')
        monkeypatch.setenv('DASHBOARD_INTERVAL', '1')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')  # Disable web dashboard in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')  # Disable MCP clients in tests

        main_exception: list[Exception | None] = [None]

        def run_system() -> None:
            """Run main() in background thread."""
            try:
                from ai_employee.__main__ import main

                main()
            except SystemExit:
                pass
            except Exception as e:
                main_exception[0] = e

        with patch(
            'ai_employee.reasoning.claude_interface.ClaudeInterface.is_available',
            return_value=True,
        ):
            system_thread = threading.Thread(target=run_system, daemon=True)
            system_thread.start()

            # Wait for Dashboard.md
            dashboard_path = vault_path / 'Dashboard.md'
            deadline = time.monotonic() + STARTUP_TIMEOUT

            while not dashboard_path.exists():
                if time.monotonic() > deadline:
                    if main_exception[0] is not None:
                        pytest.fail(f'main() crashed: {main_exception[0]}')
                    pytest.fail('Dashboard.md not created within timeout')
                time.sleep(0.1)

        # Verify Dashboard has content
        content = dashboard_path.read_text(encoding='utf-8')
        assert len(content) > 0, 'Dashboard.md should have content'
        assert '# ' in content or 'Dashboard' in content, 'Dashboard.md should be valid Markdown'

    def test_system_health_file_created(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is created on startup.

        Args:
            tmp_path: Pytest temporary directory.
            monkeypatch: Pytest monkeypatch for environment variables.
        """
        vault_path = tmp_path / 'vault'

        monkeypatch.setenv('VAULT_PATH', str(vault_path))
        monkeypatch.setenv('SCAN_INTERVAL', '1')
        monkeypatch.setenv('CHECK_INTERVAL', '1')
        monkeypatch.setenv('DASHBOARD_INTERVAL', '1')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')  # Disable web dashboard in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')  # Disable MCP clients in tests

        main_exception: list[Exception | None] = [None]

        def run_system() -> None:
            """Run main() in background thread."""
            try:
                from ai_employee.__main__ import main

                main()
            except SystemExit:
                pass
            except Exception as e:
                main_exception[0] = e

        with patch(
            'ai_employee.reasoning.claude_interface.ClaudeInterface.is_available',
            return_value=True,
        ):
            system_thread = threading.Thread(target=run_system, daemon=True)
            system_thread.start()

            # Wait for SYSTEM_HEALTH.md
            health_path = vault_path / 'SYSTEM_HEALTH.md'
            deadline = time.monotonic() + STARTUP_TIMEOUT

            while not health_path.exists():
                if time.monotonic() > deadline:
                    if main_exception[0] is not None:
                        pytest.fail(f'main() crashed: {main_exception[0]}')
                    pytest.fail('SYSTEM_HEALTH.md not created within timeout')
                time.sleep(0.1)

        # Verify SYSTEM_HEALTH has content
        content = health_path.read_text(encoding='utf-8')
        assert len(content) > 0, 'SYSTEM_HEALTH.md should have content'

    def test_main_returns_error_on_missing_vault_path(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that _load_configuration raises error when VAULT_PATH is missing.

        Args:
            monkeypatch: Pytest monkeypatch for environment variables.
        """
        from ai_employee.__main__ import _load_configuration
        from ai_employee.exceptions import ConfigurationError

        # Unset VAULT_PATH
        monkeypatch.delenv('VAULT_PATH', raising=False)

        # Mock load_dotenv to prevent .env file from re-loading VAULT_PATH
        with (
            patch('dotenv.load_dotenv', return_value=None),
            pytest.raises(ConfigurationError, match='VAULT_PATH'),
        ):
            _load_configuration()
