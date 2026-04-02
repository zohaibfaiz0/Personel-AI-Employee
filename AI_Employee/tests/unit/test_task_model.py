"""Tests for Task data model."""

import pytest

from ai_employee.models.task import Task


class TestTaskCreation:
    """Tests for Task instantiation."""

    def test_task_creation_with_required_fields_only(self) -> None:
        """Test creating a task with only the 5 required fields."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        assert task.type == 'email'
        assert task.created == '2026-01-07T10:30:00Z'
        assert task.status == 'pending'
        assert task.priority == 'high'
        assert task.source == 'gmail_watcher'

    def test_task_creation_with_all_fields(self) -> None:
        """Test creating a task with all fields specified."""
        task = Task(
            type='file',
            created='2026-01-07T14:22:00Z',
            status='needs_action',
            priority='medium',
            source='filesystem_watcher',
            task_id='FILE_001',
            subject='New File: report.pdf',
            assigned_to='orchestrator',
            due_date='2026-01-08T10:00:00Z',
            completed_date='2026-01-08T11:00:00Z',
            tags=['urgent', 'client'],
        )
        assert task.type == 'file'
        assert task.created == '2026-01-07T14:22:00Z'
        assert task.status == 'needs_action'
        assert task.priority == 'medium'
        assert task.source == 'filesystem_watcher'
        assert task.task_id == 'FILE_001'
        assert task.subject == 'New File: report.pdf'
        assert task.assigned_to == 'orchestrator'
        assert task.due_date == '2026-01-08T10:00:00Z'
        assert task.completed_date == '2026-01-08T11:00:00Z'
        assert task.tags == ['urgent', 'client']

    def test_default_values_are_none(self) -> None:
        """Test that optional fields default to None."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        assert task.task_id is None
        assert task.subject is None
        assert task.assigned_to is None
        assert task.due_date is None
        assert task.completed_date is None
        assert task.tags is None

    def test_tags_accepts_list(self) -> None:
        """Test that tags field accepts a list of strings."""
        tags_list = ['urgent', 'client', 'important']
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            tags=tags_list,
        )
        assert task.tags == tags_list


class TestTaskFromFrontmatter:
    """Tests for from_frontmatter class method."""

    def test_from_frontmatter_valid_dict(self) -> None:
        """Test creating a Task from a valid frontmatter dict."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
        }
        task = Task.from_frontmatter(data)
        assert task.type == 'email'
        assert task.created == '2026-01-07T10:30:00Z'
        assert task.status == 'pending'
        assert task.priority == 'high'
        assert task.source == 'gmail_watcher'

    def test_from_frontmatter_missing_required_field_raises(self) -> None:
        """Test that missing required fields raise ValueError."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            # 'source' is missing
        }
        with pytest.raises(ValueError, match='Missing required fields'):
            Task.from_frontmatter(data)

    def test_from_frontmatter_missing_multiple_required_raises(self) -> None:
        """Test that multiple missing required fields are reported."""
        data = {
            'type': 'email',
            # 'created' is missing
            'status': 'pending',
            # 'priority' is missing
            # 'source' is missing
        }
        with pytest.raises(
            ValueError, match=r"Missing required fields: \['created', 'priority', 'source'\]"
        ):
            Task.from_frontmatter(data)

    def test_from_frontmatter_ignores_unknown_fields(self) -> None:
        """Test that unknown keys (e.g., 'from', 'message_id') are silently ignored."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
            'from': 'client@example.com',  # unknown field
            'message_id': 'abc123',  # unknown field
            'original_name': 'report.pdf',  # unknown field
        }
        task = Task.from_frontmatter(data)
        assert task.type == 'email'
        assert task.created == '2026-01-07T10:30:00Z'
        assert task.status == 'pending'
        assert task.priority == 'high'
        assert task.source == 'gmail_watcher'
        # These should remain None since they weren't in the dataclass
        assert task.task_id is None
        assert task.subject is None

    def test_from_frontmatter_with_optional_fields(self) -> None:
        """Test that optional fields are extracted when present."""
        data = {
            'type': 'file',
            'created': '2026-01-07T14:22:00Z',
            'status': 'needs_action',
            'priority': 'medium',
            'source': 'filesystem_watcher',
            'task_id': 'FILE_001',
            'subject': 'New File: report.pdf',
            'assigned_to': 'orchestrator',
            'due_date': '2026-01-08T10:00:00Z',
            'completed_date': '2026-01-08T11:00:00Z',
            'tags': ['urgent', 'client'],
        }
        task = Task.from_frontmatter(data)
        assert task.task_id == 'FILE_001'
        assert task.subject == 'New File: report.pdf'
        assert task.assigned_to == 'orchestrator'
        assert task.due_date == '2026-01-08T10:00:00Z'
        assert task.completed_date == '2026-01-08T11:00:00Z'
        assert task.tags == ['urgent', 'client']

    def test_from_frontmatter_missing_optional_uses_defaults(self) -> None:
        """Test that missing optional fields default to None."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
            # No optional fields
        }
        task = Task.from_frontmatter(data)
        assert task.task_id is None
        assert task.subject is None
        assert task.assigned_to is None
        assert task.due_date is None
        assert task.completed_date is None
        assert task.tags is None

    def test_from_frontmatter_with_tags_list(self) -> None:
        """Test that tags are correctly extracted as a list."""
        data = {
            'type': 'email',
            'created': '2026-01-07T10:30:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'gmail_watcher',
            'tags': ['urgent', 'important'],
        }
        task = Task.from_frontmatter(data)
        assert task.tags == ['urgent', 'important']


class TestTaskToFrontmatter:
    """Tests for to_frontmatter method."""

    def test_to_frontmatter_includes_all_required_fields(self) -> None:
        """Test that all 5 required fields are always present."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        data = task.to_frontmatter()
        assert 'type' in data
        assert 'created' in data
        assert 'status' in data
        assert 'priority' in data
        assert 'source' in data
        assert data['type'] == 'email'
        assert data['created'] == '2026-01-07T10:30:00Z'
        assert data['status'] == 'pending'
        assert data['priority'] == 'high'
        assert data['source'] == 'gmail_watcher'

    def test_to_frontmatter_includes_set_optional_fields(self) -> None:
        """Test that non-None optional fields are included."""
        task = Task(
            type='file',
            created='2026-01-07T14:22:00Z',
            status='needs_action',
            priority='medium',
            source='filesystem_watcher',
            task_id='FILE_001',
            subject='New File: report.pdf',
            tags=['urgent', 'client'],
        )
        data = task.to_frontmatter()
        assert 'task_id' in data
        assert 'subject' in data
        assert 'tags' in data
        assert data['task_id'] == 'FILE_001'
        assert data['subject'] == 'New File: report.pdf'
        assert data['tags'] == ['urgent', 'client']

    def test_to_frontmatter_excludes_none_optional_fields(self) -> None:
        """Test that optional fields with None are excluded."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
            task_id=None,
            subject=None,
            assigned_to=None,
            due_date=None,
            completed_date=None,
            tags=None,
        )
        data = task.to_frontmatter()
        assert 'task_id' not in data
        assert 'subject' not in data
        assert 'assigned_to' not in data
        assert 'due_date' not in data
        assert 'completed_date' not in data
        assert 'tags' not in data

    def test_to_frontmatter_roundtrip_consistency(self) -> None:
        """Test that from_frontmatter(task.to_frontmatter()) matches original."""
        original = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        data = original.to_frontmatter()
        restored = Task.from_frontmatter(data)
        assert restored.type == original.type
        assert restored.created == original.created
        assert restored.status == original.status
        assert restored.priority == original.priority
        assert restored.source == original.source
        assert restored.task_id == original.task_id
        assert restored.subject == original.subject
        assert restored.assigned_to == original.assigned_to
        assert restored.due_date == original.due_date
        assert restored.completed_date == original.completed_date
        assert restored.tags == original.tags

    def test_to_frontmatter_roundtrip_with_all_fields(self) -> None:
        """Test roundtrip with all fields populated."""
        original = Task(
            type='file',
            created='2026-01-07T14:22:00Z',
            status='needs_action',
            priority='medium',
            source='filesystem_watcher',
            task_id='FILE_001',
            subject='New File: report.pdf',
            assigned_to='orchestrator',
            due_date='2026-01-08T10:00:00Z',
            completed_date='2026-01-08T11:00:00Z',
            tags=['urgent', 'client'],
        )
        data = original.to_frontmatter()
        restored = Task.from_frontmatter(data)
        assert restored.type == original.type
        assert restored.created == original.created
        assert restored.status == original.status
        assert restored.priority == original.priority
        assert restored.source == original.source
        assert restored.task_id == original.task_id
        assert restored.subject == original.subject
        assert restored.assigned_to == original.assigned_to
        assert restored.due_date == original.due_date
        assert restored.completed_date == original.completed_date
        assert restored.tags == original.tags

    def test_to_frontmatter_does_not_include_class_variables(self) -> None:
        """Test that VALID_TYPES, etc. are NOT in the output dict."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        data = task.to_frontmatter()
        assert 'VALID_TYPES' not in data
        assert 'VALID_STATUSES' not in data
        assert 'VALID_PRIORITIES' not in data
        assert 'PRIORITY_SORT_ORDER' not in data


class TestTaskValidate:
    """Tests for validate method."""

    def test_validate_valid_returns_empty_list(self) -> None:
        """Test that a fully valid task returns no errors."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        errors = task.validate()
        assert errors == []

    def test_validate_invalid_type_returns_error(self) -> None:
        """Test that an invalid type produces an error message."""
        task = Task(
            type='invalid_type',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        errors = task.validate()
        assert len(errors) == 1
        assert 'type' in errors[0]
        assert 'invalid_type' in errors[0]

    def test_validate_invalid_status_returns_error(self) -> None:
        """Test that an invalid status produces an error message."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='bogus',
            priority='high',
            source='gmail_watcher',
        )
        errors = task.validate()
        assert len(errors) == 1
        assert 'status' in errors[0]
        assert 'bogus' in errors[0]

    def test_validate_invalid_priority_returns_error(self) -> None:
        """Test that an invalid priority produces an error message."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='extreme',
            source='gmail_watcher',
        )
        errors = task.validate()
        assert len(errors) == 1
        assert 'priority' in errors[0]
        assert 'extreme' in errors[0]

    def test_validate_empty_created_returns_error(self) -> None:
        """Test that empty created string produces an error."""
        task = Task(
            type='email',
            created='',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        errors = task.validate()
        assert len(errors) == 1
        assert 'Created field cannot be empty' in errors[0]

    def test_validate_empty_source_returns_error(self) -> None:
        """Test that empty source string produces an error."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='',
        )
        errors = task.validate()
        assert len(errors) == 1
        assert 'Source field cannot be empty' in errors[0]

    def test_validate_multiple_errors_all_reported(self) -> None:
        """Test that multiple invalid fields produce multiple errors."""
        task = Task(
            type='invalid_type',
            created='',
            status='bogus',
            priority='extreme',
            source='',
        )
        errors = task.validate()
        assert len(errors) == 5  # all 5 validation checks fail
        error_strings = ' '.join(errors)
        assert 'type' in error_strings
        assert 'status' in error_strings
        assert 'priority' in error_strings
        assert 'Created field cannot be empty' in error_strings
        assert 'Source field cannot be empty' in error_strings


class TestTaskClassVariables:
    """Tests for class-level constants."""

    def test_valid_types_contains_expected(self) -> None:
        """Test that VALID_TYPES has email, file, system_alert, manual."""
        expected = ['email', 'file', 'system_alert', 'manual']
        for expected_type in expected:
            assert expected_type in Task.VALID_TYPES
        assert len(Task.VALID_TYPES) == 4

    def test_valid_statuses_contains_expected(self) -> None:
        """Test that VALID_STATUSES has all 8 states."""
        expected = [
            'pending',
            'needs_action',
            'planned',
            'pending_approval',
            'approved',
            'in_progress',
            'done',
            'rejected',
        ]
        for expected_status in expected:
            assert expected_status in Task.VALID_STATUSES
        assert len(Task.VALID_STATUSES) == 8

    def test_valid_priorities_contains_expected(self) -> None:
        """Test that VALID_PRIORITIES has critical, high, medium, low."""
        expected = ['critical', 'high', 'medium', 'low']
        for expected_priority in expected:
            assert expected_priority in Task.VALID_PRIORITIES
        assert len(Task.VALID_PRIORITIES) == 4

    def test_priority_sort_order_critical_is_zero(self) -> None:
        """Test that critical maps to 0 (highest priority)."""
        assert Task.PRIORITY_SORT_ORDER['critical'] == 0

    def test_priority_sort_order_low_is_three(self) -> None:
        """Test that low maps to 3 (lowest priority)."""
        assert Task.PRIORITY_SORT_ORDER['low'] == 3

    def test_priority_sort_order_covers_all_priorities(self) -> None:
        """Test that every priority in VALID_PRIORITIES has a sort order."""
        for priority in Task.VALID_PRIORITIES:
            assert priority in Task.PRIORITY_SORT_ORDER
            assert isinstance(Task.PRIORITY_SORT_ORDER[priority], int)

    def test_class_variables_are_not_instance_fields(self) -> None:
        """Test that class variables don't appear as dataclass fields."""
        task = Task(
            type='email',
            created='2026-01-07T10:30:00Z',
            status='pending',
            priority='high',
            source='gmail_watcher',
        )
        # Class variables should not be instance attributes in the frontmatter
        data = task.to_frontmatter()
        assert 'VALID_TYPES' not in data
        assert 'VALID_STATUSES' not in data
        assert 'VALID_PRIORITIES' not in data
        assert 'PRIORITY_SORT_ORDER' not in data
