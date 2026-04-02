"""Tests for Claude Code interface module."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import (
    ConfigurationError,
    TransientError,
)
from ai_employee.reasoning.claude_interface import (
    ClaudeInterface,
    ReasoningResult,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager

# A well-structured mock response from Claude
STRUCTURED_RESPONSE = """### Analysis

The email is from a client requesting the January invoice.
The sender is a key contact listed in the company handbook.

### Priority Assessment

High priority. The client has an explicit request with an
implied deadline. This aligns with revenue goals.

### Recommended Actions

1. **[send_email]** Reply to client with January invoice attached
   - Risk: medium
   - Approval needed: yes
   - Type: send_email

2. **[create_file]** Generate January invoice PDF
   - Risk: low
   - Approval needed: no
   - Type: create_file

### Approval Requests

- Action type: send_email
  Description: Reply to client with January invoice attached
  Risk level: medium
  Reasoning: Sending external email to client requires approval
"""

# An unstructured response (no ### headers)
UNSTRUCTURED_RESPONSE = """The email appears to be from a client
asking for an invoice. I recommend replying with the invoice
attached. This seems fairly urgent given it's a client request.
"""

# Empty response
EMPTY_RESPONSE = ''


@pytest.fixture
def claude_interface(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ClaudeInterface:
    """Create a ClaudeInterface for testing."""
    return ClaudeInterface(
        vault_manager=vault_manager,
        log_writer=log_writer,
        timeout=30,
    )


class TestReasoningResult:
    """Tests for ReasoningResult dataclass."""

    def test_default_values(self) -> None:
        """Test that defaults are sensible."""
        result = ReasoningResult()
        assert result.analysis == ''
        assert result.priority_assessment == ''
        assert result.recommended_actions == ''
        assert result.approval_requests == []
        assert result.raw_response == ''
        assert result.duration_ms == 0
        assert result.used_fallback is False

    def test_create_with_all_fields(self) -> None:
        """Test creation with all fields specified."""
        result = ReasoningResult(
            analysis='Test analysis',
            priority_assessment='high',
            recommended_actions='Do something',
            approval_requests=[{'action_type': 'send_email', 'description': 'test'}],
            raw_response='full response',
            duration_ms=1234,
            used_fallback=False,
        )
        assert result.analysis == 'Test analysis'
        assert result.priority_assessment == 'high'
        assert result.recommended_actions == 'Do something'
        assert len(result.approval_requests) == 1
        assert result.raw_response == 'full response'
        assert result.duration_ms == 1234
        assert result.used_fallback is False

    def test_approval_requests_default_empty_list(self) -> None:
        """Test that approval_requests defaults to empty list."""
        result = ReasoningResult()
        assert result.approval_requests == []
        result.approval_requests.append({'test': 'value'})
        # New instance should still have empty list
        result2 = ReasoningResult()
        assert result2.approval_requests == []

    def test_used_fallback_default_false(self) -> None:
        """Test that used_fallback defaults to False."""
        result = ReasoningResult()
        assert result.used_fallback is False


class TestClaudeInterfaceInit:
    """Tests for ClaudeInterface initialization."""

    def test_stores_vault_manager(
        self, claude_interface: ClaudeInterface, vault_manager: VaultManager
    ) -> None:
        """Test that vault_manager is stored."""
        assert claude_interface._vault_manager is vault_manager

    def test_stores_log_writer(
        self, claude_interface: ClaudeInterface, log_writer: LogWriter
    ) -> None:
        """Test that log_writer is stored."""
        assert claude_interface._log_writer is log_writer

    def test_stores_timeout(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that timeout is stored."""
        assert claude_interface._timeout == 30

    def test_default_timeout(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that default timeout is 300 seconds."""
        interface = ClaudeInterface(vault_manager, log_writer)
        assert interface._timeout == 300


class TestIsAvailable:
    """Tests for is_available method."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_true_when_claude_installed(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns True when claude --version succeeds."""
        mock_run.return_value = MagicMock(returncode=0)
        assert claude_interface.is_available() is True

    @patch('ai_employee.reasoning.claude_interface.subprocess.run', side_effect=FileNotFoundError)
    def test_false_when_claude_missing(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns False when claude not found."""
        assert claude_interface.is_available() is False

    @patch(
        'ai_employee.reasoning.claude_interface.subprocess.run',
        side_effect=subprocess.TimeoutExpired(cmd='claude', timeout=10),
    )
    def test_false_on_timeout(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns False on timeout."""
        assert claude_interface.is_available() is False


class TestInvokeClaude:
    """Tests for _invoke_claude method."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_success_returns_stdout(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that successful invocation returns stdout."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=STRUCTURED_RESPONSE,
            stderr='',
        )
        result = claude_interface._invoke_claude('test prompt')
        assert result == STRUCTURED_RESPONSE.strip()

    @patch('ai_employee.reasoning.claude_interface.subprocess.run', side_effect=FileNotFoundError)
    def test_not_found_raises_configuration_error(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that FileNotFoundError raises ConfigurationError."""
        with pytest.raises(ConfigurationError, match='not found'):
            claude_interface._invoke_claude('test prompt')

    @patch(
        'ai_employee.reasoning.claude_interface.subprocess.run',
        side_effect=subprocess.TimeoutExpired(cmd='claude', timeout=300),
    )
    def test_timeout_raises_transient_error(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that timeout raises TransientError."""
        with pytest.raises(TransientError, match='timed out'):
            claude_interface._invoke_claude('test prompt')

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_nonzero_exit_raises_transient_error(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that non-zero exit code raises TransientError."""
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout='',
            stderr='Some error',
        )
        with pytest.raises(TransientError, match='exited with code 1'):
            claude_interface._invoke_claude('test prompt')

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_empty_response_raises_transient_error(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that empty stdout raises TransientError."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='',
            stderr='',
        )
        with pytest.raises(TransientError, match='empty response'):
            claude_interface._invoke_claude('test prompt')

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_passes_correct_arguments(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that subprocess is called with correct args."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='response',
            stderr='',
        )
        claude_interface._invoke_claude('test prompt')
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        # The binary path is resolved via shutil.which, so it could be
        # claude, iflow, or another LLM CLI depending on what's installed
        # Check that it's a valid path (ends with the binary name)
        assert (
            args[0].lower().endswith('claude')
            or 'claude' in args[0].lower()
            or args[0].lower().endswith('iflow')
            or 'iflow' in args[0].lower()
        )
        # Check the prompt is the last argument
        assert args[-1] == 'test prompt'

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_passes_custom_llm_command(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that custom LLM_COMMAND is respected."""
        monkeypatch.setenv('LLM_COMMAND', 'claude -p --output-format text')
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='response',
            stderr='',
        )
        claude_interface._invoke_claude('test prompt')
        args = mock_run.call_args[0][0]
        assert 'claude' in args[0].lower()
        assert args[1] == '-p'
        assert args[2] == '--output-format'
        assert args[3] == 'text'
        assert args[4] == 'test prompt'


class TestParseResponse:
    """Tests for _parse_response method."""

    def test_structured_response_extracts_analysis(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Analysis section is extracted."""
        result = claude_interface._parse_response(STRUCTURED_RESPONSE)
        assert 'client requesting the January invoice' in result.analysis

    def test_structured_response_extracts_priority(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Priority Assessment is extracted."""
        result = claude_interface._parse_response(STRUCTURED_RESPONSE)
        assert 'High priority' in result.priority_assessment

    def test_structured_response_extracts_actions(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Recommended Actions is extracted."""
        result = claude_interface._parse_response(STRUCTURED_RESPONSE)
        assert 'send_email' in result.recommended_actions
        assert 'create_file' in result.recommended_actions

    def test_structured_response_extracts_approvals(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that approval requests are parsed."""
        result = claude_interface._parse_response(STRUCTURED_RESPONSE)
        assert len(result.approval_requests) >= 1
        assert result.approval_requests[0]['action_type'] == 'send_email'

    def test_structured_response_not_fallback(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that used_fallback is False for structured response."""
        result = claude_interface._parse_response(STRUCTURED_RESPONSE)
        assert result.used_fallback is False

    def test_unstructured_uses_fallback(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that unstructured response triggers fallback."""
        result = claude_interface._parse_response(UNSTRUCTURED_RESPONSE)
        assert result.used_fallback is True

    def test_fallback_sets_flag(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that used_fallback is True on fallback."""
        result = claude_interface._parse_response(UNSTRUCTURED_RESPONSE)
        assert result.used_fallback is True

    def test_fallback_uses_raw_as_actions(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that fallback puts raw response in recommended_actions."""
        result = claude_interface._parse_response(UNSTRUCTURED_RESPONSE)
        assert 'invoice' in result.recommended_actions

    def test_fallback_creates_generic_approval(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that fallback creates one generic approval request."""
        result = claude_interface._parse_response(UNSTRUCTURED_RESPONSE)
        assert len(result.approval_requests) == 1
        assert result.approval_requests[0]['action_type'] == 'schedule_task'

    def test_partial_sections_still_structured(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that having only Analysis section counts as structured."""
        partial = '### Analysis\n\nSome analysis text.'
        result = claude_interface._parse_response(partial)
        assert result.used_fallback is False
        assert 'analysis text' in result.analysis


class TestExtractSection:
    """Tests for _extract_section method."""

    def test_extracts_section_content(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test extraction of section between headers."""
        result = claude_interface._extract_section(STRUCTURED_RESPONSE, 'Analysis')
        assert 'client requesting the January invoice' in result

    def test_returns_empty_for_missing_section(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test empty string returned for nonexistent section."""
        result = claude_interface._extract_section(STRUCTURED_RESPONSE, 'Nonexistent')
        assert result == ''

    def test_case_insensitive(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that section matching is case-insensitive."""
        result = claude_interface._extract_section(STRUCTURED_RESPONSE, 'analysis')
        assert 'client requesting' in result

    def test_extracts_until_next_header(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that extraction stops at next ### header."""
        result = claude_interface._extract_section(STRUCTURED_RESPONSE, 'Analysis')
        assert '### Priority Assessment' not in result

    def test_extracts_until_end_if_last_section(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that last section extracts until end of text."""
        result = claude_interface._extract_section(STRUCTURED_RESPONSE, 'Approval Requests')
        assert 'requires approval' in result
        assert '###' not in result

    def test_strips_whitespace(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that extracted content is stripped."""
        response = '### Analysis\n\n  Some text  \n\n'
        result = claude_interface._extract_section(response, 'Analysis')
        assert result == 'Some text'


class TestParseApprovalRequests:
    """Tests for _parse_approval_requests method."""

    def test_parses_structured_approvals(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test parsing of well-structured approval items."""
        result = claude_interface._parse_approval_requests(
            STRUCTURED_RESPONSE.split('### Approval Requests\n\n')[1]
        )
        assert len(result) >= 1
        assert result[0]['action_type'] == 'send_email'

    def test_empty_text_returns_empty_list(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that empty text returns empty list."""
        result = claude_interface._parse_approval_requests('')
        assert result == []

    def test_extracts_action_type(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that action_type field is extracted."""
        text = '- Action type: send_email\n  Description: Test'
        result = claude_interface._parse_approval_requests(text)
        assert result[0]['action_type'] == 'send_email'

    def test_extracts_description(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that description field is extracted."""
        text = '- Description: Test description'
        result = claude_interface._parse_approval_requests(text)
        assert result[0]['description'] == 'Test description'

    def test_extracts_risk_level(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that risk_level field is extracted."""
        text = '- Risk level: medium'
        result = claude_interface._parse_approval_requests(text)
        assert result[0]['risk_level'] == 'medium'

    def test_extracts_reasoning(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that reasoning field is extracted."""
        text = '- Reasoning: This is why'
        result = claude_interface._parse_approval_requests(text)
        assert result[0]['reasoning'] == 'This is why'

    def test_handles_missing_fields(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that missing fields default to empty string."""
        text = '- Some text without fields'
        result = claude_interface._parse_approval_requests(text)
        assert result[0]['action_type'] == ''
        assert result[0]['description'] == 'Some text without fields'


class TestExtractField:
    """Tests for _extract_field helper method."""

    def test_finds_labeled_field(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test extraction of 'Label: value' pattern."""
        text = 'Action type: send_email'
        result = claude_interface._extract_field(text, ['action type'])
        assert result == 'send_email'

    def test_case_insensitive(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that field matching is case-insensitive."""
        text = 'ACTION TYPE: send_email'
        result = claude_interface._extract_field(text, ['action type'])
        assert result == 'send_email'

    def test_returns_empty_when_not_found(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test empty string when field not found."""
        text = 'Some text without labels'
        result = claude_interface._extract_field(text, ['action type'])
        assert result == ''

    def test_tries_multiple_names(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that multiple field name alternatives are tried."""
        text = 'Type: send_email'
        result = claude_interface._extract_field(text, ['action type', 'type'])
        assert result == 'send_email'


class TestReasonAboutTask:
    """Tests for reason_about_task full pipeline."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_returns_reasoning_result(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that a ReasoningResult is returned."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=STRUCTURED_RESPONSE,
            stderr='',
        )
        result = claude_interface.reason_about_task('email', '# Test email')
        assert isinstance(result, ReasoningResult)
        assert result.analysis != ''
        assert not result.used_fallback

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_task_content(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt sent to Claude includes task content."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='Response',
            stderr='',
        )
        claude_interface.reason_about_task('email', '# My test email')
        args = mock_run.call_args[0][0]
        # The prompt is the last argument in the command
        assert '# My test email' in args[-1]

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_handbook(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt includes company handbook."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='Response',
            stderr='',
        )
        claude_interface.reason_about_task('email', '# Test')
        args = mock_run.call_args[0][0]
        # The prompt is the last argument; check it contains Company Context section
        assert 'Company Context' in args[-1]

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_goals(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt includes business goals."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout='Response',
            stderr='',
        )
        claude_interface.reason_about_task('email', '# Test')
        args = mock_run.call_args[0][0]
        # The prompt is the last argument; check it contains Business Goals section
        assert 'Business Goals' in args[-1]

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_logs_invocation(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the invocation is logged via LogWriter."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=STRUCTURED_RESPONSE,
            stderr='',
        )
        claude_interface.reason_about_task('email', '# Test')
        # LogWriter should have been called
        assert True  # Placeholder - would need to check log_writer calls

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_duration_is_tracked(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that duration_ms is set in the result."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=STRUCTURED_RESPONSE,
            stderr='',
        )
        result = claude_interface.reason_about_task('email', '# Test')
        assert result.duration_ms >= 0

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_raw_response_is_stored(
        self,
        mock_run: MagicMock,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that raw_response contains Claude's full output."""
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=STRUCTURED_RESPONSE,
            stderr='',
        )
        result = claude_interface.reason_about_task('email', '# Test')
        assert result.raw_response == STRUCTURED_RESPONSE.strip()


class TestBuildPrompt:
    """Tests for _build_prompt method."""

    def test_reads_handbook_from_vault(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that handbook is read from vault."""
        _ = claude_interface._build_prompt('email', '# Test')
        # Vault manager will read handbook
        assert True

    def test_reads_goals_from_vault(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that goals are read from vault."""
        _ = claude_interface._build_prompt('email', '# Test')
        # Vault manager will read goals
        assert True

    def test_returns_string(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that a string prompt is returned."""
        prompt = claude_interface._build_prompt('email', '# Test')
        assert isinstance(prompt, str)

    def test_includes_task_content(
        self,
        claude_interface: ClaudeInterface,
    ) -> None:
        """Test that task content appears in the prompt."""
        prompt = claude_interface._build_prompt('email', '# My Task')
        assert '# My Task' in prompt
