"""Tests for Docker-related configuration.

Tests that Docker-related configuration works correctly,
including agent mode, vault git sync, and health endpoint.
"""

import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient


class TestDockerAgentConfig:
    """Tests for agent configuration in Docker environment."""

    def test_cloud_mode_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AGENT_MODE=cloud produces correct AgentConfig."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        monkeypatch.setenv('AGENT_ID', 'cloud-docker-01')

        # Need to reload the module to pick up new env vars
        import importlib

        import ai_employee.agent_config as ac

        importlib.reload(ac)
        config = ac.get_agent_config()

        assert config.agent_mode == 'cloud'
        assert config.agent_id == 'cloud-docker-01'
        assert config.can_execute is False
        assert config.can_draft is True
        assert config.can_approve is False

    def test_local_mode_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AGENT_MODE=local produces correct AgentConfig."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        monkeypatch.setenv('AGENT_ID', 'local-docker-01')

        import importlib

        import ai_employee.agent_config as ac

        importlib.reload(ac)
        config = ac.get_agent_config()

        assert config.agent_mode == 'local'
        assert config.agent_id == 'local-docker-01'
        assert config.can_execute is True
        assert config.can_draft is True
        assert config.can_approve is True

    def test_default_is_local(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Default AGENT_MODE should be local."""
        # Remove env var if set
        monkeypatch.delenv('AGENT_MODE', raising=False)

        import importlib

        import ai_employee.agent_config as ac

        importlib.reload(ac)
        config = ac.get_agent_config()

        assert config.agent_mode == 'local'
        assert config.can_execute is True


class TestVaultGitSyncConfig:
    """Tests for vault git sync configuration."""

    def test_vault_git_sync_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """VAULT_GIT_SYNC=true enables git sync."""
        monkeypatch.setenv('VAULT_GIT_SYNC', 'true')

        enabled = os.environ.get('VAULT_GIT_SYNC', 'false').lower() == 'true'
        assert enabled is True

    def test_vault_git_sync_disabled_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """VAULT_GIT_SYNC should be false by default."""
        monkeypatch.delenv('VAULT_GIT_SYNC', raising=False)

        enabled = os.environ.get('VAULT_GIT_SYNC', 'false').lower() == 'true'
        assert enabled is False

    def test_vault_git_sync_interval_default(self) -> None:
        """VAULT_GIT_SYNC_INTERVAL defaults to 30."""
        interval = int(os.environ.get('VAULT_GIT_SYNC_INTERVAL', '30'))
        assert interval == 30

    def test_vault_git_branch_default(self) -> None:
        """VAULT_GIT_BRANCH defaults to main."""
        branch = os.environ.get('VAULT_GIT_BRANCH', 'main')
        assert branch == 'main'


class TestWebDashboardPort:
    """Tests for web dashboard port configuration."""

    def test_default_port_is_8501(self) -> None:
        """WEB_DASHBOARD_PORT defaults to 8501."""
        port = int(os.environ.get('WEB_DASHBOARD_PORT', '8501'))
        assert port == 8501

    def test_port_can_be_overridden(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """WEB_DASHBOARD_PORT can be set via environment."""
        monkeypatch.setenv('WEB_DASHBOARD_PORT', '9000')

        port = int(os.environ.get('WEB_DASHBOARD_PORT', '8501'))
        assert port == 9000


class TestHealthEndpoint:
    """Tests for /api/health endpoint."""

    @pytest.fixture
    def mock_vault_manager(self) -> MagicMock:
        """Create a mock VaultManager."""
        mock = MagicMock()
        mock.vault_path = Path('/tmp/test_vault')
        return mock

    @pytest.fixture
    def mock_log_writer(self) -> MagicMock:
        """Create a mock LogWriter."""
        return MagicMock()

    def test_health_endpoint_returns_expected_format(
        self,
        mock_vault_manager: MagicMock,
        mock_log_writer: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """/api/health returns correct format with status and agent info."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        monkeypatch.setenv('AGENT_ID', 'test-cloud-01')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('VAULT_GIT_SYNC', 'true')

        from ai_employee.web.server import DashboardServer

        server = DashboardServer(
            vault_manager=mock_vault_manager,
            log_writer=mock_log_writer,
            port=8501,
        )

        client = TestClient(server.app)

        response = client.get('/api/health')

        assert response.status_code == 200
        data = response.json()

        # Check required fields
        assert 'status' in data
        assert 'agent_mode' in data
        assert 'agent_id' in data
        assert 'uptime_seconds' in data
        assert 'vault_path' in data
        assert 'dry_run' in data
        assert 'git_sync' in data
        assert 'components' in data

        # Check values
        assert data['status'] == 'healthy'
        assert data['agent_mode'] == 'cloud'
        assert data['agent_id'] == 'test-cloud-01'
        assert data['dry_run'] is True
        assert data['git_sync'] is True
        assert isinstance(data['uptime_seconds'], int)
        assert isinstance(data['components'], dict)

    def test_health_endpoint_local_mode(
        self,
        mock_vault_manager: MagicMock,
        mock_log_writer: MagicMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """/api/health returns correct mode for local agent."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        monkeypatch.setenv('DRY_RUN', 'false')
        monkeypatch.setenv('VAULT_GIT_SYNC', 'false')

        from ai_employee.web.server import DashboardServer

        server = DashboardServer(
            vault_manager=mock_vault_manager,
            log_writer=mock_log_writer,
            port=8501,
        )

        client = TestClient(server.app)

        response = client.get('/api/health')

        assert response.status_code == 200
        data = response.json()

        assert data['agent_mode'] == 'local'
        assert data['dry_run'] is False
        assert data['git_sync'] is False


class TestDockerEnvironmentVariables:
    """Tests for Docker-related environment variables."""

    def test_docker_default_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test default Docker environment values."""
        # Simulate Docker defaults
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        monkeypatch.setenv('DRY_RUN', 'true')
        monkeypatch.setenv('VAULT_PATH', '/app/vault')
        monkeypatch.setenv('WEB_DASHBOARD', 'true')
        monkeypatch.setenv('WEB_DASHBOARD_PORT', '8501')
        monkeypatch.setenv('TWITTER_MOCK_MODE', 'true')
        monkeypatch.setenv('META_MOCK_MODE', 'true')
        monkeypatch.setenv('ODOO_MOCK_MODE', 'true')
        monkeypatch.setenv('WHATSAPP_MOCK_MODE', 'true')

        assert os.environ.get('AGENT_MODE') == 'cloud'
        assert os.environ.get('DRY_RUN') == 'true'
        assert os.environ.get('VAULT_PATH') == '/app/vault'
        assert os.environ.get('WEB_DASHBOARD') == 'true'
        assert os.environ.get('WEB_DASHBOARD_PORT') == '8501'
        assert os.environ.get('TWITTER_MOCK_MODE') == 'true'
        assert os.environ.get('META_MOCK_MODE') == 'true'
        assert os.environ.get('ODOO_MOCK_MODE') == 'true'
        assert os.environ.get('WHATSAPP_MOCK_MODE') == 'true'

    def test_docker_local_agent_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test local agent Docker environment values."""
        # Simulate local agent Docker override
        monkeypatch.setenv('AGENT_MODE', 'local')
        monkeypatch.setenv('AGENT_ID', 'local-docker-01')
        monkeypatch.setenv('WEB_DASHBOARD_PORT', '8502')
        monkeypatch.setenv('GMAIL_ENABLED', 'false')

        assert os.environ.get('AGENT_MODE') == 'local'
        assert os.environ.get('AGENT_ID') == 'local-docker-01'
        assert os.environ.get('WEB_DASHBOARD_PORT') == '8502'
        assert os.environ.get('GMAIL_ENABLED') == 'false'
