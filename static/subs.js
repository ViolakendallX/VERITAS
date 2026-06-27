/**
 * VERITAS Monitored Agent Store
 * localStorage is the source of truth on the client side.
 * VERITAS monitors agents — no fund management, no execution.
 */

const SUBS_KEY = 'veritas_monitored';

function _getLocal() {
  try { return JSON.parse(localStorage.getItem(SUBS_KEY) || '[]'); }
  catch { return []; }
}

function _saveLocal(subs) {
  localStorage.setItem(SUBS_KEY, JSON.stringify(subs));
}

function getSubscriptions() { return _getLocal(); }

function isSubscribed(agentId) {
  return _getLocal().some(s => s.agent_id === agentId);
}

function getSubscribedIds() {
  return new Set(_getLocal().map(s => s.agent_id));
}

async function subscribeTo(agentId, agentName) {
  const entry = { agent_id: agentId, agent_name: agentName, monitored_since: new Date().toISOString() };
  const existing = _getLocal().filter(s => s.agent_id !== agentId);
  existing.unshift(entry);
  _saveLocal(existing);
  try {
    await fetch('/api/subscriptions', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ agent_id: agentId, agent_name: agentName }),
    });
  } catch(e) {}
  return entry;
}

async function unsubscribeFrom(agentId) {
  _saveLocal(_getLocal().filter(s => s.agent_id !== agentId));
  try { await fetch(`/api/subscriptions/${agentId}`, { method: 'DELETE' }); } catch(e) {}
}

/**
 * Fetch portfolio data with a 3-source merge:
 *   1. DB leaderboard (demo agents — always populated)
 *   2. /api/monitor    (GetAgent playbook — works even when not in DB)
 *   3. /api/events/recent (last activity per agent)
 *
 * This guarantees the GetAgent playbook always shows real metrics
 * regardless of Vercel cold-start DB state.
 */
async function getPortfolio() {
  const local = _getLocal();
  if (!local.length) return [];

  try {
    const [leaderRes, actRes, monitorRes] = await Promise.all([
      fetch('/api/leaderboard'),
      fetch('/api/events/recent'),
      fetch('/api/monitor'),
    ]);

    const leaderData  = await leaderRes.json();
    const actData     = await actRes.json();
    const monitorData = monitorRes.ok ? await monitorRes.json() : {};

    const entries    = leaderData.entries || [];
    const activities = actData.events    || [];

    // Build lookup map from leaderboard (demo agents)
    const leaderMap = Object.fromEntries(entries.map(e => [e.agent_id, e]));

    // Inject GetAgent playbook data so it shows even when not in DB
    if (monitorData.status === 'live' && monitorData.id) {
      leaderMap[monitorData.id] = {
        agent_id:           monitorData.id,
        trust_score:        monitorData.trust_score        ?? 0,
        reliability_rating: monitorData.reliability_rating ?? '—',
        total_pnl:          monitorData.pnl                ?? 0,
        // win_rate from /api/monitor is 0-100; portfolio expects 0-1
        win_rate:           (monitorData.win_rate ?? 0) / 100,
        total_trades:       monitorData.total_trades       ?? 0,
        violation_count:    0,
      };
    }

    // Most recent activity per agent
    const actMap = {};
    for (const a of activities) {
      if (!actMap[a.agent_id]) actMap[a.agent_id] = a;
    }

    return local.map(item => {
      const entry = leaderMap[item.agent_id] || {};
      return {
        ...item,
        trust_score:        entry.trust_score        ?? 0,
        reliability_rating: entry.reliability_rating ?? '—',
        total_pnl:          entry.total_pnl          ?? 0,
        win_rate:           entry.win_rate            ?? 0,
        total_trades:       entry.total_trades        ?? 0,
        violations:         entry.violation_count     ?? 0,
        last_activity:      actMap[item.agent_id]     ?? null,
      };
    });
  } catch(e) {
    return local.map(s => ({
      ...s, trust_score: 0, reliability_rating: '—',
      total_pnl: 0, win_rate: 0, total_trades: 0,
      violations: 0, last_activity: null,
    }));
  }
}
