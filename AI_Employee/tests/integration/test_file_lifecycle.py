"""Integration test: File drop lifecycle from Inbox to Done."""

from typing import Any

from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


def _create_file_task(vault_manager: VaultManager) -> str:
    """Create a realistic file-drop task in /Inbox.

    Args:
        vault_manager: VaultManager instance.

    Returns:
        Filename of the created task.
    """
    filename = 'FILE_quarterly_report_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'file',
        'created': '2026-01-07T14:22:00Z',
        'status': 'pending',
        'priority': 'medium',
        'source': 'filesystem_watcher',
        'original_name': 'quarterly_report.pdf',
        'original_path': '/Users/me/Drop/quarterly_report.pdf',
        'file_size_bytes': 245760,
        'file_extension': '.pdf',
    }
    body = (
        '# New File: quarterly_report.pdf\n'
        '\n'
        '**File Name:** quarterly_report.pdf\n'
        '**Size:** 240.0 KB\n'
        '\n'
        '## Suggested Actions\n'
        '\n'
        '- [ ] Analyze file content\n'
    )
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'Inbox')
    return filename


class TestFileLifecycle:
    """Integration test: file drop lifecycle Inbox → Done."""

    def test_full_file_lifecycle_inbox_to_done(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test complete file drop flow from Inbox to Done.

        Steps:
        1. Create file task in /Inbox
        2. Process inbox → file moves to /Needs_Action
        3. Process needs_action → plan + approval created
        4. Simulate human approval
        5. Process approved → file moves to /Done
        6. Verify file type preserved throughout
        """
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        # Step 1: Create file task
        filename = _create_file_task(vault_manager)
        assert (vault_manager.vault_path / 'Inbox' / filename).exists()

        # Step 2: Process inbox
        count = orchestrator._process_inbox()
        assert count == 1
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

        # Step 3: Process needs_action
        count = orchestrator._process_needs_action()
        assert count == 1

        # Verify approval created
        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) == 1
        approval_file = approval_files[0].name

        # Step 4: Approve
        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')

        # Step 5: Execute
        count = orchestrator._process_approved()
        assert count == 1
        assert (vault_manager.vault_path / 'Done' / approval_file).exists()

        # Verify task type preserved
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        plan_content = vault_manager.read_task_file(plan_files[0].name, 'Plans')
        plan_metadata, _ = parse_frontmatter(plan_content)
        assert plan_metadata['type'] == 'plan'
        assert 'task_file' in plan_metadata

    def test_file_task_moves_through_pipeline(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that file task traverses all expected folders."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_file_task(vault_manager)

        # Track the file through the pipeline
        orchestrator._process_inbox()
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

        orchestrator._process_needs_action()
        assert (vault_manager.vault_path / 'Plans' / f'PLAN_{filename}').exists()

        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        approval_file = approval_files[0].name

        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')
        orchestrator._process_approved()
        assert (vault_manager.vault_path / 'Done' / approval_file).exists()

    def test_file_task_type_preserved(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that task type 'file' is preserved through pipeline."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_file_task(vault_manager)
        orchestrator._process_inbox()

        # Check type in needs_action
        content = vault_manager.read_task_file(filename, 'Needs_Action')
        metadata, _ = parse_frontmatter(content)
        assert metadata['type'] == 'file'

        # Process and check in plans
        orchestrator._process_needs_action()
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        plan_content = vault_manager.read_task_file(plan_files[0].name, 'Plans')
        plan_metadata, _ = parse_frontmatter(plan_content)
        assert plan_metadata['type'] == 'plan'
        assert 'task_file' in plan_metadata
