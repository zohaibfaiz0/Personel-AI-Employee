"""Tests for markdown utilities module."""

from datetime import date

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import (
    generate_frontmatter,
    mask_email,
    parse_frontmatter,
    update_frontmatter,
    validate_required_fields,
)


class TestParseFrontmatter:
    """Tests for parse_frontmatter function."""

    def test_parse_valid_frontmatter(self) -> None:
        """Test parsing valid frontmatter returns dict and body."""
        content = """---
type: email
status: pending
---
# Title
Body content"""
        metadata, body = parse_frontmatter(content)
        assert metadata == {'type': 'email', 'status': 'pending'}
        assert body == '# Title\nBody content'

    def test_parse_multiple_fields(self) -> None:
        """Test parsing frontmatter with multiple fields."""
        content = """---
title: Test
created: 2026-01-07
priority: high
---
Body here"""
        metadata, body = parse_frontmatter(content)
        assert metadata == {'title': 'Test', 'created': date(2026, 1, 7), 'priority': 'high'}
        assert body == 'Body here'

    def test_parse_missing_opening_delimiter_raises(self) -> None:
        """Test that missing opening --- raises VaultError."""
        content = 'type: email\n---\nBody'
        with pytest.raises(VaultError, match='Missing frontmatter: no opening --- delimiter'):
            parse_frontmatter(content)

    def test_parse_missing_closing_delimiter_raises(self) -> None:
        """Test that missing closing --- raises VaultError."""
        content = '---\ntype: email\nBody content'
        with pytest.raises(VaultError, match='Missing frontmatter: no closing --- delimiter'):
            parse_frontmatter(content)

    def test_parse_empty_frontmatter(self) -> None:
        """Test that empty frontmatter returns empty dict."""
        content = '---\n---\nBody content'
        metadata, body = parse_frontmatter(content)
        assert metadata == {}
        assert body == 'Body content'

    def test_parse_malformed_yaml_raises(self) -> None:
        """Test that malformed YAML raises VaultError."""
        content = """---\ntype: email:\n  - item1\n  - item2\n---\nBody"""
        with pytest.raises(VaultError, match='Invalid YAML in frontmatter'):
            parse_frontmatter(content)

    def test_parse_preserves_body_exactly(self) -> None:
        """Test that body content is preserved exactly."""
        body = '  Indented line\n\nEmpty line above\n---\nThis is a horizontal rule in body\nLast line  '
        content = f"""---\ntype: test\n---\n{body}"""
        _metadata, parsed_body = parse_frontmatter(content)
        assert parsed_body == body

    def test_parse_handles_dashes_in_body(self) -> None:
        """Test that --- in body (horizontal rule) doesn't break parsing."""
        content = """---\ntype: test\n---\nFirst paragraph\n\n---\n\nHorizontal rule above"""
        metadata, body = parse_frontmatter(content)
        assert metadata == {'type': 'test'}
        assert body == 'First paragraph\n\n---\n\nHorizontal rule above'

    def test_parse_unicode_content(self) -> None:
        """Test that unicode content is preserved."""
        content = """---\nmessage: Héllo Wörld\n---\nCafé résumé naïve"""
        metadata, body = parse_frontmatter(content)
        assert metadata == {'message': 'Héllo Wörld'}
        assert body == 'Café résumé naïve'

    def test_parse_windows_line_endings(self) -> None:
        """Test handling of Windows \r\n line endings."""
        content = '---\ntype: test\r\n---\r\nBody content\r\nwith windows endings'
        metadata, body = parse_frontmatter(content)
        assert metadata == {'type': 'test'}
        assert body == 'Body content\r\nwith windows endings'

    def test_parse_whitespace_before_delimiter(self) -> None:
        """Test handling of whitespace before opening ---."""
        content = '\n\n  ---\ntype: test\n---\nBody'
        metadata, body = parse_frontmatter(content)
        assert metadata == {'type': 'test'}
        assert body == 'Body'

    def test_parse_nested_yaml_structures(self) -> None:
        """Test parsing nested YAML (lists, dicts)."""
        content = """---\ntags:\n  - urgent\n  - email\nconfig:\n  enabled: true\n---\nBody"""
        metadata, body = parse_frontmatter(content)
        expected = {'tags': ['urgent', 'email'], 'config': {'enabled': True}}
        assert metadata == expected
        assert body == 'Body'

    def test_parse_yaml_with_none_values(self) -> None:
        """Test parsing YAML with null/None values."""
        content = """---\nvalue1: null\nvalue2: ~\nvalue3:\n---\nBody"""
        metadata, body = parse_frontmatter(content)
        expected = {'value1': None, 'value2': None, 'value3': None}
        assert metadata == expected
        assert body == 'Body'


class TestGenerateFrontmatter:
    """Tests for generate_frontmatter function."""

    def test_generate_simple_frontmatter(self) -> None:
        """Test generating frontmatter with simple metadata."""
        result = generate_frontmatter({'type': 'email'}, '# Title\nBody')
        assert result.startswith('---\ntype: email\n---\n')
        assert result.endswith('# Title\nBody')

    def test_generate_multiple_fields(self) -> None:
        """Test generating frontmatter with multiple fields."""
        metadata = {'type': 'email', 'status': 'pending', 'priority': 'high'}
        result = generate_frontmatter(metadata, 'Body content')
        assert 'type: email' in result
        assert 'status: pending' in result
        assert 'priority: high' in result
        assert result.endswith('Body content')

    def test_generate_empty_metadata(self) -> None:
        """Test generating with empty metadata dict."""
        result = generate_frontmatter({}, 'Body content')
        assert result == '---\n---\nBody content'

    def test_generate_empty_body(self) -> None:
        """Test generating with empty body string."""
        result = generate_frontmatter({'type': 'test'}, '')
        assert result == '---\ntype: test\n---\n'

    def test_generate_unicode_content(self) -> None:
        """Test generating with unicode in metadata and body."""
        metadata = {'message': 'Héllo Wörld'}
        result = generate_frontmatter(metadata, 'Café résumé naïve')
        # Parse back to verify it works
        parsed_meta, parsed_body = parse_frontmatter(result)
        assert parsed_meta == metadata
        assert parsed_body == 'Café résumé naïve'

    def test_generate_preserves_body_exactly(self) -> None:
        """Test that body content is not modified."""
        body = '  Indented\n\nEmpty line\n---\nHorizontal rule in body'
        result = generate_frontmatter({'type': 'test'}, body)
        _, parsed_body = parse_frontmatter(result)
        assert parsed_body == body

    def test_generate_nested_structures(self) -> None:
        """Test generating with nested YAML structures."""
        metadata = {'tags': ['urgent', 'email'], 'config': {'enabled': True}}
        result = generate_frontmatter(metadata, 'Body')
        # Parse back to verify
        parsed_meta, parsed_body = parse_frontmatter(result)
        assert parsed_meta == metadata
        assert parsed_body == 'Body'

    def test_generate_none_values(self) -> None:
        """Test generating with None values in metadata."""
        metadata = {'value1': None, 'value2': None}
        result = generate_frontmatter(metadata, 'Body')
        parsed_meta, _ = parse_frontmatter(result)
        assert parsed_meta == metadata

    def test_roundtrip_parse_generate(self) -> None:
        """Test that parse(generate(data)) returns original data."""
        original_meta = {'type': 'email', 'status': 'pending', 'priority': 'high'}
        original_body = '# Title\nBody content\n\nMore content'

        generated = generate_frontmatter(original_meta, original_body)
        parsed_meta, parsed_body = parse_frontmatter(generated)

        assert parsed_meta == original_meta
        assert parsed_body == original_body


class TestUpdateFrontmatter:
    """Tests for update_frontmatter function."""

    def test_update_existing_field(self) -> None:
        """Test updating an existing frontmatter field."""
        content = """---\ntype: email\nstatus: pending\n---\nBody"""
        updated = update_frontmatter(content, {'status': 'done'})
        metadata, body = parse_frontmatter(updated)
        assert metadata == {'type': 'email', 'status': 'done'}
        assert body == 'Body'

    def test_update_add_new_field(self) -> None:
        """Test adding a new field to frontmatter."""
        content = '---\ntype: email\n---\nBody'
        updated = update_frontmatter(content, {'status': 'pending', 'priority': 'high'})
        metadata, body = parse_frontmatter(updated)
        assert metadata == {'type': 'email', 'status': 'pending', 'priority': 'high'}
        assert body == 'Body'

    def test_update_multiple_fields(self) -> None:
        """Test updating multiple fields at once."""
        content = """---\ntype: email\nstatus: pending\n---\nBody"""
        updates = {'status': 'done', 'completed': '2026-01-07', 'result': 'sent'}
        updated = update_frontmatter(content, updates)
        metadata, body = parse_frontmatter(updated)
        expected = {'type': 'email', 'status': 'done', 'completed': '2026-01-07', 'result': 'sent'}
        assert metadata == expected
        assert body == 'Body'

    def test_update_preserves_body(self) -> None:
        """Test that body content is preserved after update."""
        body = '  Indented content\n\n---\nHorizontal rule in body\nLast line'
        content = f"""---\ntype: test\n---\n{body}"""
        updated = update_frontmatter(content, {'status': 'updated'})
        _, parsed_body = parse_frontmatter(updated)
        assert parsed_body == body

    def test_update_preserves_unmodified_fields(self) -> None:
        """Test that fields not in updates are preserved."""
        content = """---\ntype: email\npriority: high\nsource: gmail\n---\nBody"""
        updated = update_frontmatter(content, {'status': 'pending'})
        metadata, _ = parse_frontmatter(updated)
        expected = {'type': 'email', 'priority': 'high', 'source': 'gmail', 'status': 'pending'}
        assert metadata == expected

    def test_update_invalid_frontmatter_raises(self) -> None:
        """Test that invalid frontmatter raises VaultError."""
        content = 'No frontmatter here\nBody content'
        with pytest.raises(VaultError):
            update_frontmatter(content, {'status': 'done'})


class TestValidateRequiredFields:
    """Tests for validate_required_fields function."""

    def test_validate_all_present(self) -> None:
        """Test that empty list returned when all fields present."""
        metadata = {'type': 'email', 'status': 'pending', 'priority': 'high'}
        missing = validate_required_fields(metadata, ['type', 'status'])
        assert missing == []

    def test_validate_one_missing(self) -> None:
        """Test that missing field name is returned."""
        metadata = {'type': 'email', 'status': 'pending'}
        missing = validate_required_fields(metadata, ['type', 'status', 'priority'])
        assert missing == ['priority']

    def test_validate_multiple_missing(self) -> None:
        """Test that multiple missing field names are returned."""
        metadata = {'type': 'email'}
        missing = validate_required_fields(metadata, ['type', 'status', 'priority', 'source'])
        assert set(missing) == {'status', 'priority', 'source'}

    def test_validate_empty_metadata(self) -> None:
        """Test validation with empty metadata."""
        metadata = {}
        missing = validate_required_fields(metadata, ['type', 'status'])
        assert set(missing) == {'type', 'status'}

    def test_validate_empty_required_list(self) -> None:
        """Test validation with no required fields."""
        metadata = {'type': 'email', 'status': 'pending'}
        missing = validate_required_fields(metadata, [])
        assert missing == []

    def test_validate_none_value_counts_as_present(self) -> None:
        """Test that None values count as present (key exists)."""
        metadata = {'type': 'email', 'status': None, 'priority': 'high'}
        missing = validate_required_fields(metadata, ['type', 'status', 'priority'])
        assert missing == []


class TestMaskEmail:
    """Tests for mask_email function."""

    def test_mask_standard_email(self) -> None:
        """Test masking a standard email address."""
        result = mask_email('client@example.com')
        assert result == 'c***@example.com'

    def test_mask_long_username(self) -> None:
        """Test masking email with long username."""
        result = mask_email('verylongusername@example.com')
        assert result == 'v***@example.com'

    def test_mask_two_char_username(self) -> None:
        """Test masking email with 2-character username."""
        result = mask_email('ab@example.com')
        assert result == 'a***@example.com'

    def test_mask_one_char_username(self) -> None:
        """Test masking email with 1-character username."""
        result = mask_email('a@example.com')
        assert result == '***@example.com'

    def test_mask_no_at_sign(self) -> None:
        """Test masking string without @ symbol."""
        result = mask_email('invalid-email')
        assert result == '***'

    def test_mask_empty_string(self) -> None:
        """Test masking empty string."""
        result = mask_email('')
        assert result == '***'

    def test_mask_empty_username(self) -> None:
        """Test masking @domain.com (empty username)."""
        result = mask_email('@example.com')
        assert result == '***@example.com'

    def test_mask_subdomain(self) -> None:
        """Test masking email with subdomain."""
        result = mask_email('user@mail.example.com')
        assert result == 'u***@mail.example.com'
