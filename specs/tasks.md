

```markdown
# TASKS.md
# Personal AI Employee — Implementation Task List

> **Version:** 0.2.0-silver
> **Created:** 2026-01-07
> **Last Updated:** 2026-02-28
> **Status:** Active
> **Tier:** Bronze ✅ | Silver ✅ | Gold 🔜 (Planned)
> **Companion Documents:** CONSTITUTION.md, SPECIFICATION.md, PLAN.md

---

## How to Use This File

1. Work through tasks **in order** — dependencies are sequential within each phase
2. Cross-phase dependencies are noted in each task
3. Copy the current task into `CURRENT_TASK.md` before starting
4. Mark tasks `[x]` when the **Definition of Done** checklist is fully satisfied
5. Never skip a task — later tasks depend on earlier ones
6. Each task includes estimated time, but actual time may vary

### Task Status Legend

```
[ ] Not started
[~] In progress
[x] Complete
[!] Blocked (see notes)
[-] Skipped (with justification)
```

---

## Phase 1: Foundation

> **Goal:** Build core utilities, data models, project scaffolding
> **Estimated Time:** 3-4 hours
> **Dependencies:** None (this is the base layer)

---

### Task 1.1: Project Scaffolding

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Nothing
- **Implements:** PLAN Section 3.1 (Project Structure)

**Description:**

Create the complete project directory structure, initialize the UV project, configure all tooling, and create the initial Git repository.

**Steps:**

1. Create root project directory `AI_Employee/`
2. Run `uv init` to create `pyproject.toml`
3. Configure `pyproject.toml` with all dependencies (production + dev) as specified in PLAN Section 11.2
4. Configure tool settings in `pyproject.toml`: ruff, pyright, pytest, coverage
5. Create the full `src/ai_employee/` directory tree with all `__init__.py` files
6. Create `tests/` directory tree with `__init__.py` files
7. Create `docs/spec/` directory and copy CONSTITUTION.md, SPECIFICATION.md, PLAN.md, TASKS.md
8. Create `claude/` directory
9. Create `scripts/` directory
10. Create `mcp_servers/` directory with `.gitkeep`
11. Create `vault/` directory with `.gitkeep`
12. Create `.env.example` with all required variables documented (no real values)
13. Create `.gitignore` covering: `.env`, `__pycache__`, `.venv`, `*.pyc`, `.pyright`, `.ruff_cache`, `vault/` contents, `*.tmp`, `.internal/`
14. Run `uv sync --dev` to install all dependencies
15. Initialize Git repository, make initial commit

**Files Created:**

```
AI_Employee/
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md                    (minimal placeholder)
├── docs/spec/
│   ├── CONSTITUTION.md
│   ├── SPECIFICATION.md
│   ├── PLAN.md
│   ├── TASKS.md
│   └── CURRENT_TASK.md          (empty template)
├── src/ai_employee/
│   ├── __init__.py              (version = "0.1.0")
│   ├── watchers/__init__.py
│   ├── orchestrator/__init__.py
│   ├── reasoning/__init__.py
│   ├── actions/__init__.py
│   ├── models/__init__.py
│   └── utils/__init__.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py              (empty, populated in Task 1.12)
│   ├── unit/__init__.py
│   ├── integration/__init__.py
│   └── fixtures/
│       └── sample_vault/        (populated in Task 1.12)
├── scripts/
├── claude/
├── mcp_servers/.gitkeep
└── vault/.gitkeep
```

**Acceptance Criteria:**

- [ ] `uv sync --dev` completes without errors
- [ ] `uv run python -c "import ai_employee; print(ai_employee.__version__)"` prints `0.1.0`
- [ ] `uv run ruff check src/` passes (no files to check yet, but command works)
- [ ] `uv run pyright src/` passes
- [ ] `uv run pytest` runs (0 tests collected, but no errors)
- [ ] `.gitignore` covers all required patterns
- [ ] `.env.example` documents all required environment variables
- [ ] Git initial commit made with message: `chore(init): project scaffolding and tooling setup`

---

### Task 1.2: Exception Hierarchy

- **Status:** [ ]
- **Estimated Time:** 15 minutes
- **Depends On:** Task 1.1
- **Implements:** PLAN Section 8.1

**Description:**

Create the project-wide exception hierarchy. All custom exceptions used across the project are defined in a single file for consistency.

**Steps:**

1. Create `src/ai_employee/exceptions.py`
2. Define all exception classes as specified in PLAN Section 8.1
3. Add module docstring and class docstrings
4. Create `tests/unit/test_exceptions.py` with basic instantiation tests

**File:** `src/ai_employee/exceptions.py`

**Public API:**

```python
class AIEmployeeError(Exception): ...
class TransientError(AIEmployeeError): ...
class AuthenticationError(AIEmployeeError): ...
class ConfigurationError(AIEmployeeError): ...
class VaultError(AIEmployeeError): ...
class ActionError(AIEmployeeError): ...
class DryRunError(ActionError): ...
class ReasoningError(AIEmployeeError): ...
```

**Acceptance Criteria:**

- [ ] All exception classes defined with docstrings
- [ ] Each exception is importable: `from ai_employee.exceptions import TransientError`
- [ ] Inheritance hierarchy matches PLAN Section 8.1
- [ ] `test_exceptions.py` verifies: each exception is a subclass of `AIEmployeeError`, can be instantiated with a message, preserves `__cause__` when chained with `from`
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(exceptions): define project-wide exception hierarchy`

---

### Task 1.3: Security Utilities

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 1.2
- **Implements:** PLAN Section 4.4, FR-12, CONSTITUTION Section 7

**Description:**

Build the security utility module handling credential loading, DRY_RUN enforcement, input sanitization, and path validation.

**Steps:**

1. Create `src/ai_employee/utils/security.py`
2. Implement `load_env_var()` — loads from environment with required/optional handling
3. Implement `is_dry_run()` — defaults to `True` if `DRY_RUN` env var is unset or `"true"`
4. Implement `require_live_mode()` — raises `DryRunError` if DRY_RUN is active
5. Implement `sanitize_filename()` — removes dangerous chars, prevents traversal, truncates
6. Implement `mask_sensitive_data()` — masks emails and account numbers in strings
7. Implement `mask_email()` — single email masking helper
8. Implement `validate_vault_path()` — checks path exists, is directory, is writable
9. Create `tests/unit/test_security.py` with all tests from PLAN Section 4.4

**File:** `src/ai_employee/utils/security.py`

**Tests Required (15+):**

```
test_load_env_var_present
test_load_env_var_missing_required_raises_configuration_error
test_load_env_var_missing_optional_returns_default
test_load_env_var_empty_string_treated_as_missing
test_is_dry_run_default_true_when_unset
test_is_dry_run_true_when_set_true
test_is_dry_run_false_when_set_false
test_is_dry_run_case_insensitive
test_require_live_mode_in_dry_run_raises_dry_run_error
test_require_live_mode_in_live_mode_passes
test_sanitize_filename_removes_special_chars
test_sanitize_filename_replaces_spaces_with_underscores
test_sanitize_filename_truncates_long_names
test_sanitize_filename_prevents_path_traversal
test_sanitize_filename_handles_empty_string
test_sanitize_filename_handles_dot_prefix
test_mask_email_standard_address
test_mask_email_short_username
test_mask_email_invalid_format_returns_masked
test_mask_sensitive_data_masks_multiple_emails
test_mask_sensitive_data_preserves_non_sensitive_text
test_validate_vault_path_valid_directory
test_validate_vault_path_nonexistent_raises
test_validate_vault_path_file_not_dir_raises
test_validate_vault_path_returns_resolved_absolute
```

**Acceptance Criteria:**

- [ ] All functions implemented with type hints and Google-style docstrings
- [ ] All 15+ tests pass
- [ ] `monkeypatch` used for environment variable tests (no real env mutation)
- [ ] `tmp_path` used for filesystem tests
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(security): credential loading, DRY_RUN, input sanitization`

---

### Task 1.4: Markdown Utilities

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 1.2
- **Implements:** PLAN Section 4.2

**Description:**

Build the Markdown parsing and generation utility for YAML frontmatter handling. This is the serialization layer between Python data and vault files.

**Steps:**

1. Create `src/ai_employee/utils/markdown.py`
2. Implement `parse_frontmatter()` — splits `---` delimited YAML from body
3. Implement `generate_frontmatter()` — combines dict + body into full Markdown
4. Implement `update_frontmatter()` — modifies specific fields without touching body
5. Implement `validate_required_fields()` — checks required keys exist in metadata
6. Create `tests/unit/test_markdown.py`

**File:** `src/ai_employee/utils/markdown.py`

**Edge Cases to Handle:**

- No frontmatter delimiters at all → raise `VaultError`
- Opening `---` but no closing `---` → raise `VaultError`
- Empty frontmatter (`---\n---`) → return empty dict + body
- Frontmatter with invalid YAML → raise `VaultError` wrapping `yaml.YAMLError`
- Body with `---` inside it (not frontmatter) → correctly parse only the first block
- Unicode content in body → preserve exactly
- Trailing whitespace → preserve in body, strip in frontmatter values

**Tests Required (14+):**

```
test_parse_frontmatter_valid_content_returns_dict_and_body
test_parse_frontmatter_missing_opening_delimiter_raises_vault_error
test_parse_frontmatter_missing_closing_delimiter_raises_vault_error
test_parse_frontmatter_empty_frontmatter_returns_empty_dict
test_parse_frontmatter_malformed_yaml_raises_vault_error
test_parse_frontmatter_preserves_body_formatting_exactly
test_parse_frontmatter_handles_dashes_in_body
test_parse_frontmatter_unicode_content
test_generate_frontmatter_produces_valid_yaml_with_delimiters
test_generate_frontmatter_roundtrip_parse_generate_match
test_update_frontmatter_changes_specified_fields_only
test_update_frontmatter_adds_new_fields
test_update_frontmatter_preserves_body_exactly
test_validate_required_fields_all_present_returns_empty_list
test_validate_required_fields_missing_returns_missing_names
test_validate_required_fields_empty_metadata
```

**Acceptance Criteria:**

- [ ] All functions implemented with type hints and docstrings
- [ ] Uses `yaml.safe_load()` and `yaml.safe_dump()` only (never `yaml.load()`)
- [ ] All 14+ tests pass
- [ ] Roundtrip test: `parse(generate(data, body))` returns original `data` and `body`
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(markdown): YAML frontmatter parsing and generation`

---

### Task 1.5: Retry Decorator

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 1.2
- **Implements:** PLAN Section 4.3

**Description:**

Build the exponential backoff retry decorator used by watchers and the Claude interface for handling transient errors.

**Steps:**

1. Create `src/ai_employee/utils/retry.py`
2. Implement `with_retry()` decorator with configurable max attempts, base delay, max delay, and retryable exception types
3. Add jitter to prevent thundering herd
4. Log each retry attempt
5. Create `tests/unit/test_retry.py`

**File:** `src/ai_employee/utils/retry.py`

**Tests Required (8+):**

```
test_succeeds_on_first_attempt_no_delay
test_retries_on_transient_error_up_to_max
test_succeeds_on_second_attempt_after_one_retry
test_raises_original_exception_after_max_attempts
test_exponential_backoff_delay_increases
test_max_delay_cap_is_respected
test_non_retryable_exception_propagates_immediately_no_retry
test_preserves_exception_chain_with_from
test_logs_retry_attempts (check logger was called)
```

**Implementation Constraint:**

- Patch `time.sleep` in tests to avoid real delays
- Verify delay values without actually sleeping

**Acceptance Criteria:**

- [ ] Decorator works with sync functions
- [ ] All 8+ tests pass
- [ ] `time.sleep` is patched in tests (no real delays)
- [ ] Jitter applied: `delay * (0.5 + random() * 0.5)`
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(retry): exponential backoff retry decorator`

---

### Task 1.6: Log Entry Model

- **Status:** [ ]
- **Estimated Time:** 15 minutes
- **Depends On:** Task 1.2, Task 1.3 (for `mask_sensitive_data`)
- **Implements:** PLAN Section 4.8, SPECIFICATION Section 9.3

**Description:**

Create the data model for structured audit log entries with JSON serialization.

**Steps:**

1. Create `src/ai_employee/models/log_entry.py`
2. Define `LogEntry` dataclass with all fields from SPECIFICATION Section 9.3
3. Implement `to_json_line()` — serialize to single JSON string
4. Implement `from_json_line()` — deserialize from JSON string
5. Implement `mask_sensitive()` — return a copy with emails/accounts masked
6. Create `tests/unit/test_log_entry.py`

**File:** `src/ai_employee/models/log_entry.py`

**Tests Required (6+):**

```
test_log_entry_creation_with_all_fields
test_log_entry_creation_with_minimal_fields
test_to_json_line_produces_valid_json
test_to_json_line_no_trailing_newline
test_from_json_line_roundtrip_matches_original
test_from_json_line_invalid_json_raises
test_mask_sensitive_masks_emails_in_input_output
test_mask_sensitive_returns_new_instance
```

**Acceptance Criteria:**

- [ ] Dataclass with all fields from spec
- [ ] Valid components and results enforced via class variables
- [ ] All 6+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(models): LogEntry dataclass with JSON serialization`

---

### Task 1.7: Task Model

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 1.4 (markdown utils)
- **Implements:** PLAN Section 4.6, SPECIFICATION Section 9.1

**Description:**

Create the data model for task files flowing through the vault state machine.

**Steps:**

1. Create `src/ai_employee/models/task.py`
2. Define `Task` dataclass with required and optional fields from SPECIFICATION Section 9.1
3. Implement `from_frontmatter()` — create Task from parsed YAML dict
4. Implement `to_frontmatter()` — serialize Task to YAML dict
5. Implement `validate()` — return list of validation error strings
6. Define class-level constants: `VALID_TYPES`, `VALID_STATUSES`, `VALID_PRIORITIES`, `PRIORITY_SORT_ORDER`
7. Create `tests/unit/test_task_model.py`

**File:** `src/ai_employee/models/task.py`

**Tests Required (9+):**

```
test_task_creation_with_required_fields_only
test_task_creation_with_all_fields
test_task_from_frontmatter_valid_dict
test_task_from_frontmatter_missing_required_field_raises
test_task_from_frontmatter_ignores_unknown_fields
test_task_to_frontmatter_includes_all_set_fields
test_task_to_frontmatter_excludes_none_optional_fields
test_task_to_frontmatter_roundtrip_consistency
test_task_validate_valid_returns_empty_list
test_task_validate_invalid_type_returns_error
test_task_validate_invalid_status_returns_error
test_task_validate_invalid_priority_returns_error
test_task_priority_sort_order_critical_is_zero
```

**Acceptance Criteria:**

- [ ] Dataclass with all fields matching spec
- [ ] Validation catches invalid enum values
- [ ] Roundtrip: `Task.from_frontmatter(task.to_frontmatter())` matches original
- [ ] All 9+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(models): Task dataclass with frontmatter serialization`

---

### Task 1.8: Approval Request Model

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 1.4 (markdown utils)
- **Implements:** PLAN Section 4.7, SPECIFICATION Section 9.2

**Description:**

Create the data model for approval request files.

**Steps:**

1. Create `src/ai_employee/models/approval.py`
2. Define `ApprovalRequest` dataclass with all fields from SPECIFICATION Section 9.2
3. Implement `from_frontmatter()`, `to_frontmatter()`, `validate()`
4. Implement `is_expired()` — compare `expires` timestamp with current UTC time
5. Define class-level constants: `VALID_ACTION_TYPES`, `VALID_RISK_LEVELS`
6. Create `tests/unit/test_approval_model.py`

**File:** `src/ai_employee/models/approval.py`

**Tests Required (8+):**

```
test_approval_creation_with_required_fields
test_approval_from_frontmatter_valid
test_approval_from_frontmatter_missing_field_raises
test_approval_to_frontmatter_roundtrip
test_approval_validate_valid
test_approval_validate_invalid_action_type
test_approval_validate_invalid_risk_level
test_approval_is_expired_true_when_past_expiry
test_approval_is_expired_false_when_before_expiry
test_approval_is_expired_handles_timezone
```

**Acceptance Criteria:**

- [ ] All fields match SPECIFICATION Section 9.2
- [ ] `is_expired()` works correctly with UTC timestamps
- [ ] All 8+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(models): ApprovalRequest dataclass with expiry logic`

---

### Task 1.9: Logging Configuration

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 1.6 (LogEntry model), Task 1.3 (security for masking)
- **Implements:** PLAN Section 4.5, FR-10

**Description:**

Build the centralized logging system providing dual output: human-readable console and structured JSONL file in the vault.

**Steps:**

1. Create `src/ai_employee/utils/logging_config.py`
2. Implement `setup_logging()` — configures root logger with console + JSONL handlers
3. Implement `JSONLFileHandler` — custom handler writing JSON lines to `/Logs/YYYY/MM/DD.jsonl`
4. Implement `LogWriter` — high-level API for explicit audit log entries
5. Implement `LogWriter.log_action()` — writes structured entry
6. Implement `LogWriter.get_recent_entries()` — reads last N entries from today's log
7. Handle log directory auto-creation
8. Handle thread-safe writes
9. Create `tests/unit/test_logging_config.py`

**File:** `src/ai_employee/utils/logging_config.py`

**Tests Required (9+):**

```
test_setup_logging_creates_console_handler
test_setup_logging_creates_jsonl_handler
test_setup_logging_respects_level_parameter
test_setup_logging_reads_log_level_env_var
test_jsonl_handler_creates_log_directory_structure
test_jsonl_handler_writes_valid_json_lines
test_jsonl_handler_one_file_per_day
test_log_writer_log_action_appends_to_file
test_log_writer_log_action_includes_all_fields
test_log_writer_masks_sensitive_data_in_entries
test_log_writer_get_recent_entries_returns_correct_count
test_log_writer_get_recent_entries_empty_log
test_log_writer_thread_safe_concurrent_writes
```

**Acceptance Criteria:**

- [ ] Console format matches: `%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s`
- [ ] JSONL files created at `/Logs/YYYY/MM/DD.jsonl`
- [ ] Log directories auto-created
- [ ] Sensitive data masked in JSONL output
- [ ] `LogWriter.get_recent_entries()` returns valid `LogEntry` objects
- [ ] All 9+ tests pass (use `tmp_path` for file tests)
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(logging): dual-output logging with JSONL audit trail`

---

### Task 1.10: Vault Manager

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** Task 1.4 (markdown), Task 1.9 (logging), Task 1.3 (security), Task 1.2 (exceptions)
- **Implements:** PLAN Section 4.1, FR-01, FR-02

**Description:**

Build the core vault manager — the most critical module. It enforces the file state machine, provides atomic file operations, and manages vault structure.

**Steps:**

1. Create `src/ai_employee/utils/vault.py`
2. Define `VALID_TRANSITIONS` dict and `STATUS_MAP` dict
3. Define `FOLDER_NAMES` list
4. Implement `VaultManager.__init__()` — takes vault path and log writer
5. Implement `validate_structure()` — checks all folders exist, returns missing
6. Implement `create_structure()` — creates all folders (idempotent)
7. Implement `get_folder()` — returns Path for a state name
8. Implement `move_task()` — validates transition, updates frontmatter, atomic move, logs
9. Implement `_atomic_write()` — temp file + rename pattern
10. Implement `write_task_file()` — writes new file to specified folder
11. Implement `read_task_file()` — reads file content from folder
12. Implement `scan_folder()` — lists .md files, optionally sorted by priority
13. Implement `count_files()` — count .md files in folder
14. Implement `write_dashboard()` — writes Dashboard.md (single-writer)
15. Implement `write_system_health()` — writes SYSTEM_HEALTH.md
16. Implement `read_company_handbook()` — reads Config/Company_Handbook.md
17. Implement `read_business_goals()` — reads Config/Business_Goals.md
18. Implement `get_handbook_mtime()` — returns modification time for change detection
19. Create `tests/unit/test_vault.py`

**File:** `src/ai_employee/utils/vault.py`

**Tests Required (15+):**

```
test_create_structure_creates_all_folders
test_create_structure_idempotent_no_error_on_existing
test_create_structure_creates_log_subdirectories
test_validate_structure_all_present_returns_empty
test_validate_structure_missing_folder_returns_name
test_get_folder_returns_correct_path
test_get_folder_invalid_name_raises_vault_error
test_move_task_valid_transition_moves_file
test_move_task_valid_transition_updates_frontmatter_status
test_move_task_invalid_transition_raises_vault_error
test_move_task_file_not_found_raises_vault_error
test_move_task_logs_transition
test_move_task_atomic_source_removed
test_move_task_backward_transition_prevented
test_write_task_file_creates_file_with_content
test_write_task_file_in_correct_folder
test_read_task_file_returns_content
test_read_task_file_missing_raises_vault_error
test_scan_folder_returns_md_files_only
test_scan_folder_sorted_by_priority
test_scan_folder_empty_returns_empty_list
test_count_files_correct
test_write_dashboard_overwrites_existing
test_read_company_handbook_returns_content
test_read_company_handbook_missing_returns_default
test_get_handbook_mtime_returns_float
```

**Acceptance Criteria:**

- [ ] All state transitions enforced per `VALID_TRANSITIONS`
- [ ] `move_task()` is atomic (temp file + rename)
- [ ] `move_task()` updates frontmatter `status` field
- [ ] `move_task()` creates log entry
- [ ] Terminal states (`Done`, `Rejected`) cannot transition further
- [ ] All 15+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(vault): VaultManager with state machine enforcement`

---

### Task 1.11: Vault Setup Script

- **Status:** [ ]
- **Estimated Time:** 25 minutes
- **Depends On:** Task 1.10 (VaultManager)
- **Implements:** PLAN Section 4.18, FR-01

**Description:**

Create the automated vault initialization script that sets up a complete vault with all folders and template files.

**Steps:**

1. Create `scripts/setup_vault.py`
2. Load `VAULT_PATH` from environment (or accept as CLI argument via `argparse`)
3. Call `VaultManager.create_structure()` to create all folders
4. Create `/Inbox/attachments/` directory
5. Create `/.internal/` directory (for processed IDs, lock files)
6. Write template `Dashboard.md` following CONSTITUTION Section 5.2 format
7. Write template `SYSTEM_HEALTH.md` with all components as "⚪ Not Started"
8. Write template `Config/Company_Handbook.md` with all sections from CONSTITUTION Section 5.3 including instructional comments
9. Write template `Config/Business_Goals.md` with placeholder sections
10. Write vault-level `.gitignore` (excludes `.internal/`, `attachments/`, sessions)
11. Make script idempotent — check existence before writing each template
12. Log every action to console
13. Create `tests/unit/test_setup_vault.py`

**File:** `scripts/setup_vault.py`

**Template Content Specifications:**

- `Dashboard.md`: Empty tables with correct headers, "Last updated: never" 
- `SYSTEM_HEALTH.md`: All components listed as ⚪ Not Started, PID: -, Last Seen: never
- `Company_Handbook.md`: All 7 required sections with placeholder content and `<!-- Edit this section -->` comments
- `Business_Goals.md`: Revenue targets, key metrics, active projects sections with placeholder values

**Tests Required (6+):**

```
test_setup_creates_all_eleven_state_folders
test_setup_creates_attachments_and_internal_dirs
test_setup_creates_dashboard_with_canonical_format
test_setup_creates_system_health_with_all_components
test_setup_creates_company_handbook_with_all_sections
test_setup_creates_business_goals_template
test_setup_creates_vault_gitignore
test_setup_idempotent_does_not_overwrite_existing_files
test_setup_missing_vault_path_raises_error
test_setup_logs_every_action
```

**Acceptance Criteria:**

- [ ] Running script creates complete vault structure
- [ ] Running script twice doesn't overwrite edited templates
- [ ] All template files have correct format
- [ ] Script works on macOS, Linux, Windows (use `pathlib`)
- [ ] All 6+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(setup): automated vault initialization script`

---

### Task 1.12: Test Fixtures and Conftest

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 1.10 (VaultManager), Task 1.9 (LogWriter), Task 1.7 (Task model)
- **Implements:** PLAN Section 9.1, CONSTITUTION Section 4.4

**Description:**

Create shared test fixtures in `conftest.py` and populate the static sample vault for deterministic testing.

**Steps:**

1. Populate `tests/conftest.py` with all shared fixtures from CONSTITUTION Section 4.4
2. Add `sample_vault` fixture (creates full vault structure in `tmp_path`)
3. Add `sample_email_file` fixture (creates test email in Needs_Action)
4. Add `mock_gmail_service` fixture
5. Add `dry_run_env` fixture
6. Add `log_writer` fixture (creates LogWriter pointing to `tmp_path`)
7. Add `vault_manager` fixture (creates VaultManager with `tmp_path` vault)
8. Populate `tests/fixtures/sample_vault/` with static template files:
   - `Dashboard.md`, `SYSTEM_HEALTH.md`
   - `Config/Company_Handbook.md`, `Config/Business_Goals.md`
   - `Needs_Action/EMAIL_test001.md` (sample email)
   - All empty state folders
9. Verify all existing tests still pass

**File:** `tests/conftest.py`, `tests/fixtures/sample_vault/*`

**Acceptance Criteria:**

- [ ] `sample_vault` fixture creates all 11 folders + config files
- [ ] `sample_email_file` fixture creates valid frontmatter file
- [ ] `vault_manager` fixture returns working VaultManager instance
- [ ] `log_writer` fixture returns working LogWriter instance
- [ ] Static sample vault in `tests/fixtures/` matches dynamic fixture structure
- [ ] All previously passing tests still pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `test(fixtures): shared test fixtures and sample vault`

---

### Task 1.13: Health Check Script

- **Status:** [ ]
- **Estimated Time:** 25 minutes
- **Depends On:** Task 1.3 (security), Task 1.10 (VaultManager)
- **Implements:** PLAN Section 4.19, US-02

**Description:**

Create the pre-flight health check script that verifies all prerequisites and configuration.

**Steps:**

1. Create `scripts/health_check.py`
2. Implement individual check functions:
   - `check_python_version()` — >= 3.13
   - `check_uv()` — `uv --version` succeeds
   - `check_claude()` — `claude --version` succeeds
   - `check_vault_path_env()` — `VAULT_PATH` set
   - `check_vault_structure()` — all folders exist
   - `check_dashboard()` — `Dashboard.md` exists
   - `check_handbook()` — `Company_Handbook.md` exists
   - `check_gmail_credentials()` — required env vars set
   - `report_dry_run_status()` — informational
   - `check_disk_space()` — > 1GB free
   - `check_log_writable()` — can write to Logs dir
3. Implement result display with ✅/❌/ℹ️ indicators
4. Return exit code 0 (all pass) or 1 (any fail)
5. Create `tests/unit/test_health_check.py`

**File:** `scripts/health_check.py`

**Tests Required (5+):**

```
test_check_python_version_passes_on_313
test_check_vault_path_missing_fails
test_check_vault_structure_incomplete_fails
test_check_disk_space_sufficient_passes
test_overall_result_reflects_individual_checks
```

**Acceptance Criteria:**

- [ ] Running script produces clear, formatted output
- [ ] Each check reports PASS or FAIL with description
- [ ] Failed checks include remediation instructions
- [ ] Exit code reflects overall result
- [ ] All 5+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(health): pre-flight health check script`

---

### ✅ Phase 1 Gate Checklist

Before proceeding to Phase 2, verify:

- [ ] All 13 Phase 1 tasks completed
- [ ] All unit tests pass: `uv run pytest tests/unit/ -v`
- [ ] Coverage ≥ 50% on Phase 1 modules
- [ ] `uv run ruff check src/ tests/ scripts/` — zero warnings
- [ ] `uv run pyright src/` — zero errors
- [ ] `uv run python scripts/setup_vault.py` creates valid vault
- [ ] `uv run python scripts/health_check.py` runs all checks
- [ ] Git history clean with proper commit messages

---

## Phase 2: Perception

> **Goal:** Build watcher layer detecting external events
> **Estimated Time:** 3-4 hours
> **Dependencies:** Phase 1 complete

---

### Task 2.1: Base Watcher Abstract Class

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Phase 1 complete (VaultManager, LogWriter, exceptions)
- **Implements:** PLAN Section 4.9

**Description:**

Create the abstract base class that all watchers inherit from. Provides the common run loop, error handling, stop mechanism, and system alert creation.

**Steps:**

1. Create `src/ai_employee/watchers/base_watcher.py`
2. Define `BaseWatcher` ABC with:
   - `__init__()` accepting VaultManager, LogWriter, check_interval
   - Abstract method `check_for_updates() -> list[Any]`
   - Abstract method `create_action_file(item: Any) -> Path`
   - Concrete `run()` method with error-handling loop from PLAN Section 4.9
   - Concrete `stop()` method setting `_running = False`
   - `is_running` property
   - `_sleep_interruptible()` helper (checks `_running` during sleep)
   - `_create_system_alert()` helper (writes alert file to `/Needs_Action`)
3. Create `tests/unit/test_base_watcher.py`

**File:** `src/ai_employee/watchers/base_watcher.py`

**Tests Required (7+):**

```
test_base_watcher_cannot_be_instantiated_directly
test_concrete_subclass_can_be_instantiated
test_subclass_must_implement_check_for_updates
test_subclass_must_implement_create_action_file
test_run_loop_calls_check_for_updates_each_cycle
test_run_loop_calls_create_action_file_for_each_item
test_run_loop_catches_transient_error_continues_running
test_run_loop_catches_auth_error_creates_system_alert
test_stop_sets_running_false
test_stop_exits_run_loop_within_one_interval
test_create_system_alert_writes_file_to_needs_action
```

**Acceptance Criteria:**

- [ ] ABC enforces abstract methods
- [ ] Run loop handles `TransientError`, `AuthenticationError`, and generic `Exception`
- [ ] `stop()` causes `run()` to exit gracefully
- [ ] System alerts created with valid frontmatter
- [ ] All 7+ tests pass (using a concrete test subclass)
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(watchers): abstract BaseWatcher with error-handling run loop`

---

### Task 2.2: Gmail Watcher

- **Status:** [ ]
- **Estimated Time:** 60 minutes
- **Depends On:** Task 2.1 (BaseWatcher)
- **Implements:** PLAN Section 4.10, FR-03

**Description:**

Build the Gmail watcher that polls for new unread emails and creates task files in `/Inbox`.

**Steps:**

1. Create `src/ai_employee/watchers/gmail_watcher.py`
2. Implement `GmailWatcher` extending `BaseWatcher`
3. `__init__()`: accepts credentials_path, gmail_query (default `is:unread`), loads processed IDs
4. `_build_gmail_service()`: creates Gmail API client using OAuth2 credentials
5. `check_for_updates()`: polls Gmail API, filters out processed IDs, returns new messages
6. `create_action_file()`: creates `EMAIL_<id>_<date>.md` in `/Inbox` with proper frontmatter
7. `_derive_priority()`: maps Gmail labels to priority levels per PLAN priority table
8. `_load_processed_ids()`: reads from `vault/.internal/gmail_processed_ids.json`
9. `_save_processed_ids()`: writes to `vault/.internal/gmail_processed_ids.json`
10. Handle rate limits with retry decorator
11. Handle auth errors by creating system alert
12. Create `tests/unit/test_gmail_watcher.py`

**File:** `src/ai_employee/watchers/gmail_watcher.py`

**Generated File Format:**

```markdown
---
type: email
created: 2026-01-07T10:30:00Z
status: pending
priority: high
source: gmail_watcher
from: client@example.com
subject: Invoice Request for January
message_id: 18d4a5b2c3e4f567
---

# New Email: Invoice Request for January

**From:** client@example.com
**Subject:** Invoice Request for January
**Received:** 2026-01-07T10:30:00Z

## Content

[email snippet here, first 500 chars]

## Suggested Actions

- [ ] Analyze email content and intent
- [ ] Draft appropriate response
- [ ] Determine if any follow-up tasks are needed
```

**Tests Required (13+):**

```
test_check_for_updates_returns_new_message_list
test_check_for_updates_filters_out_processed_ids
test_check_for_updates_returns_empty_when_no_new_emails
test_create_action_file_writes_to_inbox
test_create_action_file_filename_pattern_correct
test_create_action_file_frontmatter_has_all_required_fields
test_create_action_file_body_has_content_section
test_create_action_file_body_has_suggested_actions
test_derive_priority_important_and_unread_returns_critical
test_derive_priority_important_only_returns_high
test_derive_priority_unread_only_returns_medium
test_derive_priority_no_labels_returns_low
test_processed_ids_saved_after_poll
test_processed_ids_loaded_on_init
test_processed_ids_persist_across_restart
test_handles_rate_limit_retries (mock 429 response)
test_handles_auth_error_creates_alert (mock 401 response)
test_handles_network_timeout_retries (mock timeout)
```

**All Gmail API calls must be mocked using `unittest.mock.patch`**

**Acceptance Criteria:**

- [ ] Gmail API is never called in tests (fully mocked)
- [ ] Created files have valid frontmatter parseable by `parse_frontmatter()`
- [ ] Processed IDs persist in `.internal/gmail_processed_ids.json`
- [ ] Priority derivation matches PLAN specification table
- [ ] Error handling covers rate limits, auth errors, timeouts
- [ ] All 13+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(watchers): Gmail watcher with deduplication and priority`

---

### Task 2.3: Filesystem Watcher

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** Task 2.1 (BaseWatcher)
- **Implements:** PLAN Section 4.11, FR-04

**Description:**

Build the filesystem watcher that monitors a drop folder for new files using event-driven detection.

**Steps:**

1. Create `src/ai_employee/watchers/filesystem_watcher.py`
2. Implement `FilesystemWatcher` extending `BaseWatcher`
3. `__init__()`: accepts drop_folder Path, creates it if missing
4. Override `run()` to use `watchdog.Observer` instead of polling
5. Implement internal `_DropFolderHandler(FileSystemEventHandler)` with `on_created()`
6. `create_action_file()`: creates `FILE_<sanitized_name>_<date>.md` in `/Inbox`
7. `_should_ignore()`: filters hidden files (`.`), temp files (`.tmp`, `.swp`, `.part`, `.crdownload`), directories
8. `_copy_to_staging()`: copies file to `/Inbox/attachments/` preserving original
9. Add 0.5s delay after detection to ensure file write is complete
10. Create `tests/unit/test_filesystem_watcher.py`

**File:** `src/ai_employee/watchers/filesystem_watcher.py`

**Generated File Format:**

```markdown
---
type: file
created: 2026-01-07T14:22:00Z
status: pending
priority: medium
source: filesystem_watcher
original_name: quarterly_report.pdf
original_path: /Users/me/AI_Employee_Drop/quarterly_report.pdf
file_size_bytes: 245760
file_extension: .pdf
---

# New File: quarterly_report.pdf

**File Name:** quarterly_report.pdf
**Size:** 240.0 KB
**Type:** PDF Document (.pdf)
**Dropped At:** 2026-01-07T14:22:00Z

## File Copy

A copy has been saved to: `Inbox/attachments/quarterly_report.pdf`

## Suggested Actions

- [ ] Analyze file content and purpose
- [ ] Determine if any processing is needed
- [ ] Categorize and file appropriately
```

**Tests Required (10+):**

```
test_create_action_file_writes_to_inbox
test_create_action_file_correct_frontmatter_fields
test_create_action_file_sanitized_filename
test_create_action_file_includes_file_metadata
test_should_ignore_hidden_files_returns_true
test_should_ignore_temp_files_returns_true
test_should_ignore_directories_returns_true
test_should_ignore_normal_file_returns_false
test_copy_to_staging_copies_file
test_copy_to_staging_preserves_original
test_creates_drop_folder_if_missing
test_handles_rapid_successive_drops (integration)
test_on_created_triggers_action_file_creation
```

**Acceptance Criteria:**

- [ ] Uses `watchdog` library for event-driven detection (not polling)
- [ ] Ignores hidden and temp files correctly
- [ ] Copies files to staging without moving originals
- [ ] File names are sanitized using `security.sanitize_filename()`
- [ ] Drop folder created on startup if missing
- [ ] All 10+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(watchers): filesystem watcher with event-driven detection`

---

### ✅ Phase 2 Gate Checklist

Before proceeding to Phase 3, verify:

- [ ] All 3 Phase 2 tasks completed
- [ ] Gmail Watcher creates valid files (tested with mocked API)
- [ ] Filesystem Watcher detects drops (tested with `tmp_path`)
- [ ] Both watchers handle errors gracefully
- [ ] Deduplication works for Gmail
- [ ] All unit tests pass
- [ ] Coverage ≥ 55% on all `src/` modules so far
- [ ] `ruff check` and `pyright` pass

---

## Phase 3: Reasoning

> **Goal:** Build Claude Code interface and action handling
> **Estimated Time:** 2-3 hours
> **Dependencies:** Phase 1 complete, Phase 2 recommended

---

### Task 3.1: Prompt Templates

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Phase 1 complete
- **Implements:** PLAN Section 4.15, FR-06

**Description:**

Create the prompt template module with structured templates for each task type.

**Steps:**

1. Create `src/ai_employee/reasoning/prompt_templates.py`
2. Define `EMAIL_TRIAGE_TEMPLATE` constant string with placeholders
3. Define `FILE_ANALYSIS_TEMPLATE` constant string with placeholders
4. Define `SYSTEM_ALERT_TEMPLATE` constant string with placeholders
5. Define `DEFAULT_TEMPLATE` constant string (fallback)
6. Implement `get_prompt_template(task_type: str) -> str`
7. Implement `build_prompt(task_type, task_content, company_handbook, business_goals) -> str`
8. Create `tests/unit/test_prompt_templates.py`

**File:** `src/ai_employee/reasoning/prompt_templates.py`

**Template Contract:**

Each template instructs Claude to output these sections:
- `### Analysis`
- `### Priority Assessment`
- `### Recommended Actions` (numbered with approval/risk metadata)
- `### Approval Requests` (structured items)

**Tests Required (6+):**

```
test_get_prompt_template_email_returns_email_template
test_get_prompt_template_file_returns_file_template
test_get_prompt_template_system_alert_returns_alert_template
test_get_prompt_template_unknown_type_returns_default
test_build_prompt_substitutes_all_placeholders
test_build_prompt_no_unresolved_curly_braces
test_build_prompt_includes_task_content
test_build_prompt_includes_handbook
test_build_prompt_includes_goals
```

**Acceptance Criteria:**

- [ ] Templates are clear, instructive, and produce parseable output from Claude
- [ ] `build_prompt()` replaces all `{placeholders}` with actual content
- [ ] No unresolved `{placeholder}` in the output of `build_prompt()`
- [ ] All 6+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(reasoning): structured prompt templates for all task types`

---

### Task 3.2: Claude Code Interface

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** Task 3.1 (prompt templates), Task 1.10 (VaultManager)
- **Implements:** PLAN Section 4.14, FR-06

**Description:**

Build the wrapper module for invoking Claude Code as a subprocess with structured input/output.

**Steps:**

1. Create `src/ai_employee/reasoning/claude_interface.py`
2. Define `ReasoningResult` dataclass
3. Implement `ClaudeInterface.__init__()` with VaultManager, LogWriter, timeout
4. Implement `is_available()` — runs `claude --version` to check
5. Implement `reason_about_task()` — full pipeline: build prompt → invoke → parse → return result
6. Implement `_build_prompt()` — uses prompt templates + reads handbook + goals from vault
7. Implement `_invoke_claude()` — `subprocess.run` with timeout, captures stdout/stderr
8. Implement `_parse_response()` — extracts plan content and approval request data from Claude output
9. Implement fallback parsing: if structured parsing fails, use raw output as plan
10. Create `tests/unit/test_claude_interface.py`

**File:** `src/ai_employee/reasoning/claude_interface.py`

**Subprocess Invocation:**

```python
subprocess.run(
    ['claude', '-p', prompt, '--output-format', 'text'],
    capture_output=True,
    text=True,
    timeout=self._timeout,
    encoding='utf-8',
)
```

**Response Parsing Strategy:**

1. Split response by `###` headers
2. Extract `Analysis`, `Priority Assessment`, `Recommended Actions`, `Approval Requests` sections
3. Parse `Approval Requests` section for structured data (action type, recipient, risk, etc.)
4. If parsing fails → use entire response as plan content, create one generic approval request

**Tests Required (10+):**

```
test_reason_about_task_returns_reasoning_result
test_reason_about_task_prompt_includes_task_content
test_reason_about_task_prompt_includes_handbook
test_reason_about_task_prompt_includes_goals
test_reason_about_task_logs_invocation
test_invoke_claude_success_returns_stdout
test_invoke_claude_timeout_raises_transient_error
test_invoke_claude_not_found_raises_configuration_error
test_invoke_claude_nonzero_exit_raises_transient_error
test_parse_response_valid_structured_output
test_parse_response_unstructured_uses_fallback
test_parse_response_empty_response_uses_fallback
test_is_available_true_when_claude_installed (mock)
test_is_available_false_when_claude_missing (mock)
```

**All subprocess calls must be mocked — never invoke real Claude in tests**

**Acceptance Criteria:**

- [ ] `subprocess.run` is always mocked in tests
- [ ] Timeout enforced (raises `TransientError` after 300s)
- [ ] `FileNotFoundError` from subprocess raises `ConfigurationError`
- [ ] Response parsing handles both structured and unstructured Claude output
- [ ] Duration tracked and included in `ReasoningResult`
- [ ] All 10+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(reasoning): Claude Code subprocess interface with timeout and fallback parsing`

---

### Task 3.3: Approval Handler

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 1.8 (ApprovalRequest model), Task 1.10 (VaultManager)
- **Implements:** PLAN Section 4.16, FR-07

**Description:**

Build the module that creates properly formatted approval request files in `/Pending_Approval`.

**Steps:**

1. Create `src/ai_employee/actions/approval_handler.py`
2. Implement `ApprovalHandler.__init__()` with VaultManager, LogWriter
3. Implement `create_approval_request()`:
   - Takes action_type, task_file path, plan_file path, details dict
   - Generates filename: `APPROVAL_REQUEST_<type>_<id>_<date>.md`
   - Calculates expiry (created + 24h)
   - Creates `ApprovalRequest` model
   - Generates frontmatter + body
   - Writes file to `/Pending_Approval`
   - Logs creation
   - Returns file path
4. Implement `create_approval_body()` — generates Markdown body with:
   - Proposed action description
   - All parameters/details
   - Reasoning (from Claude)
   - Risk assessment
   - Clear instructions ("Move to /Approved to proceed...")
5. Implement `generate_filename()` — proper naming convention
6. Create `tests/unit/test_approval_handler.py`

**File:** `src/ai_employee/actions/approval_handler.py`

**Tests Required (8+):**

```
test_create_approval_request_creates_file_in_pending_approval
test_create_approval_request_valid_frontmatter
test_create_approval_request_includes_expiry_24h_from_now
test_create_approval_request_references_plan_file
test_create_approval_request_references_task_file
test_create_approval_request_logs_creation
test_create_approval_body_includes_action_description
test_create_approval_body_includes_instructions
test_create_approval_body_includes_risk_assessment
test_generate_filename_correct_pattern
test_generate_filename_sanitizes_identifier
```

**Acceptance Criteria:**

- [ ] Created files match the approval request example from SPECIFICATION Section 6.7
- [ ] Frontmatter has all required fields from SPECIFICATION Section 9.2
- [ ] Body includes clear approve/reject instructions
- [ ] Expiry is correctly calculated as UTC timestamp
- [ ] All 8+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(actions): approval handler creating structured request files`

---

### Task 3.4: Action Executor (Bronze)

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 1.8 (ApprovalRequest model), Task 1.10 (VaultManager)
- **Implements:** PLAN Section 4.17, FR-05.4

**Description:**

Build the Bronze tier action executor that logs approvals and moves files to Done without executing real actions.

**Steps:**

1. Create `src/ai_employee/actions/action_executor.py`
2. Implement `ActionExecutor.__init__()` with VaultManager, LogWriter
3. Implement `execute()`:
   - Read approval file content and parse frontmatter
   - Move file from `/Approved` to `/In_Progress`
   - Log the approved action (what WOULD be executed)
   - Call `_execute_action()` (returns True in Bronze)
   - Move file from `/In_Progress` to `/Done`
   - Log completion
   - Return success boolean
4. Implement `_execute_action()`:
   - Bronze: log "[DRY EXECUTION] Would execute: {action_type}" and return True
   - Designed as extension point for Silver tier MCP integration
5. Handle errors: if execution fails, file stays in `/In_Progress` with error status
6. Create `tests/unit/test_action_executor.py`

**File:** `src/ai_employee/actions/action_executor.py`

**Tests Required (5+):**

```
test_execute_moves_approved_to_in_progress
test_execute_moves_in_progress_to_done
test_execute_logs_approved_action
test_execute_logs_completion
test_execute_bronze_no_real_execution
test_execute_returns_true_on_success
test_execute_invalid_file_returns_false
test_execute_error_leaves_file_in_in_progress
```

**Acceptance Criteria:**

- [ ] File traverses `/Approved` → `/In_Progress` → `/Done`
- [ ] Each transition is logged
- [ ] No real external actions execute (Bronze tier)
- [ ] Extension point exists for Silver tier override
- [ ] All 5+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(actions): Bronze tier action executor with dry execution`

---

### Task 3.5: Claude Project Files

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Tasks 3.1-3.4
- **Implements:** PLAN Sections 4.20, 4.21

**Description:**

Create the CLAUDE.md and SKILLS.md files that provide context and capabilities to Claude Code.

**Steps:**

1. Create `claude/CLAUDE.md` with content from PLAN Section 4.20
2. Populate with actual vault path placeholder and project context
3. Include coding standards summary pointing to CONSTITUTION.md
4. Include common commands
5. Create `claude/SKILLS.md` with Bronze tier skills from PLAN Section 4.21:
   - `email_triage`
   - `file_analysis`
   - `plan_generation`
   - `approval_creation`
6. Each skill includes: trigger, input, output, constraints

**Files:** `claude/CLAUDE.md`, `claude/SKILLS.md`

**Acceptance Criteria:**

- [ ] `CLAUDE.md` clearly describes the AI's role and constraints
- [ ] `CLAUDE.md` includes coding standards reference
- [ ] `SKILLS.md` defines all 4 Bronze tier skills
- [ ] Each skill has: name, trigger, input, output, constraints
- [ ] No placeholder text left unresolved
- [ ] Committed: `docs(claude): CLAUDE.md project context and SKILLS.md agent skills`

---

### ✅ Phase 3 Gate Checklist

Before proceeding to Phase 4, verify:

- [ ] All 5 Phase 3 tasks completed
- [ ] Claude interface builds correct prompts (mocked tests)
- [ ] Claude interface handles timeout and unavailability
- [ ] Response parsing works for structured and unstructured output
- [ ] Approval handler creates properly formatted files
- [ ] Action executor moves files through pipeline
- [ ] All unit tests pass
- [ ] Coverage ≥ 60% on all `src/` modules
- [ ] `ruff check` and `pyright` pass

---

## Phase 4: Orchestration

> **Goal:** Build central coordinator wiring everything together
> **Estimated Time:** 3-4 hours
> **Dependencies:** Phase 1, 2, 3 complete

---

### Task 4.1: Orchestrator Core Loop

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** All Phase 1-3 modules
- **Implements:** PLAN Section 4.12 (core loop, singleton, cycle steps), FR-05

**Description:**

Build the orchestrator's core run loop, singleton enforcement, and the individual processing step methods (without dashboard generation, which is Task 4.2).

**Steps:**

1. Create `src/ai_employee/orchestrator/orchestrator.py`
2. Implement `Orchestrator.__init__()` with all dependencies (VaultManager, LogWriter, ClaudeInterface, ApprovalHandler, ActionExecutor, config params)
3. Implement singleton lock: `_acquire_lock()`, `_release_lock()` using PID-based lock file
4. Implement `run()` — main loop calling `run_single_cycle()` at scan_interval
5. Implement `run_single_cycle()` — calls all processing steps in order
6. Implement `stop()` — sets `_running = False`
7. Implement `_process_inbox()`:
   - Scan `/Inbox` for `.md` files
   - Move each to `/Needs_Action` (up to `max_items_per_cycle`)
   - Return count of items processed
8. Implement `_process_needs_action()`:
   - Scan `/Needs_Action` for files
   - For each: read content, invoke `ClaudeInterface.reason_about_task()`
   - Write plan to `/Plans`, create approval requests via ApprovalHandler
   - Move original task file to `/Plans` (associated with the plan)
   - Return count processed
9. Implement `_process_approved()`:
   - Scan `/Approved` for files
   - For each: call `ActionExecutor.execute()`
   - Return count processed
10. Implement `_check_expired_approvals()`:
    - Scan `/Pending_Approval` for files
    - Parse frontmatter, check `expires` field against current time
    - Move expired files to `/Rejected` with `reason: expired`
    - Return count expired
11. Implement `_recover_in_progress()`:
    - Scan `/In_Progress` on startup
    - Re-process any orphaned files (move back to `/Needs_Action` or to `/Done` based on state)
    - Return count recovered
12. Create `tests/unit/test_orchestrator.py`

**File:** `src/ai_employee/orchestrator/orchestrator.py`

**Tests Required (15+):**

```
test_process_inbox_moves_files_to_needs_action
test_process_inbox_respects_max_items_per_cycle
test_process_inbox_processes_by_priority_order
test_process_inbox_empty_inbox_returns_zero
test_process_inbox_logs_each_move
test_process_needs_action_triggers_claude_reasoning
test_process_needs_action_creates_plan_file
test_process_needs_action_creates_approval_requests
test_process_needs_action_handles_claude_failure_gracefully
test_process_needs_action_skips_file_on_error_continues_others
test_process_approved_calls_action_executor
test_process_approved_logs_completion
test_process_approved_empty_returns_zero
test_check_expired_approvals_moves_expired_to_rejected
test_check_expired_approvals_sets_reason_expired
test_check_expired_approvals_ignores_fresh_items
test_recover_in_progress_handles_orphaned_files
test_recover_in_progress_empty_returns_zero
test_run_single_cycle_calls_all_steps_in_order
test_acquire_lock_succeeds_when_no_other_instance
test_acquire_lock_fails_when_another_instance_running
test_acquire_lock_handles_stale_lock_file
test_release_lock_removes_lock_file
test_stop_causes_run_to_exit
```

**Acceptance Criteria:**

- [ ] `run_single_cycle()` processes all folders in correct order
- [ ] Singleton lock prevents multiple orchestrator instances
- [ ] Stale lock files (dead PID) are handled correctly
- [ ] Each step handles errors without stopping the whole cycle
- [ ] Expired approvals correctly moved to `/Rejected`
- [ ] Orphaned `/In_Progress` files recovered on startup
- [ ] All 15+ tests pass (Claude interface mocked)
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(orchestrator): core processing loop with state machine management`

---

### Task 4.2: Dashboard Generation

- **Status:** [ ]
- **Estimated Time:** 40 minutes
- **Depends On:** Task 4.1 (Orchestrator core)
- **Implements:** PLAN Section 4.12 (dashboard generation), FR-08

**Description:**

Add dashboard generation capability to the orchestrator, producing a formatted `Dashboard.md` from current vault state.

**Steps:**

1. Add to `src/ai_employee/orchestrator/orchestrator.py`:
2. Implement `_refresh_dashboard()` — calls `_generate_dashboard_content()` and writes via VaultManager
3. Implement `_generate_dashboard_content()` — builds complete Dashboard.md string
4. Implement `_get_component_statuses()` — reads SYSTEM_HEALTH.md to get component status
5. Implement `_get_pending_summary()` — scans `/Needs_Action`, returns list of summaries
6. Implement `_get_approval_summary()` — scans `/Pending_Approval`, returns list of summaries
7. Implement `_get_recent_activity()` — reads last 20 entries from today's log file
8. Implement `_get_quick_stats()` — counts files in each folder
9. Integrate dashboard refresh into `run()` loop on separate timer (every 5 min)
10. Mask email addresses in dashboard output
11. Add to `tests/unit/test_orchestrator.py` (or create `tests/unit/test_dashboard.py`)

**Dashboard Output Format:** Must match CONSTITUTION Section 5.2 exactly.

**Tests Required (8+):**

```
test_generate_dashboard_content_valid_markdown
test_generate_dashboard_content_includes_system_status_section
test_generate_dashboard_content_includes_pending_actions
test_generate_dashboard_content_includes_approval_summary
test_generate_dashboard_content_includes_recent_activity
test_generate_dashboard_content_includes_quick_stats
test_generate_dashboard_content_includes_last_updated_timestamp
test_generate_dashboard_content_masks_email_addresses
test_get_quick_stats_accurate_counts
test_get_pending_summary_reads_frontmatter
test_refresh_dashboard_writes_to_vault
test_dashboard_generation_under_5_seconds (with 100 files)
```

**Acceptance Criteria:**

- [ ] Generated Dashboard.md matches canonical format from CONSTITUTION Section 5.2
- [ ] Status emoji used correctly (🟢/🟡/🔴/⚪)
- [ ] Email addresses masked in all sections
- [ ] "Last updated" timestamp is accurate
- [ ] Quick stats match actual file counts
- [ ] Dashboard refreshes on its own timer (separate from scan interval)
- [ ] All 8+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(orchestrator): auto-generated Dashboard.md from vault state`

---

### ✅ Phase 4 Gate Checklist

Before proceeding to Phase 5, verify:

- [ ] Both Phase 4 tasks completed
- [ ] Orchestrator processes full pipeline: Inbox → Needs_Action → Plans → Pending_Approval → Approved → Done
- [ ] Dashboard generation produces valid, accurate Markdown
- [ ] Singleton lock works correctly
- [ ] Expired approvals handled
- [ ] Crash recovery (In_Progress orphans) works
- [ ] All unit tests pass
- [ ] Coverage ≥ 65% on all `src/` modules
- [ ] `ruff check` and `pyright` pass

---

## Phase 5: Reliability

> **Goal:** Build watchdog, ensure crash recovery, harden error paths
> **Estimated Time:** 2-3 hours
> **Dependencies:** Phase 1-4 complete

---

### Task 5.1: Watchdog Process Monitor

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** Phase 4 complete
- **Implements:** PLAN Section 4.13, FR-09

**Description:**

Build the watchdog process that monitors system components, restarts crashed processes, and maintains SYSTEM_HEALTH.md.

**Steps:**

1. Create `src/ai_employee/orchestrator/watchdog.py`
2. Define `ProcessInfo` dataclass with: name, pid, status, last_seen, restart_count, last_error, pid_file, start_command
3. Implement `Watchdog.__init__()` with VaultManager, LogWriter, config params
4. Implement `register_process()` — adds a process to monitoring list
5. Implement `run()` — main loop checking processes every `check_interval`
6. Implement `stop()` — graceful shutdown
7. Implement `check_all()` — checks all registered processes, returns status dict
8. Implement `_is_process_running(pid)` — cross-platform PID check using `os.kill(pid, 0)`
9. Implement `_restart_process()` — restart crashed process, enforce max restarts per window
10. Implement `_prune_restart_history()` — reset restart count after window passes
11. Implement `_create_system_alert()` — write critical alert to `/Needs_Action` when max restarts exceeded
12. Implement `_update_system_health()` — write/update SYSTEM_HEALTH.md with current status
13. Create `tests/unit/test_watchdog.py`

**File:** `src/ai_employee/orchestrator/watchdog.py`

**SYSTEM_HEALTH.md Format:**

```markdown
# System Health

> Last checked: 2026-01-07T10:30:00Z

| Component        | Status     | PID   | Last Seen            | Restarts (10m) |
|------------------|------------|-------|----------------------|----------------|
| Gmail Watcher    | 🟢 Running | 12345 | 2026-01-07T10:30:00Z | 0              |
| File Watcher     | 🟢 Running | 12346 | 2026-01-07T10:29:55Z | 0              |
| Orchestrator     | 🟢 Running | 12347 | 2026-01-07T10:30:00Z | 0              |

## Recent Events
- [10:30:00] All components healthy
```

**Tests Required (10+):**

```
test_register_process_adds_to_tracking
test_is_process_running_true_for_current_process
test_is_process_running_false_for_dead_pid
test_is_process_running_handles_permission_error
test_check_all_returns_status_for_each_process
test_check_all_detects_crashed_process
test_restart_process_starts_new_subprocess
test_restart_process_updates_pid_and_status
test_restart_process_increments_restart_count
test_restart_process_returns_false_when_max_exceeded
test_restart_process_creates_alert_on_max_exceeded
test_prune_restart_history_resets_after_window
test_update_system_health_writes_correct_format
test_update_system_health_includes_all_components
test_update_system_health_correct_status_emoji
```

**Acceptance Criteria:**

- [ ] Detects crashed processes via PID checking
- [ ] Restarts up to `max_restarts` within `restart_window`
- [ ] Creates critical system alert when max restarts exceeded
- [ ] SYSTEM_HEALTH.md accurately reflects system state
- [ ] Cross-platform PID checking (Unix `os.kill`, Windows fallback)
- [ ] All 10+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(watchdog): process health monitor with auto-restart`

---

### Task 5.2: Error Recovery Hardening

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 5.1, Task 4.1
- **Implements:** PLAN Section 8.3, SPECIFICATION NFR-01 through NFR-03

**Description:**

Review and harden all error paths across the system. Ensure every component handles failures gracefully according to the failure mode analysis.

**Steps:**

1. Review `VaultManager.move_task()` — ensure atomic write pattern handles all edge cases:
   - Source file doesn't exist → `VaultError`
   - Destination folder doesn't exist → create it, retry
   - Temp file cleanup on failure
   - Permission denied → `VaultError` with clear message
2. Review `GmailWatcher.check_for_updates()` — ensure all API error codes handled:
   - 429 (rate limit) → `TransientError`
   - 401 (auth) → `AuthenticationError`
   - 500+ (server error) → `TransientError`
   - Network timeout → `TransientError`
3. Review `ClaudeInterface._invoke_claude()` — ensure:
   - Timeout → `TransientError`
   - Not found → `ConfigurationError`
   - Non-zero exit → `TransientError` with stderr
   - Empty output → `ResponseParseError` handled by fallback
4. Review Orchestrator `run_single_cycle()` — ensure:
   - Error in one step doesn't stop other steps
   - Error in one file doesn't stop other files in same step
   - All errors logged with full context
5. Add missing error handling tests
6. Verify no bare `except:` clauses exist: `grep -rn "except:" src/`
7. Verify no `print()` in production code: `grep -rn "print(" src/ai_employee/`

**Tests Required (5+ new tests):**

```
test_vault_move_task_source_missing_raises_vault_error
test_vault_move_task_cleans_temp_on_failure
test_orchestrator_cycle_continues_after_step_error
test_orchestrator_processes_next_file_after_single_file_error
test_system_no_bare_except_clauses (meta-test scanning source)
```

**Acceptance Criteria:**

- [ ] Zero bare `except:` clauses in entire codebase
- [ ] Zero `print()` statements in `src/ai_employee/`
- [ ] Every error path is tested
- [ ] Atomic write cleanup works (no orphaned `.tmp` files)
- [ ] Orchestrator never stops due to a single-file error
- [ ] All tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `fix(reliability): harden error paths and recovery logic`

---

### Task 5.3: Shutdown State Preservation

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** Task 4.1 (Orchestrator), Task 5.1 (Watchdog)
- **Implements:** PLAN Section 12.4, CONSTITUTION Section 6.3

**Description:**

Implement graceful shutdown that preserves system state for clean restart.

**Steps:**

1. Add signal handler registration to entry point (`__main__.py` placeholder or orchestrator)
2. Implement `SHUTDOWN_STATE.md` generation on shutdown:
   - Timestamp
   - Reason (signal received, manual stop, error)
   - Item counts in each folder
   - Components that were running
   - Any in-flight operations
3. Update `SYSTEM_HEALTH.md` on shutdown (all components → ⚪ Not Started)
4. Log shutdown event to `/Logs`
5. Ensure all threads/processes receive stop signal
6. Ensure `_running` flags checked at interruptible points (sleep loops)
7. Create `tests/unit/test_shutdown.py`

**SHUTDOWN_STATE.md Format:**

```markdown
# Shutdown State

> Shutdown at: 2026-01-07T18:00:00Z
> Reason: SIGINT received

## Queue Status

| Folder             | Items |
|--------------------|-------|
| Inbox              | 2     |
| Needs_Action       | 0     |
| Plans              | 1     |
| Pending_Approval   | 3     |
| Approved           | 0     |
| In_Progress        | 0     |
| Done               | 45    |

## Components

| Component        | Was Running | PID   |
|------------------|-------------|-------|
| Gmail Watcher    | Yes         | 12345 |
| File Watcher     | Yes         | 12346 |
| Orchestrator     | Yes         | 12347 |
```

**Tests Required (4+):**

```
test_shutdown_creates_shutdown_state_file
test_shutdown_state_includes_folder_counts
test_shutdown_state_includes_component_status
test_shutdown_updates_system_health_to_not_started
test_shutdown_logs_event
```

**Acceptance Criteria:**

- [ ] `SHUTDOWN_STATE.md` created on every graceful shutdown
- [ ] File includes accurate folder counts and component status
- [ ] `SYSTEM_HEALTH.md` updated to show all components stopped
- [ ] Shutdown logged to `/Logs`
- [ ] All 4+ tests pass
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(shutdown): graceful shutdown with state preservation`

---

### ✅ Phase 5 Gate Checklist

Before proceeding to Phase 6, verify:

- [ ] All 3 Phase 5 tasks completed
- [ ] Watchdog detects and restarts crashed processes
- [ ] Max restart limit enforced with system alerts
- [ ] SYSTEM_HEALTH.md accurate
- [ ] All error paths tested
- [ ] No bare `except:` or `print()` in source
- [ ] Graceful shutdown preserves state
- [ ] All unit tests pass
- [ ] Coverage ≥ 70%
- [ ] `ruff check` and `pyright` pass

---

## Phase 6: Integration and Polish

> **Goal:** Wire everything together, create entry point, final testing, documentation
> **Estimated Time:** 2-3 hours
> **Dependencies:** Phase 1-5 complete

---

### Task 6.1: System Entry Point

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** All Phase 1-5 modules
- **Implements:** PLAN Section 5.6, PLAN Section 12.3

**Description:**

Create the main entry point that initializes all components and starts the system.

**Steps:**

1. Create `src/ai_employee/__main__.py`
2. Implement `main()` function following startup sequence from PLAN Section 12.3:
   - Load environment variables (dotenv)
   - Setup logging
   - Validate vault path
   - Create VaultManager, validate/create structure
   - Validate config files exist
   - Check Claude Code availability (warn if missing, don't fail)
   - Initialize all components: LogWriter, GmailWatcher, FilesystemWatcher, ClaudeInterface, ApprovalHandler, ActionExecutor, Orchestrator
   - Register signal handlers (SIGTERM, SIGINT)
   - Start component threads
   - Enter watchdog monitoring loop
   - Handle shutdown
3. Implement thread-based process management (threading.Thread for each component, daemon=True)
4. Implement signal handler for graceful shutdown
5. Add `[project.scripts]` entry in `pyproject.toml`: `ai-employee = "ai_employee.__main__:main"`
6. Create minimal test

**File:** `src/ai_employee/__main__.py`

**Startup Output:**

```
2026-01-07 10:00:00 | INFO     | ai_employee          | Starting Personal AI Employee v0.1.0
2026-01-07 10:00:00 | INFO     | ai_employee          | Vault: /Users/me/vault
2026-01-07 10:00:00 | INFO     | ai_employee          | DRY_RUN: true (safe mode)
2026-01-07 10:00:00 | INFO     | ai_employee          | Validating vault structure... OK
2026-01-07 10:00:00 | INFO     | ai_employee          | Validating configuration... OK
2026-01-07 10:00:00 | INFO     | ai_employee          | Claude Code: available
2026-01-07 10:00:01 | INFO     | gmail_watcher        | Starting GmailWatcher (interval: 120s)
2026-01-07 10:00:01 | INFO     | filesystem_watcher   | Starting FilesystemWatcher (folder: ~/AI_Employee_Drop)
2026-01-07 10:00:01 | INFO     | orchestrator         | Starting Orchestrator (scan: 10s, dashboard: 300s)
2026-01-07 10:00:01 | INFO     | watchdog             | Starting Watchdog (check: 60s)
2026-01-07 10:00:01 | INFO     | ai_employee          | All components started. Press Ctrl+C to stop.
```

**Tests Required (3+):**

```
test_main_validates_vault_path
test_main_exits_on_missing_vault
test_main_registers_signal_handlers
```

**Acceptance Criteria:**

- [ ] `uv run python -m ai_employee` starts the system
- [ ] All components initialize in correct order
- [ ] Clear startup log messages
- [ ] SIGINT (Ctrl+C) triggers graceful shutdown
- [ ] System exits cleanly with code 0
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `feat(main): system entry point with startup and shutdown`

---

### Task 6.2: Integration Tests

- **Status:** [ ]
- **Estimated Time:** 45 minutes
- **Depends On:** Task 6.1 (entry point), all previous tasks
- **Implements:** PLAN Section 9.3, SPECIFICATION Section 10

**Description:**

Write end-to-end integration tests that verify complete workflows through the system.

**Steps:**

1. Create `tests/integration/test_email_lifecycle.py`
2. Create `tests/integration/test_file_lifecycle.py`
3. Create `tests/integration/test_approval_workflow.py`
4. Each test creates a temporary vault, initializes components with mocked external services, and verifies the complete flow

**Test: Email Full Lifecycle**

```
GIVEN   a sample vault with all components initialized (Claude mocked)
WHEN    gmail_watcher.create_action_file() is called with mock email data
THEN    file appears in /Inbox
AND     orchestrator._process_inbox() moves it to /Needs_Action
AND     orchestrator._process_needs_action() creates Plan + Approval
AND     simulated human approval (move to /Approved)
AND     orchestrator._process_approved() moves through /In_Progress → /Done
AND     all transitions logged in /Logs
AND     Dashboard reflects completion
```

**Test: File Drop Lifecycle**

```
GIVEN   a sample vault with filesystem watcher initialized
WHEN    a file is created in the drop folder
THEN    task file appears in /Inbox
AND     full pipeline processes it to /Done
```

**Test: Approval Expiry**

```
GIVEN   an approval request with expired timestamp in /Pending_Approval
WHEN    orchestrator._check_expired_approvals() runs
THEN    file moves to /Rejected with reason: expired
AND     Dashboard no longer shows it as pending
```

**Test: Crash Recovery**

```
GIVEN   a file exists in /In_Progress (simulating previous crash)
WHEN    orchestrator._recover_in_progress() runs on startup
THEN    orphaned file is handled (moved back or processed)
AND     recovery is logged
```

**Tests Required (4 scenarios, 15+ assertions total):**

```
test_email_full_lifecycle_inbox_to_done
test_file_drop_lifecycle_inbox_to_done
test_approval_expiry_moves_to_rejected
test_crash_recovery_handles_orphaned_files
test_dashboard_reflects_accurate_state_after_lifecycle
```

**Acceptance Criteria:**

- [ ] All 4 integration scenarios pass
- [ ] Each scenario verifies complete pipeline
- [ ] External services (Gmail API, Claude) are mocked
- [ ] Logs are generated and verifiable
- [ ] Dashboard.md is accurate after each scenario
- [ ] Tests use `tmp_path` for vault (no side effects)
- [ ] `ruff check` and `pyright` pass
- [ ] Committed: `test(integration): end-to-end lifecycle tests`

---

### Task 6.3: Coverage and Quality Audit

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** Task 6.2 (integration tests)
- **Implements:** CONSTITUTION Section 4.1, Bronze Gate

**Description:**

Run complete quality audit and close any coverage gaps.

**Steps:**

1. Run full test suite: `uv run pytest --cov --cov-report=html`
2. Review coverage report — identify modules below 70%
3. Write additional tests for uncovered lines/branches
4. Run full linting: `uv run ruff check src/ tests/ scripts/`
5. Fix any remaining ruff warnings
6. Run type checking: `uv run pyright src/`
7. Fix any remaining type errors
8. Verify no bare `except:` clauses: `grep -rn "except:" src/`
9. Verify no `print()` in production code: `grep -rn "print(" src/ai_employee/`
10. Verify all public functions have docstrings
11. Verify all functions have type hints
12. Generate final coverage report

**Quality Targets:**

| Check | Target | Command |
|-------|--------|---------|
| Test coverage | ≥ 70% | `uv run pytest --cov --cov-fail-under=70` |
| Linting | 0 warnings | `uv run ruff check src/ tests/ scripts/` |
| Formatting | 0 changes | `uv run ruff format --check src/ tests/ scripts/` |
| Type checking | 0 errors | `uv run pyright src/` |
| Bare except | 0 found | `grep -rn "except:" src/` |
| Print statements | 0 found | `grep -rn "print(" src/ai_employee/` |

**Acceptance Criteria:**

- [ ] ≥ 70% test coverage achieved
- [ ] Zero ruff warnings
- [ ] Zero pyright errors
- [ ] Zero bare `except:` clauses
- [ ] Zero `print()` in production code
- [ ] All public functions have docstrings
- [ ] All functions have type hints
- [ ] Committed: `chore(quality): coverage and quality audit — Bronze gate`

---

### Task 6.4: README and Documentation

- **Status:** [ ]
- **Estimated Time:** 30 minutes
- **Depends On:** All previous tasks
- **Implements:** PLAN Section 14 (Documentation checklist)

**Description:**

Write comprehensive README.md and finalize all documentation.

**Steps:**

1. Write `README.md` with:
   - Project overview (what it is, what it does)
   - Architecture diagram (ASCII from hackathon doc or simplified)
   - Prerequisites (Python 3.13+, UV, Claude Code, Obsidian)
   - Quick Start guide (step-by-step setup)
   - Configuration guide (`.env` setup, `Company_Handbook.md` customization)
   - Usage guide (starting, stopping, approving actions, reading dashboard)
   - Development guide (running tests, code standards)
   - Project structure overview
   - Current tier status (Bronze — what's done, what's next)
   - Troubleshooting FAQ
2. Update `claude/CLAUDE.md` with current project state
3. Verify all `docs/spec/` files are current
4. Verify `.env.example` is complete and documented
5. Add license file if applicable

**File:** `README.md`

**README Structure:**

```markdown
# Personal AI Employee 🤖

> Your life and business on autopilot.
> Local-first, agent-driven, human-in-the-loop.

## What is This?
## Architecture
## Prerequisites
## Quick Start
  ### 1. Clone and Install
  ### 2. Configure Credentials
  ### 3. Initialize Vault
  ### 4. Verify Setup
  ### 5. Start the System
  ### 6. Using the System
## Configuration
  ### Environment Variables
  ### Company Handbook
  ### Business Goals
## How It Works
  ### File Lifecycle
  ### Approval Workflow
  ### Dashboard
## Development
  ### Running Tests
  ### Code Standards
  ### Project Structure
## Current Status (Bronze Tier)
## Troubleshooting
## License
```

**Acceptance Criteria:**

- [ ] README enables a new user to set up and run the system
- [ ] Architecture section provides clear system understanding
- [ ] Quick Start is step-by-step and complete
- [ ] Configuration section covers all `.env` variables
- [ ] Development section includes test commands
- [ ] Project structure matches actual directory layout
- [ ] No broken references or placeholder text
- [ ] Committed: `docs(readme): comprehensive setup and usage documentation`

---

### Task 6.5: Final Integration Smoke Test

- **Status:** [ ]
- **Estimated Time:** 20 minutes
- **Depends On:** All previous tasks
- **Implements:** SPECIFICATION Section 10 (Acceptance Criteria)

**Description:**

Perform a manual end-to-end smoke test of the complete system to verify the Bronze tier acceptance criteria.

**Steps:**

1. Set up a fresh vault: `uv run python scripts/setup_vault.py`
2. Run health check: `uv run python scripts/health_check.py`
3. Start the system: `uv run python -m ai_employee`
4. Verify Dashboard.md shows all components active (or appropriately degraded if Gmail creds not configured)
5. Drop a test file into the drop folder
6. Wait for filesystem watcher to detect it
7. Observe file appear in `/Inbox`, then `/Needs_Action`
8. If Claude is available: observe Plan and Approval files generated
9. If Claude unavailable: verify file stays in `/Needs_Action` with error logged
10. Manually move an approval file to `/Approved`
11. Observe it move through `/In_Progress` → `/Done`
12. Check Dashboard.md reflects the completion
13. Check `/Logs` for structured entries
14. Send SIGINT (Ctrl+C) — verify graceful shutdown
15. Verify `SHUTDOWN_STATE.md` created
16. Restart system — verify recovery of any in-progress items
17. Document any issues found

**Acceptance Criteria:**

- [ ] System starts without errors
- [ ] Filesystem watcher detects file drops
- [ ] Orchestrator processes files through pipeline
- [ ] Dashboard shows accurate state
- [ ] Logs contain structured entries
- [ ] Graceful shutdown works
- [ ] Restart recovers state
- [ ] All issues documented and either fixed or logged as known limitations
- [ ] Committed: `chore(release): Bronze tier v0.1.0 smoke test passed`

---

### ✅ Phase 6 Gate Checklist (= Bronze Tier Complete) ✅

This is the final gate. When all items pass, Bronze tier is done.

**Functionality:**

- [x] `uv run python scripts/setup_vault.py` creates valid vault
- [x] `uv run python scripts/health_check.py` passes all checks
- [x] `uv run python -m ai_employee` starts all components
- [x] Gmail Watcher creates files in `/Inbox` for new emails (tested with mock)
- [x] Filesystem Watcher creates files for dropped files
- [x] Orchestrator processes Inbox → Needs_Action → Plans → Pending_Approval pipeline
- [x] Human can approve by moving file to `/Approved`
- [x] Approved files move through `/In_Progress` → `/Done`
- [x] Stale approvals expire after 24h → `/Rejected`
- [x] Dashboard.md shows accurate system state
- [x] SYSTEM_HEALTH.md shows component status
- [x] Crash recovery works (orphaned `/In_Progress` files)
- [x] Graceful shutdown preserves state

**Quality:**

- [x] `uv run pytest` — all tests pass (160+ tests)
- [x] `uv run pytest --cov` — ≥ 70% coverage
- [x] `uv run ruff check src/ tests/ scripts/` — zero warnings
- [x] `uv run ruff format --check src/ tests/ scripts/` — zero reformats
- [x] `uv run pyright src/` — zero errors

**Documentation:**

- [x] README.md complete with setup, usage, architecture
- [x] claude/CLAUDE.md current
- [x] claude/SKILLS.md with 4 Bronze skills
- [x] .env.example complete
- [x] docs/spec/ files current

**Security:**

- [x] `.env` in `.gitignore`
- [x] No secrets in version control
- [x] DRY_RUN=true by default
- [x] All inputs sanitized
- [x] Sensitive data masked in logs and Dashboard

---

## Summary

### Task Count by Phase

| Phase | Tasks | Estimated Hours |
|-------|-------|----------------|
| Phase 1: Foundation | 13 tasks | 3-4 hours |
| Phase 2: Perception | 3 tasks | 3-4 hours |
| Phase 3: Reasoning | 5 tasks | 2-3 hours |
| Phase 4: Orchestration | 2 tasks | 3-4 hours |
| Phase 5: Reliability | 3 tasks | 2-3 hours |
| Phase 6: Integration | 5 tasks | 2-3 hours |
| **Total** | **31 tasks** | **15-21 hours** |

### Test Count by Phase

| Phase | Unit Tests | Integration Tests | Total |
|-------|-----------|------------------|-------|
| Phase 1 | ~100 | 0 | ~100 |
| Phase 2 | ~30 | 2 | ~32 |
| Phase 3 | ~30 | 0 | ~30 |
| Phase 4 | ~23 | 0 | ~23 |
| Phase 5 | ~19 | 0 | ~19 |
| Phase 6 | ~8 | 15+ | ~23 |
| **Total** | **~210** | **~17** | **~227** |

### Critical Path

```
1.1 → 1.2 → 1.3 ─→ 1.9 ─→ 1.10 ─→ 2.1 ─→ 2.2 ─→ 4.1 ─→ 5.1 ─→ 6.1 ─→ 6.5
                ↗               ↗         ↗         ↗
        1.4 ──┘         1.6 ──┘   2.3 ──┘   3.2 ──┘
        1.5 ──→ 1.7                3.1 ──→ 3.3
                1.8                         3.4
```

The critical path runs through: scaffolding → exceptions → security → logging → vault manager → base watcher → gmail watcher → orchestrator → watchdog → entry point → smoke test.

---

*This task list is the actionable derivative of PLAN.md. For architectural rationale, see PLAN.md. For requirements, see SPECIFICATION.md. For coding standards, see CONSTITUTION.md.*

---

## Phase 7: External Connectivity (MCP) — Silver Tier ✅

> **Goal:** Enable real-world actions (LinkedIn, Email) and scheduling.
> **Status:** Complete
> **Context:** Builds on Bronze Tier. Uses iFlow CLI for reasoning.

### Task 7.1: MCP Client Core ✅

- **Status:** [x] Complete
- **File:** `src/ai_employee/mcp/client.py`
- **Goal:** Generic client to communicate with local MCP servers (stdio).
- **Features:**
  - `start_server(command)`: Launch MCP server subprocess.
  - `call_tool(server_name, tool_name, args)`: Execute tool.
  - Error handling for timeouts and crashes.

### Task 7.2: Email MCP Server Integration ✅

- **Status:** [x] Complete
- **File:** `src/ai_employee/mcp/servers/email_server.py`
- **Goal:** Wrap SMTP/Gmail API into an MCP-compatible server.
- **Features:**
  - Tool: `send_email(to, subject, body)`
  - Uses `GMAIL_ENABLED` env var.
  - Integration: Connect `ActionExecutor` to use this MCP instead of dry-run logging.

### Task 7.3: LinkedIn Integration (Watcher + Action) ✅

- **Status:** [x] Complete
- **File:** `src/ai_employee/watchers/linkedin_watcher.py`
- **File:** `src/ai_employee/mcp/servers/linkedin_server.py`
- **Goal:** Monitor for messages/comments and enable posting.
- **Features:**
  - Watcher: Polls (mocked/API) for new interactions → creates `/Inbox` tasks.
  - Server: Tool `post_update(content)` for marketing.

---

## Phase 8: Scheduling & Automation — Silver Tier ✅

> **Goal:** Cron-like capability to trigger tasks automatically.
> **Status:** Complete

### Task 8.1: Internal Scheduler ✅

- **Status:** [x] Complete
- **File:** `src/ai_employee/orchestrator/scheduler.py`
- **Goal:** Cron-like capability to trigger tasks.
- **Features:**
  - `schedule_task(cron_expression, task_payload)`
  - Persist schedules in `Config/schedules.json` (in vault).
  - Integration: `Orchestrator` checks scheduler every cycle.

### Task 8.2: Recurring "Growth" Task ✅

- **Status:** [x] Complete
- **Goal:** Define a recurring task to post on LinkedIn.
- **Action:**
  - Create default schedule in `Config/schedules.json`: "Every Monday 9am: Draft LinkedIn post about business growth".
  - Orchestrator generates this task automatically.

---

## Phase 9: Silver Polish ✅

> **Goal:** Enhanced action execution and testing.
> **Status:** Complete

### Task 9.1: Enhanced Action Executor ✅

- **Status:** [x] Complete
- **File:** `src/ai_employee/actions/action_executor.py`
- **Goal:** Upgrade from dry-run to real execution.
- **Logic:**
  - If `DRY_RUN=true`: Log only.
  - If `DRY_RUN=false`: Call appropriate MCP tool (Email, LinkedIn).

### Task 9.2: Silver Smoke Test ✅

- **Status:** [x] Complete
- **File:** `tests/integration/test_silver_smoke.py`
- **Goal:** Verify scheduling → generation → execution loop.

---

### ✅ Silver Tier Gate Checklist ✅

**Functionality:**

- [x] MCP Client starts and communicates with servers
- [x] Email MCP Server sends emails (in live mode)
- [x] LinkedIn Watcher creates tasks for new interactions
- [x] LinkedIn Server posts updates (in live mode)
- [x] Scheduler triggers tasks at scheduled times
- [x] Recurring growth task generated automatically
- [x] Action Executor routes to correct MCP server

**Quality:**

- [x] All Silver tests pass
- [x] Coverage maintained ≥ 70%
- [x] Zero ruff warnings
- [x] Zero pyright errors

---

## Phase 10: Browser Infrastructure — Gold Tier 🔜

> **Goal:** Give the AI eyes on the web.
> **Status:** Planned (Next Phase)

### Task 10.1: Browser Safety & Utils

- **Status:** [ ] Not started
- **File:** `src/ai_employee/utils/browser_safety.py`
- **Spec:**
  - `is_safe_url(url)`: Block local IPs (SSRF protection).
  - `clean_html(html)`: Strip scripts/styles, return markdown-ready text.

### Task 10.2: Browser MCP Server

- **Status:** [ ] Not started
- **File:** `src/ai_employee/mcp/servers/browser_server.py`
- **Spec:**
  - `navigate(url)`: Fetch page, return title + simplified text.
  - `search(query)`: Return top 5 search result snippets (mock or DDG Lite).
  - **Constraints:** Use `requests` + `BeautifulSoup` (lightweight) initially.

---

## Phase 11: Reasoning Upgrade (Deep Research) — Gold Tier 🔜

> **Goal:** Teach the AI to "loop" (search -> read -> refine -> answer).
> **Status:** Planned (Next Phase)

### Task 11.1: Research Plan Model

- **Status:** [ ] Not started
- **File:** `src/ai_employee/models/research_plan.py`
- **Spec:**
  - Dataclass `ResearchPlan`: `topic`, `status`, `queries_run`, `pages_visited`, `findings`.
  - Stored as YAML in `/Plans/RESEARCH_*.md`.

### Task 11.2: Research Agent Skill

- **Status:** [ ] Not started
- **File:** `src/ai_employee/reasoning/skills/researcher.py`
- **Spec:**
  - A specialized reasoning loop (separate from main Orchestrator logic).
  - Loop:
    1. Parse `ResearchPlan`.
    2. Decide next action: `search` OR `navigate` OR `finalize`.
    3. Call Browser MCP.
    4. Update `ResearchPlan` with new findings.
    5. Repeat until answer found or max steps reached.

---

## Phase 12: Orchestration & UI — Gold Tier 🔜

> **Goal:** Allow the user to ask for research via a file.
> **Status:** Planned (Next Phase)

### Task 12.1: Research Request Handler

- **Status:** [ ] Not started
- **File:** `src/ai_employee/orchestrator/research_handler.py`
- **Spec:**
  - Detect `REQUEST_research_*.md` in `/Inbox`.
  - Create `RESEARCH_PLAN_*.md` in `/Plans`.
  - Trigger `Research Agent Skill`.

### Task 12.2: Gold Smoke Test

- **Status:** [ ] Not started
- **File:** `tests/integration/test_gold_research.py`
- **Spec:**
  - Create `REQUEST_research_spacex.md`.
  - Verify system searches, visits (mocked) pages, and produces `REPORT_spacex.md`.

---

### 🔜 Gold Tier Gate Checklist

**Functionality:**

- [ ] Browser Safety blocks unsafe URLs
- [ ] Browser MCP navigates and searches
- [ ] Research Plan model stores state
- [ ] Research Agent loops to completion
- [ ] Research Request Handler detects requests
- [ ] Gold smoke test passes

**Quality:**

- [ ] All Gold tests pass
- [ ] Coverage maintained ≥ 70%
- [ ] Zero ruff warnings
- [ ] Zero pyright errors

---

## Summary (All Tiers)

### Task Count by Phase

| Phase | Tasks | Status |
|-------|-------|--------|
| Phase 1: Foundation | 13 tasks | ✅ Complete |
| Phase 2: Perception | 3 tasks | ✅ Complete |
| Phase 3: Reasoning | 5 tasks | ✅ Complete |
| Phase 4: Orchestration | 2 tasks | ✅ Complete |
| Phase 5: Reliability | 3 tasks | ✅ Complete |
| Phase 6: Integration | 5 tasks | ✅ Complete |
| **Bronze Total** | **31 tasks** | **✅ Complete** |
| Phase 7: MCP (Silver) | 3 tasks | ✅ Complete |
| Phase 8: Scheduling (Silver) | 2 tasks | ✅ Complete |
| Phase 9: Polish (Silver) | 2 tasks | ✅ Complete |
| **Silver Total** | **7 tasks** | **✅ Complete** |
| Phase 10: Browser (Gold) | 2 tasks | 🔜 Planned |
| Phase 11: Research (Gold) | 2 tasks | 🔜 Planned |
| Phase 12: UI (Gold) | 2 tasks | 🔜 Planned |
| **Gold Total** | **6 tasks** | **🔜 Planned** |
| **Grand Total** | **44 tasks** | |

### Test Count by Phase

| Phase | Unit Tests | Integration Tests | Status |
|-------|-----------|------------------|--------|
| Phase 1 | ~100 | 0 | ✅ |
| Phase 2 | ~30 | 2 | ✅ |
| Phase 3 | ~30 | 0 | ✅ |
| Phase 4 | ~23 | 0 | ✅ |
| Phase 5 | ~19 | 0 | ✅ |
| Phase 6 | ~8 | 15+ | ✅ |
| Phase 7-9 (Silver) | ~25 | 5+ | ✅ |
| Phase 10-12 (Gold) | ~20 | 5+ | 🔜 |
| **Total** | **~255** | **~27** | |
```