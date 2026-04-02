"""Integration test: Email full lifecycle from Inbox to Done."""

from typing import Any

from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


def _create_email_task(vault_manager: VaultManager) -> str:
    """Create a realistic email task file in /Inbox.

    Args:
        vault_manager: VaultManager instance.

    Returns:
        Filename of the created task.
    """
    filename = 'EMAIL_abc123_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'email',
        'created': '2026-01-07T10:30:00Z',
        'status': 'pending',
        'priority': 'high',
        'source': 'gmail_watcher',
        'from': 'client@example.com',
        'subject': 'Invoice Request for January',
        'message_id': 'abc123',
    }
    body = (
        '# New Email: Invoice Request for January\n'
        '\n'
        '**From:** client@example.com\n'
        '**Subject:** Invoice Request for January\n'
        '\n'
        '## Content\n'
        '\n'
        'Hi, could you please send the invoice for January?\n'
        '\n'
        '## Suggested Actions\n'
        '\n'
        '- [ ] Analyze email content\n'
        '- [ ] Draft response\n'
    )
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'Inbox')
    return filename


class TestEmailLifecycle:
    """Integration test: complete email lifecycle Inbox → Done."""

    def test_full_email_lifecycle_inbox_to_done(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test the complete email flow from Inbox to Done.

        Steps:
        1. Create email task in /Inbox
        2. Process inbox → file moves to /Needs_Action
        3. Process needs_action → plan + approval created
        4. Simulate human approval (move to /Approved)
        5. Process approved → file moves through /In_Progress → /Done
        6. Verify all transitions logged
        7. Verify dashboard reflects completion
        """
        # Arrange
        vault_manager = integration_components['vault_manager']
        log_writer = integration_components['log_writer']
        orchestrator = integration_components['orchestrator']
        dashboard = integration_components['dashboard']

        # Step 1: Create email task in /Inbox
        filename = _create_email_task(vault_manager)
        assert (vault_manager.vault_path / 'Inbox' / filename).exists()

        # Step 2: Process inbox
        count = orchestrator._process_inbox()
        assert count == 1
        assert not (vault_manager.vault_path / 'Inbox' / filename).exists()
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

        # Step 3: Process needs_action
        count = orchestrator._process_needs_action()
        assert count == 1

        # Verify plan file created
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        assert len(plan_files) == 1

        # Verify approval created
        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) == 1
        approval_file = approval_files[0].name

        # Step 4: Simulate human approval
        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')
        assert (vault_manager.vault_path / 'Approved' / approval_file).exists()

        # Step 5: Process approved
        count = orchestrator._process_approved()
        assert count == 1
        assert (vault_manager.vault_path / 'Done' / approval_file).exists()

        # Step 6: Verify logs
        logs = log_writer.get_recent_entries(count=10)
        assert any('process_inbox' in entry.action for entry in logs)
        assert any('process_needs_action' in entry.action for entry in logs)
        assert any('execute' in entry.action for entry in logs)

        # Step 7: Verify dashboard
        dashboard_content = dashboard.generate_content()
        assert 'Done' in dashboard_content
        assert 'Done | 1' in dashboard_content or 'Done|1' in dashboard_content

    def test_inbox_to_needs_action(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that inbox processing moves file to Needs_Action."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_email_task(vault_manager)
        assert (vault_manager.vault_path / 'Inbox' / filename).exists()

        count = orchestrator._process_inbox()

        assert count == 1
        assert not (vault_manager.vault_path / 'Inbox' / filename).exists()
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

    def test_needs_action_creates_plan(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that reasoning creates a plan file in /Plans."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        _create_email_task(vault_manager)
        orchestrator._process_inbox()

        count = orchestrator._process_needs_action()

        assert count == 1
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        assert len(plan_files) == 1

        plan_content = vault_manager.read_task_file(plan_files[0].name, 'Plans')
        metadata, body = parse_frontmatter(plan_content)
        assert metadata['type'] == 'plan'
        assert 'Analysis' in body

    def test_needs_action_creates_approval(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that reasoning creates approval request."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        _create_email_task(vault_manager)
        orchestrator._process_inbox()

        count = orchestrator._process_needs_action()

        assert count == 1
        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) == 1

        approval_content = vault_manager.read_task_file(
            approval_files[0].name,
            'Pending_Approval',
        )
        metadata, body = parse_frontmatter(approval_content)
        assert metadata['action_type'] == 'send_email'
        assert 'Proposed Action' in body

    def test_approval_to_done(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that approved action executes to Done."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        _create_email_task(vault_manager)
        orchestrator._process_inbox()
        orchestrator._process_needs_action()

        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        approval_file = approval_files[0].name
        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')

        count = orchestrator._process_approved()

        assert count == 1
        assert (vault_manager.vault_path / 'Done' / approval_file).exists()
        assert not (vault_manager.vault_path / 'Approved' / approval_file).exists()

    def test_frontmatter_status_updated_at_each_stage(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that frontmatter status is updated at each transition."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_email_task(vault_manager)

        # Initial status
        content = vault_manager.read_task_file(filename, 'Inbox')
        metadata, _ = parse_frontmatter(content)
        assert metadata['status'] == 'pending'

        # After inbox processing
        orchestrator._process_inbox()
        content = vault_manager.read_task_file(filename, 'Needs_Action')
        metadata, _ = parse_frontmatter(content)
        assert metadata['status'] == 'needs_action'

        # After needs_action processing
        orchestrator._process_needs_action()
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        plan_content = vault_manager.read_task_file(plan_files[0].name, 'Plans')
        plan_metadata, _ = parse_frontmatter(plan_content)
        assert plan_metadata['status'] == 'planned'

    def test_logs_created_for_all_transitions(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that log entries exist for every state transition."""
        log_writer = integration_components['log_writer']
        orchestrator = integration_components['orchestrator']
        vault_manager = integration_components['vault_manager']

        _create_email_task(vault_manager)

        # Process through pipeline
        orchestrator._process_inbox()
        orchestrator._process_needs_action()

        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        approval_file = approval_files[0].name
        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')
        orchestrator._process_approved()

        # Check logs
        logs = log_writer.get_recent_entries(count=20)
        actions = [entry.action for entry in logs]

        assert any('process_inbox' in action for action in actions)
        assert any('process_needs_action' in action for action in actions)
        assert any('execute' in action for action in actions)

    def test_dashboard_reflects_final_state(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that dashboard shows accurate counts after lifecycle."""
        dashboard = integration_components['dashboard']
        orchestrator = integration_components['orchestrator']
        vault_manager = integration_components['vault_manager']

        _create_email_task(vault_manager)
        orchestrator._process_inbox()
        orchestrator._process_needs_action()

        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        approval_file = approval_files[0].name
        vault_manager.move_task(approval_file, 'Pending_Approval', 'Approved')
        orchestrator._process_approved()

        dashboard_content = dashboard.generate_content()

        # Verify counts
        assert 'Done' in dashboard_content
        assert 'Pending_Approval' in dashboard_content
        assert 'Inbox' in dashboard_content

        # Verify no items in Inbox
        inbox_files = list((vault_manager.vault_path / 'Inbox').glob('*.md'))
        assert len(inbox_files) == 0
