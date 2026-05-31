// Susan's Dashboard API Client
// Fetches real data from FastAPI backend

const API_BASE = window.location.origin.includes('localhost') 
    ? 'http://localhost:8000' 
    : window.location.origin;

async function apiGet(endpoint) {
    try {
        const res = await fetch(`${API_BASE}${endpoint}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return await res.json();
    } catch (err) {
        console.error(`API error ${endpoint}:`, err);
        return null;
    }
}

async function apiPost(endpoint, body = {}) {
    try {
        const res = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return await res.json();
    } catch (err) {
        console.error(`API error ${endpoint}:`, err);
        return null;
    }
}

// ─── Load Dashboard Data ──────────────────────────────────────────────────────

async function loadDashboard() {
    // Load all in parallel
    const [stats, opportunities, pipeline, leads, followups] = await Promise.all([
        apiGet('/api/stats'),
        apiGet('/api/opportunities?status=new&min_score=3&hours_back=48'),
        apiGet('/api/pipeline'),
        apiGet('/api/leads?limit=20'),
        apiGet('/api/followups?days=3')
    ]);

    if (stats) renderStatsReal(stats);
    if (opportunities) renderOpportunitiesReal(opportunities);
    if (pipeline) renderPipelineReal(pipeline);
    if (leads) renderLeadsReal(leads);
    if (followups) renderFollowupsReal(followups);
}

function renderStatsReal(stats) {
    document.getElementById('stat-new-opps').textContent = stats.new_opportunities || 0;
    document.getElementById('stat-leads-today').textContent = stats.leads_today || 0;
    document.getElementById('stat-conversion').textContent = (stats.conversion_rate || 0) + '%';
    document.getElementById('stat-followups').textContent = stats.followups_needed || 0;
}

function renderOpportunitiesReal(opportunities) {
    const container = document.getElementById('opportunities-list');
    if (!opportunities || opportunities.length === 0) {
        container.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">No new opportunities. Run a scan to find leads.</p>';
        return;
    }

    container.innerHTML = '';
    opportunities.forEach(opp => {
        const scoreClass = opp.score >= 7 ? 'score-high' : opp.score >= 5 ? 'score-med' : 'score-low';
        const timeAgo = formatTimeAgo(opp.timestamp);
        const keywords = [];
        if (opp.matched_keywords) {
            Object.values(opp.matched_keywords).forEach(arr => {
                if (Array.isArray(arr)) keywords.push(...arr);
            });
        }

        const html = `
            <div class="opportunity ${scoreClass}">
                <div class="opp-header">
                    <strong>${opp.source || 'Unknown'}</strong>
                    <span class="opp-score">Score: ${opp.score}</span>
                </div>
                <div class="opp-meta">${opp.author || 'Unknown'} • ${timeAgo}</div>
                <div class="opp-text">${opp.message_text || ''}</div>
                <div class="opp-keywords">
                    ${keywords.slice(0, 6).map(k => `<span class="keyword">${k}</span>`).join('')}
                </div>
                <div class="draft-box">
                    <h4><i class="fi fi-rr-pencil"></i> Suggested Reply</h4>
                    <div class="draft-text" id="draft-${opp.id}">${generateDraftReply(opp)}</div>
                    <div class="draft-actions">
                        <button class="btn btn-primary" onclick="useDraft('${opp.id}')">Use This</button>
                        <button class="btn btn-secondary" onclick="editDraft('${opp.id}')">Edit</button>
                        <button class="btn btn-secondary" onclick="skipOpp('${opp.id}')">Skip</button>
                    </div>
                </div>
            </div>
        `;
        container.innerHTML += html;
    });
}

function renderPipelineReal(pipeline) {
    const stages = ['new', 'contacted', 'engaged', 'audit_sent', 'converted'];
    stages.forEach(stage => {
        const count = pipeline.by_status?.[stage] || 0;
        const el = document.getElementById(`count-${stage === 'audit_sent' ? 'audit' : stage}`);
        if (el) el.textContent = count;
    });
}

function renderLeadsReal(leads) {
    const container = document.getElementById('recent-leads');
    if (!leads || leads.length === 0) {
        container.innerHTML = '<p style="color: var(--text-muted); font-size: 13px;">No leads yet.</p>';
        return;
    }

    let html = '<h3 style="margin-top: 20px; font-size: 14px; color: var(--text-secondary); margin-bottom: 12px;">Recent Leads</h3>';
    leads.slice(0, 5).forEach(lead => {
        const timeAgo = formatTimeAgo(lead.last_contact);
        html += `
            <div class="lead-item">
                <div class="lead-info">
                    <h4>${lead.name}</h4>
                    <div class="lead-meta">${lead.source} • ${timeAgo}</div>
                </div>
                <span class="lead-status status-${lead.status}">${lead.status.replace('_', ' ')}</span>
            </div>
        `;
    });
    container.innerHTML = html;
}

function renderFollowupsReal(followups) {
    const alertsBox = document.getElementById('followup-alerts');
    const list = document.getElementById('followup-list');

    if (!followups || followups.length === 0) {
        alertsBox.style.display = 'none';
        return;
    }

    alertsBox.style.display = 'block';
    list.innerHTML = followups.map(l => `
        <li>
            <strong>${l.name}</strong> — ${l.source} • last contact ${formatTimeAgo(l.last_contact)}
            <button class="btn btn-primary" style="margin-left: 10px; padding: 6px 12px; font-size: 11px;" 
                    onclick="sendFollowup('${l.id}')">Send Follow-up</button>
        </li>
    `).join('');
}

// ─── Actions ──────────────────────────────────────────────────────────────────

async function scanGroups() {
    const btn = event.target.closest('.action-card');
    btn.style.opacity = '0.5';
    const res = await apiPost('/api/scan');
    btn.style.opacity = '1';
    if (res) {
        alert('Scan triggered! Refreshing data...');
        setTimeout(loadDashboard, 2000);
    }
}

async function generateDigest() {
    const res = await apiPost('/api/digest');
    if (res && res.digest) {
        alert(res.digest.substring(0, 500) + '...');
    }
}

async function exportLeads() {
    window.open(`${API_BASE}/api/leads?limit=999`, '_blank');
}

function postValue() {
    alert('Post a value tip to groups. (Implement via Telegram/FB API)');
}

function viewTemplates() {
    alert('Reply templates library. (Implement template management)');
}

function settings() {
    alert('Dashboard settings. (Implement config panel)');
}

// ─── Opportunity Actions ──────────────────────────────────────────────────────

async function useDraft(oppId) {
    const draftEl = document.getElementById(`draft-${oppId}`);
    const draftText = draftEl ? draftEl.textContent : '';
    const res = await apiPost(`/api/opportunities/${oppId}/draft`, { draft_text: draftText });
    if (res) {
        alert('Draft saved! Marked as replied.');
        loadDashboard();
    }
}

async function editDraft(oppId) {
    const draftEl = document.getElementById(`draft-${oppId}`);
    if (!draftEl) return;
    const newText = prompt('Edit draft:', draftEl.textContent);
    if (newText) {
        draftEl.textContent = newText;
    }
}

async function skipOpp(oppId) {
    const res = await apiPost(`/api/opportunities/${oppId}/skip`);
    if (res) {
        loadDashboard();
    }
}

async function sendFollowup(leadId) {
    const res = await apiPost(`/api/leads/${leadId}/followup`);
    if (res) {
        alert('Follow-up logged!');
        loadDashboard();
    }
}

// ─── Utilities ────────────────────────────────────────────────────────────────

function formatTimeAgo(isoString) {
    if (!isoString) return 'unknown';
    const date = new Date(isoString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}

function generateDraftReply(opp) {
    const name = (opp.author || 'there').split(' ')[0];
    const types = opp.type || [];
    
    if (types.includes('pricing')) {
        return `Hey ${name}! 👋\n\nSaw your post about pricing struggles. Quick tip: pick your top 5 competitors (the ones who actually steal your sales), not all of them.\n\nIf you want, I can run a quick free check on 3 competitor products — just DM me the links and I'll show you exactly what instant price alerts look like. No obligation!`;
    } else if (types.includes('fulfillment')) {
        return `Hey ${name}! 👋\n\nYour post about fulfillment caught my eye. Manual processing is a real time sink.\n\nA few sellers I know automated their workflow and cut processing time by ~80%. Happy to show you how — DM me if curious!`;
    }
    return `Hey ${name}! 👋\n\nSaw your post about ${opp.matched_keywords?.pain?.[0] || 'e-commerce'}. We've helped 50+ sellers with similar challenges. Happy to share what worked — DM me if you're curious!`;
}

// ─── Init ─────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', loadDashboard);
// Refresh every 60 seconds
setInterval(loadDashboard, 60000);
