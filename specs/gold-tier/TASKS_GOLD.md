# TASKS_GOLD.md — Gold Tier Task List

> **Goal:** Autonomous Research, Browser Automation, and "Intern-Level" Reasoning.
> **Context:** Builds on Silver Tier (MCP + Scheduling).

## Phase 10: Browser Infrastructure
**Goal:** Give the AI eyes on the web.

### Task 10.1: Browser Safety & Utils
- **File:** `src/ai_employee/utils/browser_safety.py`
- **Spec:**
  - `is_safe_url(url)`: Block local IPs (SSRF protection).
  - `clean_html(html)`: Strip scripts/styles, return markdown-ready text.

### Task 10.2: Browser MCP Server
- **File:** `src/ai_employee/mcp/servers/browser_server.py`
- **Spec:**
  - `navigate(url)`: Fetch page, return title + simplified text.
  - `search(query)`: Return top 5 search result snippets (mock or DDG Lite).
  - **Constraints:** Use `requests` + `BeautifulSoup` (lightweight) initially.

## Phase 11: Reasoning Upgrade (Deep Research)
**Goal:** Teach the AI to "loop" (search -> read -> refine -> answer).

### Task 11.1: Research Plan Model
- **File:** `src/ai_employee/models/research_plan.py`
- **Spec:**
  - Dataclass `ResearchPlan`: `topic`, `status`, `queries_run`, `pages_visited`, `findings`.
  - Stored as YAML in `/Plans/RESEARCH_*.md`.

### Task 11.2: Research Agent Skill
- **File:** `src/ai_employee/reasoning/skills/researcher.py`
- **Spec:**
  - A specialized reasoning loop (separate from main Orchestrator logic).
  - Loop:
    1. Parse `ResearchPlan`.
    2. Decide next action: `search` OR `navigate` OR `finalize`.
    3. Call Browser MCP.
    4. Update `ResearchPlan` with new findings.
    5. Repeat until answer found or max steps reached.

## Phase 12: Orchestration & UI
**Goal:** Allow the user to ask for research via a file.

### Task 12.1: Research Request Handler
- **File:** `src/ai_employee/orchestrator/research_handler.py`
- **Spec:**
  - Detect `REQUEST_research_*.md` in `/Inbox`.
  - Create `RESEARCH_PLAN_*.md` in `/Plans`.
  - Trigger `Research Agent Skill`.

### Task 12.2: Gold Smoke Test
- **File:** `tests/integration/test_gold_research.py`
- **Spec:**
  - Create `REQUEST_research_spacex.md`.
  - Verify system searches, visits (mocked) pages, and produces `REPORT_spacex.md`.