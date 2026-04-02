"""Tests for agent_config module.

Tests the AgentConfig dataclass and related functions for the
agent identity system (Platinum tier).
"""

import socket

import pytest

from ai_employee.agent_config import (
    CLOUD_TASK_TYPES,
    LOCAL,
    LOCAL_ONLY_TASK_TYPES,
    get_agent_config,
    is_cloud,
    is_local,
)


class TestAgentConfig:
    """Tests for AgentConfig dataclass."""

    def test_default_mode_is_local(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that default mode is 'local' when AGENT_MODE not set."""
        monkeypatch.delenv('AGENT_MODE', raising=False)
        config = get_agent_config()
        assert config.agent_mode == LOCAL

    def test_cloud_mode_sets_can_execute_false(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud mode sets can_execute=False."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()
        assert config.can_execute is False

    def test_cloud_mode_sets_can_approve_false(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud mode sets can_approve=False."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()
        assert config.can_approve is False

    def test_local_mode_sets_can_execute_true(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local mode sets can_execute=True."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()
        assert config.can_execute is True

    def test_local_mode_sets_can_approve_true(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local mode sets can_approve=True."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()
        assert config.can_approve is True

    def test_can_draft_true_for_both_modes(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that can_draft is True for both cloud and local."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        cloud_config = get_agent_config()
        assert cloud_config.can_draft is True

        monkeypatch.setenv('AGENT_MODE', 'local')
        local_config = get_agent_config()
        assert local_config.can_draft is True

    def test_agent_id_auto_generation_includes_hostname(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that auto-generated agent_id includes hostname."""
        monkeypatch.delenv('AGENT_ID', raising=False)
        monkeypatch.setenv('AGENT_MODE', 'local')

        config = get_agent_config()
        hostname = socket.gethostname().lower().replace('-', '_').replace('.', '_')[:20]

        assert config.agent_id.startswith('local-')
        assert hostname in config.agent_id or config.agent_id == f'local-{hostname}'

    def test_agent_id_from_env(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that AGENT_ID from env is used when set."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        monkeypatch.setenv('AGENT_ID', 'my-custom-cloud-id')

        config = get_agent_config()
        assert config.agent_id == 'my-custom-cloud-id'

    def test_owned_task_types_cloud(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud agent has correct owned_task_types."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()

        # Cloud should have these task types
        for task_type in CLOUD_TASK_TYPES:
            assert task_type in config.owned_task_types

        # Cloud should NOT have local-only task types
        for task_type in LOCAL_ONLY_TASK_TYPES:
            assert task_type not in config.owned_task_types

    def test_owned_task_types_local(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local agent has all task types."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()

        # Local should have ALL task types (cloud + local-only)
        for task_type in CLOUD_TASK_TYPES:
            assert task_type in config.owned_task_types

        for task_type in LOCAL_ONLY_TASK_TYPES:
            assert task_type in config.owned_task_types

    def test_owned_domains_cloud(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud agent only owns 'business' domain."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()

        assert 'business' in config.owned_domains
        assert 'personal' not in config.owned_domains

    def test_owned_domains_local(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local agent owns all domains."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()

        assert 'business' in config.owned_domains
        assert 'personal' in config.owned_domains

    def test_invalid_mode_defaults_to_local(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that invalid AGENT_MODE defaults to local."""
        monkeypatch.setenv('AGENT_MODE', 'invalid_mode')
        config = get_agent_config()
        assert config.agent_mode == LOCAL


class TestOwnsTaskType:
    """Tests for AgentConfig.owns_task_type method."""

    def test_cloud_owns_cloud_task_types(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud agent owns its defined task types."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()

        for task_type in CLOUD_TASK_TYPES:
            assert config.owns_task_type(task_type) is True

    def test_cloud_does_not_own_local_only_types(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud agent does not own local-only task types."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()

        for task_type in LOCAL_ONLY_TASK_TYPES:
            assert config.owns_task_type(task_type) is False

    def test_local_owns_all_task_types(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local agent owns ALL task types (backward compatibility)."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()

        # Local should own all known types
        for task_type in CLOUD_TASK_TYPES:
            assert config.owns_task_type(task_type) is True

        for task_type in LOCAL_ONLY_TASK_TYPES:
            assert config.owns_task_type(task_type) is True

        # Local should also own unknown types (backward compatibility)
        assert config.owns_task_type('unknown_type') is True
        assert config.owns_task_type('new_feature') is True


class TestOwnsDomain:
    """Tests for AgentConfig.owns_domain method."""

    def test_cloud_owns_business_domain(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that cloud agent owns business domain."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        config = get_agent_config()

        assert config.owns_domain('business') is True
        assert config.owns_domain('personal') is False

    def test_local_owns_all_domains(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that local agent owns all domains."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        config = get_agent_config()

        assert config.owns_domain('business') is True
        assert config.owns_domain('personal') is True

    def test_none_domain_owned_by_all(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that None domain is owned by all agents."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        cloud_config = get_agent_config()
        assert cloud_config.owns_domain(None) is True

        monkeypatch.setenv('AGENT_MODE', 'local')
        local_config = get_agent_config()
        assert local_config.owns_domain(None) is True


class TestConvenienceFunctions:
    """Tests for is_cloud() and is_local() convenience functions."""

    def test_is_cloud_returns_true_in_cloud_mode(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test is_cloud() returns True when AGENT_MODE=cloud."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')
        assert is_cloud() is True
        assert is_local() is False

    def test_is_local_returns_true_in_local_mode(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test is_local() returns True when AGENT_MODE=local."""
        monkeypatch.setenv('AGENT_MODE', 'local')
        assert is_local() is True
        assert is_cloud() is False

    def test_is_local_default_when_not_set(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test is_local() returns True when AGENT_MODE not set."""
        monkeypatch.delenv('AGENT_MODE', raising=False)
        assert is_local() is True
        assert is_cloud() is False

    def test_is_local_default_for_invalid_mode(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test is_local() returns True for invalid AGENT_MODE."""
        monkeypatch.setenv('AGENT_MODE', 'invalid')
        assert is_local() is False  # Invalid mode is not 'local'
        assert is_cloud() is False  # Invalid mode is not 'cloud' either
