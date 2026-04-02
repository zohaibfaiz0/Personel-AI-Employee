# Current Task: 6.4 — README and Documentation

## Objective
Create comprehensive user-facing documentation for the Personal AI Employee. This transforms the project from a codebase into a usable product. The README must cover installation, configuration, usage, and architecture. We also update `claude/CLAUDE.md` to reflect the completed Bronze tier state, giving the AI agent full context of its own codebase.

## Files to Create/Update

### 1. README.md
**Path:** `README.md`
**Action:** Overwrite with full documentation

### 2. Claude Context
**Path:** `claude/CLAUDE.md`
**Action:** Update with Bronze tier status

---

## README Structure

```markdown
# Personal AI Employee 🤖

> **Status:** Bronze Tier (v0.1.0) — Local-First Autonomous Agent
> **Stack:** Python 3.13+, Obsidian, Claude Code, UV

A local-first digital employee that lives in your Obsidian vault. It watches for tasks (email, files), plans execution using Claude, requests your approval, and executes actions — all via Markdown files.

## 🚀 Quick Start

### 1. Prerequisites
- Python 3.13+
- [UV](https://github.com/astral-sh/uv) (package manager)
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code/overview) (authenticated)
- Obsidian (for UI)

### 2. Installation
```bash
git clone https://github.com/yourusername/ai-employee.git
cd ai-employee
uv sync
```

### 3. Setup
```bash
# Initialize your vault (creates folders and templates)
export VAULT_PATH="/path/to/your/obsidian/vault"
uv run python scripts/setup_vault.py

# Run health check
uv run python scripts/health_check.py
```

### 4. Configuration (.env)
Copy `.env.example` to `.env`:
```ini
VAULT_PATH="/path/to/your/vault"
LOG_LEVEL="INFO"
GMAIL_ENABLED="false"
DROP_FOLDER="/path/to/downloads"
```

### 5. Run
```bash
uv run python -m ai_employee
```

---

## 🧠 Architecture

The system uses a **File-Based State Machine**. Components communicate by moving Markdown files between folders.

| Folder | State | Description |
|--------|-------|-------------|
| **Inbox** | `pending` | Raw inputs (emails, files) |
| **Needs_Action** | `needs_action` | Ready for AI reasoning |
| **Plans** | `planned` | Generated plans |
| **Pending_Approval** | `pending_approval` | Waiting for human ✅ |
| **Approved** | `approved` | Human approved, ready to execute |
| **In_Progress** | `in_progress` | Currently executing |
| **Done** | `done` | Completed tasks |
| **Rejected** | `rejected` | Denied or expired requests |

### Core Components
- **Watchers:** Detect input (Gmail, File Drop) → write to `/Inbox`
- **Orchestrator:** Moves files, triggers reasoning, manages lifecycle
- **Claude Interface:** Analyzes tasks, generates plans
- **Action Executor:** Executes approved plans (Dry run in Bronze)
- **Watchdog:** Monitors process health, auto-restarts components

---

## 🛠️ Development

### Testing
```bash
# Run all tests
uv run pytest

# Watch mode
uv run pytest -f
```

### Quality
```bash
# Linting
uv run ruff check src/

# Type Checking
uv run pyright src/
```

## 📜 License
MIT
```

---

## claude/CLAUDE.md Update

This file provides context to the AI agent about the project it lives in.

```markdown
# Personal AI Employee — Project Context

## Identity
- **Name:** Personal AI Employee
- **Tier:** Bronze (Foundation)
- **Architecture:** Local-first, file-based state machine (Obsidian)

## Codebase Structure
- `src/ai_employee/utils/`: Core utilities (vault, logging, security)
- `src/ai_employee/models/`: Data models (Task, ApprovalRequest)
- `src/ai_employee/watchers/`: Input detectors (Gmail, Filesystem)
- `src/ai_employee/orchestrator/`: Core logic (Orchestrator, Watchdog, Dashboard)
- `src/ai_employee/reasoning/`: Claude integration
- `src/ai_employee/actions/`: Execution logic (Approval, ActionExecutor)

## Development Rules
- **Package Manager:** UV
- **Testing:** Pytest (100% coverage target for core)
- **Linting:** Ruff (strict)
- **Typing:** Pyright (strict)
- **Imports:** Absolute imports only
- **No Prints:** Use `logging.getLogger(__name__)`

## Common Commands
- Test: `uv run pytest`
- Lint: `uv run ruff check .`
- Type: `uv run pyright`
- Run: `uv run python -m ai_employee`
```