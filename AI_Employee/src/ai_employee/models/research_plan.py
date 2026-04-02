"""Data model for research plans in the Gold tier.

This module defines the ResearchPlan dataclass representing the state
of a long-running research task. Research plans track the user's question,
progress, gathered information, and status through the research loop.

Research Lifecycle:
    researching → synthesizing → complete

Usage:
    >>> from ai_employee.models.research_plan import ResearchPlan
    >>>
    >>> # Create a research plan
    >>> plan = ResearchPlan(
    ...     request='What is SpaceX?',
    ...     status='researching',
    ... )
    >>>
    >>> # Add a step and finding
    >>> plan.add_step('SEARCH', 'SpaceX company')
    >>> plan.add_finding('SpaceX is a space exploration company founded by Elon Musk.')
    >>>
    >>> # Serialize to markdown
    >>> content = plan.to_markdown()
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, ClassVar, Literal


@dataclass
class ResearchPlan:
    """Represents the state of a research task.

    Research tasks are multi-step processes that require the AI to
    search, browse, and synthesize information. This model tracks
    the state of such research.

    Attributes:
        request: The user's original question or research topic.
        status: Current state of the research.
        steps_taken: List of actions performed during research.
        gathered_info: List of text snippets found during research.
        next_step: What the AI thinks it should do next.
        created: ISO-8601 UTC datetime when the plan was created.
        updated: ISO-8601 UTC datetime when the plan was last updated.
        plan_id: Optional unique identifier for the plan.
        max_steps: Maximum number of steps allowed (default 10).

    Example:
        >>> plan = ResearchPlan(
        ...     request='What is SpaceX?',
        ...     status='researching',
        ... )
        >>> plan.add_step('SEARCH', 'SpaceX company')
        >>> plan.add_finding('SpaceX is a space exploration company.')
        >>> plan.status
        'researching'
    """

    # Required fields
    request: str
    status: Literal['researching', 'synthesizing', 'complete'] = 'researching'

    # Optional fields with defaults
    steps_taken: list[str] = field(default_factory=list)
    gathered_info: list[str] = field(default_factory=list)
    next_step: str | None = None
    created: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    plan_id: str | None = None
    max_steps: int = 10

    # Class variables
    VALID_STATUSES: ClassVar[list[str]] = [
        'researching',
        'synthesizing',
        'complete',
    ]

    VALID_ACTIONS: ClassVar[list[str]] = [
        'SEARCH',
        'NAVIGATE',
        'FINISH',
    ]

    def add_step(self, action: str, target: str) -> None:
        """Record a step taken during research.

        Args:
            action: The action type (SEARCH, NAVIGATE, FINISH).
            target: The search query or URL.
        """
        step = f'{action}: {target}'
        self.steps_taken.append(step)
        self._touch()

    def add_finding(self, info: str) -> None:
        """Add a piece of gathered information.

        Args:
            info: Text snippet found during research.
        """
        self.gathered_info.append(info)
        self._touch()

    def set_next_step(self, action: str, target: str) -> None:
        """Set the next planned step.

        Args:
            action: The action type (SEARCH, NAVIGATE, FINISH).
            target: The search query or URL.
        """
        self.next_step = f'{action}: {target}'
        self._touch()

    def clear_next_step(self) -> None:
        """Clear the next planned step."""
        self.next_step = None
        self._touch()

    def mark_complete(self) -> None:
        """Mark the research as complete."""
        self.status = 'complete'
        self._touch()

    def mark_synthesizing(self) -> None:
        """Mark the research as synthesizing results."""
        self.status = 'synthesizing'
        self._touch()

    def is_complete(self) -> bool:
        """Check if research is complete.

        Returns:
            True if status is 'complete'.
        """
        return self.status == 'complete'

    def can_continue(self) -> bool:
        """Check if research can continue.

        Returns:
            True if not complete and under max steps.
        """
        return not self.is_complete() and len(self.steps_taken) < self.max_steps

    def _touch(self) -> None:
        """Update the updated timestamp."""
        self.updated = datetime.now(UTC).isoformat()

    def to_markdown(self) -> str:
        """Serialize the research plan to a Markdown string.

        Returns:
            A Markdown string with YAML frontmatter and body.

        Example:
            >>> plan = ResearchPlan(request='What is SpaceX?')
            >>> md = plan.to_markdown()
            >>> 'What is SpaceX?' in md
            True
        """
        # Build frontmatter
        frontmatter: dict[str, Any] = {
            'type': 'research_plan',
            'status': self.status,
            'created': self.created,
            'updated': self.updated,
        }
        if self.plan_id:
            frontmatter['plan_id'] = self.plan_id

        # Build YAML string
        yaml_lines = ['---']
        for key, value in frontmatter.items():
            yaml_lines.append(f'{key}: {value}')
        yaml_lines.append('---')

        # Build body
        body_lines = [
            '# Research Plan',
            '',
            '## Request',
            '',
            self.request,
            '',
            '## Status',
            '',
            f'**{self.status.title()}** ({len(self.steps_taken)} steps taken)',
            '',
        ]

        # Add steps taken
        if self.steps_taken:
            body_lines.extend(
                [
                    '## Steps Taken',
                    '',
                ]
            )
            for i, step in enumerate(self.steps_taken, 1):
                body_lines.append(f'{i}. {step}')
            body_lines.append('')

        # Add gathered info
        if self.gathered_info:
            body_lines.extend(
                [
                    '## Gathered Information',
                    '',
                ]
            )
            for i, info in enumerate(self.gathered_info, 1):
                body_lines.append(f'### Finding {i}')
                body_lines.append('')
                body_lines.append(info)
                body_lines.append('')

        # Add next step
        if self.next_step:
            body_lines.extend(
                [
                    '## Next Step',
                    '',
                    self.next_step,
                    '',
                ]
            )

        # Combine frontmatter and body
        return '\n'.join(yaml_lines) + '\n\n' + '\n'.join(body_lines)

    @classmethod
    def from_markdown(cls, content: str) -> ResearchPlan:
        """Parse a research plan from Markdown content.

        Args:
            content: Markdown string with YAML frontmatter.

        Returns:
            ResearchPlan instance.

        Raises:
            ValueError: If content cannot be parsed.

        Example:
            >>> content = '''---
            ... type: research_plan
            ... status: researching
            ... ---
            ...
            ... # Research Plan
            ...
            ... ## Request
            ...
            ... What is SpaceX?
            ... '''
            >>> plan = ResearchPlan.from_markdown(content)
            >>> plan.request
            'What is SpaceX?'
        """
        lines = content.split('\n')

        # Parse frontmatter
        if not lines or lines[0].strip() != '---':
            raise ValueError('Content must start with YAML frontmatter')

        frontmatter: dict[str, Any] = {}
        body_start = 0

        for i in range(1, len(lines)):
            if lines[i].strip() == '---':
                body_start = i + 1
                break
            if ':' in lines[i]:
                key, value = lines[i].split(':', 1)
                frontmatter[key.strip()] = value.strip()

        if body_start == 0:
            raise ValueError('No closing --- found in frontmatter')

        # Parse body
        body = '\n'.join(lines[body_start:])

        # Extract request
        request = ''
        request_section = body.find('## Request')
        if request_section != -1:
            after_request = body[request_section + len('## Request') :]
            # Find next section
            next_section = after_request.find('\n## ')
            if next_section != -1:
                request = after_request[:next_section].strip()
            else:
                request = after_request.strip()

        # Extract steps taken
        steps_taken: list[str] = []
        steps_section = body.find('## Steps Taken')
        if steps_section != -1:
            after_steps = body[steps_section + len('## Steps Taken') :]
            next_section = after_steps.find('\n## ')
            steps_text = after_steps[:next_section] if next_section != -1 else after_steps
            for line in steps_text.split('\n'):
                line = line.strip()
                if line and line[0].isdigit() and '. ' in line:
                    # Parse numbered list item
                    step = line.split('. ', 1)[-1]
                    steps_taken.append(step)

        # Extract gathered info
        gathered_info: list[str] = []
        info_section = body.find('## Gathered Information')
        if info_section != -1:
            after_info = body[info_section + len('## Gathered Information') :]
            next_section = after_info.find('\n## ')
            info_text = after_info[:next_section] if next_section != -1 else after_info
            # Split by ### Finding
            findings = info_text.split('### Finding')
            for finding in findings[1:]:  # Skip first empty split
                cleaned = finding.strip()
                # Remove leading number
                if cleaned and cleaned[0].isdigit():
                    cleaned = cleaned.lstrip('0123456789').strip()
                if cleaned:
                    gathered_info.append(cleaned)

        # Extract next step
        next_step: str | None = None
        next_section = body.find('## Next Step')
        if next_section != -1:
            after_next = body[next_section + len('## Next Step') :]
            end = after_next.find('\n## ')
            next_step = after_next[:end].strip() if end != -1 else after_next.strip()
            if not next_step:
                next_step = None

        return cls(
            request=request,
            status=frontmatter.get('status', 'researching'),
            steps_taken=steps_taken,
            gathered_info=gathered_info,
            next_step=next_step,
            created=frontmatter.get('created', ''),
            updated=frontmatter.get('updated', ''),
            plan_id=frontmatter.get('plan_id'),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the research plan to a dictionary.

        Returns:
            Dictionary representation of the plan.
        """
        return {
            'request': self.request,
            'status': self.status,
            'steps_taken': self.steps_taken,
            'gathered_info': self.gathered_info,
            'next_step': self.next_step,
            'created': self.created,
            'updated': self.updated,
            'plan_id': self.plan_id,
            'max_steps': self.max_steps,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResearchPlan:
        """Create a research plan from a dictionary.

        Args:
            data: Dictionary with plan data.

        Returns:
            ResearchPlan instance.
        """
        return cls(
            request=data.get('request', ''),
            status=data.get('status', 'researching'),
            steps_taken=data.get('steps_taken', []),
            gathered_info=data.get('gathered_info', []),
            next_step=data.get('next_step'),
            created=data.get('created', ''),
            updated=data.get('updated', ''),
            plan_id=data.get('plan_id'),
            max_steps=data.get('max_steps', 10),
        )

    def validate(self) -> list[str]:
        """Validate the research plan fields.

        Returns:
            List of validation error messages. Empty if valid.
        """
        errors: list[str] = []

        if not self.request:
            errors.append('Request cannot be empty')

        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}')

        if self.max_steps < 1:
            errors.append('max_steps must be at least 1')

        return errors

    def __repr__(self) -> str:
        """String representation of the research plan.

        Returns:
            A concise string representation.
        """
        return (
            f'ResearchPlan(request={self.request!r}, '
            f'status={self.status!r}, '
            f'steps={len(self.steps_taken)})'
        )
