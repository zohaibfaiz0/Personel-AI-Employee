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
import os
from datetime import UTC, datetime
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

# Try to import Google libraries — tests will mock _build_gmail_service
# so these are never actually used in tests
_google_available: bool = False

try:
    from google.auth.transport.requests import Request  # type: ignore[import-untyped]
    from google.oauth2.credentials import Credentials  # type: ignore[import-untyped]
    from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore[import-untyped]
    from googleapiclient.discovery import build  # type: ignore[import-untyped]
    _google_available = True
except ImportError:
    pass

logger = logging.getLogger(__name__)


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
        super().__init__(vault_manager, log_writer, check_interval, 'gmail_watcher')

        # Resolve credentials path
        if credentials_path is None:
            creds_env = os.environ.get('GMAIL_CREDENTIALS_PATH')
            if creds_env:
                credentials_path = Path(creds_env)
            else:
                raise ConfigurationError(
                    'credentials_path not provided and GMAIL_CREDENTIALS_PATH not set'
                )

        self._credentials_path = credentials_path.resolve()
        self._gmail_query = gmail_query
        self._token_path = vault_manager.vault_path / '.internal' / 'gmail_token.json'
        self._processed_ids_path = (
            vault_manager.vault_path / '.internal' / 'gmail_processed_ids.json'
        )
        self._processed_ids: set[str] = self._load_processed_ids()
        self._service: Any = None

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
        # Build service if not yet built
        if self._service is None:
            self._service = self._build_gmail_service()

        try:
            # Query Gmail for messages
            response = (
                self._service.users().messages().list(userId='me', q=self._gmail_query).execute()
            )

            # Extract message IDs
            messages = response.get('messages', [])
            if not messages:
                return []

            # Filter out already-processed messages
            new_message_ids = [
                msg['id'] for msg in messages if msg['id'] not in self._processed_ids
            ]

            if not new_message_ids:
                return []

            # Get details for each new message
            new_messages: list[dict[str, Any]] = []
            for msg_id in new_message_ids:
                details = self._get_message_details(msg_id)
                new_messages.append(details)

            return new_messages

        except Exception as e:
            # Handle HTTP errors with specific status codes
            resp = getattr(e, 'resp', None)
            status = getattr(resp, 'status', None)

            if status == 429:
                raise TransientError('Gmail rate limited') from e
            elif status in (401, 403):
                raise AuthenticationError('Gmail authentication failed') from e
            elif status is not None and status >= 500:
                raise TransientError(f'Gmail server error: {status}') from e
            else:
                raise TransientError(f'Gmail API error: {e}') from e

    def create_action_file(self, item: dict[str, Any]) -> Path:
        """Create a task file in /Inbox for a new email.

        Generates a Markdown file with frontmatter containing email
        metadata and a body with the email content preview.

        Args:
            item: Message detail dict from check_for_updates().

        Returns:
            Path to the created task file.
        """
        # Extract fields from item
        message_id = item['id']
        subject = item.get('subject', '(no subject)')
        sender = item.get('from', 'unknown')
        received = item.get(
            'date',
            datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
        )
        labels = item.get('labels', [])
        snippet = item.get('snippet', '')

        # Derive priority
        priority = self._derive_priority(labels)

        # Generate filename
        date_str = datetime.now(UTC).strftime('%Y%m%d')
        filename = f'EMAIL_{sanitize_filename(message_id)}_{date_str}.md'

        # Build frontmatter
        metadata = {
            'type': 'email',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': priority,
            'source': 'gmail_watcher',
            'from': sender,
            'subject': subject,
            'message_id': message_id,
            'domain': 'business',  # Emails default to business domain
        }

        # Build body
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

        # Generate and write file
        content = generate_frontmatter(metadata, body)
        filepath = self._vault_manager.write_task_file(filename, content, 'Inbox')

        # Mark as processed
        self._mark_as_processed(message_id)

        return filepath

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
        if not _google_available:
            raise ConfigurationError(
                'Google API libraries not installed. '
                'Install with: uv add google-api-python-client google-auth-oauthlib'
            )

        # Import google libraries for type checking
        from google.auth.transport.requests import Request  # type: ignore[import-untyped]
        from google.oauth2.credentials import Credentials  # type: ignore[import-untyped]
        from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore[import-untyped]
        from googleapiclient.discovery import build  # type: ignore[import-untyped]

        creds = None

        # First, try to use environment variables for credentials
        client_id = os.environ.get('GMAIL_CLIENT_ID')
        client_secret = os.environ.get('GMAIL_CLIENT_SECRET')
        refresh_token = os.environ.get('GMAIL_REFRESH_TOKEN')

        if client_id and client_secret and refresh_token:
            # Use credentials from environment variables
            try:
                creds = Credentials(
                    token=None,
                    refresh_token=refresh_token,
                    token_uri='https://oauth2.googleapis.com/token',
                    client_id=client_id,
                    client_secret=client_secret,
                    scopes=['https://www.googleapis.com/auth/gmail.readonly'],
                )
                creds.refresh(Request())
                logger.info('Using Gmail credentials from environment variables')
            except Exception as e:
                logger.warning('Failed to use env credentials: %s, trying token file', e)
                creds = None

        # Fallback: Load credentials from token file if it exists
        if not creds and self._token_path.exists():
            try:
                with self._token_path.open('r', encoding='utf-8') as f:
                    token_content = f.read()
                if token_content.strip():  # Only if file is not empty
                    creds = Credentials.from_authorized_user_file(str(self._token_path))
                    logger.info('Using Gmail credentials from token file')
            except Exception as e:
                logger.warning('Failed to load token file: %s', e)
                creds = None

        # If credentials are invalid or missing, try credentials.json file
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    raise AuthenticationError(f'Failed to refresh token: {e}') from e
            elif self._credentials_path.exists():
                try:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        str(self._credentials_path),
                        scopes=['https://www.googleapis.com/auth/gmail.readonly'],
                    )
                    creds = flow.run_local_server(port=0)
                except Exception as e:
                    raise AuthenticationError(f'OAuth flow failed: {e}') from e
            else:
                raise AuthenticationError(
                    'No valid Gmail credentials found. Set GMAIL_CLIENT_ID, '
                    'GMAIL_CLIENT_SECRET, and GMAIL_REFRESH_TOKEN in .env, or run '
                    'scripts/get_gmail_token.py'
                )

            # Save credentials for next run
            try:
                self._token_path.parent.mkdir(parents=True, exist_ok=True)
                with self._token_path.open('w', encoding='utf-8') as f:
                    creds.to_json(f)
            except Exception as e:
                logger.warning('Failed to save token: %s', e)

        # Build service
        try:
            service: Any = build('gmail', 'v1', credentials=creds)  # type: ignore[no-untyped-call]
            return service  # type: ignore[return-value]
        except Exception as e:
            raise AuthenticationError(f'Failed to build Gmail service: {e}') from e

    def _get_message_details(self, message_id: str) -> dict[str, Any]:
        """Fetch full message details from Gmail API.

        Args:
            message_id: Gmail message ID.

        Returns:
            Dict with extracted message fields: id, subject, from,
            date, labels, snippet.
        """
        msg = (
            self._service.users()
            .messages()
            .get(
                userId='me',
                id=message_id,
                format='metadata',
                metadataHeaders=['From', 'Subject', 'Date'],
            )
            .execute()
        )

        # Extract headers
        headers = msg.get('payload', {}).get('headers', [])
        subject = self._extract_header(headers, 'Subject')
        sender = self._extract_header(headers, 'From')
        date = self._extract_header(headers, 'Date')

        # Extract labels
        labels = msg.get('labelIds', [])

        # Extract snippet
        snippet = msg.get('snippet', '')

        return {
            'id': message_id,
            'subject': subject,
            'from': sender,
            'date': date,
            'labels': labels,
            'snippet': snippet,
        }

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
        name_lower = name.lower()
        for header in headers:
            if header.get('name', '').lower() == name_lower:
                return header.get('value', '')
        return ''

    def _load_processed_ids(self) -> set[str]:
        """Load processed message IDs from the persistent JSON file.

        Returns:
            Set of previously processed message ID strings.
            Returns empty set if file doesn't exist or is corrupted.
        """
        if not self._processed_ids_path.exists():
            return set()

        try:
            with self._processed_ids_path.open('r', encoding='utf-8') as f:
                ids_list = json.load(f)
            return set(ids_list)
        except (OSError, json.JSONDecodeError) as e:
            logger.warning('Failed to load processed IDs: %s', e)
            return set()

    def _save_processed_ids(self) -> None:
        """Save processed message IDs to the persistent JSON file.

        Writes the current set of processed IDs to the JSON file,
        creating parent directories if needed.
        """
        # Ensure parent directory exists
        self._processed_ids_path.parent.mkdir(parents=True, exist_ok=True)

        # Write sorted list for determinism
        with self._processed_ids_path.open('w', encoding='utf-8') as f:
            json.dump(sorted(self._processed_ids), f)

    def _mark_as_processed(self, message_id: str) -> None:
        """Add a message ID to the processed set and persist.

        Args:
            message_id: Gmail message ID to mark as processed.
        """
        self._processed_ids.add(message_id)
        self._save_processed_ids()
