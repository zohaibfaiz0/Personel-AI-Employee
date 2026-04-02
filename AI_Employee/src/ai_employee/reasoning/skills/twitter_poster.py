"""Twitter poster skill for generating tweet content.

This module implements the TwitterPosterSkill class that generates
tweet content using the LLM. It reads company context from the vault
and produces concise, engaging tweets (max 280 chars).

Usage:
    >>> from ai_employee.reasoning.skills.twitter_poster import TwitterPosterSkill
    >>>
    >>> skill = TwitterPosterSkill(llm_interface, vault_manager)
    >>> if skill.can_handle('twitter_post'):
    ...     result = skill.generate_tweet(context='Focus on AI trends')
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for Twitter post generation
TWITTER_PROMPT_TEMPLATE = """You are a social media expert crafting a Twitter/X post. Create an engaging tweet based on the company context and optional guidance.

## Company Handbook
{handbook}

## Business Goals
{goals}

## Additional Context
{context}

## Requirements
- Write a concise tweet (MAX 280 characters - this is a hard limit!)
- Be engaging and professional
- Include 1-2 relevant hashtags
- Optional: Include a call-to-action or thought-provoking question
- Keep the tone authentic and valuable
- Avoid overly promotional language

## Output Format
Output ONLY the tweet text, nothing else. Do not include any explanation or meta-commentary. The tweet MUST be 280 characters or less."""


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


class TwitterPosterSkill:
    """Skill for generating Twitter/X post content.

    Reads company handbook and business goals from the vault,
    then uses the LLM to generate concise, engaging tweets.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading context.

    Example:
        >>> skill = TwitterPosterSkill(llm_interface, vault_manager)
        >>> skill.can_handle('twitter_post')
        True
        >>> result = skill.generate_tweet()
        >>> result['generated']
        'true'
    """

    # Maximum tweet length
    MAX_TWEET_LENGTH = 280

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
    ) -> None:
        """Initialize the TwitterPosterSkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading company context.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        logger.info('TwitterPosterSkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'twitter_poster'
        """
        return 'twitter_poster'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Generates engaging Twitter/X post content (max 280 chars) using company context and LLM'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'twitter_post' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'twitter_post' task type.
        """
        return task_type == 'twitter_post'

    def generate_tweet(self, context: str = '') -> dict[str, Any]:
        """Generate a tweet using the LLM.

        Reads company handbook and business goals from the vault,
        builds a prompt, and calls the LLM to generate content.

        Args:
            context: Optional additional context or guidance for the tweet.

        Returns:
            Dict with keys:
            - 'text': The generated tweet text (empty string on failure)
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        try:
            # Read company context from vault
            handbook = self._vault_manager.read_company_handbook()
            goals = self._vault_manager.read_business_goals()

            # Build the prompt
            prompt = TWITTER_PROMPT_TEMPLATE.format(
                handbook=handbook,
                goals=goals,
                context=context if context else 'No additional context provided.',
            )

            logger.debug('Generating tweet with context: %s', context[:100] if context else 'none')

            # Call the LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for tweet')
                return {
                    'text': '',
                    'generated': 'false',
                    'error': 'LLM returned empty response',
                }

            # Truncate to 280 chars if needed (trim at last space before 280)
            tweet_text = self._truncate_tweet(response.strip())

            # Return successful result
            logger.info('Successfully generated tweet (%d chars)', len(tweet_text))
            return {
                'text': tweet_text,
                'generated': 'true',
            }

        except Exception as e:
            logger.error('Failed to generate tweet: %s', e)
            return {
                'text': '',
                'generated': 'false',
                'error': str(e),
            }

    def _truncate_tweet(self, text: str) -> str:
        """Truncate tweet to 280 characters, breaking at word boundary.

        Args:
            text: The original tweet text.

        Returns:
            Truncated text at or under 280 characters.
        """
        if len(text) <= self.MAX_TWEET_LENGTH:
            return text

        # Find last space before the limit
        truncated = text[: self.MAX_TWEET_LENGTH]
        last_space = truncated.rfind(' ')

        if last_space > 0:
            # Truncate at the last space
            return truncated[:last_space].rstrip()
        else:
            # No space found, hard truncate
            return truncated.rstrip()

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'TwitterPosterSkill()'
