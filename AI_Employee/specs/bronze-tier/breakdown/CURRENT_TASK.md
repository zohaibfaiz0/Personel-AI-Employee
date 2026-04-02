
```markdown
# Current Task: 1.1 — Project Scaffolding

## Objective
Create the complete project directory structure, initialize UV project, configure all tooling, and prepare for implementation.

## This is a SCAFFOLDING task
- Create directories
- Create configuration files (pyproject.toml, .gitignore, .env.example)
- Create empty __init__.py files
- Create placeholder/template files
- NO implementation code yet (that comes in later tasks)

---

## Step 1: Create Root Project Structure

Create these directories and files at project root:

```
AI_Employee/
├── .gitignore
├── .env.example
├── pyproject.toml
├── README.md
├── specs/
│   └── bronze-tier/
│       └── breakdown/
│           ├── CHEATSHEET.md          (already exists)
│           ├── CURRENT_TASK.md        (this file)
│           └── refs/                  (create empty)
├── src/
│   └── ai_employee/
│       ├── __init__.py
│       ├── exceptions.py              (empty, placeholder)
│       ├── utils/
│       │   ├── __init__.py
│       │   ├── vault.py               (empty, placeholder)
│       │   ├── markdown.py            (empty, placeholder)
│       │   ├── retry.py               (empty, placeholder)
│       │   ├── security.py            (empty, placeholder)
│       │   └── logging_config.py      (empty, placeholder)
│       ├── models/
│       │   ├── __init__.py
│       │   ├── task.py                (empty, placeholder)
│       │   ├── approval.py            (empty, placeholder)
│       │   └── log_entry.py           (empty, placeholder)
│       ├── watchers/
│       │   ├── __init__.py
│       │   ├── base_watcher.py        (empty, placeholder)
│       │   ├── gmail_watcher.py       (empty, placeholder)
│       │   └── filesystem_watcher.py  (empty, placeholder)
│       ├── orchestrator/
│       │   ├── __init__.py
│       │   ├── orchestrator.py        (empty, placeholder)
│       │   └── watchdog.py            (empty, placeholder)
│       ├── reasoning/
│       │   ├── __init__.py
│       │   ├── claude_interface.py    (empty, placeholder)
│       │   └── prompt_templates.py    (empty, placeholder)
│       └── actions/
│           ├── __init__.py
│           ├── approval_handler.py    (empty, placeholder)
│           └── action_executor.py     (empty, placeholder)
├── tests/
│   ├── __init__.py
│   ├── conftest.py                    (empty, placeholder)
│   ├── unit/
│   │   └── __init__.py
│   ├── integration/
│   │   └── __init__.py
│   └── fixtures/
│       └── sample_vault/
│           └── .gitkeep
├── scripts/
│   └── .gitkeep
├── claude/
│   └── .gitkeep
├── mcp_servers/
│   └── .gitkeep
└── vault/
    └── .gitkeep
```

---

## Step 2: File Contents

### .gitignore
```gitignore
# Environment
.env
.env.local
.env.*.local

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
.venv/
venv/
ENV/

# UV
.uv/

# IDE
.idea/
.vscode/
*.swp
*.swo
*~

# Testing
.coverage
.pytest_cache/
htmlcov/
.tox/
.nox/

# Type checking
.pyright/
.mypy_cache/

# Linting
.ruff_cache/

# Project specific
vault/
!vault/.gitkeep
*.tmp
*.log
.internal/
sessions/
*.session

# OS
.DS_Store
Thumbs.db
```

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
include = ["src"]
exclude = ["**/__pycache__", "build", "dist", ".venv"]
reportMissingTypeStubs = false
reportUnknownMemberType = false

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

### src/ai_employee/__init__.py
```python
"""Personal AI Employee - Local-first autonomous agent.

A system that monitors your digital life (email, files), reasons about
what needs attention, proposes actions, and waits for human approval
before executing anything sensitive.
"""

__version__ = '0.1.0'
```

### All other __init__.py files (utils, models, watchers, etc.)
```python
"""Package marker."""
```

### Placeholder .py files (exceptions.py, vault.py, etc.)
```python
"""Module placeholder - to be implemented."""
```

### README.md
```markdown
# Personal AI Employee 🤖

> Your life and business on autopilot.
> Local-first, agent-driven, human-in-the-loop.

## Status

🚧 **Bronze Tier - In Development**

## What is This?

A Personal AI Employee is an autonomous agent that operates 24/7, managing
personal and business affairs through a local-first architecture.

## Quick Start

```bash
# Clone the repository
git clone <repo-url>
cd AI_Employee

# Install dependencies
uv sync --dev

# Create configuration
cp .env.example .env
# Edit .env with your settings

# Run tests
uv run pytest

# Start the system
uv run python -m ai_employee
```

## Documentation

- [Constitution](specs/bronze-tier/CONSTITUTION.md) - Coding standards and principles
- [Specification](specs/bronze-tier/SPECIFICATION.md) - What we're building
- [Plan](specs/bronze-tier/PLAN.md) - How we're building it
- [Tasks](specs/bronze-tier/TASKS.md) - Implementation task list

## License

MIT
```

### tests/conftest.py (placeholder)
```python
"""Shared test fixtures for AI Employee test suite."""

# Fixtures will be implemented in Task 1.12
```

### tests/unit/__init__.py and tests/integration/__init__.py
```python
"""Test package marker."""
```

---

## Step 3: Initialize UV and Git

After creating all files, run these commands:

```bash
# Navigate to project root
cd AI_Employee

# Initialize UV project (creates .venv and installs deps)
uv sync --dev

# Verify installation
uv run python -c "import ai_employee; print(ai_employee.__version__)"
# Should print: 0.1.0

# Verify tools work
uv run ruff check src/
uv run pyright src/
uv run pytest

# Initialize Git repository
git init
git add .
git commit -m "chore(init): project scaffolding and tooling setup"
```

---

## Completion Checklist

- [ ] All directories created as specified
- [ ] .gitignore created with all patterns
- [ ] .env.example created with all variables documented
- [ ] pyproject.toml created with all dependencies and tool configs
- [ ] src/ai_employee/__init__.py has version "0.1.0"
- [ ] All __init__.py files created in packages
- [ ] All placeholder .py files created
- [ ] README.md created
- [ ] tests/ structure created with conftest.py
- [ ] scripts/, claude/, mcp_servers/, vault/ directories with .gitkeep
- [ ] specs/bronze-tier/breakdown/refs/ directory created
- [ ] `uv sync --dev` completes without errors
- [ ] `uv run python -c "import ai_employee"` works
- [ ] `uv run ruff check src/` passes (no files to check yet = pass)
- [ ] `uv run pyright src/` passes
- [ ] `uv run pytest` runs (0 tests collected, no errors)
- [ ] Git initialized and initial commit made
```