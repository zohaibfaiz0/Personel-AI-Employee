"""Tests for CEO Briefing skill."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from ai_employee.reasoning.skills.ceo_briefing import CEOBriefingSkill


class MockLLMInterface:
    """Mock LLM interface for testing."""

    def __init__(self, response: str = 'Test briefing content') -> None:
        self.response = response
        self.last_prompt: str | None = None

    def generate(self, prompt: str) -> str:
        self.last_prompt = prompt
        return self.response


class MockVaultManager:
    """Mock vault manager for testing."""

    def __init__(self) -> None:
        self.vault_path = Path('/tmp/test_vault')
        self._folder_counts: dict[str, int] = {
            'Inbox': 2,
            'Needs_Action': 3,
            'Plans': 1,
            'Pending_Approval': 1,
            'Approved': 0,
            'In_Progress': 0,
            'Done': 10,
            'Rejected': 2,
        }
        self._done_files: list[Path] = []

    def count_files(self, folder: str) -> int:
        return self._folder_counts.get(folder, 0)

    def scan_folder(self, folder: str, sort_by_priority: bool = False) -> list[Path]:
        if folder == 'Done':
            return self._done_files
        return []

    def read_company_handbook(self) -> str:
        return '# Company Handbook\n\nTest handbook content.'

    def read_business_goals(self) -> str:
        return '# Business Goals\n\nTest goals content.'


class MockLogWriter:
    """Mock log writer for testing."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def log_action(self, **kwargs: Any) -> None:
        self.entries.append(kwargs)


class MockMCPClient:
    """Mock MCP client for testing."""

    def __init__(self, financial_data: dict[str, Any] | None = None) -> None:
        self._financial_data = financial_data or {
            'status': 'success',
            'summary': {
                'total_revenue': 10000.0,
                'total_expenses': 5000.0,
                'net_income': 5000.0,
                'accounts_receivable': 2000.0,
                'accounts_payable': 1000.0,
                'cash_balance': 5000.0,
            },
        }

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        if name == 'get_financial_summary':
            return {'content': [{'type': 'text', 'text': json.dumps(self._financial_data)}]}
        return {}


class TestCEOBriefingSkill:
    """Tests for CEOBriefingSkill."""

    def test_name_property(self) -> None:
        """Test skill name property."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert skill.name == 'ceo_briefing'

    def test_description_property(self) -> None:
        """Test skill description property."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert 'CEO' in skill.description
        assert 'briefing' in skill.description.lower()

    def test_can_handle_ceo_briefing(self) -> None:
        """Test can_handle returns True for ceo_briefing."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert skill.can_handle('ceo_briefing') is True

    def test_can_handle_accounting_audit(self) -> None:
        """Test can_handle returns True for accounting_audit."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert skill.can_handle('accounting_audit') is True

    def test_can_handle_other_types(self) -> None:
        """Test can_handle returns False for other task types."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert skill.can_handle('email') is False
        assert skill.can_handle('linkedin_post') is False
        assert skill.can_handle('unknown') is False

    def test_generate_briefing_success(self) -> None:
        """Test successful briefing generation."""
        llm = MockLLMInterface(response='# CEO Briefing\n\nTest content.')
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        result = skill.generate_briefing(period='week')

        assert result['generated'] == 'true'
        assert result['briefing_text'] == '# CEO Briefing\n\nTest content.'
        assert result['period'] == 'week'
        assert 'metrics' in result

    def test_generate_briefing_with_odoo(self) -> None:
        """Test briefing generation with Odoo client."""
        llm = MockLLMInterface(response='# CEO Briefing with Financials')
        vault = MockVaultManager()
        log = MockLogWriter()
        odoo_client = MockMCPClient()

        skill = CEOBriefingSkill(llm, vault, log, odoo_mcp_client=odoo_client)
        result = skill.generate_briefing(period='month')

        assert result['generated'] == 'true'
        assert 'financial_data' in result

    def test_generate_briefing_without_odoo(self) -> None:
        """Test briefing generation without Odoo client."""
        llm = MockLLMInterface(response='# CEO Briefing')
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log, odoo_mcp_client=None)
        result = skill.generate_briefing(period='week')

        assert result['generated'] == 'true'
        assert result['financial_data']['message'] == 'Odoo not configured'

    def test_generate_briefing_llm_empty_response(self) -> None:
        """Test handling of empty LLM response."""
        llm = MockLLMInterface(response='')
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        result = skill.generate_briefing(period='week')

        assert result['generated'] == 'false'
        assert 'error' in result

    def test_gather_vault_metrics(self) -> None:
        """Test vault metrics gathering."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        metrics = skill._gather_vault_metrics('week')

        assert 'folder_counts' in metrics
        assert metrics['folder_counts']['Done'] == 10
        assert metrics['pending_approvals'] == 1
        assert metrics['approval_rate'] == 83.3  # 10/(10+2) * 100

    def test_format_metrics(self) -> None:
        """Test metrics formatting."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        metrics = {
            'folder_counts': {'Done': 5, 'Rejected': 1},
            'completed_this_period': 3,
            'pending_approvals': 2,
            'approval_rate': 83.3,
        }

        formatted = skill._format_metrics(metrics)

        assert 'Done: 5' in formatted
        assert 'Rejected: 1' in formatted
        assert 'Approval rate: 83.3%' in formatted

    def test_format_financial_data(self) -> None:
        """Test financial data formatting."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        financial_data = {
            'summary': {
                'total_revenue': 10000.0,
                'total_expenses': 5000.0,
                'net_income': 5000.0,
            }
        }

        formatted = skill._format_financial_data(financial_data)

        assert 'Total Revenue: $10,000.00' in formatted
        assert 'Net Income: $5,000.00' in formatted

    def test_format_financial_data_no_data(self) -> None:
        """Test financial data formatting when unavailable."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        formatted = skill._format_financial_data({'message': 'Odoo not configured'})

        assert 'Odoo not configured' in formatted

    def test_repr(self) -> None:
        """Test string representation."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)

        assert repr(skill) == 'CEOBriefingSkill()'


class TestCEOBriefingLogSummary:
    """Tests for log summary gathering."""

    def test_gather_log_summary_empty(self, tmp_path: Path) -> None:
        """Test log summary with no log files."""
        llm = MockLLMInterface()
        log = MockLogWriter()

        vault = MagicMock()
        vault.vault_path = tmp_path

        skill = CEOBriefingSkill(llm, vault, log)
        summary = skill._gather_log_summary('week')

        assert summary['total_actions'] == 0
        assert summary['successes'] == 0
        assert summary['failures'] == 0

    def test_process_log_file(self, tmp_path: Path) -> None:
        """Test processing a log file."""
        llm = MockLLMInterface()
        log = MockLogWriter()

        vault = MagicMock()
        vault.vault_path = tmp_path

        # Create a test log file
        log_dir = tmp_path / 'Logs' / '2026' / '03'
        log_dir.mkdir(parents=True)
        log_file = log_dir / '04.jsonl'

        entries = [
            {
                'timestamp': '2026-03-04T10:00:00Z',
                'component': 'orchestrator',
                'action': 'process',
                'result': 'success',
            },
            {
                'timestamp': '2026-03-04T10:01:00Z',
                'component': 'orchestrator',
                'action': 'process',
                'result': 'success',
            },
            {
                'timestamp': '2026-03-04T10:02:00Z',
                'component': 'gmail_watcher',
                'action': 'poll',
                'result': 'failure',
                'error': 'Connection failed',
            },
        ]

        with log_file.open('w') as f:
            for entry in entries:
                f.write(json.dumps(entry) + '\n')

        skill = CEOBriefingSkill(llm, vault, log)
        summary: dict[str, Any] = {
            'total_actions': 0,
            'successes': 0,
            'failures': 0,
            'by_component': {},
            'common_actions': {},
            'error_patterns': [],
        }

        skill._process_log_file(log_file, summary)

        assert summary['total_actions'] == 3
        assert summary['successes'] == 2
        assert summary['failures'] == 1
        assert 'orchestrator' in summary['by_component']
        assert len(summary['error_patterns']) == 1


class MockSocialSummarySkill:
    """Mock social media summary skill for testing."""

    def __init__(
        self,
        summary_data: dict[str, Any] | None = None,
        should_raise: Exception | None = None,
    ) -> None:
        self._summary_data = summary_data
        self._should_raise = should_raise

    def generate_summary(self) -> dict[str, Any]:
        if self._should_raise:
            raise self._should_raise
        if self._summary_data:
            return self._summary_data
        return {
            'summary_text': 'Social media summary content',
            'platform_data': {
                'twitter': {'post_count': 5, 'mention_count': 3},
                'meta': {'facebook': {'post_count': 2}, 'instagram': {'post_count': 3}},
            },
            'platforms_available': ['twitter', 'meta'],
            'generated': 'true',
        }


class TestCEOBriefingSocialMedia:
    """Tests for social media data gathering in CEO briefing."""

    def test_gather_social_media_data_with_skill(self) -> None:
        """Test _gather_social_media_data returns data when skill is provided."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()
        social_skill = MockSocialSummarySkill()

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=social_skill)
        result = skill._gather_social_media_data()

        assert result['generated'] == 'true'
        assert 'platform_data' in result
        assert 'twitter' in result['platforms_available']

    def test_gather_social_media_data_without_skill(self) -> None:
        """Test _gather_social_media_data returns not_configured when skill is None."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=None)
        result = skill._gather_social_media_data()

        assert result['status'] == 'not_configured'
        assert 'not configured' in result['message'].lower()

    def test_gather_social_media_data_handles_exception(self) -> None:
        """Test _gather_social_media_data handles skill exception gracefully."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()
        social_skill = MockSocialSummarySkill(should_raise=RuntimeError('API error'))

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=social_skill)
        result = skill._gather_social_media_data()

        assert result['status'] == 'error'
        assert 'API error' in result['message']

    def test_gather_social_media_data_handles_generation_failure(self) -> None:
        """Test _gather_social_media_data handles generation failure."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()
        social_skill = MockSocialSummarySkill(
            summary_data={'generated': 'false', 'error': 'No platforms configured'}
        )

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=social_skill)
        result = skill._gather_social_media_data()

        assert result['status'] == 'error'
        assert 'No platforms configured' in result['message']

    def test_generate_briefing_includes_social_media_data(self) -> None:
        """Test generate_briefing includes social media data in returned dict."""
        llm = MockLLMInterface(response='# CEO Briefing\n\nTest content.')
        vault = MockVaultManager()
        log = MockLogWriter()
        social_skill = MockSocialSummarySkill()

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=social_skill)
        result = skill.generate_briefing(period='week')

        assert result['generated'] == 'true'
        assert 'social_media_data' in result
        assert result['social_media_data']['generated'] == 'true'

    def test_generate_briefing_includes_social_media_in_prompt(self) -> None:
        """Test generate_briefing includes social media section in LLM prompt."""
        llm = MockLLMInterface(response='# CEO Briefing')
        vault = MockVaultManager()
        log = MockLogWriter()
        social_skill = MockSocialSummarySkill()

        skill = CEOBriefingSkill(llm, vault, log, social_summary_skill=social_skill)
        skill.generate_briefing(period='week')

        # Check that the prompt includes social media section
        assert llm.last_prompt is not None
        assert 'Social Media Performance' in llm.last_prompt

    def test_format_social_media_data_with_data(self) -> None:
        """Test formatting social media data."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        social_data = {
            'generated': 'true',
            'platforms_available': ['twitter', 'meta'],
            'platform_data': {
                'twitter': {'post_count': 5, 'mention_count': 3},
                'meta': {
                    'facebook': {'post_count': 2, 'total_likes': 10},
                    'instagram': {'post_count': 3, 'total_likes': 15},
                },
            },
            'summary_text': 'Great engagement this week!',
        }

        formatted = skill._format_social_media_data(social_data)

        assert 'Active platforms: twitter, meta' in formatted
        assert 'Twitter/X: 5 posts' in formatted
        assert 'Facebook: 2 posts' in formatted

    def test_format_social_media_data_not_configured(self) -> None:
        """Test formatting when social media not configured."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        formatted = skill._format_social_media_data(
            {'status': 'not_configured', 'message': 'Not configured'}
        )

        assert 'not configured' in formatted.lower()

    def test_format_social_media_data_error(self) -> None:
        """Test formatting when social media has error."""
        llm = MockLLMInterface()
        vault = MockVaultManager()
        log = MockLogWriter()

        skill = CEOBriefingSkill(llm, vault, log)
        formatted = skill._format_social_media_data({'status': 'error', 'message': 'API error'})

        assert 'unavailable' in formatted.lower()
        assert 'API error' in formatted
