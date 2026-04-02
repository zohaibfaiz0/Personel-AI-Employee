# AI Employee Architecture Documentation

> **Version:** 0.1.0 (Gold Tier)
> **Last Updated:** 2026-03-05
> **Status:** Production Ready

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Overview](#2-system-overview)
3. [Component Architecture](#3-component-architecture)
4. [Data Flow](#4-data-flow)
5. [State Machine](#5-state-machine)
6. [MCP Protocol Integration](#6-mcp-protocol-integration)
7. [Skills System](#7-skills-system)
8. [Watcher Pattern](#8-watcher-pattern)
9. [Human-in-the-Loop Design](#9-human-in-the-loop-design)
10. [Security Model](#10-security-model)
11. [Observability & Logging](#11-observability--logging)
12. [Configuration Management](#12-configuration-management)
13. [Extension Points](#13-extension-points)

---

## 1. Executive Summary

**AI Employee** is a local-first autonomous agent designed for personal and business automation. It operates entirely through a file-based state machine using an Obsidian vault as its interface, enabling human oversight while maintaining autonomous operation.

### Key Characteristics

| Attribute | Implementation |
|-----------|----------------|
| **Local-First** | All data lives in the user's Obsidian vault |
| **Human-in-the-Loop** | Every action requires explicit approval |
| **LLM-Powered** | Claude Code CLI for reasoning |
| **Extensible** | Plugin architecture via MCP servers and Skills |
| **Observable** | Dual-output logging (console + JSONL) |

### Technology Stack

```
Python 3.13+ / UV Package Manager
├── Obsidian Vault (Markdown files)
├── Claude Code CLI (LLM reasoning)
├── MCP Protocol (JSON-RPC 2.0 over stdio)
├── Google APIs (Gmail integration)
└── Requests/BeautifulSoup (Web browsing)
```

---

## 2. System Overview

### Component Count

Based on codebase analysis:

| Category | Count | Location |
|----------|-------|----------|
| **MCP Servers** | 7 | `src/ai_employee/mcp/servers/` |
| **Skills** | 12 | `src/ai_employee/reasoning/skills/` |
| **Watchers** | 7 | `src/ai_employee/watchers/` |
| **Models** | 6 | `src/ai_employee/models/` |
| **Orchestrator Modules** | 6 | `src/ai_employee/orchestrator/` |
| **Utility Modules** | 8 | `src/ai_employee/utils/` |
| **Action Modules** | 4 | `src/ai_employee/actions/` |

### Core Processing Pipeline

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Watchers   │───▶│   Inbox     │───▶│ Orchestrator│───▶│   Plans     │
│ (Gmail, FS) │    │  (pending)  │    │  + Claude   │    │  (planned)  │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                                                                │
┌─────────────┐    ┌─────────────┐    ┌─────────────┐           │
│    Done     │◀───│ In_Progress │◀───│  Approved   │◀──────────┘
│  (done)     │    │(in_progress)│    │ (approved)  │
└─────────────┘    └─────────────┘    └─────────────┘
       │
       ▼
┌─────────────┐
│  Rejected   │
│ (rejected)  │
└─────────────┘
```

---

## 3. Component Architecture

### 3.1 Entry Point (`__main__.py`)

The system entry point orchestrates initialization:

```python
# Startup Sequence:
1. Load environment variables (dotenv)
2. Setup dual-output logging
3. Validate vault path and structure
4. Initialize all components
5. Register SIGINT/SIGTERM handlers
6. Start orchestrator + dashboard threads
7. Run watchdog on main thread
8. On signal → graceful shutdown
```

**Thread Architecture:**
- **Main Thread:** Watchdog monitoring
- **Daemon Threads:** Orchestrator, Dashboard, Watchers (Gmail, Filesystem, LinkedIn, Twitter, Meta)

### 3.2 Orchestrator (`orchestrator/orchestrator.py`)

The central coordinator runs a continuous processing loop:

**Cycle Steps (in order):**
1. `_recover_in_progress()` — First cycle only, crash recovery
2. `_process_scheduled_tasks()` — Handle time-based schedules
3. `_process_research_inbox()` — Handle research requests
4. `_process_inbox()` — Move items to Needs_Action
5. `_process_research_plans()` — Continue multi-step research
6. `_process_needs_action()` — Invoke Claude, create plans + approvals
7. `_process_approved()` — Execute approved actions
8. `_check_expired_approvals()` — Expire stale requests

**Singleton Enforcement:**
- PID-based lock file at `vault/.internal/orchestrator.lock`
- Prevents multiple orchestrator instances per vault

### 3.3 Vault Manager (`utils/vault.py`)

Manages all file operations with atomic writes:

```python
FOLDER_NAMES = [
    'Inbox', 'Needs_Action', 'Plans', 'Pending_Approval',
    'Approved', 'In_Progress', 'Done', 'Rejected',
    'Logs', 'Config'
]

VALID_TRANSITIONS = {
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

**Atomic Write Pattern:**
1. Write to temp file in same directory
2. Rename (atomic on same filesystem)
3. Delete source only after destination confirmed

---

## 4. Data Flow

### 4.1 Task File Format

All task files are Markdown with YAML frontmatter:

```markdown
---
type: email
created: 2026-01-07T10:30:00Z
status: pending
priority: high
source: gmail_watcher
from: client@example.com
subject: Invoice Request
message_id: abc123
domain: business
---

# New Email: Invoice Request

**From:** client@example.com
**Subject:** Invoice Request
**Received:** 2026-01-07T10:30:00Z

## Content
[Email body preview...]

## Suggested Actions
- [ ] Analyze email content and intent
- [ ] Draft appropriate response
```

### 4.2 Approval Request Format

```markdown
---
action_type: send_email
request_id: APPROVAL_send_email_abc123_20260107
created: 2026-01-07T10:35:00Z
expires: 2026-01-08T10:35:00Z
status: pending
risk_level: medium
description: Send reply to client
task_file: EMAIL_abc123_20260107.md
plan_file: PLAN_EMAIL_abc123_20260107.md
reasoning: Client requested invoice...
proposed_action:
  to: client@example.com
  subject: Re: Invoice Request
  body: |
    Dear Client,
    ...
---

# Approval Request: Send Email

## Proposed Action
Send email to client@example.com

## Risk Assessment
**Level:** Medium
**Reason:** External communication

## Approval Required
Move this file to `/Approved` to execute, or `/Rejected` to decline.
```

---

## 5. State Machine

### 5.1 Vault State Machine

The vault implements a folder-based state machine where each folder represents a discrete state:

```
                    ┌─────────────────────────────────────────────────┐
                    │                                                 │
                    ▼                                                 │
┌─────────┐    ┌─────────────┐    ┌───────┐    ┌────────────────┐    │
│  Inbox  │───▶│Needs_Action │───▶│ Plans │───▶│Pending_Approval│    │
│(pending)│    │(needs_action)│    │(planned)   │(pending_approval)   │
└─────────┘    └─────────────┘    └───────┘    └────────────────┘    │
                    │                               │    │            │
                    │                               │    ▼            │
                    │                               │  ┌─────────┐    │
                    │                               └─▶│Rejected │    │
                    ▼                                  │(rejected)│    │
                 ┌─────────┐                           └─────────┘    │
                 │Rejected │                                          │
                 └─────────┘                                          │
                                                                      │
                    ┌─────────────┐    ┌─────────────┐               │
                    │  Approved   │───▶│ In_Progress │───────────────┘
                    │ (approved)  │    │(in_progress)│
                    └─────────────┘    └─────────────┘
                                              │
                                              ▼
                                        ┌─────────┐
                                        │  Done   │
                                        │ (done)  │
                                        └─────────┘
```

### 5.2 Status Field Mapping

| Folder | Status Value | Description |
|--------|--------------|-------------|
| Inbox | `pending` | Raw inputs awaiting processing |
| Needs_Action | `needs_action` | Ready for AI reasoning |
| Plans | `planned` | Generated plans awaiting approval |
| Pending_Approval | `pending_approval` | Waiting for human approval |
| Approved | `approved` | Human approved, ready to execute |
| In_Progress | `in_progress` | Currently executing |
| Done | `done` | Completed successfully |
| Rejected | `rejected` | Denied or expired |

---

## 6. MCP Protocol Integration

### 6.1 Protocol Implementation

All MCP servers implement **JSON-RPC 2.0 over stdio**:

```python
# Protocol Constants
JSONRPC_VERSION = '2.0'

# Standard Methods
METHOD_INITIALIZE = 'initialize'
METHOD_LIST_TOOLS = 'tools/list'
METHOD_CALL_TOOL = 'tools/call'
METHOD_SHUTDOWN = 'shutdown'
```

### 6.2 MCP Server Inventory

| Server | Tools | Purpose |
|--------|-------|---------|
| **email_server** | `send_email` | SMTP/Gmail email sending |
| **linkedin_server** | `post_update`, `get_profile` | LinkedIn posting |
| **browser_server** | `navigate`, `search` | Web browsing |
| **odoo_server** | `create_invoice`, `list_invoices`, `get_invoice`, `create_journal_entry`, `get_account_balances`, `get_financial_summary` | Odoo accounting |
| **twitter_server** | `post_tweet`, `get_mentions`, `get_timeline`, `search_tweets` | Twitter/X integration |
| **meta_server** | `post_facebook`, `get_facebook_posts`, `get_facebook_page_insights`, `post_instagram`, `get_instagram_posts`, `get_instagram_insights`, `get_social_summary` | Facebook/Instagram |

### 6.3 MCP Client (`mcp/client.py`)

```python
class MCPClient:
    """Client for communicating with MCP servers via stdio."""
    
    def __init__(self, command: list[str], timeout: float = 10.0):
        # Launches subprocess with stdin/stdout pipes
        
    def call_tool(self, name: str, arguments: dict) -> dict:
        # Sends JSON-RPC request, returns result
        
    def shutdown(self) -> None:
        # Graceful shutdown with terminate/kill fallback
```

### 6.4 Mock Mode Support

All MCP servers support `DRY_RUN=true` and `*_MOCK_MODE=true`:

```python
# Environment Variables
DRY_RUN=true              # Global safety mode
ODOO_MOCK_MODE=true       # Per-server mock mode
TWITTER_MOCK_MODE=true
META_MOCK_MODE=true
```

---

## 7. Skills System

### 7.1 Skill Registry

The system maintains a registry of skills for task routing:

```python
SKILL_REGISTRY = {
    'task_reasoning': TaskReasoningSkill,    # General task analysis
    'research': ResearchSkill,               # Multi-step web research
    'linkedin_poster': LinkedInPosterSkill,  # LinkedIn content generation
    'twitter_poster': TwitterPosterSkill,    # Twitter content generation
    'twitter_summary': TwitterSummarySkill,  # Twitter activity summaries
    'facebook_poster': FacebookPosterSkill,  # Facebook content generation
    'instagram_poster': InstagramPosterSkill,# Instagram content generation
    'social_summary': SocialMediaSummarySkill, # Cross-platform analysis
    'ceo_briefing': CEOBriefingSkill,        # Executive summaries
    'autonomous_loop': AutonomousLoop,       # Ralph Wiggum pattern
}
```

### 7.2 Skill Protocol

All skills implement a common interface:

```python
class Skill(Protocol):
    @property
    def name(self) -> str: ...
    
    @property
    def description(self) -> str: ...
    
    def can_handle(self, task_type: str) -> bool: ...
```

### 7.3 LoopableSkill Protocol

For multi-step operations (Ralph Wiggum pattern):

```python
class LoopableSkill(Protocol):
    def get_loop_state(self, context) -> str: ...
    def parse_decision(self, response: str) -> tuple[str, str]: ...
    def execute_action(self, action: str, target: str, context) -> str | None: ...
    def is_complete(self, context) -> bool: ...
    def can_continue(self, context) -> bool: ...
    def mark_complete(self, context) -> None: ...
```

### 7.4 Autonomous Loop (Ralph Wiggum Pattern)

The `AutonomousLoop` enables multi-step task completion:

```python
class AutonomousLoop:
    """Drives any LoopableSkill through repeated LLM-guided steps."""
    
    def run(self, initial_context, max_steps: int = 5) -> dict:
        """
        observe → reason → act → repeat
        
        1. Get current state from skill
        2. Ask LLM what to do next
        3. Parse decision into (action, target)
        4. Execute action via skill
        5. Repeat until complete or max_steps
        """
```

---

## 8. Watcher Pattern

### 8.1 BaseWatcher (`watchers/base_watcher.py`)

All watchers inherit from `BaseWatcher`:

```python
class BaseWatcher(ABC):
    """Abstract base class for all event watchers."""
    
    @abstractmethod
    def check_for_updates(self) -> list[Any]:
        """Poll for new items."""
        
    @abstractmethod
    def create_action_file(self, item: Any) -> Path:
        """Create task file for detected item."""
        
    def run(self) -> None:
        """Main loop with error handling."""
        while self._running:
            try:
                items = self.check_for_updates()
                for item in items:
                    self.create_action_file(item)
            except TransientError:
                # Log and retry next cycle
            except AuthenticationError:
                # Create system alert, continue
            except Exception:
                # Log error, create alert, continue
            self._sleep_interruptible(self._check_interval)
```

### 8.2 Watcher Inventory

| Watcher | Check Interval | Purpose |
|---------|----------------|---------|
| **GmailWatcher** | 120s | Polls Gmail API for unread emails |
| **FilesystemWatcher** | 1s | Monitors drop folder for new files |
| **LinkedInWatcher** | 300s | Checks LinkedIn for notifications |
| **TwitterWatcher** | 300s | Monitors Twitter mentions/timeline |
| **MetaWatcher** | 600s | Monitors Facebook/Instagram activity |

### 8.3 Error Resilience

Watchers **never crash** — all errors are caught and handled:

- **TransientError:** Log warning, continue next cycle
- **AuthenticationError:** Create system alert, continue
- **Any other Exception:** Log error, create system alert, continue

---

## 9. Human-in-the-Loop Design

### 9.1 Approval Workflow

Every external action requires human approval:

```
1. AI analyzes task in /Needs_Action
2. AI creates plan file in /Plans
3. AI creates approval request in /Pending_Approval
4. Human opens Obsidian, reviews request
5. Human moves file to /Approved or /Rejected
6. Orchestrator detects decision, executes or archives
```

### 9.2 Approval Request Lifecycle

```python
class ApprovalRequest:
    # Required fields
    action_type: str      # Type of action being requested
    request_id: str       # Unique identifier
    created: str          # ISO-8601 UTC timestamp
    expires: str          # Expiry timestamp (24 hours)
    status: str           # pending/approved/rejected/expired
    risk_level: str       # low/medium/high/critical
    description: str      # Human-readable description
    task_file: str        # Original task filename
    
    # Optional fields
    plan_file: str | None
    reasoning: str | None
    proposed_action: dict | None
    approved_by: str | None
    approved_at: str | None
    rejected_reason: str | None
```

### 9.3 Valid Action Types

```python
VALID_ACTION_TYPES = [
    'send_email',
    'create_file',
    'modify_file',
    'delete_file',
    'external_api',
    'schedule_task',
    'create_invoice',
    'create_journal_entry',
    'linkedin_post',
    'twitter_post',
    'facebook_post',
    'instagram_post',
]
```

### 9.4 Risk Levels

| Level | Criteria | Example |
|-------|----------|---------|
| **low** | No external impact, easily reversible | Create internal file |
| **medium** | External communication | Send email, post to social |
| **high** | Financial impact or significant changes | Create invoice, modify config |
| **critical** | Major impact, requires immediate attention | Delete files, financial transactions |

---

## 10. Security Model

### 10.1 DRY_RUN Default

**CRITICAL:** `DRY_RUN=true` is the default:

```python
def is_dry_run() -> bool:
    """Check if system is in DRY_RUN mode.
    
    Default is True (safe mode) if DRY_RUN env var is not set.
    Only explicitly setting DRY_RUN=false disables dry run.
    """
    dry_run_value = os.environ.get('DRY_RUN', '').strip().lower()
    if not dry_run_value:
        return True  # Default to safe mode
    return dry_run_value not in _DRY_RUN_FALSE_VALUES
```

### 10.2 Action Blocking

```python
def require_live_mode(action_description: str) -> None:
    """Assert that DRY_RUN is disabled before executing."""
    if is_dry_run():
        raise DryRunError(f'Blocked by DRY_RUN mode: {action_description}')
```

### 10.3 Sensitive Data Handling

```python
# Email masking for logs
def mask_email(email: str) -> str:
    """client@example.com → c***@example.com"""

# Sensitive data masking
def mask_sensitive_data(text: str) -> str:
    """Masks all email addresses in text."""

# Filename sanitization
def sanitize_filename(name: str) -> str:
    """Prevents path traversal attacks."""
```

### 10.4 Vault Path Validation

```python
def validate_vault_path(path: Path) -> Path:
    """Validates vault path exists, is directory, and is writable."""
```

---

## 11. Observability & Logging

### 11.1 Dual-Output Logging

The system uses two logging outputs:

**Console (stderr):**
```
2026-01-07 10:30:00 | INFO     | gmail_watcher             | Polling for new emails
```

**JSONL Files (vault/Logs/YYYY/MM/DD.jsonl):**
```json
{"timestamp":"2026-01-07T10:30:00Z","level":"INFO","logger":"gmail_watcher","message":"Polling for new emails"}
```

### 11.2 LogWriter API

For structured audit entries:

```python
class LogWriter:
    def log_action(
        self,
        component: str,
        action: str,
        result: str,
        input_data: dict | None = None,
        output_data: dict | None = None,
        error: str | None = None,
        duration_ms: int | None = None,
        dry_run: bool = False,
    ) -> LogEntry:
        """Record structured audit log entry."""
```

### 11.3 Log Entry Format

```python
@dataclass
class LogEntry:
    timestamp: str
    component: str
    action: str
    result: str
    input_data: dict | None
    output_data: dict | None
    error: str | None
    duration_ms: int | None
    dry_run: bool
```

### 11.4 Dashboard Generation

The system generates `Dashboard.md` with:
- Vault metrics (folder counts)
- Recent activity
- Pending approvals
- System health status

### 11.5 System Health Monitoring

The Watchdog generates `SYSTEM_HEALTH.md`:
- Component status (running/stopped)
- PID tracking
- Restart counts
- Last check timestamps

---

## 12. Configuration Management

### 12.1 Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `VAULT_PATH` | Yes | — | Path to Obsidian vault |
| `LLM_COMMAND` | No | `claude -p` | LLM CLI command |
| `DRY_RUN` | No | `true` | Safety mode |
| `LOG_LEVEL` | No | `INFO` | Logging level |
| `SCAN_INTERVAL` | No | `10` | Orchestrator cycle seconds |
| `DASHBOARD_INTERVAL` | No | `300` | Dashboard refresh seconds |
| `CHECK_INTERVAL` | No | `60` | Watchdog check seconds |
| `GMAIL_ENABLED` | No | `false` | Enable Gmail watcher |
| `DROP_FOLDER` | No | `~/AI_Employee_Drop` | File drop folder |
| `MAX_ACTIONS_PER_HOUR` | No | `10` | Rate limiting |

### 12.2 pyproject.toml Configuration

```toml
[tool.ai-employee]
gmail_check_interval = 120
filesystem_check_interval = 5
orchestrator_scan_interval = 10
dashboard_refresh_interval = 300
max_items_per_cycle = 20
approval_expiry_hours = 24
watchdog_check_interval = 60
watchdog_max_restarts = 3
watchdog_restart_window = 600
max_actions_per_hour = 10
claude_timeout = 300
drop_folder = "~/AI_Employee_Drop"
```

### 12.3 Vault Config Templates

Located in `vault/Config/`:
- `Company_Handbook.md` — Company context for content generation
- `Business_Goals.md` — Business objectives for AI alignment
- `Personal_Goals.md` — Personal objectives for task prioritization

---

## 13. Extension Points

### 13.1 Adding a New MCP Server

1. Create file in `src/ai_employee/mcp/servers/`
2. Implement `initialize`, `tools/list`, `tools/call`, `shutdown`
3. Register in `__main__.py` client initialization

```python
class MyMCPServer:
    TOOLS = [
        {'name': 'my_tool', 'description': '...', 'inputSchema': {...}}
    ]
    
    def run(self) -> None:
        """Read JSON-RPC from stdin, write to stdout."""
```

### 13.2 Adding a New Skill

1. Create file in `src/ai_employee/reasoning/skills/`
2. Implement `name`, `description`, `can_handle()`
3. Register in `SKILL_REGISTRY` in `skills/__init__.py`
4. Wire into Orchestrator in `__main__.py`

```python
class MySkill:
    @property
    def name(self) -> str:
        return 'my_skill'
    
    @property
    def description(self) -> str:
        return 'Description of what this skill does'
    
    def can_handle(self, task_type: str) -> bool:
        return task_type == 'my_task_type'
```

### 13.3 Adding a New Watcher

1. Create file in `src/ai_employee/watchers/`
2. Extend `BaseWatcher`
3. Implement `check_for_updates()`, `create_action_file()`
4. Register in `__main__.py`

```python
class MyWatcher(BaseWatcher):
    def check_for_updates(self) -> list[Any]:
        # Poll your data source
        return new_items
    
    def create_action_file(self, item: Any) -> Path:
        # Create Markdown file in /Inbox
        return self._vault_manager.write_task_file(...)
```

### 13.4 Adding a New Task Type

1. Add type to `Task.VALID_TYPES` in `models/task.py`
2. Add action type to `ApprovalRequest.VALID_ACTION_TYPES` if needed
3. Create handler in Orchestrator `_process_needs_action()`
4. Optionally create a dedicated Skill

---

## 14. Platinum Tier — Multi-Agent Architecture

The Platinum tier introduces a multi-agent architecture enabling 24/7 cloud operation alongside user-controlled local execution.

### 14.1 Agent Modes

| Mode | AGENT_MODE | Description |
|------|------------|-------------|
| **Cloud** | `cloud` | 24/7 operation, drafts actions, never executes |
| **Local** | `local` | User-facing, approves, executes, has secrets |

Configuration via environment variables:
- `AGENT_MODE`: 'cloud' or 'local' (default: 'local')
- `AGENT_ID`: Unique identifier (auto-generated if not set)

**AgentConfig Dataclass:**
```python
@dataclass
class AgentConfig:
    agent_mode: str          # 'cloud' or 'local'
    agent_id: str            # Unique identifier
    can_execute: bool        # Cloud=False, Local=True
    can_draft: bool          # Both True
    can_approve: bool        # Cloud=False, Local=True
    owned_task_types: list[str]  # Task types this agent handles
    owned_domains: list[str]     # 'business' (cloud) or ['personal', 'business'] (local)
```

**Task Ownership:**
- Cloud agent owns: email, file, linkedin_post, twitter_post, facebook_post, instagram_post, research, ceo_briefing, accounting_audit, social_summary, twitter_summary, scheduled_task, system_alert
- Local agent owns: all cloud task types + manual, whatsapp

### 14.2 Work-Zone Specialization

```
┌─────────────────────────────────────────────────────────┐
│                    CLOUD AGENT (24/7)                    │
│                                                         │
│  Owns:                    Creates:                      │
│  • Email triage           • Draft plans                 │
│  • Social media drafts    • Draft approval requests     │
│  • Research               • CEO briefings (direct)      │
│  • Scheduling             • Research reports (direct)   │
│  • Odoo drafts            • Signals to Updates/         │
│                                                         │
│  CANNOT: Execute, Approve, Access secrets               │
└──────────────────────┬──────────────────────────────────┘
                       │ Git Sync (vault files)
                       │ Secrets NEVER sync
┌──────────────────────┴──────────────────────────────────┐
│                    LOCAL AGENT                           │
│                                                         │
│  Owns:                    Executes:                     │
│  • Approvals              • Email sending (SMTP)        │
│  • WhatsApp               • Social media posting        │
│  • Payments/Banking       • Invoice creation            │
│  • All domains            • WhatsApp replies            │
│                                                         │
│  CAN: Execute, Approve, Draft, Access all secrets       │
└─────────────────────────────────────────────────────────┘
```

### 14.3 Claim-by-Move

Atomic file moves prevent double-work when multiple agents operate on the same vault.

**Mechanism:**
1. Agent scans `Needs_Action/` for tasks
2. Agent attempts atomic rename: `Needs_Action/TASK_xxx.md` → `In_Progress/{agent_id}/TASK_xxx.md`
3. First agent to succeed owns the task
4. Other agents see file is gone and skip

**In_Progress Structure:**
```
In_Progress/
├── cloud-001/
│   └── TASK_research_001.md
└── local-001/
    └── TASK_whatsapp_001.md
```

**Error Isolation:**
- File-not-during during claim is expected (another agent claimed it)
- Logged at DEBUG level, not treated as error
- Processing continues to next file

### 14.4 Vault Sync via Git

Git serves as the transport layer between Cloud and Local agents.

**Sync Cycle:**
```
1. git add -A                     # Stage all changes
2. git diff --cached --quiet      # Check for changes
3. git commit -m "[$agent_id] Auto-sync $timestamp"  # Commit if changes
4. git pull --rebase origin main  # Pull with rebase
5. git push origin main           # Push changes
```

**Conflict Resolution:**
- Rebase conflicts trigger automatic resolution
- "Our" version preserved as main file
- "Their" version saved as `*.conflict`
- Alert created in `Inbox/` for human review

**Security (.gitignore):**
```
# Secrets — NEVER sync
.env
.env.*
*.key
tokens/
credentials/
whatsapp_session/

# System files
.internal/
*.lock
```

**Configuration:**
- `VAULT_GIT_SYNC`: Enable Git sync (default: false)
- `VAULT_GIT_REMOTE`: Remote URL (optional)
- `VAULT_GIT_BRANCH`: Branch name (default: main)
- `VAULT_GIT_SYNC_INTERVAL`: Sync interval in seconds (default: 30)

### 14.5 Signal System (Cloud → Local)

The `Updates/` folder enables asynchronous communication from Cloud to Local agents.

**Signal Types:**
| Type | Description |
|------|-------------|
| `execution_blocked` | Cloud cannot execute an approved action |
| `task_ready` | Task prepared by Cloud, ready for Local |
| `approval_needed` | Approval requires Local agent attention |
| `draft_ready` | Draft approval created by Cloud |
| `research_complete` | Research finished, report available |
| `health_update` | Agent health status |

**Signal File Format:**
```markdown
---
type: signal
signal_type: execution_blocked
from_agent: cloud-001
created: 2026-01-07T12:00:00Z
approval_file: APPROVAL_REQUEST_send_email_xxx.md
---

# Execution Blocked

**Approval File:** APPROVAL_REQUEST_send_email_xxx.md
**Reason:** Cloud agent cannot execute external actions

## Action Required

The Local agent should process this approval file.
```

**SignalWriter (Cloud):**
```python
writer = SignalWriter(vault_manager, agent_id='cloud-001')
writer.write_execution_blocked('APPROVAL_REQUEST_xxx.md')
writer.write_draft_ready('TASK_linkedin_post.md')
```

**SignalReader (Local):**
```python
reader = SignalReader(vault_manager)
signals = reader.scan_pending()  # Returns list of Signal objects
for signal in signals:
    if signal.signal_type == 'execution_blocked':
        # Process the approval
    reader.mark_done(signal)  # Moves to Done/
```

### 14.6 Docker Deployment

**Architecture:**
```
┌─────────────────────────────────────────────────────────┐
│                    Docker Compose                        │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌───────────────┐    ┌───────────────┐                │
│  │  Cloud Agent  │    │     Odoo      │                │
│  │  (Python)     │───▶│   (Port 8069) │                │
│  │               │    │               │                │
│  │  - Orchestrator   │  - Accounting  │                │
│  │  - Draft-only     │  - Invoices    │                │
│  │  - Git sync       │                │                │
│  └───────┬───────┘    └───────┬───────┘                │
│          │                    │                        │
│          │    ┌───────────────┘                        │
│          │    │                                        │
│          ▼    ▼                                        │
│  ┌───────────────────┐                                │
│  │    PostgreSQL     │                                │
│  │    (Odoo DB)      │                                │
│  └───────────────────┘                                │
│                                                         │
│  Volumes:                                               │
│  - vault_data:/vault   (synced via Git)                │
│  - odoo_data:/var/lib/odoo                             │
│  - postgres_data:/var/lib/postgresql                   │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

**Health Endpoint:**
- `GET /api/health` returns JSON with agent status
- Used by Docker health checks
- Returns: status, agent_mode, agent_id, uptime_seconds, vault_path, dry_run, git_sync, components

**Deployment Commands:**
```bash
# Cloud Agent + Odoo
docker compose up -d

# Local Agent (separate machine)
AGENT_MODE=local VAULT_GIT_SYNC=true uv run python -m ai_employee
```

### 14.7 Platinum Demo Flow

The minimum passing gate for Platinum tier:

```
1. Email arrives → Gmail watcher creates task in Inbox
2. Cloud orchestrator picks up task → LLM drafts reply
3. Cloud creates draft approval in Pending_Approval
4. Cloud writes signal to Updates/ (draft_ready)
5. Git sync pushes changes to remote
6. Local agent pulls via Git sync
7. User sees draft in Obsidian/Web Dashboard
8. User moves approval to Approved
9. Local orchestrator picks up → ActionExecutor sends email via MCP
10. File moves to Done → logged → synced back
```

**Verification:**
- Cloud agent creates drafts with `draft=True` in frontmatter
- Cloud agent cannot execute (returns False, writes signal)
- Local agent can execute drafts
- Git sync commits with agent ID in message
- Dashboard shows multi-agent status

---

## Appendix A: File Inventory

### Source Files by Directory

```
src/ai_employee/
├── __init__.py
├── __main__.py           # Entry point
├── exceptions.py         # Custom exceptions
├── actions/
│   ├── __init__.py
│   ├── action_executor.py
│   ├── approval_handler.py
│   └── rate_limiter.py
├── mcp/
│   ├── __init__.py
│   ├── client.py         # MCP client
│   ├── protocol.py       # JSON-RPC implementation
│   └── servers/
│       ├── __init__.py
│       ├── email_server.py
│       ├── linkedin_server.py
│       ├── browser_server.py
│       ├── odoo_server.py
│       ├── twitter_server.py
│       └── meta_server.py
├── models/
│   ├── __init__.py
│   ├── task.py           # Task dataclass
│   ├── approval.py       # ApprovalRequest dataclass
│   ├── research_plan.py  # ResearchPlan dataclass
│   ├── log_entry.py      # LogEntry dataclass
│   └── ...               # Other models
├── orchestrator/
│   ├── __init__.py
│   ├── orchestrator.py   # Main coordinator
│   ├── scheduler.py      # Time-based scheduling
│   ├── watchdog.py       # Process monitoring
│   ├── dashboard.py      # Dashboard generation
│   ├── research_handler.py
│   └── shutdown.py
├── reasoning/
│   ├── __init__.py
│   ├── claude_interface.py
│   └── skills/
│       ├── __init__.py
│       ├── researcher.py
│       ├── task_reasoning.py
│       ├── linkedin_poster.py
│       ├── twitter_poster.py
│       ├── twitter_summary.py
│       ├── facebook_poster.py
│       ├── instagram_poster.py
│       ├── social_summary.py
│       ├── ceo_briefing.py
│       └── autonomous_loop.py
├── utils/
│   ├── __init__.py
│   ├── vault.py          # VaultManager
│   ├── security.py       # Security utilities
│   ├── logging_config.py # Dual-output logging
│   ├── markdown.py       # Frontmatter utilities
│   ├── browser_safety.py # URL validation
│   ├── retry.py          # Retry utilities
│   └── odoo_client.py    # Odoo API client
└── watchers/
    ├── __init__.py
    ├── base_watcher.py   # Abstract base
    ├── gmail_watcher.py
    ├── filesystem_watcher.py
    ├── linkedin_watcher.py
    ├── twitter_watcher.py
    ├── meta_watcher.py
    └── ...
```

---

## Appendix B: Test Structure

```
tests/
├── __init__.py
├── conftest.py           # Fixtures
├── fixtures/
│   └── sample_vault/     # Test vault
├── unit/
│   ├── test_vault_manager.py
│   ├── test_claude_interface.py
│   ├── test_skills.py
│   └── ...
└── integration/
    ├── test_approval_workflow.py
    ├── test_email_lifecycle.py
    ├── test_full_system.py
    └── ...
```

---

## Appendix C: Dependencies

```toml
[project]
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
```