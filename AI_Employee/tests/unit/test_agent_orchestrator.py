"""Tests for orchestrator agent awareness.

Tests that the orchestrator correctly respects agent mode
and only processes tasks it owns.
"""

from unittest.mock import MagicMock

import pytest

from ai_employee.agent_config import CLOUD, LOCAL, AgentConfig
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


class TestOrchestratorAgentAwareness:
    """Tests for orchestrator agent mode behavior."""

    @pytest.fixture
    def cloud_config(self) -> AgentConfig:
        """Create a cloud agent config."""
        return AgentConfig(
            agent_mode=CLOUD,
            agent_id='cloud-test',
            can_execute=False,
            can_draft=True,
            can_approve=False,
            owned_task_types=['email', 'research'],
            owned_domains=['business'],
        )

    @pytest.fixture
    def local_config(self) -> AgentConfig:
        """Create a local agent config."""
        return AgentConfig(
            agent_mode=LOCAL,
            agent_id='local-test',
            can_execute=True,
            can_draft=True,
            can_approve=True,
            owned_task_types=['email', 'research', 'manual', 'whatsapp'],
            owned_domains=['personal', 'business'],
        )

    def test_cloud_agent_skips_unowned_task_types(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
    ) -> None:
        """Test that cloud agent skips tasks not in owned_task_types."""
        # Create a task with a type not owned by cloud
        filename = 'manual_task.md'
        content = generate_frontmatter(
            {'type': 'manual', 'priority': 5},
            'Manual task that cloud should skip',
        )
        vault_manager.write_task_file(filename, content, 'Inbox')

        # Create orchestrator with cloud config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=cloud_config,
        )

        # Process inbox
        count = orchestrator._process_inbox()

        # Should not have moved the file
        assert count == 0
        assert (vault_manager.vault_path / 'Inbox' / filename).exists()
        assert not (vault_manager.vault_path / 'Needs_Action' / filename).exists()

    def test_cloud_agent_processes_owned_task_types(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
    ) -> None:
        """Test that cloud agent processes tasks in owned_task_types."""
        # Create a task with a type owned by cloud
        filename = 'email_task.md'
        content = generate_frontmatter(
            {'type': 'email', 'priority': 5},
            'Email task that cloud should process',
        )
        vault_manager.write_task_file(filename, content, 'Inbox')

        # Create orchestrator with cloud config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=cloud_config,
        )

        # Process inbox
        count = orchestrator._process_inbox()

        # Should have moved the file
        assert count == 1
        assert not (vault_manager.vault_path / 'Inbox' / filename).exists()
        assert (vault_manager.vault_path / 'Needs_Action' / filename).exists()

    def test_cloud_agent_skips_approved_actions(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
    ) -> None:
        """Test that cloud agent skips processing approved actions."""
        # Create an approved action
        filename = 'approved_action.md'
        content = generate_frontmatter(
            {'type': 'email', 'status': 'approved', 'priority': 5},
            'Approved action',
        )
        vault_manager.write_task_file(filename, content, 'Approved')

        mock_executor = MagicMock()

        # Create orchestrator with cloud config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=mock_executor,
            agent_config=cloud_config,
        )

        # Process approved
        count = orchestrator._process_approved()

        # Should not have executed
        assert count == 0
        mock_executor.execute.assert_not_called()

    def test_local_agent_processes_all_task_types(
        self,
        vault_manager: VaultManager,
        local_config: AgentConfig,
    ) -> None:
        """Test that local agent processes all task types."""
        # Create tasks with various types
        for task_type in ['email', 'manual', 'unknown_type']:
            filename = f'{task_type}_task.md'
            content = generate_frontmatter(
                {'type': task_type, 'priority': 5},
                f'{task_type} task',
            )
            vault_manager.write_task_file(filename, content, 'Inbox')

        # Create orchestrator with local config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=local_config,
        )

        # Process inbox
        count = orchestrator._process_inbox()

        # Should have moved all files (local handles all types)
        assert count == 3

    def test_local_agent_executes_approved_actions(
        self,
        vault_manager: VaultManager,
        local_config: AgentConfig,
    ) -> None:
        """Test that local agent executes approved actions."""
        # Create an approved action
        filename = 'approved_action.md'
        content = generate_frontmatter(
            {'type': 'email', 'status': 'approved', 'priority': 5},
            'Approved action',
        )
        vault_manager.write_task_file(filename, content, 'Approved')

        mock_executor = MagicMock()
        mock_executor.execute.return_value = True

        # Create orchestrator with local config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=mock_executor,
            agent_config=local_config,
        )

        # Process approved
        count = orchestrator._process_approved()

        # Should have executed
        assert count == 1
        mock_executor.execute.assert_called_once_with(filename)


class TestAgentIdInFrontmatter:
    """Tests that agent_id appears in created files."""

    @pytest.fixture
    def local_config(self) -> AgentConfig:
        """Create a local agent config."""
        return AgentConfig(
            agent_mode=LOCAL,
            agent_id='local-test-agent',
            can_execute=True,
            can_draft=True,
            can_approve=True,
            owned_task_types=['email', 'research', 'manual'],
            owned_domains=['personal', 'business'],
        )

    def test_plan_file_includes_agent_id(
        self,
        vault_manager: VaultManager,
        local_config: AgentConfig,
    ) -> None:
        """Test that plan files created by orchestrator include agent_id."""
        from datetime import UTC, datetime

        from ai_employee.utils.markdown import generate_frontmatter

        # Simulate what orchestrator does when creating a plan
        plan_filename = 'PLAN_test_task.md'
        plan_metadata = {
            'type': 'plan',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'planned',
            'source': 'claude',
            'task_file': 'test_task.md',
            'agent': local_config.agent_id,
        }
        plan_content = generate_frontmatter(
            plan_metadata,
            '### Analysis\n\nTest analysis\n',
        )

        vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

        # Verify agent_id is in frontmatter
        plan_path = vault_manager.vault_path / 'Plans' / plan_filename
        content = plan_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)

        assert metadata.get('agent') == 'local-test-agent'


class TestRecoverInProgressAgentAwareness:
    """Tests for _recover_in_progress with agent awareness."""

    @pytest.fixture
    def cloud_config(self) -> AgentConfig:
        """Create a cloud agent config."""
        return AgentConfig(
            agent_mode=CLOUD,
            agent_id='cloud-recovery-test',
            can_execute=False,
            can_draft=True,
            can_approve=False,
            owned_task_types=['email', 'research'],
            owned_domains=['business'],
        )

    @pytest.fixture
    def local_config(self) -> AgentConfig:
        """Create a local agent config."""
        return AgentConfig(
            agent_mode=LOCAL,
            agent_id='local-recovery-test',
            can_execute=True,
            can_draft=True,
            can_approve=True,
            owned_task_types=['email', 'research', 'manual'],
            owned_domains=['personal', 'business'],
        )

    def test_recover_only_own_agent_files(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
        local_config: AgentConfig,
    ) -> None:
        """Test that recovery only processes files owned by this agent."""
        # Create orphaned files with different agents
        cloud_file = 'cloud_orphan.md'
        local_file = 'local_orphan.md'

        cloud_content = generate_frontmatter(
            {'type': 'email', 'status': 'in_progress', 'agent': 'cloud-recovery-test'},
            'Cloud orphan',
        )
        local_content = generate_frontmatter(
            {'type': 'email', 'status': 'in_progress', 'agent': 'local-recovery-test'},
            'Local orphan',
        )

        # Write to agent-specific folders
        cloud_folder = vault_manager.vault_path / 'In_Progress' / 'cloud'
        cloud_folder.mkdir(parents=True, exist_ok=True)
        (cloud_folder / cloud_file).write_text(cloud_content, encoding='utf-8')

        local_folder = vault_manager.vault_path / 'In_Progress' / 'local'
        local_folder.mkdir(parents=True, exist_ok=True)
        (local_folder / local_file).write_text(local_content, encoding='utf-8')

        # Create local orchestrator
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=local_config,
        )

        # Recovery
        count = orchestrator._recover_in_progress()

        # Should only recover local file
        assert count == 1
        assert (vault_manager.vault_path / 'Needs_Action' / local_file).exists()
        assert not (vault_manager.vault_path / 'Needs_Action' / cloud_file).exists()

        # Cloud file should still exist
        assert (cloud_folder / cloud_file).exists()

    def test_recover_files_without_agent_field(
        self,
        vault_manager: VaultManager,
        local_config: AgentConfig,
    ) -> None:
        """Test that files without agent field are recovered (backward compat)."""
        # Create orphaned file without agent field
        orphan_file = 'legacy_orphan.md'
        content = generate_frontmatter(
            {'type': 'email', 'status': 'in_progress'},
            'Legacy orphan without agent field',
        )

        # Write to top-level In_Progress
        in_progress = vault_manager.vault_path / 'In_Progress'
        in_progress.mkdir(parents=True, exist_ok=True)
        (in_progress / orphan_file).write_text(content, encoding='utf-8')

        # Create orchestrator
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=local_config,
        )

        # Recovery
        count = orchestrator._recover_in_progress()

        # Should recover the legacy file
        assert count == 1
        assert (vault_manager.vault_path / 'Needs_Action' / orphan_file).exists()


class TestDomainFiltering:
    """Tests for domain-based task filtering."""

    @pytest.fixture
    def cloud_config(self) -> AgentConfig:
        """Create a cloud agent config (business domain only)."""
        return AgentConfig(
            agent_mode=CLOUD,
            agent_id='cloud-domain-test',
            can_execute=False,
            can_draft=True,
            can_approve=False,
            owned_task_types=['email'],
            owned_domains=['business'],
        )

    def test_cloud_skips_personal_domain(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
    ) -> None:
        """Test that cloud agent skips tasks in personal domain."""
        # Create task with personal domain
        filename = 'personal_task.md'
        content = generate_frontmatter(
            {'type': 'email', 'domain': 'personal', 'priority': 5},
            'Personal email task',
        )
        vault_manager.write_task_file(filename, content, 'Inbox')

        # Create orchestrator with cloud config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=cloud_config,
        )

        # Process inbox
        count = orchestrator._process_inbox()

        # Should not have moved the file
        assert count == 0

    def test_cloud_processes_business_domain(
        self,
        vault_manager: VaultManager,
        cloud_config: AgentConfig,
    ) -> None:
        """Test that cloud agent processes tasks in business domain."""
        # Create task with business domain
        filename = 'business_task.md'
        content = generate_frontmatter(
            {'type': 'email', 'domain': 'business', 'priority': 5},
            'Business email task',
        )
        vault_manager.write_task_file(filename, content, 'Inbox')

        # Create orchestrator with cloud config
        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=MagicMock(),
            claude_interface=MagicMock(),
            approval_handler=MagicMock(),
            action_executor=MagicMock(),
            agent_config=cloud_config,
        )

        # Process inbox
        count = orchestrator._process_inbox()

        # Should have moved the file
        assert count == 1
