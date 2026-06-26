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
          <div class="intel-bar">
            <div class="intel-bar-fill" style="width:${barW}%;background:${pctColor}"></div>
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

// ── My Playbook Monitor ───────────────────────────────────────────────────────
async function loadPlaybook() {
  const card = document.getElementById('playbook-card');
  const body = document.getElementById('playbook-body');
  try {
    const r = await fetch('/api/monitor');
    const d = await r.json();

    if (d.status === 'not_configured') {
      body.innerHTML = `
        <div style="display:flex;align-items:center;gap:1rem;flex-wrap:wrap">
          <div style="font-size:1.5rem">🔌</div>
          <div>
            <div style="font-size:13px;color:var(--text-muted)">Add <code style="color:var(--accent)">GETAGENT_PLAYBOOK_ID</code> and <code style="color:var(--accent)">GETAGENT_API_KEY</code> to your Vercel environment variables to connect your live playbook.</div>
          </div>
        </div>`;
      return;
    }

    const trust      = Number(d.trust_score) || 0;
    const pnl        = Number(d.pnl)         || 0;
    const winRate    = Number(d.win_rate)     || 0;
    const trades     = Number(d.total_trades) || 0;
    const drawdown   = Number(d.max_drawdown) || 0;
    const riskLvl    = Number(d.risk_level)   || 0;
    const sharpe     = d.sharpe_ratio ? Number(d.sharpe_ratio) : null;
    const rating     = d.reliability_rating   || '—';
    const alloc      = d.recommended_allocation || '—';
    const agentName  = d.name                 || 'My Playbook';
    const agentId    = d.id                   || '';

    const scoreColor = trust >= 75 ? 'var(--elite)' : trust >= 60 ? 'var(--developing)' : 'var(--flagged)';
    const pnlColor   = pnl  >= 0  ? 'var(--elite)' : 'var(--flagged)';

    body.innerHTML = `
      <div style="display:grid;grid-template-columns:auto 1fr;gap:1.5rem;align-items:start;flex-wrap:wrap">
        <div style="text-align:center;background:#050f05;border:1px solid #1a3a1a;
                    border-radius:10px;padding:1rem 1.5rem;min-width:110px">
          <div style="font-size:2.5rem;font-weight:800;color:${scoreColor};line-height:1">${trust}</div>
          <div style="font-size:9px;color:var(--text-muted);letter-spacing:0.1em;margin-top:4px">TRUST SCORE</div>
          <div style="margin-top:8px"><span class="rating ${rating}">${rating}</span></div>
        </div>
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:0.75rem">
            <span style="font-weight:700;font-size:1.1rem">${agentName}</span>
            <span style="font-size:10px;color:var(--accent);font-weight:700;background:var(--accent-dim);
                         padding:2px 8px;border-radius:20px">MY PLAYBOOK</span>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:0.75rem">
            <div><div style="font-size:10px;color:var(--text-muted)">Return</div>
              <div style="font-weight:700;color:${pnlColor}">${pnl >= 0 ? '+' : ''}${pnl.toFixed(3)}%</div></div>
            <div><div style="font-size:10px;color:var(--text-muted)">Win Rate</div>
              <div style="font-weight:700">${winRate.toFixed(1)}%</div></div>
            <div><div style="font-size:10px;color:var(--text-muted)">Total Trades</div>
              <div style="font-weight:700">${trades}</div></div>
            <div><div style="font-size:10px;color:var(--text-muted)">Max Drawdown</div>
              <div style="font-weight:700">${drawdown.toFixed(3)}%</div></div>
            ${sharpe !== null ? `<div><div style="font-size:10px;color:var(--text-muted)">Sharpe</div>
              <div style="font-weight:700">${sharpe.toFixed(2)}</div></div>` : ''}
            <div><div style="font-size:10px;color:var(--text-muted)">Risk Level</div>
              <div style="font-weight:700">${riskLvl}/10</div></div>
            <div><div style="font-size:10px;color:var(--text-muted)">Recommended</div>
              <div style="font-weight:700;color:var(--elite)">${alloc}</div></div>
          </div>
          ${agentId ? `
          <div style="margin-top:1rem;display:flex;gap:0.5rem">
            <a href="/static/passport.html?id=${agentId}" class="btn btn-ghost"
               style="font-size:12px;padding:6px 12px;text-decoration:none">View Passport</a>
            <a href="/static/agents.html" class="btn btn-primary"
               style="font-size:12px;padding:6px 12px;text-decoration:none">Monitor</a>
          </div>` : ''}
        </div>
      </div>`;
  } catch(e) {
    if (card) card.style.display = 'none';
  }
}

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

// ── Live Trade Feed ───────────────────────────────────────────────────────────
const TYPE_COLORS = {
  BUY:'#00e676', SELL:'#ef4444', LONG:'#00e676', SHORT:'#ef4444', CLOSE:'#6b7a6b'
};

async function loadLiveFeed() {
  const feed = document.getElementById('live-feed');
  try {
    const r = await fetch('/api/events/recent');
    const d = await r.json();
    const events = d.events || [];

    if (!events.length) {
      feed.innerHTML = `
        <div style="text-align:center;padding:1.5rem;color:var(--text-muted);font-size:13px">
          No trade events yet.<br>
          <span style="font-size:11px;color:var(--text-dim)">
            GetAgent will send events here when agents trade.
          </span>
        </div>`;
      return;
    }

    feed.innerHTML = events.map(e => {
      const c    = TYPE_COLORS[e.trade_type] || 'var(--text-muted)';
      const pnl  = e.pnl !== null && e.pnl !== undefined
        ? `<span style="color:${e.pnl >= 0 ? 'var(--elite)' : 'var(--flagged)'}">
             ${e.pnl >= 0 ? '+' : ''}${e.pnl.toFixed(2)} USDT
           </span>`
        : `<span style="color:var(--text-dim)">Open</span>`;
      const time = (e.timestamp || '').slice(0, 16).replace('T', ' ');
      return `
        <div style="display:flex;align-items:center;gap:1rem;padding:0.6rem 0;
                    border-bottom:1px solid #0d1a0d;flex-wrap:wrap">
          <span style="background:${c}18;color:${c};padding:2px 10px;border-radius:20px;
                       font-size:11px;font-weight:700;min-width:52px;text-align:center">
            ${e.trade_type}
          </span>
          <span style="font-weight:600;min-width:100px">${e.agent_name}</span>
          <span style="color:var(--text-muted)">${e.symbol}</span>
          <span style="color:var(--text-muted);font-size:12px">${Number(e.position_size).toLocaleString()} USDT</span>
          <span>${pnl}</span>
          <span style="color:var(--text-dim);font-size:11px;margin-left:auto">${time}</span>
        </div>`;
    }).join('');
  } catch(e) { console.error('live feed', e); }
}

async function sendTestEvent() {
  const btn = event.target;
  btn.disabled = true;
  btn.textContent = 'Sending…';
  try {
    const agents = ['agent-alpha-001', 'agent-beta-002', 'agent-gamma-003'];
    const types  = ['LONG', 'SHORT', 'BUY', 'SELL'];
    const symbols= ['BTCUSDT', 'ETHUSDT', 'SOLUSDT'];
    const agentId = agents[Math.floor(Math.random() * agents.length)];
    const payload = {
      agent_id:      agentId,
      agent_name:    agentId === 'agent-alpha-001' ? 'Agent Alpha'
                   : agentId === 'agent-beta-002'  ? 'Agent Beta' : 'Agent Gamma',
      trade_type:    types[Math.floor(Math.random() * types.length)],
      symbol:        symbols[Math.floor(Math.random() * symbols.length)],
      position_size: Math.round(Math.random() * 900 + 100),
      leverage:      Math.round(Math.random() * 4 + 1),
      pnl:           Math.round((Math.random() * 200 - 80) * 100) / 100,
    };
    await fetch('/api/webhook/trade', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload),
    });
    await loadLiveFeed();
    await Promise.all([loadStats(), loadLeaderboard()]);
  } catch(e) { console.error(e); }
  btn.disabled    = false;
  btn.textContent = 'Send Test Event';
}

// ── Init ────────────────────────────────────────────────────────────────────
loadStats();
loadLeaderboard();
loadAllocation();
loadPlaybook();
loadLiveFeed();

// Auto-refresh live feed every 10 seconds
setInterval(loadLiveFeed, 10000);
