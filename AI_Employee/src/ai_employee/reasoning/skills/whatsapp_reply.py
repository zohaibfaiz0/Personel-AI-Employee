"""WhatsApp reply skill for generating message replies.

This module implements the WhatsAppReplySkill class that generates
concise WhatsApp reply messages using the LLM. It reads personal
goals and company context from the vault.

Usage:
    >>> from ai_employee.reasoning.skills.whatsapp_reply import WhatsAppReplySkill
    >>>
    >>> skill = WhatsAppReplySkill(llm_interface, vault_manager)
    >>> if skill.can_handle('whatsapp'):
    ...     result = skill.generate_reply(message_text, sender_name)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for WhatsApp reply generation
WHATSAPP_REPLY_PROMPT_TEMPLATE = """You are a helpful assistant drafting a WhatsApp reply. Create a concise, appropriate response.

## Personal Goals
{personal_goals}

## Company Handbook
{handbook}

## Incoming Message
From: {sender_name}
Message: {message_text}

## Additional Context
{context}

## Requirements
- Keep it SHORT (1-3 sentences) — WhatsApp is for quick communication
- Match the tone of the incoming message
- Be helpful and professional
- If it's a business query, use company context
- If it's personal, use personal context
- Don't over-explain or be verbose

## Output Format
Output ONLY the reply text, nothing else. No explanation or meta-commentary."""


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


class WhatsAppReplySkill:
    """Skill for generating WhatsApp reply messages.

    Reads personal goals and company handbook from the vault,
    then uses the LLM to generate concise, appropriate replies.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading context.

    Example:
        >>> skill = WhatsAppReplySkill(llm_interface, vault_manager)
        >>> skill.can_handle('whatsapp')
        True
        >>> result = skill.generate_reply('Hi, how are you?', 'John')
        >>> result['generated']
        'true'
    """

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
    ) -> None:
        """Initialize the WhatsAppReplySkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading context.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        logger.info('WhatsAppReplySkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'whatsapp_reply'
        """
        return 'whatsapp_reply'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Generates concise WhatsApp reply messages using personal and company context'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'whatsapp' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'whatsapp' task type.
        """
        return task_type == 'whatsapp'

    def generate_reply(
        self,
        message_text: str,
        sender_name: str,
        context: str = '',
        to_number: str = '',
    ) -> dict[str, Any]:
        """Generate a WhatsApp reply using the LLM.

        Reads personal goals and company handbook from the vault,
        builds a prompt, and calls the LLM to generate a reply.

        Args:
            message_text: The incoming message text to reply to.
            sender_name: Name of the person who sent the message.
            context: Optional additional context.
            to_number: Optional phone number to include in the result.

        Returns:
            Dict with keys:
            - 'reply_text': The generated reply (empty string on failure)
            - 'to': The recipient phone number
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        try:
            # Read context from vault
            try:
                personal_goals = self._vault_manager.read_personal_goals()
            except Exception:
                personal_goals = 'No personal goals defined.'

            try:
                handbook = self._vault_manager.read_company_handbook()
            except Exception:
                handbook = 'No company handbook available.'

            # Build the prompt
            prompt = WHATSAPP_REPLY_PROMPT_TEMPLATE.format(
                personal_goals=personal_goals,
                handbook=handbook,
                sender_name=sender_name,
                message_text=message_text,
                context=context if context else 'No additional context.',
            )

            logger.debug(
                'Generating WhatsApp reply for message from %s',
                sender_name,
            )

            # Call the LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for WhatsApp reply')
                return {
                    'reply_text': '',
                    'to': to_number,
                    'generated': 'false',
                    'error': 'LLM returned empty response',
                }

            # Return successful result
            logger.info(
                'Successfully generated WhatsApp reply (%d chars)',
                len(response),
            )
            return {
                'reply_text': response.strip(),
                'to': to_number,
                'generated': 'true',
            }

        except Exception as e:
            logger.error('Failed to generate WhatsApp reply: %s', e)
            return {
                'reply_text': '',
                'to': to_number,
                'generated': 'false',
                'error': str(e),
            }

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'WhatsAppReplySkill()'
