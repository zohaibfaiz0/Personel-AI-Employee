"""Tests for the skills registry and new skills."""

from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from ai_employee.reasoning.skills import SKILL_REGISTRY, list_skills
from ai_employee.reasoning.skills.linkedin_poster import LinkedInPosterSkill
from ai_employee.reasoning.skills.task_reasoning import TaskReasoningSkill
from ai_employee.utils.vault import VaultManager


class TestSkillRegistry:
    """Tests for the skill registry."""

    def test_registry_contains_all_skill_names(self) -> None:
        """Test that registry contains all 3 skill names."""
        expected_skills = {'task_reasoning', 'research', 'linkedin_poster'}
        assert set(SKILL_REGISTRY.keys()) == expected_skills

    def test_list_skills_returns_copy(self) -> None:
        """Test that list_skills() returns a copy, not the original."""
        skills = list_skills()
        assert skills is not SKILL_REGISTRY

    def test_list_skills_content_matches_registry(self) -> None:
        """Test that list_skills() returns correct content."""
        skills = list_skills()
        assert skills == SKILL_REGISTRY

    def test_modifying_copy_does_not_affect_registry(self) -> None:
        """Test that modifying the returned copy doesn't affect the registry."""
        original_count = len(SKILL_REGISTRY)
        skills = list_skills()
        skills['new_skill'] = 'test'
        assert len(SKILL_REGISTRY) == original_count
        assert 'new_skill' not in SKILL_REGISTRY


class TestTaskReasoningSkill:
    """Tests for TaskReasoningSkill."""

    def test_name_property(self) -> None:
        """Test that name property returns 'task_reasoning'."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert skill.name == 'task_reasoning'

    def test_description_property(self) -> None:
        """Test that description property returns a non-empty string."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert isinstance(skill.description, str)
        assert len(skill.description) > 0

    def test_can_handle_returns_true_for_email(self) -> None:
        """Test that can_handle returns True for 'email' task type."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert skill.can_handle('email') is True

    def test_can_handle_returns_true_for_file(self) -> None:
        """Test that can_handle returns True for 'file' task type."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert skill.can_handle('file') is True

    def test_can_handle_returns_false_for_research(self) -> None:
        """Test that can_handle returns False for 'research' task type."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert skill.can_handle('research') is False

    def test_can_handle_returns_true_for_linkedin_post(self) -> None:
        """Test that can_handle returns True for 'linkedin_post' task type."""
        mock_claude = MagicMock()
        skill = TaskReasoningSkill(mock_claude)
        assert skill.can_handle('linkedin_post') is True

    def test_analyze_delegates_to_claude_interface(self) -> None:
        """Test that analyze() delegates to claude_interface.reason_about_task()."""
        mock_claude = MagicMock()
        mock_result = MagicMock()
        mock_claude.reason_about_task.return_value = mock_result

        skill = TaskReasoningSkill(mock_claude)
        result = skill.analyze('task content', 'email')

        mock_claude.reason_about_task.assert_called_once_with('task content', 'email')
        assert result is mock_result


class TestLinkedInPosterSkill:
    """Tests for LinkedInPosterSkill."""

    @pytest.fixture
    def vault_manager(self, tmp_path: Path) -> VaultManager:
        """Create a VaultManager with a temporary vault."""
        vm = VaultManager(vault_path=tmp_path)
        vm.create_structure()
        return vm

    def test_name_property(self) -> None:
        """Test that name property returns 'linkedin_poster'."""
        mock_llm = Mock()
        mock_vault = Mock()
        skill = LinkedInPosterSkill(mock_llm, mock_vault)
        assert skill.name == 'linkedin_poster'

    def test_description_property(self) -> None:
        """Test that description property returns a non-empty string."""
        mock_llm = Mock()
        mock_vault = Mock()
        skill = LinkedInPosterSkill(mock_llm, mock_vault)
        assert isinstance(skill.description, str)
        assert len(skill.description) > 0

    def test_can_handle_returns_true_for_linkedin_post(self) -> None:
        """Test that can_handle returns True only for 'linkedin_post' task type."""
        mock_llm = Mock()
        mock_vault = Mock()
        skill = LinkedInPosterSkill(mock_llm, mock_vault)
        assert skill.can_handle('linkedin_post') is True

    def test_can_handle_returns_false_for_email(self) -> None:
        """Test that can_handle returns False for 'email' task type."""
        mock_llm = Mock()
        mock_vault = Mock()
        skill = LinkedInPosterSkill(mock_llm, mock_vault)
        assert skill.can_handle('email') is False

    def test_can_handle_returns_false_for_research(self) -> None:
        """Test that can_handle returns False for 'research' task type."""
        mock_llm = Mock()
        mock_vault = Mock()
        skill = LinkedInPosterSkill(mock_llm, mock_vault)
        assert skill.can_handle('research') is False

    def test_generate_post_calls_llm_and_returns_content(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post calls LLM and returns content dict."""
        mock_llm = Mock()
        mock_llm.generate.return_value = 'This is a generated LinkedIn post #AI #Tech'

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        result = skill.generate_post()

        assert result['generated'] == 'true'
        assert result['content'] == 'This is a generated LinkedIn post #AI #Tech'
        assert result['visibility'] == 'PUBLIC'
        mock_llm.generate.assert_called_once()

    def test_generate_post_handles_empty_llm_response(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post handles empty LLM response."""
        mock_llm = Mock()
        mock_llm.generate.return_value = ''

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        result = skill.generate_post()

        assert result['generated'] == 'false'
        assert result['content'] == ''
        assert 'error' in result

    def test_generate_post_handles_whitespace_response(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post handles whitespace-only response."""
        mock_llm = Mock()
        mock_llm.generate.return_value = '   \n\n   '

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        result = skill.generate_post()

        assert result['generated'] == 'false'
        assert result['content'] == ''

    def test_generate_post_handles_llm_exception(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post handles LLM exception gracefully."""
        mock_llm = Mock()
        mock_llm.generate.side_effect = Exception('LLM connection failed')

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        result = skill.generate_post()

        assert result['generated'] == 'false'
        assert result['content'] == ''
        assert 'error' in result
        assert 'LLM connection failed' in result['error']

    def test_generate_post_uses_context_parameter(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post uses the context parameter in the prompt."""
        mock_llm = Mock()
        mock_llm.generate.return_value = 'Generated post'

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        skill.generate_post(context='Focus on AI trends')

        # Check that the prompt includes the context
        call_args = mock_llm.generate.call_args[0][0]
        assert 'Focus on AI trends' in call_args

    def test_generate_post_reads_handbook_and_goals(
        self,
        vault_manager: VaultManager,
    ) -> None:
        """Test that generate_post reads handbook and goals from vault."""
        # Write test handbook and goals
        handbook_path = vault_manager.vault_path / 'Config' / 'Company_Handbook.md'
        goals_path = vault_manager.vault_path / 'Config' / 'Business_Goals.md'
        handbook_path.write_text('# Handbook\n\nTest handbook content.', encoding='utf-8')
        goals_path.write_text('# Goals\n\nTest goals content.', encoding='utf-8')

        mock_llm = Mock()
        mock_llm.generate.return_value = 'Generated post'

        skill = LinkedInPosterSkill(mock_llm, vault_manager)
        skill.generate_post()

        # Check that the prompt includes handbook and goals
        call_args = mock_llm.generate.call_args[0][0]
        assert 'Test handbook content' in call_args
        assert 'Test goals content' in call_args
