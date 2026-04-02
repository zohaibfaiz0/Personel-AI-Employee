# Current Task: 3.1 — Prompt Templates

## Objective
Create the prompt template module with structured templates for each task type. When Claude Code is asked to reason about a task, the system builds a prompt from these templates, substituting in the task content, company handbook, and business goals. The templates instruct Claude to produce output with specific sections that the system can parse.

This is the first task in Phase 3: Reasoning. The module is self-contained with no dependencies on other ai_employee modules — it only uses stdlib.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/reasoning/prompt_templates.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_prompt_templates.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
from typing import Any
```

This module is fully self-contained. No imports from other `ai_employee` modules are needed. It only uses stdlib.

---

## Architecture Overview

```
prompt_templates.py
├── EMAIL_TRIAGE_TEMPLATE      — Template for email task analysis
├── FILE_ANALYSIS_TEMPLATE     — Template for dropped file analysis
├── SYSTEM_ALERT_TEMPLATE      — Template for system alert analysis
├── DEFAULT_TEMPLATE           — Fallback template for unknown types
├── get_prompt_template()      — Returns template by task type
└── build_prompt()             — Substitutes placeholders into template
```

Each template instructs Claude to output these parseable sections:
- `### Analysis` — Understanding of the task
- `### Priority Assessment` — Evaluation of urgency
- `### Recommended Actions` — Numbered list with risk metadata
- `### Approval Requests` — Structured items needing human sign-off

---

## Template Constants

### EMAIL_TRIAGE_TEMPLATE

```python
EMAIL_TRIAGE_TEMPLATE: str = '''You are an AI assistant acting as a digital employee.
Your role is to analyze incoming emails and recommend appropriate actions.

## Company Context

{company_handbook}

## Business Goals

{business_goals}

## Task

Analyze the following email and provide your assessment:

{task_content}

## Instructions

Provide your analysis in the following structured format. Use the EXACT section headers shown below.

### Analysis

Summarize the email's purpose, sender intent, and key information.

### Priority Assessment

Evaluate the urgency and importance of this email based on:
- Sender importance (check Key Contacts in handbook)
- Content urgency (deadlines, financial impact)
- Alignment with current business goals
- Required response time

Assign a priority: critical, high, medium, or low.

### Recommended Actions

List specific actions to take, numbered. For each action include:
- Action description
- Risk level (low/medium/high/critical)
- Whether approval is needed (yes/no)

Format each action as:
1. **[ACTION]** Description of action
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]
   - Type: [send_email/create_file/modify_file/schedule_task/external_api]

### Approval Requests

For each action that needs approval, provide:
- Action type (send_email, create_file, etc.)
- Description of what will be done
- Risk level
- Why this action is recommended
'''
```

### FILE_ANALYSIS_TEMPLATE

```python
FILE_ANALYSIS_TEMPLATE: str = '''You are an AI assistant acting as a digital employee.
Your role is to analyze newly received files and recommend appropriate actions.

## Company Context

{company_handbook}

## Business Goals

{business_goals}

## Task

Analyze the following file that was dropped into the system:

{task_content}

## Instructions

Provide your analysis in the following structured format. Use the EXACT section headers shown below.

### Analysis

Describe the file's likely purpose, content type, and relevance to the business.

### Priority Assessment

Evaluate the urgency based on:
- File type and content indicators
- Relevance to current business goals
- Any time-sensitive elements (dates in filename, etc.)

Assign a priority: critical, high, medium, or low.

### Recommended Actions

List specific actions to take, numbered. For each action include:
1. **[ACTION]** Description of action
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]
   - Type: [create_file/modify_file/schedule_task]

### Approval Requests

For each action that needs approval, provide:
- Action type
- Description of what will be done
- Risk level
- Why this action is recommended
'''
```

### SYSTEM_ALERT_TEMPLATE

```python
SYSTEM_ALERT_TEMPLATE: str = '''You are an AI assistant acting as a digital employee.
Your role is to analyze system alerts and recommend corrective actions.

## Company Context

{company_handbook}

## Business Goals

{business_goals}

## Task

Analyze the following system alert:

{task_content}

## Instructions

Provide your analysis in the following structured format. Use the EXACT section headers shown below.

### Analysis

Describe the alert's nature, potential impact, and root cause assessment.

### Priority Assessment

Evaluate the severity based on:
- System impact (which components are affected)
- User impact (is functionality degraded)
- Data risk (is any data at risk)
- Time sensitivity (how quickly must this be resolved)

Assign a priority: critical, high, medium, or low.

### Recommended Actions

List corrective actions, numbered. For each action include:
1. **[ACTION]** Description of corrective action
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]
   - Type: [modify_file/create_file/external_api/schedule_task]

### Approval Requests

For each action that needs approval, provide:
- Action type
- Description of what will be done
- Risk level
- Why this action is recommended
'''
```

### DEFAULT_TEMPLATE

```python
DEFAULT_TEMPLATE: str = '''You are an AI assistant acting as a digital employee.
Your role is to analyze tasks and recommend appropriate actions.

## Company Context

{company_handbook}

## Business Goals

{business_goals}

## Task

Analyze the following task:

{task_content}

## Instructions

Provide your analysis in the following structured format. Use the EXACT section headers shown below.

### Analysis

Summarize the task's purpose and key details.

### Priority Assessment

Evaluate the urgency and importance.
Assign a priority: critical, high, medium, or low.

### Recommended Actions

List specific actions to take, numbered. For each action include:
1. **[ACTION]** Description of action
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]
   - Type: [send_email/create_file/modify_file/schedule_task/external_api]

### Approval Requests

For each action that needs approval, provide:
- Action type
- Description of what will be done
- Risk level
- Why this action is recommended
'''
```

---

## Template Placeholder Mapping

All templates use exactly 3 placeholders:

| Placeholder | Source | Description |
|---|---|---|
| `{task_content}` | The full Markdown content of the task file | Includes frontmatter and body |
| `{company_handbook}` | `Config/Company_Handbook.md` content | Company context for decisions |
| `{business_goals}` | `Config/Business_Goals.md` content | Current business objectives |

---

## Functions to Implement

### 1. get_prompt_template

```python
def get_prompt_template(task_type: str) -> str:
    """Get the prompt template for a given task type.

    Args:
        task_type: The type of task. Known types: 'email', 'file',
            'system_alert'. Any other type returns the default template.

    Returns:
        The prompt template string with {placeholders}.

    Example:
        >>> template = get_prompt_template('email')
        >>> '{task_content}' in template
        True
        >>> template = get_prompt_template('unknown_type')
        >>> template == DEFAULT_TEMPLATE
        True
    """
```

**Behavior:**
- Map `'email'` → `EMAIL_TRIAGE_TEMPLATE`
- Map `'file'` → `FILE_ANALYSIS_TEMPLATE`
- Map `'system_alert'` → `SYSTEM_ALERT_TEMPLATE`
- Any other type → `DEFAULT_TEMPLATE`
- Log at DEBUG level which template was selected

---

### 2. build_prompt

```python
def build_prompt(
    task_type: str,
    task_content: str,
    company_handbook: str,
    business_goals: str,
) -> str:
    """Build a complete prompt by substituting content into a template.

    Gets the appropriate template for the task type and replaces
    all placeholders with actual content.

    Args:
        task_type: Type of task ('email', 'file', 'system_alert', etc.).
        task_content: Full Markdown content of the task file.
        company_handbook: Content of Company_Handbook.md.
        business_goals: Content of Business_Goals.md.

    Returns:
        Complete prompt string with all placeholders resolved.

    Raises:
        ValueError: If any placeholder remains unresolved after substitution.

    Example:
        >>> prompt = build_prompt(
        ...     task_type='email',
        ...     task_content='# Email from client',
        ...     company_handbook='# Handbook\\n\\nBe professional.',
        ...     business_goals='# Goals\\n\\nGrow revenue.',
        ... )
        >>> '{task_content}' in prompt
        False
        >>> '# Email from client' in prompt
        True
    """
```

**Behavior:**
1. Get template: `template = get_prompt_template(task_type)`
2. Substitute placeholders using `str.format()`:
   ```python
   prompt = template.format(
       task_content=task_content,
       company_handbook=company_handbook,
       business_goals=business_goals,
   )
   ```
3. Verify no unresolved placeholders remain:
   - Check if `'{' in prompt and '}' in prompt` with a simple regex for `{word}` patterns
   - If unresolved placeholders found, raise `ValueError`
   - Be careful: the task content itself may contain curly braces in code blocks, so only check for our specific placeholder pattern `{task_content}`, `{company_handbook}`, `{business_goals}`
4. Return the complete prompt

**Placeholder verification approach:**
```python
# Check specifically for OUR placeholders that should have been resolved
unresolved = []
for placeholder in ['{task_content}', '{company_handbook}', '{business_goals}']:
    if placeholder in prompt:
        unresolved.append(placeholder)
if unresolved:
    raise ValueError(f'Unresolved placeholders: {", ".join(unresolved)}')
```

---

## Module Structure

```python
"""Prompt templates for Claude Code reasoning.

This module provides structured prompt templates used when asking
Claude Code to analyze tasks. Each task type (email, file, system_alert)
has a specialized template that guides Claude to produce output in
a specific parseable format.

Template Placeholders:
    {task_content}      — Full Markdown content of the task file
    {company_handbook}  — Content of Config/Company_Handbook.md
    {business_goals}    — Content of Config/Business_Goals.md

Output Sections (Claude is instructed to produce these):
    ### Analysis            — Task understanding
    ### Priority Assessment — Urgency evaluation
    ### Recommended Actions — Numbered action list with risk/approval metadata
    ### Approval Requests   — Structured items needing human sign-off

Task Type → Template Mapping:
    'email'        → EMAIL_TRIAGE_TEMPLATE
    'file'         → FILE_ANALYSIS_TEMPLATE
    'system_alert' → SYSTEM_ALERT_TEMPLATE
    (other)        → DEFAULT_TEMPLATE

Usage:
    >>> from ai_employee.reasoning.prompt_templates import build_prompt
    >>>
    >>> prompt = build_prompt(
    ...     task_type='email',
    ...     task_content='# New Email: Invoice Request...',
    ...     company_handbook='# Company Handbook...',
    ...     business_goals='# Business Goals...',
    ... )
    >>> # prompt is now a complete string ready to send to Claude
"""

import logging
import re

logger = logging.getLogger(__name__)


# --- Template Constants ---

EMAIL_TRIAGE_TEMPLATE: str = '''...'''

FILE_ANALYSIS_TEMPLATE: str = '''...'''

SYSTEM_ALERT_TEMPLATE: str = '''...'''

DEFAULT_TEMPLATE: str = '''...'''

# --- Template mapping ---

_TEMPLATE_MAP: dict[str, str] = {
    'email': EMAIL_TRIAGE_TEMPLATE,
    'file': FILE_ANALYSIS_TEMPLATE,
    'system_alert': SYSTEM_ALERT_TEMPLATE,
}


def get_prompt_template(task_type: str) -> str:
    ...


def build_prompt(
    task_type: str,
    task_content: str,
    company_handbook: str,
    business_goals: str,
) -> str:
    ...
```

---

## Tests to Implement

### tests/unit/test_prompt_templates.py

```python
"""Tests for prompt templates module."""

import pytest

from ai_employee.reasoning.prompt_templates import (
    DEFAULT_TEMPLATE,
    EMAIL_TRIAGE_TEMPLATE,
    FILE_ANALYSIS_TEMPLATE,
    SYSTEM_ALERT_TEMPLATE,
    build_prompt,
    get_prompt_template,
)
```

### Test Classes and Methods

```python
class TestGetPromptTemplate:
    """Tests for get_prompt_template function."""

    def test_email_returns_email_template(self) -> None:
        """Test that 'email' type returns EMAIL_TRIAGE_TEMPLATE."""

    def test_file_returns_file_template(self) -> None:
        """Test that 'file' type returns FILE_ANALYSIS_TEMPLATE."""

    def test_system_alert_returns_alert_template(self) -> None:
        """Test that 'system_alert' returns SYSTEM_ALERT_TEMPLATE."""

    def test_unknown_type_returns_default(self) -> None:
        """Test that unknown task type returns DEFAULT_TEMPLATE."""

    def test_manual_type_returns_default(self) -> None:
        """Test that 'manual' task type returns DEFAULT_TEMPLATE."""

    def test_empty_string_returns_default(self) -> None:
        """Test that empty string returns DEFAULT_TEMPLATE."""


class TestBuildPrompt:
    """Tests for build_prompt function."""

    def test_substitutes_task_content(self) -> None:
        """Test that {task_content} is replaced with actual content."""

    def test_substitutes_company_handbook(self) -> None:
        """Test that {company_handbook} is replaced with handbook content."""

    def test_substitutes_business_goals(self) -> None:
        """Test that {business_goals} is replaced with goals content."""

    def test_no_unresolved_placeholders(self) -> None:
        """Test that no {placeholder} patterns remain in output."""

    def test_includes_task_content_text(self) -> None:
        """Test that the actual task text appears in the prompt."""

    def test_includes_handbook_text(self) -> None:
        """Test that the actual handbook text appears in the prompt."""

    def test_includes_goals_text(self) -> None:
        """Test that the actual goals text appears in the prompt."""

    def test_uses_correct_template_for_type(self) -> None:
        """Test that build_prompt selects the right template."""

    def test_email_prompt_has_email_instructions(self) -> None:
        """Test that email prompt mentions email-specific analysis."""

    def test_file_prompt_has_file_instructions(self) -> None:
        """Test that file prompt mentions file-specific analysis."""

    def test_handles_multiline_content(self) -> None:
        """Test that multiline task content is properly substituted."""

    def test_handles_special_characters_in_content(self) -> None:
        """Test that content with special chars doesn't break formatting."""

    def test_handles_empty_handbook(self) -> None:
        """Test that empty handbook string is handled gracefully."""

    def test_handles_empty_goals(self) -> None:
        """Test that empty goals string is handled gracefully."""


class TestTemplateStructure:
    """Tests for template content and structure."""

    def test_email_template_has_analysis_section(self) -> None:
        """Test that email template instructs Claude to produce ### Analysis."""

    def test_email_template_has_priority_section(self) -> None:
        """Test that template has ### Priority Assessment."""

    def test_email_template_has_actions_section(self) -> None:
        """Test that template has ### Recommended Actions."""

    def test_email_template_has_approval_section(self) -> None:
        """Test that template has ### Approval Requests."""

    def test_file_template_has_all_sections(self) -> None:
        """Test that file template has all 4 required sections."""

    def test_alert_template_has_all_sections(self) -> None:
        """Test that alert template has all 4 required sections."""

    def test_default_template_has_all_sections(self) -> None:
        """Test that default template has all 4 required sections."""

    def test_all_templates_have_task_content_placeholder(self) -> None:
        """Test that all templates contain {task_content}."""

    def test_all_templates_have_handbook_placeholder(self) -> None:
        """Test that all templates contain {company_handbook}."""

    def test_all_templates_have_goals_placeholder(self) -> None:
        """Test that all templates contain {business_goals}."""

    def test_email_template_mentions_sender(self) -> None:
        """Test that email template mentions sender analysis."""

    def test_alert_template_mentions_system_impact(self) -> None:
        """Test that alert template mentions system impact assessment."""


class TestTemplateConstants:
    """Tests for template constant definitions."""

    def test_email_template_is_string(self) -> None:
        """Test that EMAIL_TRIAGE_TEMPLATE is a string."""

    def test_file_template_is_string(self) -> None:
        """Test that FILE_ANALYSIS_TEMPLATE is a string."""

    def test_alert_template_is_string(self) -> None:
        """Test that SYSTEM_ALERT_TEMPLATE is a string."""

    def test_default_template_is_string(self) -> None:
        """Test that DEFAULT_TEMPLATE is a string."""

    def test_templates_are_non_empty(self) -> None:
        """Test that all templates have substantial content."""

    def test_email_template_distinct_from_default(self) -> None:
        """Test that email template is different from default."""

    def test_file_template_distinct_from_default(self) -> None:
        """Test that file template is different from default."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/reasoning/prompt_templates.py` has module-level docstring
- [ ] `EMAIL_TRIAGE_TEMPLATE` constant with email-specific analysis instructions
- [ ] `FILE_ANALYSIS_TEMPLATE` constant with file-specific analysis instructions
- [ ] `SYSTEM_ALERT_TEMPLATE` constant with alert-specific analysis instructions
- [ ] `DEFAULT_TEMPLATE` constant as fallback for unknown types
- [ ] All 4 templates instruct Claude to produce: ### Analysis, ### Priority Assessment, ### Recommended Actions, ### Approval Requests
- [ ] All 4 templates have {task_content}, {company_handbook}, {business_goals} placeholders
- [ ] `_TEMPLATE_MAP` dict mapping task types to templates
- [ ] `get_prompt_template()` returns correct template for known types, DEFAULT for unknown
- [ ] `build_prompt()` substitutes all 3 placeholders into the template
- [ ] `build_prompt()` verifies no placeholder remains unresolved
- [ ] All functions have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger(__name__)` at module level
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes throughout
- [ ] No imports from other ai_employee modules (self-contained, stdlib only)
- [ ] `tests/unit/test_prompt_templates.py` has module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] 4 test classes with 35+ test methods total
- [ ] Tests cover: get_prompt_template mapping, build_prompt substitution, template structure, constants
- [ ] All tests pass: `uv run pytest tests/unit/test_prompt_templates.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/reasoning/prompt_templates.py tests/unit/test_prompt_templates.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/reasoning/prompt_templates.py`
- [ ] Git commit: `feat(reasoning): structured prompt templates for all task types`