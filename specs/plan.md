

```markdown
# PLAN.md
# Personal AI Employee — Technical Implementation Plan

> **Version:** 0.2.0-silver
> **Created:** 2026-01-07
> **Last Updated:** 2026-02-28
> **Status:** Active
> **Tier:** Bronze ✅ | Silver ✅ | Gold 🔜 (Planned)
> **Companion Documents:** CONSTITUTION.md (standards), SPECIFICATION.md (requirements)

---

## Table of Contents

1. [Plan Overview](#1-plan-overview)
2. [Technology Stack Decisions](#2-technology-stack-decisions)
   - 2.1 [Core Stack](#21-core-stack)
   - 2.2 [Dependency Justifications](#22-dependency-justifications)
   - 2.3 [Rejected Alternatives](#23-rejected-alternatives)
3. [Architecture Deep Dive](#3-architecture-deep-dive)
   - 3.1 [Process Architecture](#31-process-architecture)
   - 3.2 [Vault Filesystem Layout](#32-vault-filesystem-layout)
   - 3.3 [File State Machine Implementation](#33-file-state-machine-implementation)
   - 3.4 [Inter-Process Communication](#34-inter-process-communication)
   - 3.5 [Data Flow Diagrams](#35-data-flow-diagrams)
4. [Module Implementation Plans](#4-module-implementation-plans)
   - 4.1 [Module: utils/vault.py](#41-module-utilsvaultpy)
   - 4.2 [Module: utils/markdown.py](#42-module-utilsmarkdownpy)
   - 4.3 [Module: utils/retry.py](#43-module-utilsretrypy)
   - 4.4 [Module: utils/security.py](#44-module-utilssecuritypy)
   - 4.5 [Module: utils/logging_config.py](#45-module-utilslogging_configpy)
   - 4.6 [Module: models/task.py](#46-module-modelstaskpy)
   - 4.7 [Module: models/approval.py](#47-module-modelsapprovalpy)
   - 4.8 [Module: models/log_entry.py](#48-module-modelslog_entrypy)
   - 4.9 [Module: watchers/base_watcher.py](#49-module-watchersbase_watcherpy)
   - 4.10 [Module: watchers/gmail_watcher.py](#410-module-watchersgmail_watcherpy)
   - 4.11 [Module: watchers/filesystem_watcher.py](#411-module-watchersfilesystem_watcherpy)
   - 4.12 [Module: orchestrator/orchestrator.py](#412-module-orchestratororchestrator py)
   - 4.13 [Module: orchestrator/watchdog.py](#413-module-orchestratorwatchdogpy)
   - 4.14 [Module: reasoning/claude_interface.py](#414-module-reasoningclaude_interfacepy)
   - 4.15 [Module: reasoning/prompt_templates.py](#415-module-reasoningprompt_templatespy)
   - 4.16 [Module: actions/approval_handler.py](#416-module-actionsapproval_handlerpy)
   - 4.17 [Module: actions/action_executor.py](#417-module-actionsaction_executorpy)
   - 4.18 [Script: scripts/setup_vault.py](#418-script-scriptssetup_vaultpy)
   - 4.19 [Script: scripts/health_check.py](#419-script-scriptshealth_checkpy)
   - 4.20 [File: claude/CLAUDE.md](#420-file-claudeclaudemd)
   - 4.21 [File: claude/SKILLS.md](#421-file-claudeskillsmd)
5. [Implementation Phases](#5-implementation-phases)
   - 5.1 [Phase 1: Foundation](#51-phase-1-foundation)
   - 5.2 [Phase 2: Perception](#52-phase-2-perception)
   - 5.3 [Phase 3: Reasoning](#53-phase-3-reasoning)
   - 5.4 [Phase 4: Orchestration](#54-phase-4-orchestration)
   - 5.5 [Phase 5: Reliability](#55-phase-5-reliability)
   - 5.6 [Phase 6: Integration and Polish](#56-phase-6-integration-and-polish)
6. [Dependency Graph](#6-dependency-graph)
7. [Data Schemas and Contracts](#7-data-schemas-and-contracts)
   - 7.1 [Frontmatter YAML Schemas](#71-frontmatter-yaml-schemas)
   - 7.2 [Log Entry JSON Schema](#72-log-entry-json-schema)
   - 7.3 [Configuration Schema](#73-configuration-schema)
8. [Error Handling Strategy](#8-error-handling-strategy)
   - 8.1 [Exception Hierarchy](#81-exception-hierarchy)
   - 8.2 [Retry Strategy per Component](#82-retry-strategy-per-component)
   - 8.3 [Failure Mode Analysis](#83-failure-mode-analysis)
9. [Testing Strategy](#9-testing-strategy)
   - 9.1 [Test Infrastructure Setup](#91-test-infrastructure-setup)
   - 9.2 [Test Plan per Module](#92-test-plan-per-module)
   - 9.3 [Integration Test Scenarios](#93-integration-test-scenarios)
10. [Security Implementation](#10-security-implementation)
    - 10.1 [Credential Flow](#101-credential-flow)
    - 10.2 [Input Sanitization](#102-input-sanitization)
    - 10.3 [DRY_RUN Implementation](#103-dry_run-implementation)
11. [Configuration Architecture](#11-configuration-architecture)
    - 11.1 [Configuration Sources](#111-configuration-sources)
    - 11.2 [pyproject.toml Settings](#112-pyprojecttoml-settings)
12. [Deployment and Operations](#12-deployment-and-operations)
    - 12.1 [Local Development Setup](#121-local-development-setup)
    - 12.2 [Process Management](#122-process-management)
    - 12.3 [Startup Sequence](#123-startup-sequence)
    - 12.4 [Shutdown Sequence](#124-shutdown-sequence)
13. [Technical Risks and Mitigations](#13-technical-risks-and-mitigations)
14. [Definition of Technical Done](#14-definition-of-technical-done)

---

## 1. Plan Overview

This plan describes HOW to build the Bronze tier Personal AI Employee defined in SPECIFICATION.md, adhering to the standards in CONSTITUTION.md.

### Implementation Strategy

**Build Bottom-Up, Integrate Top-Down.**

We build utility modules first (vault operations, Markdown parsing, logging, retry logic), then data models, then individual components (watchers, Claude interface), and finally the orchestrator that wires everything together. Each module is independently testable before integration.

### Key Technical Decisions Summary

| Decision | Choice | Reason |
|----------|--------|--------|
| State management | Filesystem (Markdown files in folders) | Local-first, auditable, no DB dependency |
| IPC mechanism | Shared filesystem (no sockets, no queues) | Simplicity, debuggability, vault IS the queue |
| Process model | Multiple independent processes | Isolation, independent restart, crash containment |
| YAML parsing | PyYAML | Lightweight, stdlib-adjacent, wide adoption |
| File watching | watchdog library | Event-driven, cross-platform, mature |
| Gmail API | google-api-python-client | Official Google SDK, OAuth2 support |
| Subprocess for Claude | subprocess.run with timeout | Simple, no async complexity for Bronze |
| Logging | stdlib logging + custom JSONL handler | No extra dependencies, dual output (console + file) |
| Data models | Python dataclasses | Stdlib, lightweight, sufficient for Bronze |
| Process coordination | PID files + watchdog script | Simple, no PM2/systemd dependency for Bronze |

### Total Estimated Implementation Time

| Phase | Estimated Hours |
|-------|----------------|
| Phase 1: Foundation (utils, models, setup) | 3-4 hours |
| Phase 2: Perception (watchers) | 3-4 hours |
| Phase 3: Reasoning (Claude interface) | 2-3 hours |
| Phase 4: Orchestration (orchestrator, dashboard) | 3-4 hours |
| Phase 5: Reliability (watchdog, error recovery) | 2-3 hours |
| Phase 6: Integration and Polish | 2-3 hours |
| **Total** | **15-21 hours** |

This estimate includes writing tests alongside implementation (TDD workflow).

---

## 2. Technology Stack Decisions

### 2.1 Core Stack

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **Runtime** | Python | 3.13+ | Primary language for all components |
| **Package Manager** | UV | Latest | Dependency management, virtual env, script running |
| **Reasoning Engine** | Claude Code | Latest | AI reasoning via subprocess invocation |
| **Knowledge Base** | Obsidian | 1.10.6+ | Human GUI for viewing vault (read-only by system) |
| **Version Control** | Git + GitHub Desktop | Latest | Code and spec versioning |

### 2.2 Dependency Justifications

#### Production Dependencies

| Package | Version Constraint | Why This Package | Why Not Stdlib |
|---------|-------------------|-----------------|----------------|
| `google-api-python-client` | `>=2.0,<3.0` | Official Gmail API client, handles auth flows, pagination, rate limiting | No stdlib Gmail API support |
| `google-auth` | `>=2.0,<3.0` | OAuth2 credential management for Google APIs | Required by google-api-python-client |
| `google-auth-oauthlib` | `>=1.0,<2.0` | OAuth2 flow for initial token generation | Required for Gmail OAuth setup |
| `watchdog` | `>=4.0,<5.0` | Cross-platform filesystem event monitoring with OS-native backends (inotify/FSEvents/ReadDirectoryChanges) | stdlib `os.scandir` requires polling, misses rapid events |
| `pyyaml` | `>=6.0,<7.0` | YAML frontmatter parsing/serialization in Markdown files | No stdlib YAML parser |
| `python-dotenv` | `>=1.0,<2.0` | Load `.env` files into environment variables at startup | Could use `os.environ` directly, but dotenv is safer for development and provides `.env.example` validation pattern |

#### Development Dependencies

| Package | Version Constraint | Purpose |
|---------|-------------------|---------|
| `pytest` | `>=8.0,<9.0` | Test framework |
| `pytest-cov` | `>=5.0,<6.0` | Coverage reporting |
| `pytest-mock` | `>=3.0,<4.0` | Mocker fixture for cleaner mocking |
| `ruff` | `>=0.8.0` | Linting + formatting (replaces flake8, black, isort) |
| `pyright` | `>=1.1` | Static type checking |

### 2.3 Rejected Alternatives

| Alternative | Considered For | Why Rejected |
|-------------|---------------|-------------|
| SQLite | State management | Violates local-first Markdown principle; not human-readable |
| Redis | Message queue between processes | Over-engineering for file-based queue; external dependency |
| RabbitMQ/Celery | Task queue | Massive overhead for single-user local system |
| asyncio | Concurrent watcher processing | Adds complexity without Bronze-tier benefit; processes are independent anyway |
| Pydantic | Data models | Heavier dependency; dataclasses sufficient for Bronze; upgrade path exists for Silver |
| aiofiles | Async file I/O | Not needed — file ops are fast (<100ms), async adds complexity |
| Click/Typer | CLI framework | Scripts are simple enough for `argparse` or direct execution |
| structlog | Structured logging | Custom JSONL handler is ~30 lines; avoids dependency |
| tomllib | Config parsing | Available in stdlib 3.11+; will use for `pyproject.toml` reading |
| PM2/supervisord | Process management | External tool dependency; custom watchdog gives more control and is educational |

---

## 3. Architecture Deep Dive

### 3.1 Process Architecture

The Bronze tier runs as **4 independent processes** on the user's local machine:

```
┌─────────────────────────────────────────────────────┐
│                    USER'S MACHINE                    │
│                                                     │
│  Process 1: Gmail Watcher     (long-running daemon) │
│    PID file: /tmp/ai_employee_gmail_watcher.pid     │
│    Polls Gmail API → writes to /Inbox               │
│                                                     │
│  Process 2: Filesystem Watcher (long-running daemon)│
│    PID file: /tmp/ai_employee_fs_watcher.pid        │
│    Monitors drop folder → writes to /Inbox          │
│                                                     │
│  Process 3: Orchestrator      (long-running daemon) │
│    PID file: /tmp/ai_employee_orchestrator.pid      │
│    Scans folders → triggers Claude → manages flow   │
│                                                     │
│  Process 4: Watchdog          (long-running daemon)  │
│    PID file: /tmp/ai_employee_watchdog.pid          │
│    Monitors PIDs 1-3 → restarts crashed processes   │
│                                                     │
│  ┌─────────────────────────────────────────────┐    │
│  │         OBSIDIAN VAULT (shared filesystem)   │    │
│  │  All 4 processes read/write to this vault    │    │
│  │  This is the ONLY communication channel      │    │
│  └─────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

**Why Independent Processes (not threads or async)?**

1. **Crash isolation:** If Gmail Watcher crashes, File Watcher and Orchestrator continue unaffected
2. **Independent restart:** Watchdog can restart any single process without touching others
3. **Simple debugging:** Each process has its own log stream, PID, resource usage
4. **No shared memory bugs:** Communication only via filesystem — no race conditions on in-memory state
5. **Future-proof:** In Platinum tier, some processes move to cloud — this architecture makes that natural

**Process Lifecycle:**

```
Startup:
  1. User runs: uv run python -m ai_employee.main
  2. main.py validates prerequisites (vault, credentials, Claude)
  3. main.py spawns: gmail_watcher, filesystem_watcher, orchestrator
  4. main.py becomes the watchdog (or spawns watchdog separately)
  5. Each process writes its PID to /tmp/ai_employee_<name>.pid

Runtime:
  - Each process runs its own loop independently
  - Communication happens through vault folder file operations
  - Watchdog checks PIDs every 60 seconds

Shutdown (SIGTERM/SIGINT):
  1. Signal received by main.py / watchdog
  2. Sends SIGTERM to all child processes
  3. Waits up to 30 seconds for graceful shutdown
  4. Removes PID files
  5. Writes SHUTDOWN_STATE.md
```

### 3.2 Vault Filesystem Layout

```
vault/                              # Root vault directory (VAULT_PATH env var)
│
├── Dashboard.md                    # System status display (written by orchestrator)
├── SYSTEM_HEALTH.md                # Component health status (written by watchdog)
├── SHUTDOWN_STATE.md               # Created on shutdown (written by main/watchdog)
│
├── Config/
│   ├── Company_Handbook.md         # Human-written behavioral rules
│   └── Business_Goals.md           # Human-written business context
│
├── Inbox/                          # Raw input from watchers (unprocessed)
│   ├── attachments/                # Copies of dropped files
│   ├── EMAIL_abc123_2026-01-07.md
│   └── FILE_report_2026-01-07.md
│
├── Needs_Action/                   # Triaged items ready for Claude
│   └── EMAIL_abc123_2026-01-07.md
│
├── Plans/                          # Claude's generated action plans
│   └── PLAN_abc123_2026-01-07.md
│
├── Pending_Approval/               # Actions awaiting human sign-off
│   └── APPROVAL_REQUEST_email_reply_abc123_2026-01-07.md
│
├── Approved/                       # Human-approved actions
│
├── Rejected/                       # Human-rejected or expired actions
│
├── In_Progress/                    # Currently being processed
│
├── Done/                           # Completed items (immutable archive)
│
├── Logs/
│   └── 2026/
│       └── 01/
│           └── 07.jsonl            # Structured audit log for Jan 7
│
├── Briefings/                      # Generated reports (Gold tier)
│
├── Accounting/                     # Financial records (Gold tier)
│
└── .gitignore                      # Excludes sensitive content
```

**Disk Space Estimation (Bronze Tier):**

| Content | Estimated Size per Item | Items per Day | Daily Growth |
|---------|------------------------|---------------|-------------|
| Email task files | ~2 KB | 20-50 | 40-100 KB |
| File task files | ~1 KB | 5-10 | 5-10 KB |
| Plan files | ~3 KB | 20-50 | 60-150 KB |
| Approval files | ~2 KB | 20-50 | 40-100 KB |
| Log entries | ~0.5 KB per entry | 100-300 | 50-150 KB |
| Dashboard | ~3 KB | 1 (overwritten) | 3 KB |
| **Total daily** | | | **~200-500 KB** |
| **Monthly** | | | **~6-15 MB** |
| **Yearly** | | | **~72-180 MB** |

Well within the 1 GB warning threshold.

### 3.3 File State Machine Implementation

**Implementation via `VaultManager` class in `utils/vault.py`:**

The state machine is enforced through a transition table and a `move_task()` method that validates every transition before executing.

```python
# Conceptual implementation (actual code in Module 4.1)

VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done'],
    'Rejected': [],      # Terminal state
    'Done': [],           # Terminal state
}

STATUS_MAP: dict[str, str] = {
    'Inbox': 'pending',
    'Needs_Action': 'needs_action',
    'Plans': 'planned',
    'Pending_Approval': 'pending_approval',
    'Approved': 'approved',
    'Rejected': 'rejected',
    'In_Progress': 'in_progress',
    'Done': 'done',
}
```

**Move Operation (Atomic):**

```
1. Validate transition is allowed (source → destination in VALID_TRANSITIONS)
2. Read file content from source
3. Update YAML frontmatter: set status to STATUS_MAP[destination]
4. Write updated content to temporary file in destination folder
5. Rename temporary file to final name (atomic on most filesystems)
6. Delete source file
7. Log the transition
```

**Why temporary file + rename?**

- `os.rename()` / `Path.rename()` is atomic on the same filesystem
- Prevents partial writes if process is killed mid-operation
- Destination file is either complete or doesn't exist — never half-written

### 3.4 Inter-Process Communication

**Mechanism: Filesystem-Based Event Detection**

Processes detect work by scanning folders at regular intervals. There is no direct process-to-process communication.

```
Gmail Watcher                    Orchestrator
    │                                │
    │  writes EMAIL_*.md             │
    │  to /Inbox                     │
    │                                │
    │         ┌──────────┐           │
    │ ───────→│  /Inbox  │←──────────│ scans every 10s
    │         └──────────┘           │
    │                                │
    │                                │  detects new file
    │                                │  moves to /Needs_Action
    │                                │  triggers Claude
```

**Collision Prevention:**

In Bronze tier (single machine), collision risk is minimal because:

1. Each watcher writes to `/Inbox` with unique file names (includes message ID or timestamp)
2. Only the orchestrator moves files between state folders (single mover)
3. Only the human moves files in `/Pending_Approval` (to `/Approved` or `/Rejected`)
4. File operations use temp file + rename pattern (atomic)

**Detection Mechanism:**

```python
# Orchestrator's scan pattern (simplified)
def scan_folder(self, folder: Path) -> list[Path]:
    """Scan a folder for .md files, sorted by priority then creation time."""
    files = sorted(
        folder.glob('*.md'),
        key=lambda f: self._sort_key(f),
    )
    return files[:MAX_ITEMS_PER_CYCLE]  # Process at most 20 per cycle
```

### 3.5 Data Flow Diagrams

#### Flow 1: New Email Detection → Task Creation

```
Gmail API                Gmail Watcher              Vault
   │                          │                       │
   │  ← poll (is:unread) ─── │                       │
   │  ── messages[] ────────→ │                       │
   │                          │                       │
   │                          │ for each new message: │
   │                          │   extract metadata    │
   │                          │   format frontmatter  │
   │                          │   generate body       │
   │                          │                       │
   │                          │ ── write .md ────────→│ /Inbox/EMAIL_*.md
   │                          │                       │
   │                          │ ── log entry ────────→│ /Logs/YYYY/MM/DD.jsonl
   │                          │                       │
   │                          │ add ID to processed   │
   │                          │   set (in memory +    │
   │                          │   persist to disk)    │
   │                          │                       │
   │                          │ sleep(check_interval) │
   │                          │ ← loop ──────────────│
```

#### Flow 2: Orchestrator Processing Cycle

```
Orchestrator                          Vault                    Claude Code
    │                                   │                          │
    │ ── scan /Inbox ──────────────────→│                          │
    │ ←── files[] ─────────────────────│                          │
    │                                   │                          │
    │ for each file:                    │                          │
    │   validate frontmatter            │                          │
    │ ── move to /Needs_Action ────────→│                          │
    │ ── log transition ───────────────→│ /Logs                    │
    │                                   │                          │
    │ ── scan /Needs_Action ───────────→│                          │
    │ ←── files[] ─────────────────────│                          │
    │                                   │                          │
    │ for each file:                    │                          │
    │   read file + Company_Handbook    │                          │
    │   build prompt                    │                          │
    │ ── invoke Claude ────────────────────────────────────────────→│
    │ ←── structured response ─────────────────────────────────────│
    │                                   │                          │
    │   parse response                  │                          │
    │ ── write PLAN_*.md ──────────────→│ /Plans                   │
    │ ── write APPROVAL_REQUEST_*.md ──→│ /Pending_Approval        │
    │ ── move original to /Plans ──────→│                          │
    │ ── log all transitions ──────────→│ /Logs                    │
    │                                   │                          │
    │ ── scan /Approved ───────────────→│                          │
    │ ←── files[] ─────────────────────│                          │
    │                                   │                          │
    │ for each approved file:           │                          │
    │ ── move to /In_Progress ─────────→│                          │
    │   (Bronze: no execution, just log)│                          │
    │ ── move to /Done ────────────────→│                          │
    │ ── log completion ───────────────→│ /Logs                    │
    │                                   │                          │
    │ ── check /Pending_Approval ──────→│                          │
    │   for expired items (>24h):       │                          │
    │ ── move to /Rejected ────────────→│                          │
    │ ── log expiry ───────────────────→│ /Logs                    │
    │                                   │                          │
    │ ── regenerate Dashboard.md ──────→│                          │
    │                                   │                          │
    │ sleep(scan_interval)              │                          │
    │ ← loop ──────────────────────────│                          │
```

#### Flow 3: Human Approval Flow

```
Human (in Obsidian)              Vault                    Orchestrator
      │                            │                          │
      │ opens vault                │                          │
      │ reads Dashboard.md         │                          │
      │ sees: "1 approval pending" │                          │
      │                            │                          │
      │ opens /Pending_Approval    │                          │
      │ reads APPROVAL_REQUEST_*.md│                          │
      │ reviews proposed action    │                          │
      │                            │                          │
      │ ── drag file to /Approved ─→│                          │
      │    (or to /Rejected)       │                          │
      │                            │                          │
      │                            │ ←── scan /Approved ──────│ (every 10s)
      │                            │                          │
      │                            │     detects new file     │
      │                            │ ── move to /In_Progress ─│
      │                            │ ── log approval ─────────│
      │                            │ ── move to /Done ────────│
      │                            │ ── update Dashboard ─────│
      │                            │                          │
      │ sees Dashboard updated:    │                          │
      │ "Task completed"           │                          │
```

---

## 4. Module Implementation Plans

### 4.1 Module: utils/vault.py

**Purpose:** Core vault filesystem operations — the most critical utility module. All file operations go through this module to enforce state machine rules, ensure atomicity, and guarantee logging.

**Implements:** FR-01 (vault structure), FR-02 (state machine)

**Public Interface:**

```python
class VaultManager:
    """Manages all file operations within the Obsidian vault.

    Enforces state machine transitions, atomic file operations,
    and audit logging for every mutation.
    """

    def __init__(self, vault_path: Path, log_writer: LogWriter) -> None: ...

    # Vault Structure
    def validate_structure(self) -> list[str]: ...
    def create_structure(self) -> None: ...
    def get_folder(self, state: str) -> Path: ...

    # File Operations (state-machine enforced)
    def move_task(self, filename: str, from_state: str, to_state: str) -> Path: ...
    def write_task_file(self, folder: str, filename: str, content: str) -> Path: ...
    def read_task_file(self, folder: str, filename: str) -> str: ...

    # Folder Scanning
    def scan_folder(self, folder: str, sort_by_priority: bool = True) -> list[Path]: ...
    def count_files(self, folder: str) -> int: ...

    # Dashboard (single writer)
    def write_dashboard(self, content: str) -> None: ...
    def write_system_health(self, content: str) -> None: ...

    # Config Reading
    def read_company_handbook(self) -> str: ...
    def read_business_goals(self) -> str: ...
    def get_handbook_mtime(self) -> float: ...
```

**Key Implementation Details:**

```python
# State transition validation
VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done'],
    'Rejected': [],
    'Done': [],
}

FOLDER_NAMES: list[str] = [
    'Inbox', 'Needs_Action', 'Plans', 'Pending_Approval',
    'Approved', 'Rejected', 'In_Progress', 'Done',
    'Logs', 'Briefings', 'Config', 'Accounting',
]

def move_task(self, filename: str, from_state: str, to_state: str) -> Path:
    """Move a task file between state folders atomically.

    Steps:
    1. Validate transition is allowed
    2. Read source file
    3. Update frontmatter status
    4. Write to temp file in destination
    5. Atomic rename temp → final
    6. Delete source
    7. Log transition

    Raises:
        VaultError: If transition is invalid or file operations fail.
    """
```

**Atomic Write Pattern:**

```python
def _atomic_write(self, target: Path, content: str) -> None:
    """Write content to a file atomically using temp file + rename."""
    temp_path = target.with_suffix('.tmp')
    try:
        temp_path.write_text(content, encoding='utf-8')
        temp_path.rename(target)  # Atomic on same filesystem
    except Exception:
        if temp_path.exists():
            temp_path.unlink()
        raise
```

**Test Requirements:**

- `test_create_structure_creates_all_folders`
- `test_create_structure_is_idempotent`
- `test_move_task_valid_transition_moves_file`
- `test_move_task_invalid_transition_raises_vault_error`
- `test_move_task_updates_frontmatter_status`
- `test_move_task_logs_transition`
- `test_move_task_atomic_no_partial_state`
- `test_scan_folder_returns_sorted_by_priority`
- `test_scan_folder_respects_max_items`
- `test_write_task_file_creates_valid_md`
- `test_read_company_handbook_returns_content`
- `test_read_company_handbook_missing_returns_defaults`

---

### 4.2 Module: utils/markdown.py

**Purpose:** Parse and generate Markdown files with YAML frontmatter. This module handles the serialization/deserialization contract between Python data models and vault files.

**Public Interface:**

```python
def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]: ...
    """Parse YAML frontmatter and body from a Markdown string.

    Args:
        content: Full Markdown file content with --- delimited frontmatter.

    Returns:
        Tuple of (frontmatter_dict, body_string).

    Raises:
        VaultError: If frontmatter is missing or YAML is malformed.
    """

def generate_frontmatter(metadata: dict[str, Any], body: str) -> str: ...
    """Generate a complete Markdown string with YAML frontmatter.

    Args:
        metadata: Dict of frontmatter key-value pairs.
        body: Markdown body content.

    Returns:
        Complete Markdown string with --- delimited frontmatter.
    """

def update_frontmatter(content: str, updates: dict[str, Any]) -> str: ...
    """Update specific frontmatter fields without touching the body.

    Args:
        content: Existing Markdown file content.
        updates: Dict of fields to update/add.

    Returns:
        Updated Markdown string.
    """

def validate_required_fields(
    metadata: dict[str, Any],
    required: list[str],
) -> list[str]: ...
    """Check that all required fields exist in frontmatter.

    Returns:
        List of missing field names (empty if all present).
    """

def mask_email(email: str) -> str: ...
    """Mask an email address for privacy: client@example.com → c***@example.com"""
```

**Implementation Notes:**

- Use `yaml.safe_load()` and `yaml.safe_dump()` — never `yaml.load()` (security)
- Handle edge cases: no frontmatter, empty frontmatter, frontmatter with no closing `---`
- Preserve body formatting exactly (don't strip whitespace or reformat)
- YAML datetime values: store as strings (ISO-8601), not Python datetime objects (avoids YAML serialization issues)

**Test Requirements:**

- `test_parse_frontmatter_valid_content`
- `test_parse_frontmatter_missing_delimiters_raises`
- `test_parse_frontmatter_malformed_yaml_raises`
- `test_parse_frontmatter_empty_frontmatter`
- `test_parse_frontmatter_preserves_body_formatting`
- `test_generate_frontmatter_produces_valid_yaml`
- `test_generate_frontmatter_roundtrip_consistency`
- `test_update_frontmatter_changes_only_specified_fields`
- `test_update_frontmatter_preserves_body`
- `test_validate_required_fields_all_present`
- `test_validate_required_fields_missing_fields`
- `test_mask_email_standard_address`
- `test_mask_email_short_username`
- `test_mask_email_empty_string`

---

### 4.3 Module: utils/retry.py

**Purpose:** Exponential backoff retry decorator for transient errors. Used by watchers and Claude interface.

**Public Interface:**

```python
def with_retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retryable_exceptions: tuple[type[Exception], ...] = (TransientError,),
) -> Callable: ...
    """Decorator that retries a function on specified exceptions.

    Uses exponential backoff: delay = min(base_delay * 2^attempt, max_delay)

    Args:
        max_attempts: Maximum number of attempts (including first).
        base_delay: Initial delay in seconds.
        max_delay: Maximum delay cap in seconds.
        retryable_exceptions: Tuple of exception types to retry on.

    Returns:
        Decorator function.
    """
```

**Implementation Notes:**

- Use `time.sleep()` for delays (no async)
- Add jitter to prevent thundering herd: `delay = delay * (0.5 + random.random() * 0.5)`
- Log each retry attempt with attempt number, delay, and error
- Re-raise the last exception if all attempts fail
- Do not retry on non-retryable exceptions (let them propagate immediately)

**Test Requirements:**

- `test_succeeds_on_first_attempt_no_retry`
- `test_retries_on_transient_error`
- `test_succeeds_on_second_attempt`
- `test_raises_after_max_attempts`
- `test_exponential_backoff_timing`
- `test_max_delay_cap_respected`
- `test_non_retryable_exception_propagates_immediately`
- `test_preserves_original_exception_chain`

---

### 4.4 Module: utils/security.py

**Purpose:** Credential loading, DRY_RUN enforcement, input sanitization.

**Public Interface:**

```python
def load_env_var(name: str, required: bool = True, default: str | None = None) -> str: ...
    """Load an environment variable with validation.

    Raises:
        ConfigurationError: If required var is missing.
    """

def is_dry_run() -> bool: ...
    """Check if system is in DRY_RUN mode. Default: True (safe)."""

def require_live_mode(action_description: str) -> None: ...
    """Assert that DRY_RUN is False. Call before any external action.

    Raises:
        DryRunError: If DRY_RUN is True, with description of blocked action.
    """

def sanitize_filename(name: str, max_length: int = 100) -> str: ...
    """Sanitize a string for safe use as a filename.

    - Replaces spaces with underscores
    - Removes characters not in [a-zA-Z0-9_.-]
    - Truncates to max_length
    - Prevents path traversal (no .. or /)
    """

def mask_sensitive_data(text: str) -> str: ...
    """Mask emails and account numbers in text for logging."""

def validate_vault_path(path: Path) -> Path: ...
    """Validate vault path exists, is a directory, and is writable.

    Returns:
        Resolved absolute path.

    Raises:
        ConfigurationError: If path is invalid.
    """
```

**Test Requirements:**

- `test_load_env_var_present`
- `test_load_env_var_missing_required_raises`
- `test_load_env_var_missing_optional_returns_default`
- `test_is_dry_run_default_true`
- `test_is_dry_run_explicit_false`
- `test_require_live_mode_in_dry_run_raises`
- `test_require_live_mode_in_live_mode_passes`
- `test_sanitize_filename_removes_special_chars`
- `test_sanitize_filename_replaces_spaces`
- `test_sanitize_filename_truncates_long_names`
- `test_sanitize_filename_prevents_path_traversal`
- `test_mask_sensitive_data_masks_emails`
- `test_mask_sensitive_data_preserves_non_sensitive`
- `test_validate_vault_path_valid`
- `test_validate_vault_path_nonexistent_raises`
- `test_validate_vault_path_not_directory_raises`

---

### 4.5 Module: utils/logging_config.py

**Purpose:** Centralized logging configuration providing dual output: human-readable console + structured JSONL file.

**Public Interface:**

```python
def setup_logging(
    vault_path: Path,
    level: str = 'INFO',
    console: bool = True,
) -> None: ...
    """Configure logging for the entire application.

    Sets up:
    - Console handler: human-readable format with level coloring
    - JSONL file handler: structured JSON to /Logs/YYYY/MM/DD.jsonl
    - Root logger level from LOG_LEVEL env var or parameter

    Args:
        vault_path: Path to vault for log file location.
        level: Default log level.
        console: Whether to enable console output.
    """

class JSONLFileHandler(logging.Handler):
    """Custom logging handler that writes structured JSONL to vault log files.

    Automatically creates /Logs/YYYY/MM/ directories as needed.
    Writes one JSON object per line with standard fields.
    Handles file rotation by date (new file each day).
    """
    ...

class LogWriter:
    """High-level interface for writing structured audit log entries.

    Used by VaultManager and other components for explicit audit logging
    beyond what Python's logging module captures.
    """

    def __init__(self, vault_path: Path) -> None: ...

    def log_action(
        self,
        component: str,
        action: str,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        result: str = 'success',
        error: str | None = None,
        duration_ms: int | None = None,
    ) -> None: ...

    def get_recent_entries(self, count: int = 20) -> list[dict[str, Any]]: ...
```

**Implementation Notes:**

- Console format: `%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s`
- JSONL format: one JSON object per line, matches Log Entry Model from SPECIFICATION Section 9.3
- Thread-safe file writes using `threading.Lock`
- Auto-create log directory structure: `/Logs/YYYY/MM/`
- Mask sensitive data in log output via custom filter

**Test Requirements:**

- `test_setup_logging_creates_console_handler`
- `test_setup_logging_creates_jsonl_handler`
- `test_jsonl_handler_creates_directory_structure`
- `test_jsonl_handler_writes_valid_json`
- `test_jsonl_handler_rotates_by_date`
- `test_log_writer_log_action_writes_entry`
- `test_log_writer_masks_sensitive_data`
- `test_log_writer_get_recent_entries`
- `test_logging_level_configurable`

---

### 4.6 Module: models/task.py

**Purpose:** Data model representing any item flowing through the vault state machine.

**Public Interface:**

```python
@dataclass
class Task:
    """Represents a task file in the vault state machine.

    Attributes:
        type: Task type (email, file, system_alert, task).
        created: When the task was created (ISO-8601 string).
        status: Current state (pending, needs_action, etc.).
        priority: Priority level (low, medium, high, critical).
        source: Component that created this task.
        ... (optional fields)
    """

    # Required fields
    type: str
    created: str
    status: str
    priority: str
    source: str

    # Optional fields with defaults
    assigned_to: str | None = None
    completed: str | None = None
    error: str | None = None
    related_plan: str | None = None
    related_approval: str | None = None

    # Email-specific
    from_address: str | None = None
    subject: str | None = None
    message_id: str | None = None

    # File-specific
    original_name: str | None = None
    original_path: str | None = None
    file_size_bytes: int | None = None
    file_extension: str | None = None

    @classmethod
    def from_frontmatter(cls, metadata: dict[str, Any]) -> 'Task': ...
    def to_frontmatter(self) -> dict[str, Any]: ...
    def validate(self) -> list[str]: ...  # Returns list of validation errors

    # Type guards
    VALID_TYPES: ClassVar[list[str]] = ['email', 'file', 'system_alert', 'task']
    VALID_STATUSES: ClassVar[list[str]] = [
        'pending', 'needs_action', 'planned', 'pending_approval',
        'approved', 'rejected', 'in_progress', 'done', 'error',
    ]
    VALID_PRIORITIES: ClassVar[list[str]] = ['low', 'medium', 'high', 'critical']

    PRIORITY_SORT_ORDER: ClassVar[dict[str, int]] = {
        'critical': 0, 'high': 1, 'medium': 2, 'low': 3,
    }
```

**Test Requirements:**

- `test_task_creation_with_required_fields`
- `test_task_from_frontmatter_valid`
- `test_task_from_frontmatter_missing_required_raises`
- `test_task_to_frontmatter_roundtrip`
- `test_task_validate_valid_task`
- `test_task_validate_invalid_type`
- `test_task_validate_invalid_status`
- `test_task_validate_invalid_priority`
- `test_task_priority_sort_order`

---

### 4.7 Module: models/approval.py

**Purpose:** Data model for approval request files.

**Public Interface:**

```python
@dataclass
class ApprovalRequest:
    """Represents an approval request awaiting human decision."""

    # Required
    action_type: str
    created: str
    status: str  # pending, approved, rejected, expired
    priority: str
    expires: str
    risk_level: str  # low, medium, high

    # Optional
    related_plan: str | None = None
    related_task: str | None = None
    amount: float | None = None
    recipient: str | None = None
    reason: str | None = None  # For rejection/expiry
    approved_by: str | None = None
    approved_at: str | None = None

    @classmethod
    def from_frontmatter(cls, metadata: dict[str, Any]) -> 'ApprovalRequest': ...
    def to_frontmatter(self) -> dict[str, Any]: ...
    def is_expired(self) -> bool: ...
    def validate(self) -> list[str]: ...

    VALID_ACTION_TYPES: ClassVar[list[str]] = [
        'email_reply', 'email_send', 'file_process', 'payment', 'social_post',
    ]
    VALID_RISK_LEVELS: ClassVar[list[str]] = ['low', 'medium', 'high']
```

**Test Requirements:**

- `test_approval_creation`
- `test_approval_from_frontmatter`
- `test_approval_to_frontmatter_roundtrip`
- `test_approval_is_expired_true_when_past`
- `test_approval_is_expired_false_when_future`
- `test_approval_validate_valid`
- `test_approval_validate_invalid_action_type`
- `test_approval_validate_invalid_risk_level`

---

### 4.8 Module: models/log_entry.py

**Purpose:** Data model for structured audit log entries.

**Public Interface:**

```python
@dataclass
class LogEntry:
    """Represents a single audit log entry."""

    timestamp: str
    component: str
    action: str
    result: str  # success, failure, skipped, retry, pending_approval
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int | None = None
    dry_run: bool = False

    def to_json_line(self) -> str: ...
        """Serialize to a single JSON line (no trailing newline)."""

    @classmethod
    def from_json_line(cls, line: str) -> 'LogEntry': ...
        """Deserialize from a JSON line."""

    def mask_sensitive(self) -> 'LogEntry': ...
        """Return a copy with sensitive data masked."""

    VALID_COMPONENTS: ClassVar[list[str]] = [
        'gmail_watcher', 'filesystem_watcher', 'orchestrator',
        'claude_interface', 'action_executor', 'watchdog', 'system',
    ]
    VALID_RESULTS: ClassVar[list[str]] = [
        'success', 'failure', 'skipped', 'retry', 'pending_approval',
    ]
```

**Test Requirements:**

- `test_log_entry_to_json_line_valid_json`
- `test_log_entry_from_json_line_roundtrip`
- `test_log_entry_mask_sensitive_masks_emails`
- `test_log_entry_mask_sensitive_preserves_structure`

---

### 4.9 Module: watchers/base_watcher.py

**Purpose:** Abstract base class defining the interface all watchers must implement. Provides the common run loop and error handling.

**Public Interface:**

```python
class BaseWatcher(ABC):
    """Abstract base for all watcher implementations.

    Subclasses must implement check_for_updates() and create_action_file().
    The base class provides the run loop, error handling, and logging.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 60,
    ) -> None: ...

    @abstractmethod
    def check_for_updates(self) -> list[Any]: ...
        """Check external source for new items. Return list of raw items."""

    @abstractmethod
    def create_action_file(self, item: Any) -> Path: ...
        """Create a .md file in /Inbox for a detected item. Return file path."""

    def run(self) -> None: ...
        """Main loop: check_for_updates → create_action_file, repeat."""

    def stop(self) -> None: ...
        """Signal the watcher to stop gracefully after current cycle."""

    @property
    def is_running(self) -> bool: ...
```

**Implementation Notes for `run()` loop:**

```python
def run(self) -> None:
    """Main watcher loop with error handling."""
    self._running = True
    self._logger.info('Starting %s', self.__class__.__name__)

    while self._running:
        try:
            items = self.check_for_updates()
            for item in items:
                try:
                    filepath = self.create_action_file(item)
                    self._log_writer.log_action(
                        component=self._component_name,
                        action='create_inbox_file',
                        output_data={'file': str(filepath.name)},
                        result='success',
                    )
                except Exception as e:
                    self._logger.error('Failed to create action file: %s', e)
                    self._log_writer.log_action(
                        component=self._component_name,
                        action='create_inbox_file',
                        result='failure',
                        error=str(e),
                    )
        except TransientError as e:
            self._logger.warning('Transient error, will retry: %s', e)
        except AuthenticationError as e:
            self._logger.error('Auth error, creating alert: %s', e)
            self._create_system_alert(e)
            # Don't break — let the loop continue, next cycle may work
        except Exception as e:
            self._logger.error('Unexpected error: %s', e)

        self._sleep_interruptible(self._check_interval)
```

**Test Requirements:**

- `test_base_watcher_cannot_be_instantiated_directly`
- `test_subclass_must_implement_abstract_methods`
- `test_run_loop_calls_check_for_updates`
- `test_run_loop_calls_create_action_file_for_each_item`
- `test_run_loop_handles_transient_error_continues`
- `test_run_loop_handles_auth_error_creates_alert`
- `test_stop_exits_loop_gracefully`

---

### 4.10 Module: watchers/gmail_watcher.py

**Purpose:** Concrete watcher implementation that polls Gmail API for new unread emails.

**Implements:** FR-03

**Public Interface:**

```python
class GmailWatcher(BaseWatcher):
    """Watches Gmail for new unread/important emails.

    Polls Gmail API at configurable intervals, deduplicates by message ID,
    and creates structured task files in /Inbox.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        credentials_path: Path,
        check_interval: int = 120,
        gmail_query: str = 'is:unread',
    ) -> None: ...

    def check_for_updates(self) -> list[dict[str, str]]: ...
    def create_action_file(self, item: dict[str, str]) -> Path: ...

    # Internal
    def _build_gmail_service(self) -> Any: ...
    def _derive_priority(self, labels: list[str]) -> str: ...
    def _load_processed_ids(self) -> set[str]: ...
    def _save_processed_ids(self) -> None: ...
```

**Processed IDs Persistence:**

Store processed message IDs in a file within the vault to survive restarts:

```
vault/.internal/gmail_processed_ids.json
```

This file contains a JSON array of message IDs. It is:
- Written after each successful poll cycle
- Read on watcher startup
- Listed in vault's `.gitignore`

**Generated File Example:**

```markdown
---
type: email
created: 2026-01-07T10:30:00Z
status: pending
priority: high
source: gmail_watcher
from: client@example.com
subject: Invoice Request for January
message_id: 18d4a5b2c3e4f567
---

# New Email: Invoice Request for January

**From:** client@example.com
**Subject:** Invoice Request for January
**Received:** 2026-01-07T10:30:00Z

## Content

Hi, can you send me the invoice for January? I need it for our
records before the end of the week. Thanks!

## Suggested Actions

- [ ] Analyze email content and intent
- [ ] Draft appropriate response
- [ ] Determine if any follow-up tasks are needed
```

**Test Requirements:**

- `test_check_for_updates_returns_new_emails`
- `test_check_for_updates_skips_processed_ids`
- `test_check_for_updates_empty_inbox`
- `test_create_action_file_valid_format`
- `test_create_action_file_correct_frontmatter`
- `test_create_action_file_correct_filename_pattern`
- `test_derive_priority_important_unread`
- `test_derive_priority_important_only`
- `test_derive_priority_unread_no_labels`
- `test_processed_ids_persist_across_restart`
- `test_handles_rate_limit_error` (mock)
- `test_handles_auth_error` (mock)
- `test_handles_network_timeout` (mock)

---

### 4.11 Module: watchers/filesystem_watcher.py

**Purpose:** Concrete watcher that monitors a local drop folder for new files using event-driven detection.

**Implements:** FR-04

**Public Interface:**

```python
class FilesystemWatcher(BaseWatcher):
    """Watches a local drop folder for new files.

    Uses the watchdog library for event-driven detection.
    Creates task files in /Inbox when new files are dropped.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        drop_folder: Path,
        check_interval: int = 5,
    ) -> None: ...

    def check_for_updates(self) -> list[Path]: ...
    def create_action_file(self, item: Path) -> Path: ...
    def run(self) -> None: ...  # Override to use watchdog observer

    # Internal
    def _should_ignore(self, path: Path) -> bool: ...
    def _copy_to_staging(self, source: Path) -> Path: ...

IGNORED_EXTENSIONS: set[str] = {'.tmp', '.swp', '.part', '.crdownload'}
IGNORED_PREFIXES: set[str] = {'.', '~'}
```

**Implementation Notes:**

The `FilesystemWatcher` overrides the base `run()` method because it uses `watchdog.Observer` for event-driven detection instead of polling:

```python
def run(self) -> None:
    """Run filesystem watcher using watchdog observer."""
    handler = _DropFolderHandler(
        vault_manager=self._vault_manager,
        log_writer=self._log_writer,
        watcher=self,
    )
    observer = Observer()
    observer.schedule(handler, str(self._drop_folder), recursive=False)
    observer.start()

    try:
        while self._running:
            time.sleep(1)
    finally:
        observer.stop()
        observer.join()


class _DropFolderHandler(FileSystemEventHandler):
    """Internal handler for watchdog events."""

    def on_created(self, event: FileCreatedEvent) -> None:
        if event.is_directory:
            return
        source = Path(event.src_path)
        if self._watcher._should_ignore(source):
            return
        # Small delay to ensure file write is complete
        time.sleep(0.5)
        self._watcher.create_action_file(source)
```

**Generated File Example:**

```markdown
---
type: file
created: 2026-01-07T14:22:00Z
status: pending
priority: medium
source: filesystem_watcher
original_name: quarterly_report.pdf
original_path: /Users/me/AI_Employee_Drop/quarterly_report.pdf
file_size_bytes: 245760
file_extension: .pdf
---

# New File: quarterly_report.pdf

**File Name:** quarterly_report.pdf
**Size:** 240.0 KB
**Type:** PDF Document (.pdf)
**Dropped At:** 2026-01-07T14:22:00Z

## File Copy

A copy has been saved to: `Inbox/attachments/quarterly_report.pdf`

## Suggested Actions

- [ ] Analyze file content and purpose
- [ ] Determine if any processing is needed
- [ ] Categorize and file appropriately
```

**Test Requirements:**

- `test_check_for_updates_detects_new_file`
- `test_create_action_file_valid_format`
- `test_create_action_file_correct_metadata`
- `test_should_ignore_hidden_files`
- `test_should_ignore_temp_files`
- `test_should_ignore_directories`
- `test_sanitize_filename_in_output`
- `test_copy_to_staging_preserves_original`
- `test_handles_rapid_drops` (integration)
- `test_creates_drop_folder_if_missing`

---

### 4.12 Module: orchestrator/orchestrator.py

**Purpose:** The central coordinator that manages the file lifecycle, triggers reasoning, handles approvals, and maintains the dashboard.

**Implements:** FR-05, FR-08

**Public Interface:**

```python
class Orchestrator:
    """Central coordinator for the AI Employee system.

    Manages the file lifecycle through the vault state machine:
    - Scans /Inbox and moves files to /Needs_Action
    - Triggers Claude reasoning for files in /Needs_Action
    - Monitors /Approved for human-approved actions
    - Handles approval expiry
    - Refreshes Dashboard.md
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        claude_interface: ClaudeInterface,
        scan_interval: int = 10,
        dashboard_interval: int = 300,
        max_items_per_cycle: int = 20,
        approval_expiry_hours: int = 24,
    ) -> None: ...

    def run(self) -> None: ...
    def stop(self) -> None: ...
    def run_single_cycle(self) -> None: ...  # For testing

    # Cycle Steps
    def _process_inbox(self) -> int: ...
    def _process_needs_action(self) -> int: ...
    def _process_approved(self) -> int: ...
    def _check_expired_approvals(self) -> int: ...
    def _recover_in_progress(self) -> int: ...
    def _refresh_dashboard(self) -> None: ...

    # Dashboard Generation
    def _generate_dashboard_content(self) -> str: ...
    def _get_component_statuses(self) -> list[dict[str, str]]: ...
    def _get_pending_summary(self) -> list[dict[str, str]]: ...
    def _get_approval_summary(self) -> list[dict[str, str]]: ...
    def _get_recent_activity(self) -> list[str]: ...
    def _get_quick_stats(self) -> dict[str, int]: ...

    # Singleton enforcement
    def _acquire_lock(self) -> bool: ...
    def _release_lock(self) -> None: ...
```

**Run Loop Implementation:**

```python
def run(self) -> None:
    """Main orchestrator loop."""
    if not self._acquire_lock():
        self._logger.error('Another orchestrator instance is running. Exiting.')
        return

    self._running = True
    last_dashboard_refresh = 0.0

    try:
        # Recover any orphaned In_Progress files from previous crash
        self._recover_in_progress()

        while self._running:
            cycle_start = time.time()

            try:
                self.run_single_cycle()
            except Exception as e:
                self._logger.error('Error in orchestrator cycle: %s', e)

            # Dashboard refresh on separate timer
            now = time.time()
            if now - last_dashboard_refresh >= self._dashboard_interval:
                try:
                    self._refresh_dashboard()
                    last_dashboard_refresh = now
                except Exception as e:
                    self._logger.error('Dashboard refresh failed: %s', e)

            # Sleep remaining interval
            elapsed = time.time() - cycle_start
            sleep_time = max(0, self._scan_interval - elapsed)
            self._sleep_interruptible(sleep_time)
    finally:
        self._release_lock()

def run_single_cycle(self) -> None:
    """Execute one complete processing cycle. Useful for testing."""
    self._process_inbox()
    self._process_needs_action()
    self._process_approved()
    self._check_expired_approvals()
```

**Singleton Lock:**

Prevent multiple orchestrator instances via a lock file:

```python
LOCK_FILE = Path('/tmp/ai_employee_orchestrator.lock')

def _acquire_lock(self) -> bool:
    """Acquire exclusive orchestrator lock via lock file."""
    if LOCK_FILE.exists():
        # Check if PID in lock file is still running
        try:
            pid = int(LOCK_FILE.read_text())
            os.kill(pid, 0)  # Check if process exists
            return False  # Another instance is running
        except (ProcessLookupError, ValueError):
            pass  # Stale lock file — safe to take over

    LOCK_FILE.write_text(str(os.getpid()))
    return True
```

**Dashboard Generation:**

```python
def _generate_dashboard_content(self) -> str:
    """Generate complete Dashboard.md content from current vault state."""
    now = datetime.now(timezone.utc).isoformat()
    statuses = self._get_component_statuses()
    pending = self._get_pending_summary()
    approvals = self._get_approval_summary()
    activity = self._get_recent_activity()
    stats = self._get_quick_stats()

    # Build Markdown using string formatting
    # (follows canonical format from CONSTITUTION Section 5.2)
    ...
```

**Test Requirements:**

- `test_process_inbox_moves_files_to_needs_action`
- `test_process_inbox_respects_max_items_per_cycle`
- `test_process_inbox_priority_ordering`
- `test_process_needs_action_triggers_claude`
- `test_process_needs_action_handles_claude_failure`
- `test_process_approved_moves_to_done`
- `test_process_approved_logs_approval`
- `test_check_expired_approvals_moves_to_rejected`
- `test_check_expired_approvals_ignores_fresh_items`
- `test_recover_in_progress_reprocesses_orphans`
- `test_refresh_dashboard_generates_valid_markdown`
- `test_refresh_dashboard_accurate_counts`
- `test_acquire_lock_prevents_multiple_instances`
- `test_acquire_lock_handles_stale_lock`
- `test_run_single_cycle_completes_all_steps`

---

### 4.13 Module: orchestrator/watchdog.py

**Purpose:** Process health monitor that tracks system component processes, restarts crashed ones, and maintains SYSTEM_HEALTH.md.

**Implements:** FR-09

**Public Interface:**

```python
@dataclass
class ProcessInfo:
    """Tracked process information."""
    name: str
    pid: int | None
    status: str  # running, stopped, crashed, not_started
    last_seen: str
    restart_count: int
    last_error: str | None
    pid_file: Path
    start_command: list[str]

class Watchdog:
    """Monitors and restarts system component processes.

    Checks each tracked process every 60 seconds.
    Restarts crashed processes up to 3 times per 10-minute window.
    Creates system alerts for persistently failing components.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 60,
        max_restarts: int = 3,
        restart_window: int = 600,  # 10 minutes
    ) -> None: ...

    def register_process(
        self,
        name: str,
        pid_file: Path,
        start_command: list[str],
    ) -> None: ...

    def run(self) -> None: ...
    def stop(self) -> None: ...
    def check_all(self) -> dict[str, str]: ...  # Returns {name: status}

    # Internal
    def _is_process_running(self, pid: int) -> bool: ...
    def _restart_process(self, process: ProcessInfo) -> bool: ...
    def _create_system_alert(self, process: ProcessInfo, reason: str) -> None: ...
    def _update_system_health(self) -> None: ...
    def _prune_restart_history(self, process: ProcessInfo) -> None: ...
```

**Process Checking:**

```python
def _is_process_running(self, pid: int) -> bool:
    """Check if a process with given PID is running.

    Cross-platform: uses os.kill(pid, 0) on Unix,
    psutil alternative if needed on Windows.
    """
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # Process exists but we can't signal it
```

**Restart Logic:**

```python
def _restart_process(self, process: ProcessInfo) -> bool:
    """Attempt to restart a crashed process.

    Returns True if restart successful, False if max restarts exceeded.
    """
    self._prune_restart_history(process)

    if process.restart_count >= self._max_restarts:
        self._logger.error(
            '%s exceeded max restarts (%d/%d in %ds window)',
            process.name, process.restart_count,
            self._max_restarts, self._restart_window,
        )
        self._create_system_alert(
            process,
            f'Max restarts exceeded ({self._max_restarts} in '
            f'{self._restart_window}s)',
        )
        return False

    try:
        proc = subprocess.Popen(process.start_command)
        process.pid = proc.pid
        process.status = 'running'
        process.restart_count += 1
        process.pid_file.write_text(str(proc.pid))
        self._logger.info(
            'Restarted %s (PID: %d, restart %d/%d)',
            process.name, proc.pid,
            process.restart_count, self._max_restarts,
        )
        return True
    except Exception as e:
        self._logger.error('Failed to restart %s: %s', process.name, e)
        process.status = 'crashed'
        process.last_error = str(e)
        return False
```

**Test Requirements:**

- `test_register_process`
- `test_is_process_running_true`
- `test_is_process_running_false_dead_pid`
- `test_check_all_reports_status`
- `test_restart_process_success`
- `test_restart_process_max_restarts_exceeded`
- `test_restart_process_creates_alert_on_max`
- `test_prune_restart_history_resets_after_window`
- `test_update_system_health_writes_file`
- `test_update_system_health_correct_format`

---

### 4.14 Module: reasoning/claude_interface.py

**Purpose:** Wrapper for invoking Claude Code as a subprocess, providing structured input and parsing structured output.

**Implements:** FR-06

**Public Interface:**

```python
class ClaudeInterface:
    """Interface for invoking Claude Code for task reasoning.

    Wraps Claude Code subprocess invocation with:
    - Structured prompt construction from templates
    - Timeout enforcement (5 minutes)
    - Response parsing into Plan and Approval files
    - Error handling for unavailability
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        timeout: int = 300,
    ) -> None: ...

    def reason_about_task(
        self,
        task_file: Path,
        task_content: str,
    ) -> ReasoningResult: ...
        """Invoke Claude to analyze a task and produce a plan.

        Args:
            task_file: Path to the task file being processed.
            task_content: Full content of the task file.

        Returns:
            ReasoningResult with plan content and approval requests.

        Raises:
            TransientError: On timeout or temporary failure.
            ConfigurationError: If Claude Code is not available.
        """

    def is_available(self) -> bool: ...
        """Check if Claude Code is installed and accessible."""

    # Internal
    def _build_prompt(self, task_content: str, handbook: str, goals: str) -> str: ...
    def _invoke_claude(self, prompt: str) -> str: ...
    def _parse_response(self, response: str, task_file: Path) -> ReasoningResult: ...


@dataclass
class ReasoningResult:
    """Result of Claude reasoning about a task."""
    plan_content: str           # Full Markdown for Plan file
    approval_requests: list[dict[str, Any]]  # List of actions needing approval
    priority_adjustment: str | None  # If Claude suggests different priority
    duration_ms: int
```

**Claude Code Invocation:**

```python
def _invoke_claude(self, prompt: str) -> str:
    """Invoke Claude Code via subprocess.

    Uses: claude -p "<prompt>" --output-format text
    """
    try:
        result = subprocess.run(
            ['claude', '-p', prompt, '--output-format', 'text'],
            capture_output=True,
            text=True,
            timeout=self._timeout,
            encoding='utf-8',
        )

        if result.returncode != 0:
            raise TransientError(
                f'Claude Code returned non-zero exit code: {result.returncode}. '
                f'Stderr: {result.stderr[:200]}'
            )

        return result.stdout

    except FileNotFoundError:
        raise ConfigurationError(
            'Claude Code not found. Ensure it is installed and in PATH.'
        )
    except subprocess.TimeoutExpired:
        raise TransientError(
            f'Claude Code timed out after {self._timeout} seconds.'
        )
```

**Response Parsing Strategy:**

Claude's response is expected to follow the prompt template's output format. The parser extracts:

1. **Plan content:** Everything between `## Analysis` and the end (or `## Approval Requests`)
2. **Approval requests:** Structured items under `## Approval Requests` section
3. **Priority adjustment:** If Claude includes a `## Priority Assessment` section suggesting a change

If parsing fails (Claude doesn't follow the template), the raw response is used as the plan content and a generic approval request is created.

**Test Requirements:**

- `test_reason_about_task_returns_result`
- `test_reason_about_task_builds_correct_prompt`
- `test_reason_about_task_includes_handbook`
- `test_reason_about_task_timeout_raises_transient`
- `test_reason_about_task_claude_not_found_raises_config`
- `test_is_available_true`
- `test_is_available_false`
- `test_parse_response_valid_format`
- `test_parse_response_invalid_format_fallback`
- `test_invoke_claude_nonzero_exit_raises`

---

### 4.15 Module: reasoning/prompt_templates.py

**Purpose:** Structured prompt templates for each task type. Separates prompt engineering from logic.

**Public Interface:**

```python
def get_prompt_template(task_type: str) -> str: ...
    """Get the prompt template for a given task type.

    Args:
        task_type: One of 'email', 'file', 'system_alert'.

    Returns:
        Prompt template string with {placeholders} for formatting.
    """

def build_prompt(
    task_type: str,
    task_content: str,
    company_handbook: str,
    business_goals: str,
) -> str: ...
    """Build a complete prompt from template and context.

    Formats the template with actual task content and configuration.
    """

# Template constants
EMAIL_TRIAGE_TEMPLATE: str
FILE_ANALYSIS_TEMPLATE: str
SYSTEM_ALERT_TEMPLATE: str
DEFAULT_TEMPLATE: str
```

**Email Triage Template:**

```python
EMAIL_TRIAGE_TEMPLATE = '''You are an AI Employee analyzing an incoming email.
Your job is to understand the email, assess its priority, and recommend actions.

## Company Handbook (Your Rules)
{company_handbook}

## Business Goals (Your Context)
{business_goals}

## Email to Analyze
{task_content}

## Your Response Format
Respond with EXACTLY these sections:

### Analysis
What is this email about? Who sent it? What do they want?

### Priority Assessment
Is the current priority correct? If not, what should it be and why?
Options: low, medium, high, critical

### Recommended Actions
List each recommended action as a numbered item:
1. [Action description]
   - Requires approval: yes
   - Risk level: [low/medium/high]
   - Details: [Specific parameters for this action]

### Approval Requests
For each action that requires approval, provide:
- Action type: [email_reply/email_send/file_process]
- Recipient: [who]
- Summary: [one-line description]
- Risk level: [low/medium/high]
- Proposed content: [draft of the email/message if applicable]
'''
```

**Test Requirements:**

- `test_get_prompt_template_email`
- `test_get_prompt_template_file`
- `test_get_prompt_template_system_alert`
- `test_get_prompt_template_unknown_returns_default`
- `test_build_prompt_substitutes_all_placeholders`
- `test_build_prompt_no_unresolved_placeholders`

---

### 4.16 Module: actions/approval_handler.py

**Purpose:** Creates properly formatted approval request files in `/Pending_Approval` based on Claude's reasoning output.

**Implements:** FR-07

**Public Interface:**

```python
class ApprovalHandler:
    """Creates and manages approval request files.

    Takes Claude's reasoning output and creates structured
    APPROVAL_REQUEST files in /Pending_Approval for human review.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def create_approval_request(
        self,
        action_type: str,
        task_file: Path,
        plan_file: Path,
        details: dict[str, Any],
    ) -> Path: ...
        """Create an approval request file.

        Args:
            action_type: Type of action (email_reply, etc.)
            task_file: Original task file path.
            plan_file: Plan file path.
            details: Action details from Claude's reasoning.

        Returns:
            Path to the created approval request file.
        """

    def create_approval_body(
        self,
        action_type: str,
        details: dict[str, Any],
    ) -> str: ...
        """Generate the Markdown body for an approval request."""

    def generate_filename(
        self,
        action_type: str,
        identifier: str,
    ) -> str: ...
        """Generate a properly formatted approval request filename."""
```

**Test Requirements:**

- `test_create_approval_request_valid_file`
- `test_create_approval_request_correct_frontmatter`
- `test_create_approval_request_includes_instructions`
- `test_create_approval_request_includes_expiry`
- `test_create_approval_request_references_plan`
- `test_generate_filename_correct_pattern`
- `test_create_approval_body_email_reply`
- `test_create_approval_body_file_process`

---

### 4.17 Module: actions/action_executor.py

**Purpose:** Processes approved files. In Bronze tier, this simply logs the approval and moves files to Done. In Silver+, this will invoke MCP servers.

**Implements:** FR-05.4 (Bronze action processing)

**Public Interface:**

```python
class ActionExecutor:
    """Executes approved actions.

    Bronze tier: Logs approval and moves files through
    /In_Progress → /Done (no external execution).

    Silver+ tier: Will invoke MCP servers for real execution.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def execute(self, approval_file: Path) -> bool: ...
        """Process an approved action file.

        Bronze tier: logs and moves to Done.

        Args:
            approval_file: Path to the approved action file.

        Returns:
            True if execution completed successfully.
        """

    # Extension point for Silver tier
    def _execute_action(self, approval: ApprovalRequest) -> bool: ...
        """Execute the actual action. Override in Silver tier.

        Bronze: Always returns True (no real execution).
        Silver+: Dispatches to appropriate MCP server.
        """
```

**Bronze Implementation:**

```python
def execute(self, approval_file: Path) -> bool:
    """Bronze tier: log approval and move to Done."""
    content = approval_file.read_text(encoding='utf-8')
    metadata, body = parse_frontmatter(content)
    approval = ApprovalRequest.from_frontmatter(metadata)

    # Move to In_Progress
    self._vault_manager.move_task(
        approval_file.name, 'Approved', 'In_Progress',
    )

    # Bronze: No real execution — log what WOULD happen
    self._log_writer.log_action(
        component='action_executor',
        action='execute_approved_action',
        input_data={
            'action_type': approval.action_type,
            'file': approval_file.name,
        },
        output_data={'executed': False, 'reason': 'Bronze tier — dry execution'},
        result='success',
    )

    # Move to Done
    self._vault_manager.move_task(
        approval_file.name, 'In_Progress', 'Done',
    )

    return True
```

**Test Requirements:**

- `test_execute_moves_to_in_progress_then_done`
- `test_execute_logs_action`
- `test_execute_bronze_no_real_execution`
- `test_execute_invalid_approval_file_returns_false`

---

### 4.18 Script: scripts/setup_vault.py

**Purpose:** Automated vault initialization creating the complete folder structure and template files.

**Implements:** FR-01

**Behavior:**

```
1. Read VAULT_PATH from environment (or accept as CLI argument)
2. Validate path is writable
3. Create vault root directory if needed
4. Create all 11 state folders
5. Create /Logs/YYYY/MM directory for current date
6. Create /Inbox/attachments directory
7. Create /.internal directory (for processed IDs, lock files)
8. Write template files:
   - Dashboard.md (canonical format)
   - SYSTEM_HEALTH.md (all components "not started")
   - Config/Company_Handbook.md (full template with instructions)
   - Config/Business_Goals.md (template with placeholders)
   - .gitignore (excludes .env, .internal, attachments, sessions)
9. Report every action taken
10. Final summary: "Vault created at {path} with {n} folders and {m} files"
```

**Idempotency:**

- `mkdir(parents=True, exist_ok=True)` for all folders
- Check if file exists before writing templates — never overwrite user edits
- Log "already exists" for each item that doesn't need creation

**Test Requirements:**

- `test_setup_creates_all_folders`
- `test_setup_creates_all_template_files`
- `test_setup_idempotent_no_overwrite`
- `test_setup_missing_vault_path_raises`
- `test_setup_creates_gitignore`
- `test_setup_creates_internal_directory`

---

### 4.19 Script: scripts/health_check.py

**Purpose:** Pre-flight check that verifies all prerequisites and configuration before system startup.

**Implements:** US-02

**Checks:**

```python
CHECKS = [
    ('Python version', check_python_version),       # >= 3.13
    ('UV installed', check_uv),                       # uv --version
    ('Claude Code installed', check_claude),          # claude --version
    ('VAULT_PATH set', check_vault_path_env),         # env var exists
    ('Vault structure valid', check_vault_structure),  # all folders exist
    ('Dashboard.md exists', check_dashboard),
    ('Company_Handbook.md exists', check_handbook),
    ('Gmail credentials', check_gmail_credentials),    # env vars set
    ('DRY_RUN mode', report_dry_run_status),          # informational
    ('Disk space', check_disk_space),                  # > 1GB free
    ('Log directory writable', check_log_writable),
]
```

**Output Format:**

```
╔══════════════════════════════════════════════════════════╗
║         AI Employee — Pre-Flight Health Check           ║
╠══════════════════════════════════════════════════════════╣
║  ✅ Python version          3.13.1                      ║
║  ✅ UV installed             0.5.1                      ║
║  ✅ Claude Code installed    1.2.0                      ║
║  ✅ VAULT_PATH set           /Users/me/vault            ║
║  ✅ Vault structure          11/11 folders found        ║
║  ✅ Dashboard.md             Present                    ║
║  ✅ Company_Handbook.md      Present                    ║
║  ✅ Gmail credentials        All env vars set           ║
║  ℹ️ DRY_RUN mode             ENABLED (safe mode)        ║
║  ✅ Disk space               45.2 GB free               ║
║  ✅ Log directory            Writable                   ║
╠══════════════════════════════════════════════════════════╣
║  Result: 10/10 checks passed. System is READY.          ║
╚══════════════════════════════════════════════════════════╝
```

**Test Requirements:**

- `test_all_checks_pass_with_valid_setup`
- `test_missing_python_version_fails`
- `test_missing_vault_path_fails`
- `test_missing_claude_fails_gracefully`
- `test_output_format_readable`

---

### 4.20 File: claude/CLAUDE.md

**Purpose:** Project context file that Claude Code reads at the start of each session.

**Content Plan:**

```markdown
# CLAUDE.md

## Project: Personal AI Employee (Bronze Tier)

You are the reasoning engine for a Personal AI Employee system.
Your role is to analyze tasks and produce plans and approval requests.

## Your Environment
- Vault location: [populated by setup]
- You read files from: /Needs_Action
- You read rules from: /Config/Company_Handbook.md
- You read context from: /Config/Business_Goals.md
- You write plans to: /Plans
- You write approval requests to: /Pending_Approval

## Your Rules
1. NEVER execute external actions (send email, make payment, etc.)
2. ALWAYS produce structured output following the templates
3. ALWAYS reference Company_Handbook.md rules in your reasoning
4. ALWAYS create approval requests for any proposed external action
5. Output format must include: Analysis, Priority Assessment,
   Recommended Actions, Approval Requests

## Coding Standards (for any code you generate)
- Python 3.13+, single quotes, 100 char line length
- Type hints on all functions, Google-style docstrings
- pathlib.Path for file ops, logging module for output
- See docs/spec/CONSTITUTION.md for full standards

## Common Commands
- Run tests: uv run pytest tests/ -v
- Check lint: uv run ruff check src/ tests/
- Check types: uv run pyright src/
- Setup vault: uv run python scripts/setup_vault.py
- Health check: uv run python scripts/health_check.py
```

---

### 4.21 File: claude/SKILLS.md

**Purpose:** Agent skill catalog that Claude references for task processing.

**Content Plan:**

```markdown
# Agent Skills — Bronze Tier

## Skill: email_triage
- **Trigger:** File with `type: email` in /Needs_Action
- **Input:** Email file + Company_Handbook.md
- **Output:** Priority assessment, category, recommended response
- **Creates:** Plan file + Approval request for any reply

## Skill: file_analysis
- **Trigger:** File with `type: file` in /Needs_Action
- **Input:** File metadata + Company_Handbook.md
- **Output:** File purpose assessment, processing recommendation
- **Creates:** Plan file + Approval request for any action

## Skill: plan_generation
- **Trigger:** Any task needing multi-step processing
- **Input:** Task details + business context
- **Output:** Step-by-step plan with approval requirements
- **Creates:** PLAN_*.md in /Plans

## Skill: approval_creation
- **Trigger:** Any proposed external action
- **Input:** Action details, risk assessment
- **Output:** Structured approval request
- **Creates:** APPROVAL_REQUEST_*.md in /Pending_Approval
```

---

## Silver Tier Module Plans

> **Status:** ✅ Implemented

### 4.22 Module: mcp/client.py

**Purpose:** Generic MCP client for communicating with local MCP servers via stdio.

**Public Interface:**

```python
class MCPClient:
    """Client for communicating with MCP servers.

    Manages server lifecycle, tool calls, and error handling.
    """

    def __init__(self, log_writer: LogWriter) -> None: ...

    def start_server(self, name: str, command: list[str]) -> bool: ...
        """Start an MCP server subprocess."""

    def call_tool(
        self,
        server_name: str,
        tool_name: str,
        args: dict[str, Any],
        timeout: float = 30.0,
    ) -> dict[str, Any]: ...
        """Call a tool on an MCP server."""

    def stop_server(self, name: str) -> None: ...
        """Stop a running MCP server."""

    def list_tools(self, server_name: str) -> list[dict[str, Any]]: ...
        """List available tools on a server."""
```

**Test Requirements:**

- `test_start_server_launches_subprocess`
- `test_call_tool_returns_result`
- `test_call_tool_timeout_raises`
- `test_stop_server_terminates_process`
- `test_server_crash_recovery`
- `test_dry_run_mode_no_calls`

---

### 4.23 Module: mcp/servers/email_server.py

**Purpose:** MCP server for sending emails via Gmail API.

**Public Interface:**

```python
# MCP Tools exposed:
# - send_email(to: str, subject: str, body: str) -> dict
# - list_drafts() -> list[dict]
# - get_draft(draft_id: str) -> dict
```

**Test Requirements:**

- `test_send_email_success`
- `test_send_email_invalid_recipient`
- `test_send_email_rate_limit`
- `test_gmail_disabled_returns_unavailable`

---

### 4.24 Module: watchers/linkedin_watcher.py

**Purpose:** Watcher for LinkedIn messages and interactions.

**Public Interface:**

```python
class LinkedInWatcher(BaseWatcher):
    """Watches LinkedIn for new messages and comments."""

    def check_for_updates(self) -> list[dict[str, Any]]: ...
    def create_action_file(self, item: dict[str, Any]) -> Path: ...
```

**Test Requirements:**

- `test_check_for_updates_returns_new_messages`
- `test_create_action_file_valid_format`
- `test_handles_auth_error`

---

### 4.25 Module: mcp/servers/linkedin_server.py

**Purpose:** MCP server for posting to LinkedIn.

**Public Interface:**

```python
# MCP Tools exposed:
# - post_update(content: str) -> dict
# - get_profile() -> dict
```

**Test Requirements:**

- `test_post_update_success`
- `test_post_update_rate_limit`

---

### 4.26 Module: orchestrator/scheduler.py

**Purpose:** Cron-like scheduler for recurring tasks.

**Public Interface:**

```python
class Scheduler:
    """Manages scheduled tasks."""

    def __init__(self, vault_manager: VaultManager) -> None: ...

    def schedule_task(
        self,
        cron_expression: str,
        task_payload: dict[str, Any],
    ) -> str: ...
        """Register a scheduled task. Returns task ID."""

    def unschedule_task(self, task_id: str) -> None: ...
        """Remove a scheduled task."""

    def get_due_tasks(self) -> list[dict[str, Any]]: ...
        """Get tasks that are due for execution."""

    def load_schedules(self) -> None: ...
        """Load schedules from Config/schedules.json."""

    def save_schedules(self) -> None: ...
        """Persist schedules to Config/schedules.json."""
```

**Test Requirements:**

- `test_schedule_task_creates_entry`
- `test_get_due_tasks_returns_correct_tasks`
- `test_schedules_persist_across_restart`
- `test_cron_expression_parsing`

---

## Gold Tier Module Plans

> **Status:** 🔜 Planned

### 4.27 Module: utils/browser_safety.py

**Purpose:** Security utilities for safe web browsing with SSRF protection.

**Public Interface:**

```python
def is_safe_url(url: str) -> bool:
    """Check if URL is safe to access.

    Blocks:
    - Localhost and loopback (127.x.x.x)
    - Private networks (10.x.x.x, 172.16-31.x.x, 192.168.x.x)
    - Link-local (169.254.x.x)
    - Non-HTTP(S) schemes
    """

def clean_html(html: str) -> str:
    """Strip scripts, styles, and return clean markdown-ready text."""

def extract_text_from_html(html: str) -> str:
    """Extract readable text from HTML using BeautifulSoup."""
```

**Test Requirements:**

- `test_is_safe_url_blocks_localhost`
- `test_is_safe_url_blocks_private_ips`
- `test_is_safe_url_blocks_file_scheme`
- `test_is_safe_url_accepts_https`
- `test_clean_html_removes_scripts`
- `test_clean_html_removes_styles`

---

### 4.28 Module: mcp/servers/browser_server.py

**Purpose:** MCP server for web browsing capabilities.

**Public Interface:**

```python
# MCP Tools exposed:
# - navigate(url: str) -> dict  # Returns title + text
# - search(query: str) -> dict  # Returns top 5 results
```

**Implementation Notes:**

- Uses `requests` for HTTP
- Uses `BeautifulSoup` for HTML parsing
- Respects `is_safe_url()` for all navigation
- Configurable user-agent

**Test Requirements:**

- `test_navigate_returns_page_content`
- `test_navigate_blocks_unsafe_url`
- `test_search_returns_results`
- `test_handles_http_errors`

---

### 4.29 Module: models/research_plan.py

**Purpose:** Data model for multi-step research tasks.

**Public Interface:**

```python
@dataclass
class ResearchPlan:
    """Represents a research task with progress tracking."""

    topic: str
    status: str  # pending, in_progress, completed, failed
    queries_run: list[str]
    pages_visited: list[str]
    findings: list[dict[str, Any]]
    max_steps: int = 10
    current_step: int = 0

    def add_finding(self, source: str, content: str) -> None: ...
    def mark_query_run(self, query: str) -> None: ...
    def mark_page_visited(self, url: str) -> None: ...
    def is_complete(self) -> bool: ...

    def to_yaml(self) -> str: ...
    @classmethod
    def from_yaml(cls, yaml_str: str) -> 'ResearchPlan': ...
```

**Test Requirements:**

- `test_research_plan_creation`
- `test_add_finding`
- `test_is_complete_true_at_max_steps`
- `test_yaml_roundtrip`

---

### 4.30 Module: reasoning/skills/researcher.py

**Purpose:** Specialized reasoning loop for autonomous research.

**Public Interface:**

```python
class ResearchAgent:
    """Autonomous research agent with loop capability."""

    def __init__(
        self,
        browser_mcp: MCPClient,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def execute_research(self, plan: ResearchPlan) -> ResearchPlan:
        """Execute research loop until complete or max steps."""

    def _decide_next_action(self, plan: ResearchPlan) -> str:
        """Decide: 'search', 'navigate', or 'finalize'."""

    def _execute_search(self, plan: ResearchPlan) -> None: ...
    def _execute_navigate(self, plan: ResearchPlan) -> None: ...
    def _finalize_research(self, plan: ResearchPlan) -> None: ...
```

**Test Requirements:**

- `test_execute_research_completes_on_answer`
- `test_execute_research_stops_at_max_steps`
- `test_decide_next_action_correct`
- `test_search_updates_plan`
- `test_navigate_updates_plan`

---

### 4.31 Module: orchestrator/research_handler.py

**Purpose:** Handler for detecting and processing research requests.

**Public Interface:**

```python
class ResearchHandler:
    """Handles research request files."""

    def __init__(
        self,
        vault_manager: VaultManager,
        research_agent: ResearchAgent,
        log_writer: LogWriter,
    ) -> None: ...

    def detect_research_requests(self) -> list[Path]: ...
        """Find REQUEST_research_*.md files in /Inbox."""

    def create_research_plan(self, request_file: Path) -> Path: ...
        """Create RESEARCH_PLAN_*.md in /Plans."""

    def execute_research(self, plan_file: Path) -> Path: ...
        """Run research and create REPORT_*.md."""
```

**Test Requirements:**

- `test_detect_research_requests_finds_files`
- `test_create_research_plan_valid_format`
- `test_execute_research_creates_report`

---

## 5. Implementation Phases

### 5.1 Phase 1: Foundation ✅ Complete

**Goal:** Build the core utilities and data models that everything else depends on.

**Duration:** 3-4 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 1.1 | Project scaffolding | Nothing | `pyproject.toml`, directory structure, `.gitignore`, `.env.example` |
| 1.2 | `models/log_entry.py` | Nothing | LogEntry dataclass |
| 1.3 | `utils/security.py` | Nothing | Env var loading, DRY_RUN, sanitization |
| 1.4 | `utils/logging_config.py` | `models/log_entry.py` | Dual-output logging, LogWriter |
| 1.5 | `utils/markdown.py` | Nothing | Frontmatter parsing/generation |
| 1.6 | `utils/retry.py` | Nothing | Retry decorator |
| 1.7 | `models/task.py` | `utils/markdown.py` | Task dataclass |
| 1.8 | `models/approval.py` | `utils/markdown.py` | ApprovalRequest dataclass |
| 1.9 | `utils/vault.py` | `utils/markdown.py`, `utils/logging_config.py`, `utils/security.py` | VaultManager |
| 1.10 | `scripts/setup_vault.py` | `utils/vault.py` | Vault initialization script |
| 1.11 | `scripts/health_check.py` | `utils/security.py`, `utils/vault.py` | Prerequisites verifier |
| 1.12 | `tests/conftest.py` | All above | Shared test fixtures |

**Phase 1 Gate:** ✅ Passed

---

### 5.2 Phase 2: Perception ✅ Complete

**Goal:** Build the watcher layer that detects external events.

**Duration:** 3-4 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 2.1 | `watchers/base_watcher.py` | `utils/vault.py`, `utils/logging_config.py` | Abstract base class |
| 2.2 | `watchers/gmail_watcher.py` | `base_watcher.py`, `utils/retry.py` | Gmail polling watcher |
| 2.3 | `watchers/filesystem_watcher.py` | `base_watcher.py` | File drop watcher |

**Phase 2 Gate:** ✅ Passed

---

### 5.3 Phase 3: Reasoning ✅ Complete

**Goal:** Build the Claude Code interface for AI reasoning.

**Duration:** 2-3 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 3.1 | `reasoning/prompt_templates.py` | Nothing | Prompt template strings |
| 3.2 | `reasoning/claude_interface.py` | `prompt_templates.py`, `utils/vault.py`, `utils/retry.py` | Claude invocation wrapper |
| 3.3 | `actions/approval_handler.py` | `models/approval.py`, `utils/vault.py` | Approval file creator |
| 3.4 | `actions/action_executor.py` | `models/approval.py`, `utils/vault.py` | Bronze-tier executor (log + move) |
| 3.5 | `claude/CLAUDE.md` | Nothing | Claude project context file |
| 3.6 | `claude/SKILLS.md` | Nothing | Agent skill definitions |

**Phase 3 Gate:** ✅ Passed

---

### 5.4 Phase 4: Orchestration ✅ Complete

**Goal:** Build the central coordinator that wires everything together.

**Duration:** 3-4 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 4.1 | `orchestrator/orchestrator.py` | `utils/vault.py`, `reasoning/claude_interface.py`, `actions/*` | Central coordinator |
| 4.2 | Dashboard generation (within orchestrator) | `utils/vault.py`, `utils/markdown.py` | Auto-generated Dashboard.md |

**Phase 4 Gate:** ✅ Passed

---

### 5.5 Phase 5: Reliability ✅ Complete

**Goal:** Build the watchdog and ensure crash recovery.

**Duration:** 2-3 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 5.1 | `orchestrator/watchdog.py` | `utils/vault.py`, `utils/logging_config.py` | Process health monitor |
| 5.2 | Exception hierarchy | All modules | Consistent error types |
| 5.3 | Crash recovery logic in orchestrator | `orchestrator.py` | In_Progress orphan recovery |

**Phase 5 Gate:** ✅ Passed

---

### 5.6 Phase 6: Integration and Polish ✅ Complete

**Goal:** Wire all components into a working system, create entry point, write documentation.

**Duration:** 2-3 hours

**Status:** Complete

**Deliverables:**

| Order | Item | Depends On | Key Output |
|-------|------|-----------|------------|
| 6.1 | `src/ai_employee/__main__.py` | All modules | System entry point (`python -m ai_employee`) |
| 6.2 | Integration tests | All modules | End-to-end workflow tests |
| 6.3 | README.md | All modules | Setup instructions, architecture, quickstart |
| 6.4 | Final `CLAUDE.md` update | All modules | Current project context |
| 6.5 | Coverage report | All tests | ≥ 70% verification |

**Phase 6 Gate:** ✅ Passed (= Bronze Tier Complete)

---

## Silver Tier Implementation Phases

> **Status:** ✅ Complete

### 5.7 Phase 7: External Connectivity (MCP) ✅

**Goal:** Enable real-world actions via MCP servers.

**Duration:** 3-4 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 7.1 | `mcp/client.py` | `utils/logging_config.py` | Generic MCP client |
| 7.2 | `mcp/servers/email_server.py` | `mcp/client.py` | Email MCP server |
| 7.3 | `watchers/linkedin_watcher.py` | `watchers/base_watcher.py` | LinkedIn watcher |
| 7.4 | `mcp/servers/linkedin_server.py` | `mcp/client.py` | LinkedIn MCP server |

**Phase 7 Gate:** ✅ Passed

---

### 5.8 Phase 8: Scheduling & Automation ✅

**Goal:** Enable cron-like scheduling for recurring tasks.

**Duration:** 2-3 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 8.1 | `orchestrator/scheduler.py` | `utils/vault.py` | Cron-like scheduler |
| 8.2 | Default schedules | `orchestrator/scheduler.py` | Recurring growth task |

**Phase 8 Gate:** ✅ Passed

---

### 5.9 Phase 9: Silver Polish ✅

**Goal:** Enhanced action execution and integration testing.

**Duration:** 2-3 hours

**Status:** Complete

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 9.1 | `actions/action_executor.py` (enhanced) | `mcp/client.py` | Real execution via MCP |
| 9.2 | `tests/integration/test_silver_smoke.py` | All Silver modules | Silver smoke test |

**Phase 9 Gate:** ✅ Passed (= Silver Tier Complete)

---

## Gold Tier Implementation Phases

> **Status:** 🔜 Planned (Next Phase)

### 5.10 Phase 10: Browser Infrastructure 🔜

**Goal:** Give the AI eyes on the web.

**Duration:** 3-4 hours

**Status:** Planned

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 10.1 | `utils/browser_safety.py` | Nothing | SSRF protection, HTML cleaning |
| 10.2 | `mcp/servers/browser_server.py` | `utils/browser_safety.py`, `mcp/client.py` | Browser MCP server |

**Phase 10 Gate:**

- [ ] SSRF protection blocks unsafe URLs
- [ ] Browser MCP navigates and searches
- [ ] All tests pass

---

### 5.11 Phase 11: Reasoning Upgrade (Deep Research) 🔜

**Goal:** Enable autonomous multi-step research.

**Duration:** 4-5 hours

**Status:** Planned

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 11.1 | `models/research_plan.py` | `utils/markdown.py` | Research plan model |
| 11.2 | `reasoning/skills/researcher.py` | `models/research_plan.py`, `mcp/servers/browser_server.py` | Research agent skill |

**Phase 11 Gate:**

- [ ] Research plan stores state
- [ ] Research agent loops to completion
- [ ] All tests pass

---

### 5.12 Phase 12: Orchestration & UI 🔜

**Goal:** Integrate research into main orchestrator.

**Duration:** 2-3 hours

**Status:** Planned

**Deliverables:**

| Order | Module | Depends On | Key Output |
|-------|--------|-----------|------------|
| 12.1 | `orchestrator/research_handler.py` | `reasoning/skills/researcher.py`, `orchestrator/orchestrator.py` | Research request handler |
| 12.2 | `tests/integration/test_gold_research.py` | All Gold modules | Gold smoke test |

**Phase 12 Gate:**

- [ ] Research requests detected and processed
- [ ] Reports generated automatically
- [ ] All tests pass (= Gold Tier Complete)

**Entry Point Implementation:**

```python
# src/ai_employee/__main__.py
"""Entry point for the Personal AI Employee system."""

import signal
import sys
from pathlib import Path

from ai_employee.utils.security import load_env_var, validate_vault_path
from ai_employee.utils.logging_config import setup_logging
from ai_employee.utils.vault import VaultManager
# ... other imports


def main() -> int:
    """Start the AI Employee system."""
    # 1. Load configuration
    vault_path = validate_vault_path(Path(load_env_var('VAULT_PATH')))

    # 2. Setup logging
    setup_logging(vault_path)

    # 3. Initialize vault manager
    vault_manager = VaultManager(vault_path, log_writer)

    # 4. Validate vault structure
    issues = vault_manager.validate_structure()
    if issues:
        logger.error('Vault structure invalid: %s', issues)
        return 1

    # 5. Initialize components
    gmail_watcher = GmailWatcher(...)
    fs_watcher = FilesystemWatcher(...)
    orchestrator = Orchestrator(...)
    watchdog = Watchdog(...)

    # 6. Register signal handlers
    def shutdown(signum, frame):
        logger.info('Shutdown signal received')
        gmail_watcher.stop()
        fs_watcher.stop()
        orchestrator.stop()
        watchdog.stop()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    # 7. Start processes
    # (spawn as threads or subprocesses)
    ...

    return 0


if __name__ == '__main__':
    sys.exit(main())
```

**Phase 6 Gate (= Bronze Tier Complete):**

- [ ] System starts with `uv run python -m ai_employee`
- [ ] Full lifecycle demo works (email → inbox → reasoning → approval → done)
- [ ] File drop lifecycle works
- [ ] Dashboard shows accurate system state
- [ ] Error recovery works (kill process → auto restart)
- [ ] Approval expiry works
- [ ] ≥ 70% test coverage
- [ ] README with complete setup instructions
- [ ] Clean ruff + pyright

---

## 6. Dependency Graph

```
                    ┌──────────────────┐
                    │  __main__.py     │
                    │  (entry point)   │
                    └────────┬─────────┘
                             │
              ┌──────────────┼──────────────────────┐
              │              │                      │
              ▼              ▼                      ▼
    ┌─────────────┐  ┌──────────────┐     ┌──────────────┐
    │  Watchers    │  │ Orchestrator │     │  Watchdog    │
    │             │  │              │     │              │
    │ gmail       │  │ orchestrator │     │  watchdog    │
    │ filesystem  │  │              │     │              │
    └──────┬──────┘  └───────┬──────┘     └──────┬───────┘
           │                 │                    │
           │         ┌───────┼───────┐            │
           │         │       │       │            │
           │         ▼       ▼       ▼            │
           │  ┌──────────┐ ┌─────────────┐        │
           │  │Reasoning │ │  Actions    │        │
           │  │          │ │             │        │
           │  │ claude_  │ │ approval_   │        │
           │  │ interface│ │ handler     │        │
           │  │ prompt_  │ │ action_     │        │
           │  │ templates│ │ executor    │        │
           │  └────┬─────┘ └──────┬──────┘        │
           │       │              │               │
           └───────┼──────────────┼───────────────┘
                   │              │
           ┌───────┼──────────────┼─────────┐
           │       │              │         │
           ▼       ▼              ▼         ▼
    ┌─────────────────────────────────────────────┐
    │              Models                         │
    │  task.py  │  approval.py  │  log_entry.py   │
    └──────────────────┬──────────────────────────┘
                       │
                       ▼
    ┌─────────────────────────────────────────────┐
    │              Utils                          │
    │  vault.py    │  markdown.py  │  retry.py    │
    │  security.py │  logging_config.py           │
    └─────────────────────────────────────────────┘
```

**Import Direction: Always downward.** Upper layers may import from lower layers but never the reverse.

**Cross-layer imports forbidden:**

- Watchers may NOT import from Orchestrator
- Reasoning may NOT import from Watchers
- Actions may NOT import from Watchers or Orchestrator
- Models may NOT import from Utils (except `markdown.py` for serialization helpers)
- Utils may NOT import from any upper layer

---

## 7. Data Schemas and Contracts

### 7.1 Frontmatter YAML Schemas

**Task File (all types):**

```yaml
# Required — all task types
type: string        # Enum: email | file | system_alert | task
created: string     # ISO-8601 UTC: "2026-01-07T10:30:00Z"
status: string      # Enum: pending | needs_action | planned | pending_approval |
                    #       approved | rejected | in_progress | done | error
priority: string    # Enum: low | medium | high | critical
source: string      # Component name: gmail_watcher | filesystem_watcher | orchestrator | claude | human

# Optional — common
assigned_to: string | null     # claude | human
completed: string | null       # ISO-8601 UTC
error: string | null           # Error description
related_plan: string | null    # Relative path: Plans/PLAN_abc_2026-01-07.md
related_approval: string | null # Relative path

# Optional — email type
from: string | null            # Sender email
subject: string | null         # Email subject
message_id: string | null      # Gmail message ID

# Optional — file type
original_name: string | null   # Original filename
original_path: string | null   # Full original path
file_size_bytes: int | null    # Size in bytes
file_extension: string | null  # Extension including dot: .pdf
```

**Approval Request File:**

```yaml
type: approval_request          # Always this value
action_type: string             # Enum: email_reply | email_send | file_process | payment | social_post
created: string                 # ISO-8601 UTC
status: string                  # Enum: pending | approved | rejected | expired
priority: string                # Enum: low | medium | high | critical
expires: string                 # ISO-8601 UTC (created + 24h default)
risk_level: string              # Enum: low | medium | high
related_plan: string | null     # Path to Plan file
related_task: string | null     # Path to original task file
amount: float | null            # Financial amount
recipient: string | null        # Action target
reason: string | null           # Rejection/expiry reason
approved_by: string | null      # Always "human" in Bronze
approved_at: string | null      # ISO-8601 UTC
```

### 7.2 Log Entry JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["timestamp", "component", "action", "result"],
  "properties": {
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "ISO-8601 UTC timestamp"
    },
    "component": {
      "type": "string",
      "enum": ["gmail_watcher", "filesystem_watcher", "orchestrator",
               "claude_interface", "action_executor", "watchdog", "system"]
    },
    "action": {
      "type": "string",
      "description": "Descriptive action name (snake_case)"
    },
    "input": {
      "type": ["object", "null"],
      "description": "Relevant input data"
    },
    "output": {
      "type": ["object", "null"],
      "description": "Relevant output data"
    },
    "result": {
      "type": "string",
      "enum": ["success", "failure", "skipped", "retry", "pending_approval"]
    },
    "error": {
      "type": ["string", "null"],
      "description": "Error message if result is failure"
    },
    "duration_ms": {
      "type": ["integer", "null"],
      "minimum": 0,
      "description": "Operation duration in milliseconds"
    },
    "dry_run": {
      "type": "boolean",
      "description": "Whether this was a DRY_RUN execution"
    }
  }
}
```

### 7.3 Configuration Schema

**pyproject.toml `[tool.ai-employee]` section:**

```toml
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

**Reading configuration:**

```python
# Use tomllib (stdlib 3.11+) to read pyproject.toml
import tomllib

def load_config() -> dict[str, Any]:
    """Load configuration from pyproject.toml."""
    pyproject_path = Path(__file__).parent.parent.parent / 'pyproject.toml'
    if pyproject_path.exists():
        with open(pyproject_path, 'rb') as f:
            data = tomllib.load(f)
        return data.get('tool', {}).get('ai-employee', {})
    return {}
```

---

## 8. Error Handling Strategy

### 8.1 Exception Hierarchy

```
AIEmployeeError (base)
├── TransientError          # Retry with backoff
│   ├── NetworkTimeoutError
│   ├── RateLimitError
│   └── ServiceUnavailableError
├── AuthenticationError     # Pause component, alert human
│   ├── TokenExpiredError
│   └── CredentialInvalidError
├── ConfigurationError      # Fail at startup
│   ├── MissingEnvVarError
│   ├── InvalidVaultPathError
│   └── MissingConfigFileError
├── VaultError              # Data integrity issues
│   ├── InvalidTransitionError
│   ├── MalformedFrontmatterError
│   ├── FileNotFoundInVaultError
│   └── ImmutableFileError (write to /Done)
├── ActionError             # Action execution failures
│   └── DryRunError         # Action blocked by DRY_RUN
└── ReasoningError          # Claude-specific errors
    ├── ClaudeTimeoutError
    ├── ClaudeUnavailableError
    └── ResponseParseError
```

**Location:** `src/ai_employee/exceptions.py` (single file for all exceptions)

### 8.2 Retry Strategy per Component

| Component | Error Type | Strategy | Max Attempts | Backoff |
|-----------|-----------|----------|-------------|---------|
| Gmail Watcher | Network timeout | Retry with backoff | 3 | 1s, 2s, 4s |
| Gmail Watcher | Rate limit (429) | Retry with longer backoff | 3 | 30s, 60s, 120s |
| Gmail Watcher | Auth failure | Create alert, continue loop | 1 | N/A |
| Filesystem Watcher | Permission denied | Log error, skip file | 1 | N/A |
| Claude Interface | Timeout | Retry once | 2 | 30s |
| Claude Interface | Not found | Raise ConfigurationError | 1 | N/A |
| Orchestrator | VaultError | Log, skip file, continue | 1 | N/A |
| Orchestrator | Any other | Log, continue to next cycle | 1 | N/A |

### 8.3 Failure Mode Analysis

| Failure | Detection | Response | Data Impact |
|---------|-----------|----------|-------------|
| Gmail API down | `TransientError` from API call | Retry 3x → queue, continue next cycle | No loss — emails stay in Gmail |
| Token expired | `AuthenticationError` from API | Alert file, pause Gmail watcher | No loss — emails stay in Gmail |
| Claude timeout | `subprocess.TimeoutExpired` | File stays in `/Needs_Action`, retry next cycle | No loss — file preserved |
| Claude not installed | `FileNotFoundError` on subprocess | `ConfigurationError` → fail startup | N/A — system won't start |
| Disk full | `OSError` on file write | Alert, stop watchers (prevent more writes) | In-memory items lost, disk items safe |
| Vault deleted | `FileNotFoundError` on scan | Alert, stop system | All vault data lost |
| Corrupt YAML | `yaml.YAMLError` during parse | Mark file `status: error`, skip | File preserved, needs manual fix |
| Orchestrator crash | Watchdog detects missing PID | Auto-restart (up to 3x) | In-progress files recovered on restart |
| Lock file stale | PID check fails (`os.kill`) | Remove lock, acquire new | No impact |
| Power loss | System down, no shutdown hook | On restart: recover In_Progress, re-scan all | No loss — all state on disk |

---

## 9. Testing Strategy

### 9.1 Test Infrastructure Setup

**pytest Configuration in `pyproject.toml`:**

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
markers = [
    "unit: Fast tests, no I/O",
    "integration: Filesystem-based tests",
    "slow: Tests taking >5 seconds",
    "requires_api: Needs live API credentials",
]
addopts = [
    "--strict-markers",
    "-v",
    "--tb=short",
    "--cov=src/ai_employee",
    "--cov-report=term-missing",
    "--cov-fail-under=70",
]
filterwarnings = [
    "error",
    "ignore::DeprecationWarning",
]
```

**Coverage Configuration:**

```toml
[tool.coverage.run]
source = ["src/ai_employee"]
omit = ["*/tests/*", "*/__main__.py"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if __name__ == .__main__.",
    "if TYPE_CHECKING:",
    "pass",
]
show_missing = true
```

### 9.2 Test Plan per Module

| Module | Unit Tests | Integration Tests | Mock Dependencies |
|--------|-----------|------------------|-------------------|
| `utils/vault.py` | 12+ tests | 3 (full lifecycle) | LogWriter |
| `utils/markdown.py` | 14+ tests | 0 | None |
| `utils/retry.py` | 8+ tests | 0 | time.sleep (patched) |
| `utils/security.py` | 15+ tests | 0 | os.environ (monkeypatch) |
| `utils/logging_config.py` | 9+ tests | 1 (file creation) | None |
| `models/task.py` | 9+ tests | 0 | None |
| `models/approval.py` | 8+ tests | 0 | None |
| `models/log_entry.py` | 4+ tests | 0 | None |
| `watchers/base_watcher.py` | 7+ tests | 0 | VaultManager, LogWriter |
| `watchers/gmail_watcher.py` | 13+ tests | 0 | Gmail API service |
| `watchers/filesystem_watcher.py` | 10+ tests | 2 (file drops) | None (uses tmp_path) |
| `orchestrator/orchestrator.py` | 15+ tests | 3 (lifecycle) | ClaudeInterface |
| `orchestrator/watchdog.py` | 10+ tests | 0 | subprocess, os.kill |
| `reasoning/claude_interface.py` | 10+ tests | 0 | subprocess.run |
| `reasoning/prompt_templates.py` | 6+ tests | 0 | None |
| `actions/approval_handler.py` | 8+ tests | 0 | VaultManager |
| `actions/action_executor.py` | 4+ tests | 1 (lifecycle) | VaultManager |
| `scripts/setup_vault.py` | 6+ tests | 0 | None (uses tmp_path) |
| `scripts/health_check.py` | 5+ tests | 0 | Various (monkeypatch) |
| **Total** | **~160+ tests** | **~10 tests** | |

### 9.3 Integration Test Scenarios

**Scenario 1: Email Full Lifecycle**

```python
def test_email_full_lifecycle(sample_vault, mock_gmail_service):
    """Test: email detection → triage → reasoning → approval → completion."""
    # Setup
    vault_manager = VaultManager(sample_vault, log_writer)
    # ... initialize all components with mocks

    # 1. Gmail watcher creates file in Inbox
    gmail_watcher.create_action_file(mock_email)
    assert (sample_vault / 'Inbox' / 'EMAIL_test001_2026-01-07.md').exists()

    # 2. Orchestrator moves to Needs_Action
    orchestrator._process_inbox()
    assert (sample_vault / 'Needs_Action' / 'EMAIL_test001_2026-01-07.md').exists()

    # 3. Orchestrator triggers Claude (mocked)
    orchestrator._process_needs_action()
    assert len(list((sample_vault / 'Plans').glob('*.md'))) == 1
    assert len(list((sample_vault / 'Pending_Approval').glob('*.md'))) == 1

    # 4. Simulate human approval (move file)
    approval_file = next((sample_vault / 'Pending_Approval').glob('*.md'))
    approval_file.rename(sample_vault / 'Approved' / approval_file.name)

    # 5. Orchestrator processes approval
    orchestrator._process_approved()
    assert len(list((sample_vault / 'Done').glob('*.md'))) >= 1

    # 6. Verify logs exist
    log_files = list((sample_vault / 'Logs').rglob('*.jsonl'))
    assert len(log_files) >= 1
```

**Scenario 2: Approval Expiry**

```python
def test_approval_expiry(sample_vault):
    """Test: approval older than 24h auto-moves to Rejected."""
    # Create approval file with expired timestamp
    # Run orchestrator._check_expired_approvals()
    # Verify file moved to Rejected with reason: expired
```

**Scenario 3: Crash Recovery**

```python
def test_crash_recovery(sample_vault):
    """Test: files in In_Progress are recovered on startup."""
    # Place file in In_Progress (simulating crash)
    # Start orchestrator
    # Verify _recover_in_progress() handles the file
```

---

## 10. Security Implementation

### 10.1 Credential Flow

```
Startup:
  .env file → python-dotenv → os.environ → security.load_env_var() → in-memory only
                                                    │
                                                    ├── Gmail credentials → GmailWatcher.__init__
                                                    ├── VAULT_PATH → VaultManager.__init__
                                                    └── DRY_RUN → security.is_dry_run()

Runtime:
  - Credentials live in memory (process space) only
  - Never written to vault files
  - Never logged (even in DEBUG mode)
  - Never passed to Claude Code subprocess
  - On process death → credentials gone from memory (safe)
```

### 10.2 Input Sanitization

**File Name Sanitization:**

```python
import re

def sanitize_filename(name: str, max_length: int = 100) -> str:
    """Sanitize a string for safe use as a filename."""
    # Remove path separators (prevent traversal)
    name = name.replace('/', '_').replace('\\', '_')
    # Remove parent directory references
    name = name.replace('..', '_')
    # Replace spaces with underscores
    name = name.replace(' ', '_')
    # Keep only safe characters
    name = re.sub(r'[^a-zA-Z0-9_.\-]', '', name)
    # Truncate
    if len(name) > max_length:
        name = name[:max_length]
    # Don't allow empty or dot-only names
    if not name or name.startswith('.'):
        name = 'unnamed_' + name
    return name
```

**Email Content Handling:**

- Email content is stored as-is in the Markdown body (not interpreted as code)
- Email addresses in file body: stored as-is (needed for processing)
- Email addresses in logs and Dashboard: masked via `mask_email()`
- No HTML rendering — all content treated as plain text in Markdown

### 10.3 DRY_RUN Implementation

```python
# DRY_RUN enforcement pattern used across all action modules

class DryRunError(ActionError):
    """Raised when an action is blocked by DRY_RUN mode."""
    pass

def require_live_mode(action_description: str) -> None:
    """Guard function called before any external action."""
    if is_dry_run():
        raise DryRunError(
            f'[DRY RUN] Blocked action: {action_description}. '
            f'Set DRY_RUN=false to enable real execution.'
        )

# Usage in action executor:
def _execute_email_send(self, details: dict) -> bool:
    require_live_mode(f'Send email to {details["recipient"]}')
    # ... actual send logic (Silver tier)
```

**DRY_RUN behavior by component:**

| Component | DRY_RUN=true | DRY_RUN=false |
|-----------|-------------|---------------|
| Gmail Watcher | Still polls (read-only) | Same |
| Filesystem Watcher | Still monitors (read-only) | Same |
| Claude Interface | Still invokes Claude (reasoning is safe) | Same |
| Orchestrator | Full internal processing | Same |
| Action Executor | Logs "[DRY RUN]", moves to Done | Executes real action (Silver+) |

---

## 11. Configuration Architecture

### 11.1 Configuration Sources

```
Priority 1 (highest): Environment Variables
  └── Secrets: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN
  └── Paths: VAULT_PATH
  └── Modes: DRY_RUN, LOG_LEVEL
  └── Loaded by: python-dotenv from .env file

Priority 2: Company_Handbook.md (in vault)
  └── Behavioral rules (communication style, contact priorities)
  └── Approval thresholds (Bronze: everything needs approval)
  └── Forbidden actions
  └── Read by: Claude Interface at each reasoning invocation
  └── Parsed as: raw Markdown string (Claude interprets it)

Priority 3: pyproject.toml [tool.ai-employee]
  └── Technical defaults (intervals, limits, timeouts)
  └── Read by: Configuration loader at startup
  └── Parsed by: tomllib (stdlib)

Priority 4 (lowest): Hardcoded defaults in code
  └── Used only when config sources are missing
  └── Must be documented with comment explaining the default
  └── Examples: DEFAULT_CHECK_INTERVAL = 120
```

### 11.2 pyproject.toml Settings

```toml
[project]
name = "ai-employee"
version = "0.1.0"
description = "Personal AI Employee - Local-first autonomous agent"
requires-python = ">=3.13"
dependencies = [
    "google-api-python-client>=2.0,<3.0",
    "google-auth>=2.0,<3.0",
    "google-auth-oauthlib>=1.0,<2.0",
    "watchdog>=4.0,<5.0",
    "pyyaml>=6.0,<7.0",
    "python-dotenv>=1.0,<2.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0,<9.0",
    "pytest-cov>=5.0,<6.0",
    "pytest-mock>=3.0,<4.0",
    "ruff>=0.8.0",
    "pyright>=1.1",
]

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

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "N", "UP", "B", "A", "SIM", "TCH", "RUF"]
ignore = ["E501"]

[tool.ruff.format]
quote-style = "single"

[tool.pyright]
pythonVersion = "3.13"
typeCheckingMode = "strict"
reportMissingTypeStubs = false

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = [
    "unit: Fast tests, no I/O",
    "integration: Filesystem-based tests",
    "slow: Tests taking >5 seconds",
    "requires_api: Needs live API credentials",
]
addopts = [
    "--strict-markers",
    "-v",
    "--tb=short",
    "--cov=src/ai_employee",
    "--cov-report=term-missing",
    "--cov-fail-under=70",
]
```

---

## 12. Deployment and Operations

### 12.1 Local Development Setup

```bash
# 1. Clone repository
git clone <repo-url>
cd AI_Employee

# 2. Install dependencies
uv sync --dev

# 3. Create .env file
cp .env.example .env
# Edit .env with your actual credentials

# 4. Setup vault
uv run python scripts/setup_vault.py

# 5. Run health check
uv run python scripts/health_check.py

# 6. Run tests
uv run pytest

# 7. Start the system
uv run python -m ai_employee
```

### 12.2 Process Management

**Bronze Tier: Simple subprocess model**

The entry point (`__main__.py`) spawns watchers and orchestrator as child threads or processes. The main process acts as the watchdog.

```python
# Simplified process management for Bronze

import threading

def main():
    threads = []

    # Start Gmail Watcher thread
    gmail_thread = threading.Thread(
        target=gmail_watcher.run,
        name='gmail_watcher',
        daemon=True,
    )
    threads.append(gmail_thread)

    # Start Filesystem Watcher thread
    fs_thread = threading.Thread(
        target=fs_watcher.run,
        name='filesystem_watcher',
        daemon=True,
    )
    threads.append(fs_thread)

    # Start Orchestrator thread
    orch_thread = threading.Thread(
        target=orchestrator.run,
        name='orchestrator',
        daemon=True,
    )
    threads.append(orch_thread)

    # Start all
    for t in threads:
        t.start()

    # Main thread acts as watchdog
    watchdog.register_threads(threads)
    watchdog.run()  # Blocks until shutdown signal
```

**Note on Threads vs Processes:**

For Bronze, threading is simpler (shared memory, easier debugging). The GIL is not a concern because:
- Watchers spend most time sleeping (`time.sleep`)
- Network I/O releases the GIL
- File I/O releases the GIL
- Claude subprocess runs in its own process anyway

For Silver+ or if performance is a concern, switch to `multiprocessing`.

### 12.3 Startup Sequence

```
Step 1: Load environment variables (.env → os.environ)
Step 2: Configure logging (console + JSONL file)
Step 3: Validate VAULT_PATH (exists, writable, has structure)
Step 4: Create VaultManager instance
Step 5: Validate vault structure (create missing folders)
Step 6: Validate config files (Company_Handbook.md exists)
Step 7: Check Claude Code availability (claude --version)
Step 8: Initialize components:
        a. LogWriter
        b. GmailWatcher (with credential validation)
        c. FilesystemWatcher (create drop folder if needed)
        d. ClaudeInterface
        e. ApprovalHandler
        f. ActionExecutor
        g. Orchestrator
Step 9: Register signal handlers (SIGTERM, SIGINT)
Step 10: Start component threads
Step 11: Log startup to /Logs
Step 12: Update SYSTEM_HEALTH.md (all components starting)
Step 13: Update Dashboard.md (initial state)
Step 14: Enter watchdog loop (main thread)
```

**Maximum startup time: 30 seconds.** If any step fails, log the error and exit with non-zero code.

### 12.4 Shutdown Sequence

```
Step 1: Signal received (SIGTERM/SIGINT) or watchdog.stop() called
Step 2: Set global shutdown flag
Step 3: Call stop() on each component (sets their _running = False)
Step 4: Wait for current operations to complete (max 30s)
Step 5: Write SHUTDOWN_STATE.md:
        - Timestamp
        - Items in each folder
        - Components that were running
        - Reason for shutdown
Step 6: Update SYSTEM_HEALTH.md (all components: ⚪ Not Started)
Step 7: Log shutdown to /Logs
Step 8: Join all threads (with timeout)
Step 9: Clean up PID files / lock files
Step 10: Exit with code 0 (clean) or 1 (forced)
```

---

## 13. Technical Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation | Detection |
|---|------|-----------|--------|-----------|-----------|
| TR-1 | Gmail API changes breaking watcher | Low | High | Pin `google-api-python-client` major version; wrap API calls in try/except with clear errors | Auth or API errors in logs |
| TR-2 | YAML parsing inconsistencies | Medium | Medium | Use `yaml.safe_load` exclusively; validate frontmatter on every read; quarantine corrupt files | `MalformedFrontmatterError` in logs |
| TR-3 | Race condition: two components writing same folder | Low (Bronze) | Medium | Unique filenames per source; orchestrator is single mover; atomic rename pattern | Duplicate files in folder (health check) |
| TR-4 | Claude Code output format varies | High | Medium | Fuzzy parsing with fallback; if structured parsing fails, use raw output as plan | `ResponseParseError` logged, fallback used |
| TR-5 | `watchdog` library missing events on some OS | Low | Medium | Supplementary periodic scan as backup; log detection method used | Compare watcher file count vs folder scan count |
| TR-6 | Subprocess deadlock on Claude invocation | Low | High | Use `subprocess.run` with `timeout`; never use `Popen.wait()` without timeout | Process hangs, watchdog detects |
| TR-7 | Log file grows too large | Low | Low | Rotate by date (one file per day); archive old logs; monitor disk space | `disk_space_warning` in health check |
| TR-8 | Thread death without exception | Low | High | Watchdog checks thread.is_alive(); daemon threads = auto-cleanup on exit | Thread count drops in watchdog check |
| TR-9 | User edits files mid-processing | Medium | Medium | Orchestrator reads once, validates, processes; file locked during move | `VaultError` on conflict |
| TR-10 | Python 3.13 compatibility with dependencies | Low | High | Pin versions; test on target Python version; `uv` manages exact resolution | Import errors at startup |

---

## 14. Definition of Technical Done

### Bronze Tier — Complete ✅

**The Bronze tier is technically complete when:**

**Functionality:**
- [x] `uv run python scripts/setup_vault.py` creates valid vault
- [x] `uv run python scripts/health_check.py` passes all checks
- [x] `uv run python -m ai_employee` starts all components
- [x] Gmail Watcher creates `.md` files in `/Inbox` for new emails
- [x] Filesystem Watcher creates `.md` files for dropped files
- [x] Orchestrator processes `/Inbox` → `/Needs_Action` → Claude → `/Plans` + `/Pending_Approval`
- [x] Human can approve by moving file to `/Approved`
- [x] Approved files move through `/In_Progress` → `/Done`
- [x] Stale approvals expire after 24h → `/Rejected`
- [x] `Dashboard.md` shows accurate system state
- [x] `SYSTEM_HEALTH.md` shows component status
- [x] Crash recovery works (orphaned `/In_Progress` files)
- [x] Graceful shutdown preserves state

**Quality:**
- [x] `uv run pytest` — all tests pass
- [x] `uv run pytest --cov` — ≥ 70% coverage
- [x] `uv run ruff check src/ tests/` — zero warnings
- [x] `uv run ruff format --check src/ tests/` — zero reformats needed
- [x] `uv run pyright src/` — zero errors
- [x] All functions have type hints
- [x] All public functions have docstrings
- [x] No bare `except:` clauses
- [x] No `print()` in production code
- [x] DRY_RUN mode works correctly

**Documentation:**
- [x] `README.md` with setup instructions and architecture overview
- [x] `claude/CLAUDE.md` with current project context
- [x] `claude/SKILLS.md` with Bronze skill definitions
- [x] `.env.example` documenting all required variables
- [x] `docs/spec/CONSTITUTION.md` current
- [x] `docs/spec/SPECIFICATION.md` current
- [x] `docs/spec/PLAN.md` current (this document)
- [x] `docs/spec/TASKS.md` with all tasks marked complete

**Security:**
- [x] No secrets in version control (verified by `.gitignore`)
- [x] DRY_RUN=true by default
- [x] All external inputs sanitized
- [x] Sensitive data masked in logs
- [x] Approval required for all external actions

---

### Silver Tier — Complete ✅

**The Silver tier is technically complete when:**

**Functionality:**
- [x] MCP Client starts and communicates with servers
- [x] Email MCP Server sends emails (in live mode)
- [x] LinkedIn Watcher creates tasks for new interactions
- [x] LinkedIn Server posts updates (in live mode)
- [x] Scheduler triggers tasks at scheduled times
- [x] Recurring growth task generated automatically
- [x] Action Executor routes to correct MCP server

**Quality:**
- [x] All Silver tests pass
- [x] Coverage maintained ≥ 70%
- [x] Zero ruff warnings
- [x] Zero pyright errors

---

### Gold Tier — Planned 🔜

**The Gold tier will be technically complete when:**

**Functionality:**
- [ ] Browser Safety blocks unsafe URLs (SSRF protection)
- [ ] Browser MCP navigates and searches web pages
- [ ] Research Plan model stores multi-step research state
- [ ] Research Agent loops until answer found or max steps
- [ ] Research Request Handler detects and processes requests
- [ ] Reports generated in `/Briefings/`
- [ ] Gold smoke test passes

**Quality:**
- [ ] All Gold tests pass
- [ ] Coverage maintained ≥ 70%
- [ ] Zero ruff warnings
- [ ] Zero pyright errors

---

*This plan describes HOW to build the system. For WHAT to build, see SPECIFICATION.md. For coding standards, see CONSTITUTION.md. For the ordered task list derived from this plan, see TASKS.md.*
```