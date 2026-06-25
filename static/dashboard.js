/* Dashboard page logic */

function trustColor(s) {
  if (s >= 90) return 'var(--elite)';
  if (s >= 75) return 'var(--trusted)';
  if (s >= 60) return 'var(--developing)';
  if (s >= 40) return 'var(--cautious)';
  return 'var(--flagged)';
}

function ratingBadge(r) { return `<span class="rating ${r}">${r}</span>`; }

function pnlHtml(v) {
  if (v === null || v === undefined) return '<span style="color:var(--text-dim)">—</span>';
  const c = v >= 0 ? 'pnl-pos' : 'pnl-neg';
  return `<span class="${c}">${v >= 0 ? '+' : ''}${v.toFixed(2)} USDT</span>`;
}

// ── Stats ───────────────────────────────────────────────────────────────────
async function loadStats() {
  try {
    const d = await fetch('/api/stats').then(r => r.json());
    document.getElementById('stat-agents').textContent = d.total_agents;
    document.getElementById('stat-avg').textContent    = d.avg_trust_score;
    document.getElementById('stat-viol').textContent   = d.total_violations;
    document.getElementById('stat-high').textContent   =
      d.high_violations > 0 ? `${d.high_violations} high severity` : 'none critical';
  } catch(e) { console.error('stats', e); }
}

// ── Leaderboard ─────────────────────────────────────────────────────────────
async function loadLeaderboard() {
  const wrap = document.getElementById('leaderboard-wrap');
  try {
    const d = await fetch('/api/leaderboard').then(r => r.json());
    const entries = d.entries || [];
    if (!entries.length) { wrap.innerHTML = '<div class="empty">No agents yet.</div>'; return; }

    const rows = entries.map((e, i) => {
      const color    = trustColor(e.trust_score);
      const rankCls  = i < 3 ? `r${i+1}` : '';
      return `
        <tr onclick="location.href='/static/passport.html?id=${e.agent_id}'" style="cursor:pointer">
          <td><span class="rank-badge ${rankCls}">${e.rank}</span></td>
          <td>
            <div style="font-weight:600">${e.name}</div>
            <div style="margin-top:3px"><span class="strategy-tag">${e.strategy_type.replace(/_/g,' ')}</span></div>
          </td>
          <td>
            <div style="display:flex;align-items:center;gap:8px">
              <div class="trust-bar" style="flex:1">
                <div class="trust-bar-fill" style="width:${Math.round(e.trust_score)}%;background:${color}"></div>
              </div>
              <span style="font-weight:700;color:${color}">${e.trust_score.toFixed(1)}</span>
            </div>
          </td>
          <td>${ratingBadge(e.reliability_rating)}</td>
          <td>${(e.win_rate*100).toFixed(1)}%</td>
          <td>${pnlHtml(e.total_pnl)}</td>
          <td style="color:var(--text-muted)">${e.total_trades}</td>
          <td style="color:${e.violation_count > 0 ? 'var(--flagged)' : 'var(--text-dim)'}; font-weight:${e.violation_count > 0 ? 700 : 400}">${e.violation_count}</td>
        </tr>`;
    }).join('');

    wrap.innerHTML = `
      <div class="table-scroll-wrap">
        <table>
          <thead><tr><th>#</th><th>Agent</th><th>Trust Score</th><th>Rating</th><th>Win Rate</th><th>PnL</th><th>Trades</th><th>Violations</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  } catch(e) {
    wrap.innerHTML = '<div class="empty">Failed to load. Is the server running?</div>';
  }
}

// ── Allocation ──────────────────────────────────────────────────────────────
async function loadAllocation() {
  const wrap = document.getElementById('allocation-wrap');
  try {
    const d = await fetch('/api/allocation').then(r => r.json());
    wrap.innerHTML = (d.recommendations || []).map(r => {
      const barW    = Math.round(Math.min(r.recommended_pct / 40 * 100, 100));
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
  } catch(e) {
    wrap.innerHTML = '<div class="empty">Failed to load allocation.</div>';
  }
}

// ── Demo ────────────────────────────────────────────────────────────────────
const demoLog  = document.getElementById('demo-log');
const btnTrig  = document.getElementById('btn-trigger');
const btnReset = document.getElementById('btn-reset');

function logLine(msg, cls = 'info') {
  const ts = new Date().toLocaleTimeString();
  demoLog.innerHTML += `<div class="log-line"><span class="ts">[${ts}]</span> <span class="${cls}">${msg}</span></div>`;
  demoLog.scrollTop = demoLog.scrollHeight;
}

function delay(ms) { return new Promise(r => setTimeout(r, ms)); }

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
    const d = await fetch('/api/demo/trigger-violation', { method: 'POST' }).then(r => r.json());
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
    logLine(`Trust: ${(d.trust_score_before||0).toFixed(1)} → ${d.trust_score_after.toFixed(1)}  (${delta >= 0 ? '+' : ''}${delta.toFixed(1)})`, delta < 0 ? 'err' : 'ok');
    await delay(500);
    logLine('Leaderboard reordering…', 'info');
    await delay(400);
    logLine('Allocation shifted — Alpha removed from portfolio.', 'warn');
    await delay(300);
    logLine('Violation permanently recorded to passport.', 'err');
    await delay(500);
    await Promise.all([loadStats(), loadLeaderboard(), loadAllocation()]);
  } catch(e) {
    logLine('Error: ' + e.message, 'err');
  }
  btnTrig.disabled = false;
});

btnReset.addEventListener('click', async () => {
  btnReset.disabled = true;
  demoLog.classList.add('visible');
  demoLog.innerHTML = '';
  logLine('Resetting demo to initial state…', 'info');
  try {
    await fetch('/api/demo/reset', { method: 'POST' });
    await delay(400);
    logLine('3 agents restored.', 'ok');
    logLine('Ready — click Trigger Violation to run the demo.', 'info');
    await Promise.all([loadStats(), loadLeaderboard(), loadAllocation()]);
  } catch(e) {
    logLine('Reset failed: ' + e.message, 'err');
  }
  btnReset.disabled = false;
});

// ── Sync GetAgent Agents ─────────────────────────────────────────────────────
document.getElementById('btn-sync').addEventListener('click', async () => {
  const btn    = document.getElementById('btn-sync');
  const status = document.getElementById('sync-status');
  btn.disabled    = true;
  btn.textContent = 'Syncing…';
  status.textContent = '';
  try {
    const r = await fetch('/api/getagent/sync', { method: 'POST' });
    const d = await r.json();
    if (d.imported > 0) {
      status.textContent = `✓ ${d.imported} agent${d.imported > 1 ? 's' : ''} imported`;
      status.style.color = 'var(--elite)';
      await Promise.all([loadStats(), loadLeaderboard(), loadAllocation()]);
    } else if (d.skipped > 0) {
      status.textContent = `All ${d.skipped} agents already registered`;
      status.style.color = 'var(--text-muted)';
    } else {
      status.textContent = 'No published agents found on GetAgent';
      status.style.color = 'var(--text-muted)';
    }
  } catch(e) {
    status.textContent = 'Could not reach GetAgent API';
    status.style.color = 'var(--flagged)';
  }
  btn.disabled    = false;
  btn.textContent = 'Sync Real Agents';
});

// ── Init ────────────────────────────────────────────────────────────────────
loadStats();
loadLeaderboard();
loadAllocation();
