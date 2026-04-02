# Current Task: 6.X — Switchable LLM Backend

## Objective
Refactor the `ClaudeInterface` to support **any CLI-based LLM** (like iFlow) via configuration, instead of hardcoding the `claude` command. This is critical for cost management and model flexibility.

The refactor must:
1. Read `LLM_COMMAND` from environment variables (defaulting to `claude -p`).
2. Use `shlex.split()` to correctly parse command arguments.
3. Pass the prompt as the final argument to the command.
4. Maintain the exact same return type (`ReasoningResult`) and error handling logic.

## Files to Modify

### 1. Implementation File
**Path:** `src/ai_employee/reasoning/claude_interface.py`
**Action:** Modify `_invoke_claude` method (and rename it to `_invoke_llm` ideally, but keep API consistent).

### 2. Configuration Example
**Path:** `.env.example`
**Action:** Add `LLM_COMMAND` variable documentation.

---

## Code Specification

### New `_invoke_claude` Implementation

```python
    def _invoke_claude(self, prompt: str) -> str:
        """Invoke the configured LLM CLI via subprocess.

        Uses LLM_COMMAND env var (default: 'claude -p').
        The prompt is appended as the last argument.
        """
        import shlex
        
        # 1. Get command from env
        command_str = os.environ.get('LLM_COMMAND', 'claude -p')
        
        # 2. Parse into list safely
        command_args = shlex.split(command_str)
        
        # 3. Append prompt
        full_command = command_args + [prompt]
        
        # 4. Execute
        try:
            # For security, we don't log the full prompt, but we log the binary
            self._logger.debug('Invoking LLM binary: %s', command_args[0])
            
            result = subprocess.run(
                full_command,
                capture_output=True,
                text=True,
                timeout=self._timeout,
                encoding='utf-8',
            )
            
            # ... rest of error handling remains identical ...
```

---

## Verification Plan

1.  **Unit Test:** Ensure `test_claude_interface.py` still passes (it mocks `subprocess.run`, so it should be agnostic).
2.  **Configuration Test:** Verify `.env` loading works.