```markdown
# SPECIFICATION.md
# Personal AI Employee — Product Specification

> **Version:** 0.2.0-silver
> **Created:** 2026-01-07
> **Last Updated:** 2026-02-28
> **Status:** Active
> **Tier:** Silver (Functional Assistant — Implemented) / Gold (Autonomous Research — Planned)
> **Companion Document:** CONSTITUTION.md (coding standards and principles)

---

## Table of Contents

1. [Product Vision](#1-product-vision)
2. [Problem Statement](#2-problem-statement)
3. [Target User](#3-target-user)
4. [Scope Definition](#4-scope-definition)
5. [System Overview](#5-system-overview)
6. [Functional Requirements](#6-functional-requirements)
   - 6.1 [FR-01: Vault Initialization and Structure](#61-fr-01-vault-initialization-and-structure)
   - 6.2 [FR-02: File Lifecycle State Machine](#62-fr-02-file-lifecycle-state-machine)
   - 6.3 [FR-03: Gmail Watcher](#63-fr-03-gmail-watcher)
   - 6.4 [FR-04: Filesystem Watcher](#64-fr-04-filesystem-watcher)
   - 6.5 [FR-05: Orchestrator](#65-fr-05-orchestrator)
   - 6.6 [FR-06: Claude Code Reasoning Interface](#66-fr-06-claude-code-reasoning-interface)
   - 6.7 [FR-07: Human-in-the-Loop Approval Workflow](#67-fr-07-human-in-the-loop-approval-workflow)
   - 6.8 [FR-08: Dashboard Generation](#68-fr-08-dashboard-generation)
   - 6.9 [FR-09: System Health Monitoring](#69-fr-09-system-health-monitoring)
   - 6.10 [FR-10: Audit Logging](#610-fr-10-audit-logging)
   - 6.11 [FR-11: Agent Skills](#611-fr-11-agent-skills)
   - 6.12 [FR-12: Configuration via Company Handbook](#612-fr-12-configuration-via-company-handbook)
7. [Non-Functional Requirements](#7-non-functional-requirements)
8. [User Stories](#8-user-stories)
   - 8.1 [Epic 1: System Setup and Initialization](#81-epic-1-system-setup-and-initialization)
   - 8.2 [Epic 2: Email Monitoring and Triage](#82-epic-2-email-monitoring-and-triage)
   - 8.3 [Epic 3: Local File Monitoring](#83-epic-3-local-file-monitoring)
   - 8.4 [Epic 4: AI Reasoning and Planning](#84-epic-4-ai-reasoning-and-planning)
   - 8.5 [Epic 5: Human Approval Workflow](#85-epic-5-human-approval-workflow)
   - 8.6 [Epic 6: Dashboard and Visibility](#86-epic-6-dashboard-and-visibility)
   - 8.7 [Epic 7: System Reliability](#87-epic-7-system-reliability)
   - 8.8 [Epic 8: Security and Privacy](#88-epic-8-security-and-privacy)
9. [Data Models](#9-data-models)
   - 9.1 [Task Model](#91-task-model)
   - 9.2 [Approval Request Model](#92-approval-request-model)
   - 9.3 [Log Entry Model](#93-log-entry-model)
   - 9.4 [System Health Model](#94-system-health-model)
10. [Acceptance Criteria](#10-acceptance-criteria)
11. [Out of Scope (Bronze Tier)](#11-out-of-scope-bronze-tier)
12. [Future Tier Preview](#12-future-tier-preview)
13. [Risks and Mitigations](#13-risks-and-mitigations)
14. [Glossary](#14-glossary)

---

## 1. Product Vision

### What We Are Building

A **Personal AI Employee** — an autonomous, local-first AI agent that monitors the user's digital life (email, local files), reasons about what needs attention, proposes actions, and waits for human approval before executing anything sensitive. It operates like a diligent junior employee: always watching, always organizing, always ready with suggestions — but never acting without the boss's sign-off.

### Why We Are Building It

Today, knowledge workers spend 2-3 hours daily on email triage, file organization, task tracking, and context-switching between tools. This cognitive overhead is the "hidden tax" of modern work. An AI Employee eliminates this tax by:

- **Watching** your inputs 24/7 (even when you're not at your desk)
- **Triaging** incoming items by priority and type automatically
- **Planning** multi-step responses using AI reasoning
- **Presenting** clear action proposals for your approval
- **Tracking** everything in a transparent, auditable, local-first system

### The Bronze Tier Promise

At the end of Bronze tier implementation, the user will have:

> A working system where emails and local file drops are automatically detected, triaged into an organized Obsidian vault, analyzed by Claude Code which generates action plans, and presented to the user for approval — with full audit logging and a real-time dashboard showing system status.

The user opens their Obsidian vault and sees **exactly** what happened while they were away, what needs their attention, and what the AI recommends they do about it.

---

## 2. Problem Statement

### Primary Problems

| # | Problem | Impact | Current Workaround |
|---|---------|--------|--------------------|
| P1 | Important emails get buried in noise | Missed opportunities, late responses, lost revenue | Manual scanning multiple times per day |
| P2 | No central place to see "what needs my attention" | Context-switching fatigue, things fall through cracks | Mental tracking, scattered TODO lists |
| P3 | Repetitive triage decisions waste cognitive energy | Decision fatigue, reduced focus for important work | Doing it manually every time |
| P4 | No audit trail of what was handled and when | Can't verify, can't improve, can't delegate | Memory and email search |
| P5 | Files dropped in folders require manual processing | Delay, forgotten items | Checking folders manually |
| P6 | AI tools require manual invocation for every task | Friction, underutilization | Only using AI when remembering to |

### Root Cause

Current tools are **reactive** — they wait for the user to check, to search, to ask, to act. There is no system that **proactively** monitors, triages, and prepares actions for the user's review.

### Success Metric

The system is successful when the user can:

1. Step away from their computer for 4+ hours
2. Return and open Obsidian
3. See a complete summary of everything that happened
4. Review and approve/reject AI-proposed actions in under 5 minutes
5. Trust that nothing important was missed

---

## 3. Target User

### Primary Persona: The Solo Operator

| Attribute | Description |
|-----------|-------------|
| **Who** | Freelancer, solopreneur, small business owner, or independent consultant |
| **Technical Level** | Intermediate — comfortable with terminal, understands APIs, can prompt AI |
| **Pain Point** | Overwhelmed by operational overhead that distracts from revenue-generating work |
| **Tools Currently Using** | Gmail, file-based workflows, maybe a TODO app, wants to use AI more |
| **Time Available** | 8-12 hours for Bronze setup, then 5-10 minutes daily for oversight |
| **Trust Level** | Cautious — wants to see what the AI does before trusting it with autonomy |
| **Privacy Concern** | High — prefers local-first, doesn't want data in yet another cloud service |

### User Expectations

- "I want to see everything in one place when I sit down to work"
- "I want the AI to tell me what's important, not make me search for it"
- "I want to approve things before they happen — I'm not ready for full autopilot"
- "I want to understand what the AI did and why — no black boxes"
- "I don't want to learn a new complex tool — just show me Markdown files"

---

## 4. Scope Definition

### In Scope (Bronze Tier)

| Category | Included |
|----------|----------|
| **Perception** | Gmail polling for new/unread/important emails |
| **Perception** | Local filesystem monitoring for dropped files |
| **State Management** | Obsidian vault with defined folder structure as state machine |
| **Reasoning** | Claude Code invocation for task analysis and planning |
| **Approval** | File-based human-in-the-loop approval workflow |
| **Visibility** | Auto-generated Dashboard.md with system status |
| **Visibility** | SYSTEM_HEALTH.md showing component status |
| **Audit** | Structured JSONL logging of all actions and state transitions |
| **Configuration** | Company_Handbook.md for behavioral rules |
| **Configuration** | Business_Goals.md for business context |
| **Safety** | DRY_RUN mode preventing real external actions |
| **Safety** | Approval required for ALL external actions |
| **Reliability** | Basic error handling with retry logic |
| **Reliability** | Watchdog process for crash recovery |
| **Setup** | Automated vault initialization script |
| **Setup** | Health check script for verifying configuration |

### Explicitly Out of Scope (Bronze Tier)

| Category | Excluded | Deferred To |
|----------|----------|-------------|
| WhatsApp monitoring | No WhatsApp watcher | Silver |
| Social media posting | No LinkedIn/Twitter/Instagram | Silver |
| Email sending | No outbound email execution | Silver (MCP) |
| Payment processing | No banking integration | Gold |
| MCP server execution | No external action execution | Silver |
| Cloud deployment | No remote/VM operation | Platinum |
| Multi-agent coordination | No Cloud+Local split | Platinum |
| ERP integration | No Odoo | Gold |
| Calendar management | No calendar events | Silver |
| Auto-approval thresholds | All actions need manual approval | Silver |
| Ralph Wiggum loop | No autonomous multi-step completion | Gold |
| CEO Briefing generation | No weekly business audit | Gold |

---

## 5. System Overview

### Conceptual Architecture (Bronze Tier)

```
┌──────────────────────────────────────────────────────────────┐
│                    EXTERNAL WORLD                             │
│              Gmail Account    Local Drop Folder               │
└──────────┬───────────────────────────┬───────────────────────┘
           │                           │
           ▼                           ▼
┌──────────────────────────────────────────────────────────────┐
│              PERCEPTION LAYER (Watchers)                      │
│                                                              │
│   Gmail Watcher              Filesystem Watcher              │
│   (polls every 2 min)        (event-driven)                  │
│                                                              │
│   Detects new emails         Detects new file drops          │
│   Creates .md in /Inbox      Creates .md in /Inbox           │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────┐
│              OBSIDIAN VAULT (Local Filesystem)                │
│                                                              │
│   /Inbox → /Needs_Action → /Plans → /Pending_Approval       │
│                                     ↓           ↓            │
│                              /Approved    /Rejected          │
│                                  ↓                           │
│                            /In_Progress → /Done              │
│                                                              │
│   + Dashboard.md    + SYSTEM_HEALTH.md    + /Logs            │
│   + /Config (Company_Handbook.md, Business_Goals.md)         │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────┐
│              REASONING LAYER (Claude Code)                    │
│                                                              │
│   Triggered by Orchestrator when files appear in             │
│   /Needs_Action                                              │
│                                                              │
│   1. Reads task file + Company_Handbook.md                   │
│   2. Reasons about appropriate action                        │
│   3. Writes Plan.md to /Plans                                │
│   4. Writes Approval Request to /Pending_Approval            │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│              ORCHESTRATION LAYER                              │
│                                                              │
│   Orchestrator.py:                                           │
│   - Scans /Inbox → moves to /Needs_Action (triage)          │
│   - Detects /Needs_Action files → triggers Claude            │
│   - Detects /Approved files → moves to /In_Progress → /Done │
│   - Refreshes Dashboard.md every 5 minutes                  │
│   - Handles approval expiry (24h → /Rejected)               │
│                                                              │
│   Watchdog.py:                                               │
│   - Monitors Orchestrator + Watcher processes                │
│   - Restarts crashed components                              │
│   - Updates SYSTEM_HEALTH.md                                 │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│              HUMAN INTERACTION                                │
│                                                              │
│   Opens Obsidian vault → Reads Dashboard.md                  │
│   Reviews /Pending_Approval files                            │
│   Moves to /Approved or /Rejected                            │
│   (That's it — 5 minutes of human time)                      │
└──────────────────────────────────────────────────────────────┘
```

### Information Flow (Bronze Tier)

```
1. DETECT    Gmail Watcher polls → finds 3 new emails
                                 ↓
2. CAPTURE   Creates 3 .md files in /Inbox with email metadata + content
                                 ↓
3. TRIAGE    Orchestrator scans /Inbox every 10s
             Moves files to /Needs_Action (all emails in Bronze)
                                 ↓
4. REASON    Orchestrator triggers Claude Code
             Claude reads each file + Company_Handbook.md
             Claude writes analysis + suggested actions
             Claude creates Plan.md in /Plans
             Claude creates Approval Request in /Pending_Approval
                                 ↓
5. DISPLAY   Orchestrator refreshes Dashboard.md
             Dashboard shows: "3 items need your approval"
                                 ↓
6. DECIDE    Human opens Obsidian, reads Dashboard
             Reviews each approval request
             Moves to /Approved or /Rejected
                                 ↓
7. COMPLETE  Orchestrator detects approved files
             (Bronze: logs action as "approved, awaiting execution")
             (Silver+: executes via MCP server)
             Moves file to /Done
             Updates Dashboard
             Writes log entry
```

---

## 6. Functional Requirements

### 6.1 FR-01: Vault Initialization and Structure

**ID:** FR-01
**Priority:** Critical (must be implemented first)
**Description:** The system must provide an automated setup script that creates a fully structured Obsidian vault with all required folders, template files, and configuration documents.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-01.1 | A `setup_vault.py` script creates the vault at the path specified by the `VAULT_PATH` environment variable | Run script → vault directory exists at specified path |
| FR-01.2 | The script creates all 11 required state folders: `Inbox`, `Needs_Action`, `Plans`, `Pending_Approval`, `Approved`, `Rejected`, `In_Progress`, `Done`, `Logs`, `Briefings`, `Config`, `Accounting` | Run script → all 11 folders exist |
| FR-01.3 | The script creates a `Logs` subdirectory structure: `Logs/YYYY/MM/` for the current year and month | Run script → nested log directories exist |
| FR-01.4 | The script creates template `Dashboard.md` at vault root with the canonical format from CONSTITUTION Section 5.2 | Run script → Dashboard.md exists with correct format |
| FR-01.5 | The script creates template `SYSTEM_HEALTH.md` at vault root with initial "all components not started" status | Run script → SYSTEM_HEALTH.md exists |
| FR-01.6 | The script creates template `Company_Handbook.md` in `/Config` with all required sections from CONSTITUTION Section 5.3 | Run script → file exists with correct sections |
| FR-01.7 | The script creates template `Business_Goals.md` in `/Config` with placeholder sections for revenue targets and project tracking | Run script → file exists with correct sections |
| FR-01.8 | The script is idempotent — running it twice does not duplicate or overwrite existing content | Run script twice → no data loss, no duplicates |
| FR-01.9 | The script validates the `VAULT_PATH` environment variable exists and the path is writable | Run without env var → clear error message |
| FR-01.10 | The script logs every action it takes (folder created, file written, already exists) | Run script → console output shows every action |
| FR-01.11 | The script creates a `.gitignore` inside the vault that excludes sensitive content patterns (`.env`, sessions, credentials) | Run script → `.gitignore` exists with patterns |

**Constraints:**

- Script must work on macOS, Linux, and Windows
- Script must complete in under 10 seconds
- Script must not require any external services (no network calls)

---

### 6.2 FR-02: File Lifecycle State Machine

**ID:** FR-02
**Priority:** Critical
**Description:** The system must implement a file-based state machine where a file's current folder represents its current state. Files transition between folders in a defined forward-only sequence, and every transition is logged.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-02.1 | Files move through the pipeline: `Inbox` → `Needs_Action` → `Plans` → `Pending_Approval` → `Approved`/`Rejected` → `In_Progress` → `Done` | Trace a file through complete lifecycle |
| FR-02.2 | Backward transitions are prevented — a file in `Plans` cannot be moved back to `Inbox` | Attempt backward move → error logged, move prevented |
| FR-02.3 | A file exists in exactly one folder at any time — move operations are atomic (move, not copy) | After move → file absent from source folder |
| FR-02.4 | Files in `/Done` are never modified or deleted by any system component | Attempt to modify `/Done` file → operation rejected |
| FR-02.5 | Every state transition generates a log entry with: timestamp, file name, source folder, destination folder, actor (component name) | Move file → check log → entry present with all fields |
| FR-02.6 | If a file cannot be processed, it remains in its current folder with `status: error` and `error: <description>` added to its YAML frontmatter | Processing failure → file stays, frontmatter updated |
| FR-02.7 | The vault utility module provides a `move_task` function that enforces all transition rules | Call `move_task` with invalid transition → raises `VaultError` |
| FR-02.8 | No component may skip a state (e.g., moving directly from `Inbox` to `Done`) | Attempt skip → `VaultError` raised |
| FR-02.9 | All files in the pipeline have valid YAML frontmatter with required fields: `type`, `created`, `status`, `priority`, `source` | Scan any folder → all files have valid frontmatter |
| FR-02.10 | Status field in frontmatter is updated to reflect current folder (e.g., file in `In_Progress` has `status: in_progress`) | Move file → frontmatter status updated |

**Valid State Transitions:**

```
From                → Valid Destinations
─────────────────────────────────────────
Inbox               → Needs_Action
Needs_Action        → Plans
Plans               → Pending_Approval
Pending_Approval    → Approved, Rejected
Approved            → In_Progress
In_Progress         → Done
Rejected            → (terminal state — archive only)
Done                → (terminal state — immutable)
```

---

### 6.3 FR-03: Gmail Watcher

**ID:** FR-03
**Priority:** High
**Description:** A background process that polls the user's Gmail account at regular intervals, detects new unread and/or important emails, and creates structured Markdown files in the vault's `/Inbox` folder for each detected email.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-03.1 | Polls Gmail API for unread emails at a configurable interval (default: 120 seconds) | Start watcher → observe polling at correct interval |
| FR-03.2 | Uses OAuth2 authentication with credentials stored in environment variables | Configure env vars → watcher authenticates successfully |
| FR-03.3 | Detects new emails that have not been previously processed (deduplication by message ID) | Send email → file created. Check again → no duplicate |
| FR-03.4 | Creates one `.md` file per email in `/Inbox` with format: `EMAIL_<messageId>_<YYYY-MM-DD>.md` | New email → correctly named file appears in `/Inbox` |
| FR-03.5 | Generated file includes YAML frontmatter with: `type: email`, `created`, `status: pending`, `priority` (derived from email labels/headers), `source: gmail_watcher`, `from`, `subject`, `message_id` | Check created file → all frontmatter fields present and correct |
| FR-03.6 | Generated file body includes: sender, subject, email content snippet (first 500 chars), and a "Suggested Actions" section with checkboxes | Check created file → body sections present |
| FR-03.7 | Persists the set of processed message IDs to prevent re-processing after restart | Stop watcher → restart → previously processed emails not re-created |
| FR-03.8 | Handles Gmail API rate limits gracefully with exponential backoff | Simulate rate limit → watcher retries with increasing delay |
| FR-03.9 | Handles expired OAuth tokens by logging an `AuthenticationError` and creating a system alert file in `/Needs_Action` | Expire token → alert file created, watcher pauses |
| FR-03.10 | Handles network timeouts by retrying up to 3 times with exponential backoff | Simulate timeout → retries observed in logs |
| FR-03.11 | Logs every poll cycle: number of new emails found, files created, errors encountered | Check console/log output → poll information present |
| FR-03.12 | Runs as an independent process that can be started and stopped without affecting other components | Start/stop watcher → orchestrator and other components unaffected |
| FR-03.13 | Email addresses in created files are stored as-is in frontmatter (for processing) but masked in logs | Check log output → addresses masked (c***@example.com) |
| FR-03.14 | Configurable Gmail query filter (default: `is:unread`, configurable via `Company_Handbook.md` or environment variable) | Change filter → watcher uses new query |

**Priority Derivation Logic:**

| Gmail Signal | Assigned Priority |
|-------------|-------------------|
| Label: IMPORTANT and is:unread | `critical` |
| Label: IMPORTANT | `high` |
| is:unread (no special labels) | `medium` |
| All other | `low` |

---

### 6.4 FR-04: Filesystem Watcher

**ID:** FR-04
**Priority:** High
**Description:** A background process that monitors a designated "drop folder" on the local filesystem. When a user drops a file into this folder, the watcher detects the event and creates a corresponding task file in the vault's `/Inbox` folder.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-04.1 | Monitors a configurable drop folder path (default: `~/AI_Employee_Drop/`) using event-driven detection (not polling) | Drop file → detection within 2 seconds |
| FR-04.2 | Creates a task file in `/Inbox` for each detected file with format: `FILE_<sanitized_name>_<YYYY-MM-DD>.md` | Drop file → task file appears in `/Inbox` |
| FR-04.3 | The task file includes YAML frontmatter with: `type: file`, `created`, `status: pending`, `priority: medium`, `source: filesystem_watcher`, `original_name`, `original_path`, `file_size_bytes`, `file_extension` | Check task file → all frontmatter fields present |
| FR-04.4 | The task file body includes: file name, size, type, and a "Suggested Actions" section | Check task file → body sections present |
| FR-04.5 | The original file is copied (not moved) to a staging area within the vault (e.g., `/Inbox/attachments/`) to preserve the original | Drop file → original remains in drop folder, copy in vault |
| FR-04.6 | Sanitizes file names to remove special characters, spaces (replaced with underscores), and limits length to 100 characters | Drop file with special chars → clean file name in vault |
| FR-04.7 | Ignores hidden files (starting with `.`) and temporary files (ending with `.tmp`, `.swp`, `.part`) | Drop hidden file → no task created |
| FR-04.8 | Ignores directories — only individual files trigger processing | Drop folder → no task created |
| FR-04.9 | Handles rapid successive drops (e.g., 10 files at once) without missing any | Drop 10 files → 10 task files created |
| FR-04.10 | Logs every detection: file name, size, action taken | Check logs → detection entries present |
| FR-04.11 | Runs as an independent process | Start/stop independently without affecting other components |
| FR-04.12 | Creates the drop folder if it doesn't exist on startup | Start watcher without drop folder → folder created |

---

### 6.5 FR-05: Orchestrator

**ID:** FR-05
**Priority:** Critical
**Description:** The central coordination process that manages the flow of files through the vault state machine. It scans folders at regular intervals, triggers Claude Code reasoning, handles approval workflows, manages file transitions, and refreshes the Dashboard.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-05.1 | Scans `/Inbox` every 10 seconds for new files and moves them to `/Needs_Action` | File in `/Inbox` → moved to `/Needs_Action` within 10s |
| FR-05.2 | When files appear in `/Needs_Action`, triggers Claude Code reasoning interface to process them | File in `/Needs_Action` → Claude invoked |
| FR-05.3 | Scans `/Approved` every 10 seconds for newly approved files | File moved to `/Approved` → detected within 10s |
| FR-05.4 | For approved files in Bronze tier: moves to `/In_Progress`, logs the approval, then moves to `/Done` (no execution — execution comes in Silver tier with MCP) | Approve file → moves through `/In_Progress` → `/Done` with log entries |
| FR-05.5 | Scans `/Pending_Approval` for expired requests (older than 24 hours) and moves them to `/Rejected` with `reason: expired` in frontmatter | File sits 24h → auto-moved to `/Rejected` |
| FR-05.6 | Refreshes `Dashboard.md` every 5 minutes by scanning all folders and computing current state | Wait 5 min → Dashboard.md reflects current vault state |
| FR-05.7 | Processes files in priority order: `critical` → `high` → `medium` → `low` | Multiple files with different priorities → highest processed first |
| FR-05.8 | Processes a maximum of 20 items per scan cycle to prevent resource exhaustion | 50 files in `/Inbox` → 20 processed per cycle |
| FR-05.9 | Handles interruption gracefully: if stopped mid-cycle, partial state is consistent (no orphaned files) | Kill orchestrator mid-cycle → all files in valid folders |
| FR-05.10 | On startup, checks `/In_Progress` for any orphaned files from a previous crash and re-processes them | Start with files in `/In_Progress` → files are re-processed |
| FR-05.11 | Logs every action: folder scanned, files found, transitions made, Claude invocations, errors | Check logs → comprehensive activity record |
| FR-05.12 | Runs as a single instance — detects if another orchestrator is already running and exits with a warning | Start second instance → clear error, second instance exits |
| FR-05.13 | Respects DRY_RUN mode — all file operations still execute (they're internal) but any future external action hooks are skipped | Set DRY_RUN=true → internal operations work, external hooks skipped |
| FR-05.14 | Implements configurable scan intervals via `pyproject.toml` | Change interval in config → orchestrator uses new interval |

---

### 6.6 FR-06: Claude Code Reasoning Interface

**ID:** FR-06
**Priority:** High
**Description:** A wrapper module that invokes Claude Code as a subprocess, providing it with task context (the file to process + Company Handbook rules) and capturing its output (analysis, plan, and approval requests) as structured Markdown files.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-06.1 | Invokes Claude Code via subprocess with the task file content and Company_Handbook.md as context | Trigger reasoning → Claude subprocess starts with correct input |
| FR-06.2 | Uses structured prompt templates that instruct Claude to output: (a) analysis of the task, (b) recommended actions, (c) required approvals | Inspect prompt sent → contains structured instructions |
| FR-06.3 | Parses Claude's output and creates a `PLAN_<identifier>_<date>.md` file in `/Plans` with: analysis, step-by-step actions, and which steps need approval | After reasoning → Plan file in `/Plans` with correct format |
| FR-06.4 | For each action requiring approval, creates an `APPROVAL_REQUEST_<type>_<id>_<date>.md` file in `/Pending_Approval` | Plan has approval-needed actions → approval files created |
| FR-06.5 | Enforces a timeout of 300 seconds (5 minutes) per Claude invocation | Claude takes >5 min → subprocess killed, error logged |
| FR-06.6 | Handles Claude Code unavailability (not installed, API down) by logging error and leaving the task file in `/Needs_Action` for retry | Claude unavailable → file stays, error logged, system continues |
| FR-06.7 | Prompt templates are stored as separate files or string constants in `prompt_templates.py` — not hardcoded in logic | Inspect code → prompts separated from logic |
| FR-06.8 | Passes the vault path to Claude so it can reference other vault files if needed | Claude receives vault path in prompt context |
| FR-06.9 | Logs every Claude invocation: prompt size, response size, duration, success/failure | Check logs → invocation metrics present |
| FR-06.10 | In DRY_RUN mode, Claude is still invoked (reasoning is safe) but any action suggestions are marked as "would execute" | DRY_RUN → Claude runs, outputs marked hypothetical |
| FR-06.11 | Provides prompt templates for at minimum these task types: `email`, `file`, `system_alert` | Each type has a corresponding prompt template |

**Prompt Template Contract:**

Each prompt template must instruct Claude to output a response with these sections:

```
## Analysis
[What is this task? What's the context?]

## Priority Assessment
[Is the auto-assigned priority correct? Should it change?]

## Recommended Actions
1. [Action with clear description]
   - Requires approval: yes/no
   - Risk level: low/medium/high
2. [Next action...]

## Approval Requests
[For each action requiring approval, specify: action type, parameters, justification, risk level]
```

---

### 6.7 FR-07: Human-in-the-Loop Approval Workflow

**ID:** FR-07
**Priority:** Critical
**Description:** A file-based approval system where the AI creates structured approval request files and the human approves or rejects by moving files between folders. This is the primary safety mechanism.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-07.1 | Approval request files are created in `/Pending_Approval` with the naming convention: `APPROVAL_REQUEST_<type>_<identifier>_<YYYY-MM-DD>.md` | Claude creates approval → file in `/Pending_Approval` with correct name |
| FR-07.2 | Approval file includes YAML frontmatter with: `type: approval_request`, `action_type` (what will be done), `created`, `status: pending`, `priority`, `expires` (24h from creation), `risk_level` | Check file → all frontmatter fields present |
| FR-07.3 | Approval file body includes: clear description of the proposed action, all parameters, Claude's reasoning for the recommendation, risk assessment, and explicit instructions ("Move to /Approved to proceed, /Rejected to cancel") | Check file → body is clear and actionable |
| FR-07.4 | The human approves by moving the file from `/Pending_Approval` to `/Approved` (using Obsidian, file manager, or terminal) | Move file → orchestrator detects and processes |
| FR-07.5 | The human rejects by moving the file from `/Pending_Approval` to `/Rejected` | Move file → orchestrator detects, logs rejection |
| FR-07.6 | Approved files are processed by the orchestrator within 10 seconds of detection | Move to `/Approved` → processing within 10s |
| FR-07.7 | Rejected files are archived with `status: rejected` in frontmatter and the rejection is logged | Move to `/Rejected` → status updated, logged |
| FR-07.8 | Files in `/Pending_Approval` for longer than 24 hours are automatically moved to `/Rejected` with `reason: expired` | Wait 24h → file auto-moved to `/Rejected` |
| FR-07.9 | The Dashboard shows a count and summary of pending approvals | Approval pending → Dashboard reflects it |
| FR-07.10 | In Bronze tier, ALL actions proposed by Claude require approval — there are no auto-approval rules | Any Claude-proposed action → approval file created |
| FR-07.11 | Approval requests that reference specific plan files include a link/reference to the plan | Approval file → contains reference to Plan file |

**Example Approval Request File:**

```markdown
---
type: approval_request
action_type: email_reply
created: 2026-01-07T10:30:00Z
status: pending
priority: high
expires: 2026-01-08T10:30:00Z
risk_level: low
related_plan: Plans/PLAN_email_client_a_2026-01-07.md
related_task: Needs_Action/EMAIL_abc123_2026-01-07.md
---

# Approval Request: Reply to Client A

## Proposed Action
Send an email reply to client_a@example.com

## Details
- **To:** client_a@example.com
- **Subject:** Re: Invoice Request
- **Proposed Reply:**
  > Hi [Client A],
  >
  > Thank you for reaching out. I'll prepare your January
  > invoice and send it over shortly.
  >
  > Best regards,
  > [Your Name]

## Reasoning
Client A requested their January invoice. Based on
Company_Handbook.md, this is a known contact with
high priority. A prompt, professional reply is recommended.

## Risk Assessment
- **Risk Level:** Low
- **Reversible:** No (email cannot be unsent)
- **Impact if wrong:** Minor embarrassment, easily correctable with follow-up

## Instructions
- **To approve:** Move this file to the `/Approved` folder
- **To reject:** Move this file to the `/Rejected` folder
- **Expires:** 2026-01-08T10:30:00Z (auto-rejected if not acted upon)
```

---

### 6.8 FR-08: Dashboard Generation

**ID:** FR-08
**Priority:** High
**Description:** An automated process that generates and maintains `Dashboard.md` at the vault root, providing the user with an at-a-glance view of system status, pending items, recent activity, and key metrics.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-08.1 | `Dashboard.md` is regenerated every 5 minutes by the orchestrator | Check file timestamp → updates every ~5 min |
| FR-08.2 | Dashboard follows the canonical format defined in CONSTITUTION Section 5.2 | Compare format → matches specification |
| FR-08.3 | "System Status" section shows each component (Gmail Watcher, File Watcher, Orchestrator, Watchdog) with status emoji (🟢/🟡/🔴/⚪) and last active timestamp | Check section → all components listed with correct status |
| FR-08.4 | "Pending Actions" section lists all files in `/Needs_Action` with type, summary (from subject/title), priority, and time waiting | Files in `/Needs_Action` → listed in Dashboard |
| FR-08.5 | "Awaiting Your Approval" section lists all files in `/Pending_Approval` with action type, summary, risk level, and expiry time | Files in `/Pending_Approval` → listed in Dashboard |
| FR-08.6 | "Recent Activity" section shows the last 20 log entries from today's log file, formatted as a human-readable timeline | Check section → recent entries displayed |
| FR-08.7 | "Quick Stats" section shows: items in queue, completed today, approvals pending, errors in last 24 hours | Check section → accurate counts |
| FR-08.8 | Email addresses in the Dashboard are masked for privacy (e.g., `c***@example.com`) | Check Dashboard → no unmasked emails |
| FR-08.9 | Dashboard includes a "Last updated" timestamp at the top | Check top → timestamp present and recent |
| FR-08.10 | The orchestrator is the single writer of `Dashboard.md` — no other component writes to it | Architecture review → only orchestrator writes Dashboard |
| FR-08.11 | Dashboard generation completes in under 5 seconds even with 1000+ files across all folders | Performance test → generation under 5s |

---

### 6.9 FR-09: System Health Monitoring

**ID:** FR-09
**Priority:** High
**Description:** A watchdog process that monitors the health of all system components (watchers, orchestrator), restarts crashed processes, and maintains a `SYSTEM_HEALTH.md` status file.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-09.1 | A dedicated `watchdog.py` process runs independently and monitors all other system processes | Start watchdog → it tracks other processes |
| FR-09.2 | Checks each monitored process every 60 seconds | Observe check cycle → 60s interval |
| FR-09.3 | Detects when a monitored process has crashed (process no longer running) | Kill a watcher → watchdog detects within 60s |
| FR-09.4 | Automatically restarts crashed processes up to 3 times within a 10-minute window | Kill watcher → auto-restarted. Kill 4 times in 10 min → stops restarting |
| FR-09.5 | After max restart attempts exhausted, creates a `SYSTEM_ALERT_<component>_<date>.md` file in `/Needs_Action` with `priority: critical` | Component fails 4 times → alert file created |
| FR-09.6 | Maintains `SYSTEM_HEALTH.md` at vault root with current status of each component | Check SYSTEM_HEALTH.md → reflects actual status |
| FR-09.7 | SYSTEM_HEALTH.md includes: component name, status (🟢/🟡/🔴/⚪), PID, last seen timestamp, restart count | Check file → all fields present |
| FR-09.8 | Logs all health check results and restart actions | Check logs → health check entries present |
| FR-09.9 | On startup, writes initial health status for all expected components | Start watchdog → SYSTEM_HEALTH.md created/updated |
| FR-09.10 | Handles its own errors gracefully — the watchdog must not crash from errors in monitored processes | Monitored process throws error → watchdog continues |

**SYSTEM_HEALTH.md Format:**

```markdown
# System Health

> Last checked: 2026-01-07T10:30:00Z

| Component        | Status     | PID   | Last Seen            | Restarts (10m) |
|------------------|------------|-------|----------------------|----------------|
| Gmail Watcher    | 🟢 Running | 12345 | 2026-01-07T10:30:00Z | 0              |
| File Watcher     | 🟢 Running | 12346 | 2026-01-07T10:29:55Z | 0              |
| Orchestrator     | 🟢 Running | 12347 | 2026-01-07T10:30:00Z | 0              |
| Watchdog         | 🟢 Running | 12340 | 2026-01-07T10:30:00Z | -              |

## Recent Events
- [10:30:00] All components healthy
- [09:15:00] Gmail Watcher restarted (1/3) — reason: connection timeout
- [08:00:00] System startup — all components launched
```

---

### 6.10 FR-10: Audit Logging

**ID:** FR-10
**Priority:** Critical
**Description:** A comprehensive logging system that records every action, decision, and state transition in structured JSONL format, providing complete auditability of system behavior.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-10.1 | All log entries are written in JSONL format (one JSON object per line) to `/Logs/YYYY/MM/DD.jsonl` | Check log file → valid JSONL format |
| FR-10.2 | Log directory structure is created automatically when needed (year/month subdirectories) | New month → directory auto-created |
| FR-10.3 | Every log entry includes: `timestamp` (ISO-8601 UTC), `component`, `action`, `input`, `output`, `result`, `error`, `duration_ms` | Check entries → all fields present |
| FR-10.4 | Log files are append-only — existing entries are never modified or deleted by any system component | Attempt modification → not possible through logging API |
| FR-10.5 | Sensitive data is masked in log entries: email addresses (`c***@example.com`), account numbers (last 4 digits only), API keys (never logged) | Check logs → sensitive data masked |
| FR-10.6 | Concurrent writes to the same log file are handled safely (file locking or queue-based writing) | Multiple components log simultaneously → no corruption |
| FR-10.7 | Console output uses human-readable format: `%(asctime)s \| %(levelname)-8s \| %(name)-20s \| %(message)s` | Check console → matches format |
| FR-10.8 | Log level is configurable via `LOG_LEVEL` environment variable (default: `INFO`) | Set `LOG_LEVEL=DEBUG` → debug entries appear |
| FR-10.9 | Each component uses `logging.getLogger(__name__)` for its logger | Code review → consistent logger creation |
| FR-10.10 | Log retention: files older than 90 days are candidates for archival (not enforced in Bronze, noted for Silver) | Design review → retention policy documented |
| FR-10.11 | A centralized `logging_config.py` configures both console and file handlers for all components | Code review → single configuration point |

---

### 6.11 FR-11: Agent Skills

**ID:** FR-11
**Priority:** High
**Description:** All AI functionality must be encapsulated as "Agent Skills" — modular, self-contained capability definitions that Claude Code can discover and use. Each skill defines what it does, when to use it, and how to invoke it.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-11.1 | A `SKILLS.md` file in the `claude/` directory catalogs all available agent skills | File exists → lists all skills |
| FR-11.2 | Each skill definition includes: name, description, trigger conditions (when to use), input requirements, output format, and constraints | Check each skill → all sections present |
| FR-11.3 | Bronze tier skills include at minimum: `email_triage`, `file_analysis`, `plan_generation`, `approval_creation` | SKILLS.md → these four skills defined |
| FR-11.4 | Skills are referenced in prompt templates — Claude is instructed which skill to apply for each task type | Prompt templates → reference relevant skills |
| FR-11.5 | Skills are designed to be composable — complex tasks can chain multiple skills | Skill definitions → note which skills can be chained |
| FR-11.6 | New skills can be added by creating a new entry in SKILLS.md without modifying existing code | Add skill → system uses it without code changes |

**Example Skill Definition:**

```markdown
## Skill: Email Triage

**Name:** email_triage
**Description:** Analyze an incoming email and determine priority,
  categorization, and recommended response action.

**When to Use:** When a file with `type: email` appears in /Needs_Action

**Inputs:**
- Email file content (frontmatter + body)
- Company_Handbook.md (communication rules, contact preferences)

**Output Format:**
- Priority assessment (confirm or adjust)
- Category (inquiry, request, complaint, notification, spam)
- Recommended action (reply, forward, archive, escalate)
- Draft reply if applicable (for approval)

**Constraints:**
- Never auto-send replies
- Always create approval request for any proposed response
- Flag unknown senders as requiring extra review
```

---

### 6.12 FR-12: Configuration via Company Handbook

**ID:** FR-12
**Priority:** High
**Description:** The `Company_Handbook.md` file in `/Config` serves as the primary mechanism for the human to control AI behavior. The system reads this file at the start of every reasoning session and respects its rules.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-12.1 | Claude Code reads `Company_Handbook.md` as part of every reasoning invocation | Check prompt construction → handbook content included |
| FR-12.2 | The handbook is never modified by any system component — only the human edits it | Code review → no component writes to this file |
| FR-12.3 | If the handbook is missing or unreadable, the system falls back to maximum-safety defaults (approve everything, alert on everything, treat all contacts as unknown) | Delete handbook → system continues with safe defaults |
| FR-12.4 | The setup script creates a template handbook with all required sections (Identity, Communication Style, Approval Thresholds, Contact Rules, Business Rules, Escalation Rules, Forbidden Actions) | Run setup → handbook has all sections |
| FR-12.5 | The orchestrator detects when the handbook has been modified (file timestamp check) and reloads it for the next reasoning cycle | Edit handbook → new rules take effect on next cycle |
| FR-12.6 | Changes to the handbook are logged (detected by timestamp change) | Edit handbook → log entry recorded |

---

## Silver Tier Functional Requirements

> **Status:** ✅ Implemented
> **Goal:** Enable real-world actions (LinkedIn, Email) and scheduling.

### 6.13 FR-13: MCP Client Core

**ID:** FR-13
**Priority:** Critical (Silver)
**Description:** A generic client to communicate with local MCP (Model Context Protocol) servers via stdio, enabling the AI to execute real external actions.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-13.1 | `MCPClient` class provides `start_server(command)` to launch MCP server subprocess | Start server → subprocess running |
| FR-13.2 | `call_tool(server_name, tool_name, args)` executes tool on specified server | Call tool → returns result or error |
| FR-13.3 | Handles timeouts gracefully (configurable, default 30s) | Long-running tool → timeout error returned |
| FR-13.4 | Handles server crashes with automatic restart (max 3 attempts) | Kill server → auto-restart observed |
| FR-13.5 | All MCP calls are logged with input, output, duration | Check logs → MCP entries present |
| FR-13.6 | Respects DRY_RUN mode — logs intent but does not execute | DRY_RUN=true → tools not called |

---

### 6.14 FR-14: Email MCP Server

**ID:** FR-14
**Priority:** High (Silver)
**Description:** An MCP-compatible server that wraps SMTP/Gmail API for sending emails, enabling the AI to execute approved email actions.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-14.1 | Tool `send_email(to, subject, body)` sends email via Gmail API | Call tool → email sent (live mode) |
| FR-14.2 | Uses `GMAIL_ENABLED` env var to control availability | GMAIL_ENABLED=false → tool returns unavailable |
| FR-14.3 | Integrates with `ActionExecutor` for approved email actions | Approve email → ActionExecutor calls MCP |
| FR-14.4 | Masks email addresses in logs | Check logs → addresses masked |
| FR-14.5 | Handles rate limits with exponential backoff | Hit rate limit → retry observed |
| FR-14.6 | Validates recipient email format before sending | Invalid email → error returned |

---

### 6.15 FR-15: LinkedIn Integration

**ID:** FR-15
**Priority:** High (Silver)
**Description:** Integration with LinkedIn for monitoring interactions and posting updates.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-15.1 | `LinkedInWatcher` polls for new messages/comments → creates `/Inbox` tasks | New LinkedIn message → task file created |
| FR-15.2 | `LinkedInServer` MCP tool `post_update(content)` posts to LinkedIn | Call tool → post created (live mode) |
| FR-15.3 | Respects LinkedIn API rate limits | Rate limit → backoff observed |
| FR-15.4 | Handles authentication errors gracefully with system alerts | Auth error → alert file created |
| FR-15.5 | All LinkedIn actions require human approval | Any post → approval file created |

---

### 6.16 FR-16: Internal Scheduler

**ID:** FR-16
**Priority:** High (Silver)
**Description:** Cron-like scheduling capability to trigger tasks automatically at specified times.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-16.1 | `schedule_task(cron_expression, task_payload)` registers a recurring task | Schedule task → stored in schedules.json |
| FR-16.2 | Schedules persist in `Config/schedules.json` in vault | Restart system → schedules preserved |
| FR-16.3 | Orchestrator checks scheduler every cycle and triggers due tasks | Due time → task generated |
| FR-16.4 | Default schedule: "Every Monday 9am: Draft LinkedIn post about business growth" | Check schedules.json → default exists |
| FR-16.5 | Supports standard cron expression syntax | Various cron expressions → correct trigger times |
| FR-16.6 | Scheduled tasks follow normal pipeline (Inbox → ... → Approval) | Scheduled task → approval required |

---

### 6.17 FR-17: Enhanced Action Executor

**ID:** FR-17
**Priority:** Critical (Silver)
**Description:** Upgrade from Bronze dry-run to real action execution via MCP servers.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-17.1 | If `DRY_RUN=true`: Log only, no external calls | DRY_RUN=true → no MCP calls |
| FR-17.2 | If `DRY_RUN=false`: Call appropriate MCP tool (Email, LinkedIn) | DRY_RUN=false → MCP called |
| FR-17.3 | Routes actions to correct MCP server by action type | email_reply → Email MCP |
| FR-17.4 | Handles MCP failures gracefully with error status | MCP error → file stays In_Progress with error |
| FR-17.5 | Logs all execution attempts with result | Check logs → execution entries |
| FR-17.6 | Preserves backward compatibility with Bronze behavior | No MCP configured → Bronze behavior |

---

## Gold Tier Functional Requirements

> **Status:** 🔜 Planned
> **Goal:** Autonomous Research, Browser Automation, and "Intern-Level" Reasoning.

### 6.18 FR-18: Browser Safety & Utils

**ID:** FR-18
**Priority:** Critical (Gold)
**Description:** Security utilities for safe web browsing with SSRF protection and content sanitization.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-18.1 | `is_safe_url(url)` blocks local IPs (SSRF protection) | Attempt localhost URL → blocked |
| FR-18.2 | `clean_html(html)` strips scripts/styles, returns markdown-ready text | HTML with scripts → clean text |
| FR-18.3 | Blocks access to private network ranges (10.x, 172.16-31.x, 192.168.x) | Private IP → blocked |
| FR-18.4 | Validates URL scheme (http/https only) | file:// URL → blocked |
| FR-18.5 | Logs all blocked URL attempts with reason | Blocked URL → log entry |

---

### 6.19 FR-19: Browser MCP Server

**ID:** FR-19
**Priority:** High (Gold)
**Description:** MCP-compatible server providing web browsing capabilities for research.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-19.1 | Tool `navigate(url)` fetches page, returns title + simplified text | Call tool → page content returned |
| FR-19.2 | Tool `search(query)` returns top 5 search result snippets | Call tool → search results returned |
| FR-19.3 | Uses `requests` + `BeautifulSoup` (lightweight, no headless browser) | Code review → correct libraries |
| FR-19.4 | Respects `is_safe_url` for all navigation | Unsafe URL → error returned |
| FR-19.5 | Handles HTTP errors gracefully | 404 → error message, not crash |
| FR-19.6 | Configurable user-agent header | Custom user-agent → applied |

---

### 6.20 FR-20: Research Plan Model

**ID:** FR-20
**Priority:** High (Gold)
**Description:** Data model for tracking multi-step research tasks.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-20.1 | `ResearchPlan` dataclass with: topic, status, queries_run, pages_visited, findings | Create plan → all fields present |
| FR-20.2 | Stored as YAML in `/Plans/RESEARCH_*.md` | Research task → plan file created |
| FR-20.3 | Status enum: pending, in_progress, completed, failed | Status transitions → valid |
| FR-20.4 | Tracks max steps limit (configurable, default 10) | Max steps → status = completed |
| FR-20.5 | Supports incremental updates as research progresses | Add finding → plan updated |

---

### 6.21 FR-21: Research Agent Skill

**ID:** FR-21
**Priority:** Critical (Gold)
**Description:** A specialized reasoning loop for autonomous research: search → read → refine → answer.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-21.1 | Separate reasoning loop from main Orchestrator | Architecture review → separate module |
| FR-21.2 | Loop: Parse ResearchPlan → Decide action (search/navigate/finalize) → Execute → Update plan | Observe loop → correct sequence |
| FR-21.3 | Integrates with Browser MCP for web access | Search → Browser MCP called |
| FR-21.4 | Stops when answer found or max steps reached | Answer found → finalize |
| FR-21.5 | Creates structured findings document in `/Briefings/` | Research complete → briefing created |
| FR-21.6 | All research steps logged for audit | Check logs → research entries |

---

### 6.22 FR-22: Research Request Handler

**ID:** FR-22
**Priority:** High (Gold)
**Description:** Orchestrator handler for detecting and processing research requests.

**Requirements:**

| # | Requirement | Verification |
|---|-------------|-------------|
| FR-22.1 | Detects `REQUEST_research_*.md` files in `/Inbox` | Drop request file → detected |
| FR-22.2 | Creates `RESEARCH_PLAN_*.md` in `/Plans` | Request → plan created |
| FR-22.3 | Triggers Research Agent Skill | Plan → skill invoked |
| FR-22.4 | Produces `REPORT_*.md` with findings | Research complete → report created |
| FR-22.5 | Notifies user via Dashboard of research completion | Research done → Dashboard updated |

---

## 7. Non-Functional Requirements

### 7.1 Reliability

| # | Requirement | Target |
|---|-------------|--------|
| NFR-01 | System uptime when user's machine is running | > 99% (excluding deliberate shutdown) |
| NFR-02 | Zero data loss during unexpected shutdown | 100% — all state in filesystem |
| NFR-03 | Recovery from crash without human intervention | Within 60 seconds (watchdog restart) |
| NFR-04 | Mean time to detect new email | < 150 seconds (poll interval + processing) |
| NFR-05 | Mean time to detect dropped file | < 5 seconds (event-driven) |

### 7.2 Performance

| # | Requirement | Target |
|---|-------------|--------|
| NFR-06 | Vault folder scan time | < 500ms for up to 1,000 files |
| NFR-07 | Dashboard generation time | < 5 seconds |
| NFR-08 | Single file read/write | < 100ms |
| NFR-09 | Claude reasoning per task | < 300 seconds (5-minute timeout) |
| NFR-10 | System idle CPU usage | < 5% |
| NFR-11 | System memory usage (total) | < 1GB |

### 7.3 Security

| # | Requirement | Target |
|---|-------------|--------|
| NFR-12 | Secrets in version control | Zero — enforced by .gitignore |
| NFR-13 | Sensitive data in logs | Always masked |
| NFR-14 | External actions without approval | Zero (Bronze tier) |
| NFR-15 | DRY_RUN default | `true` — real actions require opt-in |

### 7.4 Usability

| # | Requirement | Target |
|---|-------------|--------|
| NFR-16 | Setup time for new user | < 3 hours (including account setup) |
| NFR-17 | Daily oversight time required | < 5 minutes |
| NFR-18 | Files readable without Obsidian | 100% — plain Markdown |
| NFR-19 | System understandable from Dashboard alone | User can assess status in < 30 seconds |

### 7.5 Maintainability

| # | Requirement | Target |
|---|-------------|--------|
| NFR-20 | Test coverage | ≥ 70% line coverage on src/ |
| NFR-21 | Type safety | Zero pyright errors |
| NFR-22 | Linting | Zero ruff warnings |
| NFR-23 | Adding a new Watcher | < 2 hours (subclass + tests) |
| NFR-24 | Adding a new action type | < 1 hour (template + approval handler) |

### 7.6 Portability

| # | Requirement | Target |
|---|-------------|--------|
| NFR-25 | Operating system support | macOS, Linux, Windows |
| NFR-26 | Python version | 3.13+ |
| NFR-27 | No OS-specific dependencies | stdlib + cross-platform libraries only |

---

## 8. User Stories

### 8.1 Epic 1: System Setup and Initialization

**US-01: First-Time Setup**

> As a new user, I want to run a single setup command that creates my entire vault structure with all folders and template files, so that I can start using the system immediately without manual file creation.

**Acceptance Criteria:**

- [ ] Running `uv run python scripts/setup_vault.py` creates the complete vault structure
- [ ] All 11 state folders are created
- [ ] Template `Dashboard.md`, `SYSTEM_HEALTH.md`, `Company_Handbook.md`, and `Business_Goals.md` are created with proper formatting
- [ ] Running the script a second time does not duplicate or overwrite existing content
- [ ] Missing `VAULT_PATH` environment variable produces a clear, actionable error message

---

**US-02: Configuration Verification**

> As a user, I want to run a health check command that verifies all my prerequisites are installed and configured correctly, so that I know the system is ready before I start it.

**Acceptance Criteria:**

- [ ] Running `uv run python scripts/health_check.py` checks: Python version, Claude Code availability, vault structure, required env vars, disk space
- [ ] Each check reports PASS ✅ or FAIL ❌ with a clear description
- [ ] Failed checks include remediation instructions
- [ ] Overall summary: "X/Y checks passed. System is [ready / not ready]."

---

**US-03: Personalize My AI Employee**

> As a user, I want to edit `Company_Handbook.md` with my personal rules and preferences (communication style, contact priorities, forbidden actions), so that the AI behaves according to my expectations.

**Acceptance Criteria:**

- [ ] Template handbook has clear sections with example content and instructional comments
- [ ] The user can edit the file in Obsidian or any text editor
- [ ] Claude reads the handbook at the start of every reasoning session
- [ ] Changed rules take effect on the next processing cycle without system restart

---

### 8.2 Epic 2: Email Monitoring and Triage

**US-04: Automatic Email Detection**

> As a user, I want the system to automatically check my Gmail for new unread emails every 2 minutes and create a task file for each one, so that I never miss an important email even when I'm away from my desk.

**Acceptance Criteria:**

- [ ] Gmail Watcher polls at configurable intervals (default 120s)
- [ ] Each new unread email becomes a `.md` file in `/Inbox`
- [ ] File contains: sender, subject, content snippet, and suggested actions
- [ ] Previously processed emails are not re-created
- [ ] Watcher continues running in the background without user interaction

---

**US-05: Email Priority Assessment**

> As a user, I want each email to be assigned a priority level based on Gmail labels and my handbook rules, so that critical emails surface to the top of my attention queue.

**Acceptance Criteria:**

- [ ] Emails marked as Important in Gmail are assigned `priority: high` or `priority: critical`
- [ ] All other unread emails are assigned `priority: medium`
- [ ] Claude may adjust priority during reasoning based on content analysis
- [ ] Dashboard shows pending items sorted by priority

---

**US-06: Email Deduplication**

> As a user, I want the system to never create duplicate task files for the same email, even if the watcher restarts or runs multiple times, so that my vault stays clean and accurate.

**Acceptance Criteria:**

- [ ] Each email is tracked by its unique Gmail message ID
- [ ] Processed IDs persist across watcher restarts
- [ ] Stopping and restarting the watcher does not re-process old emails
- [ ] A log entry indicates when a previously seen email is skipped

---

### 8.3 Epic 3: Local File Monitoring

**US-07: File Drop Detection**

> As a user, I want to be able to drop a file into a designated folder on my desktop and have the system automatically create a task for it, so that I can quickly queue items for AI processing without opening the vault.

**Acceptance Criteria:**

- [ ] A "drop folder" at `~/AI_Employee_Drop/` (configurable) is monitored
- [ ] Dropping a file creates a task file in `/Inbox` within 2 seconds
- [ ] The task file includes file metadata: name, size, type, original path
- [ ] The original file is preserved (not deleted from the drop folder)
- [ ] Hidden files and temp files are ignored

---

**US-08: Bulk File Drop**

> As a user, I want to be able to drop multiple files at once into the drop folder and have each one create a separate task, so that I can batch my input.

**Acceptance Criteria:**

- [ ] Dropping 10 files simultaneously creates 10 separate task files
- [ ] No files are missed or merged
- [ ] Each task file references its specific source file
- [ ] Order of processing doesn't matter — all are captured

---

### 8.4 Epic 4: AI Reasoning and Planning

**US-09: Automatic Task Analysis**

> As a user, I want the system to automatically analyze each incoming task (email or file) using Claude Code and produce a clear plan of recommended actions, so that I can quickly decide what to do.

**Acceptance Criteria:**

- [ ] Files in `/Needs_Action` trigger Claude Code reasoning automatically
- [ ] Claude produces a Plan file in `/Plans` with: analysis, recommended actions, and approval requirements
- [ ] The plan is written in clear, human-readable Markdown
- [ ] Claude references `Company_Handbook.md` rules in its reasoning
- [ ] The entire reasoning process is logged (duration, input/output size)

---

**US-10: Contextual Reasoning**

> As a user, I want Claude to consider my business context (from `Business_Goals.md`) and personal rules (from `Company_Handbook.md`) when analyzing tasks, so that its recommendations align with my priorities and preferences.

**Acceptance Criteria:**

- [ ] Claude receives both `Company_Handbook.md` and `Business_Goals.md` as context
- [ ] Claude's recommendations reference rules from these documents
- [ ] If a task relates to a known contact listed in the handbook, Claude applies contact-specific rules
- [ ] If a task involves financial amounts, Claude references business budget rules

---

**US-11: Graceful Handling of Claude Unavailability**

> As a user, I want the system to continue functioning even when Claude Code is temporarily unavailable (API down, rate limited), so that data collection continues and tasks queue for later processing.

**Acceptance Criteria:**

- [ ] If Claude Code fails, the task file stays in `/Needs_Action` (not lost)
- [ ] Error is logged with details (timeout, API error, etc.)
- [ ] Watchers continue operating (email collection, file monitoring)
- [ ] Dashboard shows degraded status for the reasoning component
- [ ] On next orchestrator cycle, the system retries the task

---

### 8.5 Epic 5: Human Approval Workflow

**US-12: Review and Approve Actions**

> As a user, I want to see clear, detailed approval requests for every action the AI wants to take, and approve them by simply moving a file to the `/Approved` folder, so that I maintain control with minimal effort.

**Acceptance Criteria:**

- [ ] Each approval request file clearly states: what action, all parameters, why it's recommended, and the risk level
- [ ] The file includes explicit instructions: "Move to /Approved to proceed, /Rejected to cancel"
- [ ] Moving the file to `/Approved` triggers processing within 10 seconds
- [ ] After approval, the file moves through `/In_Progress` → `/Done` with logs

---

**US-13: Reject Proposed Actions**

> As a user, I want to reject AI-proposed actions by moving the approval file to `/Rejected`, so that unwanted actions are cleanly cancelled and logged.

**Acceptance Criteria:**

- [ ] Moving file to `/Rejected` is detected by the orchestrator
- [ ] The rejection is logged with timestamp
- [ ] `status: rejected` is set in the file's frontmatter
- [ ] Rejected files are preserved (never deleted) for audit purposes
- [ ] Dashboard no longer shows the item as pending

---

**US-14: Automatic Expiry of Stale Approvals**

> As a user, I want approval requests to automatically expire after 24 hours if I don't act on them, so that stale requests don't accumulate indefinitely.

**Acceptance Criteria:**

- [ ] Approval requests older than 24 hours are auto-moved to `/Rejected`
- [ ] `reason: expired` is added to the frontmatter
- [ ] Expiry is logged
- [ ] The 24-hour window is configurable (via `Company_Handbook.md` or config)

---

### 8.6 Epic 6: Dashboard and Visibility

**US-15: At-a-Glance System Status**

> As a user, I want to open my Obsidian vault and immediately see the current status of all system components, pending items, and recent activity, so that I can assess the situation in under 30 seconds.

**Acceptance Criteria:**

- [ ] `Dashboard.md` opens in Obsidian with clear sections and tables
- [ ] System component status is shown with emoji indicators (🟢/🟡/🔴/⚪)
- [ ] Pending items are listed with type, summary, and priority
- [ ] Pending approvals are highlighted separately
- [ ] Recent activity shows the last 20 actions as a timeline
- [ ] Quick stats show key metrics at a glance

---

**US-16: Real-Time Dashboard Updates**

> As a user, I want the Dashboard to update automatically every 5 minutes while the system is running, so that the information I see is always current.

**Acceptance Criteria:**

- [ ] Dashboard refreshes every 5 minutes (configurable)
- [ ] "Last updated" timestamp is always accurate
- [ ] Counts match actual file counts in vault folders
- [ ] Recent activity reflects log entries from today
- [ ] Dashboard generation doesn't block other system operations

---

**US-17: Component Health Visibility**

> As a user, I want a dedicated health status file that shows me whether each component is running, when it was last active, and if any restarts have occurred, so that I can trust the system is operating correctly.

**Acceptance Criteria:**

- [ ] `SYSTEM_HEALTH.md` exists at vault root
- [ ] Shows each component: status, PID, last seen, restart count
- [ ] Updated every 60 seconds by the watchdog
- [ ] Recent health events listed (restarts, alerts)

---

### 8.7 Epic 7: System Reliability

**US-18: Survive Unexpected Shutdowns**

> As a user, I want the system to preserve all data and state if my computer crashes or the system is unexpectedly terminated, so that nothing is lost and the system can resume cleanly.

**Acceptance Criteria:**

- [ ] All state is in the filesystem — no in-memory-only state
- [ ] Killing any process does not leave orphaned or corrupted files
- [ ] On restart, files in `/In_Progress` are detected and re-processed
- [ ] No partially written files (writes use temporary file + atomic rename)
- [ ] Log entries up to the crash point are preserved

---

**US-19: Automatic Process Recovery**

> As a user, I want crashed components to be automatically restarted by the watchdog process, so that the system self-heals without requiring my intervention.

**Acceptance Criteria:**

- [ ] Watchdog detects crashed process within 60 seconds
- [ ] Crashed process is restarted automatically
- [ ] Up to 3 restarts per 10-minute window before alerting the user
- [ ] Each restart is logged
- [ ] If max restarts exceeded, a critical alert file is created in `/Needs_Action`

---

**US-20: Robust Error Handling**

> As a user, I want the system to handle errors gracefully — retrying transient errors, alerting me about persistent problems, and never silently losing data, so that I can trust it to run unattended.

**Acceptance Criteria:**

- [ ] Transient errors (network, rate limit) are retried with exponential backoff (max 3 attempts)
- [ ] Authentication errors pause the affected component and create a system alert
- [ ] All errors are logged with full context
- [ ] No error causes data loss
- [ ] Dashboard reflects error states accurately

---

### 8.8 Epic 8: Security and Privacy

**US-21: Secure Credential Management**

> As a user, I want my API keys and credentials to be stored securely and never appear in my vault, logs, or version control, so that my accounts are protected.

**Acceptance Criteria:**

- [ ] All credentials loaded from environment variables
- [ ] `.env` is in `.gitignore` before any secrets are added
- [ ] `.env.example` documents required variables without values
- [ ] No credential values appear in any log file
- [ ] No credential values exist in any vault file
- [ ] Health check verifies required env vars are set

---

**US-22: Safe Development Mode**

> As a user, I want a DRY_RUN mode that lets me test the entire system without any real external effects (no emails sent, no payments made), so that I can develop and debug safely.

**Acceptance Criteria:**

- [ ] `DRY_RUN=true` is the default
- [ ] In DRY_RUN mode: watchers still collect, Claude still reasons, but no external actions execute
- [ ] Log entries in DRY_RUN mode are prefixed with `[DRY RUN]`
- [ ] Switching to `DRY_RUN=false` requires explicit environment variable change
- [ ] Every action function checks DRY_RUN before executing

---

**US-23: Complete Audit Trail**

> As a user, I want every action the system takes to be logged in a structured, searchable format that I can review at any time, so that I can verify the system's behavior and investigate any issues.

**Acceptance Criteria:**

- [ ] Every file creation, move, modification is logged
- [ ] Every Claude invocation is logged with prompt/response size and duration
- [ ] Every approval, rejection, and expiry is logged
- [ ] Every error and recovery action is logged
- [ ] Logs are structured JSONL, parseable by standard tools
- [ ] Logs are retained for at least 90 days

---

### 8.9 Epic 9: MCP Integration (Silver Tier) ✅

**US-24: Send Real Emails**

> As a user, I want approved email replies to be actually sent via Gmail, so that I don't have to manually copy-paste drafts.

**Acceptance Criteria:**

- [ ] MCP Email Server running and accessible
- [ ] Approved email_reply actions trigger real sends (in live mode)
- [ ] DRY_RUN mode prevents sends with clear log indication
- [ ] Failed sends create error status with retry option

---

**US-25: LinkedIn Presence**

> As a user, I want the AI to monitor my LinkedIn for important messages and post updates on my behalf (with approval), so that I maintain an active professional presence.

**Acceptance Criteria:**

- [ ] LinkedIn Watcher detects new messages/comments
- [ ] AI drafts appropriate responses for approval
- [ ] Approved posts are published via MCP LinkedIn Server
- [ ] All LinkedIn actions logged with timestamps

---

**US-26: Scheduled Tasks**

> As a user, I want to define recurring tasks (e.g., weekly LinkedIn post) that the system generates automatically, so that I maintain consistency without manual effort.

**Acceptance Criteria:**

- [ ] Schedule defined in `Config/schedules.json`
- [ ] Tasks generated at scheduled times
- [ ] Scheduled tasks follow normal approval pipeline
- [ ] Schedule persists across system restarts

---

### 8.10 Epic 10: Autonomous Research (Gold Tier) 🔜

**US-27: Research Request**

> As a user, I want to drop a research request file and have the AI autonomously search the web, read relevant pages, and produce a summary report, so that I can get answers without manual searching.

**Acceptance Criteria:**

- [ ] `REQUEST_research_*.md` in `/Inbox` triggers research mode
- [ ] AI uses Browser MCP to search and navigate
- [ ] Research plan tracks progress and findings
- [ ] Final report produced in `/Briefings/`
- [ ] User notified via Dashboard

---

**US-28: Safe Browsing**

> As a user, I want the AI's web browsing to be constrained to safe URLs only, so that it cannot accidentally access internal services or malicious sites.

**Acceptance Criteria:**

- [ ] SSRF protection blocks private IP ranges
- [ ] Only HTTP/HTTPS URLs allowed
- [ ] Blocked attempts logged with reason
- [ ] HTML sanitized before processing

---

**US-29: Research Transparency**

> As a user, I want to see exactly what sources the AI consulted and what it found at each step, so that I can verify the research quality.

**Acceptance Criteria:**

- [ ] Research plan shows queries run and pages visited
- [ ] Each step logged with timestamp
- [ ] Final report includes source citations
- [ ] Can replay research by reading plan file

---

### 8.11 Epic 11: Intern-Level Reasoning (Gold Tier) 🔜

**US-30: Multi-Step Autonomy**

> As a user, I want the AI to work on multi-step tasks autonomously, making reasonable decisions about next steps without constant oversight, so that complex tasks get completed efficiently.

**Acceptance Criteria:**

- [ ] Research Agent loops until answer found or max steps
- [ ] Each step builds on previous findings
- [ ] Stuck situations result in clarification request, not infinite loop
- [ ] Progress visible in Dashboard

---

**US-31: Research Quality**

> As a user, I want research outputs to be well-organized, properly cited, and actionable, so that they're immediately useful.

**Acceptance Criteria:**

- [ ] Reports have clear structure (summary, findings, sources)
- [ ] Key findings highlighted
- [ ] Actionable recommendations included
- [ ] Source URLs provided for verification

---

### 8.12 Epic 12: Gold Tier Integration 🔜

**US-32: Research Approval Flow**

> As a user, I want research tasks to follow the same approval workflow as other actions, so that I maintain control over what the AI spends time on.

**Acceptance Criteria:**

- [ ] Research requests appear in Dashboard
- [ ] Research plans require approval before execution
- [ ] Can reject or modify research scope
- [ ] Completion notification via Dashboard

---

## 9. Data Models

### 9.1 Task Model

Represents any item flowing through the vault state machine.

**YAML Frontmatter Schema:**

```yaml
# Required Fields
type: string           # enum: email, file, system_alert, task
created: string        # ISO-8601 UTC datetime
status: string         # enum: pending, needs_action, planned, pending_approval,
                       #       approved, rejected, in_progress, done, error
priority: string       # enum: low, medium, high, critical
source: string         # Component that created this: gmail_watcher, filesystem_watcher,
                       #   orchestrator, claude, human

# Optional Fields (type-dependent)
from: string           # Email sender (type: email)
subject: string        # Email subject (type: email)
message_id: string     # Gmail message ID (type: email)
original_name: string  # Original filename (type: file)
original_path: string  # Original file path (type: file)
file_size_bytes: int   # File size (type: file)
file_extension: string # File extension (type: file)
assigned_to: string    # claude | human
completed: string      # ISO-8601 UTC datetime (when done)
error: string          # Error description (when status: error)
related_plan: string   # Path to related Plan file
related_approval: string # Path to related Approval file
```

**Status-to-Folder Mapping:**

| Status | Folder |
|--------|--------|
| `pending` | `/Inbox` |
| `needs_action` | `/Needs_Action` |
| `planned` | `/Plans` |
| `pending_approval` | `/Pending_Approval` |
| `approved` | `/Approved` |
| `rejected` | `/Rejected` |
| `in_progress` | `/In_Progress` |
| `done` | `/Done` |
| `error` | stays in current folder with error details |

---

### 9.2 Approval Request Model

Represents a proposed action awaiting human decision.

**YAML Frontmatter Schema:**

```yaml
# Required Fields
type: approval_request        # Always this value
action_type: string           # What will be done: email_reply, email_send,
                              #   file_process, payment, social_post
created: string               # ISO-8601 UTC datetime
status: string                # pending | approved | rejected | expired
priority: string              # low | medium | high | critical
expires: string               # ISO-8601 UTC datetime (default: created + 24h)
risk_level: string            # low | medium | high

# Optional Fields
related_plan: string          # Path to the Plan file that generated this
related_task: string          # Path to the original task file
amount: float                 # Financial amount (for payment actions)
recipient: string             # Who receives the action (email, payment)
reason: string                # If rejected/expired, why
approved_by: string           # human (always, in Bronze)
approved_at: string           # ISO-8601 UTC datetime (set on approval)
```

---

### 9.3 Log Entry Model

Represents a single auditable event.

**JSON Schema:**

```json
{
  "timestamp": "string (ISO-8601 UTC)",
  "component": "string (gmail_watcher | filesystem_watcher | orchestrator | claude_interface | action_executor | watchdog | system)",
  "action": "string (descriptive_action_name)",
  "input": "object | null (relevant input data)",
  "output": "object | null (relevant output data)",
  "result": "string (success | failure | skipped | retry | pending_approval)",
  "error": "string | null (error message if result is failure)",
  "duration_ms": "integer | null (milliseconds taken)",
  "dry_run": "boolean (true if in DRY_RUN mode)"
}
```

**Example Log Entries:**

```jsonl
{"timestamp":"2026-01-07T10:30:00Z","component":"gmail_watcher","action":"poll_gmail","input":{"query":"is:unread"},"output":{"emails_found":3,"files_created":3},"result":"success","error":null,"duration_ms":1245,"dry_run":false}
{"timestamp":"2026-01-07T10:30:02Z","component":"gmail_watcher","action":"create_inbox_file","input":{"message_id":"abc123"},"output":{"file":"Inbox/EMAIL_abc123_2026-01-07.md"},"result":"success","error":null,"duration_ms":45,"dry_run":false}
{"timestamp":"2026-01-07T10:30:15Z","component":"orchestrator","action":"move_file","input":{"file":"EMAIL_abc123_2026-01-07.md","from":"Inbox","to":"Needs_Action"},"output":null,"result":"success","error":null,"duration_ms":12,"dry_run":false}
{"timestamp":"2026-01-07T10:30:20Z","component":"claude_interface","action":"reason_about_task","input":{"file":"EMAIL_abc123_2026-01-07.md","prompt_chars":2500},"output":{"plan_file":"PLAN_abc123_2026-01-07.md","approval_files":1,"response_chars":1200},"result":"success","error":null,"duration_ms":15000,"dry_run":false}
```

---

### 9.4 System Health Model

Represents the current operational status of the system.

**Component Health Record:**

```yaml
component_name: string        # gmail_watcher, filesystem_watcher, orchestrator, watchdog
status: string                # running | degraded | stopped | crashed | not_started
pid: integer | null           # Process ID if running
last_seen: string             # ISO-8601 UTC datetime
restart_count_10m: integer    # Restarts in the last 10 minutes
last_error: string | null     # Most recent error message
```

---

## 10. Acceptance Criteria

### Bronze Tier — Complete System Acceptance Test

The Bronze tier is considered complete when ALL of the following can be demonstrated in sequence:

**Scenario: Full Lifecycle Demo**

```
GIVEN   the system is running (Orchestrator + Gmail Watcher + File Watcher + Watchdog)
AND     DRY_RUN=true
AND     the user has configured Company_Handbook.md with basic rules
AND     Dashboard.md shows all components as 🟢 Active

WHEN    a new unread email arrives in the user's Gmail account

THEN    the Gmail Watcher detects it within 120 seconds
AND     creates an EMAIL_*.md file in /Inbox
AND     the Orchestrator moves it to /Needs_Action within 10 seconds
AND     the Orchestrator triggers Claude Code reasoning
AND     Claude creates a PLAN_*.md file in /Plans
AND     Claude creates an APPROVAL_REQUEST_*.md file in /Pending_Approval
AND     Dashboard.md shows "1 approval pending"
AND     the user reviews the approval file in Obsidian
AND     the user moves the file to /Approved
AND     the Orchestrator detects the approval within 10 seconds
AND     the file moves through /In_Progress to /Done
AND     Dashboard.md updates to show completion
AND     all actions are recorded in /Logs/YYYY/MM/DD.jsonl
```

**Scenario: File Drop Lifecycle**

```
GIVEN   the system is running
WHEN    the user drops a file into ~/AI_Employee_Drop/
THEN    the File Watcher detects it within 2 seconds
AND     creates a FILE_*.md task in /Inbox
AND     the full lifecycle proceeds as above
```

**Scenario: Error Recovery**

```
GIVEN   the system is running
WHEN    the Gmail Watcher process is killed (simulating crash)
THEN    the Watchdog detects the crash within 60 seconds
AND     restarts the Gmail Watcher automatically
AND     SYSTEM_HEALTH.md reflects the restart
AND     logs record the crash and recovery
AND     no data is lost
```

**Scenario: Approval Expiry**

```
GIVEN   an approval request exists in /Pending_Approval
AND     24 hours have passed without user action
THEN    the Orchestrator moves it to /Rejected
AND     frontmatter includes reason: expired
AND     the expiry is logged
AND     Dashboard no longer shows it as pending
```

---

## 11. Out of Scope

### 11.1 Bronze Tier — Complete ✅

Bronze tier is fully implemented. All Bronze features are now in scope.

### 11.2 Silver Tier — Complete ✅

Silver tier is fully implemented. All Silver features are now in scope:
- ✅ MCP Client Core (Task 7.1)
- ✅ Email MCP Server Integration (Task 7.2)
- ✅ LinkedIn Integration (Task 7.3)
- ✅ Internal Scheduler (Task 8.1)
- ✅ Recurring Growth Task (Task 8.2)
- ✅ Enhanced Action Executor (Task 9.1)
- ✅ Silver Smoke Test (Task 9.2)

### 11.3 Gold Tier — Planned (Next Phase)

These features are NOT yet implemented and are planned for Gold tier:

| Feature | Description | Risk Level |
|---------|-------------|------------|
| Browser Infrastructure | Web browsing capability with SSRF protection | Medium |
| Deep Research Agent | Autonomous search-read-refine loop | Medium |
| Research Request Handler | File-based research requests | Low |

### 11.4 Platinum Tier — Future

These features are explicitly deferred to Platinum tier:

| Feature | Why Not Now | When |
|---------|-------------|------|
| Cloud deployment | Requires stable local system first | Platinum |
| Multi-agent coordination | Requires cloud + local architecture | Platinum |
| Odoo ERP integration | Complex, requires Odoo deployment first | Platinum |
| Payment processing | High-risk, requires banking APIs and strict safety | Platinum |

---

## 12. Future Tier Preview

### Bronze Tier — Complete ✅

All Bronze tier features are implemented:
- ✅ Vault initialization and structure
- ✅ File lifecycle state machine
- ✅ Gmail Watcher (polling)
- ✅ Filesystem Watcher (event-driven)
- ✅ Orchestrator with Claude reasoning
- ✅ Human-in-the-loop approval workflow
- ✅ Dashboard generation
- ✅ System health monitoring
- ✅ Audit logging
- ✅ Agent skills framework
- ✅ Configuration via Company Handbook

### Silver Tier — Complete ✅

All Silver tier features are implemented:
- ✅ MCP Client Core (Task 7.1)
- ✅ Email MCP Server Integration (Task 7.2)
- ✅ LinkedIn Integration (Task 7.3)
- ✅ Internal Scheduler (Task 8.1)
- ✅ Recurring Growth Task (Task 8.2)
- ✅ Enhanced Action Executor (Task 9.1)
- ✅ Silver Smoke Test (Task 9.2)

### Gold Tier — Planned (Next Phase)

Gold tier features to be implemented:
- 🔜 Browser Infrastructure (Phase 10)
  - Browser Safety & Utils (Task 10.1)
  - Browser MCP Server (Task 10.2)
- 🔜 Reasoning Upgrade (Phase 11)
  - Research Plan Model (Task 11.1)
  - Research Agent Skill (Task 11.2)
- 🔜 Orchestration & UI (Phase 12)
  - Research Request Handler (Task 12.1)
  - Gold Smoke Test (Task 12.2)

### Platinum Tier — Future

Long-term features deferred to Platinum tier:
- Cloud VM deployment (always-on, 24/7)
- Cloud + Local work-zone specialization
- Synced vault via Git/Syncthing
- Claim-by-move concurrency rules
- Odoo on cloud with HTTPS and backups
- Optional A2A messaging upgrade
- 72-hour unattended operation
- Payment processing with strict HITL

---

## 13. Risks and Mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|-----------|
| R1 | Gmail API rate limiting during high-volume periods | Medium | Medium | Exponential backoff, configurable poll interval, queue for retry |
| R2 | OAuth token expiry during unattended operation | High | High | Detect auth errors, create system alert, pause component |
| R3 | Claude Code API unavailability | Medium | High | Queue tasks in `/Needs_Action`, retry next cycle, system continues collecting |
| R4 | Large email attachments filling disk | Low | Medium | Log file sizes, set warning thresholds, don't download attachments in Bronze |
| R5 | User forgets to check approvals, queue grows indefinitely | Medium | Low | 24-hour expiry, Dashboard counts, consider future notification mechanism |
| R6 | Corrupt YAML frontmatter preventing file processing | Low | Medium | Validate frontmatter on read, quarantine corrupt files with error status |
| R7 | Watchdog itself crashes (no one watching the watcher) | Low | High | Minimal code in watchdog, use OS-level process management (PM2/systemd) as backup |
| R8 | User edits files in `/Done` breaking immutability assumption | Low | Low | Log integrity checks, warn in documentation |
| R9 | Multiple Obsidian instances editing vault simultaneously | Low | Medium | Single-writer rule for system files, advisory warnings in README |
| R10 | Sensitive email content visible in vault files | Medium | High | Document privacy implications, consider encryption at rest, mask in Dashboard |

---

## 14. Glossary

| Term | Definition |
|------|-----------|
| **Digital FTE** | A Digital Full-Time Equivalent — an AI agent built, operated, and priced as if it were a human employee |
| **Vault** | The Obsidian vault — a local directory of Markdown files serving as the system's database and GUI |
| **Watcher** | A background process that monitors an external source (Gmail, filesystem) and creates task files in the vault |
| **Orchestrator** | The central process that routes files through the state machine, triggers reasoning, and manages the lifecycle |
| **Watchdog** | A monitor process that checks if other processes are alive and restarts crashed ones |
| **HITL** | Human-in-the-Loop — the approval mechanism ensuring humans control sensitive actions |
| **MCP** | Model Context Protocol — a standard for AI agents to interact with external tools and services |
| **Ralph Wiggum Loop** | A Stop hook pattern that keeps Claude Code iterating on a task until completion (Gold tier) |
| **Agent Skill** | A modular, self-contained AI capability definition that Claude can discover and apply |
| **Frontmatter** | YAML metadata block at the top of a Markdown file, delimited by `---` |
| **State Machine** | The folder-based system where a file's current folder represents its processing state |
| **DRY_RUN** | A safety mode where the system processes everything normally but does not execute any real external actions |
| **Triage** | The process of moving files from `/Inbox` to `/Needs_Action`, potentially with priority adjustment |
| **Action File** | Any Markdown file flowing through the vault state machine |
| **Approval Request** | A file in `/Pending_Approval` describing a proposed action and awaiting human decision |
| **CEO Briefing** | An auto-generated weekly business summary (Gold tier feature) |
| **Company Handbook** | The `Company_Handbook.md` configuration file where the human defines AI behavior rules |

---

*This specification defines WHAT the Bronze tier Personal AI Employee must do. For HOW it will be implemented technically, see PLAN.md. For coding standards and principles, see CONSTITUTION.md.*
```