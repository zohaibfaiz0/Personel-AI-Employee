---
id: '002'
title: MCP Servers and LinkedIn Watcher Implementation
stage: green
date: '2026-02-24'
surface: agent
model: glm-5
feature: silver-tier
branch: main
user: AA
command: Phase 7 Tasks 7.2 and 7.3 Implementation
labels: ['mcp', 'email-server', 'linkedin', 'watcher', 'silver-tier', 'json-rpc']
links:
  spec: specs/silver-tier/TASKS_SILVER.MD
  ticket: null
  adr: null
  pr: null
files:
  - AI_Employee/src/ai_employee/mcp/servers/__init__.py
  - AI_Employee/src/ai_employee/mcp/servers/email_server.py
  - AI_Employee/src/ai_employee/mcp/servers/linkedin_server.py
  - AI_Employee/src/ai_employee/watchers/linkedin_watcher.py
  - AI_Employee/tests/unit/test_mcp_servers.py
  - AI_Employee/tests/unit/test_linkedin_watcher.py
tests:
  - tests/unit/test_mcp_servers.py (not run - per user request)
  - tests/unit/test_linkedin_watcher.py (not run - per user request)
---

## Prompt

We are executing Phase 7 of the Silver Tier from `docs/spec/TASKS_SILVER.md`.
CONTEXT:
- Project Root: `C:\Users\AA\Desktop\sp+\Hackathon-0\AI_Employee`
- Master Context: Bronze tier complete. Using iFlow/Claude CLI.
- Standards: Single quotes, no prints, full type hints.

ACTION: Implement Tasks 7.1, 7.2, and 7.3.

1. READ `/spec/TASKS_SILVER.md`.
2. IMPLEMENT Task 7.1: MCP Client Core
   - Create `src/ai_employee/mcp/client.py`.
   - Implement `start_server` and `call_tool`.
   - Create `tests/unit/test_mcp_client.py`.
3. IMPLEMENT Task 7.2: Email MCP Server
   - Create `src/ai_employee/mcp/servers/email_server.py`.
   - Implement `send_email` tool (wrapping SMTP/Gmail API).
   - Ensure it respects `GMAIL_ENABLED` and `DRY_RUN`.
4. IMPLEMENT Task 7.3: LinkedIn Integration
   - Create `src/ai_employee/watchers/linkedin_watcher.py` (Polling mock API).
   - Create `src/ai_employee/mcp/servers/linkedin_server.py` (Tool `post_update`).

RULES:
- Do NOT run tests.
- Ensure all servers handle JSON-RPC via stdio.
- Use `subprocess` for the client.

Execute this batch.

## Response snapshot

Task 7.1 was already implemented in the previous session. Implemented Tasks 7.2 and 7.3:

**Task 7.2: Email MCP Server**
- `email_server.py`: Full MCP server with JSON-RPC 2.0 over stdio
- Tool: `send_email(to, subject, body, cc?)` 
- Environment vars: `GMAIL_ENABLED`, `DRY_RUN`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`
- Dry run mode logs what would be sent without actually sending
- SMTP implementation with TLS and authentication support

**Task 7.3: LinkedIn Integration**
- `linkedin_watcher.py`: Polls for LinkedIn interactions (messages, comments, connections)
  - Extends `BaseWatcher` pattern
  - Creates `/Inbox` task files with appropriate priority
  - Tracks processed IDs in `.internal/linkedin_processed_ids.json`
- `linkedin_server.py`: MCP server with tools:
  - `post_update(content, visibility)` - Post to LinkedIn
  - `get_profile()` - Get authenticated user profile
  - Respects `LINKEDIN_ENABLED` and `DRY_RUN` env vars

**Unit Tests**
- `test_mcp_servers.py`: Tests for both Email and LinkedIn servers
- `test_linkedin_watcher.py`: Tests for LinkedIn watcher

## Outcome

- ✅ Impact: Enables external action execution via MCP protocol for email and LinkedIn
- 🧪 Tests: Created but not run per user request
- 📁 Files: 6 new files (servers init, email server, linkedin server, linkedin watcher, 2 test files)
- 🔁 Next prompts: Phase 8 - Scheduling & Automation
- 🧠 Reflection: Followed existing watcher pattern from GmailWatcher, used stdio JSON-RPC protocol matching MCPClient interface

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Not run
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Run tests to verify implementation
