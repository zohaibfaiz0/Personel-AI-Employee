"""Central orchestrator coordinating the AI Employee pipeline.

This module provides the Orchestrator class that coordinates all
components of the AI Employee system. It implements the core
processing loop that moves files through the vault state machine.

Processing Pipeline:
    /Inbox → /Needs_Action → /Plans + /Pending_Approval
                                      ↓ (human approval)
                               /Approved → /In_Progress → /Done

Cycle Steps (in order):
    1. _recover_in_progress() — first cycle only, handles crash recovery
    2. _process_inbox() — move new items to Needs_Action
    3. _process_needs_action() — invoke Claude, create plans + approvals
    4. _process_approved() — execute approved actions
    5. _check_expired_approvals() — expire stale approval requests

Error Isolation:
    Each step and each file within a step is independently
    error-isolated. Failures are logged but never stop processing.

Singleton Enforcement:
    PID-based lock file at vault/.internal/orchestrator.lock
    prevents multiple orchestrator instances per vault.

Agent Mode:
    The orchestrator supports two agent modes (cloud and local):
    - Cloud: Drafts plans and approval requests, never executes
    - Local: Approves and executes, has access to secrets

Usage:
    >>> from ai_employee.orchestrator.orchestrator import Orchestrator
    >>> from ai_employee.agent_config import get_agent_config
    >>>
    >>> agent_config = get_agent_config()
    >>> orchestrator = Orchestrator(vm, lw, claude, handler, executor, agent_config=agent_config)
    >>> orchestrator.run()  # Blocks until stop() is called
"""

import logging
import os
import time
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.agent_config import AgentConfig, get_agent_config
from ai_employee.orchestrator.research_handler import ResearchHandler

if TYPE_CHECKING:
    from pathlib import Path
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.exceptions import AIEmployeeError, ConfigurationError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.orchestrator.scheduler import Scheduler
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import (
    generate_frontmatter,
    parse_frontmatter,
    update_frontmatter,
)
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class Orchestrator:
    """Central coordinator for the AI Employee pipeline.

    The orchestrator is the core processing engine. It runs a continuous
    loop scanning vault folders and processing files through the state
    machine. Each cycle:
    1. Moves new items from /Inbox to /Needs_Action
    2. Invokes Claude reasoning on items in /Needs_Action
    3. Executes approved actions from /Approved
    4. Expires stale approval requests

    Singleton enforcement prevents multiple orchestrators from running
    against the same vault simultaneously via a PID-based lock file.

    Error isolation ensures that failures in one step or one file
    never stop the processing of other steps or files.

    Agent Mode:
        The orchestrator operates in one of two modes:
        - cloud: Drafts plans and approval requests, never executes
        - local: Approves and executes, has access to secrets

        The mode determines which tasks the orchestrator processes
        and whether it can execute approved actions.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _claude_interface: ClaudeInterface for AI reasoning.
        _approval_handler: ApprovalHandler for creating approval requests.
        _action_executor: ActionExecutor for executing approved actions.
        _agent_config: AgentConfig for agent mode settings.
        _scan_interval: Seconds between processing cycles.
        _max_items_per_cycle: Max files to process per step per cycle.
        _running: Whether the orchestrator is actively running.
        _first_cycle: Whether the next cycle is the first (triggers recovery).
        _lock_file: Path to the lock file.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        claude_interface: ClaudeInterface,
        approval_handler: ApprovalHandler,
        action_executor: ActionExecutor,
        agent_config: AgentConfig | None = None,
        scan_interval: int = 10,
        max_items_per_cycle: int = 5,
        research_handler: ResearchHandler | None = None,
        linkedin_skill: Any | None = None,
        task_reasoning_skill: Any | None = None,
        ceo_briefing_skill: Any | None = None,
        twitter_skill: Any | None = None,
        facebook_skill: Any | None = None,
        instagram_skill: Any | None = None,
        whatsapp_skill: Any | None = None,
    ) -> None:
        """Initialize the Orchestrator.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            claude_interface: ClaudeInterface for AI reasoning.
            approval_handler: ApprovalHandler for creating approval files.
            action_executor: ActionExecutor for executing approved actions.
            agent_config: AgentConfig for agent mode settings. If None,
                uses get_agent_config() to load from environment.
            scan_interval: Seconds between processing cycles. Default 10.
            max_items_per_cycle: Max files to process per step per cycle. Default 5.
            research_handler: Optional ResearchHandler for research tasks.
            linkedin_skill: Optional LinkedInPosterSkill for generating LinkedIn posts.
            task_reasoning_skill: Optional TaskReasoningSkill for general task analysis.
            ceo_briefing_skill: Optional CEOBriefingSkill for generating CEO briefings.
            twitter_skill: Optional TwitterPosterSkill for generating Twitter posts.
            facebook_skill: Optional FacebookPosterSkill for generating Facebook posts.
            instagram_skill: Optional InstagramPosterSkill for generating Instagram posts.
            whatsapp_skill: Optional WhatsAppReplySkill for generating WhatsApp replies.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._claude_interface = claude_interface
        self._approval_handler = approval_handler
        self._action_executor = action_executor
        self._agent_config = agent_config if agent_config is not None else get_agent_config()
        self._scan_interval = scan_interval
        self._max_items_per_cycle = max_items_per_cycle
        self._research_handler = research_handler
        self._linkedin_skill = linkedin_skill
        self._task_reasoning_skill = task_reasoning_skill
        self._ceo_briefing_skill = ceo_briefing_skill
        self._twitter_skill = twitter_skill
        self._facebook_skill = facebook_skill
        self._instagram_skill = instagram_skill
        self._whatsapp_skill = whatsapp_skill
        self._running = False
        self._first_cycle = True
        self._lock_file: Path | None = None
        self._logger = logging.getLogger('orchestrator')

        # Initialize scheduler
        self._scheduler = Scheduler(vault_manager.vault_path)
        self._scheduler.load_schedules()

        # Log agent mode
        self._logger.info(
            'Orchestrator initialized for %s agent (ID: %s)',
            self._agent_config.agent_mode.upper(),
            self._agent_config.agent_id,
        )

    def run(self) -> None:
        """Run the orchestrator main loop.

        Acquires the singleton lock, then enters a loop calling
        run_single_cycle() followed by an interruptible sleep.
        Exits when stop() is called. Releases lock in finally block.

        Raises:
            ConfigurationError: If another orchestrator instance is running.
        """
        self._acquire_lock()
        self._running = True
        self._logger.info(
            'Orchestrator started (mode=%s, agent_id=%s, interval=%ds)',
            self._agent_config.agent_mode.upper(),
            self._agent_config.agent_id,
            self._scan_interval,
        )

        try:
            while self._running:
                self.run_single_cycle()
                self._sleep_interruptible(self._scan_interval)
        finally:
            self._running = False
            self._release_lock()
            self._logger.info('Orchestrator stopped')

    def run_single_cycle(self) -> dict[str, int]:
        """Execute one complete processing cycle.

        Calls all processing steps in order. Each step is independently
        error-isolated — failure in one step does not prevent others.

        On the first cycle, also runs _recover_in_progress() to handle
        any files orphaned by a previous crash.

        Returns:
            Dict mapping step names to counts of items processed.
            Example: {'inbox': 2, 'needs_action': 1, 'approved': 0, 'expired': 0}
        """
        self._logger.debug('Starting processing cycle')
        results: dict[str, int] = {}

        # Recovery on first cycle only
        if self._first_cycle:
            try:
                results['recovered'] = self._recover_in_progress()
            except Exception as e:
                self._logger.error('Recovery step failed: %s', e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='recover_in_progress',
                    result='failure',
                    error=str(e),
                )
                results['recovered'] = 0
            self._first_cycle = False

        # Processing steps — each independently error-isolated
        # Research inbox runs first to catch research requests before they're moved
        steps: list[tuple[str, Any]] = [
            ('scheduled', self._process_scheduled_tasks),
            ('research_inbox', self._process_research_inbox),
            ('inbox', self._process_inbox),
            ('research_plans', self._process_research_plans),
            ('needs_action', self._process_needs_action),
            ('approved', self._process_approved),
            ('expired', self._check_expired_approvals),
        ]

        for step_name, step_func in steps:
            try:
                results[step_name] = step_func()
            except Exception as e:
                self._logger.error('Step %s failed: %s', step_name, e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action=f'step_{step_name}',
                    result='failure',
                    error=str(e),
                )
                results[step_name] = 0

        total = sum(results.values())
        if total > 0:
            self._logger.info(
                'Cycle complete: %s',
                ', '.join(f'{k}={v}' for k, v in results.items() if v > 0),
            )
        else:
            self._logger.debug('Cycle complete: no items processed')

        return results

    def stop(self) -> None:
        """Signal the orchestrator to stop after the current cycle.

        Sets _running to False. The run() loop will exit after the
        current sleep interval completes (checked every 0.5s).
        """
        self._logger.info('Stop requested')
        self._running = False

    @property
    def is_running(self) -> bool:
        """Whether the orchestrator is currently running."""
        return self._running

    def _process_inbox(self) -> int:
        """Move new items from /Inbox to /Needs_Action.

        Scans /Inbox for .md files, sorted by priority (highest first).
        Checks if this agent should handle each task based on task type
        and domain. Moves up to max_items_per_cycle files to /Needs_Action.
        Errors on individual files are logged and skipped.

        Returns:
            Number of files successfully moved.
        """
        files = self._vault_manager.scan_folder('Inbox', sort_by_priority=True)
        count = 0

        for file_path in files[: self._max_items_per_cycle]:
            filename = file_path.name
            try:
                # Read file to check task type and domain
                content = self._vault_manager.read_task_file(filename, 'Inbox')
                metadata, _body = parse_frontmatter(content)
                task_type = metadata.get('type', 'unknown')
                domain = metadata.get('domain')

                # Check if this agent should handle this task
                if not self._agent_config.owns_task_type(task_type):
                    self._logger.debug(
                        'Skipping %s — task type %s not owned by %s agent',
                        filename,
                        task_type,
                        self._agent_config.agent_mode,
                    )
                    continue

                if not self._agent_config.owns_domain(domain):
                    self._logger.debug(
                        'Skipping %s — domain %s not owned by %s agent',
                        filename,
                        domain,
                        self._agent_config.agent_mode,
                    )
                    continue

                # Move to Needs_Action
                self._vault_manager.move_task(filename, 'Inbox', 'Needs_Action')
                self._logger.info('Moved %s: Inbox → Needs_Action', filename)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_inbox',
                    result='success',
                    input_data={'file': filename, 'task_type': task_type, 'domain': domain},
                    output_data={'destination': 'Needs_Action'},
                )
                count += 1
            except VaultError as e:
                self._logger.error('Failed to move %s to Needs_Action: %s', filename, e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_inbox',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )

        return count

    def _process_needs_action(self) -> int:
        """Process items in /Needs_Action via Claude reasoning.

        For each file in /Needs_Action (up to max_items_per_cycle):
        1. Read task content and parse frontmatter
        2. If linkedin_post task and LinkedIn skill available, generate post content
        3. Otherwise, invoke Claude reasoning via ClaudeInterface
        4. Write plan file to /Plans (with frontmatter)
        5. Create approval requests via ApprovalHandler
        6. Move original task file from /Needs_Action to /Plans

        If Claude fails on a file, that file is skipped (stays in
        /Needs_Action for retry on next cycle). Other files continue.

        Returns:
            Number of files successfully processed.
        """
        files = self._vault_manager.scan_folder(
            'Needs_Action',
            sort_by_priority=True,
        )
        count = 0

        for file_path in files[: self._max_items_per_cycle]:
            filename = file_path.name
            try:
                # 1. Read task content
                content = self._vault_manager.read_task_file(filename, 'Needs_Action')
                metadata, _body = parse_frontmatter(content)
                task_type = metadata.get('type', 'unknown')

                # 2. Check if this is a LinkedIn post task with skill available
                if task_type == 'linkedin_post' and self._linkedin_skill is not None:
                    # Extract template/context from task if available
                    template = metadata.get('template', '')
                    description = metadata.get('description', '')
                    context = f'{description}\n\n{template}' if description or template else ''

                    # Generate LinkedIn post content
                    post_result = self._linkedin_skill.generate_post(context=context)

                    if post_result.get('generated') == 'true' and post_result.get('content'):
                        # Create plan file
                        plan_filename = f'PLAN_{filename}'
                        plan_metadata: dict[str, Any] = {
                            'type': 'plan',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'planned',
                            'source': 'linkedin_skill',
                            'task_file': filename,
                            'agent': self._agent_config.agent_id,
                        }
                        # Mark as draft if cloud agent
                        if not self._agent_config.can_execute:
                            plan_metadata['draft'] = True

                        plan_body = (
                            f'### Analysis\n\n'
                            f'Generated LinkedIn post content for scheduled task.\n\n'
                            f'### Priority Assessment\n\n'
                            f'{metadata.get("priority", "medium")}\n\n'
                            f'### Recommended Actions\n\n'
                            f'Post the generated content to LinkedIn.\n\n'
                            f'### Generated Content\n\n'
                            f'{post_result["content"]}\n'
                        )
                        plan_content = generate_frontmatter(plan_metadata, plan_body)
                        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                        # Create approval request with proposed action
                        # Pass draft=True if cloud agent
                        is_draft = not self._agent_config.can_execute
                        self._approval_handler.create_approval_request(
                            action_type='external_api',
                            task_file=filename,
                            plan_file=plan_filename,
                            description='Post content to LinkedIn',
                            risk_level='medium',
                            reasoning='Scheduled LinkedIn post generated by AI',
                            details={
                                'platform': 'linkedin',
                                'content': post_result['content'],
                                'visibility': post_result.get('visibility', 'PUBLIC'),
                            },
                            draft=is_draft,
                            drafted_by=self._agent_config.agent_id if is_draft else None,
                        )

                        # Move original task to Plans
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated LinkedIn post, created approval',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_linkedin_post',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type},
                            output_data={
                                'plan_file': plan_filename,
                                'content_length': len(post_result['content']),
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'LinkedIn post generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 2b. Check if this is a CEO briefing task with skill available
                if (
                    task_type in ('ceo_briefing', 'accounting_audit')
                    and self._ceo_briefing_skill is not None
                ):
                    # Generate CEO briefing
                    period = metadata.get('period', 'week')
                    briefing_result = self._ceo_briefing_skill.generate_briefing(period=period)

                    if briefing_result.get('generated') == 'true' and briefing_result.get(
                        'briefing_text'
                    ):
                        # Create briefing report directly in Done (no approval needed)
                        timestamp = datetime.now(UTC).strftime('%Y-%m-%d')
                        report_filename = f'CEO_BRIEFING_{timestamp}.md'
                        report_metadata: dict[str, Any] = {
                            'type': 'ceo_briefing',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'complete',
                            'period': period,
                            'source': 'ceo_briefing_skill',
                            'task_file': filename,
                        }
                        report_body = briefing_result['briefing_text']
                        report_content = generate_frontmatter(report_metadata, report_body)
                        self._vault_manager.write_task_file(report_filename, report_content, 'Done')

                        # Move original task to Plans (state machine requires Needs_Action -> Plans)
                        # The report is already in Done, task stays in Plans as record
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated CEO briefing report',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_ceo_briefing',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type, 'period': period},
                            output_data={
                                'report_file': report_filename,
                                'briefing_length': len(briefing_result['briefing_text']),
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'CEO briefing generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 2c. Check if this is a Twitter post task with skill available
                if task_type == 'twitter_post' and self._twitter_skill is not None:
                    # Extract template/context from task if available
                    template = metadata.get('template', '')
                    description = metadata.get('description', '')
                    context = f'{description}\n\n{template}' if description or template else ''

                    # Generate Twitter post content
                    tweet_result = self._twitter_skill.generate_tweet(context=context)

                    if tweet_result.get('generated') == 'true' and tweet_result.get('text'):
                        # Create plan file
                        plan_filename = f'PLAN_{filename}'
                        plan_metadata = {
                            'type': 'plan',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'planned',
                            'source': 'twitter_skill',
                            'task_file': filename,
                            'agent': self._agent_config.agent_id,
                        }
                        # Mark as draft if cloud agent
                        if not self._agent_config.can_execute:
                            plan_metadata['draft'] = True

                        plan_body = (
                            f'### Analysis\n\n'
                            f'Generated Twitter post content for scheduled task.\n\n'
                            f'### Priority Assessment\n\n'
                            f'{metadata.get("priority", "medium")}\n\n'
                            f'### Recommended Actions\n\n'
                            f'Post the generated content to Twitter/X.\n\n'
                            f'### Generated Content\n\n'
                            f'{tweet_result["text"]}\n'
                        )
                        plan_content = generate_frontmatter(plan_metadata, plan_body)
                        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                        # Create approval request with proposed action
                        # Pass draft=True if cloud agent
                        is_draft = not self._agent_config.can_execute
                        self._approval_handler.create_approval_request(
                            action_type='twitter_post',
                            task_file=filename,
                            plan_file=plan_filename,
                            description='Post content to Twitter/X',
                            risk_level='medium',
                            reasoning='Scheduled Twitter post generated by AI',
                            details={
                                'platform': 'twitter',
                                'text': tweet_result['text'],
                            },
                            draft=is_draft,
                            drafted_by=self._agent_config.agent_id if is_draft else None,
                        )

                        # Move original task to Plans
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated Twitter post, created approval',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_twitter_post',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type},
                            output_data={
                                'plan_file': plan_filename,
                                'text_length': len(tweet_result['text']),
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'Twitter post generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 2d. Check if this is a Facebook post task with skill available
                if task_type == 'facebook_post' and self._facebook_skill is not None:
                    # Extract template/context from task if available
                    template = metadata.get('template', '')
                    description = metadata.get('description', '')
                    context = f'{description}\n\n{template}' if description or template else ''

                    # Generate Facebook post content
                    post_result = self._facebook_skill.generate_post(context=context)

                    if post_result.get('generated') == 'true' and post_result.get('message'):
                        # Create plan file
                        plan_filename = f'PLAN_{filename}'
                        plan_metadata_fb: dict[str, Any] = {
                            'type': 'plan',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'planned',
                            'source': 'facebook_skill',
                            'task_file': filename,
                            'agent': self._agent_config.agent_id,
                        }
                        # Mark as draft if cloud agent
                        if not self._agent_config.can_execute:
                            plan_metadata_fb['draft'] = True

                        plan_body = (
                            f'### Analysis\n'
                            f'Generated Facebook post content for scheduled task.\n\n'
                            f'### Priority Assessment\n'
                            f'{metadata.get("priority", "medium")}\n\n'
                            f'### Recommended Actions\n'
                            f'Post the generated content to Facebook.\n\n'
                            f'### Generated Content\n'
                            f'{post_result["message"]}\n'
                        )
                        if post_result.get('image_suggestion'):
                            plan_body += (
                                f'\n\n**Suggested Image:** {post_result["image_suggestion"]}\n'
                            )

                        plan_content = generate_frontmatter(plan_metadata_fb, plan_body)
                        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                        # Create approval request with proposed action
                        # Pass draft=True if cloud agent
                        is_draft = not self._agent_config.can_execute
                        self._approval_handler.create_approval_request(
                            action_type='facebook_post',
                            task_file=filename,
                            plan_file=plan_filename,
                            description='Post content to Facebook',
                            risk_level='medium',
                            reasoning='Scheduled Facebook post generated by AI',
                            details={
                                'platform': 'facebook',
                                'message': post_result['message'],
                                'image_suggestion': post_result.get('image_suggestion'),
                            },
                            draft=is_draft,
                            drafted_by=self._agent_config.agent_id if is_draft else None,
                        )

                        # Move original task to Plans
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated Facebook post, created approval',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_facebook_post',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type},
                            output_data={
                                'plan_file': plan_filename,
                                'message_length': len(post_result['message']),
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'Facebook post generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 2e. Check if this is an Instagram post task with skill available
                if task_type == 'instagram_post' and self._instagram_skill is not None:
                    # Extract template/context from task if available
                    template = metadata.get('template', '')
                    description = metadata.get('description', '')
                    context = f'{description}\n\n{template}' if description or template else ''

                    # Generate Instagram post content
                    post_result = self._instagram_skill.generate_post(context=context)

                    if post_result.get('generated') == 'true' and post_result.get('caption'):
                        # Create plan file
                        plan_filename = f'PLAN_{filename}'
                        plan_metadata_ig: dict[str, Any] = {
                            'type': 'plan',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'planned',
                            'source': 'instagram_skill',
                            'task_file': filename,
                            'agent': self._agent_config.agent_id,
                        }
                        # Mark as draft if cloud agent
                        if not self._agent_config.can_execute:
                            plan_metadata_ig['draft'] = True

                        caption = post_result['caption']
                        hashtags = post_result.get('hashtags')
                        image_suggestion = post_result.get('image_suggestion')
                        plan_body = (
                            f'### Analysis\n'
                            f'Generated Instagram post content for scheduled task.\n\n'
                            f'### Priority Assessment\n'
                            f'{metadata.get("priority", "medium")}\n\n'
                            f'### Recommended Actions\n'
                            f'Post the generated content to Instagram.\n\n'
                            f'### Generated Content\n'
                            f'{caption}\n'
                        )
                        if hashtags:
                            plan_body += f'\n\n**Hashtags:** {hashtags}\n'
                        if image_suggestion:
                            plan_body += f'\n\n**Suggested Image:** {image_suggestion}\n'

                        plan_body += (
                            '\n\n**Note:** Instagram API requires a public image URL. '
                            'Before approving, add an image URL to proposed_action with `image_url` key.\n'
                        )

                        plan_content = generate_frontmatter(plan_metadata_ig, plan_body)
                        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                        # Create approval request with proposed action
                        # Pass draft=True if cloud agent
                        is_draft = not self._agent_config.can_execute
                        self._approval_handler.create_approval_request(
                            action_type='instagram_post',
                            task_file=filename,
                            plan_file=plan_filename,
                            description='Post content to Instagram',
                            risk_level='medium',
                            reasoning='Scheduled Instagram post generated by AI. Instagram requires a public image URL.',
                            details={
                                'platform': 'instagram',
                                'caption': caption,
                                'hashtags': hashtags,
                                'image_suggestion': image_suggestion,
                            },
                            draft=is_draft,
                            drafted_by=self._agent_config.agent_id if is_draft else None,
                        )

                        # Move original task to Plans
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated Instagram post, created approval',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_instagram_post',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type},
                            output_data={
                                'plan_file': plan_filename,
                                'caption_length': len(caption),
                                'hashtags': hashtags,
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'Instagram post generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 2f. Check if this is a WhatsApp task with skill available (LOCAL agent only)
                if (
                    task_type == 'whatsapp'
                    and self._whatsapp_skill is not None
                    and self._agent_config.can_execute
                ):
                    # Extract message details from task
                    from_name = metadata.get('from_name', 'Unknown')
                    from_number = metadata.get('from_number', '')
                    message_text = ''

                    # Extract message text from body
                    if '## Content' in content:
                        parts = content.split('## Content')
                        if len(parts) > 1:
                            message_text = parts[1].split('\n\n')[0].strip()

                    # Generate reply
                    reply_result = self._whatsapp_skill.generate_reply(
                        message_text=message_text,
                        sender_name=from_name,
                        to_number=from_number,
                    )

                    if reply_result.get('generated') == 'true' and reply_result.get('reply_text'):
                        # Create plan file
                        plan_filename = f'PLAN_{filename}'
                        plan_metadata_wa: dict[str, Any] = {
                            'type': 'plan',
                            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                            'status': 'planned',
                            'source': 'whatsapp_skill',
                            'task_file': filename,
                            'agent': self._agent_config.agent_id,
                        }
                        plan_body = (
                            f'### Analysis\n'
                            f'Generated WhatsApp reply for message from {from_name}.\n\n'
                            f'### Priority Assessment\n'
                            f'{metadata.get("priority", "medium")}\n\n'
                            f'### Recommended Actions\n'
                            f'Send the generated reply to {from_name}.\n\n'
                            f'### Generated Reply\n'
                            f'{reply_result["reply_text"]}\n'
                        )
                        plan_content = generate_frontmatter(plan_metadata_wa, plan_body)
                        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                        # Create approval request
                        self._approval_handler.create_approval_request(
                            action_type='send_whatsapp',
                            task_file=filename,
                            plan_file=plan_filename,
                            description=f'Send WhatsApp reply to {from_name}',
                            risk_level='low',
                            reasoning='AI-generated reply to incoming WhatsApp message',
                            details={
                                'to': from_number,
                                'message': reply_result['reply_text'],
                                'recipient_name': from_name,
                            },
                        )

                        # Move original task to Plans
                        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                        self._logger.info(
                            'Processed %s: generated WhatsApp reply, created approval',
                            filename,
                        )
                        self._log_writer.log_action(
                            component='orchestrator',
                            action='process_whatsapp',
                            result='success',
                            input_data={'file': filename, 'task_type': task_type},
                            output_data={
                                'plan_file': plan_filename,
                                'reply_length': len(reply_result['reply_text']),
                            },
                        )
                        count += 1
                        continue  # Skip standard reasoning

                    # If generation failed, fall through to standard reasoning
                    self._logger.warning(
                        'WhatsApp reply generation failed for %s, using standard reasoning',
                        filename,
                    )

                # 3. Invoke Claude reasoning (standard path)
                # Use TaskReasoningSkill if available, otherwise fall back to direct call
                domain = metadata.get('domain')
                if self._task_reasoning_skill is not None:
                    result = self._task_reasoning_skill.analyze(content, task_type, domain)
                else:
                    result = self._claude_interface.reason_about_task(content, task_type, domain)

                # 4. Write plan file to /Plans
                plan_filename = f'PLAN_{filename}'
                plan_metadata = {
                    'type': 'plan',
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'planned',
                    'source': 'claude',
                    'task_file': filename,
                    'agent': self._agent_config.agent_id,
                }
                # Mark as draft if cloud agent
                if not self._agent_config.can_execute:
                    plan_metadata['draft'] = True

                plan_body = (
                    f'### Analysis\n\n{result.analysis}\n\n'
                    f'### Priority Assessment\n\n{result.priority_assessment}\n\n'
                    f'### Recommended Actions\n\n{result.recommended_actions}\n'
                )
                plan_content = generate_frontmatter(plan_metadata, plan_body)
                self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

                # 5. Create approval requests
                # Pass draft=True if cloud agent
                is_draft = not self._agent_config.can_execute
                for approval_data in result.approval_requests:
                    self._approval_handler.create_approval_request(
                        action_type=approval_data.get('action_type', 'unknown'),
                        task_file=filename,
                        plan_file=plan_filename,
                        description=approval_data.get('description', ''),
                        risk_level=approval_data.get('risk_level', 'medium'),
                        draft=is_draft,
                        drafted_by=self._agent_config.agent_id if is_draft else None,
                    )

                # 6. Move original task to Plans
                self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

                self._logger.info(
                    'Processed %s: created plan + %d approval(s)',
                    filename,
                    len(result.approval_requests),
                )
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_needs_action',
                    result='success',
                    input_data={'file': filename, 'task_type': task_type},
                    output_data={
                        'plan_file': plan_filename,
                        'approval_count': len(result.approval_requests),
                        'duration_ms': result.duration_ms,
                    },
                )
                count += 1

            except AIEmployeeError as e:
                self._logger.error('Failed to process %s: %s', filename, e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_needs_action',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )
            except Exception as e:
                self._logger.error('Unexpected error processing %s: %s', filename, e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_needs_action',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )

        return count

    def _process_approved(self) -> int:
        """Execute approved actions from /Approved.

        For each file in /Approved, calls ActionExecutor.execute()
        which handles the full In_Progress → Done pipeline.

        Cloud agents skip this step entirely — they cannot execute.

        Returns:
            Number of files successfully executed.
        """
        # Cloud agent cannot execute
        if not self._agent_config.can_execute:
            files = self._vault_manager.scan_folder('Approved')
            if files:
                self._logger.debug(
                    'Skipping %d approved action(s) — %s agent cannot execute',
                    len(files),
                    self._agent_config.agent_mode,
                )
            return 0

        files = self._vault_manager.scan_folder('Approved')
        count = 0

        for file_path in files:
            filename = file_path.name
            try:
                success = self._action_executor.execute(filename)
                if success:
                    count += 1
                    self._logger.info('Executed approved action: %s', filename)
                    self._log_writer.log_action(
                        component='orchestrator',
                        action='process_approved',
                        result='success',
                        input_data={'file': filename},
                    )
                else:
                    self._logger.warning(
                        'Action executor returned failure for %s',
                        filename,
                    )
                    self._log_writer.log_action(
                        component='orchestrator',
                        action='process_approved',
                        result='failure',
                        input_data={'file': filename},
                        error='Action executor returned False',
                    )
            except Exception as e:
                self._logger.error(
                    'Failed to execute approved action %s: %s',
                    filename,
                    e,
                )
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_approved',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )

        return count

    def _check_expired_approvals(self) -> int:
        """Move expired approval requests to /Rejected.

        Scans /Pending_Approval, parses each file's frontmatter,
        checks if the 'expires' timestamp is past. If expired,
        sets rejected_reason='expired' and moves to /Rejected.

        Returns:
            Number of expired approvals moved to Rejected.
        """
        files = self._vault_manager.scan_folder('Pending_Approval')
        count = 0

        for file_path in files:
            filename = file_path.name
            try:
                content = self._vault_manager.read_task_file(
                    filename,
                    'Pending_Approval',
                )
                metadata, _body = parse_frontmatter(content)
                approval = ApprovalRequest.from_frontmatter(metadata)

                if approval.is_expired():
                    # Set rejection reason before moving
                    updated_content = update_frontmatter(
                        content,
                        {'rejected_reason': 'expired'},
                    )
                    self._vault_manager.write_task_file(
                        filename,
                        updated_content,
                        'Pending_Approval',
                    )

                    # Move to Rejected (move_task updates status to 'rejected')
                    self._vault_manager.move_task(
                        filename,
                        'Pending_Approval',
                        'Rejected',
                    )

                    self._logger.info('Expired approval moved to Rejected: %s', filename)
                    self._log_writer.log_action(
                        component='orchestrator',
                        action='expire_approval',
                        result='success',
                        input_data={'file': filename},
                        output_data={'reason': 'expired'},
                    )
                    count += 1

            except (VaultError, ValueError) as e:
                self._logger.error(
                    'Failed to check expiry for %s: %s',
                    filename,
                    e,
                )
                self._log_writer.log_action(
                    component='orchestrator',
                    action='expire_approval',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )

        return count

    def _process_scheduled_tasks(self) -> int:
        """Process scheduled tasks and create task files.

        Checks the scheduler for due tasks and creates task files
        in /Inbox for each triggered schedule.

        Returns:
            Number of scheduled tasks created.
        """
        due_tasks = self._scheduler.check_and_get_due_tasks()
        count = 0

        for task_payload in due_tasks:
            try:
                # Extract task details
                schedule_id = task_payload.pop('_schedule_id', 'unknown')
                triggered_at = task_payload.pop('_triggered_at', '')
                task_type = task_payload.get('type', 'scheduled_task')
                description = task_payload.get('description', '')
                priority = task_payload.get('priority', 'medium')

                # Generate filename
                timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
                filename = f'SCHEDULED_{schedule_id}_{timestamp}.md'

                # Build frontmatter
                metadata: dict[str, Any] = {
                    'type': task_type,
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'pending',
                    'priority': priority,
                    'source': 'scheduler',
                    'schedule_id': schedule_id,
                    'triggered_at': triggered_at,
                }

                # Build body
                body_lines = [
                    f'# Scheduled Task: {description}',
                    '',
                    f'**Schedule ID:** {schedule_id}',
                    f'**Triggered:** {triggered_at}',
                    '',
                    '## Task Details',
                    '',
                ]

                # Add any additional task fields
                for key, value in task_payload.items():
                    if key not in ('type', 'description', 'priority'):
                        body_lines.append(f'- **{key}:** {value}')

                body_lines.extend(
                    [
                        '',
                        '## Suggested Actions',
                        '',
                        '- [ ] Review task requirements',
                        '- [ ] Complete the task',
                        '- [ ] Mark as done when complete',
                    ]
                )

                body = '\n'.join(body_lines)
                content = generate_frontmatter(metadata, body)

                # Write to Inbox
                self._vault_manager.write_task_file(filename, content, 'Inbox')

                self._logger.info('Created scheduled task: %s', filename)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_scheduled',
                    result='success',
                    input_data={'schedule_id': schedule_id},
                    output_data={'file': filename},
                )
                count += 1

            except Exception as e:
                self._logger.error('Failed to create scheduled task: %s', e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_scheduled',
                    result='failure',
                    input_data={'schedule_id': task_payload.get('_schedule_id', 'unknown')},
                    error=str(e),
                )

        return count

    def _process_research_inbox(self) -> int:
        """Process research requests in Inbox and create plans.

        Delegates to ResearchHandler if available.

        Returns:
            Number of research plans created.
        """
        if self._research_handler is None:
            return 0

        try:
            count = self._research_handler.process_inbox()
            if count > 0:
                self._logger.info('Created %d research plan(s)', count)
            return count
        except Exception as e:
            self._logger.error('Failed to process research inbox: %s', e)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_research_inbox',
                result='failure',
                error=str(e),
            )
            return 0

    def _process_research_plans(self) -> int:
        """Process active research plans.

        Delegates to ResearchHandler if available. Each call
        does ONE step per plan (non-blocking).

        Returns:
            Number of research plans stepped.
        """
        if self._research_handler is None:
            return 0

        try:
            count = self._research_handler.process_active_plans()
            if count > 0:
                self._logger.info('Stepped %d research plan(s)', count)
            return count
        except Exception as e:
            self._logger.error('Failed to process research plans: %s', e)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_research_plans',
                result='failure',
                error=str(e),
            )
            return 0

    def _recover_in_progress(self) -> int:
        """Recover orphaned files in /In_Progress from a previous crash.

        Called only on the first cycle after startup. Moves any files
        found in this agent's In_Progress subfolder (and top-level for
        backward compatibility) back to /Needs_Action for re-processing.
        Does NOT touch files in other agent's In_Progress folders.

        Returns:
            Number of files recovered.
        """
        # Scan this agent's In_Progress subfolder AND top-level for backward compatibility
        files = self._vault_manager.scan_in_progress(agent_id=self._agent_config.agent_id)
        if not files:
            return 0

        self._logger.warning(
            'Found %d orphaned file(s) in In_Progress, recovering...',
            len(files),
        )
        count = 0

        for file_path in files:
            filename = file_path.name
            try:
                # Read file content and check agent ownership
                content = file_path.read_text(encoding='utf-8')
                metadata, _ = parse_frontmatter(content)
                file_agent = metadata.get('agent')

                # Only recover files that belong to this agent
                # If agent field is not set (backward compatibility), recover anyway
                if file_agent and file_agent != self._agent_config.agent_id:
                    self._logger.debug(
                        'Skipping %s — belongs to agent %s',
                        filename,
                        file_agent,
                    )
                    continue

                # Move back to Needs_Action
                # First write to Needs_Action, then delete from In_Progress
                self._vault_manager.write_task_file(filename, content, 'Needs_Action')
                file_path.unlink()

                self._logger.info('Recovered orphaned file: %s → Needs_Action', filename)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='recover_in_progress',
                    result='success',
                    input_data={'file': filename},
                    output_data={'destination': 'Needs_Action'},
                )
                count += 1
            except VaultError as e:
                self._logger.error('Failed to recover %s: %s', filename, e)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='recover_in_progress',
                    result='failure',
                    input_data={'file': filename},
                    error=str(e),
                )

        return count

    def _acquire_lock(self) -> None:
        """Acquire the singleton lock for this vault.

        Creates a lock file at vault/.internal/orchestrator.lock
        containing the current PID. If a lock file already exists:
        - If the PID is alive → raise ConfigurationError
        - If the PID is dead → remove stale lock and acquire

        Raises:
            ConfigurationError: If another orchestrator instance is running.
        """
        lock_path = self._vault_manager.vault_path / '.internal' / 'orchestrator.lock'
        lock_path.parent.mkdir(parents=True, exist_ok=True)

        if lock_path.exists():
            try:
                existing_pid = int(lock_path.read_text(encoding='utf-8').strip())
                if self._is_pid_running(existing_pid):
                    raise ConfigurationError(
                        f'Another orchestrator instance is running (PID: {existing_pid})'
                    )
                self._logger.warning(
                    'Removing stale lock file (PID %d no longer running)',
                    existing_pid,
                )
            except ValueError:
                self._logger.warning('Removing invalid lock file (non-integer content)')

        lock_path.write_text(str(os.getpid()), encoding='utf-8')
        self._lock_file = lock_path
        self._logger.debug('Lock acquired (PID: %d)', os.getpid())

    def _release_lock(self) -> None:
        """Release the singleton lock by removing the lock file."""
        if self._lock_file is not None and self._lock_file.exists():
            self._lock_file.unlink(missing_ok=True)
            self._logger.debug('Lock released')

    @staticmethod
    def _is_pid_running(pid: int) -> bool:
        """Check if a process with the given PID is currently running.

        Uses os.kill(pid, 0) which checks existence without sending
        a signal. Works cross-platform on Unix/macOS.

        Args:
            pid: Process ID to check.

        Returns:
            True if the process is running, False otherwise.
        """
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            # Process exists but we don't have permission to signal it
            return True
        except OSError:
            return False

    def _sleep_interruptible(self, seconds: float) -> None:
        """Sleep for the given duration, checking _running every 0.5s.

        Allows stop() to interrupt the sleep within 0.5 seconds
        instead of waiting for the full duration.

        Args:
            seconds: Total seconds to sleep.
        """
        interval = 0.5
        elapsed = 0.0
        while elapsed < seconds and self._running:
            time.sleep(min(interval, seconds - elapsed))
            elapsed += interval
