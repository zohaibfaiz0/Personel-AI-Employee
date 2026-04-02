"""Tests for WhatsApp Watcher.

This module tests the WhatsApp watcher which:
- Polls for new WhatsApp messages
- Creates task files in Inbox
- Is disabled for cloud agent
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ai_employee.agent_config import AgentConfig
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.whatsapp_watcher import WhatsAppWatcher


@pytest.fixture
def temp_vault(tmp_path: Path) -> Path:
    """Create a temporary vault with structure."""
    vault = tmp_path / 'vault'
    vault.mkdir()
    for folder in [
        'Inbox',
        'Needs_Action',
        'Plans',
        'Pending_Approval',
        'Approved',
        'Rejected',
        'Done',
        'In_Progress',
        'Updates',
    ]:
        (vault / folder).mkdir()
    return vault


@pytest.fixture
def mock_mcp_client() -> MagicMock:
    """Create a mock MCP client."""
    import json

    client = MagicMock()
    # MCP client returns content with JSON text
    messages_data = {
        'messages': [
            {
                'id': 'wamid.test123',
                'from': '+1234567890',
                'from_name': 'John Doe',
                'from_number': '+1234567890',
                'text': 'Hello, I have a question about the project.',
                'timestamp': '2025-01-07T12:00:00Z',
            },
        ],
    }
    client.call_tool.return_value = {
        'content': [
            {'text': json.dumps(messages_data)},
        ],
    }
    return client


@pytest.fixture
def local_config() -> AgentConfig:
    """Create a local agent config."""
    return AgentConfig(
        agent_mode='local',
        agent_id='local-test-001',
        can_execute=True,
        can_draft=True,
        can_approve=True,
        owned_task_types=['linkedin', 'twitter', 'facebook', 'instagram', 'whatsapp', 'file'],
    )


@pytest.fixture
def cloud_config() -> AgentConfig:
    """Create a cloud agent config."""
    return AgentConfig(
        agent_mode='cloud',
        agent_id='cloud-test-001',
        can_execute=False,
        can_draft=True,
        can_approve=False,
        owned_task_types=['linkedin', 'twitter', 'facebook', 'instagram', 'whatsapp', 'file'],
    )


class TestWhatsAppWatcherCreation:
    """Tests for WhatsApp watcher creation."""

    def test_watcher_creates_task_file(
        self,
        temp_vault: Path,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Watcher should create task file for new message."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_mcp_client,
        )

        # Call check_for_updates which processes messages
        messages = watcher.check_for_updates()

        # Should have processed the message
        assert len(messages) == 1

        # Create the file
        if messages:
            watcher.create_action_file(messages[0])

        # Should have created a task file in Inbox
        inbox_files = list((temp_vault / 'Inbox').glob('WHATSAPP_*.md'))
        assert len(inbox_files) == 1

        # Verify file content
        content = inbox_files[0].read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        assert metadata.get('type') == 'whatsapp'
        assert metadata.get('domain') == 'personal'
        assert metadata.get('from_name') == 'John Doe'
        assert metadata.get('from_number') == '+1234567890'
        assert 'Hello, I have a question' in body

    def test_watcher_skips_old_messages(
        self,
        temp_vault: Path,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Watcher should skip messages already processed."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_mcp_client,
        )

        # Call check_for_updates twice
        watcher.check_for_updates()
        watcher.check_for_updates()

        # Should still have only 1 processed ID (no duplicates)
        assert 'wamid.test123' in watcher._processed_ids

    def test_watcher_handles_multiple_messages(
        self,
        temp_vault: Path,
    ) -> None:
        """Watcher should create files for multiple messages."""
        import json

        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        mock_client = MagicMock()
        # MCP client returns content with JSON text
        messages_data = {
            'messages': [
                {
                    'id': 'wamid.msg1',
                    'from': '+1111111111',
                    'from_number': '+1111111111',
                    'from_name': 'Alice',
                    'text': 'Message 1',
                    'timestamp': '2025-01-07T12:00:00Z',
                },
                {
                    'id': 'wamid.msg2',
                    'from': '+2222222222',
                    'from_number': '+2222222222',
                    'from_name': 'Bob',
                    'text': 'Message 2',
                    'timestamp': '2025-01-07T12:01:00Z',
                },
            ],
        }
        mock_client.call_tool.return_value = {
            'content': [
                {'text': json.dumps(messages_data)},
            ],
        }

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_client,
        )

        messages = watcher.check_for_updates()

        # Should have 2 messages
        assert len(messages) == 2


class TestWhatsAppWatcherCloudAgent:
    """Tests for WhatsApp watcher with cloud agent."""

    def test_watcher_disabled_for_cloud_agent(
        self,
        temp_vault: Path,
        mock_mcp_client: MagicMock,
        cloud_config: AgentConfig,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Watcher should be disabled for cloud agent."""
        monkeypatch.setenv('AGENT_MODE', 'cloud')

        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_mcp_client,
        )

        # Check for updates
        messages = watcher.check_for_updates()

        # Should NOT have returned any messages
        assert len(messages) == 0

    def test_watcher_enabled_for_local_agent(
        self,
        temp_vault: Path,
        mock_mcp_client: MagicMock,
        local_config: AgentConfig,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Watcher should be enabled for local agent."""
        monkeypatch.setenv('AGENT_MODE', 'local')

        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_mcp_client,
        )

        # Check for updates
        messages = watcher.check_for_updates()

        # Should have returned a message
        assert len(messages) == 1


class TestWhatsAppWatcherErrorHandling:
    """Tests for error handling."""

    def test_watcher_handles_mcp_error(
        self,
        temp_vault: Path,
    ) -> None:
        """Watcher should handle MCP client errors gracefully."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        mock_client = MagicMock()
        mock_client.call_tool.side_effect = Exception('MCP connection error')

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_client,
        )

        # Check for updates should return empty on error
        messages = watcher.check_for_updates()

        # No messages returned due to error
        assert messages == []

    def test_watcher_handles_missing_mcp_client(
        self,
        temp_vault: Path,
    ) -> None:
        """Watcher should handle missing MCP client."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=None,
        )

        # Check for updates should return empty
        messages = watcher.check_for_updates()

        # No messages created
        assert messages == []


class TestWhatsAppWatcherFilename:
    """Tests for filename generation."""

    def test_filename_format(
        self,
        temp_vault: Path,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Filename should follow WHATSAPP_{name}_{id}_{timestamp}.md format."""
        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_mcp_client,
        )

        messages = watcher.check_for_updates()
        watcher.create_action_file(messages[0])

        inbox_files = list((temp_vault / 'Inbox').glob('WHATSAPP_*.md'))
        assert len(inbox_files) == 1

        filename = inbox_files[0].name

        # Check format
        assert filename.startswith('WHATSAPP_')
        assert filename.endswith('.md')
        assert 'John_Doe' in filename  # From name
        assert 'test123' in filename  # Message ID

    def test_filename_sanitizes_special_chars(
        self,
        temp_vault: Path,
    ) -> None:
        """Filename should sanitize special characters."""
        import json

        vault_manager = VaultManager(temp_vault)
        log_writer = MagicMock()

        mock_client = MagicMock()
        # MCP client returns content with JSON text
        messages_data = {
            'messages': [
                {
                    'id': 'wamid.test456',
                    'from': '+1234567890',
                    'from_number': '+1234567890',
                    'from_name': "John O'Brien-Smith",
                    'text': 'Test message',
                    'timestamp': '2025-01-07T12:00:00Z',
                },
            ],
        }
        mock_client.call_tool.return_value = {
            'content': [
                {'text': json.dumps(messages_data)},
            ],
        }

        watcher = WhatsAppWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            check_interval=60,
            whatsapp_mcp_client=mock_client,
        )

        messages = watcher.check_for_updates()
        watcher.create_action_file(messages[0])

        inbox_files = list((temp_vault / 'Inbox').glob('WHATSAPP_*.md'))
        assert len(inbox_files) == 1

        filename = inbox_files[0].name

        # No special characters like ' or -
        assert "'" not in filename
        # Should have underscores instead
        assert 'John' in filename
