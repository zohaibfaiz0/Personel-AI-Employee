# Current Task: Phase 11 — Reasoning Upgrade (Deep Research)

## Objective
Enable the AI to perform multi-step research. Unlike a simple Q&A, research requires a **loop**:
1. Plan: "I need to find X."
2. Act: Search / Browse.
3. Observe: Read content.
4. Refine: "I still need Y."
5. Loop or Finish.

This phase implements the **State Model** for research and the **Skill Logic** that drives this loop.

## Files to Create

### 1. Research Plan Model
**Path:** `src/ai_employee/models/research_plan.py`
**Goal:** Structured state for a long-running research task.
**Attributes:**
- `request`: The user's original question.
- `status`: `researching` | `synthesizing` | `complete`.
- `steps_taken`: List of actions (e.g., "Browsed X").
- `gathered_info`: List of text snippets found.
- `next_step`: What the AI thinks it should do next.

### 2. Research Skill Logic
**Path:** `src/ai_employee/reasoning/skills/researcher.py`
**Goal:** The "Brain" of the researcher.
**Logic:**
- `analyze_state(plan)`: Asks LLM "Given what we know, what should we do next?"
- `execute_step(step)`: Calls the `BrowserMCPServer` (via Client).
- `update_plan(result)`: Appends findings to the plan file.

### 3. Unit Tests
**Path:** `tests/unit/test_researcher.py`
**Goal:** Verify the state transitions.
- Test that `analyze_state` parses LLM output correctly.
- Test that `update_plan` saves data to the model.

---

## Dependencies

```python
from dataclasses import dataclass, field
from typing import Literal
from ai_employee.mcp.client import MCPClient
from ai_employee.utils.markdown import generate_frontmatter
```