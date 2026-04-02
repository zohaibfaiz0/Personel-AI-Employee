"""Claude Code subprocess interface for AI reasoning.

This module provides the ClaudeInterface class that invokes the
Claude Code CLI as a subprocess to analyze tasks. It builds
structured prompts, captures Claude's output, and parses it into
actionable sections.

Invocation:
    claude -p "<prompt>" --output-format text

Response Parsing:
    Claude is instructed to produce output with ### section headers.
    The parser extracts: Analysis, Priority Assessment, Recommended
    Actions, and Approval Requests sections. If structured parsing
    fails, a fallback uses the raw response as the plan.

Error Handling:
    - FileNotFoundError → ConfigurationError (claude not installed)
    - TimeoutExpired → TransientError
    - Non-zero exit → TransientError with stderr
    - Empty response → TransientError
    - Unparseable response → Fallback parsing

Usage:
    >>> from ai_employee.reasoning.claude_interface import ClaudeInterface
    >>>
    >>> interface = ClaudeInterface(vault_manager, log_writer)
    >>> if interface.is_available():
    ...     result = interface.reason_about_task('email', task_content)
    ...     print(result.analysis)
"""

# pyright: reportUnknownVariableType=false

import logging
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass, field

from ai_employee.exceptions import (
    ConfigurationError,
    TransientError,
)
from ai_employee.reasoning.prompt_templates import build_prompt
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


@dataclass
class ReasoningResult:
    """Result of Claude Code reasoning about a task.





    Contains the parsed sections from Claude's response, the raw


    response text, timing information, and whether fallback parsing


    was used.





    Attributes:


        analysis: Content of the ### Analysis section.


        priority_assessment: Content of the ### Priority Assessment section.


        recommended_actions: Content of the ### Recommended Actions section.


        approval_requests: List of parsed approval request dicts, each with


            keys: action_type, description, risk_level, reasoning.


        raw_response: Full unmodified response text from Claude.


        duration_ms: Duration of the Claude invocation in milliseconds.


        used_fallback: True if structured parsing failed and fallback was used.





    Example:


        >>> result = ReasoningResult(


        ...     analysis='Email from client requesting invoice.',


        ...     priority_assessment='High priority — client deadline.',


        ...     recommended_actions='1. Draft reply with invoice attached.',


        ...     approval_requests=[{


        ...         'action_type': 'send_email',


        ...         'description': 'Reply with invoice',


        ...         'risk_level': 'medium',


        ...         'reasoning': 'Client explicitly requested it.',


        ...     }],


        ...     raw_response='### Analysis\\n...',


        ...     duration_ms=5432,


        ...     used_fallback=False,


        ... )


    """

    analysis: str = ''

    priority_assessment: str = ''

    recommended_actions: str = ''

    approval_requests: list[dict[str, str]] = field(default_factory=list)  # pyright: ignore[reportUnknownVariableType]

    raw_response: str = ''

    duration_ms: int = 0

    used_fallback: bool = False


class ClaudeInterface:
    """Wrapper for invoking Claude Code as a subprocess.

    Builds structured prompts, invokes the claude CLI, and parses
    the response into actionable sections. Handles timeouts,
    unavailability, and malformed output gracefully.

    The claude CLI is invoked as:
        claude -p "<prompt>" --output-format text

    Error Handling:
    - Timeout: Raises TransientError after configured timeout
    - Not found: Raises ConfigurationError if claude not installed
    - Non-zero exit: Raises TransientError with stderr
    - Empty/unparseable output: Falls back to raw response as plan

    Attributes:
        _vault_manager: VaultManager for reading handbook/goals.
        _log_writer: LogWriter for audit logging.
        _timeout: Maximum seconds to wait for Claude response.

    Example:
        >>> interface = ClaudeInterface(vault_manager, log_writer)
        >>> result = interface.reason_about_task(
        ...     task_type='email',
        ...     task_content='# New Email: Invoice...',
        ... )
        >>> print(result.analysis)
        'Client is requesting January invoice...'
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        timeout: int = 300,
    ) -> None:
        """Initialize the ClaudeInterface.

        Args:
            vault_manager: VaultManager for reading config files.
            log_writer: LogWriter for audit logging.
            timeout: Maximum seconds to wait for Claude response.
                Defaults to 300 (5 minutes).
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._timeout = timeout
        self._logger = logging.getLogger('claude_interface')

    def is_available(self) -> bool:
        """Check if the Claude Code CLI is installed and accessible.

        Runs 'claude --version' to verify the CLI is available.

        Returns:
            True if claude CLI is accessible, False otherwise.
        """
        import shutil

        # Use shutil.which to find the full path (handles Windows npm paths)
        claude_path = shutil.which('claude')
        if not claude_path:
            self._logger.debug('Claude CLI not found in PATH')
            return False

        try:
            subprocess.run(
                [claude_path, '--version'],
                capture_output=True,
                text=True,
                timeout=10,
            )
            self._logger.debug('Claude CLI is available')
            return True
        except FileNotFoundError:
            self._logger.debug('Claude CLI not found')
            return False
        except subprocess.TimeoutExpired:
            self._logger.debug('Claude CLI timeout')
            return False
        except Exception:
            self._logger.debug('Claude CLI check failed')
            return False

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM for a given prompt.

        This is a simple passthrough to _invoke_claude() for use by
        skills that need raw LLM generation without structured parsing.

        Args:
            prompt: The prompt to send to the LLM.

        Returns:
            The LLM's response text.

        Raises:
            TransientError: On timeout or subprocess failure.
            ConfigurationError: If LLM CLI is not installed.
        """
        return self._invoke_claude(prompt)

    def reason_about_task(
        self,
        task_type: str,
        task_content: str,
        domain: str | None = None,
    ) -> ReasoningResult:
        """Have Claude reason about a task and return structured analysis.

        Full pipeline:
        1. Build prompt from template + handbook + goals
        2. Invoke Claude CLI as subprocess
        3. Parse structured response
        4. Return ReasoningResult

        Args:
            task_type: Type of task ('email', 'file', 'system_alert', etc.).
            task_content: Full Markdown content of the task file.
            domain: Optional domain ('personal', 'business', or None for both).

        Returns:
            ReasoningResult with parsed analysis sections.

        Raises:
            TransientError: On timeout or subprocess failure.
            ConfigurationError: If Claude CLI is not installed.
            ReasoningError: If reasoning fails in an unexpected way.
        """
        # Build prompt
        prompt = self._build_prompt(task_type, task_content, domain)

        # Record start time
        start = time.monotonic()

        # Invoke Claude
        raw_response = self._invoke_claude(prompt)

        # Calculate duration
        duration_ms = int((time.monotonic() - start) * 1000)

        # Parse response
        result = self._parse_response(raw_response)

        # Set timing and raw response
        result.duration_ms = duration_ms
        result.raw_response = raw_response

        # Log the invocation
        self._log_writer.log_action(
            component='claude_interface',
            action='reason_about_task',
            result='success',
            input_data={'task_type': task_type, 'domain': domain},
            output_data={
                'used_fallback': result.used_fallback,
                'approval_count': len(result.approval_requests),
            },
            duration_ms=duration_ms,
        )

        return result

    def _build_prompt(self, task_type: str, task_content: str, domain: str | None = None) -> str:
        """Build a complete prompt by combining template with vault context.

        Reads the company handbook, business goals, and personal goals from
        the vault and substitutes them into the appropriate prompt template.

        Args:
            task_type: Type of task for template selection.
            task_content: Full task file content.
            domain: Optional domain ('personal', 'business', or None for both).

        Returns:
            Complete prompt string ready for Claude.
        """
        handbook = self._vault_manager.read_company_handbook()
        business_goals = self._vault_manager.read_business_goals()
        personal_goals = self._vault_manager.read_personal_goals()
        return build_prompt(
            task_type, task_content, handbook, business_goals, personal_goals, domain
        )

    def _invoke_claude(self, prompt: str) -> str:
        """Invoke the configured LLM CLI as a subprocess.

        Uses LLM_COMMAND env var (default: 'claude -p') to allow any
        CLI-based LLM (claude, iflow, etc.) to be used for reasoning.
        The prompt is appended as the final argument.

        Args:
            prompt: Complete prompt string to send to the LLM.

        Returns:
            LLM's response text (stdout).

        Raises:
            TransientError: On timeout or non-zero exit code.
            ConfigurationError: If LLM CLI is not found.
        """
        import shutil

        # Get command from env, default to claude
        command_str = os.environ.get('LLM_COMMAND', 'claude -p')

        # Parse command string into list (handles quoted args correctly)
        command_args = shlex.split(command_str)

        # Use shutil.which to find full path (handles Windows npm paths)
        binary_name = command_args[0]
        binary_path = shutil.which(binary_name)
        if not binary_path:
            raise ConfigurationError(f'LLM CLI not found: {binary_name}. Set LLM_COMMAND env var.')

        # Replace binary name with full path
        command_args[0] = binary_path

        # Append prompt as final argument
        full_command = [*command_args, prompt]

        # Log the binary being invoked (not the full prompt for security)
        self._logger.debug('Invoking LLM: %s', binary_name)

        try:
            result = subprocess.run(
                full_command,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                encoding='utf-8',
            )
        except FileNotFoundError as e:
            raise ConfigurationError(
                f'LLM CLI not found: {binary_name}. Set LLM_COMMAND env var.'
            ) from e
        except subprocess.TimeoutExpired as e:
            raise TransientError(f'LLM timed out after {self._timeout}s') from e

        if result.returncode != 0:
            self._logger.error(
                'LLM exited with code %d: %s',
                result.returncode,
                result.stderr,
            )
            raise TransientError(
                f'LLM exited with code {result.returncode}: {result.stderr.strip()}'
            )

        response = result.stdout.strip()
        if not response:
            self._logger.warning('Claude returned empty response')
            raise TransientError('Claude returned empty response')

        return response

    def _parse_response(self, response: str) -> ReasoningResult:
        """Parse Claude's response into structured sections.

        Splits the response by ### headers and extracts the content
        of each expected section. If structured parsing fails, falls
        back to using the raw response.

        Args:
            response: Raw text response from Claude.

        Returns:
            ReasoningResult with parsed or fallback content.
        """
        analysis = self._extract_section(response, 'Analysis')
        priority = self._extract_section(response, 'Priority Assessment')
        actions = self._extract_section(response, 'Recommended Actions')
        approvals_text = self._extract_section(response, 'Approval Requests')

        if analysis or actions:
            approval_requests = self._parse_approval_requests(approvals_text)
            return ReasoningResult(
                analysis=analysis,
                priority_assessment=priority,
                recommended_actions=actions,
                approval_requests=approval_requests,
                used_fallback=False,
            )
        else:
            return self._fallback_parse(response)

    def _extract_section(self, response: str, section_name: str) -> str:
        """Extract content of a ### section from the response.

        Finds the section header and returns all content until the
        next ### header or end of text.

        Args:
            response: Full response text.
            section_name: Name of the section (without ###).

        Returns:
            Section content as a string, stripped. Empty string if
            section not found.
        """
        pattern = re.compile(
            rf'###\s*{re.escape(section_name)}\s*\n(.*?)(?=\n###\s|\Z)',
            re.DOTALL | re.IGNORECASE,
        )
        match = pattern.search(response)
        if match:
            return match.group(1).strip()
        return ''

    def _parse_approval_requests(
        self,
        text: str,
    ) -> list[dict[str, str]]:
        """Parse approval request items from the Approval Requests section.

        Extracts structured data from the approval requests text.
        Each request should have: action_type, description, risk_level, reasoning.

        Args:
            text: Content of the ### Approval Requests section.

        Returns:
            List of dicts with approval request data. Empty list if
            no requests found or text is empty.
        """
        requests: list[dict[str, str]] = []
        if not text:
            return requests

        # Split by bullet points or numbered items
        items = re.split(r'\n(?=[-*•]|\d+\.)', text.strip())
        for item in items:
            item = item.strip()
            if not item:
                continue
            request: dict[str, str] = {
                'action_type': self._extract_field(item, ['action type', 'type']),
                'description': self._extract_field(item, ['description']),
                'risk_level': self._extract_field(item, ['risk level', 'risk']),
                'reasoning': self._extract_field(item, ['reasoning', 'reason', 'why']),
            }
            # If no description was extracted, use the whole item
            if not request['description']:
                # Take first line as description
                first_line = item.split('\n')[0].lstrip('-*•0123456789. ')
                request['description'] = first_line
            requests.append(request)
        return requests

    def _extract_field(self, text: str, field_names: list[str]) -> str:
        """Extract a field value from text by looking for label prefixes.

        Searches for patterns like "Label: value" or "- Label: value".

        Args:
            text: Text block to search.
            field_names: List of possible label names (case-insensitive).

        Returns:
            Extracted value, or empty string if not found.
        """
        for field_name in field_names:
            pattern = re.compile(
                rf'{re.escape(field_name)}:\s*(.+)',
                re.IGNORECASE,
            )
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return ''

    def _fallback_parse(self, response: str) -> ReasoningResult:
        """Create a ReasoningResult when structured parsing fails.

        Uses the entire response as the recommended_actions field
        and creates a generic approval request.

        Args:
            response: Raw LLM response text.

        Returns:
            ReasoningResult with used_fallback=True.
        """
        self._logger.warning('Structured parsing failed, using fallback')

        # Extract any useful info from the response for analysis
        analysis_text = 'LLM response received. Manual review required.'
        if response and len(response) > 50:
            # Use first 200 chars as partial analysis
            analysis_text = f'LLM response (truncated): {response[:200]}...'

        return ReasoningResult(
            analysis=analysis_text,
            priority_assessment='medium',
            recommended_actions=response,
            approval_requests=[
                {
                    'action_type': 'schedule_task',
                    'description': 'Review LLM response and determine next actions',
                    'risk_level': 'low',
                    'reasoning': 'Automated parsing could not extract structured data from LLM response.',
                }
            ],
            used_fallback=True,
        )
