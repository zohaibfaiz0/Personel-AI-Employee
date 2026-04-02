"""Generic autonomous agent loop — the Ralph Wiggum Pattern.

This module implements a reusable autonomous agent loop that can perform
multi-step task completion without human intervention between steps.

The "Ralph Wiggum" pattern (named after the Simpsons character who keeps
going regardless of obstacles) implements:
    observe state → reason about next action → execute action → observe result → repeat

The loop continues until:
    - The task is complete (skill signals is_complete)
    - The skill signals it cannot continue (can_continue returns False)
    - Maximum steps per invocation is reached
    - An error occurs (graceful degradation)

Usage:
    >>> from ai_employee.reasoning.skills.autonomous_loop import AutonomousLoop
    >>> from ai_employee.reasoning.skills.researcher import ResearchSkill
    >>>
    >>> # Create loop wrapping a skill
    >>> loop = AutonomousLoop(skill=research_skill, llm_interface=claude)
    >>>
    >>> # Run until done (multi-step in single invocation)
    >>> plan = loop.run_until_done(plan, prompt_template)
    >>>
    >>> # Or step once (for orchestrator-driven pattern)
    >>> plan = loop.step_once(plan, prompt_template)
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)


class LoopableSkill(Protocol):
    """Protocol for skills that can be driven by AutonomousLoop.

    Any skill implementing these methods can be used with the
    autonomous loop pattern. The loop calls these methods to
    observe state, get decisions, execute actions, and check completion.

    Methods:
        get_loop_state: Return a text summary of current state for LLM.
        parse_decision: Parse LLM response into (action, target).
        execute_action: Execute one action, return result or None.
        is_complete: Check if the task is done.
        can_continue: Check if more steps are allowed.
        mark_complete: Mark the task as complete.
    """

    def get_loop_state(self, plan: Any) -> str:
        """Return a text summary of the current state for the LLM.

        Args:
            plan: The current plan/task state object.

        Returns:
            A formatted string describing the current state.
        """
        ...

    def parse_decision(self, response: str) -> tuple[str, str]:
        """Parse the LLM response into an action and target.

        Args:
            response: The LLM's response text.

        Returns:
            Tuple of (action, target). Action is a command string,
            target is the parameter (query, URL, etc.).
        """
        ...

    def execute_action(self, action: str, target: str, plan: Any) -> str | None:
        """Execute one action and return the result.

        Args:
            action: The action type (e.g., 'SEARCH', 'NAVIGATE').
            target: The action target (query, URL, etc.).
            plan: The current plan/task state object.

        Returns:
            Result string from the action, or None if failed.
        """
        ...

    def is_complete(self, plan: Any) -> bool:
        """Check if the task is complete.

        Args:
            plan: The current plan/task state object.

        Returns:
            True if the task is complete.
        """
        ...

    def can_continue(self, plan: Any) -> bool:
        """Check if the task can continue (not complete, under max steps).

        Args:
            plan: The current plan/task state object.

        Returns:
            True if more steps can be taken.
        """
        ...

    def mark_complete(self, plan: Any) -> None:
        """Mark the task as complete.

        Args:
            plan: The current plan/task state object.
        """
        ...


class LLMInterface(Protocol):
    """Protocol for LLM interface objects.

    Any object with a `generate(prompt: str) -> str` method
    can be used as the LLM interface.
    """

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM.

        Args:
            prompt: The prompt to send to the LLM.

        Returns:
            The LLM's response text.
        """
        ...


class AutonomousLoop:
    """Generic Ralph Wiggum loop for autonomous multi-step task completion.

    This class implements the autonomous agent pattern where the AI
    observes its current state, reasons about the next action, executes
    that action, observes the result, and repeats until done.

    The loop is designed to be generic and work with any skill that
    implements the LoopableSkill protocol.

    Attributes:
        skill: The skill to drive through the loop.
        llm_interface: Interface for calling the LLM.
        max_steps_per_invocation: Maximum steps to take in one run_until_done().

    Example:
        >>> loop = AutonomousLoop(skill, llm_interface, max_steps=5)
        >>> plan = loop.run_until_done(plan, template)
        >>> plan.is_complete()
        True
    """

    def __init__(
        self,
        skill: LoopableSkill,
        llm_interface: LLMInterface,
        max_steps_per_invocation: int = 5,
    ) -> None:
        """Initialize the AutonomousLoop.

        Args:
            skill: A skill implementing LoopableSkill protocol.
            llm_interface: Interface for LLM calls.
            max_steps_per_invocation: Maximum steps in one run_until_done call.
        """
        self._skill = skill
        self._llm_interface = llm_interface
        self._max_steps = max_steps_per_invocation

        logger.info(
            'AutonomousLoop initialized (max_steps=%d)',
            max_steps_per_invocation,
        )

    def run_until_done(self, plan: Any, prompt_template: str) -> Any:
        """Run the loop until complete or max steps reached.

        This is the main entry point for autonomous multi-step execution.
        The loop continues until:
        - The skill signals is_complete
        - The skill signals cannot continue
        - Max steps per invocation is reached
        - An error occurs

        Args:
            plan: The current plan/task state object.
            prompt_template: Template string with {state} placeholder.

        Returns:
            The updated plan after loop completion.
        """
        steps_taken = 0

        while steps_taken < self._max_steps:
            # Check if already complete
            if self._skill.is_complete(plan):
                logger.info('Task already complete, stopping loop')
                return plan

            # Check if can continue
            if not self._skill.can_continue(plan):
                logger.info('Task cannot continue, marking complete')
                self._skill.mark_complete(plan)
                return plan

            # Perform one step
            try:
                plan = self._step_once_internal(plan, prompt_template)
                steps_taken += 1
                logger.debug('Completed step %d', steps_taken)
            except Exception as e:
                logger.error('Step failed, stopping loop: %s', e)
                self._skill.mark_complete(plan)
                return plan

        logger.info(
            'Reached max steps (%d) in single invocation',
            self._max_steps,
        )
        return plan

    def step_once(self, plan: Any, prompt_template: str) -> Any:
        """Execute exactly one iteration of the loop.

        This is for the orchestrator-driven pattern where the orchestrator
        calls step_once() each cycle rather than running autonomously.

        Args:
            plan: The current plan/task state object.
            prompt_template: Template string with {state} placeholder.

        Returns:
            The updated plan after one step.
        """
        # Check if already complete
        if self._skill.is_complete(plan):
            logger.debug('Task already complete, skipping step')
            return plan

        # Check if can continue
        if not self._skill.can_continue(plan):
            logger.debug('Task cannot continue, marking complete')
            self._skill.mark_complete(plan)
            return plan

        return self._step_once_internal(plan, prompt_template)

    def _step_once_internal(self, plan: Any, prompt_template: str) -> Any:
        """Internal implementation of a single step.

        Args:
            plan: The current plan/task state object.
            prompt_template: Template string with {state} placeholder.

        Returns:
            The updated plan after one step.
        """
        # 1. Observe state
        state = self._skill.get_loop_state(plan)

        # 2. Build prompt
        prompt = prompt_template.replace('{state}', state)

        # 3. Get LLM decision
        try:
            response = self._llm_interface.generate(prompt)
            logger.debug('LLM response: %s', response[:100])
        except Exception as e:
            logger.error('LLM call failed: %s', e)
            raise

        # 4. Parse decision
        action, target = self._skill.parse_decision(response)
        logger.info('Decision: %s %s', action, target[:50] if target else '')

        # 5. Execute action (unless FINISH)
        if action.upper() == 'FINISH':
            logger.info('LLM signaled FINISH, marking complete')
            self._skill.mark_complete(plan)
        else:
            try:
                result = self._skill.execute_action(action, target, plan)
                if result:
                    logger.debug('Action result: %s', result[:100])
            except Exception as e:
                logger.error('Action execution failed: %s', e)
                # Don't mark complete on action failure - let skill decide
                raise

        return plan

    def __repr__(self) -> str:
        """String representation of the loop.

        Returns:
            A concise string representation.
        """
        return f'AutonomousLoop(max_steps={self._max_steps})'
