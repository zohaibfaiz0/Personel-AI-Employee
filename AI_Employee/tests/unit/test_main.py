"""Tests for system entry point module.

Tests the main entry point functions including configuration loading,
component setup, signal handling, and graceful shutdown.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import ConfigurationError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager


class TestLoadConfiguration:
    """Tests for _load_configuration function."""

    def test_loads_vault_path_from_env(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that VAULT_PATH is loaded from environment."""
        monkeypatch.setenv('VAULT_PATH', '/test/vault')

        # Mock load_dotenv to prevent .env file from overriding
        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['vault_path'] == '/test/vault'

    def test_missing_vault_path_raises(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing VAULT_PATH raises ConfigurationError."""
        # Ensure VAULT_PATH is not set
        monkeypatch.delenv('VAULT_PATH', raising=False)

        # Mock load_dotenv to prevent .env file from setting VAULT_PATH
        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            with pytest.raises(ConfigurationError, match=r'VAULT_PATH.*not set'):
                _load_configuration()

    def test_default_log_level_info(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that default log level is INFO."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['log_level'] == 'INFO'

    def test_custom_log_level(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that LOG_LEVEL env var is respected."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        monkeypatch.setenv('LOG_LEVEL', 'DEBUG')

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['log_level'] == 'DEBUG'

    def test_default_scan_interval(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that default scan_interval is 10."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['scan_interval'] == 10

    def test_custom_scan_interval(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that SCAN_INTERVAL env var is respected."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        monkeypatch.setenv('SCAN_INTERVAL', '30')

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['scan_interval'] == 30

    def test_gmail_disabled_by_default(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that Gmail is disabled by default."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['gmail_enabled'] is False

    def test_gmail_enabled_when_set(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that GMAIL_ENABLED=true enables Gmail."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        monkeypatch.setenv('GMAIL_ENABLED', 'true')

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['gmail_enabled'] is True

    def test_drop_folder_none_by_default(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that drop_folder is None by default."""
        # Ensure clean environment - delete any existing DROP_FOLDER
        monkeypatch.delenv('DROP_FOLDER', raising=False)
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))

        # Mock load_dotenv to prevent .env file from setting DROP_FOLDER
        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['drop_folder'] is None

    def test_drop_folder_from_env(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that DROP_FOLDER env var is loaded."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        monkeypatch.setenv('DROP_FOLDER', '/path/to/drop')

        with patch('dotenv.load_dotenv'):
            from ai_employee.__main__ import _load_configuration

            config = _load_configuration()

        assert config['drop_folder'] == '/path/to/drop'


class TestSetupComponents:
    """Tests for _setup_components function."""

    def test_returns_dict_with_all_components(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that all expected components are returned."""
        # Disable MCP clients and web dashboard to prevent subprocess spawning in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        from ai_employee.__main__ import _setup_components

        claude_interface = MagicMock()
        config = {
            'vault_path': '/test/vault',
            'scan_interval': 10,
            'check_interval': 60,
            'web_dashboard_enabled': False,
        }

        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )

        assert 'vault_manager' in components
        assert 'log_writer' in components
        assert 'claude_interface' in components
        assert 'approval_handler' in components
        assert 'action_executor' in components
        assert 'orchestrator' in components
        assert 'dashboard' in components
        assert 'shutdown_handler' in components
        assert 'watchdog' in components

    def test_orchestrator_created(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that Orchestrator is created."""
        # Disable MCP clients and web dashboard to prevent subprocess spawning in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        from ai_employee.__main__ import _setup_components

        claude_interface = MagicMock()
        config = {
            'vault_path': '/test/vault',
            'scan_interval': 10,
            'check_interval': 60,
            'web_dashboard_enabled': False,
        }

        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )

        assert components['orchestrator'] is not None

    def test_dashboard_created(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DashboardGenerator is created."""
        # Disable MCP clients and web dashboard to prevent subprocess spawning in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        from ai_employee.__main__ import _setup_components

        claude_interface = MagicMock()
        config = {
            'vault_path': '/test/vault',
            'scan_interval': 10,
            'check_interval': 60,
            'web_dashboard_enabled': False,
        }

        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )

        assert components['dashboard'] is not None

    def test_shutdown_handler_created(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that ShutdownHandler is created."""
        # Disable MCP clients and web dashboard to prevent subprocess spawning in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        from ai_employee.__main__ import _setup_components

        claude_interface = MagicMock()
        config = {
            'vault_path': '/test/vault',
            'scan_interval': 10,
            'check_interval': 60,
            'web_dashboard_enabled': False,
        }

        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )

        assert components['shutdown_handler'] is not None

    def test_watchdog_created(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that Watchdog is created."""
        # Disable MCP clients and web dashboard to prevent subprocess spawning in tests
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        from ai_employee.__main__ import _setup_components

        claude_interface = MagicMock()
        config = {
            'vault_path': '/test/vault',
            'scan_interval': 10,
            'check_interval': 60,
            'web_dashboard_enabled': False,
        }

        components = _setup_components(
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )

        assert components['watchdog'] is not None


class TestShutdown:
    """Tests for _shutdown function."""

    def test_stops_orchestrator(self) -> None:
        """Test that orchestrator.stop() is called."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        watchdog = MagicMock()
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        _shutdown(components, 'Test reason')

        orchestrator.stop.assert_called_once()

    def test_stops_watchdog(self) -> None:
        """Test that watchdog.stop() is called."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        watchdog = MagicMock()
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        _shutdown(components, 'Test reason')

        watchdog.stop.assert_called_once()

    def test_calls_shutdown_handler(self) -> None:
        """Test that shutdown_handler.handle_shutdown() is called."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        watchdog = MagicMock()
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        _shutdown(components, 'Test reason')

        shutdown_handler.handle_shutdown.assert_called_once_with(
            reason='Test reason',
        )

    def test_includes_reason(self) -> None:
        """Test that reason is passed to shutdown handler."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        watchdog = MagicMock()
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        _shutdown(components, 'SIGTERM received')

        shutdown_handler.handle_shutdown.assert_called_once_with(
            reason='SIGTERM received',
        )

    def test_continues_on_orchestrator_error(self) -> None:
        """Test that shutdown continues if orchestrator.stop() fails."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        orchestrator.stop.side_effect = Exception('Orchestrator error')
        watchdog = MagicMock()
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        # Should not raise exception
        _shutdown(components, 'Test reason')

        # All three should have been called
        orchestrator.stop.assert_called_once()
        watchdog.stop.assert_called_once()
        shutdown_handler.handle_shutdown.assert_called_once()

    def test_continues_on_watchdog_error(self) -> None:
        """Test that shutdown continues if watchdog.stop() fails."""
        from ai_employee.__main__ import _shutdown

        orchestrator = MagicMock()
        watchdog = MagicMock()
        watchdog.stop.side_effect = Exception('Watchdog error')
        shutdown_handler = MagicMock()

        components = {
            'orchestrator': orchestrator,
            'watchdog': watchdog,
            'shutdown_handler': shutdown_handler,
        }

        # Should not raise exception
        _shutdown(components, 'Test reason')

        # All three should have been called
        orchestrator.stop.assert_called_once()
        watchdog.stop.assert_called_once()
        shutdown_handler.handle_shutdown.assert_called_once()


class TestMain:
    """Tests for main function — high-level integration."""

    def test_missing_vault_returns_1(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing VAULT_PATH returns exit code 1."""
        monkeypatch.delenv('VAULT_PATH', raising=False)
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        # Mock ALL potentially blocking/IO operations
        with (
            patch('ai_employee.__main__.setup_logging'),
            patch('ai_employee.__main__._run_watchdog'),
            patch('ai_employee.__main__._start_threads'),
            patch('ai_employee.__main__._register_signal_handlers'),
            patch('ai_employee.__main__.VaultManager'),
            patch('ai_employee.__main__.LogWriter'),
        ):
            from ai_employee.__main__ import main

            exit_code = main()
            assert exit_code == 1

    def test_valid_config_initializes(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that valid config starts initialization."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        with (
            patch('ai_employee.__main__.setup_logging') as mock_setup,
            patch('ai_employee.__main__.VaultManager') as mock_vault,
            patch('ai_employee.__main__.ClaudeInterface') as mock_claude,
            patch('ai_employee.__main__._setup_components') as mock_setup_comp,
            patch('ai_employee.__main__._register_signal_handlers'),
            patch('ai_employee.__main__._start_threads') as mock_start,
            patch('ai_employee.__main__._run_watchdog') as mock_watchdog,
        ):
            # Simulate immediate exit via exception to test full flow
            mock_watchdog.side_effect = KeyboardInterrupt()

            from ai_employee.__main__ import main

            main()

            mock_setup.assert_called_once()
            mock_vault.assert_called_once()
            mock_claude.assert_called_once()
            mock_setup_comp.assert_called_once()
            mock_start.assert_called_once()

    def test_keyboard_interrupt_calls_shutdown(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that KeyboardInterrupt triggers shutdown."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        with (
            patch('ai_employee.__main__.setup_logging'),
            patch('ai_employee.__main__.VaultManager'),
            patch('ai_employee.__main__.ClaudeInterface'),
            patch('ai_employee.__main__._setup_components') as mock_setup_comp,
            patch('ai_employee.__main__._register_signal_handlers'),
            patch('ai_employee.__main__._start_threads'),
            patch('ai_employee.__main__._run_watchdog') as mock_watchdog,
            patch('ai_employee.__main__._shutdown') as mock_shutdown,
        ):
            mock_watchdog.side_effect = KeyboardInterrupt()
            mock_setup_comp.return_value = {'test': 'components'}

            from ai_employee.__main__ import main

            main()

            mock_shutdown.assert_called_once()

    def test_exception_calls_shutdown_with_components(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """Test that exceptions trigger shutdown with components."""
        monkeypatch.setenv('VAULT_PATH', str(tmp_path))
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        with (
            patch('ai_employee.__main__.setup_logging'),
            patch('ai_employee.__main__.VaultManager'),
            patch('ai_employee.__main__.ClaudeInterface'),
            patch('ai_employee.__main__._setup_components') as mock_setup_comp,
            patch('ai_employee.__main__._register_signal_handlers'),
            patch('ai_employee.__main__._start_threads'),
            patch('ai_employee.__main__._run_watchdog') as mock_watchdog,
            patch('ai_employee.__main__._shutdown') as mock_shutdown,
        ):
            mock_watchdog.side_effect = Exception('Test error')
            mock_setup_comp.return_value = {'test': 'components'}

            from ai_employee.__main__ import main

            main()

            mock_shutdown.assert_called_once()
            # Verify components were passed
            call_args = mock_shutdown.call_args
            assert call_args is not None
            assert call_args[0][0] == {'test': 'components'}

    def test_configuration_error_returns_1(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that ConfigurationError returns exit code 1."""
        monkeypatch.delenv('VAULT_PATH', raising=False)
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        with (
            patch('ai_employee.__main__.setup_logging'),
            patch('ai_employee.__main__._run_watchdog'),
            patch('ai_employee.__main__._start_threads'),
            patch('ai_employee.__main__._register_signal_handlers'),
            patch('ai_employee.__main__.VaultManager'),
            # Force configuration error by mocking load if needed,
            # or rely on missing VAULT_PATH.
            patch(
                'ai_employee.__main__._load_configuration',
                side_effect=ConfigurationError('Missing'),
            ),
        ):
            from ai_employee.__main__ import main

            exit_code = main()
            assert exit_code == 1

    def test_main_never_blocks_on_missing_config(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that main() returns quickly when config is missing."""
        monkeypatch.delenv('VAULT_PATH', raising=False)
        # Disable MCP clients and web dashboard to prevent subprocess spawning
        monkeypatch.setenv('DISABLE_MCP_CLIENTS', 'true')
        monkeypatch.setenv('WEB_DASHBOARD', 'false')

        with (
            patch('ai_employee.__main__.setup_logging'),
            patch('ai_employee.__main__.VaultManager'),
        ):
            from ai_employee.__main__ import main

            # Should return 1 immediately (ConfigurationError)
            exit_code = main()
            assert exit_code == 1
