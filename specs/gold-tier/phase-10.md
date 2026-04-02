# Current Task: Phase 10 — Browser Infrastructure

## Objective
Implement the "Hands" for the Research Agent. We need a secure, lightweight browser server that can be called by the AI to read web pages.

## Files to Create

### 1. Browser Safety Utility
**Path:** `src/ai_employee/utils/browser_safety.py`
**Goal:** Prevent the AI from accessing internal networks (SSRF protection).
**Functions:**
- `is_safe_url(url: str) -> bool`:
  - Returns `False` if IP is private (127.0.0.1, 192.168.x.x, 10.x.x.x).
  - Returns `False` if hostname is `localhost`.
  - Returns `True` for public domains (google.com).

### 2. Browser MCP Server
**Path:** `src/ai_employee/mcp/servers/browser_server.py`
**Goal:** The actual tool the AI calls.
**Tools Implemented:**
- `navigate(url)`: Fetches HTML, strips boilerplate, returns main text.
- `search(query)`: Mocked for now (returns "Simulated search results for...").
**Logic:**
- Input: JSON-RPC request from stdin.
- Output: JSON-RPC response to stdout.
- Check `DRY_RUN`: If true, don't make network calls.

### 3. Unit Tests
**Path:** `tests/unit/test_browser_server.py`
**Goal:** Verify safety and mocking.
**Tests:**
- `test_unsafe_urls`: Ensure localhost is blocked.
- `test_navigate_dry_run`: Ensure no network call.
- `test_navigate_real`: Mock `requests.get`, verify text extraction.

---

## Dependencies

```python
import ipaddress
import socket
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
```