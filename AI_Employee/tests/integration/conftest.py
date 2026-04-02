"""Shared fixtures for integration tests.

Provides common fixtures used across integration test files.
"""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def integration_vault(tmp_path: Path) -> VaultManager:
    """Create a fully initialized vault for integration testing.

    Args:
        tmp_path: Pytest temporary path fixture.

    Returns:
        VaultManager instance with complete folder structure.
    """
    vault_path = tmp_path / 'vault'
    vault_path.mkdir()
    vm = VaultManager(vault_path)
    vm.create_structure()
    (vault_path / '.internal').mkdir(exist_ok=True)
    return vm


@pytest.fixture
def integration_log_writer(integration_vault: VaultManager) -> LogWriter:
    """Create a LogWriter for integration testing.

    Args:
        integration_vault: VaultManager fixture.

    Returns:
        LogWriter instance.
    """
    return LogWriter(integration_vault.vault_path)


@pytest.fixture
def mock_claude(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
) -> MagicMock:
    """Create a mocked ClaudeInterface returning valid ReasoningResult.

    Args:
        integration_vault: VaultManager fixture.
        integration_log_writer: LogWriter fixture.

    Returns:
        MagicMock with ClaudeInterface spec and realistic return values.
    """
    mock = MagicMock(spec=ClaudeInterface)
    mock.reason_about_task.return_value = ReasoningResult(
        analysis='Email from client requesting invoice for January.',
        priority_assessment='High priority — client deadline approaching.',
        recommended_actions='1. Draft reply with invoice attached.\n2. Send to client.',
        approval_requests=[
            {
                'action_type': 'send_email',
                'description': 'Send reply with January invoice',
                'risk_level': 'medium',
                'reasoning': 'Client explicitly requested invoice.',
            },
        ],
        raw_response='### Analysis\nEmail from client...',
        duration_ms=2500,
        used_fallback=False,
    )
    mock.is_available.return_value = True
    return mock


@pytest.fixture
def integration_components(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
    mock_claude: MagicMock,
) -> dict[str, Any]:
    """Create all components for integration testing.

    Args:
        integration_vault: VaultManager fixture.
        integration_log_writer: LogWriter fixture.
        mock_claude: Mocked ClaudeInterface fixture.

    Returns:
        Dict of component instances.
    """
    approval_handler = ApprovalHandler(
        integration_vault,
        integration_log_writer,
    )
    action_executor = ActionExecutor(
        integration_vault,
        integration_log_writer,
    )
    orchestrator = Orchestrator(
        vault_manager=integration_vault,
        log_writer=integration_log_writer,
        claude_interface=mock_claude,
        approval_handler=approval_handler,
        action_executor=action_executor,
        scan_interval=1,
        max_items_per_cycle=10,
    )
    dashboard = DashboardGenerator(
        integration_vault,
        integration_log_writer,
    )
    return {
        'vault_manager': integration_vault,
        'log_writer': integration_log_writer,
        'claude_interface': mock_claude,
        'approval_handler': approval_handler,
        'action_executor': action_executor,
        'orchestrator': orchestrator,
        'dashboard': dashboard,
    }
