"""Instagram poster skill for generating social media content.

This module implements the InstagramPosterSkill class that generates
Instagram caption content using the LLM. It reads company context from
the vault and produces engaging, visual-focused captions with hashtags.

Usage:
    >>> from ai_employee.reasoning.skills.instagram_poster import InstagramPosterSkill
    >>>
    >>> skill = InstagramPosterSkill(llm_interface, vault_manager)
    >>> if skill.can_handle('instagram_post'):
    ...     result = skill.generate_post(context='Product launch')
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for Instagram post generation
INSTAGRAM_PROMPT_TEMPLATE = """You are an Instagram content expert crafting a post for a business account. Create an engaging caption based on the company context and optional guidance.

## Company Handbook
{handbook}

## Business Goals
{goals}

## Additional Context
{context}

## Requirements
- Write an Instagram caption (50-200 words)
- Engaging, visual-focused tone
- Include relevant emoji throughout the caption
- End with 5-10 relevant hashtags on a new line
- Suggest an image topic in square brackets (e.g., [Image: product showcase with brand colors])
- Keep the tone authentic and visually appealing
- Avoid overly promotional language
- Focus on visual storytelling

## Output Format
Output ONLY the Instagram caption. Include emojis naturally throughout. Put 5-10 hashtags on a new line at the end. Add [Image: description] on a new line at the very end for the image suggestion. Do not include any explanation or meta-commentary."""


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


class InstagramPosterSkill:
    """Skill for generating Instagram post content.

    Reads company handbook and business goals from the vault,
    then uses the LLM to generate engaging Instagram captions
    with emoji and hashtags.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading context.

    Example:
        >>> skill = InstagramPosterSkill(llm_interface, vault_manager)
        >>> skill.can_handle('instagram_post')
        True
        >>> result = skill.generate_post()
        >>> result['generated']
        'true'
    """

    # Image suggestion pattern
    IMAGE_PATTERN = re.compile(r'\[Image:\s*([^\]]+)\]')
    # Hashtag pattern
    HASHTAG_PATTERN = re.compile(r'(#\w+(?:\s+#\w+)*)')

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
    ) -> None:
        """Initialize the InstagramPosterSkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading company context.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        logger.info('InstagramPosterSkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'instagram_poster'
        """
        return 'instagram_poster'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Generates engaging Instagram captions (50-200 words) with emoji and hashtags using company context and LLM'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'instagram_post' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'instagram_post' task type.
        """
        return task_type == 'instagram_post'

    def generate_post(self, context: str = '') -> dict[str, Any]:
        """Generate an Instagram caption using the LLM.

        Reads company handbook and business goals from the vault,
        builds a prompt, and calls the LLM to generate content.
        Extracts hashtags and image suggestion from the response.

        Args:
            context: Optional additional context or guidance for the post.

        Returns:
            Dict with keys:
            - 'caption': The generated caption without hashtags (empty on failure)
            - 'hashtags': Extracted hashtags string or None
            - 'image_suggestion': Extracted image suggestion or None
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        try:
            # Read company context from vault
            handbook = self._vault_manager.read_company_handbook()
            goals = self._vault_manager.read_business_goals()

            # Build the prompt
            prompt = INSTAGRAM_PROMPT_TEMPLATE.format(
                handbook=handbook,
                goals=goals,
                context=context if context else 'No additional context provided.',
            )

            logger.debug(
                'Generating Instagram post with context: %s', context[:100] if context else 'none'
            )

            # Call the LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for Instagram post')
                return {
                    'caption': '',
                    'hashtags': None,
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
                # Remove the image suggestion from the response
                response_text = self.IMAGE_PATTERN.sub('', response_text).strip()

            # Extract hashtags from the end of the caption
            hashtags = None
            lines = response_text.split('\n')
            # Find the last line that contains hashtags
            for i in range(len(lines) - 1, -1, -1):
                line = lines[i].strip()
                if line.startswith('#') or (line and '#' in line):
                    # Extract hashtags from this line
                    tag_match = self.HASHTAG_PATTERN.search(line)
                    if tag_match:
                        hashtags = tag_match.group(1)
                        # Remove this line from caption if it's only hashtags
                        if line.replace(hashtags, '').strip() == '':
                            lines.pop(i)
                        else:
                            # Replace just the hashtags part
                            lines[i] = self.HASHTAG_PATTERN.sub('', line).strip()
                        break

            # Reconstruct caption without hashtags
            caption = '\n'.join(lines).strip()

            # Return successful result
            logger.info('Successfully generated Instagram caption (%d chars)', len(caption))
            return {
                'caption': caption,
                'hashtags': hashtags,
                'image_suggestion': image_suggestion,
                'generated': 'true',
            }

        except Exception as e:
            logger.error('Failed to generate Instagram post: %s', e)
            return {
                'caption': '',
                'hashtags': None,
                'image_suggestion': None,
                'generated': 'false',
                'error': str(e),
            }

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'InstagramPosterSkill()'
