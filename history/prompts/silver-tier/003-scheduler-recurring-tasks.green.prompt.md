---
id: '003'
title: Scheduler and Recurring Tasks Implementation
stage: green
date: '2026-02-24'
surface: agent
model: glm-5
feature: silver-tier
branch: main
user: AA
command: Phase 8 Scheduling & Automation Implementation
labels: ['scheduler', 'recurring-tasks', 'orchestrator', 'silver-tier', 'cron']
links:
  spec: specs/silver-tier/TASKS_SILVER.MD
  ticket: null
  adr: null
  pr: null
files:
  - AI_Employee/src/ai_employee/orchestrator/scheduler.py
  - AI_Employee/src/ai_employee/orchestrator/orchestrator.py
  - AI_Employee/scripts/setup_vault.py
  - AI_Employee/tests/unit/test_scheduler.py
tests:
  - tests/unit/test_scheduler.py (not run - per user request)
---

## Prompt

We are executing Phase 8 of the Silver Tier from `docs/spec/TASKS_SILVER.md`.
CONTEXT:
- Phase 7 (MCP) is complete.
- We need scheduling capabilities now.

ACTION: Implement Tasks 8.1 and 8.2.

1. IMPLEMENT Task 8.1: Internal Scheduler
   - Create `src/ai_employee/orchestrator/scheduler.py`.
   - Implement `schedule_task` and `Config/schedules.json` parsing.
   - Update `src/ai_employee/orchestrator/orchestrator.py` to initialize and tick the scheduler.
2. IMPLEMENT Task 8.2: Recurring "Growth" Task
   - Modify `scripts/setup_vault.py` to create `Config/schedules.json` with the default "Monday 9am LinkedIn Post" task.

RULES:
- Do NOT run tests.
- Scheduler should check time every minute (or cycle).
- Use `croniter` or simple interval logic if no external deps allowed (simple interval is preferred for now to keep deps low).

Execute this batch.

## Response snapshot

Implemented Phase 8: Scheduling & Automation

**Task 8.1: Internal Scheduler**
- Created `scheduler.py` with `Schedule` and `Scheduler` classes
- Schedule types supported:
  - `interval`: Every N minutes/hours
  - `daily`: Every day at specific time
  - `weekly`: Every week on specific day at specific time
- Persistence: `Config/schedules.json` in vault
- `schedule_task(id, config, task)`: Add/update schedules
- `check_and_get_due_tasks()`: Returns due task payloads

**Orchestrator Integration**
- Added `_scheduler` attribute
- Added `_process_scheduled_tasks()` method
- Integrated into processing cycle (runs first, before inbox processing)
- Creates task files in `/Inbox` for due schedules

**Task 8.2: Recurring Growth Task**
- Modified `setup_vault.py` to create `Config/schedules.json`
- Default schedule: "Every Monday 9am: Draft LinkedIn post about business growth"
- Includes template guidance for post content

**Schedule Format (JSON)**:
```json
{
  "schedules": [
    {
      "id": "linkedin-growth-post",
      "enabled": true,
      "schedule": {"type": "weekly", "day": "monday", "hour": 9, "minute": 0},
      "task": {"type": "linkedin_post", "description": "...", "priority": "medium"},
      "last_run": null,
      "next_run": null
    }
  ]
}
```

## Outcome

- ✅ Impact: Enables automated recurring task generation without external dependencies
- 🧪 Tests: Created but not run per user request
- 📁 Files: 4 modified/created (scheduler.py, orchestrator.py, setup_vault.py, test_scheduler.py)
- 🔁 Next prompts: Phase 9 - Silver Polish (Enhanced Action Executor, Smoke Test)
- 🧠 Reflection: Used simple datetime-based scheduling to avoid external dependencies like croniter; scheduler runs on orchestrator cycle tick

## Evaluation notes (flywheel)

- Failure modes observed: None
- Graders run and results (PASS/FAIL): Not run
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Run tests to verify scheduler logic
