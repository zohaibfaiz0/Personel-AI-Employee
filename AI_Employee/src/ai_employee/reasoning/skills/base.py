"""Base protocol for agent skills.

This module defines the AgentSkill Protocol that all skills must implement.
Skills are specialized capabilities that the AI can use to perform
specific types of tasks.

Protocol Usage:
    Any class with the required properties and methods can be used
    as an AgentSkill. This enables duck typing for skill implementations.

Attributes:
    name: Unique identifier for the skill.
    description: Human-readable description of what the skill does.

Methods:
    can_handle(task_type: str) -> bool: Check if this skill handles the task type.
"""

from typing import Protocol


class AgentSkill(Protocol):
    """Protocol for agent skills.

    Skills are specialized capabilities that the AI can use to perform
    specific types of tasks. Each skill must implement this protocol.

    The skill registry uses duck typing to discover and register skills.
    Any object with the required attributes can be registered.

    Attributes:
        name: Unique identifier for the skill (e.g., 'research', 'linkedin_poster').
        description: Human-readable description of the skill's purpose.

    Methods:
        can_handle(task_type: str) -> bool:
            Check if this skill can handle the given task type.

    Example:
        >>> class MySkill:
        ...     @property
        ...     def name(self) -> str:
        ...         return 'my_skill'
        ...
        ...     @property
        ...     def description(self) -> str:
        ...         return 'Does something useful'
        ...
        ...     def can_handle(self, task_type: str) -> bool:
        ...         return task_type == 'my_task'
        ...
        >>> skill = MySkill()
        >>> skill.can_handle('my_task')
        True
    """

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            Skill name string.
        """
        ...

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        ...

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Args:
            task_type: The type of task to check.

        Returns:
            True if this skill can handle the task type.
        """
        ...
