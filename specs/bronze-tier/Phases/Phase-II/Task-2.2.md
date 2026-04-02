# Current Task: 2.2 — Gmail Watcher

## Objective
Build the Gmail watcher that polls for new unread emails via the Gmail API, filters out already-processed messages, derives priority from Gmail labels, and creates task files in `/Inbox` with proper frontmatter. The watcher tracks processed message IDs in a JSON file to avoid duplicates across restarts.

**ALL Gmail API calls must be mocked in tests — never invoke the real API.**

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/watchers/gmail_watcher.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_gmail_watcher.py`
**Action:** Create new file

---

## Dependencies

```python
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from ai_employee.exceptions import (
    AuthenticationError,
    ConfigurationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher
```

**NOTE on google libraries:** The implementation should import from google libraries, but in tests ALL google API interactions are mocked. If google libraries are not installed, the implementation should handle ImportError gracefully or we add them as optional dependencies. For Bronze tier, the actual Google API calls are behind methods that tests mock entirely.

**PRACTICAL APPROACH:** Since we may not have google-api-python-client installed, structure the code so the Gmail service building is isolated in `_build_gmail_service()` which tests always mock. The import of google libraries should be inside that method or guarded with try/except at module level.

---

## Architecture Overview

```
GmailWatcher(BaseWatcher)
├── __init__()                — Accepts credentials_path, gmail_query, loads processed IDs
├── check_for_updates()       — Polls Gmail API, filters processed, returns new messages
├── create_action_file()      — Creates EMAIL_<id>_<date>.md in /Inbox
├── _build_gmail_service()    — Creates Gmail API client (isolated for mocking)
├── _get_message_details()    — Fetches full message from Gmail API
├── _derive_priority()        — Maps Gmail labels to priority levels
├── _extract_snippet()        — Extracts email body preview
├── _load_processed_ids()     — Reads from .internal/gmail_processed_ids.json
├── _save_processed_ids()     — Writes to .internal/gmail_processed_ids.json
└── _mark_as_processed()      — Adds ID to processed set and saves
```

---

## GmailWatcher Class

```python
class GmailWatcher(BaseWatcher):
    """Watches Gmail for new unread emails and creates task files.

    Polls the Gmail API at regular intervals for unread messages,
    filters out already-processed emails, and creates Markdown task
    files in the vault's /Inbox folder for the orchestrator to process.

    Deduplication is handled by tracking processed message IDs in a
    JSON file at vault/.internal/gmail_processed_ids.json. This
    persists across restarts.

    Priority is derived from Gmail labels:
    - IMPORTANT + UNREAD → critical
    - IMPORTANT → high
    - UNREAD (default) → medium
    - No special labels → low

    Attributes:
        _credentials_path: Path to Gmail OAuth2 credentials.json.
        _token_path: Path to stored OAuth2 token.
        _gmail_query: Gmail search query for polling.
        _processed_ids: Set of already-processed message IDs.
        _processed_ids_path: Path to the processed IDs JSON file.
        _service: Gmail API service instance (lazy-initialized).

    Example:
        >>> watcher = GmailWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     credentials_path=Path('credentials.json'),
        ...     check_interval=120,
        ... )
        >>> watcher.run()  # Polls every 120 seconds
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
    credentials_path: Path | None = None,
    gmail_query: str = 'is:unread',
    check_interval: int = 120,
) -> None:
    """Initialize the GmailWatcher.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
        credentials_path: Path to Gmail OAuth2 credentials.json.
            If None, reads from GMAIL_CREDENTIALS_PATH env var.
        gmail_query: Gmail search query. Defaults to 'is:unread'.
        check_interval: Seconds between polls. Defaults to 120.
    """
```

**Behavior:**
- Call `super().__init__(vault_manager, log_writer, check_interval, 'gmail_watcher')`
- Store `credentials_path` (resolve from env var if None)
- Store `gmail_query`
- Set `_token_path = vault_manager.vault_path / '.internal' / 'gmail_token.json'`
- Set `_processed_ids_path = vault_manager.vault_path / '.internal' / 'gmail_processed_ids.json'`
- Load processed IDs: `self._processed_ids = self._load_processed_ids()`
- Initialize `_service = None` (lazy — built on first check)

---

### check_for_updates()

```python
def check_for_updates(self) -> list[dict[str, Any]]:
    """Poll Gmail for new unread messages.

    Queries the Gmail API, filters out already-processed messages,
    and returns details for each new message.

    Returns:
        List of message detail dicts for unprocessed emails.
        Empty list if no new emails found.

    Raises:
        TransientError: On rate limits (HTTP 429) or server errors (5xx).
        AuthenticationError: On authentication failures (HTTP 401/403).
    """
```

**Behavior:**
1. Build service if not yet built: `if self._service is None: self._service = self._build_gmail_service()`
2. Call Gmail API list: `self._service.users().messages().list(userId='me', q=self._gmail_query).execute()`
3. Extract message IDs from response (`response.get('messages', [])`)
4. Filter out IDs already in `self._processed_ids`
5. For each new message ID, call `_get_message_details(msg_id)`
6. Return list of message detail dicts
7. Handle `HttpError`:
   - Status 429 → raise `TransientError('Rate limited')`
   - Status 401 or 403 → raise `AuthenticationError('Gmail auth failed')`
   - Status >= 500 → raise `TransientError(f'Gmail server error: {status}')`
8. Handle connection errors → raise `TransientError`

---

### create_action_file()

```python
def create_action_file(self, item: dict[str, Any]) -> Path:
    """Create a task file in /Inbox for a new email.

    Generates a Markdown file with frontmatter containing email
    metadata and a body with the email content preview.

    Args:
        item: Message detail dict from check_for_updates().

    Returns:
        Path to the created task file.
    """
```

**Behavior:**
1. Extract fields from `item`:
   - `message_id = item['id']`
   - `subject = item.get('subject', '(no subject)')`
   - `sender = item.get('from', 'unknown')`
   - `received = item.get('date', datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))`
   - `labels = item.get('labels', [])`
   - `snippet = item.get('snippet', '')`
2. Derive priority: `priority = self._derive_priority(labels)`
3. Generate timestamp for filename: `datetime.now(timezone.utc).strftime('%Y%m%d')`
4. Generate filename: `f'EMAIL_{sanitize_filename(message_id)}_{date_str}.md'`
5. Build frontmatter metadata:
   ```python
   metadata = {
       'type': 'email',
       'created': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
       'status': 'pending',
       'priority': priority,
       'source': 'gmail_watcher',
       'from': sender,
       'subject': subject,
       'message_id': message_id,
   }
   ```
6. Build body:
   ```python
   body = (
       f'# New Email: {subject}\n'
       '\n'
       f'**From:** {sender}\n'
       f'**Subject:** {subject}\n'
       f'**Received:** {received}\n'
       '\n'
       '## Content\n'
       '\n'
       f'{snippet[:500]}\n'
       '\n'
       '## Suggested Actions\n'
       '\n'
       '- [ ] Analyze email content and intent\n'
       '- [ ] Draft appropriate response\n'
       '- [ ] Determine if any follow-up tasks are needed\n'
   )
   ```
7. Generate full content: `generate_frontmatter(metadata, body)`
8. Write file: `self._vault_manager.write_task_file(filename, content, 'Inbox')`
9. Mark as processed: `self._mark_as_processed(message_id)`
10. Return the file path

---

### _build_gmail_service()

```python
def _build_gmail_service(self) -> Any:
    """Build the Gmail API service client.

    Handles OAuth2 credential loading, token refresh, and
    service creation. This method is isolated to enable
    easy mocking in tests.

    Returns:
        Gmail API service object.

    Raises:
        ConfigurationError: If credentials file is missing.
        AuthenticationError: If authentication fails.
    """
```

**Behavior:**
- Try to import google libraries
- Load credentials from token file if it exists
- If no valid credentials, use InstalledAppFlow to authenticate
- Save refreshed token
- Build and return service with `build('gmail', 'v1', credentials=creds)`
- This method is ALWAYS mocked in tests

---

### _get_message_details()

```python
def _get_message_details(self, message_id: str) -> dict[str, Any]:
    """Fetch full message details from Gmail API.

    Args:
        message_id: Gmail message ID.

    Returns:
        Dict with extracted message fields: id, subject, from,
        date, labels, snippet.
    """
```

**Behavior:**
1. Call: `self._service.users().messages().get(userId='me', id=message_id, format='metadata', metadataHeaders=['From', 'Subject', 'Date']).execute()`
2. Extract headers from response payload
3. Extract labels from `msg.get('labelIds', [])`
4. Extract snippet from `msg.get('snippet', '')`
5. Return dict with: `id`, `subject`, `from`, `date`, `labels`, `snippet`

---

### _derive_priority()

```python
def _derive_priority(self, labels: list[str]) -> str:
    """Derive task priority from Gmail label IDs.

    Priority mapping:
    - IMPORTANT + UNREAD → 'critical'
    - IMPORTANT only → 'high'
    - UNREAD only → 'medium'
    - No special labels → 'low'

    Args:
        labels: List of Gmail label ID strings.

    Returns:
        Priority string: 'critical', 'high', 'medium', or 'low'.
    """
```

**Behavior:**
```python
is_important = 'IMPORTANT' in labels
is_unread = 'UNREAD' in labels

if is_important and is_unread:
    return 'critical'
elif is_important:
    return 'high'
elif is_unread:
    return 'medium'
else:
    return 'low'
```

---

### _extract_header()

```python
def _extract_header(
    self,
    headers: list[dict[str, str]],
    name: str,
) -> str:
    """Extract a header value from Gmail message headers.

    Args:
        headers: List of header dicts with 'name' and 'value' keys.
        name: Header name to find (case-insensitive).

    Returns:
        Header value, or empty string if not found.
    """
```

**Behavior:**
- Search headers list for matching name (case-insensitive)
- Return value if found, empty string if not

---

### _load_processed_ids()

```python
def _load_processed_ids(self) -> set[str]:
    """Load processed message IDs from the persistent JSON file.

    Returns:
        Set of previously processed message ID strings.
        Returns empty set if file doesn't exist or is corrupted.
    """
```

**Behavior:**
- If file doesn't exist, return empty set
- Read JSON file, parse as list, convert to set
- On JSON decode error, log warning and return empty set

---

### _save_processed_ids()

```python
def _save_processed_ids(self) -> None:
    """Save processed message IDs to the persistent JSON file.

    Writes the current set of processed IDs to the JSON file,
    creating parent directories if needed.
    """
```

**Behavior:**
- Ensure parent directory exists
- Write `json.dumps(sorted(self._processed_ids))` to file
- Use `encoding='utf-8'`

---

### _mark_as_processed()

```python
def _mark_as_processed(self, message_id: str) -> None:
    """Add a message ID to the processed set and persist.

    Args:
        message_id: Gmail message ID to mark as processed.
    """
```

**Behavior:**
- Add to `self._processed_ids`
- Call `self._save_processed_ids()`

---

## Module Structure

```python
"""Gmail watcher for detecting and processing new emails.

This module implements the GmailWatcher, which polls the Gmail API
for new unread emails and creates task files in the vault's /Inbox
folder. Processed message IDs are tracked in a JSON file to prevent
duplicates across restarts.

Priority Mapping:
    IMPORTANT + UNREAD → critical
    IMPORTANT only     → high
    UNREAD only        → medium
    No special labels  → low

Generated File Format:
    EMAIL_<message_id>_<YYYYMMDD>.md with frontmatter containing
    type, created, status, priority, source, from, subject, message_id.

Deduplication:
    Processed IDs stored in vault/.internal/gmail_processed_ids.json

Usage:
    >>> watcher = GmailWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     credentials_path=Path('credentials.json'),
    ... )
    >>> watcher.run()  # Blocks, polls every 120s
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import (
    AuthenticationError,
    ConfigurationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher

logger = logging.getLogger(__name__)


class GmailWatcher(BaseWatcher):
    """Watches Gmail for new unread emails and creates task files."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        credentials_path: Path | None = None,
        gmail_query: str = 'is:unread',
        check_interval: int = 120,
    ) -> None: ...

    def check_for_updates(self) -> list[dict[str, Any]]: ...
    def create_action_file(self, item: dict[str, Any]) -> Path: ...
    def _build_gmail_service(self) -> Any: ...
    def _get_message_details(self, message_id: str) -> dict[str, Any]: ...
    def _derive_priority(self, labels: list[str]) -> str: ...
    def _extract_header(self, headers: list[dict[str, str]], name: str) -> str: ...
    def _load_processed_ids(self) -> set[str]: ...
    def _save_processed_ids(self) -> None: ...
    def _mark_as_processed(self, message_id: str) -> None: ...
```

---

## Tests to Implement

### tests/unit/test_gmail_watcher.py

**ALL Gmail API calls must be mocked. Never invoke real Gmail.**

The key mocking strategy: mock `_build_gmail_service` to return a `MagicMock` service, and configure that mock's method chains to return test data.

```python
"""Tests for GmailWatcher module."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

from ai_employee.exceptions import (
    AuthenticationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.gmail_watcher import GmailWatcher
```

### Test Helpers

```python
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
```

### Test Classes and Methods

```python
class TestGmailWatcherInit:
    """Tests for GmailWatcher initialization."""

    def test_component_name_is_gmail_watcher(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that component name is set to 'gmail_watcher'."""

    def test_default_query_is_unread(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that default gmail_query is 'is:unread'."""

    def test_custom_query(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that custom gmail_query is stored."""

    def test_processed_ids_loaded_on_init(
        self, vault_manager: VaultManager, log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that processed IDs are loaded from file on init."""

    def test_empty_processed_ids_when_no_file(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that empty set when no processed IDs file exists."""


class TestCheckForUpdates:
    """Tests for check_for_updates method."""

    def test_returns_new_message_list(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that new messages are returned."""

    def test_filters_out_processed_ids(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that already-processed messages are excluded."""

    def test_returns_empty_when_no_new_emails(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that empty list returned when no messages."""

    def test_returns_empty_when_all_processed(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test empty list when all messages already processed."""

    def test_handles_rate_limit_raises_transient(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 429 raises TransientError."""

    def test_handles_auth_error_raises_auth(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 401 raises AuthenticationError."""

    def test_handles_server_error_raises_transient(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that HTTP 500 raises TransientError."""


class TestCreateActionFile:
    """Tests for create_action_file method."""

    def test_writes_to_inbox(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that file is created in Inbox folder."""

    def test_filename_pattern_correct(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test filename follows EMAIL_<id>_<date>.md pattern."""

    def test_frontmatter_has_all_required_fields(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter has type, status, priority, source, etc."""

    def test_frontmatter_type_is_email(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter type is 'email'."""

    def test_frontmatter_status_is_pending(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that frontmatter status is 'pending'."""

    def test_body_has_content_section(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that body includes ## Content section."""

    def test_body_has_suggested_actions(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that body includes ## Suggested Actions section."""

    def test_marks_as_processed(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that message ID is added to processed set."""

    def test_snippet_truncated_to_500_chars(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that long snippets are truncated."""


class TestDerivePriority:
    """Tests for _derive_priority method."""

    def test_important_and_unread_returns_critical(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test IMPORTANT + UNREAD → critical."""

    def test_important_only_returns_high(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test IMPORTANT only → high."""

    def test_unread_only_returns_medium(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test UNREAD only → medium."""

    def test_no_labels_returns_low(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test no special labels → low."""

    def test_unread_with_inbox_returns_medium(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test UNREAD + INBOX → medium (INBOX doesn't affect priority)."""


class TestExtractHeader:
    """Tests for _extract_header method."""

    def test_finds_header_by_name(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that header value is found by name."""

    def test_case_insensitive_match(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that header matching is case-insensitive."""

    def test_returns_empty_when_not_found(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that empty string returned for missing header."""


class TestProcessedIds:
    """Tests for processed ID persistence."""

    def test_save_and_load_roundtrip(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that saved IDs can be loaded back."""

    def test_mark_as_processed_adds_id(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that marking adds ID to set."""

    def test_mark_as_processed_persists(
        self, gmail_watcher: GmailWatcher, sample_vault: Path,
    ) -> None:
        """Test that marking persists to JSON file."""

    def test_load_handles_missing_file(
        self, gmail_watcher: GmailWatcher,
    ) -> None:
        """Test that missing file returns empty set."""

    def test_load_handles_corrupt_json(
        self, gmail_watcher: GmailWatcher, sample_vault: Path,
    ) -> None:
        """Test that corrupt JSON returns empty set."""

    def test_ids_persist_across_restart(
        self, vault_manager: VaultManager, log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that IDs saved by one instance are loaded by another."""
```

---

## Important Implementation Notes

### Google API Library Handling

Since google-api-python-client may not be installed in the test environment, use a conditional import pattern:

```python
# At module level, try to import. Tests will mock _build_gmail_service
# so the google libraries are never actually used in tests.
try:
    from google.oauth2.credentials import Credentials  # type: ignore[import-untyped]
    from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore[import-untyped]
    from google.auth.transport.requests import Request  # type: ignore[import-untyped]
    from googleapiclient.discovery import build  # type: ignore[import-untyped]
    from googleapiclient.errors import HttpError  # type: ignore[import-untyped]
    _GOOGLE_AVAILABLE = True
except ImportError:
    _GOOGLE_AVAILABLE = False
```

In `_build_gmail_service()`:
```python
if not _GOOGLE_AVAILABLE:
    raise ConfigurationError(
        'Google API libraries not installed. '
        'Install with: uv add google-api-python-client google-auth-oauthlib'
    )
```

### HttpError Mocking

Since `HttpError` might not be importable, mock it in tests:

```python
# In check_for_updates, handle errors like:
except Exception as e:
    # Check for HTTP error status codes
    status = getattr(getattr(e, 'resp', None), 'status', None)
    if status == 429:
        raise TransientError('Gmail rate limited') from e
    elif status in (401, 403):
        raise AuthenticationError('Gmail authentication failed') from e
    elif status is not None and status >= 500:
        raise TransientError(f'Gmail server error: {status}') from e
    raise TransientError(f'Gmail API error: {e}') from e
```

### Test Mocking Pattern

In tests, mock the service chain:

```python
def test_returns_new_message_list(self, gmail_watcher: GmailWatcher) -> None:
    """Test that new messages are returned."""
    # Configure list response
    gmail_watcher._service.users().messages().list(
    ).execute.return_value = _make_list_response(['msg_001', 'msg_002'])

    # Configure get response for each message
    gmail_watcher._service.users().messages().get(
    ).execute.side_effect = [
        _make_gmail_message('msg_001', subject='Email 1'),
        _make_gmail_message('msg_002', subject='Email 2'),
    ]

    items = gmail_watcher.check_for_updates()
    assert len(items) == 2
```

**Alternative simpler pattern** — since MagicMock auto-chains, just configure the execute() return:

```python
service = gmail_watcher._service
service.users.return_value.messages.return_value.list.return_value.execute.return_value = (
    _make_list_response(['msg_001'])
)
service.users.return_value.messages.return_value.get.return_value.execute.return_value = (
    _make_gmail_message('msg_001')
)
```

Pick whichever pattern works consistently — the key is ALL API calls are mocked.

---

## Completion Checklist

- [ ] `src/ai_employee/watchers/gmail_watcher.py` has module-level docstring
- [ ] `GmailWatcher` extends `BaseWatcher`
- [ ] `__init__()` accepts credentials_path, gmail_query, check_interval
- [ ] `check_for_updates()` polls Gmail API, filters processed IDs, returns new messages
- [ ] `check_for_updates()` raises TransientError on 429/5xx, AuthenticationError on 401/403
- [ ] `create_action_file()` creates `EMAIL_<id>_<date>.md` in /Inbox with proper frontmatter
- [ ] `create_action_file()` marks message as processed after creation
- [ ] `_build_gmail_service()` handles google library import and OAuth2 flow
- [ ] `_get_message_details()` extracts subject, from, date, labels, snippet
- [ ] `_derive_priority()` maps labels to critical/high/medium/low
- [ ] `_extract_header()` finds header by name (case-insensitive)
- [ ] `_load_processed_ids()` reads from .internal/gmail_processed_ids.json
- [ ] `_save_processed_ids()` writes sorted IDs to JSON
- [ ] `_mark_as_processed()` adds to set and persists
- [ ] Processed IDs persist across restarts
- [ ] Google library imports are conditional (guarded with try/except)
- [ ] Snippet truncated to 500 chars in body
- [ ] All methods have type hints and Google-style docstrings
- [ ] No print() statements
- [ ] No bare except: (Exception is caught specifically for HTTP error handling)
- [ ] Single quotes throughout
- [ ] `tests/unit/test_gmail_watcher.py` has module docstring
- [ ] ALL Gmail API calls are mocked in tests
- [ ] Test helpers create realistic mock responses
- [ ] Tests cover: init, check_for_updates, create_action_file, priority, headers, processed IDs
- [ ] All tests pass: `uv run pytest tests/unit/test_gmail_watcher.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/watchers/gmail_watcher.py tests/unit/test_gmail_watcher.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/watchers/gmail_watcher.py`
- [ ] Git commit: `feat(watchers): Gmail watcher with deduplication and priority`