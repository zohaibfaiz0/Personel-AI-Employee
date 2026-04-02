/**
 * AI Employee Dashboard — Main JavaScript
 * Handles navigation, rendering, and user interactions.
 */

// ===================== STATE =====================
let currentState = {};
let ws = null;
let currentView = 'dashboard';
let activityFilter = 'all';

// ===================== INIT =====================
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initMobileMenu();
    initStatCardClicks();
    initWebSocket();
    fetchInitialState();
    updateServerUrl();
});

// ===================== NAVIGATION =====================

/**
 * Initialize sidebar navigation click handlers.
 */
function initNavigation() {
    document.querySelectorAll('.nav-item[data-view]').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            switchView(item.dataset.view);
            closeMobileMenu();
        });
    });
}

/**
 * Switch between views.
 * @param {string} viewName - View identifier
 */
function switchView(viewName) {
    currentView = viewName;

    // Update nav active state
    document.querySelectorAll('.nav-item[data-view]').forEach(n => n.classList.remove('active'));
    const activeNav = document.querySelector(`[data-view="${viewName}"]`);
    if (activeNav) activeNav.classList.add('active');

    // Switch views
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) {
        targetView.classList.remove('active'); // force re-trigger animation
        void targetView.offsetWidth; // reflow
        targetView.classList.add('active');
    }

    // Update page title
    const titles = {
        dashboard: 'Dashboard',
        pipeline: 'Pipeline',
        activity: 'Activity Log',
        schedules: 'Schedules',
        settings: 'Settings'
    };
    document.getElementById('page-title').textContent = titles[viewName] || 'Dashboard';

    // Render expanded views with current data
    if (currentState.folders || currentState.recent_activity || currentState.schedules) {
        renderExpandedView(viewName);
    }

    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

/**
 * Render the expanded version of a view.
 * @param {string} viewName - View to render
 */
function renderExpandedView(viewName) {
    switch (viewName) {
        case 'pipeline':
            renderPipelineViewFull(currentState.folders);
            break;
        case 'activity':
            renderRecentActivityFull(currentState.recent_activity);
            break;
        case 'schedules':
            renderSchedulesFull(currentState.schedules);
            break;
        case 'settings':
            renderSettingsHealth(currentState.system_health);
            updateSettingsMode(currentState.dry_run);
            updateSettingsConnection();
            break;
    }
}

// ===================== MOBILE MENU =====================

function initMobileMenu() {
    const btn = document.getElementById('mobile-menu-btn');
    if (!btn) return;

    // Create overlay
    const overlay = document.createElement('div');
    overlay.className = 'sidebar-overlay';
    overlay.id = 'sidebar-overlay';
    overlay.addEventListener('click', closeMobileMenu);
    document.body.appendChild(overlay);

    btn.addEventListener('click', toggleMobileMenu);
}

function toggleMobileMenu() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebar-overlay');
    sidebar.classList.toggle('open');
    overlay.classList.toggle('active');
}

function closeMobileMenu() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebar-overlay');
    if (sidebar) sidebar.classList.remove('open');
    if (overlay) overlay.classList.remove('active');
}

// ===================== STAT CARD CLICKS =====================

function initStatCardClicks() {
    document.querySelectorAll('.stat-card[data-folder]').forEach(card => {
        card.addEventListener('click', () => {
            switchView('pipeline');
        });
    });
}

// ===================== WEBSOCKET =====================

function initWebSocket() {
    const wsUrl = `ws://${window.location.host}/ws`;
    ws = new DashboardWebSocket(wsUrl);

    ws.onStateUpdate = (state) => {
        currentState = state;
        renderDashboard(state);
    };

    ws.onActivity = (entry) => {
        prependActivityEntry(entry);
    };

    ws.onConnectionChange = (connected) => {
        updateConnectionStatus(connected);
    };
}

function reconnectWS() {
    if (ws) {
        ws.close();
    }
    showToast('Reconnecting…', 'info');
    setTimeout(() => initWebSocket(), 500);
}

// ===================== DATA FETCHING =====================

async function fetchInitialState() {
    try {
        const response = await fetch('/api/state');
        const state = await response.json();
        currentState = state;
        renderDashboard(state);
    } catch (e) {
        console.error('Failed to fetch initial state:', e);
    }
}

// ===================== RENDER: DASHBOARD =====================

function renderDashboard(state) {
    renderFolderStats(state.folders);
    renderApprovalQueue(state.folders?.Pending_Approval);
    renderSystemHealth(state.system_health);
    renderPipelineView(state.folders);
    renderRecentActivity(state.recent_activity);
    renderSchedules(state.schedules);
    updateDryRunIndicator(state.dry_run);
    updateTimestamp();

    // Re-render current expanded view if not on dashboard
    if (currentView !== 'dashboard') {
        renderExpandedView(currentView);
    }
}

function renderFolderStats(folders) {
    if (!folders) return;
    document.getElementById('stat-inbox').textContent = folders.Inbox?.count || 0;
    document.getElementById('stat-needs-action').textContent = folders.Needs_Action?.count || 0;
    document.getElementById('stat-pending').textContent = folders.Pending_Approval?.count || 0;
    document.getElementById('stat-done').textContent = folders.Done?.count || 0;
}

function renderApprovalQueue(approvals) {
    const container = document.getElementById('approval-queue');
    const countEl = document.getElementById('approval-count');

    if (!approvals || !approvals.files || approvals.files.length === 0) {
        container.innerHTML = '<p class="empty-state"><span class="empty-icon">📭</span>No pending approvals</p>';
        countEl.textContent = '0';
        return;
    }

    countEl.textContent = approvals.count;
    container.innerHTML = approvals.files.map(file => `
        <div class="approval-item" data-filename="${file.name}">
            <div class="approval-info">
                <div class="approval-type">${getActionIcon(file.action_type || file.type)} ${file.action_type || file.type}</div>
                <div class="approval-desc">${escapeHtml(file.description || file.subject || 'No description')}</div>
                <div class="approval-meta">
                    <span class="badge priority-${file.risk_level || 'medium'}">${file.risk_level || 'medium'}</span>
                    <span>Expires: ${formatTimestamp(file.expires)}</span>
                </div>
            </div>
            <div class="approval-action">
                <button class="btn btn-success btn-sm" onclick="approveTask('${file.name}')">Approve</button>
                <button class="btn btn-danger btn-sm" onclick="rejectTask('${file.name}')">Reject</button>
            </div>
        </div>
    `).join('');
}

function renderSystemHealth(health) {
    const tbody = document.querySelector('#system-health tbody');
    if (!health || health.length === 0) {
        tbody.innerHTML = '<tr><td colspan="3" class="empty-state">No health data</td></tr>';
        return;
    }

    tbody.innerHTML = health.map(comp => `
        <tr>
            <td>${escapeHtml(comp.name)}</td>
            <td><span class="health-status"><span class="health-dot ${getStatusClass(comp.status)}"></span>${comp.status}</span></td>
            <td>${escapeHtml(comp.last_seen)}</td>
        </tr>
    `).join('');
}

// ===================== RENDER: PIPELINE =====================

const FOLDER_ORDER = ['Inbox', 'Needs_Action', 'Plans', 'Pending_Approval', 'Approved', 'In_Progress', 'Done', 'Rejected'];
const FOLDER_ICONS = {
    'Inbox': '📥', 'Needs_Action': '⚡', 'Plans': '📋',
    'Pending_Approval': '⏳', 'Approved': '✅', 'In_Progress': '🔄',
    'Done': '✔️', 'Rejected': '❌'
};

function buildPipelineHTML(folders, maxFiles) {
    if (!folders) return '<p class="empty-state"><span class="empty-icon">📂</span>No pipeline data</p>';

    const html = FOLDER_ORDER
        .filter(name => folders[name] && folders[name].files && folders[name].files.length > 0)
        .map(name => {
            const folder = folders[name];
            const files = maxFiles ? folder.files.slice(0, maxFiles) : folder.files;
            const overflow = maxFiles && folder.files.length > maxFiles ? folder.files.length - maxFiles : 0;

            return `
                <div class="pipeline-folder" data-folder-name="${name}">
                    <div class="pipeline-folder-header" onclick="toggleFolder(this)">
                        <span class="pipeline-folder-name">${FOLDER_ICONS[name] || '📁'} ${name.replace(/_/g, ' ')}</span>
                        <div class="pipeline-folder-right">
                            <span class="pipeline-folder-count">${folder.count}</span>
                            <svg class="chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>
                        </div>
                    </div>
                    <div class="pipeline-folder-files">
                        ${files.map(file => `
                            <div class="pipeline-file" onclick="viewTaskDetail('${name}', '${file.name}')">
                                <span class="pipeline-file-name">${escapeHtml(file.name)}</span>
                                <div class="pipeline-file-meta">
                                    <span class="badge priority-${file.priority || 'medium'}">${file.priority || 'medium'}</span>
                                    <span>${file.type || ''}</span>
                                </div>
                            </div>
                        `).join('')}
                        ${overflow > 0 ? `<p style="padding:8px;font-size:.75rem;color:var(--text-muted)">+ ${overflow} more…</p>` : ''}
                    </div>
                </div>
            `;
        }).join('');

    return html || '<p class="empty-state"><span class="empty-icon">📂</span>No files in pipeline</p>';
}

function renderPipelineView(folders) {
    document.getElementById('pipeline-view').innerHTML = buildPipelineHTML(folders, 10);
}

function renderPipelineViewFull(folders) {
    const container = document.getElementById('pipeline-view-full');
    if (!container) return;
    container.innerHTML = buildPipelineHTML(folders, null);

    // Update total count
    let total = 0;
    if (folders) {
        FOLDER_ORDER.forEach(name => {
            if (folders[name]) total += folders[name].count || 0;
        });
    }
    const totalEl = document.getElementById('pipeline-total');
    if (totalEl) totalEl.textContent = `${total} task${total !== 1 ? 's' : ''} across all folders`;
}

function toggleFolder(header) {
    const files = header.nextElementSibling;
    const isHidden = files.classList.contains('hidden');

    if (isHidden) {
        files.classList.remove('hidden');
        header.classList.remove('collapsed');
    } else {
        files.classList.add('hidden');
        header.classList.add('collapsed');
    }
}

function filterPipeline(query) {
    const container = document.getElementById('pipeline-view-full');
    if (!container) return;

    const q = query.toLowerCase().trim();
    container.querySelectorAll('.pipeline-folder').forEach(folder => {
        const files = folder.querySelectorAll('.pipeline-file');
        let visible = 0;

        files.forEach(file => {
            const name = file.querySelector('.pipeline-file-name')?.textContent?.toLowerCase() || '';
            const match = !q || name.includes(q);
            file.style.display = match ? '' : 'none';
            if (match) visible++;
        });

        folder.style.display = (visible > 0 || !q) ? '' : 'none';
    });
}

// ===================== RENDER: ACTIVITY =====================

function buildActivityHTML(activity) {
    if (!activity || activity.length === 0) {
        return '<p class="empty-state"><span class="empty-icon">🕐</span>No recent activity</p>';
    }
    return activity.map(entry => `
        <div class="activity-entry" data-result="${entry.result || ''}">
            <span class="activity-time">${formatTime(entry.timestamp)}</span>
            <span class="activity-component">${escapeHtml(entry.component)}</span>
            <span class="activity-action">${escapeHtml(entry.action)}</span>
            <span class="activity-result ${entry.result}">${getResultIcon(entry.result)}</span>
        </div>
    `).join('');
}

function renderRecentActivity(activity) {
    document.getElementById('recent-activity').innerHTML = buildActivityHTML(
        activity ? activity.slice(0, 15) : null
    );
}

function renderRecentActivityFull(activity) {
    const container = document.getElementById('activity-view-full');
    if (!container) return;
    container.innerHTML = buildActivityHTML(activity);

    const totalEl = document.getElementById('activity-total');
    if (totalEl) totalEl.textContent = `${activity ? activity.length : 0} events`;

    // Re-apply active filter
    if (activityFilter !== 'all') {
        applyActivityFilter(activityFilter);
    }
}

function filterActivity(filter, btn) {
    activityFilter = filter;

    // Update chip states
    document.querySelectorAll('.filter-chips .chip').forEach(c => c.classList.remove('active'));
    if (btn) btn.classList.add('active');

    applyActivityFilter(filter);
}

function applyActivityFilter(filter) {
    const container = document.getElementById('activity-view-full');
    if (!container) return;

    container.querySelectorAll('.activity-entry').forEach(entry => {
        if (filter === 'all') {
            entry.classList.remove('filter-hidden');
        } else {
            const result = entry.dataset.result;
            entry.classList.toggle('filter-hidden', result !== filter);
        }
    });
}

function prependActivityEntry(entry) {
    // Prepend to compact feed
    const compact = document.getElementById('recent-activity');
    prependToContainer(compact, entry, 15);

    // Prepend to full feed
    const full = document.getElementById('activity-view-full');
    prependToContainer(full, entry, 200);
}

function prependToContainer(container, entry, max) {
    if (!container) return;

    const empty = container.querySelector('.empty-state');
    if (empty) empty.remove();

    const div = document.createElement('div');
    div.className = 'activity-entry';
    div.dataset.result = entry.result || '';
    div.innerHTML = `
        <span class="activity-time">${formatTime(entry.timestamp)}</span>
        <span class="activity-component">${escapeHtml(entry.component)}</span>
        <span class="activity-action">${escapeHtml(entry.action)}</span>
        <span class="activity-result ${entry.result}">${getResultIcon(entry.result)}</span>
    `;

    // Apply current filter
    if (activityFilter !== 'all' && entry.result !== activityFilter) {
        div.classList.add('filter-hidden');
    }

    container.insertBefore(div, container.firstChild);

    while (container.children.length > max) {
        container.removeChild(container.lastChild);
    }
}

// ===================== RENDER: SCHEDULES =====================

function renderSchedules(schedules) {
    const tbody = document.querySelector('#schedules-table tbody');
    if (!tbody) return;

    if (!schedules || schedules.length === 0) {
        // The schedules table is in the dashboard — optional, remove if no section exists
        return;
    }
    // Dashboard doesn't have a compact schedules table any more — skip
}

function renderSchedulesFull(schedules) {
    const tbody = document.querySelector('#schedules-table-full tbody');
    if (!tbody) return;

    if (!schedules || schedules.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="empty-state">No schedules configured</td></tr>';
        return;
    }

    const totalEl = document.getElementById('schedules-total');
    if (totalEl) totalEl.textContent = `${schedules.length} schedule${schedules.length !== 1 ? 's' : ''} configured`;

    tbody.innerHTML = schedules.map(schedule => `
        <tr>
            <td><strong>${escapeHtml(schedule.id)}</strong></td>
            <td><span class="badge priority-medium">${escapeHtml(schedule.task?.type || 'unknown')}</span></td>
            <td>${formatTimestamp(schedule.next_run)}</td>
            <td><span class="health-status"><span class="health-dot running"></span>Active</span></td>
            <td>
                <button class="btn btn-primary btn-sm" onclick="triggerSchedule('${schedule.id}')">Trigger Now</button>
            </td>
        </tr>
    `).join('');
}

// ===================== RENDER: SETTINGS =====================

function renderSettingsHealth(health) {
    const tbody = document.querySelector('#settings-health-table tbody');
    if (!tbody) return;

    if (!health || health.length === 0) {
        tbody.innerHTML = '<tr><td colspan="3" class="empty-state">No health data</td></tr>';
        return;
    }

    tbody.innerHTML = health.map(comp => `
        <tr>
            <td>${escapeHtml(comp.name)}</td>
            <td><span class="health-status"><span class="health-dot ${getStatusClass(comp.status)}"></span>${comp.status}</span></td>
            <td>${escapeHtml(comp.last_seen)}</td>
        </tr>
    `).join('');
}

function updateSettingsMode(isDryRun) {
    const badge = document.getElementById('settings-mode-badge');
    if (!badge) return;
    if (isDryRun) {
        badge.textContent = 'DRY RUN';
        badge.className = 'badge badge-warning';
    } else {
        badge.textContent = 'LIVE';
        badge.className = 'badge badge-success';
    }
}

function updateSettingsConnection() {
    const dot = document.querySelector('#settings-ws-status .ws-dot');
    const text = document.getElementById('settings-ws-text');
    if (!dot || !text) return;

    const connected = ws && ws.connected;
    dot.className = `ws-dot ${connected ? 'connected' : 'disconnected'}`;
    text.textContent = connected ? 'Connected' : 'Disconnected';
}

function updateServerUrl() {
    const el = document.getElementById('settings-server-url');
    if (el) el.textContent = window.location.origin;
}

// ===================== DRY RUN / CONNECTION =====================

function updateDryRunIndicator(isDryRun) {
    const badge = document.getElementById('dry-run-badge');
    if (!badge) return;

    if (isDryRun) {
        badge.textContent = 'DRY RUN';
        badge.className = 'badge badge-warning';
    } else {
        badge.textContent = 'LIVE';
        badge.className = 'badge badge-success';
    }
}

function updateConnectionStatus(connected) {
    // Sidebar
    const dot = document.querySelector('#ws-status .ws-dot');
    const text = document.getElementById('ws-text');
    if (dot) dot.className = `ws-dot ${connected ? 'connected' : 'disconnected'}`;
    if (text) text.textContent = connected ? 'Connected' : 'Disconnected';

    // Settings page
    updateSettingsConnection();
}

function updateTimestamp() {
    document.getElementById('last-update').textContent = `Last update: ${formatTime(new Date().toISOString())}`;
}

// ===================== TASK ACTIONS =====================

async function viewTaskDetail(folder, filename) {
    try {
        const response = await fetch(`/api/task/${encodeURIComponent(folder)}/${encodeURIComponent(filename)}`);
        if (!response.ok) throw new Error('Failed to load task');

        const task = await response.json();
        document.getElementById('modal-title').textContent = task.filename;
        document.getElementById('modal-body').innerHTML = `
            <div class="task-detail">
                <div class="task-detail-meta">
                    <div>
                        <div class="task-detail-label">Folder</div>
                        <div class="task-detail-value">${task.folder}</div>
                    </div>
                    <div>
                        <div class="task-detail-label">Type</div>
                        <div class="task-detail-value">${task.metadata?.type || 'unknown'}</div>
                    </div>
                    <div>
                        <div class="task-detail-label">Priority</div>
                        <div class="task-detail-value">
                            <span class="badge priority-${task.metadata?.priority || 'medium'}">${task.metadata?.priority || 'medium'}</span>
                        </div>
                    </div>
                    <div>
                        <div class="task-detail-label">Created</div>
                        <div class="task-detail-value">${formatTimestamp(task.metadata?.created)}</div>
                    </div>
                </div>
                <div class="task-detail-body">${renderMarkdownBasic(task.body)}</div>
            </div>
        `;

        document.getElementById('task-modal').classList.add('active');
    } catch (e) {
        showToast('Failed to load task: ' + e.message, 'error');
    }
}

function closeModal() {
    document.getElementById('task-modal').classList.remove('active');
}

async function approveTask(filename) {
    if (!confirm(`Approve task: ${filename}?`)) return;

    try {
        const response = await fetch(`/api/approve/${encodeURIComponent(filename)}`, { method: 'POST' });
        const result = await response.json();

        if (response.ok) {
            showToast(`Approved: ${filename}`, 'success');
            fetchInitialState();
        } else {
            showToast(`Failed: ${result.error}`, 'error');
        }
    } catch (e) {
        showToast('Approval failed: ' + e.message, 'error');
    }
}

async function rejectTask(filename) {
    const reason = prompt(`Reason for rejecting ${filename}:`);
    if (reason === null) return;

    try {
        const response = await fetch(`/api/reject/${encodeURIComponent(filename)}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: reason || 'No reason provided' })
        });
        const result = await response.json();

        if (response.ok) {
            showToast(`Rejected: ${filename}`, 'success');
            fetchInitialState();
        } else {
            showToast(`Failed: ${result.error}`, 'error');
        }
    } catch (e) {
        showToast('Rejection failed: ' + e.message, 'error');
    }
}

async function triggerSchedule(scheduleId) {
    if (!confirm(`Trigger schedule: ${scheduleId}?`)) return;

    try {
        const response = await fetch(`/api/schedule/trigger/${encodeURIComponent(scheduleId)}`, { method: 'POST' });
        const result = await response.json();

        if (response.ok) {
            showToast(`Triggered: ${scheduleId}`, 'success');
            fetchInitialState();
        } else {
            showToast(`Failed: ${result.error}`, 'error');
        }
    } catch (e) {
        showToast('Trigger failed: ' + e.message, 'error');
    }
}

// ===================== CREATE TASK MODAL =====================

function openCreateTaskModal() {
    document.getElementById('create-task-modal').classList.add('active');
}

function closeCreateTaskModal() {
    document.getElementById('create-task-modal').classList.remove('active');
    document.getElementById('create-task-form').reset();
}

async function submitCreateTask(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);

    const task = {
        type: formData.get('type'),
        priority: formData.get('priority'),
        domain: formData.get('domain'),
        subject: formData.get('subject'),
        body: formData.get('body')
    };

    try {
        const response = await fetch('/api/task/create', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(task)
        });
        const result = await response.json();

        if (response.ok) {
            showToast(`Created: ${result.filename}`, 'success');
            closeCreateTaskModal();
            fetchInitialState();
        } else {
            showToast(`Failed: ${result.error}`, 'error');
        }
    } catch (e) {
        showToast('Create failed: ' + e.message, 'error');
    }
}

function triggerCEOBriefing() {
    openCreateTaskModal();
    document.getElementById('task-type').value = 'ceo_briefing';
    document.getElementById('task-subject').value = 'CEO Briefing';
    document.getElementById('task-priority').value = 'high';
}

function openResearchModal() {
    openCreateTaskModal();
    document.getElementById('task-type').value = 'research';
    document.getElementById('task-subject').value = '';
    document.getElementById('task-subject').placeholder = 'Research question…';
}

// ===================== TOASTS =====================

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    const icons = { success: '✓', error: '✕', info: 'ℹ' };
    toast.innerHTML = `<span style="font-weight:700">${icons[type] || ''}</span> ${escapeHtml(message)}`;

    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(30px)';
        toast.style.transition = 'all .3s ease';
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// ===================== UTILITIES =====================

function formatTimestamp(iso) {
    if (!iso) return '--';
    try {
        const date = new Date(iso);
        const now = new Date();
        const diff = (now - date) / 1000;
        if (diff < 60) return 'Just now';
        if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
        if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
        if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`;
        return date.toLocaleDateString();
    } catch { return iso; }
}

function formatTime(iso) {
    if (!iso) return '--';
    try {
        return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch { return iso; }
}

function getStatusClass(status) {
    if (!status) return 'stopped';
    const s = status.toLowerCase();
    if (s.includes('running') || s.includes('green')) return 'running';
    if (s.includes('error') || s.includes('red')) return 'error';
    return 'stopped';
}

function getActionIcon(type) {
    const icons = {
        email: '📧', send_email: '📧', linkedin_post: '💼',
        twitter_post: '🐦', facebook_post: '📘', instagram_post: '📸',
        create_invoice: '📄', create_journal_entry: '📝',
        research: '🔍', ceo_briefing: '📊'
    };
    return icons[type] || '📋';
}

function getResultIcon(result) {
    if (result === 'success') return '✅';
    if (result === 'failure') return '❌';
    return '⚠️';
}

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function renderMarkdownBasic(text) {
    if (!text) return '';
    let html = escapeHtml(text);
    html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
    html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');
    html = html.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');
    html = html.replace(/\n\n/g, '</p><p>');
    html = '<p>' + html + '</p>';
    return html;
}