/* VERITAS frontend */

const API = '';

// ── utils ─────────────────────────────────────────────────────────────────

function trustColor(score) {
  if (score >= 90) return 'var(--elite)';
  if (score >= 75) return 'var(--trusted)';
  if (score >= 60) return 'var(--developing)';
  if (score >= 40) return 'var(--cautious)';
  return 'var(--flagged)';
}

function pnlHtml(val) {
  if (val === null || val === undefined) return '<span style="color:var(--text-dim)">—</span>';
  const cls = val >= 0 ? 'pnl-pos' : 'pnl-neg';
  return `<span class="${cls}">${val >= 0 ? '+' : ''}${val.toFixed(2)} USDT</span>`;
}

function ratingBadge(r) {
  return `<span class="rating ${r}">${r}</span>`;
}

function severityBadge(s) {
  return `<span class="severity ${s}">${s}</span>`;
}

function strategyTag(s) {
  return `<span class="strategy-tag">${s.replace(/_/g, ' ')}</span>`;
}

let toastTimer;
function toast(msg, type = 'info') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `show ${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = ''; }, 3500);
}

// ── page routing ──────────────────────────────────────────────────────────

let previousPage = 'dashboard';

function showPage(name) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const page = document.getElementById(`page-${name}`);
  if (page) page.classList.add('active');

  // update nav active state
  document.getElementById('nav-dashboard').classList.toggle('active', name === 'dashboard');
  document.getElementById('nav-agents').classList.toggle('active', name === 'agents');
}

// Nav clicks — only intercept the two SPA links, let Activity Log navigate normally
document.getElementById('nav-dashboard').addEventListener('click', function(e) {
  e.preventDefault();
  showPage('dashboard');
  loadDashboard();
});

document.getElementById('nav-agents').addEventListener('click', function(e) {
  e.preventDefault();
  showPage('agents');
  loadAgentsPage();
});

// Back button — returns to wherever the user came from
document.getElementById('btn-back').addEventListener('click', function() {
  showPage(previousPage);
  if (previousPage === 'dashboard') loadDashboard();
  else if (previousPage === 'agents') loadAgentsPage();
});

// ── dashboard ─────────────────────────────────────────────────────────────

async function loadDashboard() {
  await Promise.all([loadStats(), loadLeaderboard(), loadAllocation()]);
}

async function loadStats() {
  try {
    const r = await fetch(`${API}/api/stats`);
    const d = await r.json();
    document.getElementById('stat-agents').textContent    = d.total_agents;
    document.getElementById('stat-avg-trust').textContent = d.avg_trust_score;
    document.getElementById('stat-violations').textContent = d.total_violations;
    document.getElementById('stat-high-viol').textContent  =
      d.high_violations > 0 ? `${d.high_violations} high severity` : 'none critical';
  } catch (e) { console.error('stats error', e); }
}

async function loadLeaderboard() {
  const wrap = document.getElementById('leaderboard-wrap');
  try {
    const r = await fetch(`${API}/api/leaderboard`);
    const d = await r.json();
    wrap.innerHTML = renderLeaderboard(d.entries);
    wrap.querySelectorAll('tbody tr').forEach(row => {
      row.addEventListener('click', () => {
        previousPage = 'dashboard';
        loadPassport(row.dataset.agentId);
      });
    });
  } catch (e) {
    wrap.innerHTML = `<div class="empty">Failed to load leaderboard.</div>`;
  }
}

function renderLeaderboard(entries) {
  if (!entries || !entries.length) return '<div class="empty">No agents yet.</div>';
  const rows = entries.map((e, i) => {
    const rankClass = i < 3 ? `r${i + 1}` : '';
    const color = trustColor(e.trust_score);
    return `
      <tr data-agent-id="${e.agent_id}" style="cursor:pointer">
        <td><span class="rank-badge ${rankClass}">${e.rank}</span></td>
        <td>
          <div class="agent-name">${e.name}</div>
          <div style="margin-top:3px">${strategyTag(e.strategy_type)}</div>
        </td>
        <td>
          <div class="trust-bar-wrap">
            <div class="trust-bar">
              <div class="trust-bar-fill" style="width:${Math.round(e.trust_score)}%;background:${color}"></div>
            </div>
            <span class="trust-score" style="color:${color}">${e.trust_score.toFixed(1)}</span>
          </div>
        </td>
        <td>${ratingBadge(e.reliability_rating)}</td>
        <td>${(e.win_rate * 100).toFixed(1)}%</td>
        <td>${pnlHtml(e.total_pnl)}</td>
        <td style="color:var(--text-muted)">${e.total_trades}</td>
        <td>${e.violation_count > 0
          ? `<span style="color:var(--flagged);font-weight:700">${e.violation_count}</span>`
          : `<span style="color:var(--text-dim)">0</span>`}
        </td>
      </tr>`;
  }).join('');

  return `
    <table>
      <thead>
        <tr>
          <th>#</th><th>Agent</th><th>Trust Score</th>
          <th>Rating</th><th>Win Rate</th><th>Total PnL</th>
          <th>Trades</th><th>Violations</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>`;
}

async function loadAllocation() {
  const wrap = document.getElementById('allocation-wrap');
  try {
    const r = await fetch(`${API}/api/allocation`);
    const d = await r.json();
    wrap.innerHTML = d.recommendations.map(r => {
      const barW = Math.round(Math.min(r.recommended_pct / 40 * 100, 100));
      const pctColor = r.recommended_pct > 0 ? 'var(--accent)' : 'var(--text-dim)';
      return `
        <div style="margin-bottom:1.25rem">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <div>
              <span style="font-weight:600">${r.agent_name}</span>
              <span style="margin-left:8px">${ratingBadge(r.reliability_rating)}</span>
            </div>
            <span style="font-weight:700;color:${pctColor}">${r.recommended_pct.toFixed(1)}%</span>
          </div>
          <div class="alloc-bar">
            <div class="alloc-bar-fill" style="width:${barW}%;background:${pctColor}"></div>
          </div>
          <div style="font-size:11px;color:var(--text-muted);margin-top:4px">${r.rationale}</div>
        </div>`;
    }).join('');
  } catch (e) {
    wrap.innerHTML = `<div class="empty">Failed to load allocation.</div>`;
  }
}

// ── agents page ───────────────────────────────────────────────────────────

async function loadAgentsPage() {
  const grid = document.getElementById('agents-grid');
  grid.innerHTML = '<div class="loading">Loading agents…</div>';
  try {
    const r = await fetch(`${API}/api/leaderboard`);
    const d = await r.json();
    if (!d.entries || !d.entries.length) {
      grid.innerHTML = '<div class="empty">No agents found.</div>';
      return;
    }
    grid.style.display = 'grid';
    grid.style.gridTemplateColumns = 'repeat(auto-fill, minmax(300px, 1fr))';
    grid.style.gap = '1rem';
    grid.innerHTML = d.entries.map(e => {
      const color = trustColor(e.trust_score);
      return `
        <div class="card" style="cursor:pointer;transition:border-color 0.2s"
             onmouseover="this.style.borderColor='var(--accent)'"
             onmouseout="this.style.borderColor='var(--border)'"
             onclick="openPassportFromAgents('${e.agent_id}')">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:1rem">
              <div>
                <div style="font-weight:700;font-size:1rem">${e.name}</div>
                <div style="margin-top:4px">${strategyTag(e.strategy_type)}</div>
              </div>
              <div style="text-align:right">
                <div style="font-size:1.8rem;font-weight:800;color:${color};line-height:1">${e.trust_score.toFixed(1)}</div>
                <div style="font-size:10px;color:var(--text-muted)">TRUST SCORE</div>
              </div>
            </div>
            <div style="margin-bottom:0.75rem">${ratingBadge(e.reliability_rating)}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;font-size:13px">
              <div>
                <div style="color:var(--text-muted);font-size:11px">Win Rate</div>
                <div style="font-weight:600">${(e.win_rate * 100).toFixed(1)}%</div>
              </div>
              <div>
                <div style="color:var(--text-muted);font-size:11px">Total PnL</div>
                ${pnlHtml(e.total_pnl)}
              </div>
              <div>
                <div style="color:var(--text-muted);font-size:11px">Trades</div>
                <div style="font-weight:600">${e.total_trades}</div>
              </div>
              <div>
                <div style="color:var(--text-muted);font-size:11px">Violations</div>
                <div style="font-weight:600;color:${e.violation_count > 0 ? 'var(--flagged)' : 'var(--text-muted)'}">${e.violation_count}</div>
              </div>
            </div>
            <div style="margin-top:1rem;padding-top:0.75rem;border-top:1px solid var(--border);
                        font-size:12px;color:var(--accent)">View Passport →</div>
          </div>
        </div>`;
    }).join('');
  } catch (e) {
    grid.innerHTML = '<div class="empty">Failed to load agents.</div>';
  }
}

function openPassportFromAgents(agentId) {
  previousPage = 'agents';
  loadPassport(agentId);
}

// ── passport ──────────────────────────────────────────────────────────────

let passportChart = null;

async function loadPassport(agentId) {
  showPage('passport');
  const wrap = document.getElementById('passport-content');
  wrap.innerHTML = '<div class="loading">Loading passport…</div>';
  if (passportChart) { passportChart.destroy(); passportChart = null; }

  try {
    const r = await fetch(`${API}/api/agents/${agentId}/passport`);
    if (!r.ok) throw new Error('not found');
    const p = await r.json();
    wrap.innerHTML = renderPassport(p);
    renderHistoryChart(p.trust_history);
  } catch (e) {
    wrap.innerHTML = `<div class="empty">Could not load passport.</div>`;
  }
}

function renderPassport(p) {
  const color = trustColor(p.trust_score);
  const vs    = p.violation_summary || {};

  const scoreRows = [
    ['PnL Consistency',     p.pnl_consistency,     25],
    ['Strategy Discipline', p.strategy_discipline, 25],
    ['Risk Management',     p.risk_management,     25],
    ['Recovery Capability', p.recovery_capability, 15],
  ].map(([label, val, max]) => `
    <div class="score-row">
      <span class="score-label-text">${label}</span>
      <div class="score-bar-wrap">
        <div class="score-bar">
          <div class="score-bar-fill" style="width:${Math.round((val / max) * 100)}%"></div>
        </div>
      </div>
      <span class="score-val">${val.toFixed(1)} / ${max}</span>
    </div>`).join('');

  const violRows = (p.violations || []).slice(-10).map(v => `
    <tr>
      <td style="color:var(--text-muted);font-size:12px">${(v.timestamp || '').slice(0, 19)}</td>
      <td>${v.type.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}</td>
      <td>${severityBadge(v.severity)}</td>
      <td style="color:var(--text-muted);font-size:12px">${v.description}</td>
    </tr>`).join('');

  const pnlClass = p.total_pnl >= 0 ? 'pnl-pos' : 'pnl-neg';

  return `
    <div class="card" style="margin-bottom:1.5rem">
      <div class="passport-hero">
        <div>
          <div class="passport-name">${p.name}</div>
          <div class="passport-meta">${p.strategy_type.replace(/_/g,' ')} &nbsp;·&nbsp; Since ${(p.created_at || '').slice(0,10)}</div>
          <div style="margin-top:12px">${ratingBadge(p.reliability_rating)}</div>
          <div class="viol-summary" style="margin-top:8px">
            <span class="severity low">${vs.low || 0} Low</span>
            <span class="severity medium">${vs.medium || 0} Med</span>
            <span class="severity high">${vs.high || 0} High</span>
          </div>
        </div>
        <div class="trust-score-big">
          <div class="score-num" style="color:${color}">${p.trust_score.toFixed(1)}</div>
          <div class="score-label">TRUST SCORE</div>
          <div style="font-size:11px;color:var(--text-muted);margin-top:8px">
            Peak <strong>${(p.score_peak || 0).toFixed(1)}</strong>
            &nbsp;·&nbsp;
            Low <strong>${(p.score_trough || 0).toFixed(1)}</strong>
          </div>
        </div>
      </div>
    </div>

    <div class="passport-grid">
      <div class="card">
        <div class="card-header"><span class="card-title">Score Breakdown</span></div>
        <div class="card-body">${scoreRows}</div>
      </div>

      <div class="card">
        <div class="card-header"><span class="card-title">Performance Record</span></div>
        <div class="card-body">
          <div class="metrics-grid">
            <div class="metric-item">
              <span class="m-label">Total Trades</span>
              <span class="m-value">${p.total_trades}</span>
            </div>
            <div class="metric-item">
              <span class="m-label">Verified</span>
              <span class="m-value">${p.verified_trades}
                <span style="color:var(--text-muted);font-weight:400">
                  (${((p.verification_rate || 0) * 100).toFixed(1)}%)
                </span>
              </span>
            </div>
            <div class="metric-item">
              <span class="m-label">Win Rate</span>
              <span class="m-value">${((p.win_rate || 0) * 100).toFixed(1)}%</span>
            </div>
            <div class="metric-item">
              <span class="m-label">Total PnL</span>
              <span class="m-value ${pnlClass}">
                ${p.total_pnl >= 0 ? '+' : ''}${(p.total_pnl || 0).toFixed(2)} USDT
              </span>
            </div>
            <div class="metric-item">
              <span class="m-label">Max Leverage</span>
              <span class="m-value">${(p.max_leverage_used || 0).toFixed(1)}x</span>
            </div>
            <div class="metric-item">
              <span class="m-label">Stability</span>
              <span class="m-value">${(p.stability_score || 0).toFixed(1)} / 100</span>
            </div>
          </div>
        </div>
      </div>

      <div class="card" style="grid-column:1/-1">
        <div class="card-header"><span class="card-title">Trust Score History</span></div>
        <div class="card-body">
          <div class="chart-wrap"><canvas id="history-chart"></canvas></div>
        </div>
      </div>
    </div>

    ${violRows ? `
    <div class="card" style="margin-top:1.5rem">
      <div class="card-header">
        <span class="card-title" style="color:var(--flagged)">Violation Log</span>
      </div>
      <table>
        <thead><tr><th>Time</th><th>Type</th><th>Severity</th><th>Description</th></tr></thead>
        <tbody>${violRows}</tbody>
      </table>
    </div>` : ''}`;
}

function renderHistoryChart(history) {
  if (!history || !history.length) return;
  const ctx = document.getElementById('history-chart');
  if (!ctx) return;
  passportChart = new Chart(ctx, {
    type: 'line',
    data: {
      labels: history.map(h => (h.timestamp || '').slice(5, 10)),
      datasets: [{
        data: history.map(h => h.trust_score),
        borderColor: '#4f9cf9',
        backgroundColor: '#4f9cf911',
        borderWidth: 2,
        pointRadius: 3,
        pointBackgroundColor: '#4f9cf9',
        fill: true,
        tension: 0.3,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: '#4a5568', font: { size: 11 } }, grid: { color: '#1e1e3a' } },
        y: { min: 0, max: 100, ticks: { color: '#4a5568', font: { size: 11 } }, grid: { color: '#1e1e3a' } },
      },
    },
  });
}

// ── demo ──────────────────────────────────────────────────────────────────

const demoLog  = document.getElementById('demo-log');
const btnTrig  = document.getElementById('btn-trigger');
const btnReset = document.getElementById('btn-reset');

function logLine(msg, cls = 'info') {
  const ts = new Date().toLocaleTimeString();
  demoLog.innerHTML += `<div class="log-line"><span class="ts">[${ts}]</span> <span class="${cls}">${msg}</span></div>`;
  demoLog.scrollTop = demoLog.scrollHeight;
}

btnTrig.addEventListener('click', async () => {
  btnTrig.disabled = true;
  demoLog.classList.add('visible');
  demoLog.innerHTML = '';

  logLine('Receiving trade event from Agent Alpha…', 'info');
  await delay(600);
  logLine('Event: BTCUSDT LONG | size=2000 | leverage=8x', 'warn');
  await delay(500);
  logLine('Running behavior verification…', 'info');
  await delay(700);

  try {
    const r = await fetch(`${API}/api/demo/trigger-violation`, { method: 'POST' });
    const d = await r.json();

    logLine(`Verification: ${d.verified ? 'VERIFIED' : 'UNVERIFIED'}`, d.verified ? 'ok' : 'err');
    await delay(400);
    logLine(`Reason: ${d.verification_reason}`, 'warn');
    await delay(400);

    for (const v of d.violations) {
      logLine(`VIOLATION [${v.severity.toUpperCase()}] — ${v.type.replace(/_/g,' ')}: ${v.description}`, 'err');
      await delay(300);
    }

    await delay(400);
    const delta = d.score_delta;
    logLine(`Trust: ${d.trust_score_before?.toFixed(1)} → ${d.trust_score_after.toFixed(1)}  (${delta > 0 ? '+' : ''}${delta.toFixed(1)})`, delta < 0 ? 'err' : 'ok');
    await delay(500);
    logLine('Leaderboard reordering…', 'info');
    await delay(400);
    logLine('Allocation shifted — Alpha removed from portfolio.', 'warn');
    await delay(300);
    logLine('Violation recorded permanently to passport.', 'err');

    await delay(500);
    await loadDashboard();
    toast(`Trust dropped ${d.trust_score_before?.toFixed(1)} → ${d.trust_score_after.toFixed(1)}`, 'error');
  } catch (e) {
    logLine('Error: ' + e.message, 'err');
    toast('Demo failed — click Reset first', 'error');
  }

  btnTrig.disabled = false;
});

btnReset.addEventListener('click', async () => {
  btnReset.disabled = true;
  demoLog.classList.add('visible');
  demoLog.innerHTML = '';
  logLine('Resetting to initial state…', 'info');
  try {
    await fetch(`${API}/api/demo/reset`, { method: 'POST' });
    await delay(400);
    logLine('3 agents restored.', 'ok');
    await delay(300);
    logLine('Ready. Click Trigger Violation to run the demo.', 'info');
    await loadDashboard();
    toast('Demo reset — ready', 'info');
  } catch (e) {
    logLine('Reset failed: ' + e.message, 'err');
  }
  btnReset.disabled = false;
});

function delay(ms) { return new Promise(r => setTimeout(r, ms)); }

// ── init ──────────────────────────────────────────────────────────────────
loadDashboard();
