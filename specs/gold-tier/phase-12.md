# Current Task: Phase 12 — Orchestration & UI

## Objective
Wire the Research Skill into the main Orchestrator. We need to detect when a user asks for research (`REQUEST_research_*.md`), create a plan, and loop through the research steps until finished.

## Files to Create

### 1. Research Request Handler
**Path:** `src/ai_employee/orchestrator/research_handler.py`
**Goal:** Manage the lifecycle of a research task.
**Logic:**
- **Trigger:** Finds `REQUEST_research_*.md` in `/Inbox`.
- **Init:** Creates `RESEARCH_PLAN_<id>.md` in `/Plans` (state file).
- **Loop:**
  - Finds active plans in `/Plans` (status: `researching`).
  - Calls `ResearchSkill.step(plan)`.
  - Updates the plan file on disk.
  - If status becomes `complete`, moves original request to `/Done` and generates `REPORT_<id>.md`.

### 2. Integration Test (Gold Smoke Test)
**Path:** `tests/integration/test_gold_research.py`
**Goal:** Verify the full "Intern" workflow.
**Scenario:**
1. Drop `REQUEST_research_mars.md` ("What is the weather on Mars?").
2. System creates `RESEARCH_PLAN_mars.md`.
3. System loops (Search -> Navigate -> Read).
4. System produces `REPORT_mars.md` in `/Done`.

---

## Dependencies

```python
from ai_employee.utils.vault import VaultManager
from ai_employee.models.research_plan import ResearchPlan
from ai_employee.reasoning.skills.researcher import ResearchSkill
```