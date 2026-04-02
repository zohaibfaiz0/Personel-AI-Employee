# Current Task: 3.2 — Claude Code Interface

## Objective
Build the wrapper module for invoking Claude Code as a subprocess with structured input/output. This module builds a prompt from templates, invokes `claude -p <prompt>` as a subprocess, parses the structured response into sections, and returns a `ReasoningResult` dataclass. It handles timeouts, unavailability, and fallback parsing when Claude's output doesn't match the expected structure.

**ALL subprocess calls must be mocked in tests — never invoke real Claude in tests.**

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/reasoning/claude_interface.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_claude_interface.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ai_employee.exceptions import (
    ConfigurationError,
    ReasoningError,
    TransientError,
)
from ai_employee.reasoning.prompt_templates import build_prompt
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
ClaudeInterface
├── __init__()                — Accepts VaultManager, LogWriter, timeout
├── is_available()            — Checks if claude CLI is installed
├── reason_about_task()       — Full pipeline: build prompt → invoke → parse → return
├── _build_prompt()           — Uses prompt_templates + reads handbook/goals from vault
├── _invoke_claude()          — subprocess.run with timeout, captures stdout/stderr
├── _parse_response()         — Extracts sections from Claude's Markdown output
└── _fallback_parse()         — Uses raw output when structured parsing fails

ReasoningResult (dataclass)
├── analysis: str             — Content of ### Analysis section
├── priority_assessment: str  — Content of ### Priority Assessment section
├── recommended_actions: str  — Content of ### Recommended Actions section
├── approval_requests: list   — Parsed approval request data
├── raw_response: str         — Full Claude response text
├── duration_ms: int          — How long the invocation took
├── used_fallback: bool       — Whether fallback parsing was used
```

---

## ReasoningResult Dataclass

```python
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
    approval_requests: list[dict[str, str]] = field(default_factory=list)
    raw_response: str = ''
    duration_ms: int = 0
    used_fallback: bool = False
```

---

## ClaudeInterface Class

```python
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
```

### Constructor

```python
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
```

**Behavior:**
- Store all parameters as private attributes
- Create logger: `self._logger = logging.getLogger('claude_interface')`

---

### is_available()

```python
def is_available(self) -> bool:
    """Check if the Claude Code CLI is installed and accessible.

    Runs 'claude --version' to verify the CLI is available.

    Returns:
        True if claude CLI is accessible, False otherwise.
    """
```

**Behavior:**
- Run `subprocess.run(['claude', '--version'], capture_output=True, text=True, timeout=10)`
- Return `True` if return code is 0
- Return `False` on `FileNotFoundError`, `subprocess.TimeoutExpired`, or any other exception
- Log result at DEBUG level

---

### reason_about_task()

```python
def reason_about_task(
    self,
    task_type: str,
    task_content: str,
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

    Returns:
        ReasoningResult with parsed analysis sections.

    Raises:
        TransientError: On timeout or subprocess failure.
        ConfigurationError: If Claude CLI is not installed.
        ReasoningError: If reasoning fails in an unexpected way.
    """
```

**Behavior:**
1. Build prompt: `prompt = self._build_prompt(task_type, task_content)`
2. Record start time: `start_ms = time.monotonic()`
3. Invoke Claude: `raw_response = self._invoke_claude(prompt)`
4. Calculate duration: `duration_ms = int((time.monotonic() - start_ms) * 1000)`
5. Parse response: `result = self._parse_response(raw_response)`
6. Set timing: `result.duration_ms = duration_ms`
7. Set raw response: `result.raw_response = raw_response`
8. Log the invocation:
   ```python
   self._log_writer.log_action(
       component='claude_interface',
       action='reason_about_task',
       result='success',
       input_data={'task_type': task_type},
       output_data={
           'used_fallback': result.used_fallback,
           'approval_count': len(result.approval_requests),
       },
       duration_ms=duration_ms,
   )
   ```
9. Return result

---

### _build_prompt()

```python
def _build_prompt(self, task_type: str, task_content: str) -> str:
    """Build a complete prompt by combining template with vault context.

    Reads the company handbook and business goals from the vault
    and substitutes them into the appropriate prompt template.

    Args:
        task_type: Type of task for template selection.
        task_content: Full task file content.

    Returns:
        Complete prompt string ready for Claude.
    """
```

**Behavior:**
1. Read handbook: `handbook = self._vault_manager.read_company_handbook()`
2. Read goals: `goals = self._vault_manager.read_business_goals()`
3. Build prompt: `return build_prompt(task_type, task_content, handbook, goals)`

---

### _invoke_claude()

```python
def _invoke_claude(self, prompt: str) -> str:
    """Invoke the Claude CLI as a subprocess.

    Runs 'claude -p <prompt> --output-format text' and returns
    the stdout output.

    Args:
        prompt: Complete prompt string to send to Claude.

    Returns:
        Claude's response text (stdout).

    Raises:
        TransientError: On timeout or non-zero exit code.
        ConfigurationError: If claude CLI is not found.
    """
```

**Behavior:**
```python
try:
    result = subprocess.run(
        ['claude', '-p', prompt, '--output-format', 'text'],
        capture_output=True,
        text=True,
        timeout=self._timeout,
        encoding='utf-8',
    )
except FileNotFoundError as e:
    raise ConfigurationError(
        'Claude Code CLI not found. '
        'Install from: https://claude.ai/code'
    ) from e
except subprocess.TimeoutExpired as e:
    raise TransientError(
        f'Claude timed out after {self._timeout}s'
    ) from e

if result.returncode != 0:
    self._logger.error('Claude exited with code %d: %s', result.returncode, result.stderr)
    raise TransientError(
        f'Claude exited with code {result.returncode}: {result.stderr.strip()}'
    )

response = result.stdout.strip()
if not response:
    self._logger.warning('Claude returned empty response')
    raise TransientError('Claude returned empty response')

return response
```

---

### _parse_response()

```python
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
```

**Behavior:**
1. Try to extract sections using `_extract_section()` helper
2. Extract: `analysis`, `priority_assessment`, `recommended_actions`, `approval_requests_text`
3. Parse approval requests from the extracted text
4. If at least `analysis` OR `recommended_actions` was found → structured parse succeeded
5. If neither found → call `_fallback_parse(response)`

```python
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
```

---

### _extract_section()

```python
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
```

**Behavior:**
- Use regex or string splitting to find `### {section_name}` (case-insensitive)
- Extract everything between this header and the next `###` header (or end of text)
- Strip leading/trailing whitespace from the extracted content
- Return empty string if section not found

**Implementation:**
```python
pattern = re.compile(
    rf'###\s*{re.escape(section_name)}\s*\n(.*?)(?=\n###\s|\Z)',
    re.DOTALL | re.IGNORECASE,
)
match = pattern.search(response)
if match:
    return match.group(1).strip()
return ''
```

---

### _parse_approval_requests()

```python
def _parse_approval_requests(self, text: str) -> list[dict[str, str]]:
    """Parse approval request items from the Approval Requests section.

    Extracts structured data from the approval requests text.
    Each request should have: action_type, description, risk_level, reasoning.

    Args:
        text: Content of the ### Approval Requests section.

    Returns:
        List of dicts with approval request data. Empty list if
        no requests found or text is empty.
    """
```

**Behavior:**
- If text is empty, return empty list
- Try to parse bullet points or numbered items
- For each item, try to extract:
  - `action_type`: Look for "Action type:" or "Type:" prefix
  - `description`: Look for "Description:" prefix or first line
  - `risk_level`: Look for "Risk:" or "Risk level:" prefix
  - `reasoning`: Look for "Why:" or "Reasoning:" or "Reason:" prefix
- If parsing fails for an item, create a generic entry with the raw text as description
- Return list of dicts

**Practical parsing approach:**
```python
requests: list[dict[str, str]] = []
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
```

---

### _extract_field()

```python
def _extract_field(self, text: str, field_names: list[str]) -> str:
    """Extract a field value from text by looking for label prefixes.

    Searches for patterns like "Label: value" or "- Label: value".

    Args:
        text: Text block to search.
        field_names: List of possible label names (case-insensitive).

    Returns:
        Extracted value, or empty string if not found.
    """
```

**Behavior:**
- For each field_name, search for pattern: `{field_name}:\s*(.+)`  (case-insensitive)
- Return first match's captured group, stripped
- If none found, return empty string

---

### _fallback_parse()

```python
def _fallback_parse(self, response: str) -> ReasoningResult:
    """Create a ReasoningResult when structured parsing fails.

    Uses the entire response as the recommended_actions field
    and creates a generic approval request.

    Args:
        response: Raw Claude response text.

    Returns:
        ReasoningResult with used_fallback=True.
    """
```

**Behavior:**
```python
self._logger.warning('Structured parsing failed, using fallback')
return ReasoningResult(
    analysis='Unable to parse structured analysis from Claude response.',
    priority_assessment='medium',
    recommended_actions=response,
    approval_requests=[{
        'action_type': 'manual',
        'description': 'Review Claude response and determine actions manually',
        'risk_level': 'medium',
        'reasoning': 'Automated parsing could not extract structured data.',
    }],
    used_fallback=True,
)
```

---

## Module Structure

```python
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

import logging
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ai_employee.exceptions import (
    ConfigurationError,
    ReasoningError,
    TransientError,
)
from ai_employee.reasoning.prompt_templates import build_prompt
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


@dataclass
class ReasoningResult:
    """Result of Claude Code reasoning about a task."""
    analysis: str = ''
    priority_assessment: str = ''
    recommended_actions: str = ''
    approval_requests: list[dict[str, str]] = field(default_factory=list)
    raw_response: str = ''
    duration_ms: int = 0
    used_fallback: bool = False


class ClaudeInterface:
    """Wrapper for invoking Claude Code as a subprocess."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        timeout: int = 300,
    ) -> None: ...

    def is_available(self) -> bool: ...
    def reason_about_task(self, task_type: str, task_content: str) -> ReasoningResult: ...
    def _build_prompt(self, task_type: str, task_content: str) -> str: ...
    def _invoke_claude(self, prompt: str) -> str: ...
    def _parse_response(self, response: str) -> ReasoningResult: ...
    def _extract_section(self, response: str, section_name: str) -> str: ...
    def _parse_approval_requests(self, text: str) -> list[dict[str, str]]: ...
    def _extract_field(self, text: str, field_names: list[str]) -> str: ...
    def _fallback_parse(self, response: str) -> ReasoningResult: ...
```

---

## Tests to Implement

### tests/unit/test_claude_interface.py

**ALL subprocess calls must be mocked — never invoke real Claude in tests.**

```python
"""Tests for Claude Code interface module."""

import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch, PropertyMock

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
```

### Test Helpers

```python
# A well-structured mock response from Claude
STRUCTURED_RESPONSE = '''### Analysis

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
'''

# An unstructured response (no ### headers)
UNSTRUCTURED_RESPONSE = '''The email appears to be from a client
asking for an invoice. I recommend replying with the invoice
attached. This seems fairly urgent given it's a client request.
'''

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
```

### Test Classes and Methods

```python
class TestReasoningResult:
    """Tests for ReasoningResult dataclass."""

    def test_default_values(self) -> None:
        """Test that defaults are sensible."""

    def test_create_with_all_fields(self) -> None:
        """Test creation with all fields specified."""

    def test_approval_requests_default_empty_list(self) -> None:
        """Test that approval_requests defaults to empty list."""

    def test_used_fallback_default_false(self) -> None:
        """Test that used_fallback defaults to False."""


class TestClaudeInterfaceInit:
    """Tests for ClaudeInterface initialization."""

    def test_stores_vault_manager(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_timeout(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that timeout is stored."""

    def test_default_timeout(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that default timeout is 300 seconds."""


class TestIsAvailable:
    """Tests for is_available method."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_true_when_claude_installed(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns True when claude --version succeeds."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run',
           side_effect=FileNotFoundError)
    def test_false_when_claude_missing(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns False when claude not found."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run',
           side_effect=subprocess.TimeoutExpired(cmd='claude', timeout=10))
    def test_false_on_timeout(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test returns False on timeout."""


class TestInvokeClaude:
    """Tests for _invoke_claude method."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_success_returns_stdout(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that successful invocation returns stdout."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run',
           side_effect=FileNotFoundError)
    def test_not_found_raises_configuration_error(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that FileNotFoundError raises ConfigurationError."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run',
           side_effect=subprocess.TimeoutExpired(cmd='claude', timeout=300))
    def test_timeout_raises_transient_error(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that timeout raises TransientError."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_nonzero_exit_raises_transient_error(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that non-zero exit code raises TransientError."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_empty_response_raises_transient_error(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that empty stdout raises TransientError."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_passes_correct_arguments(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that subprocess is called with correct args."""


class TestParseResponse:
    """Tests for _parse_response method."""

    def test_structured_response_extracts_analysis(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Analysis section is extracted."""

    def test_structured_response_extracts_priority(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Priority Assessment is extracted."""

    def test_structured_response_extracts_actions(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that ### Recommended Actions is extracted."""

    def test_structured_response_extracts_approvals(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that approval requests are parsed."""

    def test_structured_response_not_fallback(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that used_fallback is False for structured response."""

    def test_unstructured_uses_fallback(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that unstructured response triggers fallback."""

    def test_fallback_sets_flag(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that used_fallback is True on fallback."""

    def test_fallback_uses_raw_as_actions(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that fallback puts raw response in recommended_actions."""

    def test_fallback_creates_generic_approval(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that fallback creates one generic approval request."""

    def test_partial_sections_still_structured(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that having only Analysis section counts as structured."""


class TestExtractSection:
    """Tests for _extract_section method."""

    def test_extracts_section_content(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test extraction of section between headers."""

    def test_returns_empty_for_missing_section(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test empty string returned for nonexistent section."""

    def test_case_insensitive(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that section matching is case-insensitive."""

    def test_extracts_until_next_header(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that extraction stops at next ### header."""

    def test_extracts_until_end_if_last_section(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that last section extracts until end of text."""

    def test_strips_whitespace(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that extracted content is stripped."""


class TestParseApprovalRequests:
    """Tests for _parse_approval_requests method."""

    def test_parses_structured_approvals(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test parsing of well-structured approval items."""

    def test_empty_text_returns_empty_list(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that empty text returns empty list."""

    def test_extracts_action_type(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that action_type field is extracted."""

    def test_extracts_description(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that description field is extracted."""

    def test_extracts_risk_level(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that risk_level field is extracted."""

    def test_extracts_reasoning(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that reasoning field is extracted."""

    def test_handles_missing_fields(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that missing fields default to empty string."""


class TestExtractField:
    """Tests for _extract_field helper method."""

    def test_finds_labeled_field(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test extraction of 'Label: value' pattern."""

    def test_case_insensitive(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that field matching is case-insensitive."""

    def test_returns_empty_when_not_found(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test empty string when field not found."""

    def test_tries_multiple_names(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that multiple field name alternatives are tried."""


class TestReasonAboutTask:
    """Tests for reason_about_task full pipeline."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_returns_reasoning_result(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that a ReasoningResult is returned."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_task_content(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt sent to Claude includes task content."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_handbook(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt includes company handbook."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_prompt_includes_goals(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the prompt includes business goals."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_logs_invocation(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that the invocation is logged via LogWriter."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_duration_is_tracked(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that duration_ms is set in the result."""

    @patch('ai_employee.reasoning.claude_interface.subprocess.run')
    def test_raw_response_is_stored(
        self, mock_run: MagicMock, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that raw_response contains Claude's full output."""


class TestBuildPrompt:
    """Tests for _build_prompt method."""

    def test_reads_handbook_from_vault(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that handbook is read from vault."""

    def test_reads_goals_from_vault(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that goals are read from vault."""

    def test_returns_string(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that a string prompt is returned."""

    def test_includes_task_content(
        self, claude_interface: ClaudeInterface,
    ) -> None:
        """Test that task content appears in the prompt."""
```

---

## Important Test Patterns

### Mocking subprocess for _invoke_claude

```python
@patch('ai_employee.reasoning.claude_interface.subprocess.run')
def test_success_returns_stdout(
    self, mock_run: MagicMock, claude_interface: ClaudeInterface,
) -> None:
    """Test that successful invocation returns stdout."""
    mock_run.return_value = MagicMock(
        returncode=0,
        stdout=STRUCTURED_RESPONSE,
        stderr='',
    )
    result = claude_interface._invoke_claude('test prompt')
    assert result == STRUCTURED_RESPONSE.strip()
```

### Mocking for reason_about_task

```python
@patch('ai_employee.reasoning.claude_interface.subprocess.run')
def test_returns_reasoning_result(
    self, mock_run: MagicMock, claude_interface: ClaudeInterface,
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
```

---

## Completion Checklist

- [ ] `src/ai_employee/reasoning/claude_interface.py` has module-level docstring
- [ ] `ReasoningResult` dataclass with all 7 fields and defaults
- [ ] `ClaudeInterface.__init__()` accepts vault_manager, log_writer, timeout
- [ ] `is_available()` checks `claude --version` subprocess
- [ ] `reason_about_task()` full pipeline: build → invoke → parse → log → return
- [ ] `_build_prompt()` reads handbook + goals from vault, calls build_prompt
- [ ] `_invoke_claude()` runs subprocess with correct args and timeout
- [ ] `_invoke_claude()` raises ConfigurationError on FileNotFoundError
- [ ] `_invoke_claude()` raises TransientError on timeout
- [ ] `_invoke_claude()` raises TransientError on non-zero exit
- [ ] `_invoke_claude()` raises TransientError on empty response
- [ ] `_parse_response()` extracts 4 sections from structured response
- [ ] `_parse_response()` falls back when sections not found
- [ ] `_extract_section()` extracts content between ### headers
- [ ] `_parse_approval_requests()` extracts action_type, description, risk, reasoning
- [ ] `_extract_field()` finds "Label: value" patterns case-insensitively
- [ ] `_fallback_parse()` creates generic result with used_fallback=True
- [ ] Duration tracked in milliseconds via time.monotonic()
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('claude_interface')`
- [ ] No print() statements
- [ ] No bare except: (specific exceptions only)
- [ ] Single quotes throughout
- [ ] `tests/unit/test_claude_interface.py` has module docstring
- [ ] ALL subprocess.run calls mocked — never invokes real Claude
- [ ] STRUCTURED_RESPONSE and UNSTRUCTURED_RESPONSE test constants defined
- [ ] 10 test classes with 45+ test methods total
- [ ] Tests cover: dataclass, init, is_available, invoke, parse, extract, approvals, field, pipeline, build
- [ ] All tests pass: `uv run pytest tests/unit/test_claude_interface.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/reasoning/claude_interface.py tests/unit/test_claude_interface.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/reasoning/claude_interface.py`
- [ ] Git commit: `feat(reasoning): Claude Code subprocess interface with timeout and fallback parsing`