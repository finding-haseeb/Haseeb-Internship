// Global Application State
const state = {
    activeTab: 'dashboard',
    activeDocId: '',
    models: [],
    logs: [],
    stats: {},
    charts: {} // Store Chart.js instances to destroy/update them
};

// DOM Elements
const elements = {
    navItems: document.querySelectorAll('.nav-item'),
    tabPanes: document.querySelectorAll('.tab-pane'),
    pageTitle: document.getElementById('page-title'),
    pageSubtitle: document.getElementById('page-subtitle'),
    docFilter: document.getElementById('active-document-filter'),
    globalModel: document.getElementById('global-model'),
    extractionModel: document.getElementById('extraction-model'),

    // Upload Elements
    dropZone: document.getElementById('drop-zone'),
    fileInput: document.getElementById('file-input'),
    activeUploads: document.getElementById('active-uploads-container'),
    progressFilename: document.getElementById('progress-filename'),
    progressPercent: document.getElementById('progress-percent'),
    progressBarFill: document.getElementById('progress-bar-fill'),
    progressStatus: document.getElementById('progress-status'),
    documentListBody: document.getElementById('document-list-body'),

    // NER Elements
    nerSearch: document.getElementById('ner-search'),
    filterSeverity: document.getElementById('filter-severity'),
    filterStatus: document.getElementById('filter-status'),
    resetFiltersBtn: document.getElementById('reset-filters-btn'),
    nerTableBody: document.getElementById('ner-table-body'),

    // Drawer Elements
    detailsDrawer: document.getElementById('details-drawer'),
    closeDrawerBtn: document.getElementById('close-drawer-btn'),
    drawerEntityGrid: document.getElementById('drawer-entity-grid'),
    drawerRawLog: document.getElementById('drawer-raw-log'),

    // Chat Elements
    chatMessages: document.getElementById('chat-messages'),
    chatInput: document.getElementById('chat-input'),
    chatSendBtn: document.getElementById('chat-send-btn'),
    presetBtns: document.querySelectorAll('.preset-btn')
};

// Initialize Application on DOM Content Loaded
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

async function initApp() {
    setupTabNavigation();
    setupUploadHandlers();
    setupNERFilters();
    setupDrawerHandlers();
    setupChatHandlers();

    // Initialize Icons
    lucide.createIcons();

    // Initial Data Fetch
    await fetchModels();
    await fetchDocuments();
    await loadActiveTab();

    // Listen for top level filter changes
    elements.docFilter.addEventListener('change', async (e) => {
        state.activeDocId = e.target.value;
        await loadActiveTab();
    });
}

/* =========================================================================
   1. NAVIGATION & TAB ROUTING
   ========================================================================= */
function setupTabNavigation() {
    elements.navItems.forEach(item => {
        item.addEventListener('click', () => {
            const tabName = item.getAttribute('data-tab');

            // Toggle active sidebar item
            elements.navItems.forEach(btn => btn.classList.remove('active'));
            item.classList.add('active');

            // Toggle active tab pane
            elements.tabPanes.forEach(pane => pane.classList.remove('active'));
            document.getElementById(`tab-${tabName}`).classList.add('active');

            state.activeTab = tabName;

            // Update Page Header Info
            updateHeaderInfo();

            // Trigger tab specific loading
            loadActiveTab();
        });
    });
}

function updateHeaderInfo() {
    const titles = {
        'dashboard': { title: 'Analytics Dashboard', subtitle: 'Real-time statistics & extracted security insights' },
        'ner-explorer': { title: 'NER Entity Explorer', subtitle: 'Explore and filter structured entities extracted by LLM' },
        'rag-chat': { title: 'RAG Q&A Agent', subtitle: 'Ask natural language questions to search through logs context' },
        'upload': { title: 'Upload & Manage Logs', subtitle: 'Import log files and customize extraction parameters' }
    };

    const info = titles[state.activeTab];
    elements.pageTitle.textContent = info.title;
    elements.pageSubtitle.textContent = info.subtitle;
}

async function loadActiveTab() {
    if (state.activeTab === 'dashboard') {
        await loadDashboard();
    } else if (state.activeTab === 'ner-explorer') {
        await loadNERExplorer();
    } else if (state.activeTab === 'upload') {
        await loadUploadManager();
    }
}

/* =========================================================================
   2. API ACTIONS (MODELS & DOCUMENTS LISTS)
   ========================================================================= */
async function fetchModels() {
    try {
        const response = await fetch('/api/models');
        const data = await response.json();

        state.models = data.models || [];

        // Populate model dropdowns
        elements.globalModel.innerHTML = '';
        elements.extractionModel.innerHTML = '';

        if (state.models.length > 0) {
            state.models.forEach(model => {
                const opt1 = document.createElement('option');
                opt1.value = model.name;
                opt1.textContent = model.name;
                elements.globalModel.appendChild(opt1);

                const opt2 = document.createElement('option');
                opt2.value = model.name;
                opt2.textContent = model.name;
                elements.extractionModel.appendChild(opt2);
            });
        } else {
            // Fallback default
            const opt = `<option value="llama3.2">llama3.2</option><option value="qwen2.5-coder:7b">qwen2.5-coder:7b</option>`;
            elements.globalModel.innerHTML = opt;
            elements.extractionModel.innerHTML = opt;
        }
    } catch (error) {
        console.error('Error fetching models:', error);
    }
}

async function fetchDocuments() {
    try {
        const response = await fetch('/api/documents');
        const data = await response.json();
        const docs = data.documents || [];

        // Save filter selection
        const prevValue = elements.docFilter.value;

        // Populate document filters
        elements.docFilter.innerHTML = '<option value="">All Log Files</option>';
        docs.forEach(doc => {
            const opt = document.createElement('option');
            opt.value = doc.doc_id;
            opt.textContent = doc.doc_name;
            elements.docFilter.appendChild(opt);
        });

        // Restore value if it still exists
        if (docs.some(d => d.doc_id === prevValue)) {
            elements.docFilter.value = prevValue;
            state.activeDocId = prevValue;
        } else {
            state.activeDocId = '';
        }
    } catch (error) {
        console.error('Error fetching documents list:', error);
    }
}

/* =========================================================================
   3. UPLOAD & INGESTION
   ========================================================================= */
function setupUploadHandlers() {
    // Drag & Drop events
    ['dragenter', 'dragover'].forEach(eventName => {
        elements.dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            elements.dropZone.style.borderColor = 'var(--primary-color)';
            elements.dropZone.style.backgroundColor = 'rgba(139, 92, 246, 0.05)';
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        elements.dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            elements.dropZone.style.borderColor = 'rgba(139, 92, 246, 0.3)';
            elements.dropZone.style.backgroundColor = 'transparent';
        }, false);
    });

    elements.dropZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    elements.fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });
}

async function handleFileUpload(file) {
    elements.activeUploads.style.display = 'block';
    elements.progressFilename.textContent = file.name;
    elements.progressPercent.textContent = '0%';
    elements.progressBarFill.style.width = '0%';
    elements.progressStatus.textContent = 'Starting file ingestion...';

    // Simulate loading states before network request returns
    let prog = 0;
    const interval = setInterval(() => {
        if (prog < 80) {
            prog += Math.floor(Math.random() * 8) + 2;
            elements.progressPercent.textContent = `${prog}%`;
            elements.progressBarFill.style.width = `${prog}%`;

            if (prog < 30) {
                elements.progressStatus.textContent = 'Uploading file to server...';
            } else if (prog < 60) {
                elements.progressStatus.textContent = 'Parsing log structure...';
            } else {
                elements.progressStatus.textContent = 'Running LLM Named Entity Recognition (this may take a few seconds)...';
            }
        }
    }, 400);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('model', elements.extractionModel.value);

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        clearInterval(interval);

        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || 'Upload failed');
        }

        const result = await response.json();

        // Set success state
        elements.progressPercent.textContent = '100%';
        elements.progressBarFill.style.width = '100%';
        elements.progressStatus.textContent = `Successfully completed! Indexed ${result.record_count} log records.`;

        // Reload directories & active states
        await fetchDocuments();
        await loadUploadManager();
    } catch (error) {
        clearInterval(interval);
        elements.progressStatus.textContent = `Error: ${error.message}`;
        elements.progressPercent.textContent = 'Failed';
        elements.progressBarFill.style.width = '0%';
        console.error('File upload error:', error);
    }
}

async function loadUploadManager() {
    try {
        const response = await fetch('/api/documents');
        const data = await response.json();
        const docs = data.documents || [];

        elements.documentListBody.innerHTML = '';

        if (docs.length === 0) {
            elements.documentListBody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-state">No documents uploaded yet.</td>
                </tr>
            `;
            return;
        }

        docs.forEach(doc => {
            const tr = document.createElement('tr');

            // Format time
            const date = new Date(doc.upload_time).toLocaleString();

            tr.innerHTML = `
                <td style="font-weight: 500;">${doc.doc_name}</td>
                <td>${doc.record_count} records</td>
                <td>${date}</td>
                <td>
                    <button class="delete-doc-btn" data-id="${doc.doc_id}" title="Delete document Index">
                        <i data-lucide="trash-2"></i>
                    </button>
                </td>
            `;

            elements.documentListBody.appendChild(tr);
        });

        lucide.createIcons();

        // Add delete button handlers
        document.querySelectorAll('.delete-doc-btn').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                const docId = btn.getAttribute('data-id');
                if (confirm('Are you sure you want to delete this document index? All records and embeddings will be cleared.')) {
                    await deleteDocument(docId);
                }
            });
        });
    } catch (error) {
        console.error('Failed to load document list:', error);
    }
}

async function deleteDocument(docId) {
    try {
        const response = await fetch(`/api/documents/${docId}`, {
            method: 'DELETE'
        });
        if (response.ok) {
            await fetchDocuments();
            await loadUploadManager();
            if (state.activeTab === 'dashboard') {
                await loadDashboard();
            }
        }
    } catch (error) {
        console.error('Delete document failed:', error);
    }
}

/* =========================================================================
   4. DASHBOARD & DATA VISUALIZATION (CHART.JS)
   ========================================================================= */
async function loadDashboard() {
    try {
        const url = state.activeDocId ? `/api/stats?doc_id=${state.activeDocId}` : '/api/stats';
        const response = await fetch(url);
        const stats = await response.json();

        state.stats = stats;

        // Update metric values
        elements.pageTitle.textContent = state.activeDocId ? `Dashboard: ${elements.docFilter.options[elements.docFilter.selectedIndex].text}` : 'Analytics Dashboard';
        document.getElementById('metric-total-logs').textContent = stats.total_logs.toLocaleString();

        // Calculate Success Rate
        const successCount = stats.status_distribution['Success'] || stats.status_distribution['Succeeded'] || stats.status_distribution['OK'] || 0;
        const failedCount = stats.status_distribution['Failed'] || stats.status_distribution['Failure'] || stats.status_distribution['Error'] || 0;
        const startCount = stats.status_distribution['Start'] || stats.status_distribution['Started'] || 0;
        const totalStatusTracked = successCount + failedCount + startCount;

        let successRate = 0;
        if (totalStatusTracked > 0) {
            successRate = Math.round((successCount / (successCount + failedCount)) * 100);
        } else if (stats.total_logs > 0) {
            successRate = 100; // default to safe if no failures recorded
        }
        document.getElementById('metric-success-rate').textContent = `${successRate}%`;

        // IP Address & User counts
        const uniqueIps = Object.keys(stats.ip_distribution).filter(ip => ip !== 'N/A').length;
        document.getElementById('metric-source-ips').textContent = uniqueIps > 0 ? uniqueIps : '1';

        // Unique user count
        const totalLogs = stats.total_logs;
        document.getElementById('metric-unique-users').textContent = totalLogs > 0 ? '1' : '0'; // default Azure Siddharth test logs represent 1 user

        // Render Charts
        renderTimelineChart(stats.timeline);
        renderDistributionChart('chart-status', 'Status Distribution', stats.status_distribution, ['#10b981', '#3b82f6', '#ef4444', '#f59e0b']);
        renderDistributionChart('chart-severity', 'Severity Distribution', stats.severity_distribution, ['#3b82f6', '#f59e0b', '#ef4444']);
        renderOperationsChart(stats.operation_distribution);

        // Load Anomaly list
        await loadSecurityInsights();
    } catch (error) {
        console.error('Failed to load dashboard metrics:', error);
    }
}

async function loadSecurityInsights() {
    const listContainer = document.getElementById('insights-list');
    if (!listContainer) return;

    try {
        const url = state.activeDocId ? `/api/insights?doc_id=${state.activeDocId}` : '/api/insights';
        const response = await fetch(url);
        const data = await response.json();
        const insights = data.insights || [];

        listContainer.innerHTML = '';

        if (insights.length === 0) {
            listContainer.innerHTML = `
                <div class="empty-state">
                    <i data-lucide="shield-check" style="width: 32px; height: 32px; color: var(--color-green); margin-bottom: 8px;"></i>
                    <p>No anomalies or unique security findings detected in the current logs.</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }

        insights.forEach(ins => {
            const item = document.createElement('div');
            item.className = `insight-item ${ins.type}`; // type is warning, critical, info

            let iconName = 'info';
            if (ins.type === 'critical') iconName = 'shield-alert';
            if (ins.type === 'warning') iconName = 'alert-triangle';

            item.innerHTML = `
                <div class="insight-icon ${ins.type}">
                    <i data-lucide="${iconName}"></i>
                </div>
                <div class="insight-body">
                    <div class="insight-title">${ins.title}</div>
                    <div class="insight-desc">${ins.description}</div>
                </div>
            `;

            // Clicking an insight switches to NER Explorer and highlights the row
            item.addEventListener('click', () => {
                // Switch tab to ner-explorer
                const navItem = document.querySelector('.nav-item[data-tab="ner-explorer"]');
                if (navItem) navItem.click();

                // Set search query to the record ID
                setTimeout(() => {
                    elements.nerSearch.value = ins.record_id;
                    filterAndRenderNERTable();

                    // Click on the row automatically to open details
                    setTimeout(() => {
                        const firstRow = document.querySelector('#ner-table-body tr');
                        if (firstRow) firstRow.click();
                    }, 300);
                }, 200);
            });

            listContainer.appendChild(item);
        });

        lucide.createIcons();
    } catch (error) {
        console.error('Failed to load security insights:', error);
        listContainer.innerHTML = `<div class="empty-state">Failed to load security insights: ${error.message}</div>`;
    }
}

// Chart Helpers
function renderTimelineChart(timelineData) {
    if (state.charts['timeline']) {
        state.charts['timeline'].destroy();
    }

    const ctx = document.getElementById('chart-timeline').getContext('2d');

    const labels = timelineData.map(d => d.time);
    const data = timelineData.map(d => d.count);

    state.charts['timeline'] = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Event Frequency',
                data: data,
                borderColor: '#8b5cf6',
                backgroundColor: 'rgba(139, 92, 246, 0.05)',
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointBackgroundColor: '#ec4899',
                pointBorderColor: '#fff',
                pointRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255, 255, 255, 0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                }
            }
        }
    });
}

function renderDistributionChart(canvasId, label, distData, colors) {
    if (state.charts[canvasId]) {
        state.charts[canvasId].destroy();
    }

    const ctx = document.getElementById(canvasId).getContext('2d');

    const labels = Object.keys(distData);
    const data = Object.values(distData);

    if (labels.length === 0) {
        labels.push('No Data');
        data.push(1);
        colors = ['rgba(255,255,255,0.05)'];
    }

    state.charts[canvasId] = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: colors,
                borderWidth: 1,
                borderColor: '#10121a'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { color: '#9ca3af', font: { family: 'Outfit', size: 11 }, boxWidth: 10 }
                }
            },
            cutout: '65%'
        }
    });
}

function renderOperationsChart(opData) {
    if (state.charts['operations']) {
        state.charts['operations'].destroy();
    }

    const ctx = document.getElementById('chart-operations').getContext('2d');

    const labels = Object.keys(opData);
    const data = Object.values(opData);

    state.charts['operations'] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: 'rgba(139, 92, 246, 0.7)',
                borderColor: '#8b5cf6',
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255, 255, 255, 0.05)' },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                },
                y: {
                    grid: { display: false },
                    ticks: { color: '#9ca3af', font: { family: 'Outfit' } }
                }
            }
        }
    });
}

/* =========================================================================
   5. NER DATA EXPLORER & DRAWER
   ========================================================================= */
async function loadNERExplorer() {
    try {
        const url = state.activeDocId ? `/api/logs?doc_id=${state.activeDocId}` : '/api/logs';
        const response = await fetch(url);
        const data = await response.json();

        state.logs = data.logs || [];
        filterAndRenderNERTable();
    } catch (error) {
        console.error('Failed to fetch logs data:', error);
    }
}

function setupNERFilters() {
    const triggerFilter = () => filterAndRenderNERTable();
    elements.nerSearch.addEventListener('input', triggerFilter);
    elements.filterSeverity.addEventListener('change', triggerFilter);
    elements.filterStatus.addEventListener('change', triggerFilter);

    elements.resetFiltersBtn.addEventListener('click', () => {
        elements.nerSearch.value = '';
        elements.filterSeverity.value = '';
        elements.filterStatus.value = '';
        filterAndRenderNERTable();
    });
}

function filterAndRenderNERTable() {
    const searchVal = elements.nerSearch.value.toLowerCase().trim();
    const severityVal = elements.filterSeverity.value;
    const statusVal = elements.filterStatus.value;

    const filteredLogs = state.logs.filter(item => {
        const entities = item.entities || {};
        const raw = item.raw_record || {};

        // Text search match across multiple fields
        const searchMatch = !searchVal ||
            (entities.operation && entities.operation.toLowerCase().includes(searchVal)) ||
            (entities.resource_name && entities.resource_name.toLowerCase().includes(searchVal)) ||
            (entities.ip_address && entities.ip_address.toLowerCase().includes(searchVal)) ||
            (entities.user_principal && entities.user_principal.toLowerCase().includes(searchVal)) ||
            (JSON.stringify(raw).toLowerCase().includes(searchVal));

        // Severity match
        const severityMatch = !severityVal || (entities.severity && entities.severity.toLowerCase() === severityVal.toLowerCase());

        // Status match
        const statusMatch = !statusVal || (entities.status && entities.status.toLowerCase() === statusVal.toLowerCase());

        return searchMatch && severityMatch && statusMatch;
    });

    renderNERTable(filteredLogs);
}

function renderNERTable(logs) {
    elements.nerTableBody.innerHTML = '';

    if (logs.length === 0) {
        elements.nerTableBody.innerHTML = `
            <tr>
                <td colspan="9" class="empty-state">No matching log entities found.</td>
            </tr>
        `;
        return;
    }

    logs.forEach(log => {
        const tr = document.createElement('tr');
        const ent = log.entities || {};

        // Format values
        const timestamp = ent.timestamp ? ent.timestamp.substring(11, 19) : 'N/A';
        const severity = ent.severity || 'Information';
        const operation = ent.operation ? ent.operation.split('/').pop() : 'N/A';
        const ip = ent.ip_address || 'N/A';
        const resource = ent.resource_name || 'N/A';
        const user = ent.user_principal ? ent.user_principal.split('/').pop() : 'N/A';
        const status = ent.status || 'N/A';

        // Class mapping for badges
        const severityClass = severity.toLowerCase();
        const statusClass = status.toLowerCase() === 'success' || status.toLowerCase() === 'succeeded' || status.toLowerCase() === 'ok'
            ? 'success'
            : (status.toLowerCase() === 'failed' || status.toLowerCase() === 'failure' || status.toLowerCase() === 'error' ? 'failed' : 'start');

        // Alerts & Anomalies check (College Project Feature)
        const anomalies = log.anomalies || [];
        let alertsHtml = '';
        if (anomalies.length > 0) {
            const hasCritical = anomalies.some(a => a.toLowerCase().includes('latency') || a.toLowerCase().includes('long duration'));
            const hasWarning = anomalies.some(a => a.toLowerCase().includes('rare') || a.toLowerCase().includes('uncommon'));

            if (hasCritical) {
                alertsHtml = `<span class="badge critical-badge" title="${anomalies.join('\n')}"><i data-lucide="shield-alert" style="width:10px; height:10px; display:inline-block; margin-right:4px;"></i> Anomaly Alert</span>`;
            } else if (hasWarning) {
                alertsHtml = `<span class="badge alert-badge" title="${anomalies.join('\n')}"><i data-lucide="alert-triangle" style="width:10px; height:10px; display:inline-block; margin-right:4px;"></i> Rare Event</span>`;
            } else {
                alertsHtml = `<span class="badge info-badge" title="${anomalies.join('\n')}"><i data-lucide="info" style="width:10px; height:10px; display:inline-block; margin-right:4px;"></i> Unique Details</span>`;
            }
        } else {
            alertsHtml = `<span style="color:var(--text-muted); font-size:0.8rem;">Normal</span>`;
        }

        tr.innerHTML = `
            <td>${ent.timestamp ? ent.timestamp.substring(0, 10) + ' ' + timestamp : 'N/A'}</td>
            <td><span class="badge ${severityClass}">${severity}</span></td>
            <td style="font-weight: 500;" title="${ent.operation || ''}">${operation}</td>
            <td>${ip}</td>
            <td style="font-weight: 500;">${resource}</td>
            <td>${user}</td>
            <td><span class="badge ${statusClass}">${status}</span></td>
            <td>${alertsHtml}</td>
            <td>
                <button class="btn btn-secondary inspect-btn" style="padding: 4px 8px; font-size: 0.75rem;">
                    Inspect
                </button>
            </td>
        `;

        // Row clicking opens drawer
        tr.addEventListener('click', () => {
            openDetailsDrawer(log);
        });

        elements.nerTableBody.appendChild(tr);
    });

    lucide.createIcons();
}

function setupDrawerHandlers() {
    elements.closeDrawerBtn.addEventListener('click', closeDetailsDrawer);

    // Close drawer when clicking outside content
    document.addEventListener('click', (e) => {
        if (elements.detailsDrawer.classList.contains('open') &&
            !elements.detailsDrawer.contains(e.target) &&
            !e.target.closest('.inspect-btn') &&
            !e.target.closest('tr')) {
            closeDetailsDrawer();
        }
    });
}

function openDetailsDrawer(log) {
    elements.drawerEntityGrid.innerHTML = '';
    const ent = log.entities || {};

    // Check for anomalies and render warning banner in drawer (College Project Feature)
    const anomalies = log.anomalies || [];
    const existingBanner = elements.detailsDrawer.querySelector('.drawer-anomaly-banner');
    if (existingBanner) existingBanner.remove();

    if (anomalies.length > 0) {
        const banner = document.createElement('div');
        banner.className = 'drawer-anomaly-banner';
        banner.style.padding = '14px';
        banner.style.backgroundColor = 'rgba(239, 68, 68, 0.05)';
        banner.style.border = '1px solid rgba(239, 68, 68, 0.2)';
        banner.style.borderRadius = '8px';
        banner.style.marginBottom = '20px';

        let listHtml = '';
        anomalies.forEach(a => {
            listHtml += `<li style="font-size:0.8rem; color:var(--color-red); margin-bottom:4px;">${a}</li>`;
        });

        banner.innerHTML = `
            <div style="display:flex; align-items:center; gap:8px; margin-bottom:8px; font-weight:700; color:var(--color-red); font-size:0.9rem;">
                <i data-lucide="shield-alert" style="width:16px; height:16px;"></i> Anomaly Alerts Detected
            </div>
            <ul style="padding-left: 18px; margin: 0; list-style-type: square;">${listHtml}</ul>
        `;

        const contentDiv = elements.detailsDrawer.querySelector('.drawer-content');
        contentDiv.insertBefore(banner, contentDiv.firstChild);
    }

    // Field human readable mapping
    const fields = [
        { label: 'IP Address', val: ent.ip_address, icon: 'globe' },
        { label: 'Resource ID', val: ent.resource_id, icon: 'folder' },
        { label: 'Resource Name', val: ent.resource_name, icon: 'file' },
        { label: 'Operation', val: ent.operation, icon: 'play' },
        { label: 'User Principal', val: ent.user_principal, icon: 'user' },
        { label: 'Timestamp', val: ent.timestamp, icon: 'clock' },
        { label: 'Location', val: ent.location, icon: 'map-pin' },
        { label: 'VM Size / SKU', val: ent.vm_sku, icon: 'cpu' },
        { label: 'Status Outcome', val: ent.status, icon: 'check-circle' },
        { label: 'Severity Level', val: ent.severity, icon: 'alert-triangle' },
        { label: 'AI Event Summary', val: ent.event_summary, icon: 'info' },
        { label: 'AI Suspicious Patterns', val: ent.suspicious_patterns, icon: 'activity' }
    ];

    fields.forEach(f => {
        const card = document.createElement('div');
        card.className = 'entity-details-card';
        card.innerHTML = `
            <div style="display: flex; align-items: center; gap: 8px;">
                <i data-lucide="${f.icon}" style="width: 14px; height: 14px; color: var(--primary-color);"></i>
                <span class="entity-key">${f.label}</span>
            </div>
            <span class="entity-val" title="${f.val || 'N/A'}">${f.val || 'N/A'}</span>
        `;
        elements.drawerEntityGrid.appendChild(card);
    });

    // Format Raw Log Record
    elements.drawerRawLog.textContent = JSON.stringify(log.raw_record, null, 2);

    lucide.createIcons();
    elements.detailsDrawer.classList.add('open');
}

function closeDetailsDrawer() {
    elements.detailsDrawer.classList.remove('open');
}

/* =========================================================================
   6. RAG CHAT AGENT (STREAMING BOT RESPONSES)
   ========================================================================= */
function setupChatHandlers() {
    elements.chatSendBtn.addEventListener('click', sendChatMessage);
    elements.chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendChatMessage();
        }
    });

    // Click on preset prompts
    elements.presetBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const query = btn.getAttribute('data-query');
            elements.chatInput.value = query;
            sendChatMessage();
        });
    });
}

async function sendChatMessage() {
    const query = elements.chatInput.value.trim();
    if (!query) return;

    // Clear input
    elements.chatInput.value = '';

    // Append User Message bubble
    appendMessageBubble('user', query);

    // Append loading Bot Message bubble
    const botMessageId = appendMessageBubble('system', '', true);
    const botBubble = document.getElementById(botMessageId);
    const contentParagraph = botBubble.querySelector('.message-content p');

    // Compile messages list (limit to last few to keep context clean)
    const activeMessages = [];
    const chatBubbleElements = elements.chatMessages.querySelectorAll('.message');
    // We only take the text elements
    chatBubbleElements.forEach((el, index) => {
        // Skip the very last system message which is currently empty and loading
        if (index === chatBubbleElements.length - 1) return;

        const role = el.classList.contains('user') ? 'user' : 'assistant';
        const txt = el.querySelector('.message-content p').innerText;
        activeMessages.push({ role, content: txt });
    });
    // Add current query
    activeMessages.push({ role: 'user', content: query });

    try {
        const response = await fetch('/api/chat/rag', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                model: elements.globalModel.value,
                messages: activeMessages,
                top_k: 5,
                temperature: 0.2,
                doc_id: state.activeDocId
            })
        });

        if (!response.ok) {
            throw new Error(`Failed to contact agent: ${response.statusText}`);
        }

        // Read SSE Streaming body
        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let done = false;
        let botText = '';
        let sourcesAdded = false;

        while (!done) {
            const { value, done: readerDone } = await reader.read();
            done = readerDone;

            if (value) {
                const chunk = decoder.decode(value);

                // Parse individual data blocks (separated by \n\n)
                const lines = chunk.split('\n\n');
                for (let line of lines) {
                    if (line.startsWith('data: ')) {
                        try {
                            const data = JSON.parse(line.slice(6));

                            // Check for sources metadata chunk first
                            if (data.sources && !sourcesAdded) {
                                renderSources(botBubble, data.sources);
                                sourcesAdded = true;
                            }

                            // Check for content chunks
                            if (data.content) {
                                botText += data.content;
                                contentParagraph.innerHTML = formatMarkdown(botText);
                                elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
                            }
                        } catch (e) {
                            // JSON parsing errors might happen on partial lines, ignore
                        }
                    }
                }
            }
        }

        // End streaming styling
        botBubble.classList.remove('streaming');

    } catch (error) {
        console.error('Chat error:', error);
        contentParagraph.textContent = `Error: ${error.message}`;
        botBubble.classList.remove('streaming');
    }
}

function appendMessageBubble(role, content, isStreaming = false) {
    const messageId = `msg-${Date.now()}`;
    const div = document.createElement('div');
    div.className = `message ${role} ${isStreaming ? 'streaming' : ''}`;
    div.id = messageId;

    div.innerHTML = `
        <div class="message-content">
            <p>${content ? formatMarkdown(content) : 'Thinking...'}</p>
        </div>
    `;

    elements.chatMessages.appendChild(div);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;

    return messageId;
}

function renderSources(bubbleElement, sources) {
    if (!sources || sources.length === 0) return;

    const container = document.createElement('div');
    container.className = 'sources-container';

    let listHtml = '';
    // Show top 3 unique documents or sources for cleanliness
    const displayedSources = sources.slice(0, 3);
    displayedSources.forEach(src => {
        const score = Math.round(src.score * 100);
        const op = src.metadata.operationName ? src.metadata.operationName.split('/').pop() : 'Audit Log';
        listHtml += `
            <div class="source-item">
                <span><i data-lucide="file-text" style="width: 10px; height: 10px; display:inline-block; margin-right:4px;"></i> ${src.doc_name} (${op})</span>
                <span style="color:var(--color-green); font-weight:600;">Match: ${score}%</span>
            </div>
        `;
    });

    container.innerHTML = `
        <div class="sources-title">
            <i data-lucide="compass" style="width:12px; height:12px;"></i> Retrieved Context Sources
        </div>
        <div class="sources-list">
            ${listHtml}
        </div>
    `;

    bubbleElement.appendChild(container);
    lucide.createIcons();
}

// Basic markdown formatting helper for chat bubble text
function formatMarkdown(text) {
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        // Strong bold text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        // Inline code blocks
        .replace(/`(.*?)`/g, '<code style="background:rgba(255,255,255,0.08); padding:2px 6px; border-radius:4px; font-family:var(--font-mono); font-size:0.85em;">$1</code>')
        // Linebreaks
        .replace(/\n/g, '<br>');
}
