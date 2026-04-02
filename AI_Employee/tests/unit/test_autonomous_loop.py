"""Tests for the AutonomousLoop class.

Tests the Ralph Wiggum loop pattern for autonomous multi-step
task completion.
"""

from unittest.mock import Mock

from ai_employee.reasoning.skills.autonomous_loop import AutonomousLoop


class MockLoopableSkill:
    """Mock skill implementing LoopableSkill protocol."""

    def __init__(
        self,
        complete_after: int = 3,
        can_continue_result: bool = True,
    ) -> None:
        """Initialize mock skill.

        Args:
            complete_after: Number of steps before is_complete returns True.
            can_continue_result: What can_continue should return.
        """
        self._complete_after = complete_after
        self._can_continue_result = can_continue_result
        self._step_count = 0
        self._complete = False

        # Track method calls
        self.get_loop_state_calls: list[tuple[object, ...]] = []
        self.parse_decision_calls: list[tuple[object, ...]] = []
        self.execute_action_calls: list[tuple[object, ...]] = []
        self.is_complete_calls: list[tuple[object, ...]] = []
        self.can_continue_calls: list[tuple[object, ...]] = []
        self.mark_complete_calls: list[tuple[object, ...]] = []

    def get_loop_state(self, plan: object) -> str:
        """Return mock state."""
        self.get_loop_state_calls.append((plan,))
        return f'Mock state (step {self._step_count})'

    def parse_decision(self, response: str) -> tuple[str, str]:
        """Parse mock response."""
        self.parse_decision_calls.append((response,))
        if 'finish' in response.lower():
            return ('FINISH', '')
        return ('SEARCH', f'query_{self._step_count}')

    def execute_action(self, action: str, target: str, plan: object) -> str | None:
        """Execute mock action."""
        self._step_count += 1
        self.execute_action_calls.append((action, target, plan))
        if self._step_count >= self._complete_after:
            self._complete = True
        return f'Result for {action}: {target}'

    def is_complete(self, plan: object) -> bool:
        """Check if complete."""
        self.is_complete_calls.append((plan,))
        return self._complete

    def can_continue(self, plan: object) -> bool:
        """Check if can continue."""
        self.can_continue_calls.append((plan,))
        return self._can_continue_result and not self._complete

    def mark_complete(self, plan: object) -> None:
        """Mark as complete."""
        self._complete = True
        self.mark_complete_calls.append((plan,))


class MockLLMInterface:
    """Mock LLM interface."""

    def __init__(self, responses: list[str] | None = None) -> None:
        """Initialize mock LLM.

        Args:
            responses: List of responses to return in order.
        """
        self._responses = responses or ['SEARCH query', 'FINISH']
        self._call_count = 0
        self.calls: list[tuple[object, ...]] = []

    def generate(self, prompt: str) -> str:
        """Return mock response."""
        self.calls.append((prompt,))
        if self._call_count < len(self._responses):
            response = self._responses[self._call_count]
        else:
            response = 'FINISH'
        self._call_count += 1
        return response


class MockPlan:
    """Mock plan object."""

    def __init__(self) -> None:
        """Initialize mock plan."""
        self.steps: list[str] = []
        self.complete = False


class TestAutonomousLoop:
    """Tests for AutonomousLoop class."""

    def test_run_until_done_completes_after_skill_signals_complete(self) -> None:
        """Test that run_until_done stops when skill signals is_complete."""
        skill = MockLoopableSkill(complete_after=2)
        llm = MockLLMInterface(responses=['SEARCH query1', 'SEARCH query2'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=10)

        plan = MockPlan()
        result = loop.run_until_done(plan, 'Template: {state}')

        # Should have stopped because skill signaled complete
        assert skill.is_complete(result)
        assert len(skill.execute_action_calls) == 2

    def test_run_until_done_stops_at_max_steps(self) -> None:
        """Test that run_until_done stops at max_steps_per_invocation."""
        skill = MockLoopableSkill(complete_after=100)  # Never complete
        llm = MockLLMInterface(responses=['SEARCH query'] * 100)
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=3)

        plan = MockPlan()
        result = loop.run_until_done(plan, 'Template: {state}')

        # Should have stopped at max steps
        assert len(skill.execute_action_calls) == 3
        assert not skill.is_complete(result)

    def test_run_until_done_handles_llm_failure_gracefully(self) -> None:
        """Test that run_until_done handles LLM failure gracefully."""
        skill = MockLoopableSkill()
        llm = Mock()
        llm.generate = Mock(side_effect=Exception('LLM error'))
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=5)

        plan = MockPlan()
        result = loop.run_until_done(plan, 'Template: {state}')

        # Should have marked complete on error
        assert skill.is_complete(result)
        assert len(skill.mark_complete_calls) == 1

    def test_run_until_done_handles_action_failure_gracefully(self) -> None:
        """Test that run_until_done handles action execution failure gracefully."""
        skill = MockLoopableSkill()
        skill.execute_action = Mock(side_effect=Exception('Action failed'))
        llm = MockLLMInterface(responses=['SEARCH query'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=5)

        plan = MockPlan()
        result = loop.run_until_done(plan, 'Template: {state}')

        # Should have marked complete on error
        assert skill.is_complete(result)
        assert len(skill.mark_complete_calls) == 1

    def test_step_once_performs_exactly_one_iteration(self) -> None:
        """Test that step_once performs exactly one iteration."""
        skill = MockLoopableSkill(complete_after=100)
        llm = MockLLMInterface(responses=['SEARCH query1', 'SEARCH query2', 'SEARCH query3'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=10)

        plan = MockPlan()

        # Call step_once multiple times
        loop.step_once(plan, 'Template: {state}')
        assert len(skill.execute_action_calls) == 1

        loop.step_once(plan, 'Template: {state}')
        assert len(skill.execute_action_calls) == 2

        loop.step_once(plan, 'Template: {state}')
        assert len(skill.execute_action_calls) == 3

    def test_step_once_skips_if_complete(self) -> None:
        """Test that step_once skips if already complete."""
        skill = MockLoopableSkill(complete_after=1)
        llm = MockLLMInterface(responses=['SEARCH query'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm)

        plan = MockPlan()

        # First step should execute
        loop.step_once(plan, 'Template: {state}')
        assert len(skill.execute_action_calls) == 1

        # Second step should be skipped (already complete)
        loop.step_once(plan, 'Template: {state}')
        assert len(skill.execute_action_calls) == 1  # Still 1

    def test_step_once_skips_if_cannot_continue(self) -> None:
        """Test that step_once skips if cannot continue."""
        skill = MockLoopableSkill(can_continue_result=False)
        llm = MockLLMInterface(responses=['SEARCH query'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm)

        plan = MockPlan()
        loop.step_once(plan, 'Template: {state}')

        # Should have marked complete without executing
        assert len(skill.execute_action_calls) == 0
        assert len(skill.mark_complete_calls) == 1

    def test_llm_finish_command_marks_complete(self) -> None:
        """Test that FINISH command from LLM marks task complete."""
        skill = MockLoopableSkill(complete_after=100)
        llm = MockLLMInterface(responses=['FINISH'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm)

        plan = MockPlan()
        result = loop.run_until_done(plan, 'Template: {state}')

        # Should be complete due to FINISH command
        assert skill.is_complete(result)

    def test_prompt_template_substitution(self) -> None:
        """Test that state is substituted into prompt template."""
        skill = MockLoopableSkill()
        llm = MockLLMInterface(responses=['FINISH'])
        loop = AutonomousLoop(skill=skill, llm_interface=llm)

        plan = MockPlan()
        loop.run_until_done(plan, 'State: {state}')

        # Check that LLM was called with substituted prompt
        assert len(llm.calls) == 1
        prompt = llm.calls[0][0]
        assert 'Mock state' in prompt
        assert '{state}' not in prompt

    def test_repr(self) -> None:
        """Test string representation."""
        skill = MockLoopableSkill()
        llm = MockLLMInterface()
        loop = AutonomousLoop(skill=skill, llm_interface=llm, max_steps_per_invocation=7)

        assert 'max_steps=7' in repr(loop)
