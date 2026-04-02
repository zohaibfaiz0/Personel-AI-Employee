"""Prompt templates for Claude Code reasoning."""

import logging

logger = logging.getLogger(__name__)

EMAIL_TRIAGE_TEMPLATE: str = '''You are an AI assistant...
{company_handbook}
...
{business_goals}
...
{task_content}
...
### Analysis
### Priority Assessment
### Recommended Actions
### Approval Requests
'''

FILE_ANALYSIS_TEMPLATE: str = '''...'''
SYSTEM_ALERT_TEMPLATE: str = '''...'''
DEFAULT_TEMPLATE: str = '''...'''

_TEMPLATE_MAP: dict[str, str] = {
    'email': EMAIL_TRIAGE_TEMPLATE,
    'file': FILE_ANALYSIS_TEMPLATE,
    'system_alert': SYSTEM_ALERT_TEMPLATE,
}


def get_prompt_template(task_type: str) -> str:
    """Get the prompt template for a given task type.

    Returns DEFAULT_TEMPLATE for unknown types.
    """
    return _TEMPLATE_MAP.get(task_type, DEFAULT_TEMPLATE)


def build_prompt(
    task_type: str,
    task_content: str,
    company_handbook: str,
    business_goals: str,
) -> str:
    """Build a complete prompt by substituting content into a template.

    Uses str.replace() for safe substitution (handles curly braces
    in user content).

    Raises:
        ValueError: If any placeholder remains unresolved.
    """
    template = get_prompt_template(task_type)
    prompt = template.replace('{task_content}', task_content)
    prompt = prompt.replace('{company_handbook}', company_handbook)
    prompt = prompt.replace('{business_goals}', business_goals)

    unresolved = []
    for placeholder in ['{task_content}', '{company_handbook}', '{business_goals}']:
        if placeholder in prompt:
            unresolved.append(placeholder)
    if unresolved:
        raise ValueError(f'Unresolved placeholders: {", ".join(unresolved)}')

    return prompt