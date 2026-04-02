# Silver Tier Task List — Functional Assistant

> **Goal:** Enable real-world actions (LinkedIn, Email) and scheduling.
> **Context:** Builds on Bronze Tier. Uses iFlow CLI for reasoning.

## Phase 7: External Connectivity (MCP)

### Task 7.1: MCP Client Core
- **File:** `src/ai_employee/mcp/client.py`
- **Goal:** Generic client to communicate with local MCP servers (stdio).
- **Features:**
  - `start_server(command)`: Launch MCP server subprocess.
  - `call_tool(server_name, tool_name, args)`: Execute tool.
  - Error handling for timeouts and crashes.

### Task 7.2: Email MCP Server Integration
- **File:** `src/ai_employee/mcp/servers/email_server.py`
- **Goal:** Wrap SMTP/Gmail API into an MCP-compatible server.
- **Features:**
  - Tool: `send_email(to, subject, body)`
  - Uses `GMAIL_ENABLED` env var.
  - Integration: Connect `ActionExecutor` to use this MCP instead of dry-run logging.

### Task 7.3: LinkedIn Integration (Watcher + Action)
- **File:** `src/ai_employee/watchers/linkedin_watcher.py`
- **File:** `src/ai_employee/mcp/servers/linkedin_server.py`
- **Goal:** Monitor for messages/comments and enable posting.
- **Features:**
  - Watcher: Polls (mocked/API) for new interactions → creates `/Inbox` tasks.
  - Server: Tool `post_update(content)` for marketing.

## Phase 8: Scheduling & Automation

### Task 8.1: Internal Scheduler
- **File:** `src/ai_employee/orchestrator/scheduler.py`
- **Goal:** Cron-like capability to trigger tasks.
- **Features:**
  - `schedule_task(cron_expression, task_payload)`
  - Persist schedules in `Config/schedules.json` (in vault).
  - Integration: `Orchestrator` checks scheduler every cycle.

### Task 8.2: Recurring "Growth" Task
- **Goal:** Define a recurring task to post on LinkedIn.
- **Action:**
  - Create default schedule in `Config/schedules.json`: "Every Monday 9am: Draft LinkedIn post about business growth".
  - Orchestrator generates this task automatically.

## Phase 9: Silver Polish

### Task 9.1: Enhanced Action Executor
- **File:** `src/ai_employee/actions/action_executor.py`
- **Goal:** Upgrade from dry-run to real execution.
- **Logic:**
  - If `DRY_RUN=true`: Log only.
  - If `DRY_RUN=false`: Call appropriate MCP tool (Email, LinkedIn).

### Task 9.2: Silver Smoke Test
- **File:** `tests/integration/test_silver_smoke.py`
- **Goal:** Verify scheduling → generation → execution loop.