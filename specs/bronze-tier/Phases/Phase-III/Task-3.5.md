# Current Task: 3.5 — Claude Project Files

## Objective
Create the configuration and documentation files that provide context to Claude Code when it is operating within this project. These files define the project identity, common commands, coding standards (by reference), and the specific "skills" (capabilities) the AI Employee possesses in the Bronze tier.

This is the LAST task in Phase 3.

## Files to Create

### 1. Project Context
**Path:** `claude/CLAUDE.md`
**Action:** Create new file

### 2. Skills Definition
**Path:** `claude/SKILLS.md`
**Action:** Create new file

### 3. Verification Test
**Path:** `tests/unit/test_claude_config.py`
**Action:** Create new file

---

## Architecture Overview

These files are informational but critical for the "AI-driven" aspect of the project.

*   **CLAUDE.md:** Acts as the "readme" for the AI agent itself. It tells Claude how to build, test, and lint the project, and summarizes the architecture.
*   **SKILLS.md:** Defines the capabilities the AI has. In Bronze tier, these map to the prompts we built in Task 3.1 (Email Triage, File Analysis, etc.).

---

## Content Specifications

### 1. claude/CLAUDE.md

```markdown
# Personal AI Employee (Digital FTE)

## Project Identity
- **Goal:** Local-first autonomous agent using Obsidian as UI/DB.
- **Stack:** Python 3.13+, UV, Pytest, Ruff, Pyright.
- **Architecture:** File-based state machine in Obsidian vault.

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
1. **Watchers:** Detect events (Gmail, Filesystem) → Create files in `/Inbox`.
2. **Orchestrator:** Moves files: `/Inbox` → `/Needs_Action` → `/Plans`.
3. **Reasoning:** Claude analyzes `/Needs_Action` → Creates `/Pending_Approval`.
4. **Action:** Human approves → Moves to `/Approved` → Executor runs → `/Done`.
5. **State:** All state lives in the Vault (Markdown files).
```

### 2. claude/SKILLS.md

```markdown
# Agent Skills (Bronze Tier)

The AI Employee possesses the following capabilities, driven by the `src/ai_employee/reasoning/` module.

## 1. Email Triage
- **Trigger:** New email file in `/Needs_Action`.
- **Input:** Email sender, subject, body, snippet.
- **Logic:** Analyzes intent, checks against Handbook priorities.
- **Output:** Priority assessment (Critical/High/Medium/Low) + Recommended Action (Reply, Archive, Task).

## 2. File Analysis
- **Trigger:** New file dropped in `/Inbox`.
- **Input:** Filename, extension, file size.
- **Logic:** Determines file purpose (invoice, report, data).
- **Output:** Filing recommendation + Priority.

## 3. Plan Generation
- **Trigger:** Complex task requiring multiple steps.
- **Input:** Task description from frontmatter.
- **Logic:** Breaks down task into atomic steps.
- **Output:** Plan file in `/Plans`.

## 4. Approval Creation
- **Trigger:** Action requiring human sign-off (high risk).
- **Input:** Proposed action details.
- **Logic:** Formats request with risk assessment and reasoning.
- **Output:** Approval request file in `/Pending_Approval`.
```

---

## Tests to Implement

### tests/unit/test_claude_config.py

Since these are non-code files, the test ensures they exist and contain key required sections.

```python
"""Tests for Claude project configuration files."""

from pathlib import Path

def test_claude_md_exists() -> None:
    """Test that CLAUDE.md exists."""

def test_claude_md_content() -> None:
    """Test that CLAUDE.md contains core commands."""

def test_skills_md_exists() -> None:
    """Test that SKILLS.md exists."""

def test_skills_md_content() -> None:
    """Test that SKILLS.md defines the 4 core skills."""
```

---

## Completion Checklist

- [ ] `claude/CLAUDE.md` created with project identity, commands, standards
- [ ] `claude/SKILLS.md` created with Bronze tier skills
- [ ] `tests/unit/test_claude_config.py` created and passing
- [ ] All tests pass: `uv run pytest tests/unit/test_claude_config.py -v`
- [ ] Git commit: `docs(claude): CLAUDE.md project context and SKILLS.md agent skills`