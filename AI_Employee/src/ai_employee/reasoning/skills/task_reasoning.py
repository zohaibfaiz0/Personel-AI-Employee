"""Task reasoning skill for general task analysis.

This module implements the TaskReasoningSkill class that wraps
ClaudeInterface.reason_about_task() to provide a skill-based
interface for general task analysis.

The skill handles all task types EXCEPT 'research', which is
handled by the specialized ResearchSkill.

Usage:
    >>> from ai_employee.reasoning.skills.task_reasoning import TaskReasoningSkill
    >>>
    >>> skill = TaskReasoningSkill(claude_interface)
    >>> if skill.can_handle('email'):
    ...     result = skill.analyze(task_content, 'email')
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult

logger = logging.getLogger(__name__)


class TaskReasoningSkill:
    """Skill for analyzing general tasks using Claude.

    This skill wraps ClaudeInterface.reason_about_task() to provide
    a standardized skill interface. It handles all task types except
    'research', which has a dedicated ResearchSkill.

    Attributes:
        _claude_interface: ClaudeInterface for LLM calls.

    Example:
        >>> skill = TaskReasoningSkill(claude_interface)
        >>> skill.can_handle('email')
        True
        >>> skill.can_handle('research')
        False
    """

    def __init__(self, claude_interface: ClaudeInterface) -> None:
        """Initialize the TaskReasoningSkill.

        Args:
            claude_interface: ClaudeInterface instance for LLM calls.
        """
        self._claude_interface = claude_interface
        logger.info('TaskReasoningSkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'task_reasoning'
        """
        return 'task_reasoning'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Analyzes general tasks and provides structured reasoning using Claude'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Handles all task types EXCEPT 'research'.

        Args:
            task_type: The type of task to check.

        Returns:
            True for all types except 'research'.
        """
        return task_type != 'research'

    def analyze(
        self, task_content: str, task_type: str, domain: str | None = None
    ) -> ReasoningResult:
        """Analyze a task and return structured reasoning.

        Delegates to ClaudeInterface.reason_about_task().

        Args:
            task_content: Full Markdown content of the task file.
            task_type: Type of task ('email', 'file', etc.).
            domain: Optional domain ('personal', 'business', or None for both).

        Returns:
            ReasoningResult with analysis, priority, actions, and approvals.
        """
        logger.debug('Analyzing task of type: %s, domain: %s', task_type, domain)
        return self._claude_interface.reason_about_task(task_content, task_type, domain)

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'TaskReasoningSkill()'
