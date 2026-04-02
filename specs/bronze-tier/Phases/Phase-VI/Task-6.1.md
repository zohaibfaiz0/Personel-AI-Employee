# Current Task: 6.1 — System Entry Point

## Objective
Create the main entry point that initializes all components, registers signal handlers, starts component threads, and manages the system lifecycle. The entry point follows the startup sequence: load env → setup logging → validate vault → initialize components → register signals → start threads → monitor. On SIGINT/SIGTERM, it calls ShutdownHandler and stops all components gracefully.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/__main__.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_main.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import os
import signal
import sys
import threading
from pathlib import Path
from typing import Any

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.exceptions import ConfigurationError
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.orchestrator.shutdown import ShutdownHandler
from ai_employee.orchestrator.watchdog import Watchdog
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.utils.logging_config import LogWriter, setup_logging
from ai_employee.utils.security import is_dry_run, validate_vault_path
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
main()
├── _load_configuration()     — Load env vars, resolve paths
├── _setup_components()       — Initialize all component instances
├── _register_signal_handlers() — SIGINT/SIGTERM → graceful shutdown
├── _start_threads()          — Launch watcher/orchestrator threads
├── _run_watchdog()           — Main thread runs watchdog loop
└── _shutdown()               — Stop all components, call ShutdownHandler

Startup Sequence:
    1. Load environment (dotenv)
    2. Setup logging
    3. Validate vault path
    4. Create VaultManager, validate/create structure
    5. Initialize LogWriter
    6. Check Claude Code availability (warn, don't fail)
    7. Initialize all components
    8. Register signal handlers
    9. Start component threads (daemon=True)
    10. Enter watchdog loop (main thread)
    11. On signal → shutdown

Thread Model:
    Main Thread: Watchdog monitoring loop
    Thread 1: Orchestrator.run() (daemon)
    Thread 2: GmailWatcher.run() (daemon, if credentials available)
    Thread 3: FilesystemWatcher.run() (daemon, if drop folder configured)
    Thread 4: Dashboard refresh timer (daemon)
```

---

## main() Function

```python
def main() -> int:
    """Start the Personal AI Employee system.

    Initializes all components, starts processing threads,
    and enters the watchdog monitoring loop. Returns exit
    code 0 on clean shutdown, 1 on error.

    Returns:
        Exit code: 0 for success, 1 for error.
    """
```

**Behavior:**
```python
logger = logging.getLogger('ai_employee')

try:
    # 1. Load configuration
    config = _load_configuration()

    # 2. Setup logging
    setup_logging(level=config.get('log_level', 'INFO'))
    logger.info('Starting Personal AI Employee v0.1.0')
    logger.info('Vault: %s', config['vault_path'])
    logger.info('DRY_RUN: %s', 'true' if is_dry_run() else 'false')

    # 3. Validate and create vault
    vault_path = Path(config['vault_path'])
    vault_manager = VaultManager(vault_path)
    vault_manager.create_structure()
    logger.info('Vault structure validated')

    # 4. Initialize LogWriter
    log_writer = LogWriter(vault_path)

    # 5. Check Claude availability
    claude_interface = ClaudeInterface(vault_manager, log_writer)
    if claude_interface.is_available():
        logger.info('Claude Code: available')
    else:
        logger.warning('Claude Code: not available (reasoning disabled)')

    # 6. Initialize components
    components = _setup_components(
        vault_manager, log_writer, claude_interface, config,
    )
    logger.info('All components initialized')

    # 7. Register signal handlers
    _register_signal_handlers(components)

    # 8. Start threads
    threads = _start_threads(components, config)
    logger.info(
        'All components started. Press Ctrl+C to stop.',
    )

    # 9. Run watchdog on main thread
    _run_watchdog(components)

    return 0

except ConfigurationError as e:
    logger.error('Configuration error: %s', e)
    return 1
except KeyboardInterrupt:
    logger.info('Keyboard interrupt received')
    _shutdown(components, 'KeyboardInterrupt')
    return 0
except Exception as e:
    logger.error('Fatal error: %s', e)
    try:
        _shutdown(components, f'Fatal error: {e}')
    except Exception:
        logger.error('Shutdown failed after fatal error')
    return 1
```

---

## _load_configuration()

```python
def _load_configuration() -> dict[str, Any]:
    """Load configuration from environment variables.

    Loads .env file if present, then reads required and
    optional configuration values.

    Returns:
        Configuration dict with keys:
        - vault_path: str (required)
        - log_level: str (default 'INFO')
        - scan_interval: int (default 10)
        - dashboard_interval: int (default 300)
        - check_interval: int (default 60)
        - gmail_enabled: bool (default False)
        - drop_folder: str | None (default None)

    Raises:
        ConfigurationError: If VAULT_PATH is not set.
    """
```

**Behavior:**
```python
# Try to load dotenv
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

vault_path = os.environ.get('VAULT_PATH')
if not vault_path:
    raise ConfigurationError(
        'VAULT_PATH environment variable is not set. '
        'Set it to your Obsidian vault path.'
    )

return {
    'vault_path': vault_path,
    'log_level': os.environ.get('LOG_LEVEL', 'INFO'),
    'scan_interval': int(os.environ.get('SCAN_INTERVAL', '10')),
    'dashboard_interval': int(os.environ.get('DASHBOARD_INTERVAL', '300')),
    'check_interval': int(os.environ.get('CHECK_INTERVAL', '60')),
    'gmail_enabled': os.environ.get('GMAIL_ENABLED', 'false').lower() == 'true',
    'drop_folder': os.environ.get('DROP_FOLDER'),
}
```

---

## _setup_components()

```python
def _setup_components(
    vault_manager: VaultManager,
    log_writer: LogWriter,
    claude_interface: ClaudeInterface,
    config: dict[str, Any],
) -> dict[str, Any]:
    """Initialize all system components.

    Args:
        vault_manager: VaultManager instance.
        log_writer: LogWriter instance.
        claude_interface: ClaudeInterface instance.
        config: Configuration dict from _load_configuration().

    Returns:
        Dict of component name → component instance.
    """
```

**Behavior:**
```python
approval_handler = ApprovalHandler(vault_manager, log_writer)
action_executor = ActionExecutor(vault_manager, log_writer)

orchestrator = Orchestrator(
    vault_manager=vault_manager,
    log_writer=log_writer,
    claude_interface=claude_interface,
    approval_handler=approval_handler,
    action_executor=action_executor,
    scan_interval=config.get('scan_interval', 10),
)

dashboard = DashboardGenerator(vault_manager, log_writer)
shutdown_handler = ShutdownHandler(vault_manager, log_writer)

watchdog = Watchdog(
    vault_manager=vault_manager,
    log_writer=log_writer,
    check_interval=config.get('check_interval', 60),
)

return {
    'vault_manager': vault_manager,
    'log_writer': log_writer,
    'claude_interface': claude_interface,
    'approval_handler': approval_handler,
    'action_executor': action_executor,
    'orchestrator': orchestrator,
    'dashboard': dashboard,
    'shutdown_handler': shutdown_handler,
    'watchdog': watchdog,
}
```

---

## _register_signal_handlers()

```python
def _register_signal_handlers(components: dict[str, Any]) -> None:
    """Register SIGINT and SIGTERM signal handlers.

    On signal receipt, stops orchestrator and watchdog,
    then calls ShutdownHandler.

    Args:
        components: Dict of component instances.
    """
```

**Behavior:**
```python
logger = logging.getLogger('ai_employee')

def signal_handler(signum: int, frame: Any) -> None:
    """Handle shutdown signals."""
    sig_name = signal.Signals(signum).name
    logger.info('Signal received: %s', sig_name)
    _shutdown(components, f'{sig_name} received')

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)
```

---

## _start_threads()

```python
def _start_threads(
    components: dict[str, Any],
    config: dict[str, Any],
) -> list[threading.Thread]:
    """Start component threads.

    Launches orchestrator and optional watchers as daemon threads.

    Args:
        components: Dict of component instances.
        config: Configuration dict.

    Returns:
        List of started threads.
    """
```

**Behavior:**
```python
logger = logging.getLogger('ai_employee')
threads: list[threading.Thread] = []

# Orchestrator thread
orch_thread = threading.Thread(
    target=components['orchestrator'].run,
    name='orchestrator',
    daemon=True,
)
orch_thread.start()
threads.append(orch_thread)
logger.info(
    'Orchestrator started (scan: %ds)',
    config.get('scan_interval', 10),
)

# Dashboard refresh thread
def dashboard_loop() -> None:
    """Periodically refresh dashboard."""
    import time
    interval = config.get('dashboard_interval', 300)
    while True:
        try:
            components['dashboard'].generate()
        except Exception as e:
            logging.getLogger('dashboard').error(
                'Dashboard refresh failed: %s', e,
            )
        time.sleep(interval)

dash_thread = threading.Thread(
    target=dashboard_loop,
    name='dashboard',
    daemon=True,
)
dash_thread.start()
threads.append(dash_thread)
logger.info(
    'Dashboard refresh started (interval: %ds)',
    config.get('dashboard_interval', 300),
)

return threads
```

---

## _run_watchdog()

```python
def _run_watchdog(components: dict[str, Any]) -> None:
    """Run the watchdog on the main thread.

    Registers the orchestrator thread with the watchdog
    and starts monitoring.

    Args:
        components: Dict of component instances.
    """
```

**Behavior:**
```python
watchdog = components['watchdog']
# The watchdog.run() blocks until stop() is called
watchdog.run()
```

---

## _shutdown()

```python
def _shutdown(
    components: dict[str, Any],
    reason: str = 'Unknown',
) -> None:
    """Execute graceful shutdown of all components.

    Stops orchestrator, watchdog, and calls ShutdownHandler
    to preserve state.

    Args:
        components: Dict of component instances.
        reason: Shutdown reason string.
    """
```

**Behavior:**
```python
logger = logging.getLogger('ai_employee')
logger.info('Shutting down: %s', reason)

# Stop orchestrator
try:
    components['orchestrator'].stop()
except Exception as e:
    logger.error('Error stopping orchestrator: %s', e)

# Stop watchdog
try:
    components['watchdog'].stop()
except Exception as e:
    logger.error('Error stopping watchdog: %s', e)

# Preserve state
try:
    components['shutdown_handler'].handle_shutdown(reason=reason)
except Exception as e:
    logger.error('Error during shutdown state preservation: %s', e)

logger.info('Shutdown complete')
```

---

## Module Entry Point

```python
if __name__ == '__main__':
    sys.exit(main())
```

---

## Module Structure

```python
"""System entry point for the Personal AI Employee.

Initializes all components, registers signal handlers, starts
processing threads, and manages the system lifecycle.

Startup Sequence:
    1. Load environment variables (dotenv)
    2. Setup dual-output logging
    3. Validate vault path and structure
    4. Initialize all components
    5. Register SIGINT/SIGTERM handlers
    6. Start orchestrator + dashboard threads
    7. Run watchdog on main thread
    8. On signal → graceful shutdown

Usage:
    # Start the system
    python -m ai_employee

    # Or via UV
    uv run python -m ai_employee

Environment Variables:
    VAULT_PATH (required): Path to Obsidian vault
    LOG_LEVEL (optional): Logging level, default INFO
    DRY_RUN (optional): Default true (safe mode)
    SCAN_INTERVAL (optional): Orchestrator cycle seconds, default 10
    DASHBOARD_INTERVAL (optional): Dashboard refresh seconds, default 300
    CHECK_INTERVAL (optional): Watchdog check seconds, default 60
    GMAIL_ENABLED (optional): Enable Gmail watcher, default false
    DROP_FOLDER (optional): Path for file drop watching
"""
```

---

## Tests to Implement

### tests/unit/test_main.py

```python
"""Tests for system entry point module."""

import os
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import ConfigurationError
```

### Test Classes

```python
class TestLoadConfiguration:
    """Tests for _load_configuration function."""

    def test_loads_vault_path_from_env(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that VAULT_PATH is loaded from environment."""

    def test_missing_vault_path_raises(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing VAULT_PATH raises ConfigurationError."""

    def test_default_log_level_info(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that default log level is INFO."""

    def test_custom_log_level(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that LOG_LEVEL env var is respected."""

    def test_default_scan_interval(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that default scan_interval is 10."""

    def test_custom_scan_interval(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that SCAN_INTERVAL env var is respected."""

    def test_gmail_disabled_by_default(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that Gmail is disabled by default."""

    def test_gmail_enabled_when_set(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that GMAIL_ENABLED=true enables Gmail."""

    def test_drop_folder_none_by_default(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that drop_folder is None by default."""

    def test_drop_folder_from_env(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that DROP_FOLDER env var is loaded."""


class TestSetupComponents:
    """Tests for _setup_components function."""

    def test_returns_dict_with_all_components(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that all expected components are returned."""

    def test_orchestrator_created(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that Orchestrator is created."""

    def test_dashboard_created(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that DashboardGenerator is created."""

    def test_shutdown_handler_created(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that ShutdownHandler is created."""

    def test_watchdog_created(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that Watchdog is created."""


class TestShutdown:
    """Tests for _shutdown function."""

    def test_stops_orchestrator(self) -> None:
        """Test that orchestrator.stop() is called."""

    def test_stops_watchdog(self) -> None:
        """Test that watchdog.stop() is called."""

    def test_calls_shutdown_handler(self) -> None:
        """Test that shutdown_handler.handle_shutdown() is called."""

    def test_includes_reason(self) -> None:
        """Test that reason is passed to shutdown handler."""

    def test_continues_on_orchestrator_error(self) -> None:
        """Test that shutdown continues if orchestrator.stop() fails."""

    def test_continues_on_watchdog_error(self) -> None:
        """Test that shutdown continues if watchdog.stop() fails."""


class TestMain:
    """Tests for main function — high-level integration."""

    def test_missing_vault_returns_1(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing VAULT_PATH returns exit code 1."""

    def test_valid_config_initializes(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
    ) -> None:
        """Test that valid config starts initialization."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/__main__.py` has module-level docstring
- [ ] `main()` follows startup sequence: env → logging → vault → components → signals → threads → watchdog
- [ ] `main()` returns 0 on clean shutdown, 1 on error
- [ ] `_load_configuration()` loads VAULT_PATH (required) and optional env vars
- [ ] `_load_configuration()` raises ConfigurationError if VAULT_PATH missing
- [ ] `_setup_components()` creates all component instances
- [ ] `_register_signal_handlers()` registers SIGINT and SIGTERM
- [ ] `_start_threads()` starts orchestrator and dashboard as daemon threads
- [ ] `_run_watchdog()` runs watchdog on main thread
- [ ] `_shutdown()` stops orchestrator, watchdog, calls ShutdownHandler
- [ ] `_shutdown()` continues all steps even if one fails
- [ ] `if __name__ == '__main__': sys.exit(main())`
- [ ] All functions have type hints and Google-style docstrings
- [ ] No print() statements (uses logging)
- [ ] No bare except: (uses specific exceptions)
- [ ] Single quotes throughout
- [ ] Tests: 4 classes with 20+ test methods
- [ ] All tests pass: `python -m pytest tests/unit/test_main.py -v`
- [ ] Linting passes


