"""CEO Briefing skill for generating executive summaries.

This module implements the CEOBriefingSkill class that aggregates
data from across the system (vault metrics, audit logs, financial
data) and uses the LLM to generate weekly executive briefings.

The briefing covers:
- System health overview
- Task completion summary
- Financial highlights (if Odoo configured)
- Key issues requiring attention
- Recommendations for next week

Usage:
    >>> from ai_employee.reasoning.skills.ceo_briefing import CEOBriefingSkill
    >>>
    >>> skill = CEOBriefingSkill(llm_interface, vault_manager, log_writer)
    >>> if skill.can_handle('ceo_briefing'):
    ...     result = skill.generate_briefing(period='week')
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)

# Prompt template for CEO briefing generation
CEO_BRIEFING_PROMPT_TEMPLATE = """You are an executive assistant preparing a CEO briefing. Generate a comprehensive weekly executive briefing based on the following data.

## System Metrics (Past {period})
{vault_metrics}

## Audit Log Summary
{log_summary}

## Financial Summary
{financial_data}

## Social Media Performance
{social_media_data}

## Requirements
Write a professional executive briefing (1-2 pages) covering:

1. **System Health Overview**
   - Overall system performance
   - Key statistics and trends

2. **Task Completion Summary**
   - Tasks completed this period
   - Approval rates and bottlenecks

3. **Financial Highlights** (if available)
   - Key financial metrics
   - Notable transactions

4. **Social Media Highlights** (if available)
   - Engagement metrics and trends
   - Platform performance comparison
   - Notable content or interactions

5. **Key Issues Requiring Attention**
   - Any errors or failures
   - Items needing human review

6. **Recommendations for Next Week**
   - Suggested priorities
   - Process improvements

## Output Format
Use clear section headers and bullet points. Be concise and actionable.
Write in a professional executive tone. Focus on insights, not just data."""

# Period to days mapping
PERIOD_DAYS = {
    'week': 7,
    'month': 30,
}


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


class MCPClientInterface(Protocol):
    """Protocol for MCP client objects.

    Any object with a `call_tool(name, arguments)` method
    can be used as the MCP client interface.
    """

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server.

        Args:
            name: The name of the tool to call.
            arguments: Arguments to pass to the tool.

        Returns:
            The tool's result.
        """
        ...


class SocialMediaSummarySkillInterface(Protocol):
    """Protocol for SocialMediaSummarySkill objects.

    Any object with a `generate_summary() -> dict` method
    can be used as the social media summary skill interface.
    """

    def generate_summary(self) -> dict[str, Any]:
        """Generate a cross-platform social media summary.

        Returns:
            Dict with summary_text, platform_data, platforms_available, generated.
        """
        ...


class CEOBriefingSkill:
    """Skill for generating weekly CEO briefings.

    Aggregates data from vault metrics, audit logs, and financial
    systems (Odoo), then uses the LLM to generate a comprehensive
    executive summary.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _vault_manager: VaultManager for reading vault state.
        _log_writer: LogWriter for reading audit logs.
        _odoo_mcp_client: Optional MCP client for Odoo financial data.

    Example:
        >>> skill = CEOBriefingSkill(llm, vault, log_writer, odoo_client)
        >>> skill.can_handle('ceo_briefing')
        True
        >>> result = skill.generate_briefing(period='week')
    """

    def __init__(
        self,
        llm_interface: LLMInterface,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        odoo_mcp_client: MCPClientInterface | None = None,
        social_summary_skill: SocialMediaSummarySkillInterface | None = None,
    ) -> None:
        """Initialize the CEOBriefingSkill.

        Args:
            llm_interface: Interface for calling the LLM.
            vault_manager: VaultManager for reading vault state.
            log_writer: LogWriter for reading audit logs.
            odoo_mcp_client: Optional MCP client for Odoo financial data.
            social_summary_skill: Optional SocialMediaSummarySkill for social media data.
        """
        self._llm_interface = llm_interface
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._odoo_mcp_client = odoo_mcp_client
        self._social_summary_skill = social_summary_skill
        logger.info(
            'CEOBriefingSkill initialized (social_media=%s)', social_summary_skill is not None
        )

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'ceo_briefing'
        """
        return 'ceo_briefing'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return (
            'Generates weekly CEO briefings with system health, '
            'task completion, and financial summaries'
        )

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Handles 'ceo_briefing' and 'accounting_audit' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True for 'ceo_briefing' and 'accounting_audit' task types.
        """
        return task_type in ('ceo_briefing', 'accounting_audit')

    def generate_briefing(self, period: str = 'week') -> dict[str, Any]:
        """Generate a CEO briefing for the specified period.

        Gathers data from vault metrics, audit logs, financial
        systems, and social media platforms, then uses the LLM
        to generate the briefing text.

        Args:
            period: Time period ('week' or 'month'). Defaults to 'week'.

        Returns:
            Dict with keys:
            - 'briefing_text': The generated briefing (empty on failure)
            - 'metrics': Vault metrics dict
            - 'financial_data': Financial data dict (or error message)
            - 'social_media_data': Social media data dict (or status message)
            - 'period': The period string
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        result: dict[str, Any] = {
            'briefing_text': '',
            'metrics': {},
            'financial_data': {},
            'social_media_data': {},
            'period': period,
            'generated': 'false',
        }

        try:
            # 1. Gather vault metrics
            metrics: dict[str, Any] = {}
            try:
                metrics = self._gather_vault_metrics(period)
                result['metrics'] = metrics
            except Exception as e:
                logger.warning('Failed to gather vault metrics: %s', e)
                metrics = {'error': str(e)}
                result['metrics'] = metrics

            # 2. Gather log summary
            try:
                log_summary = self._gather_log_summary(period)
            except Exception as e:
                logger.warning('Failed to gather log summary: %s', e)
                log_summary = {'error': str(e), 'total_actions': 0, 'successes': 0, 'failures': 0}

            # 3. Gather financial data
            financial_data: dict[str, Any] = {}
            try:
                financial_data = self._gather_financial_data()
                result['financial_data'] = financial_data
            except Exception as e:
                logger.warning('Failed to gather financial data: %s', e)
                financial_data = {'message': f'Error: {e}'}
                result['financial_data'] = financial_data

            # 4. Gather social media data
            social_media_data: dict[str, Any] = {}
            try:
                social_media_data = self._gather_social_media_data()
                result['social_media_data'] = social_media_data
            except Exception as e:
                logger.warning('Failed to gather social media data: %s', e)
                social_media_data = {'status': 'error', 'message': str(e)}
                result['social_media_data'] = social_media_data

            # 5. Build prompt
            prompt = self._build_prompt(
                metrics, log_summary, financial_data, social_media_data, period
            )

            # 6. Call LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for CEO briefing')
                result['error'] = 'LLM returned empty response'
                return result

            result['briefing_text'] = response.strip()
            result['generated'] = 'true'

            logger.info('Successfully generated CEO briefing (%d chars)', len(response))
            return result

        except Exception as e:
            logger.error('Failed to generate CEO briefing: %s', e)
            result['error'] = str(e)
            return result

    def _gather_vault_metrics(self, period: str) -> dict[str, Any]:
        """Gather metrics from the vault state.

        Counts files in each folder, completed tasks, pending approvals,
        and calculates approval rate.

        Args:
            period: Time period for filtering.

        Returns:
            Dict with vault metrics.
        """
        metrics: dict[str, Any] = {
            'folder_counts': {},
            'completed_this_period': 0,
            'pending_approvals': 0,
            'approval_rate': None,
        }

        # Count files in each folder
        folders = [
            'Inbox',
            'Needs_Action',
            'Plans',
            'Pending_Approval',
            'Approved',
            'In_Progress',
            'Done',
            'Rejected',
        ]

        for folder in folders:
            try:
                count = self._vault_manager.count_files(folder)
                metrics['folder_counts'][folder] = count
            except Exception:
                metrics['folder_counts'][folder] = 0

        # Count pending approvals
        metrics['pending_approvals'] = metrics['folder_counts'].get('Pending_Approval', 0)

        # Calculate approval rate
        done_count = metrics['folder_counts'].get('Done', 0)
        rejected_count = metrics['folder_counts'].get('Rejected', 0)
        total_decided = done_count + rejected_count

        if total_decided > 0:
            metrics['approval_rate'] = round(done_count / total_decided * 100, 1)

        # Count completed tasks this period (scan Done folder, check dates)
        try:
            done_files = self._vault_manager.scan_folder('Done')
            completed_count = self._count_files_in_period(done_files, period)
            metrics['completed_this_period'] = completed_count
        except Exception:
            metrics['completed_this_period'] = 0

        return metrics

    def _count_files_in_period(self, files: list[Path], period: str) -> int:
        """Count files created within the specified period.

        Args:
            files: List of file paths to check.
            period: Time period ('week' or 'month').

        Returns:
            Count of files created within the period.
        """
        from ai_employee.utils.markdown import parse_frontmatter

        days = PERIOD_DAYS.get(period, 7)
        cutoff = datetime.now(UTC) - timedelta(days=days)
        count = 0

        for filepath in files:
            try:
                content = filepath.read_text(encoding='utf-8')
                metadata, _ = parse_frontmatter(content)
                created_str = metadata.get('created', '')

                if created_str:
                    # Parse ISO format
                    created_str = created_str.replace('Z', '+00:00')
                    created = datetime.fromisoformat(created_str)

                    # Make timezone-aware if naive
                    if created.tzinfo is None:
                        created = created.replace(tzinfo=UTC)

                    if created >= cutoff:
                        count += 1
            except Exception:
                # Skip files with parse errors
                continue

        return count

    def _gather_log_summary(self, period: str) -> dict[str, Any]:
        """Gather summary from audit log files.

        Reads JSONL log files and computes statistics.

        Args:
            period: Time period ('week' or 'month').

        Returns:
            Dict with log summary statistics.
        """
        summary: dict[str, Any] = {
            'total_actions': 0,
            'successes': 0,
            'failures': 0,
            'by_component': {},
            'common_actions': {},
            'error_patterns': [],
        }

        days = PERIOD_DAYS.get(period, 7)
        logs_dir = self._vault_manager.vault_path / 'Logs'

        if not logs_dir.exists():
            return summary

        # Iterate through date directories
        cutoff = datetime.now(UTC) - timedelta(days=days)

        for year_dir in logs_dir.iterdir():
            if not year_dir.is_dir():
                continue

            try:
                year = int(year_dir.name)
            except ValueError:
                continue

            for month_dir in year_dir.iterdir():
                if not month_dir.is_dir():
                    continue

                try:
                    month = int(month_dir.name)
                except ValueError:
                    continue

                for log_file in month_dir.iterdir():
                    if log_file.suffix != '.jsonl':
                        continue

                    try:
                        day = int(log_file.stem)
                        log_date = datetime(year, month, day, tzinfo=UTC)

                        if log_date < cutoff:
                            continue

                        self._process_log_file(log_file, summary)
                    except ValueError:
                        continue

        # Find most common actions
        if summary['by_component']:
            sorted_actions = sorted(
                summary['common_actions'].items(),
                key=lambda x: x[1],
                reverse=True,
            )
            summary['top_actions'] = sorted_actions[:5]

        return summary

    def _process_log_file(self, log_file: Path, summary: dict[str, Any]) -> None:
        """Process a single JSONL log file and update summary.

        Args:
            log_file: Path to the log file.
            summary: Summary dict to update.
        """
        try:
            with log_file.open('r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue

                    try:
                        entry = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    # Count totals
                    summary['total_actions'] += 1

                    result = entry.get('result', '')
                    if result == 'success':
                        summary['successes'] += 1
                    elif result in ('failure', 'error'):
                        summary['failures'] += 1

                    # By component
                    component = entry.get('component', 'unknown')
                    if component not in summary['by_component']:
                        summary['by_component'][component] = {
                            'total': 0,
                            'successes': 0,
                            'failures': 0,
                        }
                    summary['by_component'][component]['total'] += 1
                    if result == 'success':
                        summary['by_component'][component]['successes'] += 1
                    elif result in ('failure', 'error'):
                        summary['by_component'][component]['failures'] += 1

                    # Common actions
                    action = entry.get('action', 'unknown')
                    action_key = f'{component}:{action}'
                    summary['common_actions'][action_key] = (
                        summary['common_actions'].get(action_key, 0) + 1
                    )

                    # Error patterns
                    error = entry.get('error')
                    if error:
                        summary['error_patterns'].append(
                            {
                                'component': component,
                                'action': action,
                                'error': str(error)[:200],
                            }
                        )

        except Exception as e:
            logger.warning('Failed to process log file %s: %s', log_file, e)

    def _gather_financial_data(self) -> dict[str, Any]:
        """Gather financial data from Odoo.

        Returns:
            Dict with financial summary or error message.
        """
        if self._odoo_mcp_client is None:
            return {'message': 'Odoo not configured'}

        try:
            result = self._odoo_mcp_client.call_tool('get_financial_summary', {'period': 'month'})

            # Extract the content from MCP response
            if 'content' in result:
                # MCP returns content as list of dicts
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        data = json.loads(text_content)
                        return data
                    except json.JSONDecodeError:
                        return {'message': 'Failed to parse financial data'}

            return result

        except Exception as e:
            logger.warning('Failed to get financial data: %s', e)
            return {'message': f'Error retrieving financial data: {e}'}

    def _gather_social_media_data(self) -> dict[str, Any]:
        """Gather social media data from SocialMediaSummarySkill.

        Returns:
            Dict with social media summary or status message.
        """
        if self._social_summary_skill is None:
            logger.debug('Social media summary skill not configured')
            return {'status': 'not_configured', 'message': 'Social media summary not configured'}

        try:
            logger.debug('Gathering social media data via SocialMediaSummarySkill')
            result = self._social_summary_skill.generate_summary()

            if result.get('generated') == 'true':
                logger.info(
                    'Successfully gathered social media data (platforms: %s)',
                    result.get('platforms_available', []),
                )
                return result
            else:
                error = result.get('error', 'Unknown error')
                logger.warning('Social media summary generation failed: %s', error)
                return {'status': 'error', 'message': error}

        except Exception as e:
            logger.warning('Failed to gather social media data: %s', e)
            return {'status': 'error', 'message': str(e)}

    def _build_prompt(
        self,
        metrics: dict[str, Any],
        log_summary: dict[str, Any],
        financial_data: dict[str, Any],
        social_media_data: dict[str, Any],
        period: str,
    ) -> str:
        """Build the LLM prompt with gathered data.

        Args:
            metrics: Vault metrics dict.
            log_summary: Log summary dict.
            financial_data: Financial data dict.
            social_media_data: Social media data dict.
            period: Time period string.

        Returns:
            Formatted prompt string.
        """
        # Format vault metrics
        metrics_text = self._format_metrics(metrics)

        # Format log summary
        log_text = self._format_log_summary(log_summary)

        # Format financial data
        financial_text = self._format_financial_data(financial_data)

        # Format social media data
        social_media_text = self._format_social_media_data(social_media_data)

        return CEO_BRIEFING_PROMPT_TEMPLATE.format(
            period=period,
            vault_metrics=metrics_text,
            log_summary=log_text,
            financial_data=financial_text,
            social_media_data=social_media_text,
        )

    def _format_metrics(self, metrics: dict[str, Any]) -> str:
        """Format vault metrics for the prompt.

        Args:
            metrics: Vault metrics dict.

        Returns:
            Formatted string.
        """
        lines = []

        folder_counts = metrics.get('folder_counts', {})
        lines.append('### Folder Counts')
        for folder, count in folder_counts.items():
            lines.append(f'- {folder}: {count}')

        lines.append('\n### Statistics')
        lines.append(f'- Completed this period: {metrics.get("completed_this_period", 0)}')
        lines.append(f'- Pending approvals: {metrics.get("pending_approvals", 0)}')

        approval_rate = metrics.get('approval_rate')
        if approval_rate is not None:
            lines.append(f'- Approval rate: {approval_rate}%')

        return '\n'.join(lines)

    def _format_log_summary(self, log_summary: dict[str, Any]) -> str:
        """Format log summary for the prompt.

        Args:
            log_summary: Log summary dict.

        Returns:
            Formatted string.
        """
        lines = []

        lines.append('### Overall Statistics')
        lines.append(f'- Total actions: {log_summary.get("total_actions", 0)}')
        lines.append(f'- Successes: {log_summary.get("successes", 0)}')
        lines.append(f'- Failures: {log_summary.get("failures", 0)}')

        # By component
        by_component = log_summary.get('by_component', {})
        if by_component:
            lines.append('\n### By Component')
            for component, stats in by_component.items():
                lines.append(
                    f'- {component}: {stats.get("total", 0)} actions ({stats.get("successes", 0)} success, {stats.get("failures", 0)} failures)'
                )

        # Top actions
        top_actions = log_summary.get('top_actions', [])
        if top_actions:
            lines.append('\n### Top Actions')
            for action, count in top_actions[:5]:
                lines.append(f'- {action}: {count} times')

        # Error patterns
        error_patterns = log_summary.get('error_patterns', [])
        if error_patterns:
            lines.append('\n### Recent Errors')
            for err in error_patterns[:5]:
                lines.append(
                    f'- [{err.get("component")}] {err.get("action")}: {err.get("error", "")[:100]}'
                )

        return '\n'.join(lines)

    def _format_financial_data(self, financial_data: dict[str, Any]) -> str:
        """Format financial data for the prompt.

        Args:
            financial_data: Financial data dict.

        Returns:
            Formatted string.
        """
        if 'message' in financial_data:
            return f'*{financial_data["message"]}*'

        summary = financial_data.get('summary', {})
        if not summary:
            return '*No financial data available*'

        lines = []
        lines.append('### Financial Summary (Past Month)')

        if 'total_revenue' in summary:
            lines.append(f'- Total Revenue: ${summary["total_revenue"]:,.2f}')
        if 'total_expenses' in summary:
            lines.append(f'- Total Expenses: ${summary["total_expenses"]:,.2f}')
        if 'net_income' in summary:
            lines.append(f'- Net Income: ${summary["net_income"]:,.2f}')
        if 'accounts_receivable' in summary:
            lines.append(f'- Accounts Receivable: ${summary["accounts_receivable"]:,.2f}')
        if 'accounts_payable' in summary:
            lines.append(f'- Accounts Payable: ${summary["accounts_payable"]:,.2f}')
        if 'cash_balance' in summary:
            lines.append(f'- Cash Balance: ${summary["cash_balance"]:,.2f}')

        return '\n'.join(lines)

    def _format_social_media_data(self, social_media_data: dict[str, Any]) -> str:
        """Format social media data for the prompt.

        Args:
            social_media_data: Social media data dict.

        Returns:
            Formatted string.
        """
        # Check for status messages (not_configured or error)
        if 'status' in social_media_data:
            status = social_media_data.get('status')
            message = social_media_data.get('message', '')
            if status == 'not_configured':
                return '*Social media summary not configured*'
            elif status == 'error':
                return f'*Social media data unavailable: {message}*'

        # Check if generation succeeded
        if social_media_data.get('generated') != 'true':
            return '*Social media data unavailable*'

        # Get platforms available
        platforms = social_media_data.get('platforms_available', [])
        if not platforms:
            return '*No social media platforms configured*'

        lines = []
        lines.append('### Platform Summary')

        # Format platforms available
        lines.append(f'- Active platforms: {", ".join(platforms)}')

        # Get platform data
        platform_data = social_media_data.get('platform_data', {})

        # Meta (Facebook + Instagram)
        if 'meta' in platform_data:
            meta = platform_data['meta']
            if 'error' not in meta:
                fb = meta.get('facebook', {})
                ig = meta.get('instagram', {})
                lines.append(
                    f'- Facebook: {fb.get("post_count", 0)} posts, {fb.get("total_likes", 0)} likes'
                )
                lines.append(
                    f'- Instagram: {ig.get("post_count", 0)} posts, {ig.get("total_likes", 0)} likes'
                )

        # Twitter
        if 'twitter' in platform_data:
            twitter = platform_data['twitter']
            if 'error' not in twitter:
                lines.append(
                    f'- Twitter/X: {twitter.get("post_count", 0)} posts, '
                    f'{twitter.get("mention_count", 0)} mentions'
                )

        # LinkedIn
        if 'linkedin' in platform_data:
            linkedin = platform_data['linkedin']
            if 'error' not in linkedin:
                lines.append(f'- LinkedIn: {linkedin.get("status", "active")}')

        # Include summary text if available
        summary_text = social_media_data.get('summary_text', '')
        if summary_text:
            lines.append('\n### Summary')
            # Truncate summary if too long
            if len(summary_text) > 500:
                summary_text = summary_text[:500] + '...'
            lines.append(summary_text)

        return '\n'.join(lines)

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'CEOBriefingSkill()'
