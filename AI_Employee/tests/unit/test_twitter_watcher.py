"""Tests for Twitter watcher."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

if TYPE_CHECKING:
    from pathlib import Path

from ai_employee.watchers.twitter_watcher import TwitterWatcher


class MockVaultManager:
    """Mock vault manager for testing."""

    def __init__(self, tmp_path: Path) -> None:
        self.vault_path = tmp_path
        self._inbox_files: list[str] = []

    def write_task_file(self, filename: str, content: str, folder: str) -> Path:
        file_path = self.vault_path / folder / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding='utf-8')
        self._inbox_files.append(filename)
        return file_path

    def count_files(self, folder: str) -> int:
        folder_path = self.vault_path / folder
        if folder_path.exists():
            return len(list(folder_path.glob('*.md')))
        return 0


class MockLogWriter:
    """Mock log writer for testing."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def log_action(self, **kwargs: Any) -> None:
        self.entries.append(kwargs)


class MockMCPClient:
    """Mock MCP client for testing."""

    def __init__(self, mentions: list[dict[str, Any]] | None = None) -> None:
        if mentions is None:
            self._mentions = [
                {
                    'id': '1234567890',
                    'text': '@ai_employee Great post about AI!',
                    'author_username': 'testuser',
                    'created_at': '2026-03-04T10:00:00Z',
                },
                {
                    'id': '1234567891',
                    'text': '@ai_employee Love your content!',
                    'author_username': 'another_user',
                    'created_at': '2026-03-04T11:00:00Z',
                },
            ]
        else:
            self._mentions = mentions

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        import json

        if name == 'get_mentions':
            return {'content': [{'type': 'text', 'text': json.dumps({'mentions': self._mentions})}]}
        return {}


class TestTwitterWatcher:
    """Tests for TwitterWatcher."""

    def test_check_for_updates_with_mcp_client(self, tmp_path: Path) -> None:
        """Test check_for_updates returns mentions from MCP client."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()
        mcp = MockMCPClient()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=mcp,
        )

        updates = watcher.check_for_updates()

        assert len(updates) == 2
        assert updates[0]['id'] == '1234567890'

    def test_check_for_updates_no_mcp_client(self, tmp_path: Path) -> None:
        """Test check_for_updates returns empty list without MCP client."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=None,
        )

        updates = watcher.check_for_updates()

        assert updates == []

    def test_check_for_updates_deduplicates(self, tmp_path: Path) -> None:
        """Test check_for_updates deduplicates seen mentions."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()
        mcp = MockMCPClient()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=mcp,
        )

        # First call should return all mentions
        updates1 = watcher.check_for_updates()
        assert len(updates1) == 2

        # Second call should return empty (all seen)
        updates2 = watcher.check_for_updates()
        assert len(updates2) == 0

    def test_create_action_file(self, tmp_path: Path) -> None:
        """Test create_action_file creates proper markdown file."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        mention = {
            'id': '1234567890',
            'text': '@ai_employee Test mention',
            'author_username': 'testuser',
            'created_at': '2026-03-04T10:00:00Z',
        }

        filepath = watcher.create_action_file(mention)

        assert filepath.exists()
        assert filepath.name.startswith('TWITTER_mention_')
        assert filepath.suffix == '.md'

        # Check content
        content = filepath.read_text(encoding='utf-8')
        assert '@testuser' in content
        assert 'Test mention' in content

    def test_create_action_file_frontmatter(self, tmp_path: Path) -> None:
        """Test create_action_file has proper frontmatter."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        mention = {
            'id': '1234567890',
            'text': '@ai_employee Test',
            'author_username': 'testuser',
            'created_at': '2026-03-04T10:00:00Z',
        }

        filepath = watcher.create_action_file(mention)
        content = filepath.read_text(encoding='utf-8')

        # Check frontmatter
        assert 'type: twitter_mention' in content
        assert 'status: pending' in content
        assert 'source: twitter_watcher' in content
        assert 'domain: business' in content
        assert "tweet_id: '1234567890'" in content

    def test_derive_priority_urgent_keywords(self, tmp_path: Path) -> None:
        """Test priority derivation for urgent keywords."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        urgent_mentions = [
            {'text': '@ai_employee URGENT help needed!'},
            {'text': '@ai_employee This is ASAP!'},
            {'text': '@ai_employee EMERGENCY situation'},
        ]

        for mention in urgent_mentions:
            priority = watcher._derive_priority(mention)
            assert priority == 'high'

    def test_derive_priority_question(self, tmp_path: Path) -> None:
        """Test priority derivation for questions."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        question = {'text': '@ai_employee How do I use this?'}

        priority = watcher._derive_priority(question)
        assert priority == 'medium'

    def test_derive_priority_low(self, tmp_path: Path) -> None:
        """Test priority derivation for normal mentions."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        normal = {'text': '@ai_employee Great post!'}

        priority = watcher._derive_priority(normal)
        assert priority == 'low'

    def test_build_body(self, tmp_path: Path) -> None:
        """Test body building for mention task file."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        mention = {
            'id': '1234567890',
            'text': '@ai_employee Test mention with content',
            'author_username': 'testuser',
            'created_at': '2026-03-04T10:00:00Z',
        }

        body = watcher._build_body(mention)

        assert '# Twitter Mention' in body
        assert '@testuser' in body
        assert 'Test mention with content' in body
        assert 'Suggested Actions' in body
        assert 'https://twitter.com/testuser/status/1234567890' in body

    def test_processed_ids_tracking(self, tmp_path: Path) -> None:
        """Test that processed IDs are tracked."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()
        mcp = MockMCPClient()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=mcp,
        )

        # First check
        watcher.check_for_updates()

        # Verify IDs are tracked
        assert '1234567890' in watcher._processed_ids
        assert '1234567891' in watcher._processed_ids


class TestTwitterWatcherIntegration:
    """Integration tests for TwitterWatcher."""

    def test_full_cycle(self, tmp_path: Path) -> None:
        """Test full cycle: check for updates and create files."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()
        mcp = MockMCPClient()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=mcp,
        )

        # Check for updates
        updates = watcher.check_for_updates()
        assert len(updates) == 2

        # Create files for each update
        for update in updates:
            filepath = watcher.create_action_file(update)
            assert filepath.exists()

        # Verify files were created in Inbox
        inbox_path = tmp_path / 'Inbox'
        md_files = list(inbox_path.glob('TWITTER_mention_*.md'))
        assert len(md_files) == 2

    def test_handles_mcp_error(self, tmp_path: Path) -> None:
        """Test handling of MCP client errors gracefully."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        failing_mcp = MagicMock()
        failing_mcp.call_tool.side_effect = Exception('MCP connection error')

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=failing_mcp,
        )

        # MCP errors are handled gracefully - returns empty list
        updates = watcher.check_for_updates()
        assert updates == []

    def test_handles_empty_mentions(self, tmp_path: Path) -> None:
        """Test handling of empty mentions response."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()
        mcp = MockMCPClient(mentions=[])

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
            twitter_mcp_client=mcp,
        )

        updates = watcher.check_for_updates()
        assert updates == []


class TestTwitterWatcherComponentName:
    """Tests for component name."""

    def test_component_name(self, tmp_path: Path) -> None:
        """Test component_name is set correctly."""
        vault = MockVaultManager(tmp_path)
        log = MockLogWriter()

        watcher = TwitterWatcher(
            vault_manager=vault,
            log_writer=log,
            check_interval=60,
        )

        assert watcher._component_name == 'twitter_watcher'
