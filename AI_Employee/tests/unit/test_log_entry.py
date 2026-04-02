"""Tests for LogEntry data model."""

import json

import pytest

from ai_employee.models.log_entry import LogEntry


class TestLogEntryCreation:
    """Tests for LogEntry instantiation."""

    def test_create_with_required_fields(self) -> None:
        """Test creating entry with only required fields."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        assert entry.timestamp == '2026-01-07T10:30:00Z'
        assert entry.component == 'gmail_watcher'
        assert entry.action == 'poll_gmail'
        assert entry.result == 'success'

    def test_create_with_all_fields(self) -> None:
        """Test creating entry with all fields specified."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data={'query': 'is:unread'},
            output_data={'emails_found': 3},
            error='Some error',
            duration_ms=1245,
            dry_run=True,
        )
        assert entry.timestamp == '2026-01-07T10:30:00Z'
        assert entry.component == 'gmail_watcher'
        assert entry.action == 'poll_gmail'
        assert entry.result == 'success'
        assert entry.input_data == {'query': 'is:unread'}
        assert entry.output_data == {'emails_found': 3}
        assert entry.error == 'Some error'
        assert entry.duration_ms == 1245
        assert entry.dry_run is True

    def test_default_values(self) -> None:
        """Test that optional fields have correct defaults."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        assert entry.input_data is None
        assert entry.output_data is None
        assert entry.error is None
        assert entry.duration_ms is None
        assert entry.dry_run is False

    def test_input_data_accepts_dict(self) -> None:
        """Test that input_data accepts a dictionary."""
        input_dict = {'param1': 'value1', 'param2': 123}
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='test_action',
            result='success',
            input_data=input_dict,
        )
        assert entry.input_data == input_dict

    def test_output_data_accepts_dict(self) -> None:
        """Test that output_data accepts a dictionary."""
        output_dict = {'result1': 'value1', 'result2': 456}
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='test_action',
            result='success',
            output_data=output_dict,
        )
        assert entry.output_data == output_dict


class TestLogEntryToJsonLine:
    """Tests for to_json_line method."""

    def test_to_json_line_valid_json(self) -> None:
        """Test that output is valid JSON."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert parsed['timestamp'] == '2026-01-07T10:30:00Z'
        assert parsed['component'] == 'gmail_watcher'
        assert parsed['action'] == 'poll_gmail'
        assert parsed['result'] == 'success'

    def test_to_json_line_no_trailing_newline(self) -> None:
        """Test that output has no trailing newline."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        json_line = entry.to_json_line()
        assert not json_line.endswith('\n')

    def test_to_json_line_compact_format(self) -> None:
        """Test that output is compact (no extra whitespace)."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        json_line = entry.to_json_line()
        # Should not contain spaces after commas or colons
        assert ': ' not in json_line
        assert ', ' not in json_line

    def test_to_json_line_includes_all_fields(self) -> None:
        """Test that all fields are included in output."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data={'query': 'is:unread'},
            output_data={'emails_found': 5},
            error='Some error',
            duration_ms=1234,
            dry_run=True,
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert 'timestamp' in parsed
        assert 'component' in parsed
        assert 'action' in parsed
        assert 'result' in parsed
        assert 'input' in parsed
        assert 'output' in parsed
        assert 'error' in parsed
        assert 'duration_ms' in parsed
        assert 'dry_run' in parsed

    def test_to_json_line_renames_input_data_to_input(self) -> None:
        """Test that input_data becomes 'input' in JSON."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data={'query': 'is:unread'},
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert 'input' in parsed
        assert 'input_data' not in parsed
        assert parsed['input']['query'] == 'is:unread'

    def test_to_json_line_renames_output_data_to_output(self) -> None:
        """Test that output_data becomes 'output' in JSON."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            output_data={'emails_found': 5},
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert 'output' in parsed
        assert 'output_data' not in parsed
        assert parsed['output']['emails_found'] == 5

    def test_to_json_line_handles_none_values(self) -> None:
        """Test that None values become null in JSON."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data=None,
            output_data=None,
            error=None,
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert parsed['input'] is None
        assert parsed['output'] is None
        assert parsed['error'] is None

    def test_to_json_line_handles_nested_dicts(self) -> None:
        """Test serialization of nested dictionaries."""
        nested_data = {'level1': {'level2': {'level3': 'value'}}}
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data=nested_data,
        )
        json_line = entry.to_json_line()
        parsed = json.loads(json_line)
        assert parsed['input']['level1']['level2']['level3'] == 'value'


class TestLogEntryFromJsonLine:
    """Tests for from_json_line class method."""

    def test_from_json_line_valid(self) -> None:
        """Test parsing a valid JSON line."""
        json_line = (
            '{"timestamp":"2026-01-07T10:30:00Z",'
            '"component":"gmail_watcher",'
            '"action":"poll_gmail",'
            '"result":"success"}'
        )
        entry = LogEntry.from_json_line(json_line)
        assert entry.timestamp == '2026-01-07T10:30:00Z'
        assert entry.component == 'gmail_watcher'
        assert entry.action == 'poll_gmail'
        assert entry.result == 'success'

    def test_from_json_line_roundtrip(self) -> None:
        """Test that from_json_line(to_json_line()) returns equivalent entry."""
        original = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data={'query': 'is:unread'},
            output_data={'emails_found': 3},
            error='Some error',
            duration_ms=1245,
            dry_run=True,
        )
        json_line = original.to_json_line()
        restored = LogEntry.from_json_line(json_line)

        assert restored.timestamp == original.timestamp
        assert restored.component == original.component
        assert restored.action == original.action
        assert restored.result == original.result
        assert restored.input_data == original.input_data
        assert restored.output_data == original.output_data
        assert restored.error == original.error
        assert restored.duration_ms == original.duration_ms
        assert restored.dry_run == original.dry_run

    def test_from_json_line_maps_input_to_input_data(self) -> None:
        """Test that 'input' in JSON becomes input_data."""
        json_line = (
            '{"timestamp":"2026-01-07T10:30:00Z",'
            '"component":"gmail_watcher",'
            '"action":"poll_gmail",'
            '"result":"success",'
            '"input":{"query":"is:unread"}}'
        )
        entry = LogEntry.from_json_line(json_line)
        assert entry.input_data == {'query': 'is:unread'}

    def test_from_json_line_maps_output_to_output_data(self) -> None:
        """Test that 'output' in JSON becomes output_data."""
        json_line = (
            '{"timestamp":"2026-01-07T10:30:00Z",'
            '"component":"gmail_watcher",'
            '"action":"poll_gmail",'
            '"result":"success",'
            '"output":{"emails_found":5}}'
        )
        entry = LogEntry.from_json_line(json_line)
        assert entry.output_data == {'emails_found': 5}

    def test_from_json_line_handles_missing_optional_fields(self) -> None:
        """Test parsing JSON with missing optional fields."""
        json_line = (
            '{"timestamp":"2026-01-07T10:30:00Z",'
            '"component":"gmail_watcher",'
            '"action":"poll_gmail",'
            '"result":"success"}'
        )
        entry = LogEntry.from_json_line(json_line)
        assert entry.input_data is None
        assert entry.output_data is None
        assert entry.error is None
        assert entry.duration_ms is None

    def test_from_json_line_invalid_json_raises(self) -> None:
        """Test that invalid JSON raises ValueError."""
        with pytest.raises(ValueError, match='Invalid JSON'):
            LogEntry.from_json_line('{invalid json}')

    def test_from_json_line_missing_required_raises(self) -> None:
        """Test that missing required fields raises ValueError."""
        # Missing timestamp
        json_line = '{"component":"gmail_watcher","action":"poll_gmail","result":"success"}'
        with pytest.raises(ValueError, match='Missing required fields'):
            LogEntry.from_json_line(json_line)

        # Missing component
        json_line = '{"timestamp":"2026-01-07T10:30:00Z","action":"poll_gmail","result":"success"}'
        with pytest.raises(ValueError, match='Missing required fields'):
            LogEntry.from_json_line(json_line)

    def test_from_json_line_handles_null_values(self) -> None:
        """Test parsing JSON with null values."""
        json_line = (
            '{"timestamp":"2026-01-07T10:30:00Z",'
            '"component":"gmail_watcher",'
            '"action":"poll_gmail",'
            '"result":"success",'
            '"input":null,'
            '"output":null,'
            '"error":null}'
        )
        entry = LogEntry.from_json_line(json_line)
        assert entry.input_data is None
        assert entry.output_data is None
        assert entry.error is None


class TestLogEntryMaskSensitive:
    """Tests for mask_sensitive method."""

    def test_mask_sensitive_returns_new_instance(self) -> None:
        """Test that mask_sensitive returns a new LogEntry."""
        original = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        masked = original.mask_sensitive()
        assert masked is not original

    def test_mask_sensitive_does_not_modify_original(self) -> None:
        """Test that original entry is not modified."""
        original = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
            input_data={'email': 'test@example.com'},
        )
        original_input = original.input_data.copy() if original.input_data else None

        original.mask_sensitive()  # Call but don't assign result

        # Original should be unchanged
        assert original.input_data == original_input

    def test_mask_sensitive_masks_email_in_input_data(self) -> None:
        """Test that emails in input_data are masked."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='receive_email',
            result='success',
            input_data={'from': 'client@example.com', 'subject': 'Test'},
        )
        masked = entry.mask_sensitive()
        assert masked.input_data is not None
        assert 'c***@example.com' in str(masked.input_data['from'])
        assert masked.input_data['subject'] == 'Test'

    def test_mask_sensitive_masks_email_in_output_data(self) -> None:
        """Test that emails in output_data are masked."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='send_email',
            result='success',
            output_data={'to': 'recipient@example.com', 'status': 'sent'},
        )
        masked = entry.mask_sensitive()
        assert masked.output_data is not None
        assert 'r***@example.com' in str(masked.output_data['to'])
        assert masked.output_data['status'] == 'sent'

    def test_mask_sensitive_masks_email_in_error(self) -> None:
        """Test that emails in error field are masked."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='send_email',
            result='failure',
            error='Failed to send to user@example.com',
        )
        masked = entry.mask_sensitive()
        assert masked.error is not None
        assert 'u***@example.com' in masked.error

    def test_mask_sensitive_handles_nested_dicts(self) -> None:
        """Test masking in nested dictionaries."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='process_email',
            result='success',
            input_data={
                'email': 'test@example.com',
                'nested': {
                    'deep_email': 'deep@example.com',
                    'other': 'value',
                },
            },
        )
        masked = entry.mask_sensitive()
        assert masked.input_data is not None
        assert 't***@example.com' in str(masked.input_data['email'])
        assert 'd***@example.com' in str(masked.input_data['nested']['deep_email'])
        assert masked.input_data['nested']['other'] == 'value'

    def test_mask_sensitive_handles_lists(self) -> None:
        """Test masking in lists."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='send_emails',
            result='success',
            input_data={
                'recipients': ['first@example.com', 'second@example.com', 123],
                'other': 'data',
            },
        )
        masked = entry.mask_sensitive()
        assert masked.input_data is not None
        assert 'f***@example.com' in str(masked.input_data['recipients'][0])
        assert 's***@example.com' in str(masked.input_data['recipients'][1])
        assert masked.input_data['recipients'][2] == 123
        assert masked.input_data['other'] == 'data'

    def test_mask_sensitive_preserves_non_string_values(self) -> None:
        """Test that numbers, booleans, etc. are preserved."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='process',
            result='success',
            input_data={
                'count': 42,
                'active': True,
                'value': None,
                'name': 'John Doe',
            },
        )
        masked = entry.mask_sensitive()
        assert masked.input_data is not None
        assert masked.input_data['count'] == 42
        assert masked.input_data['active'] is True
        assert masked.input_data['value'] is None

    def test_mask_sensitive_handles_none_values(self) -> None:
        """Test that None values don't cause errors."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='test',
            result='success',
            input_data=None,
            output_data=None,
            error=None,
        )
        masked = entry.mask_sensitive()
        assert masked.input_data is None
        assert masked.output_data is None
        assert masked.error is None


class TestLogEntryValidate:
    """Tests for validate method."""

    def test_validate_valid_entry(self) -> None:
        """Test that valid entry returns empty list."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        errors = entry.validate()
        assert errors == []

    def test_validate_invalid_component(self) -> None:
        """Test that invalid component is caught."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='invalid_component',
            action='poll_gmail',
            result='success',
        )
        errors = entry.validate()
        assert len(errors) == 1
        assert 'invalid_component' in errors[0]

    def test_validate_invalid_result(self) -> None:
        """Test that invalid result is caught."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='poll_gmail',
            result='invalid_result',
        )
        errors = entry.validate()
        assert len(errors) == 1
        assert 'invalid_result' in errors[0]

    def test_validate_empty_timestamp(self) -> None:
        """Test that empty timestamp is caught."""
        entry = LogEntry(
            timestamp='',
            component='gmail_watcher',
            action='poll_gmail',
            result='success',
        )
        errors = entry.validate()
        assert len(errors) == 1
        assert 'timestamp' in errors[0].lower()

    def test_validate_empty_action(self) -> None:
        """Test that empty action is caught."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='',
            result='success',
        )
        errors = entry.validate()
        assert len(errors) == 1
        assert 'action' in errors[0].lower()

    def test_validate_multiple_errors(self) -> None:
        """Test that multiple errors are all reported."""
        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',  # Valid timestamp
            component='invalid_component',
            action='poll_gmail',
            result='invalid_result',
        )
        errors = entry.validate()
        assert len(errors) == 2
        error_strings = ' '.join(errors)
        assert 'invalid_component' in error_strings
        assert 'invalid_result' in error_strings


class TestLogEntryClassVariables:
    """Tests for class-level constants."""

    def test_valid_components_contains_expected(self) -> None:
        """Test that VALID_COMPONENTS has all expected values."""
        expected_components = [
            'gmail_watcher',
            'filesystem_watcher',
            'orchestrator',
            'claude_interface',
            'action_executor',
            'watchdog',
            'system',
        ]
        for component in expected_components:
            assert component in LogEntry.VALID_COMPONENTS

    def test_valid_results_contains_expected(self) -> None:
        """Test that VALID_RESULTS has all expected values."""
        expected_results = [
            'success',
            'failure',
            'skipped',
            'retry',
            'pending_approval',
        ]
        for result in expected_results:
            assert result in LogEntry.VALID_RESULTS

    def test_class_variables_are_lists(self) -> None:
        """Test that class variables are lists (not accidentally instance vars)."""
        assert isinstance(LogEntry.VALID_COMPONENTS, list)
        assert isinstance(LogEntry.VALID_RESULTS, list)

        # Test that they are the same across instances
        entry1 = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='test1',
            result='success',
        )
        entry2 = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='gmail_watcher',
            action='test2',
            result='success',
        )
        assert entry1.VALID_COMPONENTS is entry2.VALID_COMPONENTS
        assert entry1.VALID_RESULTS is entry2.VALID_RESULTS
