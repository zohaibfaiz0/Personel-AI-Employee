"""Research handler for managing research task lifecycle.

This module provides the ResearchHandler class that manages the complete
lifecycle of research tasks. It detects research requests in the Inbox,
creates research plans, and orchestrates the research loop.

Research Flow:
    1. REQUEST_research_*.md in /Inbox → Create RESEARCH_PLAN_*.md in /Plans
    2. Each cycle: Call ResearchSkill.step() on active plans
    3. When complete: Generate REPORT_*.md in /Done, archive plan

Usage:
    >>> from ai_employee.orchestrator.research_handler import ResearchHandler
    >>> from ai_employee.utils.vault import VaultManager
    >>> from ai_employee.reasoning.skills.researcher import ResearchSkill
    >>>
    >>> handler = ResearchHandler(vault_manager, research_skill)
    >>> handler.process_inbox()  # Create plans from requests
    >>> handler.process_active_plans()  # Step each plan once
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from ai_employee.models.research_plan import ResearchPlan
from ai_employee.reasoning.skills.researcher import RESEARCH_PROMPT_TEMPLATE
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter

if TYPE_CHECKING:
    from ai_employee.reasoning.skills.autonomous_loop import AutonomousLoop
    from ai_employee.reasoning.skills.researcher import ResearchSkill
    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ResearchHandler:
    """Manages the lifecycle of research tasks.

    This handler is responsible for:
    - Detecting research requests in /Inbox
    - Creating and initializing research plans
    - Stepping through research via ResearchSkill
    - Generating final reports when research completes

    Attributes:
        vault_manager: VaultManager for file operations.
        log_writer: LogWriter for audit logging (optional).
        research_skill: ResearchSkill for executing research steps.
        max_plans_per_cycle: Max plans to process per cycle.

    Example:
        >>> handler = ResearchHandler(vault_manager, skill)
        >>> handler.process_inbox()  # Create plans
        >>> handler.process_active_plans()  # Step plans
    """

    # Filename patterns
    REQUEST_PATTERN = re.compile(r'REQUEST_research_(.+)\.md$', re.IGNORECASE)
    PLAN_PREFIX = 'RESEARCH_PLAN_'
    REPORT_PREFIX = 'REPORT_'

    def __init__(
        self,
        vault_manager: VaultManager,
        research_skill: ResearchSkill,
        log_writer: LogWriter | None = None,
        max_plans_per_cycle: int = 5,
        autonomous_loop: AutonomousLoop | None = None,
    ) -> None:
        """Initialize the ResearchHandler.

        Args:
            vault_manager: VaultManager instance for file operations.
            research_skill: ResearchSkill for executing research steps.
            log_writer: Optional LogWriter for audit logging.
            max_plans_per_cycle: Max plans to step per cycle. Default 5.
            autonomous_loop: Optional AutonomousLoop for multi-step execution.
                If provided, research plans complete faster by taking multiple
                steps per orchestrator cycle. If None, uses single-step mode.
        """
        self._vault_manager = vault_manager
        self._research_skill = research_skill
        self._log_writer = log_writer
        self._max_plans_per_cycle = max_plans_per_cycle
        self._autonomous_loop = autonomous_loop

        logger.info('ResearchHandler initialized (autonomous=%s)', autonomous_loop is not None)

    def process_inbox(self) -> int:
        """Scan Inbox for research requests and create plans.

        Looks for files matching REQUEST_research_*.md pattern,
        extracts the research question, and creates a research plan.

        Returns:
            Number of research plans created.
        """
        count = 0

        try:
            inbox_files = self._vault_manager.scan_folder('Inbox')
        except Exception as e:
            logger.error('Failed to scan Inbox: %s', e)
            return 0

        for file_path in inbox_files:
            filename = file_path.name
            match = self.REQUEST_PATTERN.match(filename)

            if not match:
                continue

            plan_id = match.group(1)

            try:
                # Read the request content
                content = self._vault_manager.read_task_file(filename, 'Inbox')
                metadata, body = parse_frontmatter(content)

                # Extract the research question
                question = self._extract_question(body, metadata)

                if not question:
                    logger.warning('No question found in %s, skipping', filename)
                    continue

                # Create the research plan
                plan = ResearchPlan(
                    request=question,
                    status='researching',
                    plan_id=plan_id,
                )

                # Save plan to /Plans
                plan_filename = f'{self.PLAN_PREFIX}{plan_id}.md'
                plan_content = plan.to_markdown()
                self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                logger.info('Created research plan: %s', plan_filename)

                # Log the action
                if self._log_writer:
                    self._log_writer.log_action(
                        component='research_handler',
                        action='create_plan',
                        result='success',
                        input_data={'request_file': filename},
                        output_data={'plan_file': plan_filename, 'question': question},
                    )

                # Remove the request file (request has been transformed into a plan)
                request_path = self._vault_manager.vault_path / 'Inbox' / filename
                if request_path.exists():
                    request_path.unlink()

                count += 1

            except Exception as e:
                logger.error('Failed to process research request %s: %s', filename, e)
                if self._log_writer:
                    self._log_writer.log_action(
                        component='research_handler',
                        action='create_plan',
                        result='failure',
                        input_data={'request_file': filename},
                        error=str(e),
                    )

        return count

    def process_active_plans(self) -> int:
        """Process all active research plans.

        Scans /Plans for RESEARCH_PLAN_*.md files, loads each plan,
        executes one step via ResearchSkill, and saves the updated plan.
        When a plan completes, generates a report and archives.

        Returns:
            Number of plans processed (stepped).
        """
        count = 0

        try:
            plan_files = self._vault_manager.scan_folder('Plans')
        except Exception as e:
            logger.error('Failed to scan Plans: %s', e)
            return 0

        for file_path in plan_files[: self._max_plans_per_cycle]:
            filename = file_path.name

            if not filename.startswith(self.PLAN_PREFIX):
                continue

            try:
                # Load the plan
                content = self._vault_manager.read_task_file(filename, 'Plans')
                plan = ResearchPlan.from_markdown(content)

                # Skip if already complete
                if plan.is_complete():
                    logger.debug('Plan %s already complete, skipping', filename)
                    continue

                # Skip if can't continue (max steps)
                if not plan.can_continue():
                    logger.warning('Plan %s cannot continue, marking complete', filename)
                    plan.mark_complete()

                logger.info(
                    'Stepping plan %s (step %d/%d)',
                    filename,
                    len(plan.steps_taken) + 1,
                    plan.max_steps,
                )

                # Execute step(s) - use AutonomousLoop if available for multi-step
                if self._autonomous_loop is not None:
                    # Build state-aware prompt template
                    state_template = RESEARCH_PROMPT_TEMPLATE
                    plan = self._autonomous_loop.run_until_done(plan, state_template)
                else:
                    # Single-step mode (existing behavior)
                    plan = self._research_skill.step(plan)

                # Save updated plan
                updated_content = plan.to_markdown()
                self._vault_manager.write_task_file(filename, updated_content, 'Plans')

                logger.info(
                    'Plan %s updated: status=%s, steps=%d',
                    filename,
                    plan.status,
                    len(plan.steps_taken),
                )

                # If complete, generate report
                if plan.is_complete():
                    self._generate_report(plan, filename)

                count += 1

            except Exception as e:
                logger.error('Failed to process plan %s: %s', filename, e)
                if self._log_writer:
                    self._log_writer.log_action(
                        component='research_handler',
                        action='step_plan',
                        result='failure',
                        input_data={'plan_file': filename},
                        error=str(e),
                    )

        return count

    def _generate_report(self, plan: ResearchPlan, plan_filename: str) -> None:
        """Generate a final research report and archive the plan.

        Args:
            plan: The completed ResearchPlan.
            plan_filename: Filename of the plan file.
        """
        plan_id = plan.plan_id or 'unknown'

        try:
            # Generate report content
            report_content = self._build_report(plan)
            report_filename = f'{self.REPORT_PREFIX}{plan_id}.md'

            # Write report to /Done
            self._vault_manager.write_task_file(report_filename, report_content, 'Done')

            logger.info('Generated research report: %s', report_filename)

            # Archive plan to /Done (create plans subfolder if needed)
            done_plans = self._vault_manager.vault_path / 'Done' / 'plans'
            done_plans.mkdir(parents=True, exist_ok=True)

            source_path = self._vault_manager.vault_path / 'Plans' / plan_filename
            dest_path = done_plans / plan_filename

            # Move the plan file
            if source_path.exists():
                source_path.replace(dest_path)
                logger.info('Archived plan to: %s', dest_path)

            # Log the action
            if self._log_writer:
                self._log_writer.log_action(
                    component='research_handler',
                    action='generate_report',
                    result='success',
                    input_data={'plan_file': plan_filename},
                    output_data={'report_file': report_filename},
                )

        except Exception as e:
            logger.error('Failed to generate report for %s: %s', plan_filename, e)
            if self._log_writer:
                self._log_writer.log_action(
                    component='research_handler',
                    action='generate_report',
                    result='failure',
                    input_data={'plan_file': plan_filename},
                    error=str(e),
                )

    def _build_report(self, plan: ResearchPlan) -> str:
        """Build the report Markdown content.

        Args:
            plan: The completed ResearchPlan.

        Returns:
            Markdown string for the report.
        """
        metadata: dict[str, Any] = {
            'type': 'research_report',
            'plan_id': plan.plan_id,
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'complete',
            'steps_taken': len(plan.steps_taken),
        }

        # Build body
        body_lines = [
            f'# Research Report: {plan.request}',
            '',
            '## Original Question',
            '',
            plan.request,
            '',
            '## Steps Taken',
            '',
        ]

        for i, step in enumerate(plan.steps_taken, 1):
            body_lines.append(f'{i}. {step}')

        body_lines.extend(['', '## Findings', ''])

        if plan.gathered_info:
            for i, info in enumerate(plan.gathered_info, 1):
                body_lines.append(f'### Finding {i}')
                body_lines.append('')
                body_lines.append(info)
                body_lines.append('')
        else:
            body_lines.append('_No findings were gathered._')
            body_lines.append('')

        body_lines.extend(
            [
                '## Summary',
                '',
                f'Research completed in {len(plan.steps_taken)} steps.',
                '',
            ]
        )

        body = '\n'.join(body_lines)
        return generate_frontmatter(metadata, body)

    def _extract_question(self, body: str, metadata: dict[str, Any]) -> str | None:
        """Extract the research question from request content.

        Args:
            body: The Markdown body content.
            metadata: The frontmatter metadata.

        Returns:
            The research question, or None if not found.
        """
        # Try to find a question in the body
        # Look for "## Question" or "## Request" headers
        lines = body.split('\n')

        in_question_section = False
        question_lines: list[str] = []

        for line in lines:
            # Check for section headers
            if line.startswith('## '):
                header = line[3:].lower().strip()
                if header in ('question', 'request', 'research question'):
                    in_question_section = True
                    continue
                elif in_question_section:
                    # End of question section
                    break

            if in_question_section and line.strip():
                question_lines.append(line.strip())

        if question_lines:
            return ' '.join(question_lines)

        # Fallback: use subject from metadata
        if 'subject' in metadata:
            return metadata['subject']

        # Fallback: use first non-empty, non-header line
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                return stripped

        return None
