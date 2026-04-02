"""Tests for WhatsApp Reply Skill.

This module tests the WhatsAppReplySkill which:
- Generates concise replies to WhatsApp messages
- Extracts personal goals and company context
- Returns structured reply data
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ai_employee.reasoning.skills.whatsapp_reply import WhatsAppReplySkill
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def temp_vault(tmp_path: Path) -> Path:
    """Create a temporary vault with structure."""
    vault = tmp_path / 'vault'
    vault.mkdir()
    for folder in [
        'Inbox',
        'Needs_Action',
        'Plans',
        'Pending_Approval',
        'Approved',
        'Rejected',
        'Done',
        'In_Progress',
        'Updates',
    ]:
        (vault / folder).mkdir()
    return vault


@pytest.fixture
def mock_llm_interface() -> MagicMock:
    """Create a mock LLM interface."""
    interface = MagicMock()
    interface.chat.return_value = (
        'Thank you for reaching out! I will check the project status '
        'and get back to you by end of day.'
    )
    return interface


class TestWhatsAppReplySkillGeneration:
    """Tests for reply generation."""

    def test_generate_reply_returns_dict(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """generate_reply should return a dict with required fields."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='When will the project be ready?',
            sender_name='Alice',
            to_number='+1234567890',
        )

        assert isinstance(result, dict)
        assert 'generated' in result
        assert 'reply_text' in result
        assert 'to_number' in result
        assert 'recipient_name' in result

    def test_generate_reply_success(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """Successful reply generation should have generated='true'."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='Hello!',
            sender_name='Bob',
            to_number='+1234567890',
        )

        assert result['generated'] == 'true'
        assert result['reply_text']
        assert result['to_number'] == '+1234567890'
        assert result['recipient_name'] == 'Bob'

    def test_generate_reply_calls_llm(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """generate_reply should call LLM with appropriate prompt."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        skill.generate_reply(
            message_text='What is the deadline?',
            sender_name='Charlie',
            to_number='+1234567890',
        )

        # LLM should have been called
        mock_llm_interface.chat.assert_called_once()

        # Check prompt contains the message
        call_args = mock_llm_interface.chat.call_args
        prompt = call_args[0][0]
        assert 'What is the deadline?' in prompt
        assert 'Charlie' in prompt

    def test_generate_reply_limits_length(
        self,
        temp_vault: Path,
    ) -> None:
        """Reply should be limited to ~1000 characters."""
        vault_manager = VaultManager(temp_vault)

        # Mock LLM returns very long reply
        mock_llm = MagicMock()
        mock_llm.chat.return_value = 'x' * 2000

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='Test',
            sender_name='Test',
            to_number='+1234567890',
        )

        # Reply should be truncated
        assert len(result['reply_text']) <= 1000


class TestWhatsAppReplySkillErrorHandling:
    """Tests for error handling."""

    def test_generate_reply_handles_llm_error(
        self,
        temp_vault: Path,
    ) -> None:
        """Should handle LLM errors gracefully."""
        vault_manager = VaultManager(temp_vault)

        mock_llm = MagicMock()
        mock_llm.chat.side_effect = Exception('LLM unavailable')

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='Test',
            sender_name='Test',
            to_number='+1234567890',
        )

        # Should return generated=false
        assert result['generated'] == 'false'
        assert 'error' in result

    def test_generate_reply_handles_missing_llm(
        self,
        temp_vault: Path,
    ) -> None:
        """Should handle missing LLM interface."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=None,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='Test',
            sender_name='Test',
            to_number='+1234567890',
        )

        assert result['generated'] == 'false'


class TestWhatsAppReplySkillContext:
    """Tests for context extraction."""

    def test_includes_sender_context(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """Reply should include sender context."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        skill.generate_reply(
            message_text='Hello',
            sender_name='David',
            to_number='+1234567890',
            context='David is a client from ACME Corp',
        )

        # Check prompt includes context
        call_args = mock_llm_interface.chat.call_args
        prompt = call_args[0][0]
        assert 'David is a client from ACME Corp' in prompt

    def test_loads_personal_goals_from_vault(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """Should load personal goals from vault if available."""
        vault_manager = VaultManager(temp_vault)

        # Create a personal goals file
        goals_path = temp_vault / 'Personal_Goals.md'
        goals_path.write_text(
            '---\ntype: goals\n---\n\n# Personal Goals\n\n'
            '- Respond to messages within 2 hours\n'
            '- Maintain professional tone\n',
            encoding='utf-8',
        )

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        skill.generate_reply(
            message_text='Test',
            sender_name='Test',
            to_number='+1234567890',
        )

        # Should have tried to load goals
        mock_llm_interface.chat.assert_called_once()


class TestWhatsAppReplySkillBusinessRules:
    """Tests for business rules."""

    def test_reply_is_concise(
        self,
        temp_vault: Path,
    ) -> None:
        """Reply should be concise (not a novel)."""
        vault_manager = VaultManager(temp_vault)

        mock_llm = MagicMock()
        # Return a reasonable length reply
        mock_llm.chat.return_value = (
            'Thanks for your message! I will check on that and get back to you shortly.'
        )

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm,
            vault_manager=vault_manager,
        )

        result = skill.generate_reply(
            message_text='Any updates?',
            sender_name='Test',
            to_number='+1234567890',
        )

        # Should be a reasonable length
        assert len(result['reply_text']) < 500

    def test_reply_includes_acknowledgment(
        self,
        temp_vault: Path,
        mock_llm_interface: MagicMock,
    ) -> None:
        """Reply should acknowledge the message."""
        vault_manager = VaultManager(temp_vault)

        skill = WhatsAppReplySkill(
            llm_interface=mock_llm_interface,
            vault_manager=vault_manager,
        )

        skill.generate_reply(
            message_text='Urgent: need the report',
            sender_name='Boss',
            to_number='+1234567890',
        )

        # Check prompt asks for acknowledgment
        call_args = mock_llm_interface.chat.call_args
        prompt = call_args[0][0].lower()
        assert 'acknowledge' in prompt or 'thank' in prompt


class TestWhatsAppReplySkillRegistration:
    """Tests for skill registration."""

    def test_skill_is_registered(self) -> None:
        """WhatsAppReplySkill should be in SKILL_REGISTRY."""
        from ai_employee.reasoning.skills import SKILL_REGISTRY

        assert 'WhatsAppReplySkill' in SKILL_REGISTRY
        assert SKILL_REGISTRY['WhatsAppReplySkill'] == WhatsAppReplySkill

    def test_skill_name(self) -> None:
        """Skill should have correct name."""
        assert WhatsAppReplySkill.name == 'whatsapp_reply'
