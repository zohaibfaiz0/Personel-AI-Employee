"""LinkedIn poster skill for generating social media content.

This module implements the LinkedInPosterSkill class that generates
LinkedIn post content using the LLM. It reads company context from
the vault and produces professional, engaging posts.

Usage:
    >>> from ai_employee.reasoning.skills.linkedin_poster import LinkedInPosterSkill
    >>>
    >>> skill = LinkedInPosterSkill(llm_interface, vault_manager)
    >>> if skill.can_handle('linkedin_post'):
    ...     result = skill.generate_post(context='Focus on AI trends')
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for LinkedIn post generation
LINKEDIN_PROMPT_TEMPLATE = """You are a professional LinkedIn content creator. Create an engaging LinkedIn post based on the company context and optional guidance.

## Company Handbook
{handbook}

## Business Goals
{goals}

## Additional Context
{context}

## Requirements
- Write a professional LinkedIn post (150-300 words)
- Include a clear call-to-action or thought-provoking question
- Use 3-5 relevant hashtags at the end
- Keep the tone authentic and valuable
- Avoid overly promotional language
- Focus on providing value to the reader

## Output Format
Output ONLY the LinkedIn post content, nothing else. Do not include any explanation or meta-commentary."""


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


class LinkedInPosterSkill:
    """Skill for generating LinkedIn post content.

    Reads company handbook and business goals from the vault,
    then uses the LLM to generate professional LinkedIn posts.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading context.

    Example:
        >>> skill = LinkedInPosterSkill(llm_interface, vault_manager)
        >>> skill.can_handle('linkedin_post')
        True
        >>> result = skill.generate_post()
        >>> result['generated']
        'true'
    """

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
    ) -> None:
        """Initialize the LinkedInPosterSkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading company context.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        logger.info('LinkedInPosterSkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'linkedin_poster'
        """
        return 'linkedin_poster'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Generates professional LinkedIn post content using company context and LLM'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'linkedin_post' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'linkedin_post' task type.
        """
        return task_type == 'linkedin_post'

    def generate_post(self, context: str = '') -> dict[str, Any]:
        """Generate a LinkedIn post using the LLM.

        Reads company handbook and business goals from the vault,
        builds a prompt, and calls the LLM to generate content.

        Args:
            context: Optional additional context or guidance for the post.

        Returns:
            Dict with keys:
            - 'content': The generated post content (empty string on failure)
            - 'visibility': 'PUBLIC' (default visibility)
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        try:
            # Read company context from vault
            handbook = self._vault_manager.read_company_handbook()
            goals = self._vault_manager.read_business_goals()

            # Build the prompt
            prompt = LINKEDIN_PROMPT_TEMPLATE.format(
                handbook=handbook,
                goals=goals,
                context=context if context else 'No additional context provided.',
            )

            logger.debug(
                'Generating LinkedIn post with context: %s', context[:100] if context else 'none'
            )

            # Call the LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for LinkedIn post')
                return {
                    'content': '',
                    'visibility': 'PUBLIC',
                    'generated': 'false',
                    'error': 'LLM returned empty response',
                }

            # Return successful result
            logger.info('Successfully generated LinkedIn post (%d chars)', len(response))
            return {
                'content': response.strip(),
                'visibility': 'PUBLIC',
                'generated': 'true',
            }

        except Exception as e:
            logger.error('Failed to generate LinkedIn post: %s', e)
            return {
                'content': '',
                'visibility': 'PUBLIC',
                'generated': 'false',
                'error': str(e),
            }

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'LinkedInPosterSkill()'
