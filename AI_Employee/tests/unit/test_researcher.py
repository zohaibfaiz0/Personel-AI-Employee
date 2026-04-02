"""Tests for ResearchSkill and ResearchPlan models."""

import json
from unittest.mock import MagicMock

import pytest

from ai_employee.models.research_plan import ResearchPlan
from ai_employee.reasoning.skills.researcher import ResearchSkill


class TestResearchPlan:
    """Tests for ResearchPlan dataclass."""

    def test_create_minimal_plan(self) -> None:
        """Test creating a plan with minimal fields."""
        plan = ResearchPlan(request='What is SpaceX?')
        assert plan.request == 'What is SpaceX?'
        assert plan.status == 'researching'
        assert plan.steps_taken == []
        assert plan.gathered_info == []
        assert plan.next_step is None

    def test_add_step(self) -> None:
        """Test adding a step to the plan."""
        plan = ResearchPlan(request='Test')
        plan.add_step('SEARCH', 'test query')
        assert len(plan.steps_taken) == 1
        assert 'SEARCH: test query' in plan.steps_taken[0]

    def test_add_finding(self) -> None:
        """Test adding a finding to the plan."""
        plan = ResearchPlan(request='Test')
        plan.add_finding('Test information found')
        assert len(plan.gathered_info) == 1
        assert plan.gathered_info[0] == 'Test information found'

    def test_set_next_step(self) -> None:
        """Test setting the next step."""
        plan = ResearchPlan(request='Test')
        plan.set_next_step('NAVIGATE', 'https://example.com')
        assert plan.next_step == 'NAVIGATE: https://example.com'

    def test_mark_complete(self) -> None:
        """Test marking plan as complete."""
        plan = ResearchPlan(request='Test')
        plan.mark_complete()
        assert plan.status == 'complete'
        assert plan.is_complete() is True

    def test_mark_synthesizing(self) -> None:
        """Test marking plan as synthesizing."""
        plan = ResearchPlan(request='Test')
        plan.mark_synthesizing()
        assert plan.status == 'synthesizing'

    def test_can_continue(self) -> None:
        """Test can_continue logic."""
        plan = ResearchPlan(request='Test', max_steps=2)
        assert plan.can_continue() is True

        plan.add_step('SEARCH', 'query1')
        assert plan.can_continue() is True

        plan.add_step('SEARCH', 'query2')
        assert plan.can_continue() is False  # Hit max_steps

    def test_can_continue_complete(self) -> None:
        """Test can_continue returns False when complete."""
        plan = ResearchPlan(request='Test')
        plan.mark_complete()
        assert plan.can_continue() is False

    def test_to_markdown(self) -> None:
        """Test serializing plan to markdown."""
        plan = ResearchPlan(
            request='What is SpaceX?',
            status='researching',
        )
        plan.add_step('SEARCH', 'SpaceX')
        plan.add_finding('SpaceX is a space company')

        md = plan.to_markdown()
        assert 'What is SpaceX?' in md
        assert 'researching' in md
        assert 'SEARCH: SpaceX' in md
        assert 'SpaceX is a space company' in md

    def test_from_markdown(self) -> None:
        """Test parsing plan from markdown."""
        content = """---
type: research_plan
status: researching
created: 2026-01-07T10:00:00Z
updated: 2026-01-07T10:00:00Z
---

# Research Plan

## Request

What is SpaceX?

## Steps Taken

1. SEARCH: SpaceX

## Gathered Information

### Finding 1

SpaceX is a space company.

## Next Step

NAVIGATE: https://spacex.com
"""
        plan = ResearchPlan.from_markdown(content)
        assert plan.request == 'What is SpaceX?'
        assert plan.status == 'researching'
        assert len(plan.steps_taken) == 1
        assert 'SEARCH: SpaceX' in plan.steps_taken[0]
        assert len(plan.gathered_info) == 1
        assert 'space company' in plan.gathered_info[0]
        assert 'NAVIGATE' in (plan.next_step or '')

    def test_to_dict_and_from_dict(self) -> None:
        """Test dictionary serialization roundtrip."""
        original = ResearchPlan(
            request='Test question',
            status='researching',
            steps_taken=['SEARCH: test'],
            gathered_info=['Found info'],
            next_step='FINISH: ',
            max_steps=5,
        )
        data = original.to_dict()
        restored = ResearchPlan.from_dict(data)

        assert restored.request == original.request
        assert restored.status == original.status
        assert restored.steps_taken == original.steps_taken
        assert restored.gathered_info == original.gathered_info
        assert restored.next_step == original.next_step
        assert restored.max_steps == original.max_steps

    def test_validate_valid(self) -> None:
        """Test validation passes for valid plan."""
        plan = ResearchPlan(request='Test question')
        errors = plan.validate()
        assert errors == []

    def test_validate_empty_request(self) -> None:
        """Test validation fails for empty request."""
        plan = ResearchPlan(request='')
        errors = plan.validate()
        assert any('request' in e.lower() for e in errors)

    def test_validate_invalid_status(self) -> None:
        """Test validation fails for invalid status."""
        plan = ResearchPlan(request='Test', status='invalid')  # type: ignore[arg-type]
        errors = plan.validate()
        assert any('status' in e.lower() for e in errors)


class TestResearchSkill:
    """Tests for ResearchSkill class."""

    @pytest.fixture
    def mock_mcp_client(self) -> MagicMock:
        """Create a mock MCP client."""
        client = MagicMock()
        # Default: return mock search results
        client.call_tool.return_value = {
            'text': json.dumps(
                {
                    'status': 'success',
                    'results': [
                        {'title': 'SpaceX', 'snippet': 'Space exploration company'},
                        {'title': 'Elon Musk', 'snippet': 'Founder of SpaceX'},
                    ],
                }
            ),
        }
        return client

    @pytest.fixture
    def mock_llm(self) -> MagicMock:
        """Create a mock LLM interface."""
        llm = MagicMock()
        return llm

    @pytest.fixture
    def skill(self, mock_mcp_client: MagicMock, mock_llm: MagicMock) -> ResearchSkill:
        """Create a ResearchSkill instance."""
        return ResearchSkill(mock_mcp_client, mock_llm)

    def test_skill_initialization(
        self,
        mock_mcp_client: MagicMock,
        mock_llm: MagicMock,
    ) -> None:
        """Test skill initializes correctly."""
        skill = ResearchSkill(mock_mcp_client, mock_llm)
        assert skill.mcp_client is mock_mcp_client
        assert skill.llm_interface is mock_llm

    def test_step_search(
        self,
        skill: ResearchSkill,
        mock_llm: MagicMock,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Test step executes SEARCH action."""
        plan = ResearchPlan(request='What is SpaceX?')
        mock_llm.generate.return_value = 'SEARCH "SpaceX"'

        updated = skill.step(plan)

        assert len(updated.steps_taken) == 1
        assert 'SEARCH' in updated.steps_taken[0]
        assert len(updated.gathered_info) >= 1
        mock_mcp_client.call_tool.assert_called_once()

    def test_step_navigate(
        self,
        skill: ResearchSkill,
        mock_llm: MagicMock,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Test step executes NAVIGATE action."""
        plan = ResearchPlan(request='What is SpaceX?')
        mock_llm.generate.return_value = 'NAVIGATE "https://spacex.com"'

        # Set up navigate response
        mock_mcp_client.call_tool.return_value = {
            'text': json.dumps(
                {
                    'status': 'success',
                    'title': 'SpaceX',
                    'content': 'SpaceX is a space exploration company.',
                }
            ),
        }

        updated = skill.step(plan)

        assert len(updated.steps_taken) == 1
        assert 'NAVIGATE' in updated.steps_taken[0]
        assert len(updated.gathered_info) >= 1

    def test_step_finish(
        self,
        skill: ResearchSkill,
        mock_llm: MagicMock,
        mock_mcp_client: MagicMock,
    ) -> None:
        """Test step executes FINISH action."""
        plan = ResearchPlan(request='What is SpaceX?')
        mock_llm.generate.return_value = 'FINISH'

        updated = skill.step(plan)

        assert updated.status == 'complete'
        assert updated.is_complete() is True
        # MCP client should not be called for FINISH
        mock_mcp_client.call_tool.assert_not_called()

    def test_step_already_complete(self, skill: ResearchSkill) -> None:
        """Test step returns unchanged if plan is complete."""
        plan = ResearchPlan(request='Test')
        plan.mark_complete()

        updated = skill.step(plan)

        assert updated.is_complete() is True
        assert len(updated.steps_taken) == 0

    def test_step_max_steps_reached(self, skill: ResearchSkill) -> None:
        """Test step marks complete when max steps reached."""
        plan = ResearchPlan(request='Test', max_steps=1)
        plan.add_step('SEARCH', 'query')  # Already at max

        updated = skill.step(plan)

        assert updated.is_complete() is True

    def test_analyze_state(
        self,
        skill: ResearchSkill,
        mock_llm: MagicMock,
    ) -> None:
        """Test analyze_state returns action without executing."""
        plan = ResearchPlan(request='What is SpaceX?')
        mock_llm.generate.return_value = 'SEARCH "SpaceX"'

        action, target = skill.analyze_state(plan)

        assert action == 'SEARCH'
        assert target == 'SpaceX'
        assert len(plan.steps_taken) == 0  # Not executed

    def test_parse_response_search(self, skill: ResearchSkill) -> None:
        """Test parsing SEARCH response."""
        action, target = skill._parse_response('SEARCH "test query"')
        assert action == 'SEARCH'
        assert target == 'test query'

    def test_parse_response_navigate(self, skill: ResearchSkill) -> None:
        """Test parsing NAVIGATE response."""
        action, target = skill._parse_response('NAVIGATE "https://example.com"')
        assert action == 'NAVIGATE'
        assert target == 'https://example.com'

    def test_parse_response_finish(self, skill: ResearchSkill) -> None:
        """Test parsing FINISH response."""
        action, target = skill._parse_response('FINISH')
        assert action == 'FINISH'
        assert target == ''

    def test_parse_response_case_insensitive(self, skill: ResearchSkill) -> None:
        """Test parsing is case insensitive."""
        action, target = skill._parse_response('search "test"')
        assert action == 'SEARCH'
        assert target == 'test'

    def test_parse_response_single_quotes(self, skill: ResearchSkill) -> None:
        """Test parsing with single quotes."""
        action, target = skill._parse_response("SEARCH 'test query'")
        assert action == 'SEARCH'
        assert target == 'test query'

    def test_parse_response_fallback(self, skill: ResearchSkill) -> None:
        """Test fallback parsing for unrecognized response."""
        action, _target = skill._parse_response('Some random text')
        # Should fallback to SEARCH with the text as query
        assert action == 'SEARCH'

    def test_build_prompt_includes_request(self, skill: ResearchSkill) -> None:
        """Test prompt includes the request."""
        plan = ResearchPlan(request='What is SpaceX?')
        prompt = skill._build_prompt(plan)
        assert 'What is SpaceX?' in prompt

    def test_build_prompt_includes_gathered_info(self, skill: ResearchSkill) -> None:
        """Test prompt includes gathered info."""
        plan = ResearchPlan(request='Test')
        plan.add_finding('SpaceX is a space company')
        prompt = skill._build_prompt(plan)
        assert 'SpaceX is a space company' in prompt

    def test_build_prompt_includes_steps(self, skill: ResearchSkill) -> None:
        """Test prompt includes steps taken."""
        plan = ResearchPlan(request='Test')
        plan.add_step('SEARCH', 'query')
        prompt = skill._build_prompt(plan)
        assert 'SEARCH: query' in prompt

    def test_llm_failure_marks_complete(
        self,
        skill: ResearchSkill,
        mock_llm: MagicMock,
    ) -> None:
        """Test LLM failure marks plan as complete."""
        plan = ResearchPlan(request='Test')
        mock_llm.generate.side_effect = Exception('LLM error')

        updated = skill.step(plan)

        assert updated.is_complete() is True


class TestResearchIntegration:
    """Integration tests for research workflow."""

    @pytest.fixture
    def mock_mcp_client(self) -> MagicMock:
        """Create a mock MCP client with realistic responses."""
        client = MagicMock()
        return client

    @pytest.fixture
    def mock_llm(self) -> MagicMock:
        """Create a mock LLM interface."""
        return MagicMock()

    def test_full_research_workflow(
        self,
        mock_mcp_client: MagicMock,
        mock_llm: MagicMock,
    ) -> None:
        """Test a complete research workflow with multiple steps."""
        skill = ResearchSkill(mock_mcp_client, mock_llm)
        plan = ResearchPlan(request='What is SpaceX?', max_steps=5)

        # Step 1: Search
        mock_llm.generate.return_value = 'SEARCH "SpaceX"'
        mock_mcp_client.call_tool.return_value = {
            'text': json.dumps(
                {
                    'results': [{'title': 'SpaceX', 'snippet': 'Space company'}],
                }
            ),
        }
        plan = skill.step(plan)
        assert len(plan.steps_taken) == 1
        assert plan.status == 'researching'

        # Step 2: Navigate
        mock_llm.generate.return_value = 'NAVIGATE "https://spacex.com"'
        mock_mcp_client.call_tool.return_value = {
            'text': json.dumps(
                {
                    'title': 'SpaceX',
                    'content': 'SpaceX designs and builds rockets.',
                }
            ),
        }
        plan = skill.step(plan)
        assert len(plan.steps_taken) == 2
        assert len(plan.gathered_info) >= 2

        # Step 3: Finish
        mock_llm.generate.return_value = 'FINISH'
        plan = skill.step(plan)
        assert plan.is_complete() is True
        assert len(plan.steps_taken) == 3

    def test_plan_transitions_from_empty_to_complete(
        self,
        mock_mcp_client: MagicMock,
        mock_llm: MagicMock,
    ) -> None:
        """Test plan state transitions correctly."""
        skill = ResearchSkill(mock_mcp_client, mock_llm)
        plan = ResearchPlan(request='Test')

        # Initially empty
        assert len(plan.steps_taken) == 0
        assert len(plan.gathered_info) == 0
        assert plan.status == 'researching'

        # After search step
        mock_llm.generate.return_value = 'SEARCH "test"'
        mock_mcp_client.call_tool.return_value = {
            'text': json.dumps({'results': [{'snippet': 'Found info'}]}),
        }
        plan = skill.step(plan)
        assert len(plan.steps_taken) == 1
        assert len(plan.gathered_info) >= 1
        assert plan.status == 'researching'

        # After finish step
        mock_llm.generate.return_value = 'FINISH'
        plan = skill.step(plan)
        assert plan.status == 'complete'
