"""Gold tier integration test for the Research workflow.

This test verifies the complete Gold tier research pipeline:
1. REQUEST_research_*.md in /Inbox triggers plan creation
2. Research plan is created in /Plans
3. Each cycle steps the plan (Search -> Navigate -> Finish)
4. When complete, REPORT_*.md is generated in /Done

The test uses mocked LLM and MCP clients to avoid real external calls.
"""

from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.models.research_plan import ResearchPlan
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.orchestrator.research_handler import ResearchHandler
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.reasoning.skills.researcher import ResearchSkill
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


class MockLLMInterface:
    """Mock LLM that simulates a research workflow."""

    def __init__(self, responses: list[str]) -> None:
        """Initialize with a list of responses.

        Args:
            responses: List of responses to return in order.
        """
        self.responses = responses
        self.call_count = 0

    def generate(self, prompt: str) -> str:
        """Return the next response in the sequence.

        Args:
            prompt: The prompt (ignored).

        Returns:
            The next response from the list.
        """
        if self.call_count < len(self.responses):
            response = self.responses[self.call_count]
            self.call_count += 1
            return response
        return 'FINISH'


class TestGoldResearch:
    """Integration tests for the Gold tier research pipeline."""

    @pytest.fixture
    def vault_manager(self, tmp_path: Path) -> VaultManager:
        """Create a VaultManager with a temporary vault."""
        vm = VaultManager(vault_path=tmp_path)
        vm.create_structure()
        # Create Done/plans subfolder for archiving
        (tmp_path / 'Done' / 'plans').mkdir(parents=True, exist_ok=True)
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
            approval_requests=[],
            duration_ms=100,
        )
        return mock

    @pytest.fixture
    def mock_mcp_client(self) -> Mock:
        """Create a mocked MCP client for research tools."""
        mock = Mock()
        mock.call_tool.return_value = {
            'text': '{"results": [{"title": "Mars Weather", "snippet": "Cold and dusty"}]}',
        }
        return mock

    def test_research_handler_creates_plan_from_request(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that research requests create plans."""
        # Create mock LLM
        mock_llm = MockLLMInterface(['FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a research request
        request_content = generate_frontmatter(
            {'type': 'research', 'created': '2026-01-07T10:00:00Z', 'status': 'pending'},
            '# Research Request\n\n## Question\n\nWhat is the weather on Mars?\n',
        )
        vault_manager.write_task_file('REQUEST_research_mars.md', request_content, 'Inbox')

        # Process inbox
        count = handler.process_inbox()

        assert count == 1

        # Verify plan was created
        plan_files = list(vault_manager.scan_folder('Plans'))
        plan_names = [f.name for f in plan_files]
        assert any('RESEARCH_PLAN_mars' in name for name in plan_names)

    def test_research_handler_steps_plan(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that process_active_plans steps each plan."""
        # Create mock LLM that does SEARCH then FINISH
        mock_llm = MockLLMInterface(['SEARCH "Mars weather"', 'FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a plan directly
        plan = ResearchPlan(
            request='What is the weather on Mars?',
            status='researching',
            plan_id='mars',
        )
        vault_manager.write_task_file('RESEARCH_PLAN_mars.md', plan.to_markdown(), 'Plans')

        # Step the plan
        count = handler.process_active_plans()

        assert count == 1

        # Verify plan was updated
        content = vault_manager.read_task_file('RESEARCH_PLAN_mars.md', 'Plans')
        updated_plan = ResearchPlan.from_markdown(content)

        assert len(updated_plan.steps_taken) == 1
        assert 'SEARCH' in updated_plan.steps_taken[0]

    def test_research_handler_generates_report(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that completed plans generate reports."""
        # Create mock LLM that finishes immediately
        mock_llm = MockLLMInterface(['FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a plan that's one step away from complete
        plan = ResearchPlan(
            request='What is the weather on Mars?',
            status='researching',
            plan_id='mars',
        )
        plan.add_step('SEARCH', 'Mars weather')
        plan.add_finding('Mars is cold and dusty with temperatures around -60°C.')
        vault_manager.write_task_file('RESEARCH_PLAN_mars.md', plan.to_markdown(), 'Plans')

        # Step the plan (should finish and generate report)
        count = handler.process_active_plans()

        assert count == 1

        # Verify report was created in Done
        done_files = list(vault_manager.scan_folder('Done'))
        report_names = [f.name for f in done_files]
        assert any('REPORT_mars' in name for name in report_names)

        # Verify plan was archived
        archived_plans = list((vault_manager.vault_path / 'Done' / 'plans').glob('*.md'))
        assert any('RESEARCH_PLAN_mars' in p.name for p in archived_plans)

    def test_full_research_workflow_2_steps(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
        mock_claude: ClaudeInterface,
    ) -> None:
        """Test the full research workflow with 2 steps (Search -> Finish).

        This test simulates:
        1. Drop REQUEST_research_mars.md in Inbox
        2. First cycle: Creates plan AND performs SEARCH
        3. Second cycle: Performs FINISH and generates report
        """
        # Create mock LLM that does SEARCH then FINISH
        mock_llm = MockLLMInterface(['SEARCH "Mars weather"', 'FINISH'])

        # Create research skill and handler
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )
        research_handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create orchestrator components
        approval_handler = ApprovalHandler(vault_manager, log_writer)
        action_executor = ActionExecutor(vault_manager, log_writer)

        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=log_writer,
            claude_interface=mock_claude,
            approval_handler=approval_handler,
            action_executor=action_executor,
            research_handler=research_handler,
        )

        # Step 1: Create research request in Inbox
        request_content = generate_frontmatter(
            {'type': 'research', 'created': '2026-01-07T10:00:00Z', 'status': 'pending'},
            '# Research Request\n\n## Question\n\nWhat is the weather on Mars?\n',
        )
        vault_manager.write_task_file('REQUEST_research_mars.md', request_content, 'Inbox')

        # Step 2: Run first cycle - creates plan AND performs SEARCH
        results = orchestrator.run_single_cycle()

        # Both research_inbox and research_plans run in the same cycle
        assert results.get('research_inbox', 0) == 1
        assert results.get('research_plans', 0) == 1

        # Verify plan exists and has one step (SEARCH)
        content = vault_manager.read_task_file('RESEARCH_PLAN_mars.md', 'Plans')
        plan = ResearchPlan.from_markdown(content)
        assert len(plan.steps_taken) == 1
        assert 'SEARCH' in plan.steps_taken[0]

        # Step 3: Run second cycle - performs FINISH and generates report
        results = orchestrator.run_single_cycle()

        assert results.get('research_plans', 0) == 1

        # Verify report was created
        done_files = list(vault_manager.scan_folder('Done'))
        report_names = [f.name for f in done_files]
        assert any('REPORT_mars' in name for name in report_names)

        # Verify plan is archived
        archived_plans = list((vault_manager.vault_path / 'Done' / 'plans').glob('*.md'))
        assert len(archived_plans) > 0

        # Cleanup
        action_executor.shutdown()

    def test_multiple_research_requests(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test handling multiple concurrent research requests."""
        # Create mock LLM that finishes immediately
        mock_llm = MockLLMInterface(['FINISH', 'FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create two research requests
        for topic in ['mars', 'venus']:
            request_content = generate_frontmatter(
                {'type': 'research', 'created': '2026-01-07T10:00:00Z', 'status': 'pending'},
                f'# Research Request\n\n## Question\n\nWhat is the weather on {topic.title()}?\n',
            )
            vault_manager.write_task_file(
                f'REQUEST_research_{topic}.md',
                request_content,
                'Inbox',
            )

        # Process inbox
        count = handler.process_inbox()

        assert count == 2

        # Verify both plans were created
        plan_files = list(vault_manager.scan_folder('Plans'))
        plan_names = [f.name for f in plan_files]
        assert any('RESEARCH_PLAN_mars' in name for name in plan_names)
        assert any('RESEARCH_PLAN_venus' in name for name in plan_names)


class TestResearchHandlerEdgeCases:
    """Edge case tests for ResearchHandler."""

    @pytest.fixture
    def vault_manager(self, tmp_path: Path) -> VaultManager:
        """Create a VaultManager with a temporary vault."""
        vm = VaultManager(vault_path=tmp_path)
        vm.create_structure()
        (tmp_path / 'Done' / 'plans').mkdir(parents=True, exist_ok=True)
        return vm

    def test_empty_inbox_returns_zero(self, vault_manager: VaultManager) -> None:
        """Test that empty Inbox returns 0."""
        mock_llm = MockLLMInterface(['FINISH'])
        mock_mcp = Mock()

        skill = ResearchSkill(mcp_client=mock_mcp, llm_interface=mock_llm)
        handler = ResearchHandler(vault_manager=vault_manager, research_skill=skill)

        count = handler.process_inbox()
        assert count == 0

    def test_non_research_files_ignored(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that non-research files in Inbox are ignored."""
        mock_llm = MockLLMInterface(['FINISH'])
        mock_mcp = Mock()

        skill = ResearchSkill(mcp_client=mock_mcp, llm_interface=mock_llm)
        handler = ResearchHandler(vault_manager=vault_manager, research_skill=skill)

        # Create a non-research file
        vault_manager.write_task_file(
            'EMAIL_test.md',
            generate_frontmatter({'type': 'email'}, '# Email\n'),
            'Inbox',
        )

        count = handler.process_inbox()
        assert count == 0

    def test_plan_without_question_skipped(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that requests without a question are skipped."""
        mock_llm = MockLLMInterface(['FINISH'])
        mock_mcp = Mock()

        skill = ResearchSkill(mcp_client=mock_mcp, llm_interface=mock_llm)
        handler = ResearchHandler(vault_manager=vault_manager, research_skill=skill)

        # Create a request without a question
        vault_manager.write_task_file(
            'REQUEST_research_empty.md',
            generate_frontmatter({'type': 'research'}, '# Empty\n'),
            'Inbox',
        )

        count = handler.process_inbox()
        assert count == 0

    def test_completed_plan_skipped(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that completed plans are skipped during processing."""
        mock_llm = MockLLMInterface(['FINISH'])
        mock_mcp = Mock()

        skill = ResearchSkill(mcp_client=mock_mcp, llm_interface=mock_llm)
        handler = ResearchHandler(vault_manager=vault_manager, research_skill=skill)

        # Create a completed plan
        plan = ResearchPlan(request='Test?', status='complete')
        vault_manager.write_task_file(
            'RESEARCH_PLAN_test.md',
            plan.to_markdown(),
            'Plans',
        )

        count = handler.process_active_plans()
        assert count == 0  # Should skip completed plans
