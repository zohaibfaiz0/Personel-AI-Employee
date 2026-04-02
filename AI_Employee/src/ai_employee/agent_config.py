"""Agent identity and work-zone configuration.

The AI Employee supports two operating modes:
- cloud: 24/7 agent that drafts actions but never executes
- local: User-facing agent that approves and executes

Mode is set via AGENT_MODE environment variable.
Default: 'local' (backward compatible with single-agent setup).

Usage:
    >>> from ai_employee.agent_config import get_agent_config, is_cloud, is_local
    >>> config = get_agent_config()
    >>> print(f"Running as {config.agent_mode} agent")
    >>> if config.can_execute:
    ...     print("This agent can execute actions")
"""

from __future__ import annotations

import os
import socket
from dataclasses import dataclass, field

# --- Constants ---

CLOUD = 'cloud'
LOCAL = 'local'

# Task types that the cloud agent handles
CLOUD_TASK_TYPES = [
    'email',
    'file',
    'linkedin_post',
    'twitter_post',
    'facebook_post',
    'instagram_post',
    'research',
    'ceo_briefing',
    'accounting_audit',
    'social_summary',
    'twitter_summary',
    'scheduled_task',
    'system_alert',
]

# Task types that only the local agent handles
LOCAL_ONLY_TASK_TYPES = [
    'manual',
    'whatsapp',
]


@dataclass
class AgentConfig:
    """Configuration for an AI Employee agent instance.

    Attributes:
        agent_mode: 'cloud' or 'local'.
        agent_id: Unique identifier for this agent instance.
        can_execute: Whether this agent can execute external actions.
        can_draft: Whether this agent can draft plans and approval requests.
        can_approve: Whether this agent can approve actions.
        owned_task_types: List of task types this agent processes.
        owned_domains: List of domains this agent handles.
    """

    agent_mode: str
    agent_id: str
    can_execute: bool
    can_draft: bool
    can_approve: bool
    owned_task_types: list[str] = field(default_factory=list)
    owned_domains: list[str] = field(default_factory=list)

    def owns_task_type(self, task_type: str) -> bool:
        """Check if this agent owns a task type.

        Local agents own all task types (backward compatibility).
        Cloud agents only own specific task types.

        Args:
            task_type: The task type to check.

        Returns:
            True if this agent should handle this task type.
        """
        if self.agent_mode == LOCAL:
            # Local agent handles all task types
            return True
        return task_type in self.owned_task_types

    def owns_domain(self, domain: str | None) -> bool:
        """Check if this agent owns a domain.

        Args:
            domain: The domain to check, or None.

        Returns:
            True if this agent should handle this domain.
            Returns True if domain is None (unspecified domain).
        """
        if domain is None:
            return True  # Unspecified domain - both agents handle
        return domain in self.owned_domains


def get_agent_config() -> AgentConfig:
    """Get the agent configuration from environment variables.

    Reads AGENT_MODE from environment (default: 'local').
    Reads AGENT_ID from environment (default: auto-generated from hostname + mode).

    Returns:
        AgentConfig instance with appropriate settings for the mode.
    """
    mode = os.environ.get('AGENT_MODE', LOCAL).lower()

    if mode not in (CLOUD, LOCAL):
        mode = LOCAL  # Default to local for backward compatibility

    agent_id = os.environ.get('AGENT_ID', '').strip()
    if not agent_id:
        # Auto-generate agent ID from hostname and mode
        hostname = socket.gethostname().lower().replace('-', '_').replace('.', '_')[:20]
        agent_id = f'{mode}-{hostname}'

    if mode == CLOUD:
        return AgentConfig(
            agent_mode=CLOUD,
            agent_id=agent_id,
            can_execute=False,
            can_draft=True,
            can_approve=False,
            owned_task_types=CLOUD_TASK_TYPES.copy(),
            owned_domains=['business'],
        )
    else:
        # Local mode - can handle everything
        return AgentConfig(
            agent_mode=LOCAL,
            agent_id=agent_id,
            can_execute=True,
            can_draft=True,
            can_approve=True,
            owned_task_types=LOCAL_ONLY_TASK_TYPES + CLOUD_TASK_TYPES.copy(),
            owned_domains=['personal', 'business'],
        )


def is_cloud() -> bool:
    """Check if this agent is running in cloud mode.

    Returns:
        True if AGENT_MODE is 'cloud', False otherwise.
    """
    return os.environ.get('AGENT_MODE', LOCAL).lower() == CLOUD


def is_local() -> bool:
    """Check if this agent is running in local mode.

    Returns:
        True if AGENT_MODE is 'local', False otherwise.
    """
    return os.environ.get('AGENT_MODE', LOCAL).lower() == LOCAL
