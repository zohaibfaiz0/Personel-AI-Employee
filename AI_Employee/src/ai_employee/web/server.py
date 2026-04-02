"""FastAPI web dashboard server for AI Employee.

This module provides a browser-based interactive dashboard for
monitoring and managing the AI Employee system. It includes:
- Real-time state updates via WebSocket
- REST API for task management
- Live activity feed
- Multi-agent status (cloud/local mode)

Usage:
    >>> from ai_employee.web.server import DashboardServer
    >>> server = DashboardServer(vault_manager, log_writer)
    >>> server.run()  # Blocks, runs in thread
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ai_employee.reasoning.skills import list_skills
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.security import is_dry_run, mask_sensitive_data
from ai_employee.utils.vault import FOLDER_NAMES

if TYPE_CHECKING:
    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for broadcasting updates."""

    def __init__(self) -> None:
        """Initialize the connection manager."""
        self._active_connections: set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection.

        Args:
            websocket: The WebSocket connection to accept.
        """
        await websocket.accept()
        self._active_connections.add(websocket)
        logger.debug('WebSocket connected, total: %d', len(self._active_connections))

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection.

        Args:
            websocket: The WebSocket connection to remove.
        """
        self._active_connections.discard(websocket)
        logger.debug('WebSocket disconnected, total: %d', len(self._active_connections))

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Broadcast a message to all connected clients.

        Args:
            message: The message to broadcast (will be JSON serialized).
        """
        if not self._active_connections:
            return

        message_json = json.dumps(message, default=str)
        disconnected = set()

        for connection in self._active_connections:
            try:
                await connection.send_text(message_json)
            except Exception:
                disconnected.add(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self._active_connections.discard(conn)


class DashboardServer:
    """FastAPI-based web dashboard server.

    Provides a browser-based dashboard for:
    - Viewing system state in real-time
    - Approving/rejecting pending tasks
    - Creating new tasks
    - Viewing activity logs
    - Triggering scheduled tasks

    The server runs in a background thread and uses WebSocket
    to push live updates to connected clients.

    Attributes:
        app: The FastAPI application.
        templates: Jinja2 templates for HTML rendering.
        manager: WebSocket connection manager.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        host: str = '127.0.0.1',
        port: int = 8501,
        poll_interval: float = 2.0,
    ) -> None:
        """Initialize the dashboard server.

        Args:
            vault_manager: VaultManager for file operations.
            log_writer: LogWriter for reading log entries.
            host: Host to bind to (default: 127.0.0.1 for security).
            port: Port to bind to (default: 8501).
            poll_interval: Seconds between state polling (default: 2.0).
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._host = host
        self._port = port
        self._poll_interval = poll_interval
        self._running = False
        self._last_state: dict[str, Any] = {}
        self._uvicorn_server: uvicorn.Server | None = None
        self._start_time: float = 0.0  # Track uptime

        # WebSocket connection manager
        self.manager = ConnectionManager()

        # Lifespan context for startup/shutdown
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            # Startup
            self._running = True
            self._start_time = datetime.now(UTC).timestamp()
            poll_task = asyncio.create_task(self._poll_and_broadcast())
            logger.info('Dashboard server started on http://%s:%d', self._host, self._port)
            yield
            # Shutdown
            self._running = False
            poll_task.cancel()
            with suppress(asyncio.CancelledError):
                await poll_task
            logger.info('Dashboard server stopped')

        # Create FastAPI app
        self.app = FastAPI(
            title='AI Employee Dashboard',
            description='Interactive dashboard for monitoring and managing AI Employee',
            version='0.1.0',
            lifespan=lifespan,
        )

        # Setup static files and templates
        self._setup_static()
        self._setup_routes()

        logger.info('DashboardServer initialized')

    def _setup_static(self) -> None:
        """Setup static files and templates directories."""
        web_dir = Path(__file__).parent

        # Mount static files
        static_dir = web_dir / 'static'
        if static_dir.exists():
            self.app.mount('/static', StaticFiles(directory=str(static_dir)), name='static')
        else:
            logger.warning('Static directory not found: %s', static_dir)

        # Setup templates
        templates_dir = web_dir / 'templates'
        self.templates = Jinja2Templates(directory=str(templates_dir))

    def _setup_routes(self) -> None:
        """Setup all API routes and the main page."""

        @self.app.get('/', response_class=HTMLResponse)
        async def index(request: Request) -> HTMLResponse:
            """Render the main dashboard page."""
            return self.templates.TemplateResponse(
                'index.html',
                {'request': request, 'dry_run': is_dry_run()},
            )

        @self.app.get('/api/state')
        async def get_state() -> dict[str, Any]:
            """Get the complete dashboard state."""
            return self._gather_state()

        @self.app.get('/api/task/{folder}/{filename:path}')
        async def get_task(folder: str, filename: str) -> Any:
            """Get full content of a specific task file."""
            if folder not in FOLDER_NAMES:
                return JSONResponse({'error': f'Invalid folder: {folder}'}, status_code=400)

            try:
                content = self._vault_manager.read_task_file(filename, folder)
                metadata, body = parse_frontmatter(content)

                return {
                    'filename': filename,
                    'folder': folder,
                    'metadata': metadata,
                    'body': body.strip(),
                    'raw': content,
                }
            except Exception as e:
                return JSONResponse({'error': str(e)}, status_code=404)

        @self.app.get('/api/logs')
        async def get_logs(
            count: int = 50, component: str | None = None, result: str | None = None
        ) -> list[dict[str, Any]]:
            """Get recent log entries with optional filtering."""
            try:
                entries = self._log_writer.get_recent_entries(count=count)
                filtered = entries

                if component:
                    filtered = [e for e in filtered if e.component == component]
                if result:
                    filtered = [e for e in filtered if e.result == result]

                return [
                    {
                        'timestamp': e.timestamp,
                        'component': e.component,
                        'action': e.action,
                        'result': e.result,
                        'error': e.error,
                        'duration_ms': e.duration_ms,
                        'dry_run': e.dry_run,
                    }
                    for e in filtered
                ]
            except Exception as e:
                logger.error('Failed to get logs: %s', e)
                return []

        @self.app.get('/api/logs/stats')
        async def get_log_stats() -> dict[str, Any]:
            """Get aggregated log statistics."""
            try:
                entries = self._log_writer.get_recent_entries(count=200)

                by_component: dict[str, int] = {}
                by_result: dict[str, int] = {}
                errors: list[dict[str, Any]] = []

                for e in entries:
                    by_component[e.component] = by_component.get(e.component, 0) + 1
                    by_result[e.result] = by_result.get(e.result, 0) + 1
                    if e.result == 'failure' and e.error:
                        errors.append(
                            {
                                'timestamp': e.timestamp,
                                'component': e.component,
                                'error': e.error[:100],  # Truncate long errors
                            }
                        )

                return {
                    'total': len(entries),
                    'by_component': by_component,
                    'by_result': by_result,
                    'errors': errors[:10],  # Last 10 errors
                }
            except Exception as e:
                logger.error('Failed to get log stats: %s', e)
                return {'total': 0, 'by_component': {}, 'by_result': {}, 'errors': []}

        @self.app.post('/api/approve/{filename}')
        async def approve_task(filename: str) -> Any:
            """Approve a pending task by moving it to Approved folder."""
            try:
                # Verify file exists in Pending_Approval
                self._vault_manager.read_task_file(filename, 'Pending_Approval')

                # Move to Approved
                self._vault_manager.move_task(filename, 'Pending_Approval', 'Approved')

                # Log the action
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='approve',
                    result='success',
                    input_data={'filename': filename},
                )

                return {'status': 'approved', 'filename': filename}
            except Exception as e:
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='approve',
                    result='failure',
                    input_data={'filename': filename},
                    error=str(e),
                )
                return JSONResponse({'error': str(e)}, status_code=404)

        @self.app.post('/api/reject/{filename}')
        async def reject_task(filename: str, reason: dict[str, str] | None = None) -> Any:
            """Reject a pending task by moving it to Rejected folder."""
            try:
                # Read and update frontmatter with rejection reason
                content = self._vault_manager.read_task_file(filename, 'Pending_Approval')
                from ai_employee.utils.markdown import update_frontmatter

                updates = {'status': 'rejected'}
                if reason and reason.get('reason'):
                    updates['rejected_reason'] = reason['reason']

                updated_content = update_frontmatter(content, updates)

                # Write to Rejected folder
                rejected_path = self._vault_manager.vault_path / 'Rejected' / filename
                rejected_path.parent.mkdir(parents=True, exist_ok=True)
                rejected_path.write_text(updated_content, encoding='utf-8')

                # Delete from Pending_Approval
                source_path = self._vault_manager.vault_path / 'Pending_Approval' / filename
                source_path.unlink()

                # Log the action
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='reject',
                    result='success',
                    input_data={'filename': filename, 'reason': reason},
                )

                return {'status': 'rejected', 'filename': filename}
            except Exception as e:
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='reject',
                    result='failure',
                    input_data={'filename': filename},
                    error=str(e),
                )
                return JSONResponse({'error': str(e)}, status_code=404)

        @self.app.post('/api/task/create')
        async def create_task(task: dict[str, Any]) -> Any:
            """Create a new task in the Inbox folder."""
            from ai_employee.utils.markdown import generate_frontmatter

            try:
                # Generate filename
                subject = task.get('subject', 'Untitled')
                timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')

                # Create slug from subject
                slug = ''.join(c if c.isalnum() else '_' for c in subject.lower())[:30]
                filename = f'MANUAL_{slug}_{timestamp}.md'

                # Build metadata
                metadata = {
                    'type': task.get('type', 'manual'),
                    'priority': task.get('priority', 'medium'),
                    'domain': task.get('domain', 'business'),
                    'subject': subject,
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'pending',
                    'source': 'web_dashboard',
                }

                body = task.get('body', '')

                # Generate content
                content = generate_frontmatter(metadata, body)

                # Write to Inbox
                self._vault_manager.write_task_file(filename, content, 'Inbox')

                # Log the action
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='create_task',
                    result='success',
                    input_data={'filename': filename, 'subject': subject},
                )

                return {'status': 'created', 'filename': filename}
            except Exception as e:
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='create_task',
                    result='failure',
                    input_data={'subject': task.get('subject')},
                    error=str(e),
                )
                return JSONResponse({'error': str(e)}, status_code=500)

        @self.app.post('/api/schedule/trigger/{schedule_id}')
        async def trigger_schedule(schedule_id: str) -> Any:
            """Manually trigger a scheduled task immediately."""
            import json as json_module

            from ai_employee.utils.markdown import generate_frontmatter

            try:
                # Read schedules.json
                schedules_path = self._vault_manager.vault_path / 'Config' / 'schedules.json'
                if not schedules_path.exists():
                    return JSONResponse({'error': 'Schedules file not found'}, status_code=404)

                with schedules_path.open('r', encoding='utf-8') as f:
                    data = json_module.load(f)

                # Find the schedule
                schedule = None
                for s in data.get('schedules', []):
                    if s.get('id') == schedule_id:
                        schedule = s
                        break

                if not schedule:
                    return JSONResponse(
                        {'error': f'Schedule not found: {schedule_id}'}, status_code=404
                    )

                # Create task file in Inbox
                task_data = schedule.get('task', {})
                timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
                filename = f'SCHEDULED_{schedule_id}_{timestamp}.md'

                metadata = {
                    'type': task_data.get('type', 'scheduled_task'),
                    'priority': task_data.get('priority', 'medium'),
                    'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'status': 'pending',
                    'source': 'scheduler',
                    'schedule_id': schedule_id,
                    'description': task_data.get('description', ''),
                }

                body = f'# Scheduled Task: {schedule_id}\n\n{task_data.get("description", "")}\n'
                if task_data.get('template'):
                    body += f'\n## Template\n\n{task_data["template"]}\n'

                content = generate_frontmatter(metadata, body)
                self._vault_manager.write_task_file(filename, content, 'Inbox')

                # Log the action
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='trigger_schedule',
                    result='success',
                    input_data={'schedule_id': schedule_id},
                )

                return {'status': 'triggered', 'schedule_id': schedule_id, 'filename': filename}
            except Exception as e:
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='trigger_schedule',
                    result='failure',
                    input_data={'schedule_id': schedule_id},
                    error=str(e),
                )
                return JSONResponse({'error': str(e)}, status_code=500)

        @self.app.post('/api/task/move')
        async def move_task(move_data: dict[str, str]) -> Any:
            """Move a task between folders (validates transition)."""
            filename = move_data.get('filename')
            from_folder = move_data.get('from_folder')
            to_folder = move_data.get('to_folder')

            if filename is None or from_folder is None or to_folder is None:
                return JSONResponse({'error': 'Missing required fields'}, status_code=400)

            try:
                self._vault_manager.move_task(filename, from_folder, to_folder)

                self._log_writer.log_action(
                    component='web_dashboard',
                    action='move_task',
                    result='success',
                    input_data={'filename': filename, 'from': from_folder, 'to': to_folder},
                )

                return {'status': 'moved', 'filename': filename}
            except Exception as e:
                self._log_writer.log_action(
                    component='web_dashboard',
                    action='move_task',
                    result='failure',
                    input_data={'filename': filename, 'from': from_folder, 'to': to_folder},
                    error=str(e),
                )
                return JSONResponse({'error': str(e)}, status_code=400)

        @self.app.websocket('/ws')
        async def websocket_endpoint(websocket: WebSocket) -> None:
            """WebSocket endpoint for real-time updates."""
            await self.manager.connect(websocket)
            try:
                # Send initial state
                state = self._gather_state()
                await websocket.send_text(
                    json.dumps({'type': 'state_update', 'data': state}, default=str)
                )

                while self._running:
                    # Wait for messages (ping/pong for keepalive)
                    data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                    message = json.loads(data)

                    if message.get('type') == 'ping':
                        await websocket.send_text(json.dumps({'type': 'pong'}))
            except WebSocketDisconnect:
                pass
            except TimeoutError:
                # Send ping to check connection
                with suppress(Exception):
                    await websocket.send_text(json.dumps({'type': 'ping'}))
            except Exception as e:
                logger.debug('WebSocket error: %s', e)
            finally:
                self.manager.disconnect(websocket)

        @self.app.get('/api/signals')
        async def get_signals() -> list[dict[str, Any]]:
            """Get all pending signals from Updates/ folder."""
            signals: list[dict[str, Any]] = []
            try:
                updates_path = self._vault_manager.vault_path / 'Updates'
                if updates_path.exists():
                    for signal_file in updates_path.glob('SIGNAL_*.md'):
                        try:
                            content = signal_file.read_text(encoding='utf-8')
                            metadata, body = parse_frontmatter(content)
                            signals.append(
                                {
                                    'name': signal_file.name,
                                    'signal_type': metadata.get('signal_type', 'unknown'),
                                    'from_agent': metadata.get('from_agent', 'unknown'),
                                    'created': metadata.get('created', ''),
                                    'approval_file': metadata.get('approval_file', ''),
                                    'body': body[:200],
                                }
                            )
                        except Exception:
                            pass
                # Sort by created timestamp
                signals.sort(key=lambda s: s.get('created', ''))
                return signals
            except Exception as e:
                logger.error('Failed to get signals: %s', e)
                return []

        @self.app.get('/api/agent/status')
        async def get_agent_status() -> dict[str, Any]:
            """Get current agent status and capabilities."""
            agent_mode = os.environ.get('AGENT_MODE', 'local')
            return {
                'mode': agent_mode,
                'agent_id': os.environ.get('AGENT_ID', 'auto-generated'),
                'can_execute': agent_mode == 'local',
                'can_approve': True,
                'dry_run': is_dry_run(),
            }

        @self.app.get('/api/health')
        async def get_health() -> dict[str, Any]:
            """Health check endpoint for Docker and monitoring.

            Returns:
                Dict with status, agent info, uptime, and component states.
            """
            agent_mode = os.environ.get('AGENT_MODE', 'local')

            # Calculate uptime
            uptime_seconds = 0
            if self._start_time > 0:
                uptime_seconds = int(datetime.now(UTC).timestamp() - self._start_time)

            # Check git sync status
            git_sync_enabled = os.environ.get('VAULT_GIT_SYNC', 'false').lower() == 'true'

            # Read component status from SYSTEM_HEALTH.md if available
            components: dict[str, str] = {
                'orchestrator': 'running',
                'web_dashboard': 'running',
            }
            if git_sync_enabled:
                components['git_sync'] = 'running'

            health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
            if health_path.exists():
                try:
                    content = health_path.read_text(encoding='utf-8')
                    for line in content.split('\n'):
                        if '|' in line and (
                            'Running' in line or 'Stopped' in line or 'Failed' in line
                        ):
                            parts = [p.strip() for p in line.split('|') if p.strip()]
                            if len(parts) >= 2:
                                comp_name = parts[0].replace(' ', '_').lower()
                                status = parts[1]
                                if 'Running' in status:
                                    components[comp_name] = 'running'
                                elif 'Stopped' in status:
                                    components[comp_name] = 'stopped'
                                elif 'Failed' in status:
                                    components[comp_name] = 'failed'
                except Exception:
                    pass

            return {
                'status': 'healthy',
                'agent_mode': agent_mode,
                'agent_id': os.environ.get('AGENT_ID', 'auto-generated'),
                'uptime_seconds': uptime_seconds,
                'vault_path': str(self._vault_manager.vault_path),
                'dry_run': is_dry_run(),
                'git_sync': git_sync_enabled,
                'components': components,
            }

        @self.app.get('/api/drafts')
        async def get_drafts() -> list[dict[str, Any]]:
            """Get all draft files pending local agent attention."""
            drafts: list[dict[str, Any]] = []

            # Scan Plans and Pending_Approval for draft files
            for folder in ['Plans', 'Pending_Approval']:
                try:
                    files = self._vault_manager.scan_folder(folder)
                    for filepath in files:
                        try:
                            content = filepath.read_text(encoding='utf-8')
                            metadata, body = parse_frontmatter(content)
                            if metadata.get('draft'):
                                drafts.append(
                                    {
                                        'name': filepath.name,
                                        'folder': folder,
                                        'type': metadata.get(
                                            'type', metadata.get('action_type', 'unknown')
                                        ),
                                        'created': metadata.get('created', ''),
                                        'drafted_by': metadata.get(
                                            'agent', metadata.get('drafted_by', 'unknown')
                                        ),
                                        'body': body[:200],
                                    }
                                )
                        except Exception:
                            pass
                except Exception:
                    pass

            # Sort by created timestamp
            drafts.sort(key=lambda d: d.get('created', ''))
            return drafts

    def _gather_state(self) -> dict[str, Any]:
        """Gather complete dashboard state from vault.

        Returns:
            Dict with all dashboard data including:
            - agent_status: Current agent mode and capabilities
            - drafts: Files with draft:true metadata (from cloud agent)
            - signals: Pending signals in Updates/ folder
            - folders: File counts and lists per folder
            - system_health: Component status
            - recent_activity: Log entries
            - schedules: Scheduled tasks
            - skills: Available skills
            - dry_run: Current dry run mode
        """
        agent_mode = os.environ.get('AGENT_MODE', 'local')
        state: dict[str, Any] = {
            'timestamp': datetime.now(UTC).isoformat(),
            'dry_run': is_dry_run(),
            'agent_status': {
                'mode': agent_mode,
                'agent_id': os.environ.get('AGENT_ID', 'auto-generated'),
                'can_execute': agent_mode == 'local',
                'can_approve': True,
            },
            'drafts': [],
            'signals': [],
            'folders': {},
            'system_health': [],
            'recent_activity': [],
            'schedules': [],
            'skills': list_skills(),
        }

        # Gather folder contents
        for folder in FOLDER_NAMES:
            try:
                files = self._vault_manager.scan_folder(folder)
                file_list: list[dict[str, Any]] = []

                for filepath in files[:50]:  # Limit to 50 most recent
                    try:
                        content = filepath.read_text(encoding='utf-8')
                        metadata, _ = parse_frontmatter(content)

                        file_info = {
                            'name': filepath.name,
                            'type': metadata.get('type', 'unknown'),
                            'priority': metadata.get('priority', 'medium'),
                            'created': metadata.get('created', ''),
                            'domain': metadata.get('domain', ''),
                            'subject': metadata.get('subject', metadata.get('description', ''))[
                                :80
                            ],
                            'status': metadata.get('status', ''),
                            'action_type': metadata.get('action_type', ''),
                            'risk_level': metadata.get('risk_level', ''),
                            'expires': metadata.get('expires', ''),
                            'description': metadata.get('description', '')[:100],
                        }

                        # Check for draft files
                        if metadata.get('draft'):
                            state['drafts'].append(
                                {
                                    'name': filepath.name,
                                    'folder': folder,
                                    'type': metadata.get('type', 'unknown'),
                                    'created': metadata.get('created', ''),
                                    'drafted_by': metadata.get(
                                        'agent', metadata.get('drafted_by', 'unknown')
                                    ),
                                }
                            )

                        file_list.append(file_info)
                    except Exception:
                        file_list.append(
                            {'name': filepath.name, 'type': 'unknown', 'priority': 'medium'}
                        )

                state['folders'][folder] = {'count': len(files), 'files': file_list}
            except Exception:
                state['folders'][folder] = {'count': 0, 'files': []}

        # Gather signals from Updates/ folder
        try:
            updates_path = self._vault_manager.vault_path / 'Updates'
            if updates_path.exists():
                for signal_file in updates_path.glob('SIGNAL_*.md'):
                    try:
                        content = signal_file.read_text(encoding='utf-8')
                        metadata, _ = parse_frontmatter(content)
                        state['signals'].append(
                            {
                                'name': signal_file.name,
                                'signal_type': metadata.get('signal_type', 'unknown'),
                                'from_agent': metadata.get('from_agent', 'unknown'),
                                'created': metadata.get('created', ''),
                                'approval_file': metadata.get('approval_file', ''),
                            }
                        )
                    except Exception:
                        pass
        except Exception:
            pass

        # Gather recent activity
        try:
            entries = self._log_writer.get_recent_entries(count=50)
            state['recent_activity'] = [
                {
                    'timestamp': e.timestamp,
                    'component': e.component,
                    'action': e.action,
                    'result': e.result,
                    'error': e.error,
                    'duration_ms': e.duration_ms,
                }
                for e in entries
            ]
        except Exception:
            state['recent_activity'] = []

        # Gather schedules
        try:
            import json as json_module

            schedules_path = self._vault_manager.vault_path / 'Config' / 'schedules.json'
            if schedules_path.exists():
                with schedules_path.open('r', encoding='utf-8') as f:
                    data = json_module.load(f)
                state['schedules'] = data.get('schedules', [])
        except Exception:
            state['schedules'] = []

        # Gather system health
        try:
            health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
            if health_path.exists():
                content = health_path.read_text(encoding='utf-8')
                components: list[dict[str, str]] = []
                in_table = False

                for line in content.split('\n'):
                    if '|' in line and 'Component' in line:
                        in_table = True
                        continue
                    if in_table and '|---' in line:
                        continue
                    if in_table and '|' in line:
                        parts = [p.strip() for p in line.split('|')]
                        parts = [p for p in parts if p]
                        if len(parts) >= 4:
                            components.append(
                                {
                                    'name': parts[0],
                                    'status': parts[1],
                                    'pid': parts[2],
                                    'last_seen': parts[3],
                                }
                            )
                    elif in_table and '|' not in line:
                        break

                state['system_health'] = components
        except Exception:
            state['system_health'] = []

        # Mask sensitive data
        state_json = json.dumps(state, default=str)
        masked_json = mask_sensitive_data(state_json)
        return json.loads(masked_json)

    async def _poll_and_broadcast(self) -> None:
        """Background task that polls vault state and broadcasts changes."""
        while self._running:
            try:
                state = self._gather_state()

                # Check if state changed (simple comparison)
                if state != self._last_state:
                    self._last_state = state
                    await self.manager.broadcast({'type': 'state_update', 'data': state})
                    logger.debug('Broadcast state update')

            except Exception as e:
                logger.error('Polling error: %s', e)

            await asyncio.sleep(self._poll_interval)

    def run(self) -> None:
        """Run the dashboard server (blocks until stopped).

        This method is designed to be run in a background thread.
        Use stop() to gracefully shutdown the server.
        """
        self._running = True
        config = uvicorn.Config(
            self.app,
            host=self._host,
            port=self._port,
            log_level='warning',
            access_log=False,
        )
        self._uvicorn_server = uvicorn.Server(config)
        asyncio.run(self._uvicorn_server.serve())

    def stop(self) -> None:
        """Stop the dashboard server gracefully."""
        self._running = False
        if self._uvicorn_server:
            self._uvicorn_server.should_exit = True
        logger.info('Dashboard server stop requested')

    def run_sync(self) -> None:
        """Run the server synchronously (for use in threads).

        This is a convenience method that wraps run() for
        compatibility with threading.Thread.
        """
        self.run()
