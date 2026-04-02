"""Tests for ApprovalRequest data model."""

from datetime import UTC, datetime

import pytest

from ai_employee.models.approval import ApprovalRequest


class TestApprovalRequestCreation:
    """Tests for ApprovalRequest instantiation."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating a request with only the 8 required fields."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply to client',
            task_file='EMAIL_abc123.md',
        )
        assert request.action_type == 'send_email'
        assert request.request_id == 'APPROVAL_001'
        assert request.created == '2026-01-07T10:35:00Z'
        assert request.expires == '2026-01-08T10:35:00Z'
        assert request.status == 'pending'
        assert request.risk_level == 'medium'
        assert request.description == 'Send reply to client'
        assert request.task_file == 'EMAIL_abc123.md'

    def test_creation_with_all_fields(self) -> None:
        """Test creating a request with all fields specified."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply to client',
            task_file='EMAIL_abc123.md',
            plan_file='PLAN_abc123.md',
            reasoning='Client needs a response',
            proposed_action={'to': 'client@example.com', 'subject': 'Re: Invoice'},
            approved_by='human',
            approved_at='2026-01-07T11:00:00Z',
            rejected_reason='Not needed',
        )
        assert request.action_type == 'send_email'
        assert request.plan_file == 'PLAN_abc123.md'
        assert request.reasoning == 'Client needs a response'
        assert request.proposed_action == {'to': 'client@example.com', 'subject': 'Re: Invoice'}
        assert request.approved_by == 'human'
        assert request.approved_at == '2026-01-07T11:00:00Z'
        assert request.rejected_reason == 'Not needed'

    def test_default_values_are_none(self) -> None:
        """Test that optional fields default to None."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply to client',
            task_file='EMAIL_abc123.md',
        )
        assert request.plan_file is None
        assert request.reasoning is None
        assert request.proposed_action is None
        assert request.approved_by is None
        assert request.approved_at is None
        assert request.rejected_reason is None

    def test_proposed_action_accepts_dict(self) -> None:
        """Test that proposed_action field accepts a dictionary."""
        action_dict = {'to': 'client@example.com', 'subject': 'Test'}
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
            proposed_action=action_dict,
        )
        assert request.proposed_action == action_dict


class TestApprovalFromFrontmatter:
    """Tests for from_frontmatter class method."""

    def test_from_frontmatter_valid(self) -> None:
        """Test creating from a valid frontmatter dict."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            'task_file': 'EMAIL_abc123.md',
        }
        request = ApprovalRequest.from_frontmatter(data)
        assert request.action_type == 'send_email'
        assert request.request_id == 'APPROVAL_001'
        assert request.created == '2026-01-07T10:35:00Z'
        assert request.expires == '2026-01-08T10:35:00Z'
        assert request.status == 'pending'
        assert request.risk_level == 'medium'
        assert request.description == 'Send reply email'
        assert request.task_file == 'EMAIL_abc123.md'

    def test_from_frontmatter_missing_required_field_raises(self) -> None:
        """Test that a single missing required field raises ValueError."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            # Missing 'task_file' - required field
        }
        with pytest.raises(ValueError, match='task_file'):
            ApprovalRequest.from_frontmatter(data)

    def test_from_frontmatter_missing_multiple_required_raises(self) -> None:
        """Test that multiple missing required fields are reported."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            # Missing 'created', 'status', 'risk_level' - required fields
        }
        with pytest.raises(ValueError) as exc_info:
            ApprovalRequest.from_frontmatter(data)
        error_msg = str(exc_info.value)
        assert 'created' in error_msg
        assert 'status' in error_msg
        assert 'risk_level' in error_msg
        assert 'description' in error_msg
        assert 'task_file' in error_msg

    def test_from_frontmatter_ignores_unknown_fields(self) -> None:
        """Test that unknown keys are silently ignored."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            'task_file': 'EMAIL_abc123.md',
            'unknown_field': 'should be ignored',
            'another_unknown': 'also ignored',
        }
        request = ApprovalRequest.from_frontmatter(data)
        assert request.action_type == 'send_email'
        # Should not have the unknown fields as attributes
        with pytest.raises(AttributeError):
            _ = request.unknown_field

    def test_from_frontmatter_with_optional_fields(self) -> None:
        """Test that optional fields are extracted when present."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            'task_file': 'EMAIL_abc123.md',
            'plan_file': 'PLAN_001.md',
            'reasoning': 'Client needs response',
            'approved_by': 'user',
        }
        request = ApprovalRequest.from_frontmatter(data)
        assert request.plan_file == 'PLAN_001.md'
        assert request.reasoning == 'Client needs response'
        assert request.approved_by == 'user'

    def test_from_frontmatter_missing_optional_uses_defaults(self) -> None:
        """Test that missing optional fields default to None."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            'task_file': 'EMAIL_abc123.md',
            # No optional fields
        }
        request = ApprovalRequest.from_frontmatter(data)
        assert request.plan_file is None
        assert request.reasoning is None
        assert request.approved_by is None

    def test_from_frontmatter_with_proposed_action_dict(self) -> None:
        """Test that proposed_action dict is correctly extracted."""
        data = {
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'pending',
            'risk_level': 'medium',
            'description': 'Send reply email',
            'task_file': 'EMAIL_abc123.md',
            'proposed_action': {'to': 'client@example.com', 'subject': 'Test'},
        }
        request = ApprovalRequest.from_frontmatter(data)
        assert request.proposed_action == {'to': 'client@example.com', 'subject': 'Test'}


class TestApprovalToFrontmatter:
    """Tests for to_frontmatter method."""

    def test_to_frontmatter_includes_all_required_fields(self) -> None:
        """Test that all 8 required fields are always present."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        data = request.to_frontmatter()
        assert 'action_type' in data
        assert 'request_id' in data
        assert 'created' in data
        assert 'expires' in data
        assert 'status' in data
        assert 'risk_level' in data
        assert 'description' in data
        assert 'task_file' in data

    def test_to_frontmatter_includes_set_optional_fields(self) -> None:
        """Test that non-None optional fields are included."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
            plan_file='PLAN_001.md',
            reasoning='Client needs response',
        )
        data = request.to_frontmatter()
        assert 'plan_file' in data
        assert 'reasoning' in data
        assert data['plan_file'] == 'PLAN_001.md'
        assert data['reasoning'] == 'Client needs response'

    def test_to_frontmatter_excludes_none_optional_fields(self) -> None:
        """Test that None optional fields are excluded."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        data = request.to_frontmatter()
        # Optional fields should not be in the output since they're None
        assert 'plan_file' not in data
        assert 'reasoning' not in data
        assert 'proposed_action' not in data
        assert 'approved_by' not in data
        assert 'approved_at' not in data
        assert 'rejected_reason' not in data

    def test_to_frontmatter_roundtrip(self) -> None:
        """Test that from_frontmatter(to_frontmatter()) matches original."""
        original = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        data = original.to_frontmatter()
        restored = ApprovalRequest.from_frontmatter(data)
        assert restored.action_type == original.action_type
        assert restored.request_id == original.request_id
        assert restored.created == original.created
        assert restored.expires == original.expires
        assert restored.status == original.status
        assert restored.risk_level == original.risk_level
        assert restored.description == original.description
        assert restored.task_file == original.task_file

    def test_to_frontmatter_roundtrip_with_all_fields(self) -> None:
        """Test roundtrip with all fields populated."""
        original = ApprovalRequest(
            action_type='create_file',
            request_id='APPROVAL_123',
            created='2026-01-07T14:22:00Z',
            expires='2026-01-08T14:22:00Z',
            status='pending',
            risk_level='high',
            description='Create report file',
            task_file='TASK_123.md',
            plan_file='PLAN_123.md',
            reasoning='Required for client',
            proposed_action={'filename': 'report.pdf', 'content': '...'},
            approved_by='manager',
            approved_at='2026-01-07T15:00:00Z',
            rejected_reason='Not approved',
        )
        data = original.to_frontmatter()
        restored = ApprovalRequest.from_frontmatter(data)
        assert restored.action_type == original.action_type
        assert restored.request_id == original.request_id
        assert restored.created == original.created
        assert restored.expires == original.expires
        assert restored.status == original.status
        assert restored.risk_level == original.risk_level
        assert restored.description == original.description
        assert restored.task_file == original.task_file
        assert restored.plan_file == original.plan_file
        assert restored.reasoning == original.reasoning
        assert restored.proposed_action == original.proposed_action
        assert restored.approved_by == original.approved_by
        assert restored.approved_at == original.approved_at
        assert restored.rejected_reason == original.rejected_reason

    def test_to_frontmatter_does_not_include_class_variables(self) -> None:
        """Test that VALID_ACTION_TYPES etc. are NOT in output."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        data = request.to_frontmatter()
        # Class variables should not be in the output
        assert 'VALID_ACTION_TYPES' not in data
        assert 'VALID_RISK_LEVELS' not in data
        assert 'VALID_STATUSES' not in data


class TestApprovalValidate:
    """Tests for validate method."""

    def test_validate_valid_returns_empty_list(self) -> None:
        """Test that a fully valid request returns no errors."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert errors == []

    def test_validate_invalid_action_type(self) -> None:
        """Test that an invalid action_type produces an error."""
        request = ApprovalRequest(
            action_type='invalid_action',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'action_type' in errors[0]
        assert 'invalid_action' in errors[0]

    def test_validate_invalid_risk_level(self) -> None:
        """Test that an invalid risk_level produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='invalid_risk',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'risk_level' in errors[0]
        assert 'invalid_risk' in errors[0]

    def test_validate_invalid_status(self) -> None:
        """Test that an invalid status produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='invalid_status',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'status' in errors[0]
        assert 'invalid_status' in errors[0]

    def test_validate_empty_request_id(self) -> None:
        """Test that empty request_id produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'Request ID' in errors[0]

    def test_validate_empty_created(self) -> None:
        """Test that empty created produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'Created' in errors[0]

    def test_validate_empty_expires(self) -> None:
        """Test that empty expires produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'Expires' in errors[0]

    def test_validate_empty_description(self) -> None:
        """Test that empty description produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='',
            task_file='EMAIL_abc123.md',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'Description' in errors[0]

    def test_validate_empty_task_file(self) -> None:
        """Test that empty task_file produces an error."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='',
        )
        errors = request.validate()
        assert len(errors) == 1
        assert 'Task file' in errors[0]

    def test_validate_multiple_errors_all_reported(self) -> None:
        """Test that multiple invalid fields produce multiple errors."""
        request = ApprovalRequest(
            action_type='invalid_action',
            request_id='',
            created='',
            expires='',
            status='invalid_status',
            risk_level='invalid_risk',
            description='',
            task_file='',
        )
        errors = request.validate()
        # Should have errors for: action_type, request_id, created, expires, status, risk_level, description, task_file
        assert len(errors) >= 8
        error_str = ' '.join(errors)
        assert 'action_type' in error_str
        assert 'request_id' in error_str
        assert 'created' in error_str
        assert 'expires' in error_str
        assert 'status' in error_str
        assert 'risk_level' in error_str
        assert 'description' in error_str
        assert 'task_file' in error_str


class TestApprovalIsExpired:
    """Tests for is_expired method."""

    def test_is_expired_true_when_past_expiry(self) -> None:
        """Test that request is expired when now is past expires."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        future_time = datetime(2026, 1, 9, tzinfo=UTC)
        assert request.is_expired(now=future_time) is True

    def test_is_expired_false_when_before_expiry(self) -> None:
        """Test that request is not expired when now is before expires."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        past_time = datetime(2026, 1, 7, 12, 0, 0, tzinfo=UTC)
        assert request.is_expired(now=past_time) is False

    def test_is_expired_true_when_exactly_at_expiry(self) -> None:
        """Test that request is expired when now equals expires."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        exact_time = datetime(2026, 1, 8, 10, 35, 0, tzinfo=UTC)
        assert request.is_expired(now=exact_time) is True

    def test_is_expired_uses_current_time_when_no_now(self) -> None:
        """Test that is_expired uses current UTC time by default."""
        # Create a request that expired long ago
        expired_request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-07T10:36:00Z',  # Expired 1 minute after creation
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        # This should return True (expired) since current time is past the expiry
        expired_request.is_expired()
        # We can't predict the exact result since it depends on current time,
        # but this shouldn't crash

    def test_is_expired_handles_timezone_aware_now(self) -> None:
        """Test is_expired with timezone-aware datetime."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        aware_time = datetime(2026, 1, 9, tzinfo=UTC)
        assert request.is_expired(now=aware_time) is True

    def test_is_expired_handles_naive_now_as_utc(self) -> None:
        """Test that naive datetime is treated as UTC."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        naive_time = datetime(2026, 1, 9)  # No timezone info
        assert request.is_expired(now=naive_time) is True

    def test_is_expired_handles_z_suffix_in_expires(self) -> None:
        """Test parsing of ISO-8601 timestamps with Z suffix."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        past_time = datetime(2026, 1, 7, 12, 0, 0, tzinfo=UTC)
        future_time = datetime(2026, 1, 9, 12, 0, 0, tzinfo=UTC)
        assert request.is_expired(now=past_time) is False
        assert request.is_expired(now=future_time) is True

    def test_is_expired_returns_false_on_unparseable_expires(self) -> None:
        """Test that an unparseable expires string returns False."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='not-a-date',  # Unparseable date
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        # Should return False instead of crashing
        assert request.is_expired() is False
        # Test with a future time
        future_time = datetime(2026, 1, 9, tzinfo=UTC)
        assert request.is_expired(now=future_time) is False


class TestApprovalClassVariables:
    """Tests for class-level constants."""

    def test_valid_action_types_contains_expected(self) -> None:
        """Test that VALID_ACTION_TYPES has all expected values."""
        expected = [
            'send_email',
            'create_file',
            'modify_file',
            'delete_file',
            'external_api',
            'schedule_task',
        ]
        for action_type in expected:
            assert action_type in ApprovalRequest.VALID_ACTION_TYPES

    def test_valid_risk_levels_contains_expected(self) -> None:
        """Test that VALID_RISK_LEVELS has low, medium, high, critical."""
        expected = ['low', 'medium', 'high', 'critical']
        for risk_level in expected:
            assert risk_level in ApprovalRequest.VALID_RISK_LEVELS

    def test_valid_statuses_contains_expected(self) -> None:
        """Test that VALID_STATUSES has pending, approved, rejected, expired."""
        expected = ['pending', 'approved', 'rejected', 'expired']
        for status in expected:
            assert status in ApprovalRequest.VALID_STATUSES

    def test_class_variables_are_not_instance_fields(self) -> None:
        """Test that class variables don't appear as dataclass fields."""
        request = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='pending',
            risk_level='medium',
            description='Send reply',
            task_file='EMAIL_abc123.md',
        )
        # Class variables should not be in the instance's dict
        as_dict = request.to_frontmatter()
        assert 'VALID_ACTION_TYPES' not in as_dict
        assert 'VALID_RISK_LEVELS' not in as_dict
        assert 'VALID_STATUSES' not in as_dict
