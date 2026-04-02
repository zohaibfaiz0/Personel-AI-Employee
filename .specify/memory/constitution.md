```markdown
# CONSTITUTION.md
# Personal AI Employee — Project Constitution

> **Version:** 0.1.0-bronze
> **Created:** 2026-01-07
> **Last Amended:** 2026-01-07
> **Status:** Active
> **Current Tier:** Bronze (Foundation)

---

## Table of Contents

1. [Project Identity](#1-project-identity)
2. [Governing Principles](#2-governing-principles)
   - 2.1 [Local-First Always](#21-local-first-always)
   - 2.2 [File System as Message Queue](#22-file-system-as-message-queue)
   - 2.3 [Human-in-the-Loop is Non-Negotiable](#23-human-in-the-loop-is-non-negotiable)
   - 2.4 [Graceful Degradation Over Silent Failure](#24-graceful-degradation-over-silent-failure)
   - 2.5 [Auditable by Default](#25-auditable-by-default)
   - 2.6 [Progressive Tier Compatibility](#26-progressive-tier-compatibility)
   - 2.7 [Security by Design](#27-security-by-design)
   - 2.8 [Separation of Concerns](#28-separation-of-concerns)
3. [Code Quality Standards](#3-code-quality-standards)
   - 3.1 [Project Structure](#31-project-structure)
   - 3.2 [Python Standards](#32-python-standards)
   - 3.3 [Naming Conventions](#33-naming-conventions)
   - 3.4 [Error Handling Patterns](#34-error-handling-patterns)
   - 3.5 [Configuration Management](#35-configuration-management)
   - 3.6 [Dependency Management](#36-dependency-management)
4. [Testing Standards](#4-testing-standards)
   - 4.1 [Testing Philosophy](#41-testing-philosophy)
   - 4.2 [Test Structure](#42-test-structure)
   - 4.3 [Required Test Categories](#43-required-test-categories)
   - 4.4 [Test Fixtures](#44-test-fixtures)
   - 4.5 [Test-Driven Workflow](#45-test-driven-workflow)
5. [User Experience Consistency](#5-user-experience-consistency)
   - 5.1 [Vault File Format Standard](#51-vault-file-format-standard)
   - 5.2 [Dashboard.md Contract](#52-dashboardmd-contract)
   - 5.3 [Company_Handbook.md Contract](#53-company_handbookmd-contract)
   - 5.4 [Console Output Standards](#54-console-output-standards)
6. [Performance Requirements](#6-performance-requirements)
   - 6.1 [Response Time Targets](#61-response-time-targets)
   - 6.2 [Resource Constraints](#62-resource-constraints)
   - 6.3 [Startup and Shutdown](#63-startup-and-shutdown)
7. [Security Architecture](#7-security-architecture)
   - 7.1 [Defense in Depth](#71-defense-in-depth)
   - 7.2 [Data Classification](#72-data-classification)
   - 7.3 [Permission Boundaries](#73-permission-boundaries)
8. [Development Workflow](#8-development-workflow)
   - 8.1 [Git Practices](#81-git-practices)
   - 8.2 [Definition of Done](#82-definition-of-done)
   - 8.3 [CLAUDE.md Standards](#83-claudemd-standards)
   - 8.4 [Spec-Driven Development Workflow](#84-spec-driven-development-workflow)
9. [Tier Progression Gates](#9-tier-progression-gates)
10. [Ethics and Responsible Automation](#10-ethics-and-responsible-automation)
11. [Amendment Process](#11-amendment-process)

---

## 1. Project Identity

| Field | Value |
|-------|-------|
| **Project Name** | Personal AI Employee (Digital FTE) |
| **Tagline** | Your life and business on autopilot. Local-first, agent-driven, human-in-the-loop. |
| **Current Tier** | Bronze (Foundation) |
| **Progression Path** | Bronze → Silver → Gold → Platinum |
| **Primary Language** | Python 3.13+ |
| **Secondary Language** | Node.js 24+ LTS (MCP servers, Silver tier+) |
| **Reasoning Engine** | Claude Code |
| **Knowledge Base** | Obsidian (local Markdown vault) |
| **Package Manager** | UV (Python) |
| **Version Control** | Git via GitHub Desktop |

### What This Project Is

An autonomous AI agent that operates 24/7, managing personal and business affairs through a local-first architecture. It perceives events (email, messages, file drops), reasons about them (Claude Code), and takes action (MCP servers) — all governed by human-in-the-loop approval for sensitive operations.

### What This Project Is NOT

- Not a chatbot or conversational UI
- Not a cloud-hosted SaaS product
- Not a replacement for human judgment on critical decisions
- Not a system that stores secrets or credentials in the vault

---

## 2. Governing Principles

These eight principles are the non-negotiable foundation of the project. Every design decision, code change, and architectural choice must align with these principles. When principles conflict, the priority order is:

**Safety > Correctness > Simplicity > Performance**

---

### 2.1 Local-First Always

All persistent data lives on the user's local filesystem as human-readable Markdown inside the Obsidian vault. No external database. No cloud storage for state. The vault IS the database.

**Rationale:** Privacy, auditability, portability. If the AI dies, the user still has every file, every decision, every log in plain text.

**Rules:**

- No SQLite, PostgreSQL, Redis, or any database dependency
- All state is expressed as `.md` or `.json` files inside the vault
- The vault must be fully functional if opened in any text editor (not just Obsidian)
- Secrets (`.env`, tokens, credentials) are EXCLUDED from the vault and from version control
- `.gitignore` must block all secret files before the very first commit
- If data must leave the machine (API calls to Claude), minimize what is sent and never persist responses externally

---

### 2.2 File System as Message Queue

Components communicate exclusively by writing, reading, and moving Markdown files between well-defined folders. The folder a file resides in represents its current state.

**Rationale:** Eliminates inter-process coupling. Provides a built-in audit trail. Enables human inspection and intervention at every stage.

**Folder State Machine:**

```
/Inbox              → Raw input captured by Watchers (unprocessed)
/Needs_Action       → Triaged items ready for Claude reasoning
/Plans              → Claude's generated action plans with steps
/Pending_Approval   → Actions awaiting human sign-off
/Approved           → Human-approved actions ready for execution
/Rejected           → Human-rejected actions (archived with reason)
/In_Progress        → Currently being executed by an action handler
/Done               → Completed actions (immutable archive)
/Logs               → Structured audit logs (append-only JSONL)
/Briefings          → Generated reports, summaries, CEO briefings
/Config             → Company_Handbook.md, Business_Goals.md, rules
/Accounting         → Financial records, transaction logs
```

**State Transition Rules:**

```
Inbox ──→ Needs_Action ──→ Plans ──→ Pending_Approval ──→ Approved ──→ In_Progress ──→ Done
                                            │
                                            └──→ Rejected ──→ (archived)
```

**Enforcement Rules:**

1. Files move FORWARD through the pipeline only — never backward
2. A file in `/Done` is NEVER modified or deleted programmatically
3. Every file move MUST be logged with timestamp, source folder, destination folder, and actor
4. No component may skip a stage (e.g., `/Inbox` → `/Done` is forbidden)
5. A file may only exist in ONE folder at a time
6. Files are moved (not copied) — the source location must be empty after transition
7. If a file cannot be processed, it stays in its current folder with an error annotation in its frontmatter

---

### 2.3 Human-in-the-Loop is Non-Negotiable

The AI may never execute a sensitive or irreversible action without explicit human approval via the file-based approval workflow.

**Rationale:** The human remains accountable for all actions taken by the AI Employee. Automation without oversight is dangerous.

**Sensitive Actions (ALWAYS require approval):**

- Sending any email to any recipient
- Sending any message (WhatsApp, social media, SMS)
- Any financial transaction regardless of amount
- Deleting any file (inside or outside the vault)
- Creating or modifying calendar events
- Posting to any public platform
- Contacting any person not previously contacted
- Modifying Company_Handbook.md or Business_Goals.md
- Any action involving personal data of third parties

**Approval Mechanism:**

1. Claude writes an `APPROVAL_REQUEST_<type>_<identifier>_<date>.md` file to `/Pending_Approval`
2. The file contains: action type, all parameters, Claude's reasoning, risk assessment
3. The human reads the file, reviews the proposed action
4. Human moves the file to `/Approved` (proceed) OR `/Rejected` (cancel)
5. The Orchestrator detects the move and triggers execution (or logs cancellation)
6. Result is logged to `/Logs` and the approval file moves to `/Done`

**Bronze Tier Override:** In Bronze tier, ALL external actions require approval. No exceptions. Auto-approval thresholds are introduced ONLY at Silver tier and above, and ONLY for actions explicitly whitelisted in `Company_Handbook.md`.

**Approval Expiry:** Approval request files expire after 24 hours (configurable in `Company_Handbook.md`). Expired approvals are automatically moved to `/Rejected` with `reason: expired` in frontmatter.

---

### 2.4 Graceful Degradation Over Silent Failure

When any component fails, the system must degrade gracefully and visibly. Partial functionality is acceptable. Hidden brokenness is not.

**Rationale:** An autonomous system that fails silently is worse than one that doesn't run at all. The user must always know the system's true state.

**Degradation Hierarchy (in order of preference):**

1. **Retry** — Transient errors (network timeout, API rate limit) → exponential backoff with max 3 attempts
2. **Queue** — Service unavailable → save work to current folder, mark as `status: queued`, retry next cycle
3. **Alert** — Persistent errors → write alert file to `/Needs_Action` with `type: system_alert` and `priority: critical`
4. **Isolate** — Component failure → disable the affected component, continue all other components
5. **Preserve and Halt** — Catastrophic failure → save all in-flight state to `/In_Progress`, write `SYSTEM_HALT.md` to vault root, shut down cleanly

**Enforcement Rules:**

- No bare `except:` clauses anywhere in the codebase — all exceptions must be typed
- Every caught exception MUST be logged with full context (component, action, input, traceback)
- No data loss during failure — partial work is always saved before the process stops
- A `SYSTEM_HEALTH.md` file in vault root reflects the real-time status of every component
- The Watchdog process monitors all other processes and restarts crashed components
- A failed component must log WHY it failed before exiting

---

### 2.5 Auditable by Default

Every action, decision, and state transition must produce an auditable record. A human reviewing logs 30 days later must be able to reconstruct exactly what happened and why.

**Rationale:** Trust in an autonomous system requires verifiability. Logs are the evidence that the system did what it was supposed to do.

**Log Entry Format (structured JSONL, one entry per line):**

```json
{
  "timestamp": "2026-01-07T10:30:00Z",
  "component": "gmail_watcher",
  "action": "new_email_detected",
  "input": {"message_id": "abc123", "from": "c***@example.com"},
  "output": {"file_created": "Inbox/EMAIL_abc123.md"},
  "result": "success",
  "error": null,
  "duration_ms": 245
}
```

**Log Storage:**

- Location: `/Logs/YYYY/MM/DD.jsonl` (one file per day, append-only)
- Retention: Minimum 90 days — never delete logs programmatically
- Rotation: By date only — never truncate by file size
- Sensitive data: Mask email addresses (`c***@example.com`), never log full credentials, mask financial account numbers

**What Must Be Logged:**

- Every file creation, move, modification, and deletion
- Every Claude Code invocation (prompt summary, response summary, duration)
- Every external API call (service, endpoint, status code, duration)
- Every approval request (created, approved, rejected, expired)
- Every error and recovery action
- Every system startup and shutdown
- Every configuration change

---

### 2.6 Progressive Tier Compatibility

All Bronze code must be written to accommodate Silver, Gold, and Platinum features without architectural rewrites. Design for extension from day one.

**Rationale:** Rewriting architecture is expensive. Abstractions are cheap. The Bronze tier is the foundation — it must be solid enough to build upon.

**Implementation Requirements:**

- Use abstract base classes for Watchers — adding a new Watcher source (e.g., WhatsApp, LinkedIn) should require only a new subclass, not changes to existing code
- Use a registry pattern for action handlers — new action types plug in without modifying the orchestrator
- All behavioral configuration lives in `Company_Handbook.md` — not hardcoded in Python
- The folder structure defined in Section 2.2 supports multi-domain use from day one (subfolders per domain are optional but the structure accommodates them)
- All components are independently deployable processes communicating only through the vault filesystem
- No monolithic scripts — each concern (watching, reasoning, acting, logging) is a separate module in a separate file

---

### 2.7 Security by Design

Security is not a feature to add later. It is baked into every layer from the start.

**Rationale:** This system handles email, financial data, and personal communications. A security breach has real-world consequences.

**Non-Negotiable Security Rules:**

1. Secrets (API keys, tokens, passwords) exist ONLY in environment variables or OS-level credential stores — never in code, never in the vault, never in version control
2. `.env` is listed in `.gitignore` before any secrets are added — verified by pre-commit check
3. `DRY_RUN=true` is the DEFAULT mode — real actions require explicit opt-in via environment variable
4. All action functions check `DRY_RUN` before executing — this is enforced in the base action class
5. Rate limiting is enforced: configurable maximum actions per hour per action type
6. The vault never contains executable code — only data files (`.md`, `.json`, `.jsonl`)
7. No third-party code is executed from within the vault
8. All external inputs (email content, message text, file names) are treated as untrusted and sanitized before use

---

### 2.8 Separation of Concerns

Each component does one thing and does it well. Components communicate only through the vault filesystem.

**Rationale:** Loose coupling enables independent development, testing, debugging, and replacement of any component.

**Component Boundaries:**

| Component | Responsibility | Reads From | Writes To |
|-----------|---------------|------------|-----------|
| Watcher | Detect external events | External APIs | `/Inbox` |
| Orchestrator | Route files, schedule tasks, manage lifecycle | All folders | All folders (moves) |
| Claude Interface | Invoke Claude Code for reasoning | `/Needs_Action`, `/Config` | `/Plans`, `/Pending_Approval` |
| Action Executor | Execute approved actions via MCP | `/Approved` | `/In_Progress`, `/Done`, `/Logs` |
| Approval Handler | Create approval request files | Claude output | `/Pending_Approval` |
| Watchdog | Monitor process health | Process table | `SYSTEM_HEALTH.md`, `/Logs` |
| Dashboard Updater | Refresh Dashboard.md | All folders | `Dashboard.md` (single writer) |

**Communication Rules:**

- No direct function calls between components (no imports across component boundaries except shared models and utilities)
- No shared mutable state (no global variables, no shared memory)
- The vault filesystem is the ONLY communication channel
- Each component can be stopped and restarted independently without affecting others
- Each component can be tested in isolation with a mock vault

---

## 3. Code Quality Standards

### 3.1 Project Structure

```
AI_Employee/
│
├── .env.example                    # Template documenting required env vars (no values)
├── .gitignore                      # Blocks .env, __pycache__, sessions, *.pyc, .venv
├── pyproject.toml                  # UV project definition, dependencies, tool config
├── README.md                       # Setup instructions, architecture overview, quickstart
│
├── docs/
│   └── spec/
│       ├── CONSTITUTION.md         # This file — project principles and standards
│       ├── SPECIFICATION.md        # What we're building and why
│       ├── PLAN.md                 # Technical implementation plan
│       ├── TASKS.md                # Ordered task list with completion status
│       └── CURRENT_TASK.md         # Active task for current development session
│
├── src/
│   └── ai_employee/
│       ├── __init__.py             # Package init with version
│       │
│       ├── watchers/
│       │   ├── __init__.py
│       │   ├── base_watcher.py     # Abstract base class for all watchers
│       │   ├── gmail_watcher.py    # Gmail API polling watcher
│       │   └── filesystem_watcher.py # Local file drop watcher (watchdog)
│       │
│       ├── orchestrator/
│       │   ├── __init__.py
│       │   ├── orchestrator.py     # Master scheduler, folder router, lifecycle manager
│       │   ├── watchdog.py         # Process health monitor and auto-restarter
│       │   └── ralph_wiggum.py     # Stop hook / persistence loop for Claude
│       │
│       ├── reasoning/
│       │   ├── __init__.py
│       │   ├── claude_interface.py # Claude Code subprocess invocation wrapper
│       │   └── prompt_templates.py # Structured prompt templates for each task type
│       │
│       ├── actions/
│       │   ├── __init__.py
│       │   ├── action_executor.py  # Reads /Approved, dispatches to MCP or handler
│       │   └── approval_handler.py # Creates APPROVAL_REQUEST files
│       │
│       ├── models/
│       │   ├── __init__.py
│       │   ├── task.py             # Task dataclass (frontmatter schema)
│       │   ├── approval.py         # Approval request dataclass
│       │   └── log_entry.py        # Log entry dataclass
│       │
│       └── utils/
│           ├── __init__.py
│           ├── vault.py            # Vault path helpers, folder creation, file moves
│           ├── markdown.py         # YAML frontmatter parsing and Markdown generation
│           ├── retry.py            # Exponential backoff decorator
│           ├── security.py         # Credential loading, DRY_RUN checks, sanitization
│           └── logging_config.py   # Structured logging setup (console + JSONL file)
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                 # Shared fixtures (sample_vault, mock services)
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_base_watcher.py
│   │   ├── test_gmail_watcher.py
│   │   ├── test_vault.py
│   │   ├── test_markdown.py
│   │   ├── test_retry.py
│   │   ├── test_security.py
│   │   ├── test_task_model.py
│   │   ├── test_approval_model.py
│   │   ├── test_log_entry_model.py
│   │   ├── test_orchestrator.py
│   │   └── test_action_executor.py
│   ├── integration/
│   │   ├── __init__.py
│   │   ├── test_watcher_to_inbox.py
│   │   ├── test_file_lifecycle.py
│   │   └── test_approval_workflow.py
│   └── fixtures/
│       └── sample_vault/           # Pre-built mock vault for deterministic testing
│           ├── Dashboard.md
│           ├── SYSTEM_HEALTH.md
│           ├── Config/
│           │   ├── Company_Handbook.md
│           │   └── Business_Goals.md
│           ├── Inbox/
│           ├── Needs_Action/
│           │   └── EMAIL_test001.md
│           ├── Plans/
│           ├── Pending_Approval/
│           ├── Approved/
│           ├── Rejected/
│           ├── In_Progress/
│           ├── Done/
│           ├── Logs/
│           ├── Briefings/
│           └── Accounting/
│
├── vault/                          # The ACTUAL Obsidian vault (created by setup script)
│   └── .gitkeep                    # Placeholder — vault contents are .gitignored
│
├── mcp_servers/                    # MCP server implementations (Silver tier+)
│   └── .gitkeep
│
├── scripts/
│   ├── setup_vault.py              # Initialize vault folder structure + template files
│   ├── health_check.py             # Verify all components are configured correctly
│   └── assemble_context.py         # Bridge script for iFlow CLI context injection
│
└── claude/
    ├── CLAUDE.md                   # Claude Code project-level instructions
    └── SKILLS.md                   # Agent skill definitions for Claude
```

**Rules:**

- This structure is mandatory — do not flatten, merge, or reorganize without a constitution amendment
- Every directory containing Python code must have an `__init__.py`
- New watchers go in `src/ai_employee/watchers/`
- New action handlers go in `src/ai_employee/actions/`
- New data models go in `src/ai_employee/models/`
- Utility functions shared across components go in `src/ai_employee/utils/`
- No business logic in `__init__.py` files — imports and package metadata only

---

### 3.2 Python Standards

| Setting | Value |
|---------|-------|
| **Formatter** | `ruff format` |
| **Linter** | `ruff check` |
| **Type Checker** | `pyright` (strict mode) |
| **Python Version** | 3.13+ |
| **Line Length** | 100 characters |
| **Quote Style** | Single quotes |
| **Docstring Style** | Google style |
| **Import Sorting** | isort-compatible via ruff |

**Mandatory Rules:**

1. All functions MUST have type hints for every parameter and the return type
2. All public functions and classes MUST have Google-style docstrings
3. All modules MUST have a module-level docstring describing the module's purpose
4. No mutable default arguments (e.g., `def f(items: list = [])` is forbidden)
5. No global mutable state — use dependency injection or pass configuration explicitly
6. No star imports (`from x import *` is forbidden)
7. Use `pathlib.Path` for all file and directory operations — never `os.path`
8. Use dataclasses or Pydantic models for structured data — never raw `dict` for data with known schemas
9. Use f-strings for string formatting — never `.format()` or `%` formatting
10. Use the `logging` module for all output — never `print()` in production code (except CLI entry points)
11. All file operations must use context managers (`with` statements)
12. All `open()` calls must specify `encoding='utf-8'` explicitly
13. Constants are defined at the module level as `UPPER_SNAKE_CASE`
14. Imports are ordered: stdlib → third-party → local (enforced by ruff)
15. No commented-out code in committed files — use version control instead
16. Maximum function length: 50 lines (excluding docstring). If longer, refactor.
17. Maximum file length: 400 lines. If longer, split into modules.
18. No nested functions deeper than 2 levels

**Example of Compliant Code:**

```python
"""Gmail watcher module for detecting new emails."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from ai_employee.models.task import Task
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher

logger = logging.getLogger(__name__)

DEFAULT_CHECK_INTERVAL: int = 120


class GmailWatcher(BaseWatcher):
    """Watches Gmail for new important/unread emails.

    Polls the Gmail API at regular intervals and creates action files
    in the vault's Inbox folder for each new email detected.

    Args:
        vault_manager: VaultManager instance for file operations.
        credentials_path: Path to Gmail OAuth credentials file.
        check_interval: Seconds between polls. Defaults to 120.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        credentials_path: Path,
        check_interval: int = DEFAULT_CHECK_INTERVAL,
    ) -> None:
        super().__init__(vault_manager=vault_manager, check_interval=check_interval)
        self._credentials_path = credentials_path
        self._processed_ids: set[str] = set()

    def check_for_updates(self) -> list[dict[str, str]]:
        """Poll Gmail API for new unread important messages.

        Returns:
            List of message metadata dicts with 'id' and 'threadId' keys.

        Raises:
            TransientError: On network timeout or rate limit.
            AuthenticationError: On expired or invalid credentials.
        """
        ...

    def create_action_file(self, item: dict[str, str]) -> Path:
        """Create a Markdown action file in Inbox for a detected email.

        Args:
            item: Message metadata dict from Gmail API.

        Returns:
            Path to the created action file.
        """
        ...
```

---

### 3.3 Naming Conventions

| Element | Convention | Example |
|---------|-----------|---------|
| Python files | `snake_case.py` | `gmail_watcher.py` |
| Python classes | `PascalCase` | `GmailWatcher` |
| Python functions | `snake_case` | `check_for_updates` |
| Python constants | `UPPER_SNAKE_CASE` | `MAX_RETRY_ATTEMPTS` |
| Python private members | `_leading_underscore` | `_processed_ids` |
| Test files | `test_<module>.py` | `test_gmail_watcher.py` |
| Test functions | `test_<behavior>` | `test_detects_unread_important_emails` |
| Test classes | `Test<Component>` | `TestGmailWatcher` |
| Vault folders | `Title_Case` | `Needs_Action` |
| Vault action files | `TYPE_identifier_YYYY-MM-DD.md` | `EMAIL_abc123_2026-01-07.md` |
| Vault config files | `Title_Case.md` | `Company_Handbook.md` |
| Vault log files | `YYYY-MM-DD.jsonl` | `2026-01-07.jsonl` |
| Approval files | `APPROVAL_REQUEST_<type>_<id>_<date>.md` | `APPROVAL_REQUEST_PAYMENT_client_a_2026-01-07.md` |
| Environment variables | `UPPER_SNAKE_CASE` | `GMAIL_CLIENT_ID` |
| Git branches | `<type>/<description>` | `feat/gmail-watcher` |

**Forbidden Names:**

- No single-letter variables except in comprehensions and lambdas (`i`, `x` in `[x for x in items]` is acceptable)
- No abbreviations unless universally understood (`id`, `url`, `api` are fine; `mgr`, `proc`, `cfg` are not — use `manager`, `process`, `config`)
- No names that shadow Python builtins (`list`, `type`, `id`, `input`, `file` — use `items`, `category`, `item_id`, `user_input`, `filepath`)

---

### 3.4 Error Handling Patterns

**Step 1: Define domain-specific exceptions per component**

```python
"""Exception hierarchy for the AI Employee project."""


class AIEmployeeError(Exception):
    """Base exception for all AI Employee errors."""
    pass


class TransientError(AIEmployeeError):
    """Retryable errors: network timeout, rate limit, temporary unavailability.

    These errors should be caught and retried with exponential backoff.
    """
    pass


class AuthenticationError(AIEmployeeError):
    """Credential or token errors requiring human intervention.

    The system should pause the affected component, alert the human,
    and wait for credential refresh.
    """
    pass


class ConfigurationError(AIEmployeeError):
    """Missing or invalid configuration preventing system startup.

    The system should fail loudly at startup, not silently at runtime.
    """
    pass


class VaultError(AIEmployeeError):
    """Errors related to vault file operations.

    Includes: file not found, permission denied, corrupted frontmatter,
    invalid state transition.
    """
    pass


class ActionError(AIEmployeeError):
    """Errors during action execution (MCP calls, external API actions).

    The failed action's file should remain in /In_Progress with
    error details in frontmatter.
    """
    pass
```

**Step 2: Never use bare except — always catch specific types**

```python
# FORBIDDEN — catches everything including KeyboardInterrupt and SystemExit
except:
    ...

# FORBIDDEN — too broad, hides bugs
except Exception:
    ...

# ACCEPTABLE — catch broad only if re-raising or logging + re-raising
except Exception as e:
    logger.error('Unexpected error in %s: %s', self.__class__.__name__, e)
    raise

# CORRECT — catch specific exception types
except TransientError as e:
    logger.warning('Transient error, will retry: %s', e)

except AuthenticationError as e:
    logger.error('Auth failure, pausing component: %s', e)
    self._create_alert(e)
```

**Step 3: Always preserve the exception chain when wrapping**

```python
# CORRECT — preserves original traceback
except SomeLibraryError as e:
    raise TransientError(f'Gmail API timeout: {e}') from e

# FORBIDDEN — loses original traceback
except SomeLibraryError as e:
    raise TransientError(f'Gmail API timeout: {e}')
```

**Step 4: Always log with context**

```python
except TransientError as e:
    logger.warning(
        'Transient error in %s during %s: %s (attempt %d/%d)',
        self.__class__.__name__,
        current_action,
        e,
        attempt,
        max_attempts,
    )
```

---

### 3.5 Configuration Management

**Configuration Hierarchy (highest priority wins):**

1. **Environment variables** — secrets only (API keys, tokens, passwords)
2. **Company_Handbook.md** in vault — behavioral rules, thresholds, preferences
3. **pyproject.toml** `[tool.ai-employee]` section — technical defaults (intervals, limits)
4. **Hardcoded defaults** in code — absolute last resort, must be documented with a comment

**Rules:**

- Secrets NEVER appear in code, vault files, or version control
- Behavioral configuration (how the AI should act) goes in `Company_Handbook.md`
- Technical configuration (polling intervals, rate limits) goes in `pyproject.toml`
- All configuration values must have sensible defaults
- Missing REQUIRED configuration = fail loudly at startup with a clear error message naming the missing value
- `.env.example` must document every required environment variable with a description and example format (but no real values)

**Example `.env.example`:**

```bash
# Required: Gmail OAuth2 credentials
# Obtain from: https://console.cloud.google.com/
GMAIL_CLIENT_ID=your_client_id_here
GMAIL_CLIENT_SECRET=your_client_secret_here
GMAIL_REFRESH_TOKEN=your_refresh_token_here

# Required: Path to Obsidian vault
VAULT_PATH=/absolute/path/to/your/vault

# Optional: Controls whether external actions execute
# Default: true (safe — no real actions taken)
DRY_RUN=true

# Optional: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
# Default: INFO
LOG_LEVEL=INFO

# Optional: Maximum actions per hour per type
# Default: 10
MAX_ACTIONS_PER_HOUR=10
```

---

### 3.6 Dependency Management

| Tool | Purpose |
|------|---------|
| **UV** | Python package and project management |
| **pyproject.toml** | Single source of truth for dependencies |

**Rules:**

- All dependencies declared in `pyproject.toml` under `[project.dependencies]`
- Development dependencies under `[project.optional-dependencies.dev]`
- Pin major versions, allow minor updates (e.g., `google-api-python-client>=2.0,<3.0`)
- No `requirements.txt` — UV uses `pyproject.toml` and `uv.lock` natively
- Run `uv lock` after any dependency change and commit `uv.lock`
- Minimize dependencies — prefer stdlib solutions when the difference in effort is small

**Minimum Dependencies (Bronze Tier):**

```toml
[project]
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
```

---

## 4. Testing Standards

### 4.1 Testing Philosophy

Every component that can fail in production must have tests that verify its behavior under both normal and failure conditions. Testing is not optional — it is a prerequisite for any implementation being considered complete.

**Coverage Targets:**

| Tier | Line Coverage | Requirement |
|------|--------------|-------------|
| Bronze | ≥ 70% | Unit tests on all `src/` modules |
| Silver | ≥ 80% | + Integration tests for workflows |
| Gold | ≥ 85% | + End-to-end scenario tests |

**Core Testing Principle:** Test behavior, not implementation. Tests should describe WHAT the code does, not HOW it does it internally. This allows refactoring without rewriting tests.

---

### 4.2 Test Structure

| Setting | Value |
|---------|-------|
| **Framework** | pytest |
| **Async Support** | pytest-asyncio (when needed) |
| **Mocking** | `unittest.mock` (stdlib) + `pytest-mock` |
| **Coverage** | `pytest-cov` |
| **Fixtures** | `conftest.py` per test directory |

**Naming:**

- Test files: `test_<module_name>.py`
- Test functions: `test_<behavior_being_tested>`
- Test classes (optional grouping): `Test<ComponentName>`

**Examples of good test names:**

```python
# Describes behavior clearly
def test_create_action_file_writes_valid_yaml_frontmatter():
def test_check_for_updates_returns_empty_list_when_no_new_emails():
def test_move_file_to_done_creates_log_entry():
def test_retry_decorator_respects_max_attempts():
def test_expired_approval_moves_to_rejected():
def test_startup_fails_loudly_when_vault_path_missing():
```

**Examples of bad test names:**

```python
# Too vague — what about it?
def test_gmail():
def test_process():
def test_vault_works():
```

**Pytest Markers:**

```python
# conftest.py or pyproject.toml
markers = [
    "unit: Fast tests, no I/O, no network, no filesystem side effects",
    "integration: May touch filesystem (uses tmp_path), no network",
    "slow: Takes more than 5 seconds",
    "requires_api: Needs live API credentials (skipped in CI and by default)",
]
```

---

### 4.3 Required Test Categories

**Unit Tests (mandatory for Bronze):**

Every module in `src/` must have corresponding unit tests covering:

- Happy path: function works correctly with valid input
- Edge cases: empty input, boundary values, None where applicable
- Error cases: invalid input, missing data, permission errors

Specific coverage requirements:

| Module | Must Test |
|--------|-----------|
| `vault.py` | Create folders, read file, write file, move file, validate structure |
| `markdown.py` | Parse frontmatter, generate frontmatter, handle missing frontmatter, handle malformed YAML |
| `retry.py` | Backoff timing, max attempts respected, success on Nth try, gives up after max |
| `security.py` | Load credentials from env, DRY_RUN check, missing credential error |
| `base_watcher.py` | Abstract methods enforced, run loop calls check_for_updates, action file created |
| `gmail_watcher.py` | Detects unread emails, skips already-processed, creates valid action file |
| `task.py` | Valid construction, frontmatter serialization, status transitions |
| `approval.py` | Valid construction, expiry detection, frontmatter format |
| `log_entry.py` | Valid construction, JSON serialization, sensitive data masking |
| `orchestrator.py` | Folder scanning, file routing, scheduling triggers |
| `action_executor.py` | Reads approved files, dispatches correctly, DRY_RUN respected |

**Unit Test Rules:**

- No network calls — all external dependencies mocked
- No filesystem side effects — use `tmp_path` pytest fixture
- Each test completes in under 100ms
- Each test tests ONE behavior (single assertion focus, multiple asserts allowed if testing one logical thing)

**Integration Tests (mandatory for Silver, encouraged for Bronze):**

| Scenario | What It Tests |
|----------|--------------|
| Watcher → Inbox | Watcher detects event, creates file in `/Inbox` with valid format |
| Inbox → Needs_Action | Orchestrator moves triaged file from `/Inbox` to `/Needs_Action` |
| Full lifecycle | File traverses `/Inbox` → `/Needs_Action` → `/Plans` → `/Pending_Approval` → `/Approved` → `/In_Progress` → `/Done` |
| Approval expiry | File in `/Pending_Approval` for >24h moves to `/Rejected` |
| Error recovery | Process killed mid-task → restart → `/In_Progress` file is detected and resumed |
| DRY_RUN enforcement | With `DRY_RUN=true`, action executor logs but does not execute |

**Integration Test Rules:**

- Use temporary vault (`tmp_path` fixture)
- Clean up after each test (pytest handles this with `tmp_path`)
- May take up to 30 seconds per test
- No network calls — mock external APIs

---

### 4.4 Test Fixtures

**Required fixtures in `tests/conftest.py`:**

```python
"""Shared test fixtures for the AI Employee test suite."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest


VAULT_FOLDERS: list[str] = [
    'Inbox',
    'Needs_Action',
    'Plans',
    'Pending_Approval',
    'Approved',
    'Rejected',
    'In_Progress',
    'Done',
    'Logs',
    'Briefings',
    'Config',
    'Accounting',
]


@pytest.fixture
def sample_vault(tmp_path: Path) -> Path:
    """Create a minimal valid vault structure for testing.

    Returns:
        Path to the temporary vault root directory.
    """
    for folder in VAULT_FOLDERS:
        (tmp_path / folder).mkdir(parents=True)

    (tmp_path / 'Dashboard.md').write_text(
        '# Dashboard\n\n## System Status\n| Component | Status |\n',
        encoding='utf-8',
    )

    (tmp_path / 'SYSTEM_HEALTH.md').write_text(
        '# System Health\n\nAll components initializing.\n',
        encoding='utf-8',
    )

    (tmp_path / 'Config' / 'Company_Handbook.md').write_text(
        '# Company Handbook\n\n## Communication Style\nProfessional and concise.\n',
        encoding='utf-8',
    )

    (tmp_path / 'Config' / 'Business_Goals.md').write_text(
        '# Business Goals\n\n## Q1 2026\n- Revenue target: $10,000/month\n',
        encoding='utf-8',
    )

    return tmp_path


@pytest.fixture
def sample_email_file(sample_vault: Path) -> Path:
    """Create a sample email action file in Needs_Action.

    Returns:
        Path to the created email file.
    """
    content = (
        '---\n'
        'type: email\n'
        'created: 2026-01-07T10:30:00Z\n'
        'status: pending\n'
        'priority: high\n'
        'source: gmail_watcher\n'
        'from: client@example.com\n'
        'subject: Invoice Request\n'
        '---\n\n'
        '# New Email\n\n'
        'Can you send me the January invoice?\n\n'
        '## Suggested Actions\n'
        '- [ ] Generate invoice\n'
        '- [ ] Send via email\n'
    )
    filepath = sample_vault / 'Needs_Action' / 'EMAIL_test001_2026-01-07.md'
    filepath.write_text(content, encoding='utf-8')
    return filepath


@pytest.fixture
def mock_gmail_service() -> MagicMock:
    """Provide a mock Google Gmail API service object.

    Returns:
        MagicMock configured to simulate Gmail API responses.
    """
    service = MagicMock()
    service.users.return_value.messages.return_value.list.return_value.execute.return_value = {
        'messages': [
            {'id': 'msg_001', 'threadId': 'thread_001'},
            {'id': 'msg_002', 'threadId': 'thread_002'},
        ]
    }
    return service


@pytest.fixture
def dry_run_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set DRY_RUN=true in environment for safe testing."""
    monkeypatch.setenv('DRY_RUN', 'true')
```

**Fixture for sample vault is also stored as static files in:**

```
tests/fixtures/sample_vault/
```

This static fixture serves as a reference for the expected vault structure and file formats. Tests may use either the dynamic `sample_vault` fixture or copy from the static fixture.

---

### 4.5 Test-Driven Workflow

For every new feature or module:

1. **Write a failing test** that describes the expected behavior
2. **Implement the minimum code** to make the test pass
3. **Refactor** while keeping all tests green
4. **Add edge case tests** — empty input, `None`, malformed data, boundary values
5. **Add failure mode tests** — what happens when the dependency is down? when the file is corrupted? when permissions are denied?
6. **Verify coverage:** `pytest --cov=src --cov-report=term-missing`
7. **Check all quality tools pass:** `ruff check src/ tests/ && ruff format --check src/ tests/ && pyright src/`

**This workflow is not aspirational — it is required.** Every pull request and every task completion must include tests.

---

## 5. User Experience Consistency

### 5.1 Vault File Format Standard

All action files in the vault follow this structure:

**Required Format: YAML Frontmatter + Markdown Body**

```markdown
---
type: <string>           # Required: email | whatsapp | file | payment | task | system_alert
created: <ISO-8601>      # Required: when the file was created
status: <string>         # Required: pending | in_progress | approved | rejected | done | error
priority: <string>       # Required: low | medium | high | critical
source: <string>         # Required: which component created this file
assigned_to: <string>    # Optional: claude | human | auto
completed: <ISO-8601>    # Optional: when the action was completed
error: <string>          # Optional: error message if status is "error"
expires: <ISO-8601>      # Optional: when this action expires (approvals)
---

# Human-Readable Title

## Context
What happened and why this file exists.

## Details
Specific data (email content, transaction details, etc.)

## Suggested Actions
- [ ] Action item one
- [ ] Action item two (requires approval)
- [ ] Action item three
```

**Rules:**

- Frontmatter must be valid YAML parseable by PyYAML
- All four required fields (`type`, `created`, `status`, `priority`) must always be present
- `created` timestamps are always UTC in ISO-8601 format
- The body must be valid Markdown readable by any Markdown renderer
- The body must be understandable by a human without any additional context
- File names follow the pattern: `TYPE_identifier_YYYY-MM-DD.md`
- No executable code in vault files — only data

---

### 5.2 Dashboard.md Contract

`Dashboard.md` is the primary status display for the human user. It provides an at-a-glance view of the entire system.

**Canonical Format:**

```markdown
# Dashboard

> Last updated: 2026-01-07T10:30:00Z

## System Status

| Component       | Status     | Last Active          |
|-----------------|------------|----------------------|
| Gmail Watcher   | 🟢 Active  | 2026-01-07T10:30:00Z |
| File Watcher    | 🟢 Active  | 2026-01-07T10:29:00Z |
| Orchestrator    | 🟢 Active  | 2026-01-07T10:30:00Z |
| Watchdog        | 🟢 Active  | 2026-01-07T10:30:00Z |

## Pending Actions (Needs Your Attention)

| # | Type  | Summary            | Priority | Waiting Since |
|---|-------|--------------------|----------|---------------|
| 1 | Email | Invoice request    | High     | 10 min ago    |

## Awaiting Your Approval

| # | Action  | Details              | Amount | Risk   | Expires    |
|---|---------|----------------------|--------|--------|------------|
| 1 | Payment | $500 to Client A     | $500   | Medium | 2026-01-08 |

## Recent Activity (Last 24 Hours)

- [10:30] 📧 New email triaged from c***@example.com
- [10:15] ✅ Task "weekly report" completed
- [09:00] 📊 Daily briefing generated
- [08:00] 🔄 System started successfully

## Quick Stats

| Metric             | Value |
|--------------------|-------|
| Items in queue     | 3     |
| Completed today    | 7     |
| Approvals pending  | 1     |
| Errors (last 24h)  | 0     |
```

**Dashboard Rules:**

1. Updated by the Orchestrator ONLY — single-writer rule to prevent conflicts
2. Refreshed every 5 minutes when the system is active
3. Always reflects current vault state — derived from scanning folders, never manually maintained
4. The human may read Dashboard.md but should not edit it — edits will be overwritten on next refresh
5. Status emoji: 🟢 Active, 🟡 Degraded, 🔴 Down, ⚪ Not Started
6. Email addresses are masked in the dashboard (privacy)
7. Timestamps use relative format for items < 24 hours old, ISO-8601 for older

---

### 5.3 Company_Handbook.md Contract

`Company_Handbook.md` is the human's primary control mechanism over the AI Employee. It is written BY the human and read BY the AI at the start of every task.

**Required Sections:**

```markdown
# Company Handbook

## Identity
- Name: [Your AI Employee's name]
- Role: Personal and business assistant
- Owner: [Your name]

## Communication Style
- Tone: Professional, concise, friendly
- Language: English
- Formality: Semi-formal for business, casual for personal
- Always sign emails with: [Your preferred signature]

## Approval Thresholds
- Emails to known contacts: Require approval (Bronze)
- Emails to new contacts: Always require approval
- Payments under $50 (recurring): Require approval (Bronze)
- Payments over $50: Always require approval
- Social media posts: Always require approval
- File deletions: Always require approval

## Contact Rules
- [Contact Name]: [Priority level, response preferences]
- Unknown contacts: Flag as medium priority, always require approval

## Business Rules
- Revenue goal: $X/month
- Budget limits: [Categories and limits]
- Active projects: [List]
- Working hours: [When the AI should be most active]

## Escalation Rules
- Payment failures: Alert immediately
- Unresponsive APIs for >1 hour: Alert
- Emails marked urgent by sender: Flag as critical priority
- Any mention of legal/contract: Flag as critical, do not respond

## Forbidden Actions (NEVER do these)
- Never delete emails without approval
- Never send financial information to unverified contacts
- Never commit to deadlines without approval
- Never share personal information
- Never modify this handbook without approval
```

**Rules:**

- This file lives in `/Config/Company_Handbook.md`
- The AI reads this file at the start of every reasoning session
- The human is the only editor — the AI may suggest changes but never modify directly
- Changes to this file should be logged (via git history)
- If this file is missing or corrupted, the system falls back to maximum-safety defaults (approve everything, alert on everything)

---

### 5.4 Console Output Standards

**Log Levels:**

| Level | Use For |
|-------|---------|
| `DEBUG` | Detailed diagnostic information (disabled in production) |
| `INFO` | Normal operational messages (file created, task started, scan completed) |
| `WARNING` | Recoverable issues (retry triggered, slow API response, approaching rate limit) |
| `ERROR` | Failed operations requiring attention (API error, parse failure, action failed) |
| `CRITICAL` | System-level failures (process crash, disk full, all watchers down) |

**Console Format:**

```
2026-01-07 10:30:00 | INFO     | gmail_watcher        | 2 new emails detected
2026-01-07 10:30:01 | INFO     | gmail_watcher        | Created: Inbox/EMAIL_abc123_2026-01-07.md
2026-01-07 10:30:05 | WARNING  | orchestrator         | Gmail API slow (2.3s response time)
2026-01-07 10:31:00 | ERROR    | action_executor      | Failed to send email: connection timeout
```

**Format string:** `%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s`

**Rules:**

- No emoji in console logs — emoji is reserved for `Dashboard.md`
- No sensitive data in logs — mask email addresses, account numbers, API keys
- Structured data goes to JSONL files in `/Logs` — console is for human-readable summaries only
- Log level defaults to `INFO` — configurable via `LOG_LEVEL` environment variable
- Every component uses `logging.getLogger(__name__)` — never a custom string

---

## 6. Performance Requirements

### 6.1 Response Time Targets

| Operation | Target | Notes |
|-----------|--------|-------|
| **Watcher Polling** | | |
| Gmail poll interval | 120 seconds | Configurable, respect API rate limits |
| Filesystem watcher | Near-instant | Event-driven via `watchdog` library |
| **Orchestrator** | | |
| Folder scan interval | 10 seconds | Scan all state folders for new/moved files |
| Dashboard refresh | 300 seconds (5 min) | Full vault state recalculation |
| **Claude Reasoning** | | |
| Timeout per task | 300 seconds (5 min) | Kill and retry if exceeded |
| Max concurrent tasks | 1 (Bronze) | Sequential processing only |
| **File Operations** | | |
| Read single file | < 50ms | |
| Write single file | < 100ms | |
| Move file between folders | < 100ms | |
| Scan single directory | < 500ms | For up to 1,000 files |
| **Action Execution** | | |
| Approval detection | < 10 seconds | After file moved to `/Approved` |
| Log write | < 50ms | |

---

### 6.2 Resource Constraints

| Resource | Limit | Action if Exceeded |
|----------|-------|--------------------|
| **Memory** | | |
| Orchestrator | < 200MB RSS | Log warning, investigate leak |
| Each watcher | < 100MB RSS | Log warning, restart if growing |
| Total system | < 1GB RSS | Alert human |
| **Disk** | | |
| Vault size | Warning at > 1GB | Suggest archiving `/Done` files |
| Log retention | 90 days | Auto-archive older logs |
| **Network** | | |
| API calls/minute | 30 (total across services) | Rate limiter enforced in code |
| **CPU** | | |
| Idle usage | < 5% | Normal for polling watchers |
| Peak usage | < 50% | During Claude reasoning |

---

### 6.3 Startup and Shutdown

**Startup Sequence (strict order):**

1. Validate vault path exists and is writable
2. Validate vault folder structure (create missing folders)
3. Validate configuration files exist (`Company_Handbook.md`, `Business_Goals.md`)
4. Validate credentials (all required env vars present)
5. Verify Claude Code is accessible (`claude --version`)
6. Start watchers (one process per watcher)
7. Start orchestrator
8. Start watchdog (monitors all other processes)
9. Write startup entry to `/Logs`
10. Update `SYSTEM_HEALTH.md` and `Dashboard.md`
11. Maximum total startup time: 30 seconds

**Shutdown Sequence (on SIGTERM or SIGINT):**

1. Stop accepting new tasks
2. Stop all watchers (gracefully complete current poll cycle)
3. Finish currently executing task (if any) — max 30 seconds
4. Save any in-flight state to `/In_Progress`
5. Write `SHUTDOWN_STATE.md` to vault root with timestamp and queue status
6. Update `SYSTEM_HEALTH.md` — all components marked ⚪ Not Started
7. Write shutdown entry to `/Logs`
8. Exit all processes
9. Maximum total shutdown time: 30 seconds

**On Force Kill (SIGKILL or crash):**

- Files in `/In_Progress` remain — orchestrator detects and resumes them on next startup
- No data loss — partial work is always in the filesystem
- Watchdog detects crash and writes alert to `/Needs_Action`

---

## 7. Security Architecture

### 7.1 Defense in Depth

**Layer 1 — Secrets Management:**

- All credentials stored in environment variables or OS-level credential stores
- `.env` file listed in `.gitignore` before any secrets are added
- `.env.example` documents every required variable without real values
- Credentials loaded once at startup into memory, never written to disk, never logged, never serialized to vault files
- If a credential is missing at startup, the system fails with a clear error naming the missing variable

**Layer 2 — Sandboxing:**

- `DRY_RUN=true` is the default mode in development
- Every action function checks `DRY_RUN` before executing any external effect
- The base action class enforces this check — subclasses cannot bypass it
- Rate limiting: maximum actions per hour per action type (configurable, default 10)
- Separate test/sandbox accounts used during development (Gmail test account, etc.)

**Layer 3 — Approval:**

- HITL approval for all sensitive actions (see Section 2.3)
- Approval files include action type, all parameters, reasoning, risk level
- Approval files expire after 24 hours (configurable)
- Expired approvals auto-move to `/Rejected` with `reason: expired`
- No action executes without a corresponding approval file (Bronze tier)

**Layer 4 — Audit:**

- Every action logged with full context (see Section 2.5)
- Logs are append-only — never modified or deleted programmatically
- Sensitive data masked in logs (emails, account numbers)
- Weekly log review reminder generated in `Dashboard.md`

**Layer 5 — Input Sanitization:**

- All external inputs (email content, message text, file names) treated as untrusted
- File names sanitized before use as vault file names (remove special chars, limit length)
- Email/message content stored as-is in the body but never interpreted as code
- No vault file is ever executed — vault contains only data files
- Path traversal prevention: all vault operations use resolved absolute paths within the vault root

---

### 7.2 Data Classification

| Classification | Examples | Storage | Logging | Version Control |
|---------------|----------|---------|---------|-----------------|
| **Public** | Project structure, README, architecture docs | Anywhere | Full | Yes |
| **Internal** | Business_Goals.md, task descriptions, plans, briefings | Vault only | Full | Optional (private repo) |
| **Confidential** | Email content, financial transactions, contact details, message content | Vault only | Masked | No (gitignored) |
| **Secret** | API keys, tokens, passwords, OAuth credentials, session data | Env vars only | Never | Never |

---

### 7.3 Permission Boundaries

| Action Category | Bronze Tier | Silver Tier+ (configurable) |
|----------------|-------------|----------------------------|
| Read files | Auto | Auto |
| Create files in vault | Auto | Auto |
| Move files within vault | Auto (orchestrator only) | Auto (orchestrator only) |
| Delete files | Always require approval | Always require approval |
| Email replies (known contacts) | Require approval | Configurable: auto for known |
| Email to new contacts | Always require approval | Always require approval |
| Bulk email sends | Always require approval | Always require approval |
| Payments (recurring, < $50) | Require approval | Configurable: auto for known |
| Payments (new payee or > $100) | Always require approval | Always require approval |
| Social media (scheduled posts) | Require approval | Configurable: auto |
| Social media (replies, DMs) | Always require approval | Always require approval |
| Calendar modifications | Require approval | Configurable |
| System configuration changes | Always require approval | Always require approval |

---

## 8. Development Workflow

### 8.1 Git Practices

**Branching Strategy:**

| Branch | Purpose | Protection |
|--------|---------|------------|
| `main` | Always deployable, stable | Protected — no direct pushes |
| `feature/<name>` | New feature development | Merge to main via PR |
| `fix/<name>` | Bug fixes | Merge to main via PR |
| `docs/<name>` | Documentation only changes | Merge to main via PR |
| `refactor/<name>` | Code improvement without behavior change | Merge to main via PR |

**Commit Message Format:**

```
<type>(<scope>): <short description>

[optional body with more detail]
[optional footer with references]
```

**Types:** `feat`, `fix`, `test`, `docs`, `refactor`, `chore`

**Scopes:** `watcher`, `orchestrator`, `vault`, `reasoning`, `actions`, `models`, `utils`, `config`

**Examples:**

```
feat(watcher): add Gmail polling with OAuth2 authentication
fix(vault): handle missing YAML frontmatter without crashing
test(orchestrator): add integration tests for file routing lifecycle
docs(readme): add quickstart guide and architecture diagram
refactor(utils): extract markdown parsing into dedicated module
chore(deps): update ruff to 0.9.0
```

**Rules:**

- Present tense, imperative mood ("add feature" not "added feature")
- Subject line under 72 characters
- No period at the end of the subject line
- Body wraps at 80 characters
- Reference task number when applicable: `Implements TASK-003`

**Pre-Commit Checks (run before every commit):**

1. `ruff check src/ tests/` — linting passes
2. `ruff format --check src/ tests/` — formatting is correct
3. `pyright src/` — type checking passes
4. `pytest tests/unit/ -q` — all unit tests pass
5. Verify `.env` is not staged (`git diff --cached --name-only | grep -v '.env'`)

---

### 8.2 Definition of Done

A task is considered DONE when ALL of the following conditions are met:

- [ ] Code implements the behavior described in the task specification
- [ ] All previously passing tests still pass (no regressions)
- [ ] New unit tests cover the happy path
- [ ] New unit tests cover at least one failure/edge case
- [ ] All functions have type hints (parameters + return type)
- [ ] All public functions and classes have Google-style docstrings
- [ ] `ruff check` passes with zero warnings on changed files
- [ ] `ruff format --check` passes on changed files
- [ ] `pyright` passes with zero errors on changed files
- [ ] DRY_RUN mode is verified (no real side effects during testing)
- [ ] Relevant documentation is updated (README, CLAUDE.md, inline comments)
- [ ] Code is committed with a properly formatted commit message
- [ ] Task is marked as complete in `TASKS.md`

---

### 8.3 CLAUDE.md Standards

The `CLAUDE.md` file in the `claude/` directory provides project context for Claude Code when it operates as the reasoning engine. It is read by Claude at the start of every session.

**Required Content:**

```markdown
# CLAUDE.md — Project Context for Claude Code

## Project Overview
[What this project is, current tier, what's been built so far]

## Vault Location
[Absolute path to the Obsidian vault]

## Folder Structure
[Summary of vault folders and their purposes — reference CONSTITUTION.md Section 2.2]

## Key Files
- Dashboard.md: [purpose]
- Company_Handbook.md: [purpose and location]
- Business_Goals.md: [purpose and location]
- SYSTEM_HEALTH.md: [purpose]

## Your Role
You are the reasoning engine. When triggered:
1. Read files in /Needs_Action
2. Read /Config/Company_Handbook.md for rules
3. Reason about what action to take
4. Write a plan to /Plans
5. If action requires approval, write to /Pending_Approval
6. Never execute external actions directly

## Coding Standards
[Summary — point to docs/spec/CONSTITUTION.md for full details]

## Common Commands
- Run tests: uv run pytest tests/ -v
- Check linting: uv run ruff check src/ tests/
- Check types: uv run pyright src/
- Start system: [command]

## Current Context
[What's currently being worked on, known issues, next priorities]

## Limitations
[What Claude should NOT do, known constraints]
```

**Update Frequency:** Every time project structure, conventions, or current context changes.

---

### 8.4 Spec-Driven Development Workflow

Since SpeckItPlus commands are not available in the coding environment, all spec artifacts are managed as plain Markdown files in `docs/spec/`. The workflow is manual but disciplined.

**Artifact Files:**

| File | Purpose | Created When | Updated When |
|------|---------|-------------|-------------|
| `CONSTITUTION.md` | Coding standards, principles, architecture rules | Project start | Amendment process |
| `SPECIFICATION.md` | What we're building and why (requirements) | Before implementation | When scope changes |
| `PLAN.md` | Technical implementation approach | After specification | When approach changes |
| `TASKS.md` | Ordered task list with status | After plan | As tasks complete |
| `CURRENT_TASK.md` | The one task being worked on now | Before each session | Each new task |

**Daily Development Cycle:**

```
1. PICK   → Open TASKS.md, find next unchecked task
2. WRITE  → Copy task details into CURRENT_TASK.md with constraints
3. CODE   → Implement following CONSTITUTION.md standards
4. TEST   → Write tests, run full suite, check coverage
5. VERIFY → Run ruff + pyright, check Definition of Done
6. COMMIT → Git commit with proper message format
7. MARK   → Check off task in TASKS.md
8. REPEAT → Go to step 1
```

**Context Assembly for Coding Sessions:**

Before each coding session with iFlow or any AI coding assistant, assemble context by reading:

1. `CONSTITUTION.md` — Sections 3 (Code Quality) and 4 (Testing) at minimum
2. `CURRENT_TASK.md` — The specific implementation task
3. Relevant existing source code that the task builds upon

---

## 9. Tier Progression Gates

No tier promotion occurs until ALL gate conditions are verified.

### Bronze → Silver Gate

- [ ] All Bronze deliverables implemented and functional:
  - [ ] Obsidian vault with Dashboard.md and Company_Handbook.md
  - [ ] One working Watcher script (Gmail OR filesystem)
  - [ ] Claude Code successfully reads from and writes to the vault
  - [ ] Folder structure: /Inbox, /Needs_Action, /Plans, /Pending_Approval, /Approved, /Rejected, /In_Progress, /Done, /Logs, /Config
  - [ ] All AI functionality implemented as Agent Skills
- [ ] Test coverage ≥ 70% on `src/`
- [ ] Zero `pyright` errors
- [ ] Zero `ruff` warnings
- [ ] Clean git history with properly formatted commit messages
- [ ] README.md with setup instructions and architecture overview
- [ ] At least one successful end-to-end dry-run demonstration
- [ ] SYSTEM_HEALTH.md accurately reflects component status

### Silver → Gold Gate

- [ ] All Silver deliverables plus all Bronze requirements maintained
- [ ] Test coverage ≥ 80% with integration tests
- [ ] HITL approval workflow tested with real sandbox accounts
- [ ] Error recovery demonstrated (kill process → restart → resume from /In_Progress)
- [ ] Company_Handbook.md populated with real personal/business rules
- [ ] At least one real-world task completed through the full system pipeline
- [ ] Two or more watchers operational simultaneously
- [ ] One working MCP server for external action execution

### Gold → Platinum Gate

- [ ] All Gold deliverables plus all Silver and Bronze requirements maintained
- [ ] Test coverage ≥ 85% with end-to-end scenario tests
- [ ] Cloud VM provisioned, secured, and operational
- [ ] Vault sync verified — no data loss, no merge conflicts after 48 hours
- [ ] Claim-by-move rule tested under simulated concurrent access
- [ ] Security audit completed — no secrets in synced vault, no credentials exposed
- [ ] 72-hour unattended operation demonstrated without human intervention (excluding approvals)
- [ ] Odoo Community deployed on cloud VM with HTTPS and backups

---

## 10. Ethics and Responsible Automation

### When the AI Must NOT Act Autonomously

Regardless of configuration, the AI Employee must NEVER autonomously handle:

- **Emotional contexts:** Condolence messages, conflict resolution, sensitive personal matters
- **Legal matters:** Contract signing, legal advice, regulatory filings, disputes
- **Medical decisions:** Any health-related actions or advice
- **Financial edge cases:** Unusual transactions, new payees, amounts above thresholds
- **Irreversible actions:** Anything that cannot be easily undone
- **Identity representation:** Claiming to be human when directly asked

### Transparency Principles

1. **Disclose AI involvement:** When the AI Employee sends emails on the user's behalf, consider adding a note indicating AI assistance (configurable in Company_Handbook.md)
2. **Maintain audit trails:** All actions logged and reviewable (enforced by Section 2.5)
3. **Allow opt-out:** Provide contacts a way to request human-only communication
4. **Regular reviews:** The human reviews AI decisions on the schedule defined below

### Human Oversight Schedule

| Frequency | Activity | Time Required |
|-----------|----------|---------------|
| Daily | Dashboard check — scan for alerts and pending approvals | 2 minutes |
| Weekly | Action log review — sample 10-15 entries from `/Logs` | 15 minutes |
| Monthly | Comprehensive audit — review all approvals, rejections, errors | 1 hour |
| Quarterly | Full security and access review — rotate credentials, review permissions | 2 hours |

### Privacy Commitments

- Minimize data collection — capture only what is necessary for the task
- Local-first storage — sensitive data stays on the user's machine
- Encryption at rest — consider encrypting the Obsidian vault (OS-level encryption)
- Third-party awareness — document what data leaves the system via API calls
- Data masking — personal information of third parties is masked in logs and Dashboard

### Accountability

The human owner is ultimately responsible for all actions taken by the AI Employee. The automation runs on the owner's behalf, using the owner's credentials, acting in the owner's name. The audit trail exists to support this accountability, not replace it.

---

## 11. Amendment Process

This constitution may be amended when:

1. A new tier is started (Bronze → Silver) requiring new standards
2. A principle proves impractical during implementation
3. A security concern requires stricter rules
4. New technology or tooling requires updated standards

**Amendment Procedure:**

1. Create `AMENDMENT_<number>_<description>.md` in `docs/spec/`
2. Document: what changes, why, impact on existing code, migration steps
3. Review against tier progression gates — ensure amendment doesn't break prior work
4. Update this CONSTITUTION.md with the change
5. Update version number
6. Commit with message: `docs(constitution): <amendment description>`

**Version History:**

| Version | Date | Description |
|---------|------|-------------|
| 0.1.0-bronze | 2026-01-07 | Initial constitution for Bronze tier |

---

*This constitution governs all development on the Personal AI Employee project. Every design decision, code change, and implementation choice must be traceable to these principles. When principles conflict, the priority order is always:*

***Safety > Correctness > Simplicity > Performance***
```