"""Tests for LinkedIn Watcher.

Tests cover:
- Watcher initialization
- Interaction detection
- Task file creation
- Processed ID tracking
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.linkedin_watcher import LinkedInWatcher


class TestLinkedInWatcherInit:
    """Tests for LinkedInWatcher initialization."""

    def test_initializes_with_defaults(
        self,
        tmp_path: Path,
    ) -> None:
        """Test watcher initializes with default settings."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        with patch.dict('os.environ', {}, clear=True):
            watcher = LinkedInWatcher(vault_manager, log_writer)

        assert watcher._enabled is False
        assert watcher._check_interval == 300
        assert watcher._component_name == 'linkedin_watcher'

    def test_initializes_with_linkedin_enabled(
        self,
        tmp_path: Path,
    ) -> None:
        """Test watcher initializes with LinkedIn enabled."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        with patch.dict(
            'os.environ',
            {'LINKEDIN_ENABLED': 'true', 'LINKEDIN_ACCESS_TOKEN': 'test_token'},
        ):
            watcher = LinkedInWatcher(vault_manager, log_writer)

        assert watcher._enabled is True
        assert watcher._access_token == 'test_token'

    def test_initializes_with_custom_interval(
        self,
        tmp_path: Path,
    ) -> None:
        """Test watcher initializes with custom interval."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer, check_interval=600)

        assert watcher._check_interval == 600


class TestLinkedInWatcherCheckForUpdates:
    """Tests for LinkedInWatcher.check_for_updates()."""

    def test_returns_empty_list_when_no_interactions(
        self,
        tmp_path: Path,
    ) -> None:
        """Test returns empty list when no new interactions."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)
        watcher._mock_interactions = lambda: []  # type: ignore[method-assign]

        result = watcher.check_for_updates()

        assert result == []

    def test_filters_processed_interactions(
        self,
        tmp_path: Path,
    ) -> None:
        """Test filters out already-processed interactions."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)
        watcher._processed_ids = {'already_seen_id'}  # type: ignore[assignment]

        # Mock interactions include one already seen
        watcher._mock_interactions = lambda: [  # type: ignore[method-assign]
            {'id': 'already_seen_id', 'type': 'message'},
            {'id': 'new_id', 'type': 'message'},
        ]

        result = watcher.check_for_updates()

        assert len(result) == 1
        assert result[0]['id'] == 'new_id'

    def test_returns_new_interactions(
        self,
        tmp_path: Path,
    ) -> None:
        """Test returns all new interactions."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        mock_interactions = [
            {'id': 'msg_1', 'type': 'message', 'sender': 'User A'},
            {'id': 'conn_1', 'type': 'connection', 'sender': 'User B'},
        ]
        watcher._mock_interactions = lambda: mock_interactions  # type: ignore[method-assign]

        result = watcher.check_for_updates()

        assert len(result) == 2


class TestLinkedInWatcherCreateActionFile:
    """Tests for LinkedInWatcher.create_action_file()."""

    def test_creates_message_task_file(
        self,
        tmp_path: Path,
    ) -> None:
        """Test creates task file for message interaction."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        vault_manager.write_task_file = MagicMock(
            return_value=Path('Inbox/LINKEDIN_message_xxx.md')
        )
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        item = {
            'id': 'msg_123',
            'type': 'message',
            'sender': 'John Doe',
            'content': 'Hello! I wanted to connect.',
            'timestamp': '2026-02-24T10:00:00Z',
        }

        result = watcher.create_action_file(item)

        assert result == Path('Inbox/LINKEDIN_message_xxx.md')
        vault_manager.write_task_file.assert_called_once()
        assert 'msg_123' in watcher._processed_ids

    def test_creates_connection_request_task_file(
        self,
        tmp_path: Path,
    ) -> None:
        """Test creates task file for connection request."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        vault_manager.write_task_file = MagicMock(
            return_value=Path('Inbox/LINKEDIN_connection_xxx.md')
        )
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        item = {
            'id': 'conn_456',
            'type': 'connection',
            'sender': 'Jane Smith',
            'timestamp': '2026-02-24T11:00:00Z',
        }

        result = watcher.create_action_file(item)

        assert result == Path('Inbox/LINKEDIN_connection_xxx.md')

    def test_derives_priority_from_event_type(
        self,
        tmp_path: Path,
    ) -> None:
        """Test priority derivation from event type."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        vault_manager.write_task_file = MagicMock(return_value=Path('Inbox/test.md'))
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        # Message should be high priority
        assert watcher._derive_priority({'type': 'message'}) == 'high'

        # Connection should be medium priority
        assert watcher._derive_priority({'type': 'connection'}) == 'medium'

        # Engagement should be low priority
        assert watcher._derive_priority({'type': 'engagement'}) == 'low'

        # Urgent items should be critical
        assert watcher._derive_priority({'type': 'message', 'urgent': True}) == 'critical'


class TestLinkedInWatcherProcessedIds:
    """Tests for processed ID tracking."""

    def test_loads_existing_processed_ids(
        self,
        tmp_path: Path,
    ) -> None:
        """Test loads existing processed IDs from file."""
        # Create existing processed IDs file
        internal_dir = tmp_path / '.internal'
        internal_dir.mkdir(parents=True)
        processed_file = internal_dir / 'linkedin_processed_ids.json'
        processed_file.write_text(json.dumps(['id_1', 'id_2']))

        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        assert 'id_1' in watcher._processed_ids
        assert 'id_2' in watcher._processed_ids

    def test_handles_missing_processed_ids_file(
        self,
        tmp_path: Path,
    ) -> None:
        """Test handles missing processed IDs file gracefully."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        assert watcher._processed_ids == set()

    def test_saves_processed_ids(
        self,
        tmp_path: Path,
    ) -> None:
        """Test saves processed IDs to file."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)
        watcher._mark_as_processed('new_id')

        # Check file was created
        processed_file = tmp_path / '.internal' / 'linkedin_processed_ids.json'
        assert processed_file.exists()

        # Check content
        saved_ids = json.loads(processed_file.read_text())
        assert 'new_id' in saved_ids


class TestLinkedInWatcherBodyBuilding:
    """Tests for body building."""

    def test_builds_message_body(
        self,
        tmp_path: Path,
    ) -> None:
        """Test builds correct body for message event."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        item = {
            'sender': 'John Doe',
            'content': 'Hello!',
            'timestamp': '2026-02-24T10:00:00Z',
        }

        body = watcher._build_body(item, 'message')

        assert '# New LinkedIn Message' in body
        assert 'John Doe' in body
        assert 'Hello!' in body

    def test_builds_connection_body(
        self,
        tmp_path: Path,
    ) -> None:
        """Test builds correct body for connection event."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        item = {
            'sender': 'Jane Smith',
            'timestamp': '2026-02-24T11:00:00Z',
        }

        body = watcher._build_body(item, 'connection')

        assert '# New Connection Request' in body
        assert 'Jane Smith' in body

    def test_includes_suggested_actions(
        self,
        tmp_path: Path,
    ) -> None:
        """Test includes suggested actions in body."""
        vault_manager = MagicMock(spec=VaultManager)
        vault_manager.vault_path = tmp_path
        log_writer = MagicMock(spec=LogWriter)

        watcher = LinkedInWatcher(vault_manager, log_writer)

        body = watcher._build_body({'sender': 'Test'}, 'message')

        assert '## Suggested Actions' in body
        assert '- [ ]' in body
