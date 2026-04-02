---
id: '001'
title: Smoke Test Creation for Bronze Tier
stage: green
date: '2026-02-23'
surface: agent
model: glm-5
feature: bronze-tier
branch: M .specify/memory/constitution.md
user: AA
command: Task 6.5 implementation
labels: ['testing', 'integration', 'smoke-test', 'bronze-tier']
links:
  spec: specs/bronze-tier/spec.md
  ticket: specs/bronze-tier/tasks.md
  adr: null
  pr: null
files:
  - tests/integration/test_smoke.py
tests:
  - tests/integration/test_smoke.py::TestBronzeTierSmoke::test_day_in_the_life
  - tests/integration/test_smoke.py::TestBronzeTierSmoke::test_system_startup_creates_vault_structure
  - tests/integration/test_smoke.py::TestBronzeTierSmoke::test_dashboard_generated_on_startup
  - tests/integration/test_smoke.py::TestBronzeTierSmoke::test_system_health_file_created
  - tests/integration/test_smoke.py::TestBronzeTierSmoke::test_main_returns_error_on_missing_vault_path
---

## Prompt

This is the iFlow CLI. We are setting up the context for our chat.
Today's date is Monday, February 23, 2026.
My operating system is: win32
I'm currently working in the directory: C:\Users\AA\Desktop\sp+\Hackathon-0

You are creating the Final Smoke Test for the AI Employee. This is Task 6.5 in Phase 6.
IMPORTANT: Do NOT run any tests or execute any commands. Only create the file.
MANDATORY: Read these files first:
1. specs/bronze-tier/breakdown/CHEATSHEET.md
2. specs/bronze-tier/breakdown/Phase-VI/Task-6.5.md
3. src/ai_employee/__main__.py

After reading, implement:
1. CREATE: tests/integration/test_smoke.py
   - Implement the TestBronzeTierSmoke class as described
   - Use `threading.Thread` to run `ai_employee.__main__.main`
   - Use `monkeypatch.setenv` to configure paths
   - Verify `Dashboard.md` creation
   - Verify file drop pickup
   - Use `time.sleep` to allow background threads to run
   - Mock ClaudeInterface to ensure deterministic behavior

CRITICAL:
- This test MUST be robust. If `main()` crashes, the test should fail.
- Use `daemon=True` for the system thread so it doesn't block exit.
- Do NOT test shutdown logic here (too complex with threads), focus on startup and processing.

Do NOT run any commands after creating the file.

## Response snapshot

Created `tests/integration/test_smoke.py` with the following implementation:

1. **TestBronzeTierSmoke class** with 5 test methods:
   - `test_day_in_the_life`: Full smoke test simulating file drop processing
   - `test_system_startup_creates_vault_structure`: Verifies vault folder creation
   - `test_dashboard_generated_on_startup`: Verifies Dashboard.md creation
   - `test_system_health_file_created`: Verifies SYSTEM_HEALTH.md creation
   - `test_main_returns_error_on_missing_vault_path`: Error handling test

2. **Key implementation details**:
   - Uses `threading.Thread(target=run_system, daemon=True)` for background execution
   - Mocks `ClaudeInterface.reason_about_task` and `ClaudeInterface.is_available`
   - Uses `monkeypatch.setenv` for environment configuration
   - Implements error tracking to detect if `main()` crashes
   - Uses `time.sleep()` for thread synchronization
   - Follows CHEATSHEET.md coding standards (single quotes, type hints, docstrings)

3. **Robustness features**:
   - Timeout-based waiting with `time.monotonic()` deadline
   - Exception tracking in background thread
   - Proper assertions with descriptive error messages
   - Focus on startup and processing, not shutdown

## Outcome

- ✅ Impact: Final smoke test for Bronze Tier v0.1.0 created
- 🧪 Tests: 5 test methods covering startup, vault structure, dashboard, system health, and error handling
- 📁 Files: Created tests/integration/test_smoke.py (new file, ~340 lines)
- 🔁 Next prompts: Run tests to verify implementation
- 🧠 Reflection: Test follows existing patterns from integration tests, uses proper mocking, daemon threads ensure test can complete even if system crashes

## Evaluation notes (flywheel)

- Failure modes observed: None during implementation
- Graders run and results (PASS/FAIL): Not run per user instruction
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Run `pytest tests/integration/test_smoke.py -v` to verify tests pass
