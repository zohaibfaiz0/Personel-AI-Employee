"""Action executor for processing approved actions.

This module provides the ActionExecutor class that processes
approved actions by moving them through the execution pipeline.

Bronze Tier Behavior:
    In the Bronze tier, the executor performs "dry execution" —
    it logs what would be done but does not perform any real
    external actions. This provides a complete pipeline for
    testing the full approval → execution flow.

Silver Tier Behavior:
    When DRY_RUN=false, the executor uses MCP (Model Context Protocol)
    clients to perform real external actions (email, LinkedIn, etc.).
    When DRY_RUN=true, it logs actions without executing them.

Platinum Tier Behavior:
    The executor respects agent mode:
    - Cloud agents cannot execute (can_execute=False)
    - Local agents can execute (can_execute=True)

Execution Pipeline:
    /Approved → read & parse → /In_Progress → execute → /Done

    On error: file stays in /In_Progress

Logging:
    Every step is logged via LogWriter for full audit trail:
    - move_to_in_progress
    - dry_execute (or execute in Silver)
    - move_to_done
    - Any errors

Usage:
    >>> from ai_employee.actions.action_executor import ActionExecutor
    >>>
    >>> executor = ActionExecutor(vault_manager, log_writer)
    >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
    >>> # If DRY_RUN=true: Logs: [DRY EXECUTION] Would execute: send_email
    >>> # If DRY_RUN=false: Calls MCP server to send email
    >>> # Moves: /Approved → /In_Progress → /Done
"""

from __future__ import annotations

import logging
import os
import sys
from typing import TYPE_CHECKING, Any

from ai_employee.exceptions import ActionError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.markdown import parse_frontmatter

if TYPE_CHECKING:
    from ai_employee.agent_config import AgentConfig
    from ai_employee.mcp.client import MCPClient
    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ActionExecutor:
    """Processes approved actions by executing them.

    In Bronze/Silver tiers, this executor can perform dry execution or
    real execution depending on the DRY_RUN environment variable:
    - DRY_RUN=true (default): Logs what would be done without executing
    - DRY_RUN=false: Uses MCP clients to perform real external actions

    In Platinum tier, the executor respects agent mode:
    - Cloud agents cannot execute (can_execute=False)
    - Local agents can execute (can_execute=True)

    Execution Pipeline:
    1. Read approval file from /Approved
    2. Parse frontmatter to get action details
    3. Move file to /In_Progress
    4. Call _execute_action() — dry or real depending on DRY_RUN
    5. Move file to /Done
    6. Log completion

    Error Handling:
    - If the approval file can't be read or parsed → return False, log error
    - If _execute_action() fails → file stays in /In_Progress, log error
    - If file moves fail → log error, return False

    Supported Action Types (Silver):
    - send_email: Uses Email MCP server
    - linkedin_post: Uses LinkedIn MCP server
    - Other types: Fall back to dry execution

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _dry_run: Whether to perform dry execution only.
        _mcp_clients: Cache of MCP client instances.
        _agent_config: Optional AgentConfig for agent-aware execution.

    Example:
        >>> executor = ActionExecutor(vault_manager, log_writer)
        >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
        >>> # DRY_RUN=true: logs "[DRY EXECUTION] Would execute: send_email"
        >>> # DRY_RUN=false: calls MCP server to send email
        >>> # Moves file: /Approved → /In_Progress → /Done
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        dry_run: bool | None = None,
        agent_config: AgentConfig | None = None,
    ) -> None:
        """Initialize the ActionExecutor.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            dry_run: Override DRY_RUN env var. If None, reads from environment.
            agent_config: Optional AgentConfig for agent-aware execution.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._logger = logging.getLogger('action_executor')
        self._agent_config = agent_config

        # Determine dry_run mode
        if dry_run is None:
            self._dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        else:
            self._dry_run = dry_run

        # MCP client cache
        self._mcp_clients: dict[str, MCPClient] = {}

        agent_mode = agent_config.agent_mode if agent_config else 'local'
        self._logger.info(
            'ActionExecutor initialized (dry_run=%s, agent_mode=%s)',
            self._dry_run,
            agent_mode,
        )

    def execute(self, filename: str) -> bool:
        """Execute an approved action.

        Reads the approval file from /Approved, moves it through the
        execution pipeline (/In_Progress → /Done), and logs all steps.

        Cloud agents (can_execute=False) cannot execute — this method
        returns False with a warning log and writes a signal to Updates/.

        Args:
            filename: Name of the approval file in /Approved
                (e.g., 'APPROVAL_REQUEST_send_email_20260107.md').

        Returns:
            True if execution succeeded, False on any error.
        """
        self._logger.info('Executing approved action: %s', filename)

        # Check if this agent can execute
        if self._agent_config and not self._agent_config.can_execute:
            self._logger.warning(
                '[CLOUD AGENT] Cannot execute %s — requires Local agent approval',
                filename,
            )
            # Write signal to Updates/ folder
            self._write_execution_blocked_signal(filename)
            return False

        # 1. Read and parse the approval file
        try:
            approval = self._read_approval(filename)
        except (VaultError, ValueError) as e:
            self._logger.error(
                'Failed to read approval file %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='execute',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        # 2. Move to In_Progress
        try:
            self._vault_manager.move_task(filename, 'Approved', 'In_Progress')
        except VaultError as e:
            self._logger.error(
                'Failed to move %s to In_Progress: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='move_to_in_progress',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        self._log_writer.log_action(
            component='action_executor',
            action='move_to_in_progress',
            result='success',
            input_data={'file': filename},
            output_data={'action_type': approval.action_type},
        )

        # 3. Execute the action
        try:
            success = self._execute_action(approval)
        except Exception as e:
            self._logger.error(
                'Action execution failed for %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='execute_action',
                result='failure',
                input_data={
                    'file': filename,
                    'action_type': approval.action_type,
                },
                error=str(e),
            )
            # File stays in In_Progress on failure
            return False

        if not success:
            self._logger.error('Action returned failure for %s', filename)
            self._log_writer.log_action(
                component='action_executor',
                action='execute_action',
                result='failure',
                input_data={
                    'file': filename,
                    'action_type': approval.action_type,
                },
                error='Action returned False',
            )
            return False

        # 4. Move to Done
        try:
            self._vault_manager.move_task(filename, 'In_Progress', 'Done')
        except VaultError as e:
            self._logger.error('Failed to move %s to Done: %s', filename, e)
            self._log_writer.log_action(
                component='action_executor',
                action='move_to_done',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        # 5. Log completion
        self._logger.info(
            'Action completed: %s (%s)',
            filename,
            approval.action_type,
        )
        self._log_writer.log_action(
            component='action_executor',
            action='execute',
            result='success',
            input_data={
                'file': filename,
                'action_type': approval.action_type,
            },
            output_data={
                'description': approval.description,
                'risk_level': approval.risk_level,
            },
        )

        return True

    def _execute_action(self, approval: ApprovalRequest) -> bool:
        """Execute the approved action.

        Silver tier: Checks DRY_RUN environment variable:
        - If true: Logs what would be done (dry execution)
        - If false: Calls appropriate MCP server for real execution

        Supported action types for real execution:
        - send_email: Uses Email MCP server (send_email tool)
        - linkedin_post: Uses LinkedIn MCP server (post_update tool)

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            True if execution succeeded, False if it failed.
        """
        if self._dry_run:
            return self._dry_execute(approval)
        else:
            return self._real_execute(approval)

    def _write_execution_blocked_signal(self, filename: str) -> None:
        """Write a signal to Updates/ when cloud agent cannot execute.

        This creates a signal file to notify the Local agent that
        an action is waiting for execution.

        Args:
            filename: The approval file that was blocked.
        """
        try:
            from datetime import UTC, datetime

            from ai_employee.utils.markdown import generate_frontmatter

            timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
            signal_filename = f'SIGNAL_execution_blocked_{timestamp}.md'

            metadata = {
                'type': 'signal',
                'signal_type': 'execution_blocked',
                'from_agent': self._agent_config.agent_id if self._agent_config else 'unknown',
                'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'approval_file': filename,
            }

            body = (
                f'# Execution Blocked Signal\n\n'
                f'**Approval File:** {filename}\n'
                f'**From Agent:** {metadata["from_agent"]}\n'
                f'**Reason:** Cloud agent cannot execute - requires Local agent\n\n'
                f'## Action Required\n\n'
                f'The Local agent should process this approval file.\n'
            )

            content = generate_frontmatter(metadata, body)
            updates_path = self._vault_manager.vault_path / 'Updates'
            updates_path.mkdir(parents=True, exist_ok=True)
            signal_path = updates_path / signal_filename
            signal_path.write_text(content, encoding='utf-8')

            self._logger.info('Wrote execution blocked signal: %s', signal_filename)
        except Exception as e:
            self._logger.warning('Failed to write execution blocked signal: %s', e)

    def _dry_execute(self, approval: ApprovalRequest) -> bool:
        """Perform dry execution - log what would be done.

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            Always True (dry execution cannot fail).
        """
        agent_id = self._agent_config.agent_id if self._agent_config else 'unknown'
        self._logger.info(
            '[DRY EXECUTION] [%s] Would execute: %s — %s',
            agent_id,
            approval.action_type,
            approval.description,
        )

        if approval.proposed_action:
            for key, value in approval.proposed_action.items():
                self._logger.info(
                    '[DRY EXECUTION]   %s: %s',
                    key,
                    value,
                )

        self._log_writer.log_action(
            component='action_executor',
            action='dry_execute',
            result='success',
            input_data={
                'action_type': approval.action_type,
                'description': approval.description,
                'risk_level': approval.risk_level,
            },
            output_data={
                'proposed_action': approval.proposed_action or {},
            },
            dry_run=True,
        )

        return True

    def _real_execute(self, approval: ApprovalRequest) -> bool:
        """Perform real execution via MCP servers.

        Routes to the appropriate MCP server based on action_type:
        - send_email → Email MCP server
        - linkedin_post → LinkedIn MCP server
        - Other → Fall back to dry execution with warning

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            True if execution succeeded, False if it failed.

        Raises:
            ActionError: If MCP execution fails.
        """
        action_type = approval.action_type
        proposed_action = approval.proposed_action or {}
        agent_id = self._agent_config.agent_id if self._agent_config else 'unknown'

        self._logger.info(
            '[REAL EXECUTION] [%s] Executing: %s — %s',
            agent_id,
            action_type,
            approval.description,
        )

        try:
            if action_type == 'send_email':
                result = self._execute_send_email(proposed_action)
            elif action_type == 'linkedin_post':
                result = self._execute_linkedin_post(proposed_action)
            elif action_type == 'twitter_post':
                result = self._execute_twitter_post(proposed_action)
            elif action_type == 'facebook_post':
                result = self._execute_facebook_post(proposed_action)
            elif action_type == 'instagram_post':
                result = self._execute_instagram_post(proposed_action)
            elif action_type == 'send_whatsapp':
                result = self._execute_send_whatsapp(proposed_action)
            elif action_type == 'create_invoice':
                result = self._execute_create_invoice(proposed_action)
            elif action_type == 'create_journal_entry':
                result = self._execute_create_journal_entry(proposed_action)
            else:
                # Unknown action type - fall back to dry execution
                self._logger.warning(
                    'Unknown action type %s, falling back to dry execution',
                    action_type,
                )
                return self._dry_execute(approval)

            self._log_writer.log_action(
                component='action_executor',
                action='real_execute',
                result='success',
                input_data={
                    'action_type': action_type,
                    'description': approval.description,
                },
                output_data=result,
                dry_run=False,
            )

            return True

        except ActionError as e:
            self._logger.error('MCP execution failed: %s', e)
            self._log_writer.log_action(
                component='action_executor',
                action='real_execute',
                result='failure',
                input_data={'action_type': action_type},
                error=str(e),
            )
            raise

    def _execute_send_email(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute send_email action via Email MCP server.

        Args:
            proposed_action: Dict with 'to', 'subject', 'body', optionally 'cc'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the email send fails.
        """
        # Import MCPClient here to avoid circular imports

        # Get or create email MCP client
        client = self._get_mcp_client('email')

        # Extract arguments
        to = proposed_action.get('to', '')
        subject = proposed_action.get('subject', '')
        body = proposed_action.get('body', '')
        cc = proposed_action.get('cc')

        if not to or not subject or not body:
            raise ActionError('send_email requires to, subject, and body')

        # Call the send_email tool
        arguments = {'to': to, 'subject': subject, 'body': body}
        if cc:
            arguments['cc'] = cc

        result = client.call_tool('send_email', arguments)

        self._logger.info('Email sent to: %s', to)
        return result

    def _execute_linkedin_post(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute linkedin_post action via LinkedIn MCP server.

        Args:
            proposed_action: Dict with 'content', optionally 'visibility'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the post fails.
        """
        # Import MCPClient here to avoid circular imports

        # Get or create LinkedIn MCP client
        client = self._get_mcp_client('linkedin')

        # Extract arguments
        content = proposed_action.get('content', '')
        visibility = proposed_action.get('visibility', 'PUBLIC')

        if not content:
            raise ActionError('linkedin_post requires content')

        # Call the post_update tool
        arguments = {'content': content, 'visibility': visibility}

        result = client.call_tool('post_update', arguments)

        self._logger.info('LinkedIn post created')
        return result

    def _execute_twitter_post(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute twitter_post action via Twitter MCP server.

        Args:
            proposed_action: Dict with 'text', optionally 'reply_to_id'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the tweet fails.
        """
        # Get or create Twitter MCP client
        client = self._get_mcp_client('twitter')

        # Extract arguments
        text = proposed_action.get('text', '')
        reply_to_id = proposed_action.get('reply_to_id')

        if not text:
            raise ActionError('twitter_post requires text')

        if len(text) > 280:
            raise ActionError(f'Tweet too long: {len(text)} characters (max 280)')

        # Call the post_tweet tool
        arguments: dict[str, Any] = {'text': text}
        if reply_to_id:
            arguments['reply_to_id'] = reply_to_id

        result = client.call_tool('post_tweet', arguments)

        self._logger.info('Twitter post created')
        return result

    def _execute_facebook_post(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute facebook_post action via Meta MCP server.

        Args:
            proposed_action: Dict with 'message', optionally 'link', 'image_url'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the post fails.
        """
        # Get or create Meta MCP client
        client = self._get_mcp_client('meta')

        # Extract arguments
        message = proposed_action.get('message', '')
        link = proposed_action.get('link')
        image_url = proposed_action.get('image_url')

        if not message:
            raise ActionError('facebook_post requires message')

        # Call the post_facebook tool
        arguments: dict[str, Any] = {'message': message}
        if link:
            arguments['link'] = link
        if image_url:
            arguments['image_url'] = image_url

        result = client.call_tool('post_facebook', arguments)

        self._logger.info('Facebook post created')
        return result

    def _execute_instagram_post(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute instagram_post action via Meta MCP server.

        Args:
            proposed_action: Dict with 'caption', 'image_url', optionally 'hashtags'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the post fails.
        """
        # Get or create Meta MCP client
        client = self._get_mcp_client('meta')

        # Extract arguments
        caption = proposed_action.get('caption', '')
        image_url = proposed_action.get('image_url', '')
        hashtags = proposed_action.get('hashtags')

        if not caption:
            raise ActionError('instagram_post requires caption')
        if not image_url:
            raise ActionError(
                'instagram_post requires image_url. Instagram requires a public image URL.'
            )

        # Call the post_instagram tool
        arguments: dict[str, Any] = {'caption': caption, 'image_url': image_url}
        if hashtags:
            arguments['hashtags'] = hashtags

        result = client.call_tool('post_instagram', arguments)

        self._logger.info('Instagram post created')
        return result

    def _execute_send_whatsapp(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute send_whatsapp action via WhatsApp MCP server.

        Args:
            proposed_action: Dict with 'to' and 'message'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the message send fails.
        """
        # Get or create WhatsApp MCP client
        client = self._get_mcp_client('whatsapp')

        # Extract arguments
        to = proposed_action.get('to', '')
        message = proposed_action.get('message', '')

        if not to:
            raise ActionError('send_whatsapp requires to (recipient phone number)')
        if not message:
            raise ActionError('send_whatsapp requires message')

        # Call the send_message tool
        arguments = {'to': to, 'message': message}

        result = client.call_tool('send_message', arguments)

        self._logger.info('WhatsApp message sent to: %s', to)
        return result

    def _execute_create_invoice(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute create_invoice action via Odoo MCP server.

        Args:
            proposed_action: Dict with 'partner_name', 'lines', optionally
                'due_date', 'currency'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the invoice creation fails.
        """
        # Extract and validate arguments BEFORE getting MCP client
        partner_name = proposed_action.get('partner_name', '')
        lines = proposed_action.get('lines', [])
        due_date = proposed_action.get('due_date')
        currency = proposed_action.get('currency', 'USD')

        if not partner_name:
            raise ActionError('create_invoice requires partner_name')
        if not lines:
            raise ActionError('create_invoice requires lines')

        # Get or create Odoo MCP client (only after validation passes)
        client = self._get_mcp_client('odoo')

        # Build arguments
        arguments: dict[str, Any] = {
            'partner_name': partner_name,
            'lines': lines,
            'currency': currency,
        }
        if due_date:
            arguments['due_date'] = due_date

        result = client.call_tool('create_invoice', arguments)

        self._logger.info('Invoice created for: %s', partner_name)
        return result

    def _execute_create_journal_entry(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute create_journal_entry action via Odoo MCP server.

        Args:
            proposed_action: Dict with 'date', 'lines', optionally 'ref', 'journal'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the journal entry creation fails.
        """
        # Extract and validate arguments BEFORE getting MCP client
        date = proposed_action.get('date', '')
        lines = proposed_action.get('lines', [])
        ref = proposed_action.get('ref')
        journal = proposed_action.get('journal', 'Miscellaneous')

        if not date:
            raise ActionError('create_journal_entry requires date')
        if not lines:
            raise ActionError('create_journal_entry requires lines')

        # Validate debits == credits
        total_debits = sum(line.get('debit', 0) for line in lines)
        total_credits = sum(line.get('credit', 0) for line in lines)

        if abs(total_debits - total_credits) > 0.01:
            raise ActionError(
                f'Journal entry not balanced: debits={total_debits}, credits={total_credits}'
            )

        # Get or create Odoo MCP client (only after validation passes)
        client = self._get_mcp_client('odoo')

        # Build arguments
        arguments: dict[str, Any] = {
            'date': date,
            'lines': lines,
            'journal': journal,
        }
        if ref:
            arguments['ref'] = ref

        result = client.call_tool('create_journal_entry', arguments)

        self._logger.info('Journal entry created for date: %s', date)
        return result

    def _get_mcp_client(self, server_type: str) -> MCPClient:
        """Get or create an MCP client for the given server type.

        Args:
            server_type: 'email' or 'linkedin'.

        Returns:
            MCPClient instance.

        Raises:
            ActionError: If the server type is unknown.
        """
        from ai_employee.mcp.client import MCPClient

        if server_type in self._mcp_clients:
            return self._mcp_clients[server_type]

        # Determine server command
        if server_type == 'email':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.email_server']
        elif server_type == 'linkedin':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.linkedin_server']
        elif server_type == 'twitter':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.twitter_server']
        elif server_type == 'odoo':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.odoo_server']
        elif server_type == 'meta':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.meta_server']
        elif server_type == 'whatsapp':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.whatsapp_server']
        else:
            raise ActionError(f'Unknown MCP server type: {server_type}')

        # Create and cache client
        client = MCPClient(command)
        self._mcp_clients[server_type] = client

        # Initialize the connection
        client.initialize()

        return client

    def shutdown(self) -> None:
        """Shutdown all MCP clients."""
        for server_type, client in self._mcp_clients.items():
            try:
                client.shutdown()
                self._logger.info('Shutdown MCP client: %s', server_type)
            except Exception as e:
                self._logger.warning('Failed to shutdown MCP client %s: %s', server_type, e)

        self._mcp_clients.clear()

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on an MCP server.

        This method allows ActionExecutor to be used as an MCPClientInterface,
        enabling watchers and skills to call MCP tools directly.

        The server type is determined by the tool name prefix:
        - 'twitter_*' -> Twitter MCP server
        - 'meta_*', 'facebook_*', 'instagram_*' -> Meta MCP server
        - 'send_email', 'email_*' -> Email MCP server
        - 'linkedin_*' -> LinkedIn MCP server
        - 'odoo_*' -> Odoo MCP server

        Args:
            name: The tool name to call.
            arguments: Optional arguments for the tool.

        Returns:
            The result from the MCP tool call.

        Raises:
            ActionError: If the tool name doesn't match a known server type.
        """
        # Determine server type from tool name prefix
        if name.startswith('twitter_') or name.startswith('get_twitter'):
            server_type = 'twitter'
        elif (
            name.startswith('meta_')
            or name.startswith('facebook_')
            or name.startswith('instagram_')
        ):
            server_type = 'meta'
        elif (
            name.startswith('send_email')
            or name.startswith('email_')
            or name.startswith('get_email')
        ):
            server_type = 'email'
        elif name.startswith('linkedin_'):
            server_type = 'linkedin'
        elif name.startswith('odoo_'):
            server_type = 'odoo'
        elif name.startswith('whatsapp_') or name.startswith('send_whatsapp'):
            server_type = 'whatsapp'
        else:
            raise ActionError(f'Cannot determine server type for tool: {name}')

        client = self._get_mcp_client(server_type)
        return client.call_tool(name, arguments)

    def _read_approval(self, filename: str) -> ApprovalRequest:
        """Read and parse an approval file from /Approved.

        Args:
            filename: Name of the file in /Approved.

        Returns:
            Parsed ApprovalRequest instance.

        Raises:
            VaultError: If the file cannot be read.
            ValueError: If the frontmatter is missing required fields.
        """
        content = self._vault_manager.read_task_file(filename, 'Approved')
        metadata, _ = parse_frontmatter(content)
        return ApprovalRequest.from_frontmatter(metadata)
