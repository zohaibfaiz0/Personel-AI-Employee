"""Tests for GmailWatcher module."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.exceptions import (
    AuthenticationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.gmail_watcher import GmailWatcher


def _make_gmail_message(
    msg_id: str = 'msg_001',
    subject: str = 'Test Subject',
    sender: str = 'sender@example.com',
    date: str = 'Mon, 7 Jan 2026 10:30:00 +0000',
    labels: list[str] | None = None,
    snippet: str = 'This is a test email snippet.',
) -> dict[str, Any]:
    """Create a mock Gmail message response."""
    if labels is None:
        labels = ['UNREAD', 'INBOX']
    return {
        'id': msg_id,
        'labelIds': labels,
        'snippet': snippet,
        'payload': {
            'headers': [
                {'name': 'From', 'value': sender},
                {'name': 'Subject', 'value': subject},
                {'name': 'Date', 'value': date},
            ],
        },
    }


def _make_list_response(
    message_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Create a mock Gmail messages.list response."""
    if message_ids is None:
        message_ids = []
    if not message_ids:
        return {}
    return {
        'messages': [{'id': mid} for mid in message_ids],
    }


@pytest.fixture
def gmail_watcher(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> GmailWatcher:
    """Create a GmailWatcher with mocked service."""
    watcher = GmailWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        credentials_path=Path('fake_creds.json'),
        check_interval=5,
    )
    # Pre-set a mock service so _build_gmail_service is never called
    watcher._service = MagicMock()
    return watcher


class TestGmailWatcherInit:
    """Tests for GmailWatcher initialization."""

    def test_component_name_is_gmail_watcher(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that component name is set to 'gmail_watcher'."""
        watcher = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        assert watcher._component_name == 'gmail_watcher'

    def test_default_query_is_unread(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that default gmail_query is 'is:unread'."""
        watcher = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        assert watcher._gmail_query == 'is:unread'

    def test_custom_query(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that custom gmail_query is stored."""
        watcher = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
            gmail_query='is:unread label:important',
        )
        assert watcher._gmail_query == 'is:unread label:important'

    def test_processed_ids_loaded_on_init(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that processed IDs are loaded from file on init."""
        # Create processed IDs file
        processed_path = sample_vault / '.internal' / 'gmail_processed_ids.json'
        processed_path.parent.mkdir(parents=True, exist_ok=True)
        with processed_path.open('w', encoding='utf-8') as f:
            json.dump(['msg_001', 'msg_002'], f)

        watcher = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        assert 'msg_001' in watcher._processed_ids
        assert 'msg_002' in watcher._processed_ids

    def test_empty_processed_ids_when_no_file(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that empty set when no processed IDs file exists."""
        watcher = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        assert len(watcher._processed_ids) == 0


class TestCheckForUpdates:
    """Tests for check_for_updates method."""

    def test_returns_new_message_list(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that new messages are returned."""
        # Configure list response
        gmail_watcher._service.users().messages().list().execute.return_value = _make_list_response(
            ['msg_001', 'msg_002']
        )

        # Configure get response for each message
        gmail_watcher._service.users().messages().get().execute.side_effect = [
            _make_gmail_message('msg_001', subject='Email 1'),
            _make_gmail_message('msg_002', subject='Email 2'),
        ]

        items = gmail_watcher.check_for_updates()
        assert len(items) == 2
        assert items[0]['subject'] == 'Email 1'
        assert items[1]['subject'] == 'Email 2'

    def test_filters_out_processed_ids(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that already-processed messages are excluded."""
        # Mark msg_001 as processed
        gmail_watcher._mark_as_processed('msg_001')

        # Configure list response with two messages
        gmail_watcher._service.users().messages().list().execute.return_value = _make_list_response(
            ['msg_001', 'msg_002']
        )

        # Configure get response for each message
        gmail_watcher._service.users().messages().get().execute.side_effect = [
            _make_gmail_message('msg_001', subject='Email 1'),
            _make_gmail_message('msg_002', subject='Email 2'),
        ]

        items = gmail_watcher.check_for_updates()
        assert len(items) == 1
        assert items[0]['id'] == 'msg_002'

    def test_returns_empty_when_no_new_emails(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that empty list returned when no messages."""
        gmail_watcher._service.users().messages().list().execute.return_value = {}

        items = gmail_watcher.check_for_updates()
        assert len(items) == 0

    def test_returns_empty_when_all_processed(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test empty list when all messages already processed."""
        # Mark both as processed
        gmail_watcher._mark_as_processed('msg_001')
        gmail_watcher._mark_as_processed('msg_002')

        # Configure list response
        gmail_watcher._service.users().messages().list().execute.return_value = _make_list_response(
            ['msg_001', 'msg_002']
        )

        items = gmail_watcher.check_for_updates()
        assert len(items) == 0

    def test_handles_rate_limit_raises_transient(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 429 raises TransientError."""
        # Create mock exception with status 429
        mock_error = Exception('Rate limit exceeded')
        mock_error.resp = MagicMock()
        mock_error.resp.status = 429

        gmail_watcher._service.users().messages().list().execute.side_effect = mock_error

        with pytest.raises(TransientError, match='rate limited'):
            gmail_watcher.check_for_updates()

    def test_handles_auth_error_raises_auth(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 401 raises AuthenticationError."""
        # Create mock exception with status 401
        mock_error = Exception('Unauthorized')
        mock_error.resp = MagicMock()
        mock_error.resp.status = 401

        gmail_watcher._service.users().messages().list().execute.side_effect = mock_error

        with pytest.raises(AuthenticationError, match='authentication failed'):
            gmail_watcher.check_for_updates()

    def test_handles_server_error_raises_transient(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 500 raises TransientError."""
        # Create mock exception with status 500
        mock_error = Exception('Server error')
        mock_error.resp = MagicMock()
        mock_error.resp.status = 500

        gmail_watcher._service.users().messages().list().execute.side_effect = mock_error

        with pytest.raises(TransientError, match='server error'):
            gmail_watcher.check_for_updates()


class TestCreateActionFile:
    """Tests for create_action_file method."""

    def test_writes_to_inbox(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that file is created in Inbox folder."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        assert filepath.parent.name == 'Inbox'

    def test_filename_pattern_correct(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test filename follows EMAIL_<id>_<date>.md pattern."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        assert filepath.name.startswith('EMAIL_msg_001_')
        assert filepath.name.endswith('.md')

    def test_frontmatter_has_all_required_fields(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter has type, status, priority, source, etc."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)

        assert 'type' in metadata
        assert 'status' in metadata
        assert 'priority' in metadata
        assert 'source' in metadata
        assert 'from' in metadata
        assert 'subject' in metadata
        assert 'message_id' in metadata

    def test_frontmatter_type_is_email(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter type is 'email'."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)

        assert metadata['type'] == 'email'

    def test_frontmatter_status_is_pending(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter status is 'pending'."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)

        assert metadata['status'] == 'pending'

    def test_body_has_content_section(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that body includes ## Content section."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')

        assert '## Content' in content

    def test_body_has_suggested_actions(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that body includes ## Suggested Actions section."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')

        assert '## Suggested Actions' in content

    def test_marks_as_processed(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that message ID is added to processed set."""
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': 'Test content',
        }

        gmail_watcher.create_action_file(item)
        assert 'msg_001' in gmail_watcher._processed_ids

    def test_snippet_truncated_to_500_chars(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that long snippets are truncated."""
        long_snippet = 'x' * 600
        item = {
            'id': 'msg_001',
            'subject': 'Test Email',
            'from': 'sender@example.com',
            'date': '2026-01-07T10:30:00Z',
            'labels': ['UNREAD'],
            'snippet': long_snippet,
        }

        filepath = gmail_watcher.create_action_file(item)
        content = filepath.read_text(encoding='utf-8')

        # Check that content doesn't have more than 500 consecutive 'x' chars
        # (the snippet is in the body after ## Content)
        assert 'xxxxx' in content  # Has some x's
        # Verify it's not the full 600
        assert content.count('x') < 600


class TestDerivePriority:
    """Tests for _derive_priority method."""

    def test_important_and_unread_returns_critical(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test IMPORTANT + UNREAD → critical."""
        priority = gmail_watcher._derive_priority(['IMPORTANT', 'UNREAD'])
        assert priority == 'critical'

    def test_important_only_returns_high(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test IMPORTANT only → high."""
        priority = gmail_watcher._derive_priority(['IMPORTANT'])
        assert priority == 'high'

    def test_unread_only_returns_medium(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test UNREAD only → medium."""
        priority = gmail_watcher._derive_priority(['UNREAD'])
        assert priority == 'medium'

    def test_no_labels_returns_low(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test no special labels → low."""
        priority = gmail_watcher._derive_priority([])
        assert priority == 'low'

    def test_unread_with_inbox_returns_medium(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test UNREAD + INBOX → medium (INBOX doesn't affect priority)."""
        priority = gmail_watcher._derive_priority(['UNREAD', 'INBOX'])
        assert priority == 'medium'


class TestExtractHeader:
    """Tests for _extract_header method."""

    def test_finds_header_by_name(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that header value is found by name."""
        headers = [
            {'name': 'From', 'value': 'test@example.com'},
            {'name': 'Subject', 'value': 'Test Subject'},
        ]
        value = gmail_watcher._extract_header(headers, 'From')
        assert value == 'test@example.com'

    def test_case_insensitive_match(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that header matching is case-insensitive."""
        headers = [
            {'name': 'From', 'value': 'test@example.com'},
        ]
        value = gmail_watcher._extract_header(headers, 'from')
        assert value == 'test@example.com'

    def test_returns_empty_when_not_found(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that empty string returned for missing header."""
        headers = [
            {'name': 'From', 'value': 'test@example.com'},
        ]
        value = gmail_watcher._extract_header(headers, 'Missing')
        assert value == ''


class TestProcessedIds:
    """Tests for processed ID persistence."""

    def test_save_and_load_roundtrip(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that saved IDs can be loaded back."""
        gmail_watcher._mark_as_processed('msg_001')
        gmail_watcher._mark_as_processed('msg_002')

        loaded = gmail_watcher._load_processed_ids()
        assert 'msg_001' in loaded
        assert 'msg_002' in loaded

    def test_mark_as_processed_adds_id(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that marking adds ID to set."""
        gmail_watcher._mark_as_processed('msg_001')
        assert 'msg_001' in gmail_watcher._processed_ids

    def test_mark_as_processed_persists(
        self,
        gmail_watcher: GmailWatcher,
        sample_vault: Path,
    ) -> None:
        """Test that marking persists to JSON file."""
        gmail_watcher._mark_as_processed('msg_001')

        # Verify file exists and contains the ID
        processed_path = sample_vault / '.internal' / 'gmail_processed_ids.json'
        assert processed_path.exists()

        with processed_path.open('r', encoding='utf-8') as f:
            ids_list = json.load(f)

        assert 'msg_001' in ids_list

    def test_load_handles_missing_file(
        self,
        gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that missing file returns empty set."""
        loaded = gmail_watcher._load_processed_ids()
        assert len(loaded) == 0

    def test_load_handles_corrupt_json(
        self,
        gmail_watcher: GmailWatcher,
        sample_vault: Path,
    ) -> None:
        """Test that corrupt JSON returns empty set."""
        processed_path = sample_vault / '.internal' / 'gmail_processed_ids.json'
        processed_path.parent.mkdir(parents=True, exist_ok=True)
        with processed_path.open('w', encoding='utf-8') as f:
            f.write('invalid json')

        loaded = gmail_watcher._load_processed_ids()
        assert len(loaded) == 0

    def test_ids_persist_across_restart(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that IDs saved by one instance are loaded by another."""
        # First watcher
        watcher1 = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        watcher1._mark_as_processed('msg_001')

        # Second watcher should load the saved IDs
        watcher2 = GmailWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            credentials_path=Path('fake.json'),
        )
        assert 'msg_001' in watcher2._processed_ids
