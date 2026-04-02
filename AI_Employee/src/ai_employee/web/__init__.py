"""Web dashboard module for AI Employee.

This module provides a browser-based interactive dashboard for
monitoring and managing the AI Employee system. It replaces the
static Dashboard.md with a live web UI.

Components:
    - server.py: FastAPI application and main dashboard server
    - routes/api.py: REST API endpoints
    - routes/websocket.py: WebSocket handler for live updates
    - static/css/dashboard.css: Dashboard styling
    - static/js/dashboard.js: Main dashboard JavaScript
    - static/js/websocket.js: WebSocket client
    - templates/index.html: Main dashboard template
"""

from ai_employee.web.server import DashboardServer

__all__ = ['DashboardServer']
