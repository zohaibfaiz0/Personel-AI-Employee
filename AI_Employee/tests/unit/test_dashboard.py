"""Tests for DashboardGenerator module."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


def _create_task_in_folder(
    vault_manager: VaultManager,
    folder: str,
    filename: str,
    task_type: str = 'email',
    priority: str = 'medium',
    subject: str = 'Test task',
    from_address: str = 'user@example.com',
) -> Path:
    """Create a task file in a specific folder."""
    metadata: dict[str, Any] = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': 'needs_action',
        'priority': priority,
        'source': 'test',
        'subject': subject,
        'from': from_address,
    }
    body = f'# {subject}\n\nContent from {from_address}.\n'
    content = generate_frontmatter(metadata, body)
    return vault_manager.write_task_file(filename, content, folder)


def _create_approval_in_folder(
    vault_manager: VaultManager,
    filename: str,
    action_type: str = 'send_email',
    risk_level: str = 'medium',
    description: str = 'Test approval',
    expires: str | None = None,
) -> Path:
    """Create an approval file in Pending_Approval."""
    if expires is None:
        expires = (datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ')
    metadata: dict[str, Any] = {
        'action_type': action_type,
        'request_id': f'APPROVAL_{action_type}_test',
        'created': '2026-01-07T10:35:00Z',
        'expires': expires,
        'status': 'pending',
        'risk_level': risk_level,
        'description': description,
        'task_file': 'EMAIL_test.md',
    }
    body = '# Approval\n\nTest.\n'
    content = generate_frontmatter(metadata, body)
    return vault_manager.write_task_file(
        filename,
        content,
        'Pending_Approval',
    )


def _create_system_health(vault_path: Path) -> None:
    """Create a SYSTEM_HEALTH.md file in vault root."""
    content = (
        '# System Health\n'
        '\n'
        '> Last checked: 2026-01-07T10:30:00Z\n'
        '\n'
        '| Component | Status | PID | Last Seen |\n'
        '|-----------|--------|-----|----------|\n'
        '| Gmail Watcher | 🟢 Running | 12345 | 2026-01-07T10:30:00Z |\n'
        '| File Watcher | 🟢 Running | 12346 | 2026-01-07T10:29:55Z |\n'
        '| Orchestrator | 🟡 Degraded | 12347 | 2026-01-07T10:28:00Z |\n'
    )
    (vault_path / 'SYSTEM_HEALTH.md').write_text(content, encoding='utf-8')


@pytest.fixture
def dashboard_generator(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> DashboardGenerator:
    """Create a DashboardGenerator for testing."""
    return DashboardGenerator(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )


class TestDashboardGeneratorInit:
    """Tests for DashboardGenerator initialization."""

    def test_stores_vault_manager(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that vault_manager is stored."""
        assert hasattr(dashboard_generator, '_vault_manager')
        assert dashboard_generator._vault_manager is not None

    def test_stores_log_writer(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that log_writer is stored."""
        assert hasattr(dashboard_generator, '_log_writer')
        assert dashboard_generator._log_writer is not None


class TestGenerate:
    """Tests for generate method — writes Dashboard.md."""

    def test_creates_dashboard_file(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Dashboard.md is created in vault root."""
        dashboard_generator.generate()
        dashboard_path = vault_manager.vault_path / 'Dashboard.md'
        assert dashboard_path.exists()
        content = dashboard_path.read_text(encoding='utf-8')
        assert '# Dashboard' in content

    def test_overwrites_existing_dashboard(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that existing Dashboard.md is overwritten."""
        dashboard_path = vault_manager.vault_path / 'Dashboard.md'
        old_content = '# Dashboard\n\nOld content\n'
        dashboard_path.write_text(old_content, encoding='utf-8')

        dashboard_generator.generate()
        new_content = dashboard_path.read_text(encoding='utf-8')
        assert new_content != old_content
        assert 'Last updated:' in new_content

    def test_logs_generation(
        self,
        dashboard_generator: DashboardGenerator,
        log_writer: LogWriter,
    ) -> None:
        """Test that dashboard generation is logged."""
        dashboard_generator.generate()
        entries = log_writer.get_recent_entries(count=10)
        assert any(
            entry.component == 'dashboard' and entry.action == 'generate' for entry in entries
        )


class TestGenerateContent:
    """Tests for generate_content method — full content string."""

    def test_includes_header(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that content starts with # Dashboard."""
        content = dashboard_generator.generate_content()
        assert content.startswith('# Dashboard')

    def test_includes_last_updated(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Last updated timestamp is present."""
        content = dashboard_generator.generate_content()
        assert 'Last updated:' in content

    def test_includes_system_status_section(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that System Status section is present."""
        content = dashboard_generator.generate_content()
        assert '## System Status' in content

    def test_includes_pending_actions_section(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Pending Actions section is present."""
        content = dashboard_generator.generate_content()
        assert '## Pending Actions' in content

    def test_includes_approval_queue_section(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Approval Queue section is present."""
        content = dashboard_generator.generate_content()
        assert '## Approval Queue' in content

    def test_includes_recent_activity_section(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Recent Activity section is present."""
        content = dashboard_generator.generate_content()
        assert '## Recent Activity' in content

    def test_includes_quick_stats_section(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Quick Stats section is present."""
        content = dashboard_generator.generate_content()
        assert '## Quick Stats' in content

    def test_masks_email_addresses(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that email addresses are masked in output."""
        # Put email in subject field so it appears in dashboard
        _create_task_in_folder(
            vault_manager,
            'Needs_Action',
            'EMAIL_masked.md',
            subject='Email from client@example.com about invoice',
        )
        content = dashboard_generator.generate_content()
        assert 'c***@example.com' in content
        assert 'client@example.com' not in content

    def test_valid_markdown(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that output is valid Markdown."""
        content = dashboard_generator.generate_content()
        # Should have proper section headers
        assert content.count('## ') >= 5  # At least 5 sections
        # Should have proper table formatting
        assert '|' in content


class TestGetSystemStatus:
    """Tests for _get_system_status method."""

    def test_parses_system_health_file(
        self,
        dashboard_generator: DashboardGenerator,
        sample_vault: Path,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is parsed correctly."""
        _create_system_health(sample_vault)
        statuses = dashboard_generator._get_system_status()
        assert len(statuses) == 3
        assert statuses[0]['name'] == 'Gmail Watcher'
        assert statuses[0]['status'] == '🟢 Running'

    def test_returns_defaults_when_missing(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that defaults are returned when file missing."""
        statuses = dashboard_generator._get_system_status()
        assert len(statuses) == 3
        assert all(s['status'] == '⚪ Not Started' for s in statuses)

    def test_returns_correct_component_count(
        self,
        dashboard_generator: DashboardGenerator,
        sample_vault: Path,
    ) -> None:
        """Test that all components are returned."""
        _create_system_health(sample_vault)
        statuses = dashboard_generator._get_system_status()
        names = [s['name'] for s in statuses]
        assert 'Gmail Watcher' in names
        assert 'File Watcher' in names
        assert 'Orchestrator' in names


class TestGetPendingActions:
    """Tests for _get_pending_actions method."""

    def test_returns_pending_items(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that pending action items are returned."""
        _create_task_in_folder(
            vault_manager,
            'Needs_Action',
            'EMAIL_test1.md',
        )
        _create_task_in_folder(
            vault_manager,
            'Needs_Action',
            'EMAIL_test2.md',
        )
        actions = dashboard_generator._get_pending_actions()
        assert len(actions) == 2

    def test_empty_folder_returns_empty_list(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty Needs_Action returns empty list."""
        actions = dashboard_generator._get_pending_actions()
        assert actions == []

    def test_reads_frontmatter_fields(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that type, priority, subject are extracted."""
        _create_task_in_folder(
            vault_manager,
            'Needs_Action',
            'EMAIL_fields.md',
            task_type='email',
            priority='high',
            subject='Test Subject',
        )
        actions = dashboard_generator._get_pending_actions()
        assert len(actions) == 1
        action = actions[0]
        assert action['type'] == 'email'
        assert action['priority'] == 'high'
        assert action['subject'] == 'Test Subject'


class TestGetApprovalQueue:
    """Tests for _get_approval_queue method."""

    def test_returns_approval_items(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that approval items are returned."""
        _create_approval_in_folder(
            vault_manager,
            'APPROVAL_test1.md',
        )
        _create_approval_in_folder(
            vault_manager,
            'APPROVAL_test2.md',
        )
        approvals = dashboard_generator._get_approval_queue()
        assert len(approvals) == 2

    def test_empty_folder_returns_empty_list(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty Pending_Approval returns empty list."""
        approvals = dashboard_generator._get_approval_queue()
        assert approvals == []

    def test_reads_approval_fields(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that action_type, risk, expires are extracted."""
        _create_approval_in_folder(
            vault_manager,
            'APPROVAL_fields.md',
            action_type='send_email',
            risk_level='high',
            description='Test description',
        )
        approvals = dashboard_generator._get_approval_queue()
        assert len(approvals) == 1
        approval = approvals[0]
        assert approval['action'] == 'send_email'
        assert approval['risk'] == 'high'
        assert approval['description'] == 'Test description'


class TestGetRecentActivity:
    """Tests for _get_recent_activity method."""

    def test_returns_log_entries(
        self,
        dashboard_generator: DashboardGenerator,
        log_writer: LogWriter,
    ) -> None:
        """Test that recent log entries are returned."""
        log_writer.log_action('test_component', 'test_action', 'success')
        log_writer.log_action('test_component', 'test_action2', 'failure')
        activities = dashboard_generator._get_recent_activity()
        assert len(activities) >= 2

    def test_empty_logs_returns_empty(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty logs return empty list."""
        activities = dashboard_generator._get_recent_activity()
        assert isinstance(activities, list)


class TestGetQuickStats:
    """Tests for _get_quick_stats method."""

    def test_returns_counts_for_all_folders(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that counts are returned for all folders."""
        stats = dashboard_generator._get_quick_stats()
        for folder in ['Inbox', 'Needs_Action', 'Plans', 'Pending_Approval']:
            assert folder in stats

    def test_accurate_counts(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file counts match actual files."""
        _create_task_in_folder(
            vault_manager,
            'Inbox',
            'FILE_test1.md',
        )
        _create_task_in_folder(
            vault_manager,
            'Inbox',
            'FILE_test2.md',
        )
        stats = dashboard_generator._get_quick_stats()
        assert stats['Inbox'] >= 2


class TestFormatSections:
    """Tests for _format_* methods."""

    def test_format_system_status_table(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test system status table formatting."""
        statuses = [
            {'name': 'Test', 'status': 'OK', 'pid': '123', 'last_seen': 'now'},
        ]
        formatted = dashboard_generator._format_system_status(statuses)
        assert '| Test | OK | 123 | now |' in formatted

    def test_format_pending_actions_table(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test pending actions table formatting."""
        actions = [
            {
                'file': 'test.md',
                'type': 'email',
                'priority': 'high',
                'created': 'now',
                'subject': 'Test',
            },
        ]
        formatted = dashboard_generator._format_pending_actions(actions)
        assert '| test.md | email | high | now | Test |' in formatted

    def test_format_pending_actions_empty(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty pending actions message."""
        formatted = dashboard_generator._format_pending_actions([])
        assert 'No pending actions' in formatted

    def test_format_approval_queue_table(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test approval queue table formatting."""
        approvals = [
            {
                'file': 'test.md',
                'action': 'send_email',
                'risk': 'low',
                'expires': 'later',
                'description': 'Test',
            },
        ]
        formatted = dashboard_generator._format_approval_queue(approvals)
        assert '| test.md | send_email | low | later | Test |' in formatted

    def test_format_approval_queue_empty(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty approval queue message."""
        formatted = dashboard_generator._format_approval_queue([])
        assert 'No pending approvals' in formatted

    def test_format_recent_activity_list(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test recent activity list formatting."""
        activities = [
            {
                'timestamp': '2026-01-07T10:30:00Z',
                'component': 'test',
                'action': 'run',
                'result': 'success',
            },
        ]
        formatted = dashboard_generator._format_recent_activity(activities)
        assert '[10:30:00] test: run — success' in formatted

    def test_format_recent_activity_empty(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty recent activity message."""
        formatted = dashboard_generator._format_recent_activity([])
        assert 'No recent activity' in formatted

    def test_format_quick_stats_table(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test quick stats table formatting."""
        stats = {'Inbox': 5, 'Needs_Action': 3}
        formatted = dashboard_generator._format_quick_stats(stats)
        assert '| Inbox | 5 |' in formatted
        assert '| Needs_Action | 3 |' in formatted

    def test_format_includes_correct_headers(
        self,
        dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that tables have correct column headers."""
        # System status
        statuses = [{'name': 'Test', 'status': 'OK', 'pid': '1', 'last_seen': 'now'}]
        formatted = dashboard_generator._format_system_status(statuses)
        assert '| Component | Status | PID | Last Seen |' in formatted

        # Pending actions
        actions = [
            {
                'file': 'f',
                'type': 't',
                'priority': 'p',
                'created': 'c',
                'subject': 's',
            }
        ]
        formatted = dashboard_generator._format_pending_actions(actions)
        assert '| File | Type | Priority | Created | Subject |' in formatted

        # Approval queue
        approvals = [
            {
                'file': 'f',
                'action': 'a',
                'risk': 'r',
                'expires': 'e',
                'description': 'd',
            }
        ]
        formatted = dashboard_generator._format_approval_queue(approvals)
        assert '| File | Action | Risk | Expires | Description |' in formatted

        # Quick stats
        stats = {'Test': 1}
        formatted = dashboard_generator._format_quick_stats(stats)
        assert '| Folder | Count |' in formatted


class TestDashboardPerformance:
    """Tests for dashboard generation performance."""

    def test_generation_under_5_seconds(
        self,
        dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that dashboard generation completes quickly with many files."""
        import time

        # Create 100 files
        for i in range(100):
            _create_task_in_folder(
                vault_manager,
                'Inbox',
                f'FILE_test_{i}.md',
            )

        start = time.time()
        dashboard_generator.generate_content()
        duration = time.time() - start

        assert duration < 5.0, f'Generation took {duration:.2f}s, expected < 5s'
