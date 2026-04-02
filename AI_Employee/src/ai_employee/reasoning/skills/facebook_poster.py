"""Facebook poster skill for generating social media content.

This module implements the FacebookPosterSkill class that generates
Facebook post content using the LLM. It reads company context from
the vault and produces professional, engaging posts.

Usage:
    >>> from ai_employee.reasoning.skills.facebook_poster import FacebookPosterSkill
    >>>
    >>> skill = FacebookPosterSkill(llm_interface, vault_manager)
    >>> if skill.can_handle('facebook_post'):
    ...     result = skill.generate_post(context='Focus on AI trends')
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for Facebook post generation
FACEBOOK_PROMPT_TEMPLATE = """You are a social media expert crafting a Facebook post for a business page. Create an engaging post based on the company context and optional guidance.

## Company Handbook
{handbook}

## Business Goals
{goals}

## Additional Context
{context}

## Requirements
- Write a Facebook post (100-500 words)
- Professional but engaging tone
- Include a question to drive comments and engagement
- End with a clear call-to-action
- Use 2-3 relevant hashtags at the end
- Optional: Suggest an image topic in square brackets at the end (e.g., [Image: team working in modern office])
- Keep the tone authentic and valuable
- Avoid overly promotional language

## Output Format
Output ONLY the Facebook post content. If you want to suggest an image, add [Image: description] on a new line at the very end. Do not include any explanation or meta-commentary."""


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


class FacebookPosterSkill:
    """Skill for generating Facebook post content.

    Reads company handbook and business goals from the vault,
    then uses the LLM to generate professional Facebook posts
    that can include questions for engagement and image suggestions.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading context.

    Example:
        >>> skill = FacebookPosterSkill(llm_interface, vault_manager)
        >>> skill.can_handle('facebook_post')
        True
        >>> result = skill.generate_post()
        >>> result['generated']
        'true'
    """

    # Image suggestion pattern
    IMAGE_PATTERN = re.compile(r'\[Image:\s*([^\]]+)\]')

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
    ) -> None:
        """Initialize the FacebookPosterSkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading company context.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        logger.info('FacebookPosterSkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'facebook_poster'
        """
        return 'facebook_poster'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return (
            'Generates engaging Facebook post content (100-500 words) using company context and LLM'
        )

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'facebook_post' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'facebook_post' task type.
        """
        return task_type == 'facebook_post'

    def generate_post(self, context: str = '') -> dict[str, Any]:
        """Generate a Facebook post using the LLM.

        Reads company handbook and business goals from the vault,
        builds a prompt, and calls the LLM to generate content.
        Extracts any image suggestion from the response.

        Args:
            context: Optional additional context or guidance for the post.

        Returns:
            Dict with keys:
            - 'message': The generated post message (empty string on failure)
            - 'image_suggestion': Extracted image suggestion or None
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        try:
            # Read company context from vault
            handbook = self._vault_manager.read_company_handbook()
            goals = self._vault_manager.read_business_goals()

            # Build the prompt
            prompt = FACEBOOK_PROMPT_TEMPLATE.format(
                handbook=handbook,
                goals=goals,
                context=context if context else 'No additional context provided.',
            )

            logger.debug(
                'Generating Facebook post with context: %s', context[:100] if context else 'none'
            )

            # Call the LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for Facebook post')
                return {
                    'message': '',
                    'image_suggestion': None,
                    'generated': 'false',
                    'error': 'LLM returned empty response',
                }

            # Extract image suggestion if present
            response_text = response.strip()
            image_suggestion = None
            match = self.IMAGE_PATTERN.search(response_text)
            if match:
                image_suggestion = match.group(1).strip()
                # Remove the image suggestion from the message
                response_text = self.IMAGE_PATTERN.sub('', response_text).strip()

            # Return successful result
            logger.info('Successfully generated Facebook post (%d chars)', len(response_text))
            return {
                'message': response_text,
                'image_suggestion': image_suggestion,
                'generated': 'true',
            }

        except Exception as e:
            logger.error('Failed to generate Facebook post: %s', e)
            return {
                'message': '',
                'image_suggestion': None,
                'generated': 'false',
                'error': str(e),
            }

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'FacebookPosterSkill()'
