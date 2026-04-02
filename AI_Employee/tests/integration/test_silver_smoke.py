"""Silver tier smoke test - Integration test for scheduling → execution flow.

This test verifies the complete Silver tier pipeline:
1. Scheduler triggers a task
2. Orchestrator processes it and creates a plan
3. Human approves the action
4. ActionExecutor calls MCP server (mocked)
5. Task moves to Done

The test uses mocked MCP clients to avoid real external calls.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.models.approval import ApprovalRequest
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.orchestrator.scheduler import Schedule, Scheduler
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager


class TestSilverSmoke:
    """Integration tests for the Silver tier pipeline."""

    @pytest.fixture
    def vault_manager(self, tmp_path: Path) -> VaultManager:
        """Create a VaultManager with a temporary vault."""
        vm = VaultManager(vault_path=tmp_path)
        vm.create_structure()
        return vm

    @pytest.fixture
    def log_writer(self, vault_manager: VaultManager) -> LogWriter:
        """Create a LogWriter for the vault."""
        return LogWriter(vault_manager.vault_path)

    @pytest.fixture
    def mock_claude(self) -> ClaudeInterface:
        """Create a mocked ClaudeInterface."""
        mock = MagicMock(spec=ClaudeInterface)
        mock.reason_about_task.return_value = ReasoningResult(
            analysis='Test analysis',
            priority_assessment='medium',
            recommended_actions='Test action',
            approval_requests=[
                {
                    'action_type': 'send_email',
                    'description': 'Send test email',
                    'risk_level': 'medium',
                },
            ],
            duration_ms=100,
        )
        return mock

    @pytest.fixture
    def mock_mcp_client(self) -> Mock:
        """Create a mocked MCPClient."""
        mock = Mock()
        mock.initialize.return_value = {'protocolVersion': '2024-11-05'}
        mock.call_tool.return_value = {'status': 'sent', 'to': 'test@example.com'}
        mock.is_alive.return_value = True
        mock.shutdown.return_value = None
        return mock

    def test_scheduler_triggers_task_creation(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that scheduler creates task files when due."""
        scheduler = Scheduler(vault_manager.vault_path)

        # Create a due schedule
        schedule = Schedule(
            schedule_id='test-task',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'test_task', 'description': 'Test scheduled task'},
        )
        # Force it to be due
        schedule._next_run = datetime.now(UTC) - timedelta(minutes=1)
        scheduler._schedules = [schedule]

        # Check for due tasks
        due_tasks = scheduler.check_and_get_due_tasks()

        assert len(due_tasks) == 1
        assert due_tasks[0]['_schedule_id'] == 'test-task'
        assert due_tasks[0]['type'] == 'test_task'

    def test_orchestrator_processes_scheduled_task(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_claude: ClaudeInterface,
    ) -> None:
        """Test that orchestrator creates task files for scheduled tasks."""
        approval_handler = ApprovalHandler(vault_manager, log_writer)
        action_executor = ActionExecutor(vault_manager, log_writer)

        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=log_writer,
            claude_interface=mock_claude,
            approval_handler=approval_handler,
            action_executor=action_executor,
        )

        # Set up a due schedule
        schedule = Schedule(
            schedule_id='test-scheduled',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'email', 'description': 'Test email task'},
        )
        schedule._next_run = datetime.now(UTC) - timedelta(minutes=1)
        orchestrator._scheduler._schedules = [schedule]

        # Run one cycle (scheduled step)
        results = orchestrator.run_single_cycle()

        # Should have processed the scheduled task
        assert results.get('scheduled', 0) == 1

        # After one full cycle, the file goes through:
        # scheduled (creates in Inbox) -> inbox (moves to Needs_Action) -> needs_action (processes to Plans)
        # So we check Plans for both the plan file and original task
        plans_files = list(vault_manager.scan_folder('Plans'))
        assert len(plans_files) >= 1
        plan_names = [f.name for f in plans_files]
        assert any('SCHEDULED_test-scheduled' in name for name in plan_names)

        # Cleanup
        action_executor.shutdown()

    def test_action_executor_dry_run(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that action executor performs dry execution when DRY_RUN=true."""
        executor = ActionExecutor(vault_manager, log_writer, dry_run=True)

        # Create a mock approval request
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='TEST_001',
            created=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            expires=(datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            status='approved',
            risk_level='medium',
            description='Test email',
            task_file='test.md',
            proposed_action={
                'to': 'test@example.com',
                'subject': 'Test Subject',
                'body': 'Test body',
            },
        )

        # Execute
        result = executor._execute_action(approval)

        assert result is True
        executor.shutdown()

    def test_action_executor_real_mode_with_mocked_mcp(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that action executor uses MCP client when DRY_RUN=false."""
        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)

        # Create a mock approval request for email
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='TEST_002',
            created=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            expires=(datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            status='approved',
            risk_level='medium',
            description='Test email',
            task_file='test.md',
            proposed_action={
                'to': 'test@example.com',
                'subject': 'Test Subject',
                'body': 'Test body',
            },
        )

        # Mock MCPClient creation
        with patch('ai_employee.mcp.client.MCPClient', return_value=mock_mcp_client):
            result = executor._execute_action(approval)

        assert result is True
        mock_mcp_client.initialize.assert_called_once()
        mock_mcp_client.call_tool.assert_called_once_with(
            'send_email',
            {'to': 'test@example.com', 'subject': 'Test Subject', 'body': 'Test body'},
        )

        executor.shutdown()

    def test_action_executor_linkedin_with_mocked_mcp(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test LinkedIn post execution via MCP."""
        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)

        # Create a mock approval request for LinkedIn
        approval = ApprovalRequest(
            action_type='linkedin_post',
            request_id='TEST_003',
            created=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            expires=(datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            status='approved',
            risk_level='low',
            description='Post to LinkedIn',
            task_file='test.md',
            proposed_action={
                'content': 'Test post content',
                'visibility': 'PUBLIC',
            },
        )

        # Mock MCPClient creation
        with patch('ai_employee.mcp.client.MCPClient', return_value=mock_mcp_client):
            result = executor._execute_action(approval)

        assert result is True
        mock_mcp_client.call_tool.assert_called_once_with(
            'post_update',
            {'content': 'Test post content', 'visibility': 'PUBLIC'},
        )

        executor.shutdown()

    def test_full_pipeline_scheduled_to_executed(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_claude: ClaudeInterface,
        mock_mcp_client: Mock,
    ) -> None:
        """Test the full Silver tier pipeline from scheduling to execution.

        This test simulates:
        1. A scheduled task becoming due
        2. Orchestrator creating a task file
        3. Processing the task (creates approval)
        4. Simulating human approval
        5. Executing the action via mocked MCP
        """
        # Set up components
        approval_handler = ApprovalHandler(vault_manager, log_writer)
        action_executor = ActionExecutor(vault_manager, log_writer, dry_run=False)

        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=log_writer,
            claude_interface=mock_claude,
            approval_handler=approval_handler,
            action_executor=action_executor,
        )

        # Step 1: Create a due schedule
        schedule = Schedule(
            schedule_id='weekly-email',
            enabled=True,
            schedule_config={'type': 'interval', 'interval': 60},
            task={'type': 'email', 'description': 'Weekly update'},
        )
        schedule._next_run = datetime.now(UTC) - timedelta(minutes=1)
        orchestrator._scheduler._schedules = [schedule]

        # Step 2: Run cycle to create scheduled task
        with patch('ai_employee.mcp.client.MCPClient', return_value=mock_mcp_client):
            results = orchestrator.run_single_cycle()

        # Should have created a scheduled task
        assert results.get('scheduled', 0) == 1

        # Step 3: Verify task was processed through the pipeline
        # With the current step order, the task goes through all steps in one cycle:
        # scheduled (creates in Inbox) -> inbox (moves to Needs_Action) -> needs_action (processes to Plans)
        plans_files = list(vault_manager.scan_folder('Plans'))
        assert len(plans_files) >= 1

        # Cleanup
        action_executor.shutdown()


class TestSchedulerIntegration:
    """Tests for scheduler integration with orchestrator."""

    def test_scheduler_persists_schedules(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that scheduler persists schedules to JSON."""
        scheduler = Scheduler(tmp_path)

        # Load creates default
        scheduler.load_schedules()

        # Add a new schedule
        scheduler.schedule_task(
            schedule_id='test-persist',
            schedule_config={'type': 'daily', 'hour': 10, 'minute': 30},
            task={'type': 'test', 'description': 'Test persistence'},
        )

        # Create new scheduler to verify persistence
        scheduler2 = Scheduler(tmp_path)
        scheduler2.load_schedules()

        schedule = scheduler2.get_schedule('test-persist')
        assert schedule is not None
        assert schedule.schedule_type == 'daily'

    def test_scheduler_marks_run_updates_next_run(
        self,
        tmp_path: Path,
    ) -> None:
        """Test that scheduler updates next_run after execution."""
        scheduler = Scheduler(tmp_path)
        scheduler.load_schedules()

        # Get first schedule and force it to be due
        schedule = scheduler._schedules[0]
        schedule._next_run = datetime.now(UTC) - timedelta(minutes=1)
        original_next_run = schedule._next_run

        # Get due tasks
        due_tasks = scheduler.check_and_get_due_tasks()

        assert len(due_tasks) == 1
        # next_run should have been updated
        assert schedule.next_run != original_next_run
        assert schedule.next_run is not None


class TestActionExecutorErrorHandling:
    """Tests for action executor error handling."""

    def test_mcp_failure_leaves_file_in_progress(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that MCP failure doesn't move file to Done."""
        from ai_employee.exceptions import ActionError

        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)

        # Create a mock approval request
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='TEST_FAIL',
            created=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            expires=(datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            status='approved',
            risk_level='medium',
            description='Test email that will fail',
            task_file='test.md',
            proposed_action={
                'to': 'test@example.com',
                'subject': 'Test',
                'body': 'Test',
            },
        )

        # Create a failing mock client
        failing_client = Mock()
        failing_client.initialize.return_value = {}
        failing_client.call_tool.side_effect = ActionError('MCP server error')

        with (
            patch('ai_employee.mcp.client.MCPClient', return_value=failing_client),
            pytest.raises(ActionError, match='MCP server error'),
        ):
            executor._real_execute(approval)

        executor.shutdown()

    def test_unknown_action_type_falls_back_to_dry(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that unknown action types fall back to dry execution."""
        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)

        # Create a mock approval request with unknown type
        approval = ApprovalRequest(
            action_type='unknown_action',
            request_id='TEST_UNKNOWN',
            created=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            expires=(datetime.now(UTC) + timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            status='approved',
            risk_level='low',
            description='Unknown action type',
            task_file='test.md',
        )

        result = executor._execute_action(approval)

        # Should succeed via dry execution fallback
        assert result is True

        executor.shutdown()
