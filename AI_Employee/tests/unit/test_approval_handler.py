"""Tests for ApprovalHandler module."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def approval_handler(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ApprovalHandler:
    """Create an ApprovalHandler for testing."""
    return ApprovalHandler(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )


class TestApprovalHandlerInit:
    """Tests for ApprovalHandler initialization."""

    def test_stores_vault_manager(
        self, approval_handler: ApprovalHandler, vault_manager: VaultManager
    ) -> None:
        """Test that vault_manager is stored."""
        assert approval_handler._vault_manager is vault_manager

    def test_stores_log_writer(
        self, approval_handler: ApprovalHandler, log_writer: LogWriter
    ) -> None:
        """Test that log_writer is stored."""
        assert approval_handler._log_writer is log_writer


class TestCreateApprovalRequest:
    """Tests for create_approval_request method."""

    def test_creates_file_in_pending_approval(
        self, approval_handler: ApprovalHandler, sample_vault: Path
    ) -> None:
        """Test that file is created in Pending_Approval folder."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        assert path.parent.name == 'Pending_Approval'

    def test_returns_path(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that a Path is returned."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        assert isinstance(path, Path)

    def test_file_exists(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that the created file exists on disk."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        assert path.exists()

    def test_valid_frontmatter(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that file has parseable YAML frontmatter."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert isinstance(metadata, dict)
        assert 'action_type' in metadata

    def test_frontmatter_has_action_type(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes action_type."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['action_type'] == 'send_email'

    def test_frontmatter_has_request_id(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes request_id."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert 'request_id' in metadata
        assert metadata['request_id'].startswith('APPROVAL_')

    def test_frontmatter_has_created(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes created timestamp."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert 'created' in metadata
        assert 'T' in metadata['created']

    def test_frontmatter_has_expires(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes expires timestamp."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert 'expires' in metadata

    def test_frontmatter_has_status_pending(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter status is 'pending'."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['status'] == 'pending'

    def test_frontmatter_has_risk_level(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes risk_level."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
            risk_level='high',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['risk_level'] == 'high'

    def test_frontmatter_has_task_file(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes task_file reference."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['task_file'] == 'EMAIL_abc123_20260107.md'

    def test_frontmatter_includes_plan_file_when_provided(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that plan_file is in frontmatter when provided."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
            plan_file='PLAN_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['plan_file'] == 'PLAN_abc123_20260107.md'

    def test_frontmatter_excludes_plan_file_when_none(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that plan_file is excluded from frontmatter when None."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert 'plan_file' not in metadata

    def test_frontmatter_includes_proposed_action_when_provided(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that proposed_action dict is in frontmatter."""
        details = {'to': 'client@example.com', 'subject': 'Test'}
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
            details=details,
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert 'proposed_action' in metadata
        assert metadata['proposed_action'] == details

    def test_expiry_is_24h_from_creation(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that expires is approximately 24 hours after created."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        created_dt = datetime.fromisoformat(metadata['created'].replace('Z', '+00:00'))
        expires_dt = datetime.fromisoformat(metadata['expires'].replace('Z', '+00:00'))
        diff = expires_dt - created_dt
        assert abs(diff.total_seconds() - 86400) < 5

    def test_with_all_optional_params(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test creation with all optional parameters filled."""
        path = approval_handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_abc123_20260107.md',
            plan_file='PLAN_abc123_20260107.md',
            details={'to': 'client@example.com'},
            description='Send reply to client with invoice',
            risk_level='medium',
            reasoning='Client explicitly requested the invoice.',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['description'] == 'Send reply to client with invoice'
        assert metadata['reasoning'] == 'Client explicitly requested the invoice.'
        assert metadata['plan_file'] == 'PLAN_abc123_20260107.md'

    def test_with_minimal_params(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test creation with only required parameters."""
        path = approval_handler.create_approval_request(
            action_type='create_file',
            task_file='FILE_report_20260107.md',
        )
        content = path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata['action_type'] == 'create_file'
        assert 'plan_file' not in metadata
        assert 'reasoning' not in metadata


class TestCreateApprovalBody:
    """Tests for _create_approval_body method."""

    def test_includes_action_heading(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has # Approval Request: heading."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '# Approval Request: Send Email' in body

    def test_includes_proposed_action(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes ## Proposed Action section."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '## Proposed Action' in body

    def test_includes_description(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes the description text."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Send reply to client',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert 'Send reply to client' in body

    def test_includes_details_when_provided(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that details dict items are rendered."""
        details = {'to': 'client@example.com', 'subject': 'Test'}
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            details,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '## Details' in body
        assert 'client@example.com' in body

    def test_excludes_details_when_none(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ## Details section is absent when no details."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '## Details' not in body

    def test_includes_risk_assessment(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes ## Risk Assessment section."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '## Risk Assessment' in body

    def test_includes_reasoning_when_provided(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that Claude's reasoning is included when provided."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            'Client needs response',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert "## Claude's Reasoning" in body
        assert 'Client needs response' in body

    def test_excludes_reasoning_when_empty(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that reasoning section is absent when empty."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert "## Claude's Reasoning" not in body

    def test_includes_source_task_file(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that source section includes task_file."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '## Source' in body
        assert 'test.md' in body

    def test_includes_source_plan_file(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that source section includes plan_file when provided."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            'plan.md',
        )
        assert 'plan.md' in body

    def test_includes_approve_instructions(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has approval instructions with ✅."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '✅' in body
        assert 'approve' in body

    def test_includes_reject_instructions(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has rejection instructions with ❌."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '❌' in body
        assert 'reject' in body

    def test_includes_expiry_notice(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body mentions expiry with ⏰."""
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            None,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert '⏰' in body
        assert 'expires' in body

    def test_detail_keys_formatted_as_title(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that detail keys have underscores replaced and are title-cased."""
        details = {'email_address': 'test@example.com'}
        body = approval_handler._create_approval_body(
            'send_email',
            'Test description',
            details,
            'medium',
            '',
            '2026-01-08T10:35:00Z',
            'test.md',
            None,
        )
        assert 'Email Address' in body


class TestGenerateFilename:
    """Tests for _generate_filename method."""

    def test_starts_with_approval_request(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename starts with APPROVAL_REQUEST_."""
        filename = approval_handler._generate_filename('send_email', 'APPROVAL_001')
        assert filename.startswith('APPROVAL_REQUEST_')

    def test_includes_action_type(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is in the filename."""
        filename = approval_handler._generate_filename('send_email', 'APPROVAL_001')
        assert 'send_email' in filename

    def test_ends_with_md(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename ends with .md."""
        filename = approval_handler._generate_filename('send_email', 'APPROVAL_001')
        assert filename.endswith('.md')

    def test_sanitized_action_type(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is sanitized in filename."""
        filename = approval_handler._generate_filename('send email', 'APPROVAL_001')
        assert 'send_email' in filename

    def test_includes_timestamp(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename includes a timestamp component."""
        filename = approval_handler._generate_filename('send_email', 'APPROVAL_001')
        assert 'T' in filename and 'Z' in filename


class TestGenerateRequestId:
    """Tests for _generate_request_id method."""

    def test_starts_with_approval(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ID starts with APPROVAL_."""
        request_id = approval_handler._generate_request_id('send_email', 'test.md')
        assert request_id.startswith('APPROVAL_')

    def test_includes_action_type(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is in the ID."""
        request_id = approval_handler._generate_request_id('send_email', 'test.md')
        assert 'send_email' in request_id

    def test_includes_task_stem(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that task file stem is in the ID."""
        request_id = approval_handler._generate_request_id('send_email', 'task_123.md')
        assert 'task_123' in request_id

    def test_includes_timestamp(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ID includes a timestamp."""
        request_id = approval_handler._generate_request_id('send_email', 'test.md')
        assert 'T' in request_id and 'Z' in request_id


class TestCalculateExpiry:
    """Tests for _calculate_expiry method."""

    def test_is_24_hours_after_created(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that expiry is exactly 24 hours after created."""
        created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=UTC)
        expiry = approval_handler._calculate_expiry(created)
        expiry_dt = datetime.fromisoformat(expiry.replace('Z', '+00:00'))
        expected = created + timedelta(hours=24)
        assert expiry_dt == expected

    def test_returns_iso_format(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that return value is ISO-8601 formatted string."""
        created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=UTC)
        expiry = approval_handler._calculate_expiry(created)
        assert isinstance(expiry, str)
        assert 'T' in expiry

    def test_ends_with_z(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test that timestamp ends with Z (UTC indicator)."""
        created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=UTC)
        expiry = approval_handler._calculate_expiry(created)
        assert expiry.endswith('Z')

    def test_specific_known_value(
        self,
        approval_handler: ApprovalHandler,
    ) -> None:
        """Test with a known input/output pair."""
        created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=UTC)
        expiry = approval_handler._calculate_expiry(created)
        assert expiry == '2026-01-08T10:35:00Z'
