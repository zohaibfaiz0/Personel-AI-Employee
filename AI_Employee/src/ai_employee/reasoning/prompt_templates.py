"""Prompt templates for Claude Code reasoning.

This module provides structured prompt templates used when asking
Claude Code to analyze tasks. Each task type (email, file, system_alert)
has a specialized template that guides Claude to produce output in
a specific parseable format.

Template Placeholders:
    {task_content}     — Full Markdown content of the task file
    {context_section}  — Domain-aware context (company handbook, goals, etc.)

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

Domain Support:
    - domain='personal' → Includes personal goals
    - domain='business' → Includes business goals and company handbook
    - domain=None → Includes both (backward compatible)
"""

import logging

logger = logging.getLogger(__name__)


# --- Template Constants ---

EMAIL_TRIAGE_TEMPLATE: str = """IMPORTANT: You MUST respond ONLY with the structured format below. Do NOT add greetings, introductions, or conversational text. Start your response immediately with "### Analysis".

You are an AI assistant acting as a digital employee.
Your role is to analyze incoming emails and recommend appropriate actions.

{context_section}

## Task

Analyze the following email and provide your assessment:

{task_content}

## Required Output Format (respond with EXACTLY this structure)

### Analysis
[Your analysis here]

### Priority Assessment
Priority: [critical/high/medium/low]
Reasoning: [brief explanation]

### Recommended Actions
1. **[send_email/create_file/modify_file/schedule_task]** Action description
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]

### Approval Requests
- Action type: [type from list: send_email, create_file, modify_file, delete_file, external_api, schedule_task]
- Description: [what will be done]
- Risk level: [low/medium/high/critical]
- Reasoning: [why recommended]
"""

FILE_ANALYSIS_TEMPLATE: str = """IMPORTANT: You MUST respond ONLY with the structured format below. Do NOT add greetings, introductions, or conversational text. Start your response immediately with "### Analysis".

You are an AI assistant acting as a digital employee.
Your role is to analyze newly received files and recommend appropriate actions.

{context_section}

## Task

Analyze the following file that was dropped into the system:

{task_content}

## Required Output Format (respond with EXACTLY this structure)

### Analysis
[Your analysis here]

### Priority Assessment
Priority: [critical/high/medium/low]
Reasoning: [brief explanation]

### Recommended Actions
1. **[create_file/modify_file/schedule_task]** Action description
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]

### Approval Requests
- Action type: [type from list: send_email, create_file, modify_file, delete_file, external_api, schedule_task]
- Description: [what will be done]
- Risk level: [low/medium/high/critical]
- Reasoning: [why recommended]
"""

SYSTEM_ALERT_TEMPLATE: str = """IMPORTANT: You MUST respond ONLY with the structured format below. Do NOT add greetings, introductions, or conversational text. Start your response immediately with "### Analysis".

You are an AI assistant acting as a digital employee.
Your role is to analyze system alerts and recommend corrective actions.

{context_section}

## Task

Analyze the following system alert:

{task_content}

## Required Output Format (respond with EXACTLY this structure)

### Analysis
[Your analysis here]

### Priority Assessment
Priority: [critical/high/medium/low]
Reasoning: [brief explanation]

### Recommended Actions
1. **[modify_file/create_file/external_api/schedule_task]** Corrective action
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]

### Approval Requests
- Action type: [type from list: send_email, create_file, modify_file, delete_file, external_api, schedule_task]
- Description: [what will be done]
- Risk level: [low/medium/high/critical]
- Reasoning: [why recommended]
"""

DEFAULT_TEMPLATE: str = """IMPORTANT: You MUST respond ONLY with the structured format below. Do NOT add greetings, introductions, or conversational text. Start your response immediately with "### Analysis".

You are an AI assistant acting as a digital employee.
Your role is to analyze tasks and recommend appropriate actions.

{context_section}

## Task

Analyze the following task:

{task_content}

## Required Output Format (respond with EXACTLY this structure)

### Analysis
[Your analysis here]

### Priority Assessment
Priority: [critical/high/medium/low]
Reasoning: [brief explanation]

### Recommended Actions
1. **[send_email/create_file/modify_file/schedule_task/external_api]** Action description
   - Risk: [low/medium/high/critical]
   - Approval needed: [yes/no]

### Approval Requests
- Action type: [type from list: send_email, create_file, modify_file, delete_file, external_api, schedule_task]
- Description: [what will be done]
- Risk level: [low/medium/high/critical]
- Reasoning: [why recommended]
"""

# --- Template mapping ---

_TEMPLATE_MAP: dict[str, str] = {
    'email': EMAIL_TRIAGE_TEMPLATE,
    'file': FILE_ANALYSIS_TEMPLATE,
    'system_alert': SYSTEM_ALERT_TEMPLATE,
}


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
    template = _TEMPLATE_MAP.get(task_type, DEFAULT_TEMPLATE)
    logger.debug(
        'Selected %s template for task_type=%s',
        'email'
        if template is EMAIL_TRIAGE_TEMPLATE
        else 'file'
        if template is FILE_ANALYSIS_TEMPLATE
        else 'alert'
        if template is SYSTEM_ALERT_TEMPLATE
        else 'default',
        task_type,
    )
    return template


def build_prompt(
    task_type: str,
    task_content: str,
    company_handbook: str,
    business_goals: str,
    personal_goals: str = '',
    domain: str | None = None,
) -> str:
    """Build a complete prompt by substituting content into a template.

    Gets the appropriate template for the task type and replaces
    all placeholders with actual content.

    Args:
        task_type: Type of task ('email', 'file', 'system_alert', etc.).
        task_content: Full Markdown content of the task file.
        company_handbook: Content of Company_Handbook.md.
        business_goals: Content of Business_Goals.md.
        personal_goals: Content of Personal_Goals.md (optional).
        domain: Optional domain ('personal', 'business', or None for both).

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
        ...     personal_goals='# Personal\\n\\nStay healthy.',
        ...     domain='business',
        ... )
        >>> '{task_content}' in prompt
        False
        >>> '# Email from client' in prompt
        True
    """
    template = get_prompt_template(task_type)

    # Build context section based on domain
    if domain == 'personal':
        # Personal domain: only personal goals
        context_section = f'## Personal Context\n\n{personal_goals}'
    elif domain == 'business':
        # Business domain: handbook and business goals
        context_section = (
            f'## Company Context\n\n{company_handbook}\n\n## Business Goals\n\n{business_goals}'
        )
    else:
        # No domain specified: include all context (backward compatible)
        context_parts = [f'## Company Context\n\n{company_handbook}']
        if business_goals:
            context_parts.append(f'## Business Goals\n\n{business_goals}')
        if personal_goals:
            context_parts.append(f'## Personal Goals\n\n{personal_goals}')
        context_section = '\n\n'.join(context_parts)

    # Use str.replace() instead of str.format() to avoid issues
    # with curly braces in user content (e.g., code blocks, JSON)
    prompt = template.replace('{task_content}', task_content)
    prompt = prompt.replace('{context_section}', context_section)

    # Verify our placeholders were resolved
    unresolved: list[str] = []
    for placeholder in ['{task_content}', '{context_section}']:
        if placeholder in prompt:
            unresolved.append(placeholder)

    if unresolved:
        raise ValueError(f'Unresolved placeholders: {", ".join(unresolved)}')

    return prompt
