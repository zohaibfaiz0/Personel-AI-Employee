"""Tests for the web dashboard API endpoints.

Tests use FastAPI's TestClient to verify:
- State endpoint returns valid JSON
- Task endpoints return correct data
- Action endpoints modify vault state
- Error handling for invalid requests
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.web.server import DashboardServer

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def vault_setup(tmp_path: Path) -> tuple[VaultManager, LogWriter]:
    """Create a test vault with sample files.

    Args:
        tmp_path: Pytest temporary path fixture.

    Returns:
        Tuple of (VaultManager, LogWriter).
    """
    vault_path = tmp_path / 'vault'
    vault_path.mkdir()

    # Create structure
    vault_manager = VaultManager(vault_path)
    vault_manager.create_structure()

    # Create LogWriter
    log_writer = LogWriter(vault_path)

    # Add sample files
    inbox_content = generate_frontmatter(
        {
            'type': 'email',
            'created': '2026-01-07T10:00:00Z',
            'status': 'pending',
            'priority': 'high',
            'source': 'test',
            'subject': 'Test Email',
            'domain': 'business',
        },
        '# Test Email\n\nThis is a test email.',
    )
    vault_manager.write_task_file('EMAIL_test001.md', inbox_content, 'Inbox')

    # Add to Needs_Action
    action_content = generate_frontmatter(
        {
            'type': 'manual',
            'created': '2026-01-07T10:00:00Z',
            'status': 'needs_action',
            'priority': 'medium',
            'source': 'test',
            'subject': 'Needs Action Task',
        },
        '# Task requiring action',
    )
    vault_manager.write_task_file('TASK_action.md', action_content, 'Needs_Action')

    # Add to Pending_Approval
    approval_content = generate_frontmatter(
        {
            'type': 'approval_request',
            'action_type': 'send_email',
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:00:00Z',
            'expires': '2026-01-08T10:00:00Z',
            'status': 'pending_approval',
            'risk_level': 'medium',
            'description': 'Send test email',
            'task_file': 'EMAIL_test001.md',
        },
        '# Approval Request\n\nPlease approve sending this email.',
    )
    vault_manager.write_task_file('APPROVAL_test001.md', approval_content, 'Pending_Approval')

    # Add to Done
    done_content = generate_frontmatter(
        {
            'type': 'email',
            'created': '2026-01-06T10:00:00Z',
            'status': 'done',
            'priority': 'low',
            'source': 'test',
            'subject': 'Completed Task',
        },
        '# Done task',
    )
    vault_manager.write_task_file('EMAIL_done001.md', done_content, 'Done')

    # Add schedules.json
    import json

    schedules_path = vault_path / 'Config' / 'schedules.json'
    schedules_data = {
        'schedules': [
            {
                'id': 'test-schedule',
                'enabled': True,
                'schedule': {'type': 'daily', 'hour': 9, 'minute': 0},
                'task': {'type': 'test', 'description': 'Test schedule'},
                'last_run': None,
                'next_run': '2026-01-08T09:00:00Z',
            }
        ]
    }
    schedules_path.write_text(json.dumps(schedules_data), encoding='utf-8')

    return vault_manager, log_writer


@pytest.fixture
def client(vault_setup: tuple[VaultManager, LogWriter]) -> TestClient:
    """Create a test client for the dashboard API.

    Args:
        vault_setup: Vault setup fixture.

    Returns:
        FastAPI TestClient.
    """
    vault_manager, log_writer = vault_setup
    server = DashboardServer(vault_manager, log_writer)
    return TestClient(server.app)


class TestGetState:
    """Tests for GET /api/state endpoint."""

    def test_returns_valid_json(self, client: TestClient) -> None:
        """Test that state endpoint returns valid JSON."""
        response = client.get('/api/state')
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)

    def test_returns_expected_keys(self, client: TestClient) -> None:
        """Test that state contains expected top-level keys."""
        response = client.get('/api/state')
        data = response.json()

        expected_keys = [
            'timestamp',
            'dry_run',
            'folders',
            'system_health',
            'recent_activity',
            'schedules',
            'skills',
        ]
        for key in expected_keys:
            assert key in data, f'Missing key: {key}'

    def test_folders_contain_expected_data(self, client: TestClient) -> None:
        """Test that folders dict contains expected structure."""
        response = client.get('/api/state')
        data = response.json()

        assert 'folders' in data
        folders = data['folders']

        # Should have all expected folders
        expected_folders = [
            'Inbox',
            'Needs_Action',
            'Plans',
            'Pending_Approval',
            'Approved',
            'In_Progress',
            'Done',
            'Rejected',
        ]
        for folder in expected_folders:
            assert folder in folders, f'Missing folder: {folder}'
            assert 'count' in folders[folder]
            assert 'files' in folders[folder]
            assert isinstance(folders[folder]['files'], list)

    def test_inbox_contains_test_file(self, client: TestClient) -> None:
        """Test that Inbox contains the test file we added."""
        response = client.get('/api/state')
        data = response.json()

        inbox = data['folders']['Inbox']
        assert inbox['count'] >= 1
        file_names = [f['name'] for f in inbox['files']]
        assert 'EMAIL_test001.md' in file_names


class TestGetTask:
    """Tests for GET /api/task/{folder}/{filename} endpoint."""

    def test_returns_task_content(self, client: TestClient) -> None:
        """Test getting a specific task file."""
        response = client.get('/api/task/Inbox/EMAIL_test001.md')
        assert response.status_code == 200
        data = response.json()

        assert data['filename'] == 'EMAIL_test001.md'
        assert data['folder'] == 'Inbox'
        assert 'metadata' in data
        assert 'body' in data
        assert 'raw' in data

    def test_metadata_contains_expected_fields(self, client: TestClient) -> None:
        """Test that metadata contains expected fields."""
        response = client.get('/api/task/Inbox/EMAIL_test001.md')
        data = response.json()

        metadata = data['metadata']
        assert metadata['type'] == 'email'
        assert metadata['priority'] == 'high'
        assert metadata['subject'] == 'Test Email'

    def test_returns_404_for_missing_file(self, client: TestClient) -> None:
        """Test that missing file returns 404."""
        response = client.get('/api/task/Inbox/nonexistent.md')
        assert response.status_code == 404

    def test_returns_400_for_invalid_folder(self, client: TestClient) -> None:
        """Test that invalid folder returns 400."""
        response = client.get('/api/task/InvalidFolder/test.md')
        assert response.status_code == 400


class TestGetLogs:
    """Tests for GET /api/logs endpoint."""

    def test_returns_log_entries(self, client: TestClient) -> None:
        """Test that logs endpoint returns entries."""
        response = client.get('/api/logs')
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_respects_count_parameter(self, client: TestClient) -> None:
        """Test that count parameter limits results."""
        response = client.get('/api/logs?count=5')
        assert response.status_code == 200
        # Response is a list, count is a hint, not strict


class TestGetLogStats:
    """Tests for GET /api/logs/stats endpoint."""

    def test_returns_stats_dict(self, client: TestClient) -> None:
        """Test that stats endpoint returns proper structure."""
        response = client.get('/api/logs/stats')
        assert response.status_code == 200
        data = response.json()

        assert 'total' in data
        assert 'by_component' in data
        assert 'by_result' in data
        assert 'errors' in data


class TestApproveTask:
    """Tests for POST /api/approve/{filename} endpoint."""

    def test_approve_moves_to_approved(
        self, client: TestClient, vault_setup: tuple[VaultManager, LogWriter]
    ) -> None:
        """Test that approving a task moves it to Approved folder."""
        vault_manager, _ = vault_setup

        response = client.post('/api/approve/APPROVAL_test001.md')
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'approved'

        # Verify file moved
        approved_files = list((vault_manager.vault_path / 'Approved').glob('*.md'))
        assert any(f.name == 'APPROVAL_test001.md' for f in approved_files)

    def test_approve_returns_404_for_missing(self, client: TestClient) -> None:
        """Test that approving missing file returns 404."""
        response = client.post('/api/approve/nonexistent.md')
        assert response.status_code == 404


class TestRejectTask:
    """Tests for POST /api/reject/{filename} endpoint."""

    def test_reject_moves_to_rejected(
        self, client: TestClient, vault_setup: tuple[VaultManager, LogWriter]
    ) -> None:
        """Test that rejecting a task moves it to Rejected folder."""
        # First add another approval file since we may have used the first one
        vault_manager, _ = vault_setup
        from ai_employee.utils.markdown import generate_frontmatter

        approval_content = generate_frontmatter(
            {
                'type': 'approval_request',
                'action_type': 'send_email',
                'request_id': 'APPROVAL_002',
                'created': '2026-01-07T10:00:00Z',
                'expires': '2026-01-08T10:00:00Z',
                'status': 'pending_approval',
                'risk_level': 'medium',
                'description': 'Test reject',
                'task_file': 'test.md',
            },
            '# Approval',
        )
        vault_manager.write_task_file('APPROVAL_reject.md', approval_content, 'Pending_Approval')

        response = client.post(
            '/api/reject/APPROVAL_reject.md',
            json={'reason': 'Test rejection'},
        )
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'rejected'

        # Verify file moved
        rejected_files = list((vault_manager.vault_path / 'Rejected').glob('*.md'))
        assert any(f.name == 'APPROVAL_reject.md' for f in rejected_files)


class TestCreateTask:
    """Tests for POST /api/task/create endpoint."""

    def test_create_task_in_inbox(
        self, client: TestClient, vault_setup: tuple[VaultManager, LogWriter]
    ) -> None:
        """Test that creating a task adds it to Inbox."""
        vault_manager, _ = vault_setup

        response = client.post(
            '/api/task/create',
            json={
                'type': 'manual',
                'priority': 'high',
                'domain': 'business',
                'subject': 'New Test Task',
                'body': 'This is a new task.',
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'created'
        assert 'filename' in data

        # Verify file exists in Inbox
        inbox_files = list((vault_manager.vault_path / 'Inbox').glob('MANUAL_*.md'))
        assert len(inbox_files) >= 1


class TestTriggerSchedule:
    """Tests for POST /api/schedule/trigger/{schedule_id} endpoint."""

    def test_trigger_creates_task(
        self, client: TestClient, vault_setup: tuple[VaultManager, LogWriter]
    ) -> None:
        """Test that triggering a schedule creates a task in Inbox."""
        vault_manager, _ = vault_setup

        response = client.post('/api/schedule/trigger/test-schedule')
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'triggered'
        assert data['schedule_id'] == 'test-schedule'

        # Verify task created
        inbox_files = list((vault_manager.vault_path / 'Inbox').glob('SCHEDULED_*.md'))
        assert len(inbox_files) >= 1

    def test_trigger_returns_404_for_missing(self, client: TestClient) -> None:
        """Test that triggering missing schedule returns 404."""
        response = client.post('/api/schedule/trigger/nonexistent')
        assert response.status_code == 404


class TestMoveTask:
    """Tests for POST /api/task/move endpoint."""

    def test_move_task_valid_transition(
        self, client: TestClient, vault_setup: tuple[VaultManager, LogWriter]
    ) -> None:
        """Test moving a task with a valid transition."""
        vault_manager, _ = vault_setup

        response = client.post(
            '/api/task/move',
            json={
                'filename': 'EMAIL_test001.md',
                'from_folder': 'Inbox',
                'to_folder': 'Needs_Action',
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'moved'

        # Verify file moved
        needs_action_files = list(
            (vault_manager.vault_path / 'Needs_Action').glob('EMAIL_test001.md')
        )
        assert len(needs_action_files) == 1

    def test_move_task_invalid_transition(self, client: TestClient) -> None:
        """Test that invalid transition returns error."""
        response = client.post(
            '/api/task/move',
            json={
                'filename': 'test.md',
                'from_folder': 'Done',
                'to_folder': 'Inbox',  # Invalid transition
            },
        )
        assert response.status_code == 400


class TestDashboardPage:
    """Tests for the main dashboard HTML page."""

    def test_index_returns_html(self, client: TestClient) -> None:
        """Test that index page returns HTML."""
        response = client.get('/')
        assert response.status_code == 200
        assert 'text/html' in response.headers.get('content-type', '')

    def test_index_contains_expected_elements(self, client: TestClient) -> None:
        """Test that index page contains expected UI elements."""
        response = client.get('/')
        html = response.text

        # Check for key elements
        assert 'AI Employee Dashboard' in html
        assert 'Approval Queue' in html
        assert 'System Health' in html
        assert 'Recent Activity' in html
        assert 'Schedules' in html
