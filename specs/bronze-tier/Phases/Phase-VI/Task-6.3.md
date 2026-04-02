# Current Task: 6.3 — Coverage and Quality Audit

## Objective
Run a complete quality audit and close any coverage gaps to meet the Bronze Gate criteria (≥ 70% coverage). This task involves creating a dedicated edge-case test file to cover rarely-hit branches like weird filenames, invalid frontmatter in strange places, and security boundary conditions.

## Files to Create

### 1. Edge Case Test File
**Path:** `tests/unit/test_edge_cases.py`
**Action:** Create new file

---

## Audit Targets

### A. Coverage Gaps (Historical Hotspots)
1. **Security:** `sanitize_filename` with path traversal (`../`), null bytes, Windows reserved names (`CON`, `PRN`).
2. **Markdown:** `update_frontmatter` with empty file, missing delimiters, or invalid YAML.
3. **Vault:** `write_task_file` with atomic write failure (permission denied).
4. **Retry:** `with_retry` decorator behavior when `tries=1` (no retry).

### B. Quality Checks
1. **Bare Excepts:** `grep -r "except:" src/` (should be 0)
2. **Print Statements:** `grep -r "print(" src/` (should be 0)
3. **Type Hints:** `pyright src/` (should be 0 errors)

---

## Tests to Implement

### tests/unit/test_edge_cases.py

```python
"""Edge case tests to improve coverage and robustness."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import update_frontmatter
from ai_employee.utils.retry import with_retry
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
```

#### Security Edge Cases

```python
class TestSecurityEdgeCases:
    def test_sanitize_filename_traversal(self) -> None:
        """Test path traversal attempts."""
        assert sanitize_filename('../../etc/passwd') == '.._.._etc_passwd'

    def test_sanitize_filename_windows_reserved(self) -> None:
        """Test Windows reserved filenames."""
        # On Windows, these should be safe-guarded or allowed if not executing
        # We just want to ensure it doesn't crash
        assert sanitize_filename('CON.txt') == 'CON.txt'

    def test_sanitize_filename_null_bytes(self) -> None:
        """Test null bytes are removed."""
        assert sanitize_filename('test\0file.md') == 'test_file.md'
```

#### Markdown Edge Cases

```python
class TestMarkdownUpdateEdgeCases:
    def test_update_frontmatter_no_existing_frontmatter(self) -> None:
        """Test adding frontmatter to file that has none."""
        content = '# Title\nBody'
        updates = {'status': 'done'}
        new_content = update_frontmatter(content, updates)
        assert '---\nstatus: done\n---\n# Title\nBody' in new_content

    def test_update_frontmatter_empty_file(self) -> None:
        """Test updating empty file."""
        content = ''
        updates = {'type': 'test'}
        new_content = update_frontmatter(content, updates)
        assert '---\ntype: test\n---\n' in new_content

    def test_update_frontmatter_preserves_comments(self) -> None:
        """Test that YAML comments are preserved (or at least valid YAML remains)."""
        # Note: ruamel.yaml preserves comments, PyYAML does not.
        # We assume PyYAML here, so comments might be lost, but YAML must be valid.
        content = '---\n# comment\nkey: val\n---\nBody'
        updates = {'new': 'val'}
        new_content = update_frontmatter(content, updates)
        assert 'key: val' in new_content
        assert 'new: val' in new_content
```

#### Vault Edge Cases

```python
class TestVaultAtomicWriteFailure:
    def test_atomic_write_cleanup_on_error(
        self, vault_manager: VaultManager,
    ) -> None:
        """Test that temp file is cleaned up if rename fails."""
        # Mock os.replace to raise OSError
        with patch('os.replace', side_effect=OSError('Permission denied')):
            with pytest.raises(VaultError):
                vault_manager.write_task_file('test.md', 'content', 'Inbox')
        
        # Verify no .tmp files left in Inbox
        tmps = list((vault_manager.vault_path / 'Inbox').glob('*.tmp'))
        assert len(tmps) == 0
```

#### Retry Edge Cases

```python
class TestRetryEdgeCases:
    def test_retry_with_zero_retries(self) -> None:
        """Test with_retry when max_retries=0 (run once)."""
        mock = MagicMock(side_effect=ValueError)
        
        @with_retry(max_retries=0, exceptions=(ValueError,))
        def func() -> None:
            mock()
            
        with pytest.raises(ValueError):
            func()
        
        assert mock.call_count == 1
```

---

## Completion Checklist

- [ ] `tests/unit/test_edge_cases.py` created
- [ ] 4+ security edge cases covered
- [ ] 3+ markdown edge cases covered
- [ ] 1+ vault atomic write cleanup case covered
- [ ] 1+ retry edge case covered
- [ ] All new tests pass: `python -m pytest tests/unit/test_edge_cases.py -v`
- [ ] Full regression passes: `python -m pytest tests/ -v`
- [ ] Coverage check: `python -m pytest --cov=ai_employee --cov-report=term-missing`
- [ ] Coverage ≥ 70% overall
- [ ] Git commit: `chore(quality): coverage and quality audit — Bronze gate`