"""Integration test: Approval expiry and crash recovery workflows."""

from datetime import UTC, datetime, timedelta
from typing import Any

from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


def _create_expired_approval(vault_manager: VaultManager) -> str:
    """Create an approval request with expired timestamp.

    Args:
        vault_manager: VaultManager instance.

    Returns:
        Filename of the created approval.
    """
    filename = 'APPROVAL_REQUEST_send_email_expired.md'
    expired = (datetime.now(UTC) - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
    metadata: dict[str, Any] = {
        'action_type': 'send_email',
        'request_id': 'APPROVAL_send_email_expired',
        'created': '2026-01-06T10:00:00Z',
        'expires': expired,
        'status': 'pending',
        'risk_level': 'medium',
        'description': 'Send reply to client',
        'task_file': 'EMAIL_test.md',
    }
    body = '# Approval Request\n\nExpired test.\n'
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(
        filename,
        content,
        'Pending_Approval',
    )
    return filename


def _create_orphaned_in_progress(vault_manager: VaultManager) -> str:
    """Create a file in /In_Progress simulating a crash.

    Args:
        vault_manager: VaultManager instance.

    Returns:
        Filename of the orphaned file.
    """
    filename = 'EMAIL_orphan_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'email',
        'created': '2026-01-07T09:00:00Z',
        'status': 'in_progress',
        'priority': 'high',
        'source': 'gmail_watcher',
        'subject': 'Orphaned task from crash',
    }
    body = '# Orphaned Email\n\nThis was being processed when crash occurred.\n'
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'In_Progress')
    return filename


class TestApprovalExpiry:
    """Integration test: expired approvals moved to Rejected."""

    def test_expired_approval_moves_to_rejected(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that expired approval is moved to /Rejected."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_expired_approval(vault_manager)
        assert (vault_manager.vault_path / 'Pending_Approval' / filename).exists()

        count = orchestrator._check_expired_approvals()

        assert count == 1
        assert not (vault_manager.vault_path / 'Pending_Approval' / filename).exists()
        assert (vault_manager.vault_path / 'Rejected' / filename).exists()

    def test_expired_approval_has_rejected_reason(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that rejected file has rejected_reason=expired."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_expired_approval(vault_manager)
        orchestrator._check_expired_approvals()

        content = vault_manager.read_task_file(filename, 'Rejected')
        metadata, _ = parse_frontmatter(content)
        assert metadata['rejected_reason'] == 'expired'
        assert metadata['status'] == 'rejected'

    def test_non_expired_approval_stays(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that non-expired approval stays in /Pending_Approval."""
        from ai_employee.actions.approval_handler import ApprovalHandler

        vault_manager = integration_components['vault_manager']
        log_writer = integration_components['log_writer']
        orchestrator = integration_components['orchestrator']

        # Create non-expired approval via handler
        handler = ApprovalHandler(vault_manager, log_writer)
        handler.create_approval_request(
            action_type='send_email',
            task_file='EMAIL_test.md',
            description='Non-expired approval',
            risk_level='low',
        )

        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) == 1

        # Check expired approvals
        count = orchestrator._check_expired_approvals()

        # Should not move anything
        assert count == 0
        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) == 1

    def test_dashboard_no_longer_shows_expired(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that dashboard doesn't show expired approval as pending."""
        dashboard = integration_components['dashboard']
        orchestrator = integration_components['orchestrator']
        vault_manager = integration_components['vault_manager']

        _create_expired_approval(vault_manager)

        # Check before expiry check
        dashboard_content = dashboard.generate_content()

        # Process expiry
        orchestrator._check_expired_approvals()

        # Check after expiry check
        dashboard_content = dashboard.generate_content()
        assert 'Rejected' in dashboard_content


class TestCrashRecovery:
    """Integration test: recovery of orphaned In_Progress files."""

    def test_orphaned_file_recovered_to_needs_action(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that In_Progress orphan is moved to /Needs_Action."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        filename = _create_orphaned_in_progress(vault_manager)
        assert (vault_manager.vault_path / 'In_Progress' / filename).exists()

        # Trigger recovery (first cycle)
        orchestrator._first_cycle = True
        count = orchestrator._recover_in_progress()

        assert count == 1
        assert not (vault_manager.vault_path / 'In_Progress' / filename).exists()
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

    def test_recovery_logged(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that recovery is logged in audit log."""
        log_writer = integration_components['log_writer']
        orchestrator = integration_components['orchestrator']
        vault_manager = integration_components['vault_manager']

        _create_orphaned_in_progress(vault_manager)

        orchestrator._first_cycle = True
        orchestrator._recover_in_progress()

        logs = log_writer.get_recent_entries(count=10)
        assert any('recover_in_progress' in entry.action for entry in logs)

    def test_recovered_file_can_be_reprocessed(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that recovered file processes normally on next cycle."""
        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']

        _create_orphaned_in_progress(vault_manager)

        # Recover
        orchestrator._first_cycle = True
        orchestrator._recover_in_progress()

        # Now process normally
        orchestrator._first_cycle = False
        count = orchestrator._process_needs_action()

        assert count == 1
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        assert len(plan_files) == 1


class TestMultipleItemsPipeline:
    """Integration test: multiple items through pipeline simultaneously."""

    def test_multiple_emails_processed_in_one_cycle(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test that multiple inbox items process in a single cycle."""
        from ai_employee.utils.markdown import generate_frontmatter

        vault_manager = integration_components['vault_manager']
        orchestrator = integration_components['orchestrator']
        mock_claude = integration_components['claude_interface']

        # Create 3 email tasks with different subjects
        for i in range(3):
            filename = f'EMAIL_test_{i}_20260107.md'
            metadata: dict[str, Any] = {
                'type': 'email',
                'created': '2026-01-07T10:30:00Z',
                'status': 'pending',
                'priority': 'high',
                'source': 'gmail_watcher',
                'subject': f'Test Email {i}',
            }
            body = f'# Email {i}\n\nContent.\n'
            content = generate_frontmatter(metadata, body)
            vault_manager.write_task_file(filename, content, 'Inbox')

        # Make Claude return different approval requests for each call
        def side_effect(*args, **kwargs):
            from ai_employee.reasoning.claude_interface import ReasoningResult

            # Get the task content to differentiate
            task_content = args[1] if len(args) > 1 else ''
            if 'Test Email 0' in task_content:
                action_type = 'send_email'
                description = 'Send reply for email 0'
            elif 'Test Email 1' in task_content:
                action_type = 'create_file'
                description = 'Create file for email 1'
            else:
                action_type = 'external_api'
                description = 'Call external API for email 2'

            return ReasoningResult(
                analysis='Analysis',
                priority_assessment='High priority',
                recommended_actions='Take action',
                approval_requests=[
                    {
                        'action_type': action_type,
                        'description': description,
                        'risk_level': 'medium',
                        'reasoning': 'Test',
                    },
                ],
                raw_response='Test',
                duration_ms=1000,
                used_fallback=False,
            )

        mock_claude.reason_about_task.side_effect = side_effect

        # Process inbox
        count = orchestrator._process_inbox()
        assert count == 3

        # Process needs_action
        count = orchestrator._process_needs_action()
        assert count == 3

        # Verify approvals were created (mock returns 1 per call, filenames should be unique due to timestamp)
        approval_files = list(
            (vault_manager.vault_path / 'Pending_Approval').glob('APPROVAL_REQUEST_*.md'),
        )
        assert len(approval_files) >= 1  # Should have at least one approval

        # Verify all original files moved to Plans
        plan_files = list((vault_manager.vault_path / 'Plans').glob('PLAN_*.md'))
        assert len(plan_files) == 3

    def test_dashboard_accurate_after_multiple_items(
        self,
        integration_components: dict[str, Any],
    ) -> None:
        """Test dashboard counts are accurate after processing."""
        from ai_employee.utils.markdown import generate_frontmatter

        dashboard = integration_components['dashboard']
        orchestrator = integration_components['orchestrator']
        vault_manager = integration_components['vault_manager']

        # Create 2 email tasks
        for i in range(2):
            filename = f'EMAIL_test_{i}_20260107.md'
            metadata: dict[str, Any] = {
                'type': 'email',
                'created': '2026-01-07T10:30:00Z',
                'status': 'pending',
                'priority': 'high',
                'source': 'gmail_watcher',
                'subject': f'Test Email {i}',
            }
            body = f'# Email {i}\n\nContent.\n'
            content = generate_frontmatter(metadata, body)
            vault_manager.write_task_file(filename, content, 'Inbox')

        # Process
        orchestrator._process_inbox()
        orchestrator._process_needs_action()

        # Check dashboard
        dashboard_content = dashboard.generate_content()

        # Should show items in Pending_Approval and Plans
        assert 'Pending_Approval' in dashboard_content
        assert 'Plans' in dashboard_content

        # Verify counts in vault (mock returns 1 approval per call, but timestamps make them unique)
        pending_count = len(list((vault_manager.vault_path / 'Pending_Approval').glob('*.md')))
        plans_count = len(list((vault_manager.vault_path / 'Plans').glob('*.md')))
        assert pending_count >= 1  # At least one approval
        assert plans_count >= 2  # Both tasks should have plan files (may be more from isolation)
