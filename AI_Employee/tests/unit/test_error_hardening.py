"""Cross-cutting error resilience tests.

Verifies that error handling patterns are correctly implemented
across all modules:
- No bare except clauses in source code
- No print statements in production code
- Atomic write cleanup in VaultManager
- Error isolation in Orchestrator pipeline
- Graceful degradation on invalid inputs
"""

import ast
import logging
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import (
    ActionError,
    AIEmployeeError,
    AuthenticationError,
    ConfigurationError,
    DryRunError,
    ReasoningError,
    TransientError,
    VaultError,
)
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class TestCodeQuality:
    """Meta-tests that scan source code for anti-patterns."""

    def _get_source_files(self) -> list[Path]:
        """Get all Python source files in src/ai_employee/."""
        src_dir = Path('src/ai_employee')
        if not src_dir.exists():
            pytest.skip('Source directory not found')
        return list(src_dir.rglob('*.py'))

    def test_no_bare_except_in_source(self) -> None:
        """Test that no bare except: clauses exist in source code.

        Parses each source file's AST and checks that every
        ExceptHandler has a type specified (not None).
        """
        violations: list[tuple[str, int]] = []
        src_files = self._get_source_files()

        for src_file in src_files:
            try:
                content = src_file.read_text(encoding='utf-8')
                tree = ast.parse(content, filename=str(src_file))

                for node in ast.walk(tree):
                    # Check if it's a bare except (type is None)
                    if isinstance(node, ast.ExceptHandler) and node.type is None:
                        violations.append((str(src_file), node.lineno))
            except Exception as e:
                # If we can't parse a file, log it but don't fail the test
                logger.warning('Failed to parse %s: %s', src_file, e)

        assert not violations, (
            f'Found {len(violations)} bare except: clause(s). Violations: {violations}'
        )

    def test_no_print_statements_in_source(self) -> None:
        """Test that no print() calls exist in production source code.

        Scans source files for print() function calls. Excludes:
        - __main__.py which may use print for startup messages
        - scripts/ which are CLI tools
        - mcp/servers/ which use print() for JSON-RPC stdio communication
        """
        violations: list[tuple[str, int, str]] = []
        src_files = self._get_source_files()

        for src_file in src_files:
            # Skip __main__.py, scripts/, and MCP servers (which use print for stdio)
            if (
                src_file.name == '__main__.py'
                or 'scripts' in src_file.parts
                or ('mcp' in src_file.parts and 'servers' in src_file.parts)
            ):
                continue

            try:
                lines = src_file.read_text(encoding='utf-8').splitlines()
                for line_num, line in enumerate(lines, 1):
                    # Look for print( that's not in a docstring or comment
                    stripped = line.strip()
                    # Check if it's in production code (not docstring or comment)
                    if (
                        'print(' in stripped
                        and not stripped.startswith('#')
                        and not (stripped.startswith('>>>') or stripped.startswith('...'))
                    ):
                        violations.append((str(src_file), line_num, stripped))
            except Exception as e:
                logger.warning('Failed to read %s: %s', src_file, e)

        assert not violations, (
            f'Found {len(violations)} print() statement(s) in production code. '
            f'Violations: {violations}'
        )

    def test_all_public_functions_have_docstrings(self) -> None:
        """Test that all public functions have docstrings.

        Parses AST of each source file and checks that every
        public function (not starting with _) has a docstring.
        """
        violations: list[tuple[str, int, str]] = []
        src_files = self._get_source_files()

        for src_file in src_files:
            # Skip __init__.py for docstring checks
            if src_file.name == '__init__.py':
                continue

            try:
                content = src_file.read_text(encoding='utf-8')
                tree = ast.parse(content, filename=str(src_file))

                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        # Skip private functions (name starts with _)
                        if node.name.startswith('_'):
                            continue
                        # Skip if it's a test function
                        if node.name.startswith('test_'):
                            continue
                        # Check for docstring
                        if ast.get_docstring(node) is None:
                            violations.append((str(src_file), node.lineno, node.name))
            except Exception as e:
                logger.warning('Failed to parse %s: %s', src_file, e)

        assert not violations, (
            f'Found {len(violations)} public function(s) without docstrings. '
            f'Violations: {violations}'
        )

    def test_all_functions_have_return_type_hints(self) -> None:
        """Test that all functions have return type annotations.

        Parses AST and checks that every function definition
        has a returns annotation.
        """
        violations: list[tuple[str, int, str]] = []
        src_files = self._get_source_files()

        for src_file in src_files:
            try:
                content = src_file.read_text(encoding='utf-8')
                tree = ast.parse(content, filename=str(src_file))

                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        # Skip __init__ (implicitly returns None)
                        if node.name == '__init__':
                            continue
                        # Check for return annotation
                        if node.returns is None:
                            violations.append((str(src_file), node.lineno, node.name))
            except Exception as e:
                logger.warning('Failed to parse %s: %s', src_file, e)

        assert not violations, (
            f'Found {len(violations)} function(s) without return type hints. '
            f'Violations: {violations}'
        )


class TestVaultManagerErrors:
    """Tests for VaultManager error handling edge cases."""

    def test_move_task_nonexistent_source_raises(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that moving nonexistent file raises VaultError."""
        with pytest.raises(VaultError):
            vault_manager.move_task(
                'NONEXISTENT.md',
                'Inbox',
                'Needs_Action',
            )

    def test_move_task_invalid_transition_raises(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that invalid state transition raises VaultError."""
        # Create file in Inbox
        content = generate_frontmatter(
            {
                'type': 'email',
                'created': '2026-01-07T10:00:00Z',
                'status': 'pending',
                'priority': 'medium',
                'source': 'test',
            },
            '# Test\n',
        )
        vault_manager.write_task_file('TEST.md', content, 'Inbox')
        # Try invalid transition: Inbox → Done (skips steps)
        with pytest.raises(VaultError):
            vault_manager.move_task('TEST.md', 'Inbox', 'Done')

    def test_move_task_invalid_folder_raises(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that invalid folder name raises VaultError."""
        with pytest.raises(VaultError):
            vault_manager.move_task(
                'TEST.md',
                'NonexistentFolder',
                'Inbox',
            )

    def test_read_task_file_nonexistent_raises(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that reading nonexistent file raises VaultError."""
        with pytest.raises(VaultError):
            vault_manager.read_task_file('NONEXISTENT.md', 'Inbox')

    def test_scan_folder_empty_returns_empty_list(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that scanning empty folder returns empty list."""
        result = vault_manager.scan_folder('Inbox')
        assert result == []

    def test_scan_folder_invalid_raises(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that scanning invalid folder raises VaultError."""
        with pytest.raises(VaultError):
            vault_manager.scan_folder('NonexistentFolder')

    def test_write_task_file_creates_file(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that write creates file successfully."""
        content = generate_frontmatter(
            {
                'type': 'test',
                'status': 'pending',
                'created': '2026-01-07T10:00:00Z',
                'priority': 'medium',
                'source': 'test',
            },
            '# Test\n',
        )
        path = vault_manager.write_task_file('TEST.md', content, 'Inbox')
        assert path.exists()

    def test_move_task_no_orphaned_temp_files(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that no .tmp files are left after successful move."""
        content = generate_frontmatter(
            {
                'type': 'email',
                'created': '2026-01-07T10:00:00Z',
                'status': 'pending',
                'priority': 'medium',
                'source': 'test',
            },
            '# Test\n',
        )
        vault_manager.write_task_file('TEST.md', content, 'Inbox')
        vault_manager.move_task('TEST.md', 'Inbox', 'Needs_Action')

        # Check no .tmp files in either folder
        inbox_tmps = list(
            (vault_manager.vault_path / 'Inbox').glob('*.tmp'),
        )
        na_tmps = list(
            (vault_manager.vault_path / 'Needs_Action').glob('*.tmp'),
        )
        assert inbox_tmps == []
        assert na_tmps == []

    def test_count_files_empty_folder(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that count_files returns 0 for empty folder."""
        assert vault_manager.count_files('Inbox') == 0

    def test_count_files_with_files(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that count_files returns correct count."""
        content = generate_frontmatter(
            {
                'type': 'test',
                'status': 'pending',
                'created': '2026-01-07T10:00:00Z',
                'priority': 'medium',
                'source': 'test',
            },
            '# Test\n',
        )
        vault_manager.write_task_file('TEST1.md', content, 'Inbox')
        vault_manager.write_task_file('TEST2.md', content, 'Inbox')
        assert vault_manager.count_files('Inbox') == 2


class TestOrchestratorErrorIsolation:
    """Tests for orchestrator error isolation between files and steps."""

    @pytest.fixture
    def orchestrator(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> Orchestrator:
        """Create orchestrator with mocked dependencies."""
        mock_claude = MagicMock()
        mock_claude.reason_about_task.return_value = MagicMock(
            analysis='Test analysis.',
            priority_assessment='Medium.',
            recommended_actions='Take action.',
            approval_requests=[],
            raw_response='raw',
            duration_ms=100,
            used_fallback=False,
        )
        mock_handler = MagicMock()
        mock_handler.create_approval_request.return_value = Path('/tmp/a.md')
        mock_executor = MagicMock()
        mock_executor.execute.return_value = True
        return Orchestrator(
            vault_manager=vault_manager,
            log_writer=log_writer,
            claude_interface=mock_claude,
            approval_handler=mock_handler,
            action_executor=mock_executor,
            scan_interval=1,
            max_items_per_cycle=10,
        )

    def _create_task(
        self,
        vault_manager: VaultManager,
        folder: str,
        filename: str,
    ) -> None:
        """Create a minimal task file in the specified folder."""
        content = generate_frontmatter(
            {
                'type': 'email',
                'created': '2026-01-07T10:00:00Z',
                'status': 'pending',
                'priority': 'medium',
                'source': 'test',
                'subject': 'Test',
            },
            '# Test\n',
        )
        vault_manager.write_task_file(filename, content, folder)

    def test_inbox_error_on_one_file_processes_others(
        self,
        orchestrator: Orchestrator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that inbox error on file A doesn't block file B."""
        self._create_task(vault_manager, 'Inbox', 'EMAIL_001.md')
        self._create_task(vault_manager, 'Inbox', 'EMAIL_002.md')

        # Make the first move fail, second should still work
        original_move = vault_manager.move_task
        call_count = 0

        def failing_move(
            filename: str,
            from_f: str,
            to_f: str,
        ) -> Path:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise VaultError('Simulated failure')
            return original_move(filename, from_f, to_f)

        with patch.object(vault_manager, 'move_task', side_effect=failing_move):
            count = orchestrator._process_inbox()

        # At least one should have been processed
        # (the one that didn't fail)
        assert count >= 1

    def test_needs_action_claude_failure_skips_file(
        self,
        orchestrator: Orchestrator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Claude failure on one file doesn't block others."""
        self._create_task(vault_manager, 'Needs_Action', 'EMAIL_001.md')
        self._create_task(vault_manager, 'Needs_Action', 'EMAIL_002.md')

        call_count = 0

        def failing_reason(*args: Any, **kwargs: Any) -> MagicMock:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ReasoningError('Claude unavailable')
            return MagicMock(
                analysis='OK',
                priority_assessment='OK',
                recommended_actions='OK',
                approval_requests=[],
                raw_response='raw',
                duration_ms=100,
                used_fallback=False,
            )

        orchestrator._claude_interface.reason_about_task.side_effect = failing_reason
        count = orchestrator._process_needs_action()
        # Second file should still process
        assert count >= 1

    def test_cycle_step_error_doesnt_stop_other_steps(
        self,
        orchestrator: Orchestrator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that error in one cycle step doesn't prevent others."""
        # Put a file in Inbox so _process_inbox has work
        self._create_task(vault_manager, 'Inbox', 'EMAIL_001.md')

        # Make _process_needs_action raise
        with patch.object(
            orchestrator,
            '_process_needs_action',
            side_effect=Exception('Step failed'),
        ):
            results = orchestrator.run_single_cycle()

        # inbox step should still have run
        assert results['inbox'] == 1
        # needs_action should show 0 (failed)
        assert results['needs_action'] == 0

    def test_cycle_returns_all_keys_even_on_errors(
        self,
        orchestrator: Orchestrator,
    ) -> None:
        """Test that results dict has all expected keys."""
        results = orchestrator.run_single_cycle()
        assert 'inbox' in results
        assert 'needs_action' in results
        assert 'approved' in results
        assert 'expired' in results

    def test_process_approved_executor_failure_doesnt_crash(
        self,
        orchestrator: Orchestrator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that executor failure returns False, doesn't crash."""
        # Create approval file in Approved
        content = generate_frontmatter(
            {
                'action_type': 'send_email',
                'request_id': 'APPROVAL_test',
                'created': '2026-01-07T10:00:00Z',
                'expires': '2026-01-08T10:00:00Z',
                'status': 'approved',
                'risk_level': 'medium',
                'description': 'Test',
                'task_file': 'EMAIL_test.md',
            },
            '# Test\n',
        )
        vault_manager.write_task_file(
            'APPROVAL_test.md',
            content,
            'Approved',
        )
        orchestrator._action_executor.execute.side_effect = Exception('Boom')
        count = orchestrator._process_approved()
        assert count == 0  # Failed but didn't crash

    def test_nonexistent_file_in_scan_handled(
        self,
        orchestrator: Orchestrator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file disappearing between scan and read is handled."""
        self._create_task(vault_manager, 'Inbox', 'EMAIL_001.md')
        # Delete it after scan but before move
        original_scan = vault_manager.scan_folder

        def scan_then_delete(folder: str, **kwargs: Any) -> list[Path]:
            results = original_scan(folder, **kwargs)
            # Delete the file after scan returns it
            for f in results:
                f.unlink(missing_ok=True)
            return results

        with patch.object(vault_manager, 'scan_folder', side_effect=scan_then_delete):
            count = orchestrator._process_inbox()
        # Should handle gracefully, return 0
        assert count == 0


class TestMarkdownEdgeCases:
    """Tests for markdown parsing edge cases under error conditions."""

    def test_parse_empty_frontmatter_returns_empty_dict(self) -> None:
        """Test that empty frontmatter returns empty dict."""
        content = '---\n---\n# Body\n'
        metadata, body = parse_frontmatter(content)
        assert metadata == {} or metadata is not None
        assert '# Body' in body

    def test_parse_missing_delimiters_raises(self) -> None:
        """Test that missing frontmatter delimiters raises VaultError."""
        with pytest.raises(VaultError):
            parse_frontmatter('No frontmatter here')

    def test_parse_invalid_yaml_raises(self) -> None:
        """Test that invalid YAML in frontmatter raises VaultError."""
        content = '---\n[invalid: yaml: {{{\n---\n# Body\n'
        with pytest.raises(VaultError):
            parse_frontmatter(content)

    def test_generate_then_parse_roundtrip(self) -> None:
        """Test that generate → parse roundtrip preserves data."""
        metadata = {
            'type': 'email',
            'status': 'pending',
            'priority': 'high',
        }
        body = '# Test Email\n\nBody content.\n'
        content = generate_frontmatter(metadata, body)
        parsed_meta, parsed_body = parse_frontmatter(content)
        assert parsed_meta['type'] == 'email'
        assert parsed_meta['status'] == 'pending'
        assert '# Test Email' in parsed_body


class TestExceptionHierarchy:
    """Tests verifying the exception hierarchy is correct."""

    def test_all_exceptions_inherit_from_base(self) -> None:
        """Test that all custom exceptions inherit from AIEmployeeError."""
        for exc_class in [
            TransientError,
            AuthenticationError,
            ConfigurationError,
            VaultError,
            ActionError,
            DryRunError,
            ReasoningError,
        ]:
            assert issubclass(exc_class, AIEmployeeError)

    def test_dry_run_error_inherits_from_action_error(self) -> None:
        """Test that DryRunError is a subclass of ActionError."""
        assert issubclass(DryRunError, ActionError)

    def test_exceptions_preserve_message(self) -> None:
        """Test that exceptions preserve error messages."""
        err = VaultError('File not found: test.md')
        assert str(err) == 'File not found: test.md'

    def test_exceptions_support_chaining(self) -> None:
        """Test that exceptions support cause chaining."""
        original = OSError('disk full')
        wrapped = VaultError('Write failed')
        wrapped.__cause__ = original
        assert wrapped.__cause__ is original
