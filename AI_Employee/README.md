# Personal AI Employee

> **Status:** Gold Tier (v0.1.0) - Production-Ready Autonomous Agent
> **Stack:** Python 3.13+ | Obsidian | Claude Code | UV
> **Hackathon:** Documentation Complete ✅

A local-first digital employee that lives in your Obsidian vault. It watches for tasks (email, files), plans execution using Claude, requests your approval, and executes actions — all via Markdown files.

---

## ✨ Features

### Gold Tier

| Feature | Status | Description |
|---------|--------|-------------|
| **Core Pipeline** | ✅ Complete | Full Inbox → Approval → Execution workflow |
| **Email Integration** | ✅ Complete | Gmail watcher with OAuth2 authentication |
| **Multi-Platform Social** | ✅ Complete | LinkedIn, Twitter, Facebook, Instagram posting |
| **Web Research** | ✅ Complete | Multi-step research with autonomous loop |
| **Accounting Integration** | ✅ Complete | Odoo accounting (invoices, journal entries) |
| **CEO Briefings** | ✅ Complete | Automated weekly executive summaries |
| **Cross-Platform Analysis** | ✅ Complete | Social media analytics aggregation |
| **Human-in-the-Loop** | ✅ Complete | Approval workflow for all external actions |
| **Documentation** | ✅ Complete | Full architecture and lessons learned |

### Platinum Tier

| Feature | Status | Description |
|---------|--------|-------------|
| **Multi-Agent Architecture** | ✅ Complete | Cloud + Local agent coordination |
| **Cloud Agent (24/7)** | ✅ Complete | Email triage, social drafts, research, CEO briefings |
| **Local Agent** | ✅ Complete | Approvals, execution, WhatsApp, payments |
| **Git Vault Sync** | ✅ Complete | Automatic synchronization between agents |
| **Claim-by-Move** | ✅ Complete | Atomic task ownership via file moves |
| **Docker Deployment** | ✅ Complete | Cloud Agent + Odoo + PostgreSQL |
| **WhatsApp Integration** | ✅ Complete | Message handling (Local agent only) |
| **Signal System** | ✅ Complete | Cloud → Local async communication |
| **Interactive Dashboard** | ✅ Complete | Browser-based with WebSocket live updates |

---

## Quick Start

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
DRY_RUN="true"  # Safety first! Set to "false" for live mode
GMAIL_ENABLED="false"
DROP_FOLDER="~/AI_Employee_Drop"
```

### 5. Run
```bash
uv run python -m ai_employee
```

---

## Architecture

The system uses a **File-Based State Machine**. Components communicate by moving Markdown files between folders.

### Vault Structure

| Folder | State | Description |
|--------|-------|-------------|
| **Inbox** | `pending` | Raw inputs (emails, files) |
| **Needs_Action** | `needs_action` | Ready for AI reasoning |
| **Plans** | `planned` | Generated plans |
| **Pending_Approval** | `pending_approval` | Waiting for human approval |
| **Approved** | `approved` | Human approved, ready to execute |
| **In_Progress** | `in_progress` | Currently executing |
| **Done** | `done` | Completed tasks |
| **Rejected** | `rejected` | Denied or expired requests |
| **Config** | — | Company handbook, goals |
| **Logs** | — | JSONL audit logs |

### Core Components

```
┌─────────────────────────────────────────────────────────────────┐
│                        AI Employee System                        │
├─────────────────────────────────────────────────────────────────┤
│  Watchers              │  Orchestrator       │  Skills          │
│  ┌─────────────────┐   │  ┌───────────────┐  │  ┌─────────────┐ │
│  │ GmailWatcher    │   │  │ Process Inbox │  │  │ LinkedIn    │ │
│  │ FilesystemWatch │──▶│  │ Reasoning     │──│  │ Twitter     │ │
│  │ LinkedInWatcher │   │  │ Approval      │  │  │ Facebook    │ │
│  │ TwitterWatcher  │   │  │ Execution     │  │  │ Instagram   │ │
│  │ MetaWatcher     │   │  └───────────────┘  │  │ CEO Briefing│ │
│  └─────────────────┘   │                      │  │ Research    │ │
│                         │  MCP Servers        │  └─────────────┘ │
│                         │  ┌───────────────┐  │                  │
│                         │  │ Email Server  │  │                  │
│                         │  │ LinkedIn Srv  │  │                  │
│                         │  │ Browser Server│  │                  │
│                         │  │ Odoo Server   │  │                  │
│                         │  │ Twitter Server│  │                  │
│                         │  │ Meta Server   │  │                  │
│                         │  └───────────────┘  │                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Key Features

### Human-in-the-Loop Approval

Every external action requires your explicit approval:

1. AI analyzes task and creates a plan
2. Approval request appears in `/Pending_Approval`
3. You review in Obsidian and move to `/Approved` or `/Rejected`
4. AI executes only approved actions

### Multi-Step Research (Ralph Wiggum Pattern)

The system can perform autonomous multi-step research:

```
Observe → Reason → Act → Repeat
```

Example research flow:
1. Search web for "market trends 2024"
2. Navigate to promising results
3. Extract relevant information
4. Continue until sufficient information gathered

### CEO Briefings

Automated weekly executive summaries including:
- System health overview
- Task completion metrics
- Financial highlights (Odoo integration)
- Social media performance
- Recommended actions

### Social Media Automation

Generate and schedule content for:
- **LinkedIn:** Professional posts with company context
- **Twitter/X:** Concise tweets (280 char limit)
- **Facebook:** Engaging posts with image suggestions
- **Instagram:** Visual-focused captions with hashtags

---

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `VAULT_PATH` | Yes | — | Path to Obsidian vault |
| `LLM_COMMAND` | No | `claude -p` | LLM CLI command |
| `DRY_RUN` | No | `true` | Safety mode |
| `LOG_LEVEL` | No | `INFO` | Logging level |
| `GMAIL_ENABLED` | No | `false` | Enable Gmail watcher |

### Schedules

The system supports time-based scheduling via `Config/schedules.json`:

```json
{
  "schedules": [
    {"id": "ceo_briefing_weekly", "type": "weekly", "day": "Monday", "time": "08:00", "task_type": "ceo_briefing"},
    {"id": "linkedin_weekly", "type": "weekly", "day": "Tuesday", "time": "09:00", "task_type": "linkedin_post"},
    {"id": "twitter_daily", "type": "daily", "time": "10:00", "task_type": "twitter_post"}
  ]
}
```

---

## Development

### Testing
```bash
# Run all tests
uv run pytest

# With coverage
uv run pytest --cov=ai_employee --cov-report=term-missing

# Watch mode
uv run pytest -f
```

### Quality
```bash
# Linting
uv run ruff check src/

# Type Checking
uv run pyright src/

# Format
uv run ruff format src/
```

### Project Structure
```
src/ai_employee/
├── __main__.py           # Entry point
├── exceptions.py         # Custom exceptions
├── utils/                # Core utilities (vault, logging, security)
├── models/               # Data models (Task, ApprovalRequest)
├── watchers/             # Input detectors (Gmail, Filesystem, Social)
├── orchestrator/         # Core logic (Orchestrator, Watchdog, Scheduler)
├── reasoning/            # Claude integration + Skills
├── actions/              # Execution logic
└── mcp/                  # MCP protocol + servers
```

---

## Documentation

| Document | Description |
|----------|-------------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Full system architecture documentation |
| [LESSONS_LEARNED.md](LESSONS_LEARNED.md) | Retrospective analysis and recommendations |

---

## Deployment

### Local Development (Single Agent)

```bash
uv run python -m ai_employee
```

### Docker (Cloud Agent + Odoo)

```bash
docker compose up -d
# Dashboard: http://localhost:8501
# Odoo: http://localhost:8069
```

### Multi-Agent Setup

```bash
# 1. Initialize vault as Git repo
./scripts/setup_vault_repo.sh /path/to/vault git@github.com:user/vault.git

# 2. Start cloud agent (Docker or native)
AGENT_MODE=cloud VAULT_GIT_SYNC=true docker compose up -d
# OR
AGENT_MODE=cloud VAULT_GIT_SYNC=true uv run python -m ai_employee

# 3. Start local agent (separate machine with secrets)
AGENT_MODE=local VAULT_GIT_SYNC=true uv run python -m ai_employee
```

---

## Safety Features

### DRY_RUN Mode

**Default is ON.** The system will simulate all external actions without actually executing them:

```python
# Check safety mode
def is_dry_run() -> bool:
    """Returns True by default (safe mode)."""
    dry_run_value = os.environ.get('DRY_RUN', '').strip().lower()
    if not dry_run_value:
        return True  # Default to safe mode
    return dry_run_value not in {'false', '0', 'no'}
```

### Explicit Approval

Every external action goes through the approval workflow:

```
Task → Plan → Approval Request → Human Review → Execution
```

### Audit Logging

All actions are logged to JSONL files:

```
vault/Logs/2026/01/07.jsonl
```

Each entry includes:
- Timestamp
- Component
- Action
- Result
- Input/output data
- Error details (if any)

---

## MCP Servers

The system includes 8 MCP servers for external integrations:

| Server | Tools | Description |
|--------|-------|-------------|
| `email_server` | `send_email` | SMTP/Gmail email sending |
| `linkedin_server` | `post_update`, `get_profile` | LinkedIn posting |
| `browser_server` | `navigate`, `search` | Web browsing |
| `odoo_server` | `create_invoice`, `list_invoices`, etc. | Odoo accounting |
| `twitter_server` | `post_tweet`, `get_mentions`, etc. | Twitter/X |
| `meta_server` | `post_facebook`, `post_instagram`, etc. | Facebook/Instagram |
| `whatsapp_server` | `send_message`, `get_messages`, etc. | WhatsApp messaging (Local only) |
| `calendar_server` | `create_event`, `list_events`, etc. | Calendar integration |

All servers support mock mode for safe testing.

---

## Skills

The skills system provides modular task handling:

| Skill | Task Types | Description |
|-------|------------|-------------|
| `TaskReasoningSkill` | General | Analyzes tasks using Claude |
| `ResearchSkill` | `research` | Multi-step web research |
| `LinkedInPosterSkill` | `linkedin_post` | Generates LinkedIn content |
| `TwitterPosterSkill` | `twitter_post` | Generates tweets |
| `FacebookPosterSkill` | `facebook_post` | Generates Facebook posts |
| `InstagramPosterSkill` | `instagram_post` | Generates Instagram captions |
| `TwitterSummarySkill` | `twitter_summary` | Twitter activity summaries |
| `SocialMediaSummarySkill` | `social_summary` | Cross-platform analytics |
| `CEOBriefingSkill` | `ceo_briefing` | Executive summaries |
| `WhatsAppReplySkill` | `whatsapp` | WhatsApp message replies (Local only) |

---

## License

MIT

---

## Acknowledgments

Built with:
- [Claude](https://www.anthropic.com/claude) by Anthropic
- [Obsidian](https://obsidian.md) for the vault interface
- [UV](https://github.com/astral-sh/uv) for package management