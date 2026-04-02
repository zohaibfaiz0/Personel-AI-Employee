# Agent Skills (Bronze Tier)

The AI Employee possesses the following capabilities, driven by the `src/ai_employee/reasoning/` module.

## 1. Email Triage
- **Trigger:** New email file in `/Needs_Action`.
- **Input:** Email sender, subject, body, snippet.
- **Logic:** Analyzes intent, checks against Handbook priorities.
- **Output:** Priority assessment (Critical/High/Medium/Low) + Recommended Action (Reply, Archive, Task).

## 2. File Analysis
- **Trigger:** New file dropped in `/Inbox`.
- **Input:** Filename, extension, file size.
- **Logic:** Determines file purpose (invoice, report, data).
- **Output:** Filing recommendation + Priority.

## 3. Plan Generation
- **Trigger:** Complex task requiring multiple steps.
- **Input:** Task description from frontmatter.
- **Logic:** Breaks down task into atomic steps.
- **Output:** Plan file in `/Plans`.

## 4. Approval Creation
- **Trigger:** Action requiring human sign-off (high risk).
- **Input:** Proposed action details.
- **Logic:** Formats request with risk assessment and reasoning.
- **Output:** Approval request file in `/Pending_Approval`.