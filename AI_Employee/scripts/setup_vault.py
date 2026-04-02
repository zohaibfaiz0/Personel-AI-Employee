"""Automated vault initialization script.

Creates a complete vault structure with all required folders and
template files for the AI Employee system. This script is idempotent —
it is safe to run multiple times without overwriting existing files.

Usage:
    # Using environment variable:
    export VAULT_PATH=/path/to/vault
    uv run python scripts/setup_vault.py

    # Using command-line argument:
    uv run python scripts/setup_vault.py /path/to/vault

    # Using --vault-path flag:
    uv run python scripts/setup_vault.py --vault-path /path/to/vault
"""

import argparse
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def _get_imports():
    """Get required imports by adding project root to path."""
    _project_root = Path(__file__).resolve().parent.parent
    if str(_project_root) not in sys.path:
        sys.path.insert(0, str(_project_root / 'src'))

    from ai_employee.exceptions import ConfigurationError
    from ai_employee.utils.logging_config import setup_logging
    from ai_employee.utils.vault import VaultManager

    return ConfigurationError, VaultManager, setup_logging


def get_vault_path(args: argparse.Namespace) -> Path:
    """Determine the vault path from CLI args or environment variable.

    Priority:
    1. Positional CLI argument
    2. --vault-path CLI flag
    3. VAULT_PATH environment variable

    Args:
        args: Parsed command-line arguments.

    Returns:
        Resolved absolute Path to the vault vault directory.

    Raises:
        ConfigurationError: If no vault path is provided by any method.
    """
    # Dynamically get the ConfigurationError
    config_error, _, _ = _get_imports()

    # Check args.vault_path (positional or flag) first
    vault_path = getattr(args, 'vault_path', None)
    if not vault_path:
        # Fall back to os.environ.get('VAULT_PATH')
        vault_path = os.environ.get('VAULT_PATH')

    if not vault_path:
        raise config_error(
            'No vault path provided. Use positional argument, --vault-path flag, '
            'or VAULT_PATH environment variable.'
        )

    return Path(vault_path).resolve()


def write_template_file(filepath: Path, content: str) -> bool:
    """Write a template file only if it doesn't already exist.

    This ensures idempotent behavior — running the setup script
    multiple times will not overwrite files the user has edited.

    Args:
        filepath: Path where the file should be created.
        content: Template content to write.

    Returns:
        True if the file was created, False if it already existed.
    """
    if filepath.exists():
        logger.info('Skipping %s (already exists)', filepath.name)
        return False

    # Create parent directories if they don't exist
    filepath.parent.mkdir(parents=True, exist_ok=True)

    # Write content with encoding='utf-8'
    filepath.write_text(content, encoding='utf-8')
    logger.info('Created %s', filepath.name)
    return True


def create_dashboard_template() -> str:
    """Generate the template content for Dashboard.md.

    Returns:
        Complete Markdown content for the dashboard template.
    """
    return """# 📊 AI Employee Dashboard

> Last updated: never

## System Status

| Component | Status | Details |
|-----------|--------|---------|
| Gmail Watcher | ⚪ Not Started | - |
| File Watcher | ⚪ Not Started | - |
| Orchestrator | ⚪ Not Started | - |
| Watchdog | ⚪ Not Started | - |

## Pending Actions

| # | Task | Type | Priority | Created | Age |
|---|------|------|----------|---------|-----|
| - | No pending actions | - | - | - | - |

## Awaiting Approval

| # | Action | Risk | Expires | Task |
|---|--------|------|---------|------|
| - | No pending approvals | - | - | - |

## Recent Activity

| Time | Component | Action | Result |
|------|-----------|--------|--------|
| - | System not started | - | - |

## Quick Stats

| Metric | Count |
|--------|-------|
| Inbox | 0 |
| Needs Action | 0 |
| Pending Approval | 0 |
| In Progress | 0 |
| Done (Today) | 0 |
| Rejected (Today) | 0 |"""


def create_system_health_template() -> str:
    """Generate the template content for SYSTEM_HEALTH.md.

    Returns:
        Complete Markdown content for the system health template.
    """
    return """# System Health

> Last checked: never

| Component | Status | PID | Last Seen | Restarts (10m) |
|-----------|--------|-----|-----------|----------------|
| Gmail Watcher | ⚪ Not Started | - | never | 0 |
| File Watcher | ⚪ Not Started | - | never | 0 |
| Orchestrator | ⚪ Not Started | - | never | 0 |
| Watchdog | ⚪ Not Started | - | never | 0 |

## Recent Events

- System not yet started"""


def create_company_handbook_template() -> str:
    """Generate the template content for Config/Company_Handbook.md.

    The handbook contains all the sections defined in the project
    constitution, with placeholder content and instructional comments
    guiding the user on what to fill in.

    Returns:
        Complete Markdown content for the company handbook template.
    """
    return """# Company Handbook

<!-- This file configures how the AI Employee understands your business. -->
<!-- Edit each section below to match your company's details. -->
<!-- The AI reads this file to make informed decisions about your tasks. -->

## 1. Company Identity

<!-- Describe your company: name, industry, size, mission. -->

- **Company Name:** [Your Company Name]
- **Industry:** [Your Industry]
- **Size:** [Number of employees]
- **Mission:** [Your mission statement]

## 2. Communication Style

<!-- How should the AI communicate on your behalf? -->

- **Tone:** Professional and friendly
- **Formality:** Semi-formal
- **Language:** English
- **Sign-off:** Best regards, [Your Name]

## 3. Key Contacts

<!-- List important contacts the AI should recognize. -->
<!-- Format: Name | Email | Role | Notes -->

| Name | Email | Role | Notes |
|------|-------|------|-------|
| [Name] | [email] | [role] | [notes] |

## 4. Business Rules

<!-- Define rules the AI must follow. -->

- Never send emails without approval
- Always CC [manager] on client communications
- Flag invoices over $[amount] as high priority

## 5. Priorities

<!-- What matters most to your business right now? -->

1. [Priority 1]
2. [Priority 2]
3. [Priority 3]

## 6. Sensitive Topics

<!-- Topics that always require human review. -->

- Financial decisions over $[amount]
- Legal matters
- HR/personnel issues
- Client complaints

## 7. Regular Tasks

<!-- Recurring tasks the AI should know about. -->

| Task | Frequency | Details |
|------|-----------|---------|
| [Task name] | [Daily/Weekly/Monthly] | [Description] |"""


def create_business_goals_template() -> str:
    """Generate the template content for Config/Business_Goals.md.

    Returns:
        Complete Markdown content for the business goals template.
    """
    return """# Business Goals

<!-- This file helps the AI understand your current business objectives. -->
<!-- Update this regularly to keep the AI aligned with your priorities. -->

## Revenue Targets

- **Monthly Target:** $[amount]
- **Quarterly Target:** $[amount]
- **Annual Target:** $[amount]

## Key Metrics

| Metric | Current | Target | Status |
|--------|---------|--------|--------|
| [Metric 1] | [value] | [target] | [on track/behind] |
| [Metric 2] | [value] | [target] | [on track/behind] |

## Active Projects

### Project 1: [Name]

- **Status:** [In Progress / Planning / Complete]
- **Deadline:** [Date]
- **Priority:** [Critical / High / Medium / Low]
- **Description:** [Brief description]

### Project 2: [Name]

- **Status:** [In Progress / Planning / Complete]
- **Deadline:** [Date]
- **Priority:** [Critical / High / Medium / Low]
- **Description:** [Brief description]

## Quarterly Objectives

1. [Objective 1]
2. [Objective 2]
3. [Objective 3]"""


def create_vault_gitignore() -> str:
    """Generate the .gitignore content for the vault directory.

    Returns:
        Content for the vault's .gitignore file.
    """
    return """# AI Employee Vault .gitignore

# Internal system files
.internal/

# Attachments (potentially large binary files)
Inbox/attachments/

# Log files (can be regenerated)
Logs/

# Session files
*.session
*.lock

# OS files
.DS_Store
Thumbs.db

# Temporary files
*.tmp
*.swp
*.bak"""


def create_default_schedules() -> str:
    """Generate the default schedules.json content.

    Includes a weekly LinkedIn growth post schedule.

    Returns:
        JSON content for schedules.json.
    """
    import json

    default_schedules = {
        'schedules': [
            {
                'id': 'linkedin-growth-post',
                'enabled': True,
                'schedule': {
                    'type': 'weekly',
                    'day': 'monday',
                    'hour': 9,
                    'minute': 0,
                },
                'task': {
                    'type': 'linkedin_post',
                    'description': 'Draft LinkedIn post about business growth',
                    'priority': 'medium',
                    'template': (
                        'Share an insight about business growth, '
                        'entrepreneurship, or lessons learned. '
                        'Keep it authentic and valuable.'
                    ),
                },
                'last_run': None,
                'next_run': None,
            },
        ],
    }
    return json.dumps(default_schedules, indent=2)


def setup_vault(vault_path: Path) -> None:
    """Set up a complete vault structure with all template files.

    Creates all folders, internal directories, template files, and
    the vault .gitignore. This function is idempotent — safe to run
    multiple times.

    Args:
        vault_path: Absolute path to the vault root directory.
    """
    logger.info('Setting up vault at: %s', vault_path)

    # Get required imports
    _, vault_manager_cls, _ = _get_imports()

    # Create VaultManager instance (no log_writer needed for setup)
    vault_manager = vault_manager_cls(vault_path=vault_path)

    # Call vault_manager.create_structure() — creates all state folders
    vault_manager.create_structure()

    # Create vault_path / 'Inbox' / 'attachments' (should already exist from create_structure, but ensure)
    attachments_path = vault_path / 'Inbox' / 'attachments'
    attachments_path.mkdir(parents=True, exist_ok=True)

    # Create vault_path / '.internal' directory
    internal_path = vault_path / '.internal'
    internal_path.mkdir(parents=True, exist_ok=True)

    logger.info('Created folder structure')

    # Write template files (each with write_template_file):
    # vault_path / 'Dashboard.md' ← create_dashboard_template()
    dashboard_created = write_template_file(
        vault_path / 'Dashboard.md', create_dashboard_template()
    )

    # vault_path / 'SYSTEM_HEALTH.md' ← create_system_health_template()
    health_created = write_template_file(
        vault_path / 'SYSTEM_HEALTH.md', create_system_health_template()
    )

    # vault_path / 'Config' / 'Company_Handbook.md' ← create_company_handbook_template()
    handbook_created = write_template_file(
        vault_path / 'Config' / 'Company_Handbook.md', create_company_handbook_template()
    )

    # vault_path / 'Config' / 'Business_Goals.md' ← create_business_goals_template()
    goals_created = write_template_file(
        vault_path / 'Config' / 'Business_Goals.md', create_business_goals_template()
    )

    # Write .gitignore with write_template_file:
    # vault_path / '.gitignore' ← create_vault_gitignore()
    gitignore_created = write_template_file(vault_path / '.gitignore', create_vault_gitignore())

    # Write default schedules.json
    # vault_path / 'Config' / 'schedules.json' ← create_default_schedules()
    schedules_created = write_template_file(
        vault_path / 'Config' / 'schedules.json', create_default_schedules()
    )

    logger.info('Vault setup complete!')

    # Log summary of what was created vs skipped
    created_files: list[str] = []
    if dashboard_created:
        created_files.append('Dashboard.md')
    if health_created:
        created_files.append('SYSTEM_HEALTH.md')
    if handbook_created:
        created_files.append('Company_Handbook.md')
    if goals_created:
        created_files.append('Business_Goals.md')
    if gitignore_created:
        created_files.append('.gitignore')
    if schedules_created:
        created_files.append('schedules.json')

    if created_files:
        logger.info('Created files: %s', ', '.join(created_files))
    else:
        logger.info('No new files created (all templates already exist)')


def main() -> None:
    """Entry point for the vault setup script.

    Parses arguments, configures logging, and runs vault setup.
    Exits with code 0 on success, 1 on error.
    """
    parser = argparse.ArgumentParser(description='Set up the AI Employee vault structure')
    parser.add_argument(
        'vault_path',
        nargs='?',
        help='Path to the vault directory (alternative to --vault-path or VAULT_PATH env var)',
    )
    parser.add_argument(
        '--vault-path',
        dest='flag_vault_path',  # Use a different name to avoid conflicts
        help='Path to the vault directory (alternative to positional arg or VAULT_PATH env var)',
    )

    args = parser.parse_args()

    # If positional arg is not provided, use the flag value
    if not args.vault_path:
        args.vault_path = getattr(args, 'flag_vault_path', None)

    # Get required imports
    _, _, setup_logging_func = _get_imports()

    setup_logging_func()  # Console only, no vault_path since vault may not exist yet

    try:
        vault_path = get_vault_path(args)
        setup_vault(vault_path)
    except Exception as e:
        # Get ConfigurationError for handling
        config_error_cls, _, _ = _get_imports()
        if isinstance(e, config_error_cls):
            logger.error('Configuration error: %s', e)
            sys.exit(1)
        else:
            logger.error('Setup failed: %s', e)
            sys.exit(1)


if __name__ == '__main__':
    main()
