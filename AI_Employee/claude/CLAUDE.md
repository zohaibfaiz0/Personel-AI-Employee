# Personal AI Employee - Project Context

## Identity
- **Name:** Personal AI Employee
- **Tier:** Bronze (Foundation) - v0.1.0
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
- **Testing:** Pytest (70%+ coverage for Bronze tier)
- **Linting:** Ruff (strict)
- **Typing:** Pyright (strict)
- **Imports:** Absolute imports only
- **No Prints:** Use `logging.getLogger(__name__)`

## Core Commands
- **Install:** `uv sync`
- **Run System:** `uv run python -m ai_employee`
- **Setup Vault:** `uv run python scripts/setup_vault.py`
- **Health Check:** `uv run python scripts/health_check.py`
- **Test:** `uv run pytest` or `uv run pytest tests/unit/ -v`
- **Lint:** `uv run ruff check src/ tests/ scripts/`
- **Type Check:** `uv run pyright src/`
- **Format:** `uv run ruff format src/ tests/ scripts/`

## Coding Standards
- **Quotes:** Single quotes ONLY (`'string'`).
- **Types:** Full type hints on ALL functions.
- **Docs:** Google-style docstrings.
- **Imports:** Clean order (stdlib -> third-party -> local).
- **Logging:** Use `logging`, NEVER `print()` in `src/`.
- **Paths:** Use `pathlib.Path`, NEVER `os.path`.

## Architecture Summary
1. **Watchers:** Detect events (Gmail, Filesystem) - Create files in `/Inbox`.
2. **Orchestrator:** Moves files: `/Inbox` -> `/Needs_Action` -> `/Plans`.
3. **Reasoning:** Claude analyzes `/Needs_Action` - Creates `/Pending_Approval`.
4. **Action:** Human approves -> Moves to `/Approved` -> Executor runs -> `/Done`.
5. **State:** All state lives in the Vault (Markdown files).

## Bronze Tier Status
Bronze tier establishes the foundation:
- File-based state machine with vault manager
- Gmail and filesystem watchers
- Claude Code integration for reasoning
- Human-in-the-loop approval workflow
- Dry-run mode for safe testing
- Comprehensive test coverage (70%+)
- Health monitoring and auto-restart

All external actions are blocked by DRY_RUN mode by default.
