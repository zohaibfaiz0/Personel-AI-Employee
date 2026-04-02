# AI Employee Codebase Audit Report

Generated: 2026-03-03

---

## SECTION 1: PROJECT STRUCTURE

### Python Files in src/ (first 80)

```
src\ai_employee\exceptions.py
src\ai_employee\__init__.py
src\ai_employee\__main__.py
src\ai_employee\actions\action_executor.py
src\ai_employee\actions\approval_handler.py
src\ai_employee\actions\__init__.py
src\ai_employee\mcp\client.py
src\ai_employee\mcp\protocol.py
src\ai_employee\mcp\__init__.py
src\ai_employee\mcp\servers\browser_server.py
src\ai_employee\mcp\servers\email_server.py
src\ai_employee\mcp\servers\linkedin_server.py
src\ai_employee\mcp\servers\__init__.py
src\ai_employee\models\approval.py
src\ai_employee\models\log_entry.py
src\ai_employee\models\research_plan.py
src\ai_employee\models\task.py
src\ai_employee\models\__init__.py
src\ai_employee\orchestrator\dashboard.py
src\ai_employee\orchestrator\orchestrator.py
src\ai_employee\orchestrator\research_handler.py
src\ai_employee\orchestrator\scheduler.py
src\ai_employee\orchestrator\shutdown.py
src\ai_employee\orchestrator\watchdog.py
src\ai_employee\orchestrator\__init__.py
src\ai_employee\reasoning\claude_interface.py
src\ai_employee\reasoning\prompt_templates.py
src\ai_employee\reasoning\__init__.py
src\ai_employee\reasoning\skills\researcher.py
src\ai_employee\reasoning\skills\__init__.py
src\ai_employee\utils\browser_safety.py
src\ai_employee\utils\logging_config.py
src\ai_employee\utils\markdown.py
src\ai_employee\utils\retry.py
src\ai_employee\utils\security.py
src\ai_employee\utils\vault.py
src\ai_employee\utils\__init__.py
src\ai_employee\watchers\base_watcher.py
src\ai_employee\watchers\filesystem_watcher.py
src\ai_employee\watchers\gmail_watcher.py
src\ai_employee\watchers\linkedin_watcher.py
src\ai_employee\watchers\__init__.py
```

### pyproject.toml

```toml
[project]
name = "ai-employee"
version = "0.1.0"
description = "Personal AI Employee - Local-first autonomous agent for personal and business automation"
readme = "README.md"
requires-python = ">=3.13"
license = { text = "MIT" }
authors = [
    { name = "Your Name", email = "your.email@example.com" }
]
keywords = ["ai", "automation", "agent", "obsidian", "local-first"]

dependencies = [
    "google-api-python-client>=2.0,<3.0",
    "google-auth>=2.0,<3.0",
    "google-auth-oauthlib>=1.0,<2.0",
    "watchdog>=4.0,<5.0",
    "pyyaml>=6.0,<7.0",
    "python-dotenv>=1.0,<2.0",
    "requests>=2.0,<3.0",
    "beautifulsoup4>=4.0,<5.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0,<9.0",
    "pytest-cov>=5.0,<6.0",
    "pytest-mock>=3.0,<4.0",
    "ruff>=0.8.0",
    "pyright>=1.1",
]

[project.scripts]
ai-employee = "ai_employee.__main__:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/ai_employee"]

# =============================================================================
# Ruff Configuration
# =============================================================================
[tool.ruff]
line-length = 100
target-version = "py313"
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "F",      # pyflakes
    "W",      # pycodestyle warnings
    "I",      # isort
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "A",      # flake8-builtins
    "SIM",    # flake8-simplify
    "TCH",    # flake8-type-checking
    "RUF",    # ruff-specific rules
]
ignore = [
    "E501",   # line too long (handled by formatter)
    "E402",   # module level import not at top of file (needed for script imports in tests)
]

[tool.ruff.lint.isort]
known-first-party = ["ai_employee"]

[tool.ruff.format]
quote-style = "single"
indent-style = "space"
skip-magic-trailing-comma = false
line-ending = "auto"

# =============================================================================
# Pyright Configuration
# =============================================================================
[tool.pyright]
pythonVersion = "3.13"
pythonPlatform = "All"
typeCheckingMode = "strict"
include = ["src", "tests"]
exclude = ["**/__pycache__", "build", "dist", ".venv"]
reportMissingTypeStubs = false
reportUnknownMemberType = false
extraPaths = ["scripts"]
# Allow private access in tests (common pattern for testing internal methods)
reportPrivateUsage = "warning"
# Relax unknown type warnings (common in mock-heavy tests)
reportUnknownVariableType = "warning"
reportUnknownArgumentType = "warning"
reportUnknownParameterType = "warning"
reportMissingTypeArgument = "warning"
reportOptionalSubscript = "warning"
reportAttributeAccessIssue = "warning"
reportUnusedFunction = "warning"
# Relax strict type checking for test patterns
reportMissingParameterType = "warning"
reportAbstractUsage = "warning"
reportGeneralTypeIssues = "warning"
reportOperatorIssue = "warning"
reportCallIssue = "warning"
reportArgumentType = "warning"

# =============================================================================
# Pytest Configuration
# =============================================================================
[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
markers = [
    "unit: Fast tests, no I/O, no network",
    "integration: Filesystem-based tests",
    "slow: Tests taking >5 seconds",
    "requires_api: Needs live API credentials",
]
addopts = [
    "--strict-markers",
    "-v",
    "--tb=short",
]
filterwarnings = [
    "error",
    "ignore::DeprecationWarning",
]

# =============================================================================
# Coverage Configuration
# =============================================================================
[tool.coverage.run]
source = ["src/ai_employee"]
branch = true
omit = [
    "*/tests/*",
    "*/__main__.py",
]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if __name__ == .__main__.:",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
    "pass",
    "\\.\\.\\.",
]
show_missing = true
fail_under = 70

# =============================================================================
# AI Employee Configuration (used by the application)
# =============================================================================
[tool.ai-employee]
# Watcher intervals (seconds)
gmail_check_interval = 120
filesystem_check_interval = 5

# Orchestrator settings
orchestrator_scan_interval = 10
dashboard_refresh_interval = 300
max_items_per_cycle = 20

# Approval settings
approval_expiry_hours = 24

# Watchdog settings
watchdog_check_interval = 60
watchdog_max_restarts = 3
watchdog_restart_window = 600

# Rate limiting
max_actions_per_hour = 10

# Claude settings
claude_timeout = 300

# Drop folder
drop_folder = "~/AI_Employee_Drop"
```

---

## SECTION 2: MCP SERVER TEMPLATE

### Email MCP Server (Simplest Example)

**File:** `src/ai_employee/mcp/servers/email_server.py`

```python
"""Email MCP Server for sending emails via SMTP or Gmail API.

This server implements the Model Context Protocol (MCP) for email
sending capabilities. It can be launched as a subprocess and
communicates via JSON-RPC 2.0 over stdio.

Tools:
    send_email: Send an email to one or more recipients

Environment Variables:
    GMAIL_ENABLED: Set to 'true' to use Gmail API (requires OAuth)
    DRY_RUN: Set to 'true' to simulate sends without actually sending
    SMTP_HOST: SMTP server hostname (default: localhost)
    SMTP_PORT: SMTP server port (default: 25)
    SMTP_USER: SMTP authentication username
    SMTP_PASSWORD: SMTP authentication password

Usage:
    $ python -m ai_employee.mcp.servers.email_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
import sys
from email.mime.text import MIMEText
from typing import Any

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('email_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'send_email',
        'description': 'Send an email to one or more recipients',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'to': {
                    'type': 'string',
                    'description': 'Recipient email address(es), comma-separated',
                },
                'subject': {
                    'type': 'string',
                    'description': 'Email subject line',
                },
                'body': {
                    'type': 'string',
                    'description': 'Email body content (plain text)',
                },
                'cc': {
                    'type': 'string',
                    'description': 'CC recipients, comma-separated (optional)',
                },
            },
            'required': ['to', 'subject', 'body'],
        },
    },
]


class EmailMCPServer:
    """MCP server for email sending capabilities.

    Implements the Model Context Protocol over stdio, providing
    a 'send_email' tool that can use SMTP or Gmail API.

    Attributes:
        gmail_enabled: Whether Gmail API is enabled.
        dry_run: Whether to simulate sends without actually sending.
        smtp_host: SMTP server hostname.
        smtp_port: SMTP server port.
        smtp_user: SMTP authentication username.
        smtp_password: SMTP authentication password.
    """

    def __init__(self) -> None:
        """Initialize the Email MCP Server from environment variables."""
        self.gmail_enabled = os.environ.get('GMAIL_ENABLED', 'false').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.smtp_host = os.environ.get('SMTP_HOST', 'localhost')
        self.smtp_port = int(os.environ.get('SMTP_PORT', '25'))
        self.smtp_user = os.environ.get('SMTP_USER', '')
        self.smtp_password = os.environ.get('SMTP_PASSWORD', '')

        logger.info(
            'Email MCP Server initialized (gmail=%s, dry_run=%s)',
            self.gmail_enabled,
            self.dry_run,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting Email MCP Server')

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                response = self._handle_request(request)
            except json.JSONDecodeError as e:
                response = self._error_response(None, -32700, f'Parse error: {e}')
            except Exception as e:
                logger.exception('Unexpected error handling request')
                response = self._error_response(None, -32603, f'Internal error: {e}')

            # Write response
            print(json.dumps(response), flush=True)

        logger.info('Email MCP Server stopped')

    def _handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Handle a JSON-RPC request.

        Args:
            request: The parsed JSON-RPC request object.

        Returns:
            A JSON-RPC response object.
        """
        method = request.get('method', '')
        params = request.get('params', {})
        request_id = request.get('id')

        logger.debug('Handling request: method=%s', method)

        if request.get('jsonrpc') != JSONRPC_VERSION:
            return self._error_response(request_id, -32600, 'Invalid Request: missing or wrong jsonrpc version')

        if method == 'initialize':
            return self._initialize(request_id, params)
        elif method == 'tools/list':
            return self._list_tools(request_id)
        elif method == 'tools/call':
            return self._call_tool(request_id, params)
        elif method == 'shutdown':
            return self._shutdown(request_id)
        else:
            return self._error_response(request_id, -32601, f'Method not found: {method}')

    def _initialize(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle initialize request.

        Args:
            request_id: The request ID.
            params: Initialize parameters (protocolVersion, capabilities, clientInfo).

        Returns:
            Server capabilities and info.
        """
        logger.info('Client initialized: %s', params.get('clientInfo', {}))
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {
                'protocolVersion': '2024-11-05',
                'capabilities': {
                    'tools': {},
                },
                'serverInfo': {
                    'name': 'email-mcp-server',
                    'version': '0.1.0',
                },
            },
            'id': request_id,
        }

    def _list_tools(self, request_id: Any) -> dict[str, Any]:
        """Handle tools/list request.

        Args:
            request_id: The request ID.

        Returns:
            List of available tools.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {'tools': TOOLS},
            'id': request_id,
        }

    def _call_tool(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle tools/call request.

        Args:
            request_id: The request ID.
            params: Tool call parameters (name, arguments).

        Returns:
            Tool execution result.
        """
        tool_name = params.get('name', '')
        arguments = params.get('arguments', {})

        if tool_name != 'send_email':
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

        # Validate required arguments
        to = arguments.get('to')
        subject = arguments.get('subject')
        body = arguments.get('body')

        if not to:
            return self._error_response(request_id, -32602, "Missing required argument: 'to'")
        if not subject:
            return self._error_response(request_id, -32602, "Missing required argument: 'subject'")
        if not body:
            return self._error_response(request_id, -32602, "Missing required argument: 'body'")

        # Send the email
        try:
            result = self._send_email(
                to=to,
                subject=subject,
                body=body,
                cc=arguments.get('cc'),
            )
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {'type': 'text', 'text': json.dumps(result)},
                    ],
                },
                'id': request_id,
            }
        except Exception as e:
            logger.exception('Failed to send email')
            return self._error_response(request_id, -32603, f'Failed to send email: {e}')

    def _shutdown(self, request_id: Any) -> dict[str, Any]:
        """Handle shutdown request.

        Args:
            request_id: The request ID.

        Returns:
            Empty result (acknowledgment).
        """
        logger.info('Shutdown requested')
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': None,
            'id': request_id,
        }

    def _send_email(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send an email via SMTP or Gmail API.

        Args:
            to: Recipient email address(es), comma-separated.
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status and details.
        """
        if self.dry_run:
            logger.info('[DRY RUN] Would send email to: %s', to)
            return {
                'status': 'dry_run',
                'to': to,
                'subject': subject,
                'message': 'Email simulated (DRY_RUN=true)',
            }

        if self.gmail_enabled:
            return self._send_via_gmail(to, subject, body, cc)
        else:
            return self._send_via_smtp(to, subject, body, cc)

    def _send_via_smtp(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send email via SMTP.

        Args:
            to: Recipient email address(es).
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status.
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['To'] = to
        if cc:
            msg['Cc'] = cc

        # Connect and send
        with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            if self.smtp_user and self.smtp_password:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)

            recipients = [addr.strip() for addr in to.split(',')]
            if cc:
                recipients.extend(addr.strip() for addr in cc.split(','))

            server.sendmail(
                self.smtp_user or 'noreply@localhost',
                recipients,
                msg.as_string(),
            )

        logger.info('Email sent via SMTP to: %s', to)
        return {
            'status': 'sent',
            'to': to,
            'subject': subject,
            'method': 'smtp',
        }

    def _send_via_gmail(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send email via Gmail API.

        Args:
            to: Recipient email address(es).
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status.

        Raises:
            RuntimeError: If Gmail API is not available.
        """
        # This is a placeholder for Gmail API integration
        # Full implementation would use google-api-python-client
        raise RuntimeError(
            'Gmail API integration not implemented. '
            'Set GMAIL_ENABLED=false and configure SMTP, or implement Gmail API support.'
        )

    def _error_response(
        self,
        request_id: Any,
        code: int,
        message: str,
    ) -> dict[str, Any]:
        """Create a JSON-RPC error response.

        Args:
            request_id: The request ID (may be None for parse errors).
            code: JSON-RPC error code.
            message: Error message.

        Returns:
            A JSON-RPC error response object.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'error': {'code': code, 'message': message},
            'id': request_id,
        }


def main() -> None:
    """Entry point for the Email MCP Server."""
    server = EmailMCPServer()
    server.run()


if __name__ == '__main__':
    main()
```

### How Tools are Registered

Tools are registered via the `TOOLS` constant at module level:

```python
TOOLS = [
    {
        'name': 'send_email',
        'description': 'Send an email to one or more recipients',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'to': {'type': 'string', 'description': 'Recipient email address(es), comma-separated'},
                'subject': {'type': 'string', 'description': 'Email subject line'},
                'body': {'type': 'string', 'description': 'Email body content (plain text)'},
                'cc': {'type': 'string', 'description': 'CC recipients, comma-separated (optional)'},
            },
            'required': ['to', 'subject', 'body'],
        },
    },
]
```

The `_list_tools()` method returns this list to the client.

### How Client Discovers and Calls Tools

**From `client.py`:**

```python
class MCPClient:
    def __init__(self, command: list[str], timeout: float = DEFAULT_TIMEOUT, env: dict[str, str] | None = None) -> None:
        """Initialize and start the MCP server subprocess."""
        self.command = command
        self.timeout = timeout
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._env = env
        self._start_server()

    def initialize(self) -> dict[str, Any]:
        """Initialize the MCP connection."""
        request = create_request(
            METHOD_INITIALIZE,
            params={
                'protocolVersion': '2024-11-05',
                'capabilities': {},
                'clientInfo': {'name': 'ai-employee', 'version': '0.1.0'},
            },
        )
        response = self._send_request(request)
        if not response.is_success:
            raise ActionError(f'Initialization failed: {response.error}')
        return response.result or {}

    def list_tools(self) -> list[dict[str, Any]]:
        """List available tools from the MCP server."""
        request = create_request(METHOD_LIST_TOOLS)
        response = self._send_request(request)
        if not response.is_success:
            raise ActionError(f'Failed to list tools: {response.error}')
        result = response.result or {}
        return result.get('tools', [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None, timeout: float | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server."""
        params = {
            'name': name,
            'arguments': arguments or {},
        }
        request = create_request(METHOD_CALL_TOOL, params=params)
        response = self._send_request(request)
        if not response.is_success:
            error_msg = response.error.message if response.error else 'Unknown error'
            error_code = response.error.code if response.error else 0
            raise ActionError(f'Tool "{name}" failed (code {error_code}): {error_msg}')
        result = response.result or {}
        content = result.get('content', [])
        if content and len(content) == 1 and content[0].get('type') == 'text':
            return {'text': content[0].get('text', '')}
        return result
```

**From `protocol.py`:**

```python
JSONRPC_VERSION = '2.0'

@dataclass
class JSONRPCRequest:
    method: str
    params: dict[str, Any] | list[Any] | None = None
    id: str | int | None = None
    jsonrpc: str = field(default=JSONRPC_VERSION, init=False)

    def to_json(self) -> str:
        data: dict[str, Any] = {'jsonrpc': self.jsonrpc, 'method': self.method}
        if self.params is not None:
            data['params'] = self.params
        if self.id is not None:
            data['id'] = self.id
        return json.dumps(data)

def create_request(method: str, params: dict[str, Any] | list[Any] | None = None, request_id: str | int | None = None) -> JSONRPCRequest:
    if request_id is None:
        request_id = generate_request_id()
    return JSONRPCRequest(method=method, params=params, id=request_id)

@dataclass
class JSONRPCResponse:
    result: Any = None
    error: JSONRPCError | None = None
    id: str | int | None = None
    jsonrpc: str = field(default=JSONRPC_VERSION, init=False)

    @property
    def is_success(self) -> bool:
        return self.error is None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JSONRPCResponse:
        error = None
        if 'error' in data and data['error'] is not None:
            error = JSONRPCError.from_dict(data['error'])
        return cls(result=data.get('result'), error=error, id=data.get('id'))

def parse_response(json_str: str) -> JSONRPCResponse:
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f'Invalid JSON: {e}') from e
    if not isinstance(data, dict):
        raise ValueError('Response must be a JSON object')
    if data.get('jsonrpc') != JSONRPC_VERSION:
        raise ValueError(f"Invalid or missing 'jsonrpc' version, expected '{JSONRPC_VERSION}'")
    return JSONRPCResponse.from_dict(data)
```

---

## SECTION 3: CORE INTERFACES

### orchestrator.py

```python
class Orchestrator:
    """Central coordinator for the AI Employee pipeline."""
    
    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        claude_interface: ClaudeInterface,
        approval_handler: ApprovalHandler,
        action_executor: ActionExecutor,
        scan_interval: int = 10,
        max_items_per_cycle: int = 5,
        research_handler: ResearchHandler | None = None,
    ) -> None:
        """Initialize the Orchestrator."""
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._claude_interface = claude_interface
        self._approval_handler = approval_handler
        self._action_executor = action_executor
        self._scan_interval = scan_interval
        self._max_items_per_cycle = max_items_per_cycle
        self._research_handler = research_handler
        self._running = False
        self._first_cycle = True
        self._lock_file: Path | None = None
        self._logger = logging.getLogger('orchestrator')
        self._scheduler = Scheduler(vault_manager.vault_path)
        self._scheduler.load_schedules()

    def run(self) -> None:
        """Run the orchestrator main loop."""
        self._acquire_lock()
        self._running = True
        self._logger.info('Orchestrator started (interval=%ds)', self._scan_interval)
        try:
            while self._running:
                self.run_single_cycle()
                self._sleep_interruptible(self._scan_interval)
        finally:
            self._running = False
            self._release_lock()
            self._logger.info('Orchestrator stopped')

    def run_single_cycle(self) -> dict[str, int]:
        """Execute one complete processing cycle."""
        self._logger.debug('Starting processing cycle')
        results: dict[str, int] = {}
        if self._first_cycle:
            try:
                results['recovered'] = self._recover_in_progress()
            except Exception as e:
                self._logger.error('Recovery step failed: %s', e)
                self._log_writer.log_action(component='orchestrator', action='recover_in_progress', result='failure', error=str(e))
                results['recovered'] = 0
            self._first_cycle = False
        steps: list[tuple[str, Any]] = [
            ('scheduled', self._process_scheduled_tasks),
            ('research_inbox', self._process_research_inbox),
            ('inbox', self._process_inbox),
            ('research_plans', self._process_research_plans),
            ('needs_action', self._process_needs_action),
            ('approved', self._process_approved),
            ('expired', self._check_expired_approvals),
        ]
        for step_name, step_func in steps:
            try:
                results[step_name] = step_func()
            except Exception as e:
                self._logger.error('Step %s failed: %s', step_name, e)
                self._log_writer.log_action(component='orchestrator', action=f'step_{step_name}', result='failure', error=str(e))
                results[step_name] = 0
        total = sum(results.values())
        if total > 0:
            self._logger.info('Cycle complete: %s', ', '.join(f'{k}={v}' for k, v in results.items() if v > 0))
        else:
            self._logger.debug('Cycle complete: no items processed')
        return results

    def stop(self) -> None:
        """Signal the orchestrator to stop after the current cycle."""
        self._logger.info('Stop requested')
        self._running = False

    @property
    def is_running(self) -> bool:
        """Whether the orchestrator is currently running."""
        return self._running

    def _process_inbox(self) -> int:
        """Move new items from /Inbox to /Needs_Action."""
        files = self._vault_manager.scan_folder('Inbox', sort_by_priority=True)
        count = 0
        for file_path in files[: self._max_items_per_cycle]:
            filename = file_path.name
            try:
                self._vault_manager.move_task(filename, 'Inbox', 'Needs_Action')
                self._logger.info('Moved %s: Inbox → Needs_Action', filename)
                self._log_writer.log_action(component='orchestrator', action='process_inbox', result='success', input_data={'file': filename}, output_data={'destination': 'Needs_Action'})
                count += 1
            except VaultError as e:
                self._logger.error('Failed to move %s to Needs_Action: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='process_inbox', result='failure', input_data={'file': filename}, error=str(e))
        return count

    def _process_needs_action(self) -> int:
        """Process items in /Needs_Action via Claude reasoning."""
        files = self._vault_manager.scan_folder('Needs_Action', sort_by_priority=True)
        count = 0
        for file_path in files[: self._max_items_per_cycle]:
            filename = file_path.name
            try:
                content = self._vault_manager.read_task_file(filename, 'Needs_Action')
                metadata, _body = parse_frontmatter(content)
                task_type = metadata.get('type', 'unknown')
                result = self._claude_interface.reason_about_task(content, task_type)
                plan_filename = f'PLAN_{filename}'
                plan_metadata: dict[str, Any] = {
                    'type': 'plan',
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'planned',
                    'source': 'claude',
                    'task_file': filename,
                }
                plan_body = f'### Analysis\n\n{result.analysis}\n\n### Priority Assessment\n\n{result.priority_assessment}\n\n### Recommended Actions\n\n{result.recommended_actions}\n'
                plan_content = generate_frontmatter(plan_metadata, plan_body)
                self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')
                for approval_data in result.approval_requests:
                    self._approval_handler.create_approval_request(
                        action_type=approval_data.get('action_type', 'unknown'),
                        task_file=filename,
                        plan_file=plan_filename,
                        description=approval_data.get('description', ''),
                        risk_level=approval_data.get('risk_level', 'medium'),
                    )
                self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')
                self._logger.info('Processed %s: created plan + %d approval(s)', filename, len(result.approval_requests))
                self._log_writer.log_action(component='orchestrator', action='process_needs_action', result='success', input_data={'file': filename, 'task_type': task_type}, output_data={'plan_file': plan_filename, 'approval_count': len(result.approval_requests), 'duration_ms': result.duration_ms})
                count += 1
            except AIEmployeeError as e:
                self._logger.error('Failed to process %s: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='process_needs_action', result='failure', input_data={'file': filename}, error=str(e))
            except Exception as e:
                self._logger.error('Unexpected error processing %s: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='process_needs_action', result='failure', input_data={'file': filename}, error=str(e))
        return count

    def _process_approved(self) -> int:
        """Execute approved actions from /Approved."""
        files = self._vault_manager.scan_folder('Approved')
        count = 0
        for file_path in files:
            filename = file_path.name
            try:
                success = self._action_executor.execute(filename)
                if success:
                    count += 1
                    self._logger.info('Executed approved action: %s', filename)
                    self._log_writer.log_action(component='orchestrator', action='process_approved', result='success', input_data={'file': filename})
                else:
                    self._logger.warning('Action executor returned failure for %s', filename)
                    self._log_writer.log_action(component='orchestrator', action='process_approved', result='failure', input_data={'file': filename}, error='Action executor returned False')
            except Exception as e:
                self._logger.error('Failed to execute approved action %s: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='process_approved', result='failure', input_data={'file': filename}, error=str(e))
        return count

    def _check_expired_approvals(self) -> int:
        """Move expired approval requests to /Rejected."""
        files = self._vault_manager.scan_folder('Pending_Approval')
        count = 0
        for file_path in files:
            filename = file_path.name
            try:
                content = self._vault_manager.read_task_file(filename, 'Pending_Approval')
                metadata, _body = parse_frontmatter(content)
                approval = ApprovalRequest.from_frontmatter(metadata)
                if approval.is_expired():
                    updated_content = update_frontmatter(content, {'rejected_reason': 'expired'})
                    self._vault_manager.write_task_file(filename, updated_content, 'Pending_Approval')
                    self._vault_manager.move_task(filename, 'Pending_Approval', 'Rejected')
                    self._logger.info('Expired approval moved to Rejected: %s', filename)
                    self._log_writer.log_action(component='orchestrator', action='expire_approval', result='success', input_data={'file': filename}, output_data={'reason': 'expired'})
                    count += 1
            except (VaultError, ValueError) as e:
                self._logger.error('Failed to check expiry for %s: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='expire_approval', result='failure', input_data={'file': filename}, error=str(e))
        return count

    def _process_scheduled_tasks(self) -> int:
        """Process scheduled tasks and create task files."""
        due_tasks = self._scheduler.check_and_get_due_tasks()
        count = 0
        for task_payload in due_tasks:
            try:
                schedule_id = task_payload.pop('_schedule_id', 'unknown')
                triggered_at = task_payload.pop('_triggered_at', '')
                task_type = task_payload.get('type', 'scheduled_task')
                description = task_payload.get('description', '')
                priority = task_payload.get('priority', 'medium')
                timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
                filename = f'SCHEDULED_{schedule_id}_{timestamp}.md'
                metadata: dict[str, Any] = {
                    'type': task_type,
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'pending',
                    'priority': priority,
                    'source': 'scheduler',
                    'schedule_id': schedule_id,
                    'triggered_at': triggered_at,
                }
                body_lines = [
                    f'# Scheduled Task: {description}',
                    '',
                    f'**Schedule ID:** {schedule_id}',
                    f'**Triggered:** {triggered_at}',
                    '',
                    '## Task Details',
                    '',
                ]
                for key, value in task_payload.items():
                    if key not in ('type', 'description', 'priority'):
                        body_lines.append(f'- **{key}:** {value}')
                body_lines.extend(['', '## Suggested Actions', '', '- [ ] Review task requirements', '- [ ] Complete the task', '- [ ] Mark as done when complete', ''])
                body = '\n'.join(body_lines)
                content = generate_frontmatter(metadata, body)
                self._vault_manager.write_task_file(filename, content, 'Inbox')
                self._logger.info('Created scheduled task: %s', filename)
                self._log_writer.log_action(component='orchestrator', action='process_scheduled', result='success', input_data={'schedule_id': schedule_id}, output_data={'file': filename})
                count += 1
            except Exception as e:
                self._logger.error('Failed to create scheduled task: %s', e)
                self._log_writer.log_action(component='orchestrator', action='process_scheduled', result='failure', input_data={'schedule_id': task_payload.get('_schedule_id', 'unknown')}, error=str(e))
        return count

    def _process_research_inbox(self) -> int:
        """Process research requests in Inbox and create plans."""
        if self._research_handler is None:
            return 0
        try:
            count = self._research_handler.process_inbox()
            if count > 0:
                self._logger.info('Created %d research plan(s)', count)
            return count
        except Exception as e:
            self._logger.error('Failed to process research inbox: %s', e)
            self._log_writer.log_action(component='orchestrator', action='process_research_inbox', result='failure', error=str(e))
            return 0

    def _process_research_plans(self) -> int:
        """Process active research plans."""
        if self._research_handler is None:
            return 0
        try:
            count = self._research_handler.process_active_plans()
            if count > 0:
                self._logger.info('Stepped %d research plan(s)', count)
            return count
        except Exception as e:
            self._logger.error('Failed to process research plans: %s', e)
            self._log_writer.log_action(component='orchestrator', action='process_research_plans', result='failure', error=str(e))
            return 0

    def _recover_in_progress(self) -> int:
        """Recover orphaned files in /In_Progress from a previous crash."""
        files = self._vault_manager.scan_folder('In_Progress')
        if not files:
            return 0
        self._logger.warning('Found %d orphaned file(s) in In_Progress, recovering...', len(files))
        count = 0
        for file_path in files:
            filename = file_path.name
            try:
                self._vault_manager.move_task(filename, 'In_Progress', 'Needs_Action')
                self._logger.info('Recovered orphaned file: %s → Needs_Action', filename)
                self._log_writer.log_action(component='orchestrator', action='recover_in_progress', result='success', input_data={'file': filename}, output_data={'destination': 'Needs_Action'})
                count += 1
            except VaultError as e:
                self._logger.error('Failed to recover %s: %s', filename, e)
                self._log_writer.log_action(component='orchestrator', action='recover_in_progress', result='failure', input_data={'file': filename}, error=str(e))
        return count

    def _acquire_lock(self) -> None:
        """Acquire the singleton lock for this vault."""
        lock_path = self._vault_manager.vault_path / '.internal' / 'orchestrator.lock'
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        if lock_path.exists():
            try:
                existing_pid = int(lock_path.read_text(encoding='utf-8').strip())
                if self._is_pid_running(existing_pid):
                    raise ConfigurationError(f'Another orchestrator instance is running (PID: {existing_pid})')
                self._logger.warning('Removing stale lock file (PID %d no longer running)', existing_pid)
            except ValueError:
                self._logger.warning('Removing invalid lock file (non-integer content)')
        lock_path.write_text(str(os.getpid()), encoding='utf-8')
        self._lock_file = lock_path
        self._logger.debug('Lock acquired (PID: %d)', os.getpid())

    def _release_lock(self) -> None:
        """Release the singleton lock by removing the lock file."""
        if self._lock_file is not None and self._lock_file.exists():
            self._lock_file.unlink(missing_ok=True)
            self._logger.debug('Lock released')

    @staticmethod
    def _is_pid_running(pid: int) -> bool:
        """Check if a process with the given PID is currently running."""
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False

    def _sleep_interruptible(self, seconds: float) -> None:
        """Sleep for the given duration, checking _running every 0.5s."""
        interval = 0.5
        elapsed = 0.0
        while elapsed < seconds and self._running:
            time.sleep(min(interval, seconds - elapsed))
            elapsed += interval
```

### research_handler.py

```python
class ResearchHandler:
    """Manages the lifecycle of research tasks."""
    
    REQUEST_PATTERN = re.compile(r'REQUEST_research_(.+)\.md$', re.IGNORECASE)
    PLAN_PREFIX = 'RESEARCH_PLAN_'
    REPORT_PREFIX = 'REPORT_'

    def __init__(
        self,
        vault_manager: VaultManager,
        research_skill: ResearchSkill,
        log_writer: LogWriter | None = None,
        max_plans_per_cycle: int = 5,
    ) -> None:
        """Initialize the ResearchHandler."""
        self._vault_manager = vault_manager
        self._research_skill = research_skill
        self._log_writer = log_writer
        self._max_plans_per_cycle = max_plans_per_cycle
        logger.info('ResearchHandler initialized')

    def process_inbox(self) -> int:
        """Scan Inbox for research requests and create plans."""
        count = 0
        try:
            inbox_files = self._vault_manager.scan_folder('Inbox')
        except Exception as e:
            logger.error('Failed to scan Inbox: %s', e)
            return 0
        for file_path in inbox_files:
            filename = file_path.name
            match = self.REQUEST_PATTERN.match(filename)
            if not match:
                continue
            plan_id = match.group(1)
            try:
                content = self._vault_manager.read_task_file(filename, 'Inbox')
                metadata, body = parse_frontmatter(content)
                question = self._extract_question(body, metadata)
                if not question:
                    logger.warning('No question found in %s, skipping', filename)
                    continue
                plan = ResearchPlan(request=question, status='researching', plan_id=plan_id)
                plan_filename = f'{self.PLAN_PREFIX}{plan_id}.md'
                plan_content = plan.to_markdown()
                self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')
                logger.info('Created research plan: %s', plan_filename)
                if self._log_writer:
                    self._log_writer.log_action(component='research_handler', action='create_plan', result='success', input_data={'request_file': filename}, output_data={'plan_file': plan_filename, 'question': question})
                request_path = self._vault_manager.vault_path / 'Inbox' / filename
                if request_path.exists():
                    request_path.unlink()
                count += 1
            except Exception as e:
                logger.error('Failed to process research request %s: %s', filename, e)
                if self._log_writer:
                    self._log_writer.log_action(component='research_handler', action='create_plan', result='failure', input_data={'request_file': filename}, error=str(e))
        return count

    def process_active_plans(self) -> int:
        """Process all active research plans."""
        count = 0
        try:
            plan_files = self._vault_manager.scan_folder('Plans')
        except Exception as e:
            logger.error('Failed to scan Plans: %s', e)
            return 0
        for file_path in plan_files[: self._max_plans_per_cycle]:
            filename = file_path.name
            if not filename.startswith(self.PLAN_PREFIX):
                continue
            try:
                content = self._vault_manager.read_task_file(filename, 'Plans')
                plan = ResearchPlan.from_markdown(content)
                if plan.is_complete():
                    logger.debug('Plan %s already complete, skipping', filename)
                    continue
                if not plan.can_continue():
                    logger.warning('Plan %s cannot continue, marking complete', filename)
                    plan.mark_complete()
                logger.info('Stepping plan %s (step %d/%d)', filename, len(plan.steps_taken) + 1, plan.max_steps)
                plan = self._research_skill.step(plan)
                updated_content = plan.to_markdown()
                self._vault_manager.write_task_file(filename, updated_content, 'Plans')
                logger.info('Plan %s updated: status=%s, steps=%d', filename, plan.status, len(plan.steps_taken))
                if plan.is_complete():
                    self._generate_report(plan, filename)
                count += 1
            except Exception as e:
                logger.error('Failed to process plan %s: %s', filename, e)
                if self._log_writer:
                    self._log_writer.log_action(component='research_handler', action='step_plan', result='failure', input_data={'plan_file': filename}, error=str(e))
        return count

    def _generate_report(self, plan: ResearchPlan, plan_filename: str) -> None:
        """Generate a final research report and archive the plan."""
        plan_id = plan.plan_id or 'unknown'
        try:
            report_content = self._build_report(plan)
            report_filename = f'{self.REPORT_PREFIX}{plan_id}.md'
            self._vault_manager.write_task_file(report_filename, report_content, 'Done')
            logger.info('Generated research report: %s', report_filename)
            done_plans = self._vault_manager.vault_path / 'Done' / 'plans'
            done_plans.mkdir(parents=True, exist_ok=True)
            source_path = self._vault_manager.vault_path / 'Plans' / plan_filename
            dest_path = done_plans / plan_filename
            if source_path.exists():
                source_path.replace(dest_path)
                logger.info('Archived plan to: %s', dest_path)
            if self._log_writer:
                self._log_writer.log_action(component='research_handler', action='generate_report', result='success', input_data={'plan_file': plan_filename}, output_data={'report_file': report_filename})
        except Exception as e:
            logger.error('Failed to generate report for %s: %s', plan_filename, e)
            if self._log_writer:
                self._log_writer.log_action(component='research_handler', action='generate_report', result='failure', input_data={'plan_file': plan_filename}, error=str(e))

    def _build_report(self, plan: ResearchPlan) -> str:
        """Build the report Markdown content."""
        metadata: dict[str, Any] = {
            'type': 'research_report',
            'plan_id': plan.plan_id,
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'complete',
            'steps_taken': len(plan.steps_taken),
        }
        body_lines = [
            f'# Research Report: {plan.request}',
            '',
            '## Original Question',
            '',
            plan.request,
            '',
            '## Steps Taken',
            '',
        ]
        for i, step in enumerate(plan.steps_taken, 1):
            body_lines.append(f'{i}. {step}')
        body_lines.extend(['', '## Findings', ''])
        if plan.gathered_info:
            for i, info in enumerate(plan.gathered_info, 1):
                body_lines.append(f'### Finding {i}')
                body_lines.append('')
                body_lines.append(info)
                body_lines.append('')
        else:
            body_lines.append('_No findings were gathered._')
            body_lines.append('')
        body_lines.extend([
            '## Summary',
            '',
            f'Research completed in {len(plan.steps_taken)} steps.',
            '',
        ])
        body = '\n'.join(body_lines)
        return generate_frontmatter(metadata, body)

    def _extract_question(self, body: str, metadata: dict[str, Any]) -> str | None:
        """Extract the research question from request content."""
        lines = body.split('\n')
        in_question_section = False
        question_lines: list[str] = []
        for line in lines:
            if line.startswith('## '):
                header = line[3:].lower().strip()
                if header in ('question', 'request', 'research question'):
                    in_question_section = True
                    continue
                elif in_question_section:
                    break
            if in_question_section and line.strip():
                question_lines.append(line.strip())
        if question_lines:
            return ' '.join(question_lines)
        if 'subject' in metadata:
            return metadata['subject']
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                return stripped
        return None
```

### reasoning/claude_interface.py

```python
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
    ) -> None:
        """Initialize the ClaudeInterface."""
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._timeout = timeout
        self._logger = logging.getLogger('claude_interface')

    def is_available(self) -> bool:
        """Check if the Claude Code CLI is installed and accessible."""
        import shutil
        claude_path = shutil.which('claude')
        if not claude_path:
            self._logger.debug('Claude CLI not found in PATH')
            return False
        try:
            subprocess.run([claude_path, '--version'], capture_output=True, text=True, timeout=10)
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

    def reason_about_task(
        self,
        task_type: str,
        task_content: str,
    ) -> ReasoningResult:
        """Have Claude reason about a task and return structured analysis."""
        prompt = self._build_prompt(task_type, task_content)
        start = time.monotonic()
        raw_response = self._invoke_claude(prompt)
        duration_ms = int((time.monotonic() - start) * 1000)
        result = self._parse_response(raw_response)
        result.duration_ms = duration_ms
        result.raw_response = raw_response
        self._log_writer.log_action(component='claude_interface', action='reason_about_task', result='success', input_data={'task_type': task_type}, output_data={'used_fallback': result.used_fallback, 'approval_count': len(result.approval_requests)}, duration_ms=duration_ms)
        return result

    def _build_prompt(self, task_type: str, task_content: str) -> str:
        """Build a complete prompt by combining template with vault context."""
        handbook = self._vault_manager.read_company_handbook()
        goals = self._vault_manager.read_business_goals()
        return build_prompt(task_type, task_content, handbook, goals)

    def _invoke_claude(self, prompt: str) -> str:
        """Invoke the configured LLM CLI as a subprocess."""
        import shutil
        command_str = os.environ.get('LLM_COMMAND', 'claude -p')
        command_args = shlex.split(command_str)
        binary_name = command_args[0]
        binary_path = shutil.which(binary_name)
        if not binary_path:
            raise ConfigurationError(f'LLM CLI not found: {binary_name}. Set LLM_COMMAND env var.')
        command_args[0] = binary_path
        full_command = [*command_args, prompt]
        self._logger.debug('Invoking LLM: %s', binary_name)
        try:
            result = subprocess.run(full_command, capture_output=True, text=True, timeout=self._timeout, encoding='utf-8')
        except FileNotFoundError as e:
            raise ConfigurationError(f'LLM CLI not found: {binary_name}. Set LLM_COMMAND env var.') from e
        except subprocess.TimeoutExpired as e:
            raise TransientError(f'LLM timed out after {self._timeout}s') from e
        if result.returncode != 0:
            self._logger.error('LLM exited with code %d: %s', result.returncode, result.stderr)
            raise TransientError(f'LLM exited with code {result.returncode}: {result.stderr.strip()}')
        response = result.stdout.strip()
        if not response:
            self._logger.warning('Claude returned empty response')
            raise TransientError('Claude returned empty response')
        return response

    def _parse_response(self, response: str) -> ReasoningResult:
        """Parse Claude's response into structured sections."""
        analysis = self._extract_section(response, 'Analysis')
        priority = self._extract_section(response, 'Priority Assessment')
        actions = self._extract_section(response, 'Recommended Actions')
        approvals_text = self._extract_section(response, 'Approval Requests')
        if analysis or actions:
            approval_requests = self._parse_approval_requests(approvals_text)
            return ReasoningResult(analysis=analysis, priority_assessment=priority, recommended_actions=actions, approval_requests=approval_requests, used_fallback=False)
        else:
            return self._fallback_parse(response)

    def _extract_section(self, response: str, section_name: str) -> str:
        """Extract content of a ### section from the response."""
        pattern = re.compile(rf'###\s*{re.escape(section_name)}\s*\n(.*?)(?=\n###\s|\Z)', re.DOTALL | re.IGNORECASE)
        match = pattern.search(response)
        if match:
            return match.group(1).strip()
        return ''

    def _parse_approval_requests(self, text: str) -> list[dict[str, str]]:
        """Parse approval request items from the Approval Requests section."""
        requests: list[dict[str, str]] = []
        if not text:
            return requests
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
            if not request['description']:
                first_line = item.split('\n')[0].lstrip('-*•0123456789. ')
                request['description'] = first_line
            requests.append(request)
        return requests

    def _extract_field(self, text: str, field_names: list[str]) -> str:
        """Extract a field value from text by looking for label prefixes."""
        for field_name in field_names:
            pattern = re.compile(rf'{re.escape(field_name)}:\s*(.+)', re.IGNORECASE)
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return ''

    def _fallback_parse(self, response: str) -> ReasoningResult:
        """Create a ReasoningResult when structured parsing fails."""
        self._logger.warning('Structured parsing failed, using fallback')
        analysis_text = 'LLM response received. Manual review required.'
        if response and len(response) > 50:
            analysis_text = f'LLM response (truncated): {response[:200]}...'
        return ReasoningResult(
            analysis=analysis_text,
            priority_assessment='medium',
            recommended_actions=response,
            approval_requests=[{
                'action_type': 'schedule_task',
                'description': 'Review LLM response and determine next actions',
                'risk_level': 'low',
                'reasoning': 'Automated parsing could not extract structured data from LLM response.',
            }],
            used_fallback=True,
        )
```

### models/approval.py

```python
@dataclass
class ApprovalRequest:
    """Represents an approval request file in the vault."""
    action_type: str
    request_id: str
    created: str
    expires: str
    status: str
    risk_level: str
    description: str
    task_file: str
    plan_file: str | None = None
    reasoning: str | None = None
    proposed_action: dict[str, Any] | None = None
    approved_by: str | None = None
    approved_at: str | None = None
    rejected_reason: str | None = None
    VALID_ACTION_TYPES: ClassVar[list[str]] = ['send_email', 'create_file', 'modify_file', 'delete_file', 'external_api', 'schedule_task']
    VALID_RISK_LEVELS: ClassVar[list[str]] = ['low', 'medium', 'high', 'critical']
    VALID_STATUSES: ClassVar[list[str]] = ['pending', 'approved', 'rejected', 'expired']

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'ApprovalRequest':
        """Create an ApprovalRequest from a parsed frontmatter dictionary."""
        required_fields = ['action_type', 'request_id', 'created', 'expires', 'status', 'risk_level', 'description', 'task_file']
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            raise ValueError(f'Missing required fields: {missing_fields}')
        action_type = data['action_type']
        request_id = data['request_id']
        created = data['created']
        expires = data['expires']
        status = data['status']
        risk_level = data['risk_level']
        description = data['description']
        task_file = data['task_file']
        plan_file = data.get('plan_file')
        reasoning = data.get('reasoning')
        proposed_action = data.get('proposed_action')
        approved_by = data.get('approved_by')
        approved_at = data.get('approved_at')
        rejected_reason = data.get('rejected_reason')
        return cls(
            action_type=action_type,
            request_id=request_id,
            created=created,
            expires=expires,
            status=status,
            risk_level=risk_level,
            description=description,
            task_file=task_file,
            plan_file=plan_file,
            reasoning=reasoning,
            proposed_action=proposed_action,
            approved_by=approved_by,
            approved_at=approved_at,
            rejected_reason=rejected_reason,
        )

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize the ApprovalRequest to a frontmatter-compatible dictionary."""
        result: dict[str, Any] = {
            'action_type': self.action_type,
            'request_id': self.request_id,
            'created': self.created,
            'expires': self.expires,
            'status': self.status,
            'risk_level': self.risk_level,
            'description': self.description,
            'task_file': self.task_file,
        }
        if self.plan_file is not None:
            result['plan_file'] = self.plan_file
        if self.reasoning is not None:
            result['reasoning'] = self.reasoning
        if self.proposed_action is not None:
            result['proposed_action'] = self.proposed_action
        if self.approved_by is not None:
            result['approved_by'] = self.approved_by
        if self.approved_at is not None:
            result['approved_at'] = self.approved_at
        if self.rejected_reason is not None:
            result['rejected_reason'] = self.rejected_reason
        return result

    def validate(self) -> list[str]:
        """Validate the approval request fields against allowed values."""
        errors: list[str] = []
        if self.action_type not in self.VALID_ACTION_TYPES:
            errors.append(f'Invalid action_type: {self.action_type}. Must be one of {self.VALID_ACTION_TYPES}')
        if self.risk_level not in self.VALID_RISK_LEVELS:
            errors.append(f'Invalid risk_level: {self.risk_level}. Must be one of {self.VALID_RISK_LEVELS}')
        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}. Must be one of {self.VALID_STATUSES}')
        if not self.request_id:
            errors.append('request_id (Request ID) field cannot be empty')
        if not self.created:
            errors.append('created (Created) field cannot be empty')
        if not self.expires:
            errors.append('expires (Expires) field cannot be empty')
        if not self.description:
            errors.append('description (Description) field cannot be empty')
        if not self.task_file:
            errors.append('task_file (Task file) field cannot be empty')
        return errors

    def is_expired(self, now: datetime | None = None) -> bool:
        """Check whether this approval request has expired."""
        if now is None:
            now = datetime.now(UTC)
        else:
            if now.tzinfo is None:
                now = now.replace(tzinfo=UTC)
        try:
            expires_str = self.expires.replace('Z', '+00:00')
            expires_dt = datetime.fromisoformat(expires_str)
        except ValueError:
            return False
        return now >= expires_dt
```

### models/task.py

```python
@dataclass
class Task:
    """Represents a task file in the vault state machine."""
    type: str
    created: str
    status: str
    priority: str
    source: str
    task_id: str | None = None
    subject: str | None = None
    assigned_to: str | None = None
    due_date: str | None = None
    completed_date: str | None = None
    tags: list[str] | None = None
    VALID_TYPES: ClassVar[list[str]] = ['email', 'file', 'system_alert', 'manual']
    VALID_STATUSES: ClassVar[list[str]] = ['pending', 'needs_action', 'planned', 'pending_approval', 'approved', 'in_progress', 'done', 'rejected']
    VALID_PRIORITIES: ClassVar[list[str]] = ['critical', 'high', 'medium', 'low']
    PRIORITY_SORT_ORDER: ClassVar[dict[str, int]] = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'Task':
        """Create a Task from a parsed frontmatter dictionary."""
        required_fields = ['type', 'created', 'status', 'priority', 'source']
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            raise ValueError(f'Missing required fields: {missing_fields}')
        task_type = data['type']
        created = data['created']
        status = data['status']
        priority = data['priority']
        source = data['source']
        task_id = data.get('task_id')
        subject = data.get('subject')
        assigned_to = data.get('assigned_to')
        due_date = data.get('due_date')
        completed_date = data.get('completed_date')
        tags = data.get('tags')
        return cls(
            type=task_type,
            created=created,
            status=status,
            priority=priority,
            source=source,
            task_id=task_id,
            subject=subject,
            assigned_to=assigned_to,
            due_date=due_date,
            completed_date=completed_date,
            tags=tags,
        )

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize the Task to a frontmatter-compatible dictionary."""
        result: dict[str, Any] = {
            'type': self.type,
            'created': self.created,
            'status': self.status,
            'priority': self.priority,
            'source': self.source,
        }
        if self.task_id is not None:
            result['task_id'] = self.task_id
        if self.subject is not None:
            result['subject'] = self.subject
        if self.assigned_to is not None:
            result['assigned_to'] = self.assigned_to
        if self.due_date is not None:
            result['due_date'] = self.due_date
        if self.completed_date is not None:
            result['completed_date'] = self.completed_date
        if self.tags is not None:
            result['tags'] = self.tags
        return result

    def validate(self) -> list[str]:
        """Validate the task fields against allowed values."""
        errors: list[str] = []
        if self.type not in self.VALID_TYPES:
            errors.append(f'Invalid type: {self.type}. Must be one of {self.VALID_TYPES}')
        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}. Must be one of {self.VALID_STATUSES}')
        if self.priority not in self.VALID_PRIORITIES:
            errors.append(f'Invalid priority: {self.priority}. Must be one of {self.VALID_PRIORITIES}')
        if not self.created:
            errors.append('Created field cannot be empty')
        if not self.source:
            errors.append('Source field cannot be empty')
        return errors
```

### models/research_plan.py

```python
@dataclass
class ResearchPlan:
    """Represents the state of a research task."""
    request: str
    status: Literal['researching', 'synthesizing', 'complete'] = 'researching'
    steps_taken: list[str] = field(default_factory=list)
    gathered_info: list[str] = field(default_factory=list)
    next_step: str | None = None
    created: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    plan_id: str | None = None
    max_steps: int = 10
    VALID_STATUSES: ClassVar[list[str]] = ['researching', 'synthesizing', 'complete']
    VALID_ACTIONS: ClassVar[list[str]] = ['SEARCH', 'NAVIGATE', 'FINISH']

    def add_step(self, action: str, target: str) -> None:
        """Record a step taken during research."""
        step = f'{action}: {target}'
        self.steps_taken.append(step)
        self._touch()

    def add_finding(self, info: str) -> None:
        """Add a piece of gathered information."""
        self.gathered_info.append(info)
        self._touch()

    def set_next_step(self, action: str, target: str) -> None:
        """Set the next planned step."""
        self.next_step = f'{action}: {target}'
        self._touch()

    def clear_next_step(self) -> None:
        """Clear the next planned step."""
        self.next_step = None
        self._touch()

    def mark_complete(self) -> None:
        """Mark the research as complete."""
        self.status = 'complete'
        self._touch()

    def mark_synthesizing(self) -> None:
        """Mark the research as synthesizing results."""
        self.status = 'synthesizing'
        self._touch()

    def is_complete(self) -> bool:
        """Check if research is complete."""
        return self.status == 'complete'

    def can_continue(self) -> bool:
        """Check if research can continue."""
        return not self.is_complete() and len(self.steps_taken) < self.max_steps

    def _touch(self) -> None:
        """Update the updated timestamp."""
        self.updated = datetime.now(UTC).isoformat()

    def to_markdown(self) -> str:
        """Serialize the research plan to a Markdown string."""
        frontmatter: dict[str, Any] = {'type': 'research_plan', 'status': self.status, 'created': self.created, 'updated': self.updated}
        if self.plan_id:
            frontmatter['plan_id'] = self.plan_id
        yaml_lines = ['---']
        for key, value in frontmatter.items():
            yaml_lines.append(f'{key}: {value}')
        yaml_lines.append('---')
        body_lines = ['# Research Plan', '', '## Request', '', self.request, '', '## Status', '', f'**{self.status.title()}** ({len(self.steps_taken)} steps taken)', '']
        if self.steps_taken:
            body_lines.extend(['## Steps Taken', ''])
            for i, step in enumerate(self.steps_taken, 1):
                body_lines.append(f'{i}. {step}')
            body_lines.append('')
        if self.gathered_info:
            body_lines.extend(['## Gathered Information', ''])
            for i, info in enumerate(self.gathered_info, 1):
                body_lines.append(f'### Finding {i}')
                body_lines.append('')
                body_lines.append(info)
                body_lines.append('')
        if self.next_step:
            body_lines.extend(['## Next Step', '', self.next_step, ''])
        return '\n'.join(yaml_lines) + '\n\n' + '\n'.join(body_lines)

    @classmethod
    def from_markdown(cls, content: str) -> ResearchPlan:
        """Parse a research plan from Markdown content."""
        lines = content.split('\n')
        if not lines or lines[0].strip() != '---':
            raise ValueError('Content must start with YAML frontmatter')
        frontmatter: dict[str, Any] = {}
        body_start = 0
        for i in range(1, len(lines)):
            if lines[i].strip() == '---':
                body_start = i + 1
                break
            if ':' in lines[i]:
                key, value = lines[i].split(':', 1)
                frontmatter[key.strip()] = value.strip()
        if body_start == 0:
            raise ValueError('No closing --- found in frontmatter')
        body = '\n'.join(lines[body_start:])
        request = ''
        request_section = body.find('## Request')
        if request_section != -1:
            after_request = body[request_section + len('## Request'):]
            next_section = after_request.find('\n## ')
            if next_section != -1:
                request = after_request[:next_section].strip()
            else:
                request = after_request.strip()
        steps_taken: list[str] = []
        steps_section = body.find('## Steps Taken')
        if steps_section != -1:
            after_steps = body[steps_section + len('## Steps Taken'):]
            next_section = after_steps.find('\n## ')
            steps_text = after_steps[:next_section] if next_section != -1 else after_steps
            for line in steps_text.split('\n'):
                line = line.strip()
                if line and line[0].isdigit() and '. ' in line:
                    step = line.split('. ', 1)[-1]
                    steps_taken.append(step)
        gathered_info: list[str] = []
        info_section = body.find('## Gathered Information')
        if info_section != -1:
            after_info = body[info_section + len('## Gathered Information'):]
            next_section = after_info.find('\n## ')
            info_text = after_info[:next_section] if next_section != -1 else after_info
            findings = info_text.split('### Finding')
            for finding in findings[1:]:
                cleaned = finding.strip()
                if cleaned and cleaned[0].isdigit():
                    cleaned = cleaned.lstrip('0123456789').strip()
                if cleaned:
                    gathered_info.append(cleaned)
        next_step: str | None = None
        next_section = body.find('## Next Step')
        if next_section != -1:
            after_next = body[next_section + len('## Next Step'):]
            end = after_next.find('\n## ')
            next_step = after_next[:end].strip() if end != -1 else after_next.strip()
            if not next_step:
                next_step = None
        return cls(
            request=request,
            status=frontmatter.get('status', 'researching'),
            steps_taken=steps_taken,
            gathered_info=gathered_info,
            next_step=next_step,
            created=frontmatter.get('created', ''),
            updated=frontmatter.get('updated', ''),
            plan_id=frontmatter.get('plan_id'),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the research plan to a dictionary."""
        return {
            'request': self.request,
            'status': self.status,
            'steps_taken': self.steps_taken,
            'gathered_info': self.gathered_info,
            'next_step': self.next_step,
            'created': self.created,
            'updated': self.updated,
            'plan_id': self.plan_id,
            'max_steps': self.max_steps,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ResearchPlan:
        """Create a research plan from a dictionary."""
        return cls(
            request=data.get('request', ''),
            status=data.get('status', 'researching'),
            steps_taken=data.get('steps_taken', []),
            gathered_info=data.get('gathered_info', []),
            next_step=data.get('next_step'),
            created=data.get('created', ''),
            updated=data.get('updated', ''),
            plan_id=data.get('plan_id'),
            max_steps=data.get('max_steps', 10),
        )

    def validate(self) -> list[str]:
        """Validate the research plan fields."""
        errors: list[str] = []
        if not self.request:
            errors.append('Request cannot be empty')
        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}')
        if self.max_steps < 1:
            errors.append('max_steps must be at least 1')
        return errors

    def __repr__(self) -> str:
        """String representation of the research plan."""
        return f'ResearchPlan(request={self.request!r}, status={self.status!r}, steps={len(self.steps_taken)})'
```

### utils/vault.py

```python
class VaultManager:
    """Manages the vault file structure and enforces state machine transitions."""
    
    def __init__(self, vault_path: Path, log_writer: LogWriter | None = None) -> None:
        """Initialize the VaultManager."""
        self._vault_path = vault_path.resolve()
        self._log_writer = log_writer

    @property
    def vault_path(self) -> Path:
        """The absolute path to the vault root directory."""
        return self._vault_path

    def create_structure(self) -> None:
        """Create all vault folders if they don't exist."""
        for folder_name in FOLDER_NAMES:
            folder_path = self._vault_path / folder_name
            folder_path.mkdir(parents=True, exist_ok=True)
            logger.debug('Created folder: %s', folder_path)
        attachments_path = self._vault_path / 'Inbox' / 'attachments'
        attachments_path.mkdir(parents=True, exist_ok=True)
        logger.debug('Created folder: %s', attachments_path)

    def validate_structure(self) -> list[str]:
        """Check that all required vault folders exist."""
        missing: list[str] = []
        for folder_name in FOLDER_NAMES:
            folder_path = self._vault_path / folder_name
            if not folder_path.exists():
                missing.append(folder_name)
        return missing

    def get_folder(self, folder_name: str) -> Path:
        """Get the absolute path for a vault folder."""
        if folder_name not in FOLDER_NAMES:
            raise VaultError(f'Invalid vault folder name: {folder_name!r}')
        return self._vault_path / folder_name

    def move_task(self, filename: str, from_folder: str, to_folder: str) -> Path:
        """Move a task file between vault folders with state machine validation."""
        if from_folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid source folder: {from_folder!r}')
        if to_folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid destination folder: {to_folder!r}')
        allowed_transitions = VALID_TRANSITIONS.get(from_folder, [])
        if to_folder not in allowed_transitions:
            raise VaultError(f'Invalid transition: {from_folder} -> {to_folder} (allowed: {allowed_transitions})')
        source_path = self._vault_path / from_folder / filename
        if not source_path.exists():
            raise VaultError(f'Source file does not exist: {source_path}')
        try:
            content = source_path.read_text(encoding='utf-8')
        except Exception as e:
            raise VaultError(f'Failed to read source file {source_path}: {e}') from e
        try:
            updated_content = update_frontmatter(content, {'status': STATUS_MAP[to_folder]})
        except Exception as e:
            raise VaultError(f'Failed to update frontmatter for {filename}: {e}') from e
        dest_path = self._vault_path / to_folder / filename
        try:
            self._atomic_write(dest_path, updated_content)
        except Exception as e:
            raise VaultError(f'Failed to write destination file {dest_path}: {e}') from e
        try:
            source_path.unlink()
        except Exception as e:
            raise VaultError(f'Failed to delete source file {source_path}: {e}') from e
        if self._log_writer:
            try:
                self._log_writer.log_action(component='vault', action='move_task', result='success', input_data={'filename': filename, 'from_folder': from_folder, 'to_folder': to_folder}, output_data={'new_path': str(dest_path)})
            except Exception as e:
                logger.warning('Failed to log move_task action: %s', e)
        logger.info('Moved %s from %s to %s', filename, from_folder, to_folder)
        return dest_path

    def _atomic_write(self, filepath: Path, content: str) -> None:
        """Write content to a file atomically using temp file + rename."""
        tmp_fd, tmp_path_str = tempfile.mkstemp(dir=filepath.parent, suffix='.tmp', prefix='.vault_')
        tmp_path = Path(tmp_path_str)
        try:
            tmp_path.write_text(content, encoding='utf-8')
            os.close(tmp_fd)
            tmp_path.replace(filepath)
        except Exception as e:
            tmp_path.unlink(missing_ok=True)
            raise VaultError(f'Failed to write {filepath}: {e}') from e

    def write_task_file(self, filename: str, content: str, folder: str) -> Path:
        """Write a new task file to a vault folder."""
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')
        file_path = self._vault_path / folder / filename
        try:
            self._atomic_write(file_path, content)
        except Exception as e:
            raise VaultError(f'Failed to write task file {file_path}: {e}') from e
        return file_path

    def read_task_file(self, filename: str, folder: str) -> str:
        """Read a task file's content from a vault folder."""
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')
        file_path = self._vault_path / folder / filename
        if not file_path.exists():
            raise VaultError(f'File does not exist: {file_path}')
        try:
            content = file_path.read_text(encoding='utf-8')
        except Exception as e:
            raise VaultError(f'Failed to read task file {file_path}: {e}') from e
        return content

    def scan_folder(self, folder: str, sort_by_priority: bool = False) -> list[Path]:
        """List all Markdown files in a vault folder."""
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')
        folder_path = self._vault_path / folder
        md_files: list[Path] = list(folder_path.glob('*.md'))
        if sort_by_priority:
            def get_priority_order(file_path: Path) -> int:
                try:
                    content = file_path.read_text(encoding='utf-8')
                    metadata, _ = parse_frontmatter(content)
                    priority = metadata.get('priority', 'unknown')
                    priority_order: int = _PRIORITY_SORT_ORDER.get(priority, 999)
                    return priority_order
                except Exception:
                    return 999
            md_files.sort(key=get_priority_order)
        else:
            md_files.sort(key=lambda p: p.name)
        return md_files

    def count_files(self, folder: str) -> int:
        """Count the number of Markdown files in a vault folder."""
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')
        folder_path = self._vault_path / folder
        md_files = list(folder_path.glob('*.md'))
        return len(md_files)

    def write_dashboard(self, content: str) -> Path:
        """Write or overwrite the Dashboard.md file."""
        dashboard_path = self._vault_path / 'Dashboard.md'
        self._atomic_write(dashboard_path, content)
        return dashboard_path

    def write_system_health(self, content: str) -> Path:
        """Write or overwrite the SYSTEM_HEALTH.md file."""
        health_path = self._vault_path / 'SYSTEM_HEALTH.md'
        self._atomic_write(health_path, content)
        return health_path

    def read_company_handbook(self) -> str:
        """Read the Company Handbook configuration file."""
        handbook_path = self._vault_path / 'Config' / 'Company_Handbook.md'
        if handbook_path.exists():
            try:
                content = handbook_path.read_text(encoding='utf-8')
            except Exception:
                return '# Company Handbook\n\nNo handbook configured yet.\n'
            return content
        else:
            return '# Company Handbook\n\nNo handbook configured yet.\n'

    def read_business_goals(self) -> str:
        """Read the Business Goals configuration file."""
        goals_path = self._vault_path / 'Config' / 'Business_Goals.md'
        if goals_path.exists():
            try:
                content = goals_path.read_text(encoding='utf-8')
            except Exception:
                return '# Business Goals\n\nNo goals configured yet.\n'
            return content
        else:
            return '# Business Goals\n\nNo goals configured yet.\n'

    def get_handbook_mtime(self) -> float | None:
        """Get the modification time of the Company Handbook."""
        handbook_path = self._vault_path / 'Config' / 'Company_Handbook.md'
        if handbook_path.exists():
            return handbook_path.stat().st_mtime
        else:
            return None
```

### utils/markdown.py

```python
def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and body from a Markdown string."""
    lines = content.splitlines(keepends=True)
    start_idx = 0
    while start_idx < len(lines) and lines[start_idx].strip() == '':
        start_idx += 1
    if start_idx >= len(lines) or not lines[start_idx].strip() == _FRONTMATTER_DELIMITER:
        raise VaultError('Missing frontmatter: no opening --- delimiter')
    end_idx = start_idx + 1
    while end_idx < len(lines):
        if lines[end_idx].strip() == _FRONTMATTER_DELIMITER:
            break
        end_idx += 1
    if end_idx >= len(lines):
        raise VaultError('Missing frontmatter: no closing --- delimiter')
    yaml_lines = lines[start_idx + 1 : end_idx]
    yaml_content = ''.join(yaml_lines)
    body_lines = lines[end_idx + 1 :]
    body_content = ''.join(body_lines)
    try:
        if not yaml_content.strip():
            metadata: dict[str, Any] = {}
        else:
            parsed_data = yaml.safe_load(yaml_content)
            if not isinstance(parsed_data, dict):
                raise VaultError(f'Expected dict for frontmatter, got {type(parsed_data).__name__}')
            metadata: dict[str, Any] = cast('dict[str, Any]', parsed_data)
    except yaml.YAMLError as e:
        raise VaultError(f'Invalid YAML in frontmatter: {e}') from e
    return metadata, body_content

def generate_frontmatter(metadata: dict[str, Any], body: str) -> str:
    """Generate a complete Markdown string with YAML frontmatter."""
    if not metadata:
        return f'{_FRONTMATTER_DELIMITER}\n{_FRONTMATTER_DELIMITER}\n{body}'
    yaml_content = yaml.safe_dump(metadata, default_flow_style=False, allow_unicode=True, sort_keys=False)
    result = f'{_FRONTMATTER_DELIMITER}\n{yaml_content}{_FRONTMATTER_DELIMITER}\n{body}'
    return result

def update_frontmatter(content: str, updates: dict[str, Any]) -> str:
    """Update specific frontmatter fields without touching the body."""
    metadata, body = parse_frontmatter(content)
    metadata.update(updates)
    return generate_frontmatter(metadata, body)

def validate_required_fields(metadata: dict[str, Any], required: list[str]) -> list[str]:
    """Check that all required fields exist in frontmatter metadata."""
    missing_fields: list[str] = []
    for field in required:
        if field not in metadata:
            missing_fields.append(field)
    return missing_fields

def mask_email(email: str) -> str:
    """Mask an email address for privacy in logs and displays."""
    if '@' not in email:
        return '***'
    at_index = email.rfind('@')
    username = email[:at_index]
    domain = email[at_index:]
    if len(username) <= 1:
        return f'***{domain}'
    else:
        return f'{username[0]}***{domain}'
```

---

## SECTION 4: VAULT CONTRACTS

### Task File Example (from Needs_Action)

**File:** `tests/fixtures/sample_vault/Needs_Action/EMAIL_test001.md`

```markdown
---
type: email
created: '2026-01-07T10:30:00Z'
status: needs_action
priority: high
source: gmail_watcher
subject: Invoice Request for January
message_id: test001
---
# New Email: Invoice Request for January

**From:** client@example.com
**Subject:** Invoice Request for January
**Received:** 2026-01-07T10:30:00Z

## Content

Please send the January invoice at your earliest convenience.

## Suggested Actions

- [ ] Analyze email content and intent
- [ ] Draft appropriate response
- [ ] Determine if any follow-up tasks are needed
```

### Plan File Example

A plan file would be in `/Plans` folder with frontmatter like:

```markdown
---
type: plan
created: '2026-01-07T10:35:00Z'
status: planned
source: claude
task_file: EMAIL_test001.md
---
### Analysis

Client is requesting January invoice for payment. This is a routine request requiring standard invoice generation and delivery process.

### Priority Assessment

High priority - client has a payment deadline and prompt response expected for good customer relations.

### Recommended Actions

1. Generate January invoice with all billable hours and expenses
2. Verify invoice accuracy against time tracking records
3. Send invoice via email to client@example.com
4. Log the invoice in accounting system
5. Schedule follow-up reminder if payment not received within 30 days
```

### Approval Request Example

**File:** `APPROVAL_send_email_abc123_20260107.md` in `/Pending_Approval`

```markdown
---
action_type: send_email
request_id: APPROVAL_send_email_abc123_20260107
created: '2026-01-07T10:35:00Z'
expires: '2026-01-08T10:35:00Z'
status: pending
risk_level: medium
description: Send invoice to client@example.com
task_file: EMAIL_test001.md
plan_file: PLAN_EMAIL_test001.md
reasoning: Client explicitly requested invoice for January services. This is a standard business transaction.
proposed_action:
  to: client@example.com
  subject: 'Invoice for January 2026 Services'
  body: |
    Dear Client,
    
    Please find attached the invoice for January 2026 services.
    
    Total: $X,XXX.XX
    Due: January 31, 2026
    
    Thank you for your business.
    
    Best regards,
    [Your Name]
---
# Approval Request: Send Invoice

**Action Type:** send_email  
**Risk Level:** medium  
**Expires:** 2026-01-08T10:35:00Z

## Description

Send invoice to client@example.com for January 2026 services.

## Reasoning

Client explicitly requested invoice for January services. This is a standard business transaction.

## Proposed Action

- **To:** client@example.com
- **Subject:** Invoice for January 2026 Services
- **Body:** Standard invoice delivery email

## Review Checklist

- [ ] Verify invoice amount is correct
- [ ] Verify recipient email address
- [ ] Review email content for accuracy
- [ ] Confirm this action should proceed

**To approve:** Move this file to `/Approved` folder  
**To reject:** Move this file to `/Rejected` folder
```

### Research Request Example

**File:** `REQUEST_research_mars.md` in `/Inbox`

```markdown
---
type: research
created: '2026-01-07T10:00:00Z'
status: pending
source: manual
---
# Research Request

## Question

What is the current weather on Mars?

## Context

I need accurate information about Martian weather conditions for a presentation.

## Desired Output

Please provide current temperature, atmospheric conditions, and any recent weather events on Mars.
```

### Research Report Example

**File:** `REPORT_mars.md` in `/Done`

```markdown
---
type: research_report
plan_id: mars
created: '2026-01-07T10:05:00Z'
status: complete
steps_taken: 2
---
# Research Report: What is the current weather on Mars?

## Original Question

What is the current weather on Mars?

## Steps Taken

1. SEARCH "Mars weather current conditions"
2. NAVIGATE "https://mars.nasa.gov/weather/"

## Findings

### Finding 1

Mars has an extremely thin atmosphere composed mostly of carbon dioxide (95.3%). The atmospheric pressure is about 0.6% of Earth's sea level pressure.

### Finding 2

Average temperature on Mars is approximately -60°C (-80°F). Temperatures can range from -125°C at the poles in winter to 20°C near the equator at noon in summer.

### Finding 3

Mars experiences dust storms that can cover the entire planet. These storms are most common during the southern hemisphere summer when Mars is closest to the Sun.

## Summary

Research completed in 2 steps. Mars has a cold, thin CO2 atmosphere with average temperatures of -60°C. Dust storms are a significant weather phenomenon, especially during southern summer.
```

### Dashboard Example

**File:** `Dashboard.md` in vault root

```markdown
# 📊 AI Employee Dashboard

> Last updated: 2026-01-07T10:30:00Z

## System Status

| Component | Status | Details |
|-----------|--------|---------|
| Gmail Watcher | 🟢 Running | Last check: 2m ago |
| File Watcher | 🟢 Running | Watching: ~/AI_Employee_Drop |
| Orchestrator | 🟢 Running | Cycle time: 10s |
| Watchdog | 🟢 Running | Checks every 60s |

## Quick Stats

| Metric | Count |
|--------|-------|
| Inbox | 0 |
| Needs Action | 1 |
| Pending Approval | 2 |
| In Progress | 0 |
| Done (Today) | 3 |

## Pending Approvals

| File | Action | Risk | Expires |
|------|--------|------|---------|
| APPROVAL_send_email_abc123.md | send_email | medium | 24h |
| APPROVAL_linkedin_post_xyz.md | linkedin_post | low | 12h |

## Recent Activity

- 10:30 - Processed EMAIL_test001.md → Needs_Action
- 10:25 - Created approval for send_email to client@example.com
- 10:20 - Executed approved action: send_email
- 10:15 - Generated research report: Mars weather
- 10:10 - Scheduled task created: Weekly report

## Active Research Plans

| Plan ID | Question | Status | Steps |
|---------|----------|--------|-------|
| mars | Weather on Mars? | complete | 2/2 |

## System Health

- Vault path: `/path/to/vault`
- Disk space: 45.2 GB available
- Last backup: 2026-01-06T23:00:00Z
- Uptime: 3h 15m
```

### Config/schedules.json Example

**File:** `Config/schedules.json`

```json
{
  "version": "1.0",
  "schedules": [
    {
      "id": "weekly_report",
      "name": "Weekly Status Report",
      "enabled": true,
      "trigger": {
        "type": "cron",
        "expression": "0 9 * * 1"
      },
      "task": {
        "type": "scheduled_task",
        "description": "Generate weekly status report",
        "priority": "medium"
      }
    },
    {
      "id": "daily_health_check",
      "name": "Daily System Health Check",
      "enabled": true,
      "trigger": {
        "type": "cron",
        "expression": "0 6 * * *"
      },
      "task": {
        "type": "system_alert",
        "description": "Run system health diagnostics",
        "priority": "low"
      }
    },
    {
      "id": "monthly_invoice_reminder",
      "name": "Monthly Invoice Reminder",
      "enabled": true,
      "trigger": {
        "type": "cron",
        "expression": "0 9 1 * *"
      },
      "task": {
        "type": "scheduled_task",
        "description": "Send monthly invoice reminders",
        "priority": "high"
      }
    }
  ]
}
```

---

## SECTION 5: STATE MACHINE

### State Transition Constants

**From `utils/vault.py`:**

```python
FOLDER_NAMES: list[str] = [
    'Inbox',
    'Needs_Action',
    'Plans',
    'Pending_Approval',
    'Approved',
    'In_Progress',
    'Done',
    'Rejected',
    'Logs',
    'Config',
]

STATUS_MAP: dict[str, str] = {
    'Inbox': 'pending',
    'Needs_Action': 'needs_action',
    'Plans': 'planned',
    'Pending_Approval': 'pending_approval',
    'Approved': 'approved',
    'In_Progress': 'in_progress',
    'Done': 'done',
    'Rejected': 'rejected',
}

VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans', 'Rejected'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done', 'Needs_Action'],
    'Done': [],
    'Rejected': [],
}
```

### State Machine Diagram

```
Inbox (pending)
    ↓
Needs_Action (needs_action)
    ↓        ↘
    ↓         ───> Rejected (rejected)
    ↓
Plans (planned)
    ↓
Pending_Approval (pending_approval)
    ↓        ↘
    ↓         ───> Rejected (rejected)
    ↓
Approved (approved)
    ↓
In_Progress (in_progress)
    ↓        ↘
    ↓         ───> Needs_Action (on error)
    ↓
Done (done)
```

### Transition Logic Functions

**Primary transition function:**

```python
def move_task(self, filename: str, from_folder: str, to_folder: str) -> Path:
    """Move a task file between vault folders with state machine validation."""
    # Validate folder names
    if from_folder not in FOLDER_NAMES:
        raise VaultError(f'Invalid source folder: {from_folder!r}')
    if to_folder not in FOLDER_NAMES:
        raise VaultError(f'Invalid destination folder: {to_folder!r}')
    
    # Validate the transition is allowed
    allowed_transitions = VALID_TRANSITIONS.get(from_folder, [])
    if to_folder not in allowed_transitions:
        raise VaultError(
            f'Invalid transition: {from_folder} -> {to_folder} (allowed: {allowed_transitions})'
        )
    
    # Build source path
    source_path = self._vault_path / from_folder / filename
    
    # Check source file exists
    if not source_path.exists():
        raise VaultError(f'Source file does not exist: {source_path}')
    
    # Read file content
    try:
        content = source_path.read_text(encoding='utf-8')
    except Exception as e:
        raise VaultError(f'Failed to read source file {source_path}: {e}') from e
    
    # Update frontmatter status field
    try:
        updated_content = update_frontmatter(content, {'status': STATUS_MAP[to_folder]})
    except Exception as e:
        raise VaultError(f'Failed to update frontmatter for {filename}: {e}') from e
    
    # Build destination path
    dest_path = self._vault_path / to_folder / filename
    
    # Use _atomic_write to write updated content to destination
    try:
        self._atomic_write(dest_path, updated_content)
    except Exception as e:
        raise VaultError(f'Failed to write destination file {dest_path}: {e}') from e
    
    # Delete the source file only after successful write
    try:
        source_path.unlink()
    except Exception as e:
        raise VaultError(f'Failed to delete source file {source_path}: {e}') from e
    
    # Log the transition if log_writer is available
    if self._log_writer:
        try:
            self._log_writer.log_action(
                component='vault',
                action='move_task',
                result='success',
                input_data={
                    'filename': filename,
                    'from_folder': from_folder,
                    'to_folder': to_folder,
                },
                output_data={'new_path': str(dest_path)},
            )
        except Exception as e:
            logger.warning('Failed to log move_task action: %s', e)
    
    logger.info('Moved %s from %s to %s', filename, from_folder, to_folder)
    return dest_path
```

**Orchestrator transition functions:**

```python
def _process_inbox(self) -> int:
    """Move new items from /Inbox to /Needs_Action."""
    files = self._vault_manager.scan_folder('Inbox', sort_by_priority=True)
    count = 0
    for file_path in files[: self._max_items_per_cycle]:
        filename = file_path.name
        try:
            self._vault_manager.move_task(filename, 'Inbox', 'Needs_Action')
            self._logger.info('Moved %s: Inbox → Needs_Action', filename)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_inbox',
                result='success',
                input_data={'file': filename},
                output_data={'destination': 'Needs_Action'},
            )
            count += 1
        except VaultError as e:
            self._logger.error('Failed to move %s to Needs_Action: %s', filename, e)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_inbox',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
    return count

def _process_needs_action(self) -> int:
    """Process items in /Needs_Action via Claude reasoning."""
    files = self._vault_manager.scan_folder('Needs_Action', sort_by_priority=True)
    count = 0
    for file_path in files[: self._max_items_per_cycle]:
        filename = file_path.name
        try:
            content = self._vault_manager.read_task_file(filename, 'Needs_Action')
            metadata, _body = parse_frontmatter(content)
            task_type = metadata.get('type', 'unknown')
            result = self._claude_interface.reason_about_task(content, task_type)
            
            # Write plan file to /Plans
            plan_filename = f'PLAN_{filename}'
            plan_metadata: dict[str, Any] = {
                'type': 'plan',
                'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'status': 'planned',
                'source': 'claude',
                'task_file': filename,
            }
            plan_body = (
                f'### Analysis\n\n{result.analysis}\n\n'
                f'### Priority Assessment\n\n{result.priority_assessment}\n\n'
                f'### Recommended Actions\n\n{result.recommended_actions}\n'
            )
            plan_content = generate_frontmatter(plan_metadata, plan_body)
            self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')
            
            # Create approval requests
            for approval_data in result.approval_requests:
                self._approval_handler.create_approval_request(
                    action_type=approval_data.get('action_type', 'unknown'),
                    task_file=filename,
                    plan_file=plan_filename,
                    description=approval_data.get('description', ''),
                    risk_level=approval_data.get('risk_level', 'medium'),
                )
            
            # Move original task to Plans
            self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')
            
            self._logger.info(
                'Processed %s: created plan + %d approval(s)',
                filename,
                len(result.approval_requests),
            )
            self._log_writer.log_action(
                component='orchestrator',
                action='process_needs_action',
                result='success',
                input_data={'file': filename, 'task_type': task_type},
                output_data={
                    'plan_file': plan_filename,
                    'approval_count': len(result.approval_requests),
                    'duration_ms': result.duration_ms,
                },
            )
            count += 1
        except AIEmployeeError as e:
            self._logger.error('Failed to process %s: %s', filename, e)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_needs_action',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
        except Exception as e:
            self._logger.error('Unexpected error processing %s: %s', filename, e)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_needs_action',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
    return count

def _process_approved(self) -> int:
    """Execute approved actions from /Approved."""
    files = self._vault_manager.scan_folder('Approved')
    count = 0
    for file_path in files:
        filename = file_path.name
        try:
            success = self._action_executor.execute(filename)
            if success:
                count += 1
                self._logger.info('Executed approved action: %s', filename)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_approved',
                    result='success',
                    input_data={'file': filename},
                )
            else:
                self._logger.warning(
                    'Action executor returned failure for %s',
                    filename,
                )
                self._log_writer.log_action(
                    component='orchestrator',
                    action='process_approved',
                    result='failure',
                    input_data={'file': filename},
                    error='Action executor returned False',
                )
        except Exception as e:
            self._logger.error(
                'Failed to execute approved action %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='orchestrator',
                action='process_approved',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
    return count

def _check_expired_approvals(self) -> int:
    """Move expired approval requests to /Rejected."""
    files = self._vault_manager.scan_folder('Pending_Approval')
    count = 0
    for file_path in files:
        filename = file_path.name
        try:
            content = self._vault_manager.read_task_file(
                filename,
                'Pending_Approval',
            )
            metadata, _body = parse_frontmatter(content)
            approval = ApprovalRequest.from_frontmatter(metadata)

            if approval.is_expired():
                # Set rejection reason before moving
                updated_content = update_frontmatter(
                    content,
                    {'rejected_reason': 'expired'},
                )
                self._vault_manager.write_task_file(
                    filename,
                    updated_content,
                    'Pending_Approval',
                )

                # Move to Rejected (move_task updates status to 'rejected')
                self._vault_manager.move_task(
                    filename,
                    'Pending_Approval',
                    'Rejected',
                )

                self._logger.info('Expired approval moved to Rejected: %s', filename)
                self._log_writer.log_action(
                    component='orchestrator',
                    action='expire_approval',
                    result='success',
                    input_data={'file': filename},
                    output_data={'reason': 'expired'},
                )
                count += 1

        except (VaultError, ValueError) as e:
            self._logger.error(
                'Failed to check expiry for %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='orchestrator',
                action='expire_approval',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
    return count

def _recover_in_progress(self) -> int:
    """Recover orphaned files in /In_Progress from a previous crash."""
    files = self._vault_manager.scan_folder('In_Progress')
    if not files:
        return 0

    self._logger.warning(
        'Found %d orphaned file(s) in In_Progress, recovering...',
        len(files),
    )
    count = 0

    for file_path in files:
        filename = file_path.name
        try:
            self._vault_manager.move_task(filename, 'In_Progress', 'Needs_Action')
            self._logger.info('Recovered orphaned file: %s → Needs_Action', filename)
            self._log_writer.log_action(
                component='orchestrator',
                action='recover_in_progress',
                result='success',
                input_data={'file': filename},
                output_data={'destination': 'Needs_Action'},
            )
            count += 1
        except VaultError as e:
            self._logger.error('Failed to recover %s: %s', filename, e)
            self._log_writer.log_action(
                component='orchestrator',
                action='recover_in_progress',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )

    return count
```

---

## SECTION 6: LLM INTEGRATION

**Full file:** `src/ai_employee/reasoning/claude_interface.py`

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
        # Build prompt
        prompt = self._build_prompt(task_type, task_content)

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
            input_data={'task_type': task_type},
            output_data={
                'used_fallback': result.used_fallback,
                'approval_count': len(result.approval_requests),
            },
            duration_ms=duration_ms,
        )

        return result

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
        handbook = self._vault_manager.read_company_handbook()
        goals = self._vault_manager.read_business_goals()
        return build_prompt(task_type, task_content, handbook, goals)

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
            raise ConfigurationError(
                f'LLM CLI not found: {binary_name}. Set LLM_COMMAND env var.'
            )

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
```

---

## SECTION 7: REASONING LOOP

**Full file:** `src/ai_employee/reasoning/skills/researcher.py`

```python
"""Research skill for multi-step information gathering.

This module implements the ResearchSkill class that enables the AI
to perform multi-step research tasks. Each call to `step()` performs
one action (SEARCH, NAVIGATE, or FINISH) and updates the research plan.

The skill does NOT run a loop. The Orchestrator is responsible for
calling `step()` repeatedly until the plan is complete.

Usage:
    >>> from ai_employee.reasoning.skills.researcher import ResearchSkill
    >>> from ai_employee.models.research_plan import ResearchPlan
    >>>
    >>> skill = ResearchSkill(mcp_client, llm_interface)
    >>> plan = ResearchPlan(request='What is SpaceX?')
    >>>
    >>> # Take one step
    >>> plan = skill.step(plan)
    >>> plan.status
    'researching'
    >>>
    >>> # Continue until complete
    >>> while plan.can_continue():
    ...     plan = skill.step(plan)
"""

from __future__ import annotations

import logging
import re
from typing import Any, Protocol

from ai_employee.models.research_plan import ResearchPlan

logger = logging.getLogger(__name__)

# Prompt template for the research LLM
RESEARCH_PROMPT_TEMPLATE = """You are a research assistant. Your job is to gather information to answer a question.

## Question
{request}

## What We Know So Far
{gathered_info}

## Steps Taken
{steps_taken}

## Instructions
Based on what we know, decide the NEXT action. Output EXACTLY ONE of:
- SEARCH "query" - to search for information
- NAVIGATE "url" - to browse a specific URL
- FINISH - if you have enough information to answer

Output ONLY the command, nothing else."""

# Default max characters to include in gathered info summary
MAX_GATHERED_INFO_LENGTH = 3000


class LLMInterface(Protocol):
    """Protocol for LLM interface objects.

    Any object with a `generate(prompt: str) -> str` method
    can be used as the LLM interface.
    """

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM.

        Args:
            prompt: The prompt to send to the LLM.

        Returns:
            The LLM's response text.
        """
        ...


class MCPClientInterface(Protocol):
    """Protocol for MCP client objects.

    Any object with a `call_tool(name, arguments)` method
    can be used as the MCP client interface.
    """

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server.

        Args:
            name: The name of the tool to call.
            arguments: Arguments to pass to the tool.

        Returns:
            The tool's result.
        """
        ...


class ResearchSkill:
    """Skill for performing multi-step research.

    This skill enables the AI to search and browse the web
    to gather information. Each call to `step()` performs
    one action and updates the research plan.

    Attributes:
        mcp_client: Client for calling browser tools.
        llm_interface: Interface for calling the LLM.
        max_gathered_length: Maximum characters to include in gathered info.

    Example:
        >>> skill = ResearchSkill(mcp_client, llm_interface)
        >>> plan = ResearchPlan(request='What is SpaceX?')
        >>> plan = skill.step(plan)
    """

    def __init__(
        self,
        mcp_client: MCPClientInterface,
        llm_interface: LLMInterface,
        max_gathered_length: int = MAX_GATHERED_INFO_LENGTH,
    ) -> None:
        """Initialize the research skill.

        Args:
            mcp_client: Client for calling browser MCP tools.
            llm_interface: Interface for calling the LLM for decisions.
            max_gathered_length: Maximum characters to include in gathered info summary.
        """
        self.mcp_client = mcp_client
        self.llm_interface = llm_interface
        self.max_gathered_length = max_gathered_length

        logger.info('ResearchSkill initialized')

    def step(self, plan: ResearchPlan) -> ResearchPlan:
        """Execute one step of the research plan.

        This method:
        1. Builds a prompt with current plan state
        2. Asks the LLM what to do next
        3. Parses the LLM's decision (SEARCH/NAVIGATE/FINISH)
        4. Executes the action via MCP client
        5. Updates the plan with results

        Args:
            plan: The current research plan state.

        Returns:
            Updated research plan after one step.

        Note:
            This method does NOT loop. The caller (Orchestrator)
            is responsible for calling repeatedly until complete.
        """
        if plan.is_complete():
            logger.info('Research plan already complete')
            return plan

        if not plan.can_continue():
            logger.warning('Research plan reached max steps, marking complete')
            plan.mark_complete()
            return plan

        # 1. Build the prompt
        prompt = self._build_prompt(plan)
        logger.debug('Research prompt: %s', prompt[:200])

        # 2. Get LLM decision
        try:
            response = self.llm_interface.generate(prompt)
            logger.debug('LLM response: %s', response)
        except Exception as e:
            logger.error('LLM call failed: %s', e)
            plan.mark_complete()
            return plan

        # 3. Parse the decision
        action, target = self._parse_response(response)
        logger.info('Research action: %s %s', action, target)

        # 4. Execute the action
        if action == 'SEARCH':
            result = self._execute_search(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
        elif action == 'NAVIGATE':
            result = self._execute_navigate(target)
            plan.add_step(action, target)
            if result:
                plan.add_finding(result)
        elif action == 'FINISH':
            plan.add_step(action, 'Research complete')
            plan.mark_complete()
        else:
            logger.warning('Unknown action: %s, defaulting to FINISH', action)
            plan.mark_complete()

        return plan

    def _build_prompt(self, plan: ResearchPlan) -> str:
        """Build the prompt for the LLM.

        Args:
            plan: The current research plan.

        Returns:
            A formatted prompt string.
        """
        # Format gathered info
        if plan.gathered_info:
            gathered = '\n'.join(f'- {info[:200]}' for info in plan.gathered_info[-5:])
            if len(gathered) > self.max_gathered_length:
                gathered = gathered[:self.max_gathered_length] + '...'
        else:
            gathered = 'Nothing gathered yet.'

        # Format steps taken
        if plan.steps_taken:
            steps = '\n'.join(f'{i+1}. {step}' for i, step in enumerate(plan.steps_taken))
        else:
            steps = 'No steps taken yet.'

        return RESEARCH_PROMPT_TEMPLATE.format(
            request=plan.request,
            gathered_info=gathered,
            steps_taken=steps,
        )

    def _parse_response(self, response: str) -> tuple[str, str]:
        """Parse the LLM response to extract action and target.

        Args:
            response: The LLM's response text.

        Returns:
            Tuple of (action, target). Action is one of SEARCH, NAVIGATE, FINISH.
        """
        response = response.strip()

        # Try to match SEARCH "query"
        search_match = re.match(r'SEARCH\s+["\'](.+?)["\']', response, re.IGNORECASE)
        if search_match:
            return ('SEARCH', search_match.group(1))

        # Try to match NAVIGATE "url"
        navigate_match = re.match(r'NAVIGATE\s+["\'](.+?)["\']', response, re.IGNORECASE)
        if navigate_match:
            return ('NAVIGATE', navigate_match.group(1))

        # Try to match FINISH
        if 'FINISH' in response:
            return ('FINISH', '')

        # Default to search with the response as query
        # Remove any quotes and extra words
        query = response.replace('SEARCH', '').replace('NAVIGATE', '').strip().strip('"\'')
        if query:
            return ('SEARCH', query)

        # Fallback
        return ('FINISH', '')

    def _execute_search(self, query: str) -> str | None:
        """Execute a search via the MCP client.

        Args:
            query: The search query.

        Returns:
            Search results as a string, or None if failed.
        """
        try:
            result = self.mcp_client.call_tool('search', {'query': query})

            # Extract text content
            if 'text' in result:
                import json
                try:
                    data = json.loads(result['text'])
                    if 'results' in data:
                        # Format search results
                        snippets = []
                        for item in data['results'][:3]:
                            snippets.append(f"- {item.get('title', 'Untitled')}: {item.get('snippet', '')[:100]}")
                        return f"Search results for '{query}':\n" + '\n'.join(snippets)
                except json.JSONDecodeError:
                    pass
                return result['text']

            return str(result)

        except Exception as e:
            logger.error('Search failed: %s', e)
            return None

    def _execute_navigate(self, url: str) -> str | None:
        """Execute a navigation via the MCP client.

        Args:
            url: The URL to navigate to.

        Returns:
            Page content as a string, or None if failed.
        """
        try:
            result = self.mcp_client.call_tool('navigate', {'url': url})

            # Extract text content
            if 'text' in result:
                import json
                try:
                    data = json.loads(result['text'])
                    if 'content' in data:
                        title = data.get('title', 'Untitled')
                        content = data['content'][:500]
                        return f"Page: {title}\n\n{content}"
                except json.JSONDecodeError:
                    pass
                return result['text']

            return str(result)

        except Exception as e:
            logger.error('Navigate failed: %s', e)
            return None

    def analyze_state(self, plan: ResearchPlan) -> tuple[str, str]:
        """Analyze the current state and decide next action.

        This is a convenience method that just does the LLM analysis
        without executing the action.

        Args:
            plan: The current research plan.

        Returns:
            Tuple of (action, target) for the recommended next step.
        """
        prompt = self._build_prompt(plan)
        response = self.llm_interface.generate(prompt)
        return self._parse_response(response)

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'ResearchSkill()'
```

---

## SECTION 8: ACTION EXECUTOR

**Full file:** `src/ai_employee/actions/action_executor.py`

```python
"""Action executor for processing approved actions.

This module provides the ActionExecutor class that processes
approved actions by moving them through the execution pipeline.

Bronze Tier Behavior:
    In the Bronze tier, the executor performs "dry execution" —
    it logs what would be done but does not perform any real
    external actions. This provides a complete pipeline for
    testing the full approval → execution flow.

Silver Tier Behavior:
    When DRY_RUN=false, the executor uses MCP (Model Context Protocol)
    clients to perform real external actions (email, LinkedIn, etc.).
    When DRY_RUN=true, it logs actions without executing them.

Execution Pipeline:
    /Approved → read & parse → /In_Progress → execute → /Done

    On error: file stays in /In_Progress

Logging:
    Every step is logged via LogWriter for full audit trail:
    - move_to_in_progress
    - dry_execute (or execute in Silver)
    - move_to_done
    - Any errors

Usage:
    >>> from ai_employee.actions.action_executor import ActionExecutor
    >>>
    >>> executor = ActionExecutor(vault_manager, log_writer)
    >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
    >>> # If DRY_RUN=true: Logs: [DRY EXECUTION] Would execute: send_email
    >>> # If DRY_RUN=false: Calls MCP server to send email
    >>> # Moves: /Approved → /In_Progress → /Done
"""

from __future__ import annotations

import logging
import os
import sys
from typing import TYPE_CHECKING, Any

from ai_employee.exceptions import ActionError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.markdown import parse_frontmatter

if TYPE_CHECKING:
    from ai_employee.mcp.client import MCPClient
    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ActionExecutor:
    """Processes approved actions by executing them.

    In Bronze/Silver tiers, this executor can perform dry execution or
    real execution depending on the DRY_RUN environment variable:
    - DRY_RUN=true (default): Logs what would be done without executing
    - DRY_RUN=false: Uses MCP clients to perform real external actions

    Execution Pipeline:
    1. Read approval file from /Approved
    2. Parse frontmatter to get action details
    3. Move file to /In_Progress
    4. Call _execute_action() — dry or real depending on DRY_RUN
    5. Move file to /Done
    6. Log completion

    Error Handling:
    - If the approval file can't be read or parsed → return False, log error
    - If _execute_action() fails → file stays in /In_Progress, log error
    - If file moves fail → log error, return False

    Supported Action Types (Silver):
    - send_email: Uses Email MCP server
    - linkedin_post: Uses LinkedIn MCP server
    - Other types: Fall back to dry execution

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _dry_run: Whether to perform dry execution only.
        _mcp_clients: Cache of MCP client instances.

    Example:
        >>> executor = ActionExecutor(vault_manager, log_writer)
        >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
        >>> # DRY_RUN=true: logs "[DRY EXECUTION] Would execute: send_email"
        >>> # DRY_RUN=false: calls MCP server to send email
        >>> # Moves file: /Approved → /In_Progress → /Done
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        dry_run: bool | None = None,
    ) -> None:
        """Initialize the ActionExecutor.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            dry_run: Override DRY_RUN env var. If None, reads from environment.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._logger = logging.getLogger('action_executor')

        # Determine dry_run mode
        if dry_run is None:
            self._dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        else:
            self._dry_run = dry_run

        # MCP client cache
        self._mcp_clients: dict[str, MCPClient] = {}

        self._logger.info('ActionExecutor initialized (dry_run=%s)', self._dry_run)

    def execute(self, filename: str) -> bool:
        """Execute an approved action.

        Reads the approval file from /Approved, moves it through the
        execution pipeline (/In_Progress → /Done), and logs all steps.

        Args:
            filename: Name of the approval file in /Approved
                (e.g., 'APPROVAL_REQUEST_send_email_20260107.md').

        Returns:
            True if execution succeeded, False on any error.
        """
        self._logger.info('Executing approved action: %s', filename)

        # 1. Read and parse the approval file
        try:
            approval = self._read_approval(filename)
        except (VaultError, ValueError) as e:
            self._logger.error(
                'Failed to read approval file %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='execute',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        # 2. Move to In_Progress
        try:
            self._vault_manager.move_task(filename, 'Approved', 'In_Progress')
        except VaultError as e:
            self._logger.error(
                'Failed to move %s to In_Progress: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='move_to_in_progress',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        self._log_writer.log_action(
            component='action_executor',
            action='move_to_in_progress',
            result='success',
            input_data={'file': filename},
            output_data={'action_type': approval.action_type},
        )

        # 3. Execute the action
        try:
            success = self._execute_action(approval)
        except Exception as e:
            self._logger.error(
                'Action execution failed for %s: %s',
                filename,
                e,
            )
            self._log_writer.log_action(
                component='action_executor',
                action='execute_action',
                result='failure',
                input_data={
                    'file': filename,
                    'action_type': approval.action_type,
                },
                error=str(e),
            )
            # File stays in In_Progress on failure
            return False

        if not success:
            self._logger.error('Action returned failure for %s', filename)
            self._log_writer.log_action(
                component='action_executor',
                action='execute_action',
                result='failure',
                input_data={
                    'file': filename,
                    'action_type': approval.action_type,
                },
                error='Action returned False',
            )
            return False

        # 4. Move to Done
        try:
            self._vault_manager.move_task(filename, 'In_Progress', 'Done')
        except VaultError as e:
            self._logger.error('Failed to move %s to Done: %s', filename, e)
            self._log_writer.log_action(
                component='action_executor',
                action='move_to_done',
                result='failure',
                input_data={'file': filename},
                error=str(e),
            )
            return False

        # 5. Log completion
        self._logger.info(
            'Action completed: %s (%s)',
            filename,
            approval.action_type,
        )
        self._log_writer.log_action(
            component='action_executor',
            action='execute',
            result='success',
            input_data={
                'file': filename,
                'action_type': approval.action_type,
            },
            output_data={
                'description': approval.description,
                'risk_level': approval.risk_level,
            },
        )

        return True

    def _execute_action(self, approval: ApprovalRequest) -> bool:
        """Execute the approved action.

        Silver tier: Checks DRY_RUN environment variable:
        - If true: Logs what would be done (dry execution)
        - If false: Calls appropriate MCP server for real execution

        Supported action types for real execution:
        - send_email: Uses Email MCP server (send_email tool)
        - linkedin_post: Uses LinkedIn MCP server (post_update tool)

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            True if execution succeeded, False if it failed.
        """
        if self._dry_run:
            return self._dry_execute(approval)
        else:
            return self._real_execute(approval)

    def _dry_execute(self, approval: ApprovalRequest) -> bool:
        """Perform dry execution - log what would be done.

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            Always True (dry execution cannot fail).
        """
        self._logger.info(
            '[DRY EXECUTION] Would execute: %s — %s',
            approval.action_type,
            approval.description,
        )

        if approval.proposed_action:
            for key, value in approval.proposed_action.items():
                self._logger.info(
                    '[DRY EXECUTION]   %s: %s',
                    key,
                    value,
                )

        self._log_writer.log_action(
            component='action_executor',
            action='dry_execute',
            result='success',
            input_data={
                'action_type': approval.action_type,
                'description': approval.description,
                'risk_level': approval.risk_level,
            },
            output_data={
                'proposed_action': approval.proposed_action or {},
            },
            dry_run=True,
        )

        return True

    def _real_execute(self, approval: ApprovalRequest) -> bool:
        """Perform real execution via MCP servers.

        Routes to the appropriate MCP server based on action_type:
        - send_email → Email MCP server
        - linkedin_post → LinkedIn MCP server
        - Other → Fall back to dry execution with warning

        Args:
            approval: The parsed ApprovalRequest with action details.

        Returns:
            True if execution succeeded, False if it failed.

        Raises:
            ActionError: If MCP execution fails.
        """
        action_type = approval.action_type
        proposed_action = approval.proposed_action or {}

        self._logger.info(
            '[REAL EXECUTION] Executing: %s — %s',
            action_type,
            approval.description,
        )

        try:
            if action_type == 'send_email':
                result = self._execute_send_email(proposed_action)
            elif action_type == 'linkedin_post':
                result = self._execute_linkedin_post(proposed_action)
            else:
                # Unknown action type - fall back to dry execution
                self._logger.warning(
                    'Unknown action type %s, falling back to dry execution',
                    action_type,
                )
                return self._dry_execute(approval)

            self._log_writer.log_action(
                component='action_executor',
                action='real_execute',
                result='success',
                input_data={
                    'action_type': action_type,
                    'description': approval.description,
                },
                output_data=result,
                dry_run=False,
            )

            return True

        except ActionError as e:
            self._logger.error('MCP execution failed: %s', e)
            self._log_writer.log_action(
                component='action_executor',
                action='real_execute',
                result='failure',
                input_data={'action_type': action_type},
                error=str(e),
            )
            raise

    def _execute_send_email(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute send_email action via Email MCP server.

        Args:
            proposed_action: Dict with 'to', 'subject', 'body', optionally 'cc'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the email send fails.
        """
        # Import MCPClient here to avoid circular imports

        # Get or create email MCP client
        client = self._get_mcp_client('email')

        # Extract arguments
        to = proposed_action.get('to', '')
        subject = proposed_action.get('subject', '')
        body = proposed_action.get('body', '')
        cc = proposed_action.get('cc')

        if not to or not subject or not body:
            raise ActionError('send_email requires to, subject, and body')

        # Call the send_email tool
        arguments = {'to': to, 'subject': subject, 'body': body}
        if cc:
            arguments['cc'] = cc

        result = client.call_tool('send_email', arguments)

        self._logger.info('Email sent to: %s', to)
        return result

    def _execute_linkedin_post(self, proposed_action: dict[str, Any]) -> dict[str, Any]:
        """Execute linkedin_post action via LinkedIn MCP server.

        Args:
            proposed_action: Dict with 'content', optionally 'visibility'.

        Returns:
            Result dict from the MCP server.

        Raises:
            ActionError: If the post fails.
        """
        # Import MCPClient here to avoid circular imports

        # Get or create LinkedIn MCP client
        client = self._get_mcp_client('linkedin')

        # Extract arguments
        content = proposed_action.get('content', '')
        visibility = proposed_action.get('visibility', 'PUBLIC')

        if not content:
            raise ActionError('linkedin_post requires content')

        # Call the post_update tool
        arguments = {'content': content, 'visibility': visibility}

        result = client.call_tool('post_update', arguments)

        self._logger.info('LinkedIn post created')
        return result

    def _get_mcp_client(self, server_type: str) -> MCPClient:
        """Get or create an MCP client for the given server type.

        Args:
            server_type: 'email' or 'linkedin'.

        Returns:
            MCPClient instance.

        Raises:
            ActionError: If the server type is unknown.
        """
        from ai_employee.mcp.client import MCPClient

        if server_type in self._mcp_clients:
            return self._mcp_clients[server_type]

        # Determine server command
        if server_type == 'email':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.email_server']
        elif server_type == 'linkedin':
            command = [sys.executable, '-m', 'ai_employee.mcp.servers.linkedin_server']
        else:
            raise ActionError(f'Unknown MCP server type: {server_type}')

        # Create and cache client
        client = MCPClient(command)
        self._mcp_clients[server_type] = client

        # Initialize the connection
        client.initialize()

        return client

    def shutdown(self) -> None:
        """Shutdown all MCP clients."""
        for server_type, client in self._mcp_clients.items():
            try:
                client.shutdown()
                self._logger.info('Shutdown MCP client: %s', server_type)
            except Exception as e:
                self._logger.warning('Failed to shutdown MCP client %s: %s', server_type, e)

        self._mcp_clients.clear()

    def _read_approval(self, filename: str) -> ApprovalRequest:
        """Read and parse an approval file from /Approved.

        Args:
            filename: Name of the file in /Approved.

        Returns:
            Parsed ApprovalRequest instance.

        Raises:
            VaultError: If the file cannot be read.
            ValueError: If the frontmatter is missing required fields.
        """
        content = self._vault_manager.read_task_file(filename, 'Approved')
        metadata, _ = parse_frontmatter(content)
        return ApprovalRequest.from_frontmatter(metadata)
```

---

## SECTION 9: WATCHER PATTERN

**Full file:** `src/ai_employee/watchers/base_watcher.py`

```python
"""Abstract base class for event watchers.

This module defines BaseWatcher — the abstract base class that all
watchers in the AI Employee system inherit from. It provides a
common run loop with error handling, graceful shutdown, and system
alert creation.

Watchers are long-running components that detect external events
and create task files in the vault for the orchestrator to process.

Watcher Hierarchy:
    BaseWatcher (ABC)
    ├── GmailWatcher       — Polls Gmail for new emails
    └── FilesystemWatcher  — Watches drop folder for new files

Error Handling:
    - TransientError: Log and retry next cycle
    - AuthenticationError: Create system alert, continue
    - Other exceptions: Create system alert, continue

Usage:
    >>> class MyWatcher(BaseWatcher):
    ...     def check_for_updates(self) -> list[Any]:
    ...         return []
    ...     def create_action_file(self, item: Any) -> Path:
    ...         return Path('task.md')
    ...
    >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
    >>> watcher.run()  # Blocks until stop() called
"""

import logging
import time
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_employee.exceptions import AuthenticationError, TransientError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


class BaseWatcher(ABC):
    """Abstract base class for all event watchers.

    Watchers are long-running components that detect external events
    (new emails, dropped files, etc.) and create task files in the
    vault for the orchestrator to process.

    The base class provides:
    - A run loop with configurable check interval
    - Error handling for transient, authentication, and unexpected errors
    - Graceful shutdown via stop()
    - System alert creation for critical errors
    - Interruptible sleep to allow fast shutdown

    Subclasses must implement:
    - check_for_updates(): Detect new items to process
    - create_action_file(): Create a vault task file from a detected item

    Error Handling Strategy:
    - TransientError: Log warning, continue to next cycle (will retry)
    - AuthenticationError: Create system alert, continue (needs human fix)
    - Any other Exception: Log error, create system alert, continue

    The watcher never crashes — it logs errors and keeps running.
    Only stop() or a KeyboardInterrupt will terminate the loop.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _check_interval: Seconds between checks.
        _running: Whether the run loop is active.
        _component_name: Name of this watcher for logging.

    Example:
        >>> class MyWatcher(BaseWatcher):
        ...     def check_for_updates(self) -> list[dict]:
        ...         return [{'id': '1', 'data': 'test'}]
        ...     def create_action_file(self, item: dict) -> Path:
        ...         return self._vault_manager.write_task_file(...)
        ...
        >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
        >>> watcher.run()  # Blocks until stop() is called
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 120,
        component_name: str = 'watcher',
    ) -> None:
        """Initialize the BaseWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between update checks. Defaults to 120.
            component_name: Name used in log entries. Defaults to 'watcher'.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._check_interval = check_interval
        self._component_name = component_name
        self._running: bool = False
        self._logger = logging.getLogger(component_name)

    @abstractmethod
    def check_for_updates(self) -> list[Any]:
        """Check for new items to process.

        Subclasses implement this to poll their data source
        (Gmail API, filesystem, etc.) for new items.

        Returns:
            List of new items found. Each item will be passed
            to create_action_file(). Empty list if no new items.
        """

    @abstractmethod
    def create_action_file(self, item: Any) -> Path:
        """Create a task file in the vault for a detected item.

        Subclasses implement this to generate a properly formatted
        Markdown file with frontmatter and write it to the vault.

        Args:
            item: A single item from check_for_updates().

        Returns:
            Path to the created task file.
        """

    def run(self) -> None:
        """Start the watcher's main run loop.

        Runs continuously until stop() is called. Each cycle:
        1. Calls check_for_updates() to find new items
        2. Calls create_action_file() for each item
        3. Logs results
        4. Sleeps for check_interval seconds (interruptible)

        Error handling:
        - TransientError: Logs warning, continues to next cycle
        - AuthenticationError: Creates system alert, continues
        - Other exceptions: Logs error, creates system alert, continues

        The loop never crashes — only stop() or KeyboardInterrupt exits.
        """
        self._running = True
        self._logger.info(
            'Starting %s (interval: %ds)',
            self._component_name,
            self._check_interval,
        )

        while self._running:
            try:
                # 1. Check for updates
                items = self.check_for_updates()

                # 2. Process each item
                for item in items:
                    try:
                        filepath = self.create_action_file(item)
                        self._logger.info('Created action file: %s', filepath.name)
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='success',
                            output_data={'file': str(filepath.name)},
                        )
                    except Exception as e:
                        self._logger.error(
                            'Failed to create action file: %s',
                            e,
                        )
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='failure',
                            error=str(e),
                        )

                # 3. Log cycle result
                if items:
                    self._logger.info(
                        '%s found %d new item(s)',
                        self._component_name,
                        len(items),
                    )

            except TransientError as e:
                self._logger.warning('Transient error (will retry): %s', e)
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='retry',
                    error=str(e),
                )

            except AuthenticationError as e:
                self._logger.error('Authentication error: %s', e)
                self._create_system_alert(
                    title=f'Authentication Error: {self._component_name}',
                    description=str(e),
                    priority='critical',
                )
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='failure',
                    error=str(e),
                )

            except Exception as e:
                self._logger.error('Unexpected error: %s', e)
                self._create_system_alert(
                    title=f'Error in {self._component_name}',
                    description=str(e),
                    priority='high',
                )
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='failure',
                    error=str(e),
                )

            # 4. Sleep (interruptible)
            if self._running:
                self._sleep_interruptible(self._check_interval)

        self._logger.info('%s stopped', self._component_name)

    def stop(self) -> None:
        """Stop the watcher's run loop.

        Sets _running to False, which causes the run loop to exit
        after the current cycle completes or the sleep is interrupted.
        This method is thread-safe and can be called from another thread.
        """
        self._logger.info('Stopping %s...', self._component_name)
        self._running = False

    @property
    def is_running(self) -> bool:
        """Whether the watcher's run loop is currently active.

        Returns:
            True if the watcher is running, False otherwise.
        """
        return self._running

    def _sleep_interruptible(self, seconds: int) -> None:
        """Sleep for the given duration, checking _running periodically.

        Instead of sleeping for the full duration in one call, sleeps
        in small increments (1 second) and checks _running between each.
        This allows the watcher to respond to stop() within ~1 second
        instead of waiting for the full check_interval.

        Args:
            seconds: Total seconds to sleep.
        """
        for _ in range(seconds):
            if not self._running:
                break
            time.sleep(1)

    def _create_system_alert(
        self,
        title: str,
        description: str,
        priority: str = 'high',
    ) -> Path | None:
        """Create a system alert file in the Needs_Action folder.

        System alerts notify the human operator of critical issues
        that require intervention (auth failures, repeated errors, etc.).

        Args:
            title: Alert title for the filename and heading.
            description: Detailed description of the issue.
            priority: Alert priority level. Defaults to 'high'.

        Returns:
            Path to the created alert file, or None if creation failed.
        """
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
        filename = f'ALERT_{self._component_name}_{timestamp}.md'

        metadata = {
            'type': 'system_alert',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'needs_action',
            'priority': priority,
            'source': self._component_name,
            'subject': title,
        }

        body = (
            f'# System Alert: {title}\n'
            '\n'
            f'**Component:** {self._component_name}\n'
            f'**Time:** {metadata["created"]}\n'
            f'**Priority:** {priority}\n'
            '\n'
            '## Description\n'
            '\n'
            f'{description}\n'
            '\n'
            '## Suggested Actions\n'
            '\n'
            '- [ ] Investigate the issue\n'
            '- [ ] Check system logs for details\n'
            '- [ ] Resolve and move this file to Done\n'
        )

        content = generate_frontmatter(metadata, body)

        try:
            filepath = self._vault_manager.write_task_file(
                filename,
                content,
                'Needs_Action',
            )
            self._logger.info('Created system alert: %s', filename)
            return filepath
        except Exception as e:
            self._logger.error('Failed to create system alert: %s', e)
            return None
```

### Watcher Registration in __main__.py

**From `__main__.py`:**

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
                    'Dashboard refresh failed: %s',
                    e,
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

    # FilesystemWatcher thread (optional, only if drop_folder configured)
    fs_watcher = components.get('filesystem_watcher')
    if fs_watcher is not None:
        fs_thread = threading.Thread(
            target=fs_watcher.run,
            name='filesystem_watcher',
            daemon=True,
        )
        fs_thread.start()
        threads.append(fs_thread)
        logger.info(
            'FilesystemWatcher started (drop folder: %s)',
            config.get('drop_folder'),
        )

    return threads
```

---

## SECTION 10: TEST PATTERNS

### Integration Test Example: Gold Tier Research

**File:** `tests/integration/test_gold_research.py` (excerpt)

```python
"""Gold tier integration test for the Research workflow.

This test verifies the complete Gold tier research pipeline:
1. REQUEST_research_*.md in /Inbox triggers plan creation
2. Research plan is created in /Plans
3. Each cycle steps the plan (Search -> Navigate -> Finish)
4. When complete, REPORT_*.md is generated in /Done

The test uses mocked LLM and MCP clients to avoid real external calls.
"""

class MockLLMInterface:
    """Mock LLM that simulates a research workflow."""

    def __init__(self, responses: list[str]) -> None:
        """Initialize with a list of responses.

        Args:
            responses: List of responses to return in order.
        """
        self.responses = responses
        self.call_count = 0

    def generate(self, prompt: str) -> str:
        """Return the next response in the sequence.

        Args:
            prompt: The prompt (ignored).

        Returns:
            The next response from the list.
        """
        if self.call_count < len(self.responses):
            response = self.responses[self.call_count]
            self.call_count += 1
            return response
        return 'FINISH'


class TestGoldResearch:
    """Integration tests for the Gold tier research pipeline."""

    @pytest.fixture
    def vault_manager(self, tmp_path: Path) -> VaultManager:
        """Create a VaultManager with a temporary vault."""
        vm = VaultManager(vault_path=tmp_path)
        vm.create_structure()
        # Create Done/plans subfolder for archiving
        (tmp_path / 'Done' / 'plans').mkdir(parents=True, exist_ok=True)
        return vm

    @pytest.fixture
    def log_writer(self, vault_manager: VaultManager) -> LogWriter:
        """Create a LogWriter for the vault."""
        return LogWriter(vault_manager.vault_path)

    @pytest.fixture
    def mock_claude(self) -> ClaudeInterface:
        """Create a mocked ClaudeInterface."""
        mock = MagicMock(spec=ClaudeInterface)
        mock.reason_about_task.return_value = ReasoningResult(
            analysis='Test analysis',
            priority_assessment='medium',
            recommended_actions='Test action',
            approval_requests=[],
            duration_ms=100,
        )
        return mock

    @pytest.fixture
    def mock_mcp_client(self) -> Mock:
        """Create a mocked MCP client for research tools."""
        mock = Mock()
        mock.call_tool.return_value = {
            'text': '{"results": [{"title": "Mars Weather", "snippet": "Cold and dusty"}]}',
        }
        return mock

    def test_research_handler_creates_plan_from_request(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that research requests create plans."""
        # Create mock LLM
        mock_llm = MockLLMInterface(['FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a research request
        request_content = generate_frontmatter(
            {'type': 'research', 'created': '2026-01-07T10:00:00Z', 'status': 'pending'},
            '# Research Request\n\n## Question\n\nWhat is the weather on Mars?\n',
        )
        vault_manager.write_task_file('REQUEST_research_mars.md', request_content, 'Inbox')

        # Process inbox
        count = handler.process_inbox()

        assert count == 1

        # Verify plan was created
        plan_files = list(vault_manager.scan_folder('Plans'))
        plan_names = [f.name for f in plan_files]
        assert any('RESEARCH_PLAN_mars' in name for name in plan_names)

    def test_research_handler_steps_plan(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that process_active_plans steps each plan."""
        # Create mock LLM that does SEARCH then FINISH
        mock_llm = MockLLMInterface(['SEARCH "Mars weather"', 'FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a plan directly
        plan = ResearchPlan(
            request='What is the weather on Mars?',
            status='researching',
            plan_id='mars',
        )
        vault_manager.write_task_file('RESEARCH_PLAN_mars.md', plan.to_markdown(), 'Plans')

        # Step the plan
        count = handler.process_active_plans()

        assert count == 1

        # Verify plan was updated
        content = vault_manager.read_task_file('RESEARCH_PLAN_mars.md', 'Plans')
        updated_plan = ResearchPlan.from_markdown(content)

        assert len(updated_plan.steps_taken) == 1
        assert 'SEARCH' in updated_plan.steps_taken[0]

    def test_research_handler_generates_report(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
    ) -> None:
        """Test that completed plans generate reports."""
        # Create mock LLM that finishes immediately
        mock_llm = MockLLMInterface(['FINISH'])

        # Create research skill
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )

        # Create handler
        handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create a plan that's one step away from complete
        plan = ResearchPlan(
            request='What is the weather on Mars?',
            status='researching',
            plan_id='mars',
        )
        plan.add_step('SEARCH', 'Mars weather')
        plan.add_finding('Mars is cold and dusty with temperatures around -60°C.')
        vault_manager.write_task_file('RESEARCH_PLAN_mars.md', plan.to_markdown(), 'Plans')

        # Step the plan (should finish and generate report)
        count = handler.process_active_plans()

        assert count == 1

        # Verify report was created in Done
        done_files = list(vault_manager.scan_folder('Done'))
        report_names = [f.name for f in done_files]
        assert any('REPORT_mars' in name for name in report_names)

        # Verify plan was archived
        archived_plans = list((vault_manager.vault_path / 'Done' / 'plans').glob('*.md'))
        assert any('RESEARCH_PLAN_mars' in p.name for p in archived_plans)

    def test_full_research_workflow_2_steps(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        mock_mcp_client: Mock,
        mock_claude: ClaudeInterface,
    ) -> None:
        """Test the full research workflow with 2 steps (Search -> Finish).

        This test simulates:
        1. Drop REQUEST_research_mars.md in Inbox
        2. First cycle: Creates plan AND performs SEARCH
        3. Second cycle: Performs FINISH and generates report
        """
        # Create mock LLM that does SEARCH then FINISH
        mock_llm = MockLLMInterface(['SEARCH "Mars weather"', 'FINISH'])

        # Create research skill and handler
        skill = ResearchSkill(
            mcp_client=mock_mcp_client,
            llm_interface=mock_llm,
        )
        research_handler = ResearchHandler(
            vault_manager=vault_manager,
            research_skill=skill,
            log_writer=log_writer,
        )

        # Create orchestrator components
        approval_handler = ApprovalHandler(vault_manager, log_writer)
        action_executor = ActionExecutor(vault_manager, log_writer)

        orchestrator = Orchestrator(
            vault_manager=vault_manager,
            log_writer=log_writer,
            claude_interface=mock_claude,
            approval_handler=approval_handler,
            action_executor=action_executor,
            research_handler=research_handler,
        )

        # Step 1: Create research request in Inbox
        request_content = generate_frontmatter(
            {'type': 'research', 'created': '2026-01-07T10:00:00Z', 'status': 'pending'},
            '# Research Request\n\n## Question\n\nWhat is the weather on Mars?\n',
        )
        vault_manager.write_task_file('REQUEST_research_mars.md', request_content, 'Inbox')

        # Step 2: Run first cycle - creates plan AND performs SEARCH
        results = orchestrator.run_single_cycle()

        # Both research_inbox and research_plans run in the same cycle
        assert results.get('research_inbox', 0) == 1
        assert results.get('research_plans', 0) == 1

        # Verify plan exists and has one step (SEARCH)
        content = vault_manager.read_task_file('RESEARCH_PLAN_mars.md', 'Plans')
        plan = ResearchPlan.from_markdown(content)
        assert len(plan.steps_taken) == 1
        assert 'SEARCH' in plan.steps_taken[0]

        # Step 3: Run second cycle - performs FINISH and generates report
        results = orchestrator.run_single_cycle()

        assert results.get('research_plans', 0) == 1

        # Verify report was created
        done_files = list(vault_manager.scan_folder('Done'))
        report_names = [f.name for f in done_files]
        assert any('REPORT_mars' in name for name in report_names)

        # Verify plan is archived
        archived_plans = list((vault_manager.vault_path / 'Done' / 'plans').glob('*.md'))
        assert len(archived_plans) > 0

        # Cleanup
        action_executor.shutdown()
```

### Unit Test Example: VaultManager

**File:** `tests/unit/test_vault.py` (excerpt)

```python
"""Tests for VaultManager module."""

from pathlib import Path

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import (
    FOLDER_NAMES,
    STATUS_MAP,
    VALID_TRANSITIONS,
    VaultManager,
)


def _make_task_content(
    status: str = 'pending',
    priority: str = 'medium',
    task_type: str = 'email',
) -> str:
    """Create task file content with valid frontmatter for testing."""
    metadata = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': status,
        'priority': priority,
        'source': 'test',
    }
    return generate_frontmatter(metadata, '# Test Task\n\nTest content.\n')


class TestVaultManagerInit:
    """Tests for VaultManager initialization."""

    def test_vault_path_is_resolved(self, tmp_path: Path) -> None:
        """Test that vault_path is resolved to absolute."""
        relative_path = Path('relative/path')
        vault = VaultManager(vault_path=relative_path)
        # Should be resolved to absolute path
        assert vault.vault_path.is_absolute()
        assert vault.vault_path.name == 'path'

    def test_vault_path_property(self, tmp_path: Path) -> None:
        """Test vault_path property returns correct path."""
        vault = VaultManager(vault_path=tmp_path)
        assert vault.vault_path == tmp_path.resolve()


class TestMoveTask:
    """Tests for move_task method."""

    def test_valid_transition_moves_file(self, tmp_path: Path) -> None:
        """Test that file moves from source to destination."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        source_path = vault.write_task_file('test.md', content, 'Inbox')

        new_path = vault.move_task('test.md', 'Inbox', 'Needs_Action')

        # Check file exists in destination
        assert new_path.exists()
        assert new_path.name == 'test.md'
        assert new_path.parent.name == 'Needs_Action'

        # Check file no longer exists in source
        assert not source_path.exists()

    def test_valid_transition_updates_frontmatter_status(self, tmp_path: Path) -> None:
        """Test that frontmatter status is updated to match destination."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content(status='pending')
        vault.write_task_file('test.md', content, 'Inbox')

        vault.move_task('test.md', 'Inbox', 'Needs_Action')

        # Read the moved file and check status
        moved_content = vault.read_task_file('test.md', 'Needs_Action')
        from ai_employee.utils.markdown import parse_frontmatter

        metadata, _ = parse_frontmatter(moved_content)
        assert metadata['status'] == 'needs_action'

    def test_invalid_transition_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that invalid transition raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        vault.write_task_file('test.md', content, 'Inbox')

        # Try to move directly from Inbox to Approved (not allowed)
        with pytest.raises(VaultError, match='Invalid transition: Inbox -> Approved'):
            vault.move_task('test.md', 'Inbox', 'Approved')

    def test_file_not_found_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that missing source file raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        with pytest.raises(VaultError, match='Source file does not exist'):
            vault.move_task('nonexistent.md', 'Inbox', 'Needs_Action')


class TestScanFolder:
    """Tests for scan_folder method."""

    def test_returns_md_files_only(self, tmp_path: Path) -> None:
        """Test that only .md files are returned."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create .md and non-.md files
        (tmp_path / 'Inbox' / 'test.md').write_text('# Test\n', encoding='utf-8')
        (tmp_path / 'Inbox' / 'test.txt').write_text('Test', encoding='utf-8')
        (tmp_path / 'Inbox' / 'test.py').write_text('print("test")', encoding='utf-8')

        files = vault.scan_folder('Inbox')

        assert len(files) == 1
        assert files[0].name == 'test.md'

    def test_sorted_by_priority(self, tmp_path: Path) -> None:
        """Test that files are sorted by priority field (critical first)."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create files with different priorities
        critical_content = _make_task_content(priority='critical')
        high_content = _make_task_content(priority='high')
        low_content = _make_task_content(priority='low')
        medium_content = _make_task_content(priority='medium')

        vault.write_task_file('low.md', low_content, 'Inbox')
        vault.write_task_file('critical.md', critical_content, 'Inbox')
        vault.write_task_file('medium.md', medium_content, 'Inbox')
        vault.write_task_file('high.md', high_content, 'Inbox')

        files = vault.scan_folder('Inbox', sort_by_priority=True)

        assert len(files) == 4
        assert files[0].name == 'critical.md'  # critical (0)
        assert files[1].name == 'high.md'  # high (1)
        assert files[2].name == 'medium.md'  # medium (2)
        assert files[3].name == 'low.md'  # low (3)
```

---

## SECTION 11: .env AND CONFIG

### .env.example

```bash
# AI Employee Configuration
# Copy this file to .env and fill in your values

# =============================================================================
# REQUIRED: Vault Configuration
# =============================================================================

# Absolute path to your Obsidian vault directory
VAULT_PATH=/path/to/your/vault

# =============================================================================
# OPTIONAL: LLM Configuration
# =============================================================================

# LLM CLI command for reasoning (prompt is appended as last argument)
# Default: claude -p
# Example for iFlow: LLM_COMMAND="iflow run -m glm-5 -p"
LLM_COMMAND=claude -p

# =============================================================================
# REQUIRED: Gmail API Credentials
# Obtain from: https://console.cloud.google.com/
# =============================================================================

GMAIL_CLIENT_ID=your_client_id_here
GMAIL_CLIENT_SECRET=your_client_secret_here
GMAIL_REFRESH_TOKEN=your_refresh_token_here

# =============================================================================
# OPTIONAL: Operation Mode
# =============================================================================

# Safety mode - when true, no external actions are executed
# Default: true (safe mode)
DRY_RUN=true

# Logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL
# Default: INFO
LOG_LEVEL=INFO

# =============================================================================
# OPTIONAL: Rate Limiting
# =============================================================================

# Maximum actions per hour per action type
# Default: 10
MAX_ACTIONS_PER_HOUR=10

# =============================================================================
# OPTIONAL: File Monitoring
# =============================================================================

# Path to the drop folder for file monitoring
# Default: ~/AI_Employee_Drop
DROP_FOLDER=~/AI_Employee_Drop
```

### DRY_RUN Effect

**From `utils/security.py`:**

```python
def is_dry_run() -> bool:
    """Check if the system is in dry run mode.

    Dry run mode means:
    - No external actions are executed
    - All actions are logged as "would do X"
    - Safe for testing without side effects

    Returns:
        True if DRY_RUN environment variable is set to 'true'.
    """
    return os.environ.get('DRY_RUN', 'true').lower() == 'true'
```

**Usage in ActionExecutor:**

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
    dry_run: bool | None = None,
) -> None:
    """Initialize the ActionExecutor."""
    self._vault_manager = vault_manager
    self._log_writer = log_writer
    self._logger = logging.getLogger('action_executor')

    # Determine dry_run mode
    if dry_run is None:
        self._dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
    else:
        self._dry_run = dry_run
```

**Effect:**
- When `DRY_RUN=true` (default): Actions are logged but not executed
- When `DRY_RUN=false`: Real MCP server calls are made for external actions

---

## SECTION 12: ENTRY POINT

**Full file:** `src/ai_employee/__main__.py`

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
from ai_employee.orchestrator.research_handler import ResearchHandler
from ai_employee.orchestrator.shutdown import ShutdownHandler
from ai_employee.orchestrator.watchdog import Watchdog
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.reasoning.skills.researcher import ResearchSkill
from ai_employee.utils.logging_config import LogWriter, setup_logging
from ai_employee.utils.security import is_dry_run
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.filesystem_watcher import FilesystemWatcher


def main() -> int:
    """Start the Personal AI Employee system.

    Initializes all components, starts processing threads,
    and enters the watchdog monitoring loop. Returns exit
    code 0 on clean shutdown, 1 on error.

    Returns:
        Exit code: 0 for success, 1 for error.
    """
    logger = logging.getLogger('ai_employee')
    components: dict[str, Any] = {}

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
            vault_manager,
            log_writer,
            claude_interface,
            config,
        )
        logger.info('All components initialized')

        # 7. Register signal handlers
        _register_signal_handlers(components)

        # 8. Start threads
        _start_threads(components, config)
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
    # Try to load dotenv
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    vault_path = os.environ.get('VAULT_PATH')
    if not vault_path:
        raise ConfigurationError(
            'VAULT_PATH environment variable is not set. Set it to your Obsidian vault path.'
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
    approval_handler = ApprovalHandler(vault_manager, log_writer)
    action_executor = ActionExecutor(vault_manager, log_writer)

    # Create research skill (requires MCP client and LLM interface)
    research_skill = ResearchSkill(
        mcp_client=action_executor,  # ActionExecutor has call_tool method
        llm_interface=claude_interface,
    )
    research_handler = ResearchHandler(vault_manager, research_skill, log_writer)

    orchestrator = Orchestrator(
        vault_manager=vault_manager,
        log_writer=log_writer,
        claude_interface=claude_interface,
        approval_handler=approval_handler,
        action_executor=action_executor,
        scan_interval=config.get('scan_interval', 10),
        research_handler=research_handler,
    )

    dashboard = DashboardGenerator(vault_manager, log_writer)
    shutdown_handler = ShutdownHandler(vault_manager, log_writer)

    watchdog = Watchdog(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=config.get('check_interval', 60),
    )

    # FilesystemWatcher for drop folder (optional)
    filesystem_watcher = None
    drop_folder = config.get('drop_folder')
    if drop_folder:
        filesystem_watcher = FilesystemWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            drop_folder=Path(drop_folder).expanduser(),
            check_interval=1,  # Fast polling for tests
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
        'filesystem_watcher': filesystem_watcher,
    }


def _register_signal_handlers(components: dict[str, Any]) -> None:
    """Register SIGINT and SIGTERM signal handlers.

    On signal receipt, stops orchestrator and watchdog,
    then calls ShutdownHandler.

    Note: Signal handlers can only be registered in the main thread.
    If called from a non-main thread (e.g., during tests), this is a no-op.

    Args:
        components: Dict of component instances.
    """
    logger = logging.getLogger('ai_employee')

    # Signal handlers can only be registered in the main thread
    if threading.current_thread() is not threading.main_thread():
        logger.debug('Skipping signal handlers (not in main thread)')
        return

    def signal_handler(signum: int, frame: Any) -> None:
        """Handle shutdown signals."""
        sig_name = signal.Signals(signum).name
        logger.info('Signal received: %s', sig_name)
        _shutdown(components, f'{sig_name} received')

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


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
                    'Dashboard refresh failed: %s',
                    e,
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

    # FilesystemWatcher thread (optional, only if drop_folder configured)
    fs_watcher = components.get('filesystem_watcher')
    if fs_watcher is not None:
        fs_thread = threading.Thread(
            target=fs_watcher.run,
            name='filesystem_watcher',
            daemon=True,
        )
        fs_thread.start()
        threads.append(fs_thread)
        logger.info(
            'FilesystemWatcher started (drop folder: %s)',
            config.get('drop_folder'),
        )

    return threads


def _run_watchdog(components: dict[str, Any]) -> None:
    """Run the watchdog on the main thread.

    Registers the orchestrator thread with the watchdog
    and starts monitoring.

    Args:
        components: Dict of component instances.
    """
    watchdog = components['watchdog']
    # The watchdog.run() blocks until stop() is called
    watchdog.run()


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

    # Stop filesystem watcher (optional)
    fs_watcher = components.get('filesystem_watcher')
    if fs_watcher is not None:
        try:
            fs_watcher.stop()
        except Exception as e:
            logger.error('Error stopping filesystem_watcher: %s', e)

    # Preserve state
    try:
        components['shutdown_handler'].handle_shutdown(reason=reason)
    except Exception as e:
        logger.error('Error during shutdown state preservation: %s', e)

    logger.info('Shutdown complete')


if __name__ == '__main__':
    sys.exit(main())
```

---

**End of Audit Report**