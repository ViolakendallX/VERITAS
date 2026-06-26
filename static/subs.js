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

/** Get all monitored agents from local store */
function getSubscriptions() {
  return _getLocal();
}

/** Check if agent is being monitored */
function isSubscribed(agentId) {
  return _getLocal().some(s => s.agent_id === agentId);
}

/** Get set of monitored agent IDs */
function getSubscribedIds() {
  return new Set(_getLocal().map(s => s.agent_id));
}

/** Start monitoring an agent — saves locally AND calls API */
async function subscribeTo(agentId, agentName) {
  const entry = {
    agent_id:        agentId,
    agent_name:      agentName,
    monitored_since: new Date().toISOString(),
  };

  const existing = _getLocal().filter(s => s.agent_id !== agentId);
  existing.unshift(entry);
  _saveLocal(existing);

  try {
    await fetch('/api/subscriptions', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ agent_id: agentId, agent_name: agentName }),
    });
  } catch(e) { /* local store is enough */ }

  return entry;
}

/** Stop monitoring an agent */
async function unsubscribeFrom(agentId) {
  _saveLocal(_getLocal().filter(s => s.agent_id !== agentId));
  try {
    await fetch(`/api/subscriptions/${agentId}`, { method: 'DELETE' });
  } catch(e) { /* best effort */ }
}

/** Fetch full portfolio data — merges leaderboard trust scores with monitored agents */
async function getPortfolio() {
  const local = _getLocal();
  if (!local.length) return [];

  try {
    const [leaderRes, actRes] = await Promise.all([
      fetch('/api/leaderboard'),
      fetch('/api/events/recent'),
    ]);
    const leaderData = await leaderRes.json();
    const actData    = await actRes.json();
    const entries    = leaderData.entries || [];
    const activities = actData.events    || [];

    const leaderMap = Object.fromEntries(entries.map(e => [e.agent_id, e]));
    const actMap    = {};
    for (const a of activities) {
      if (!actMap[a.agent_id]) actMap[a.agent_id] = a;
    }

    return local.map(item => {
      const entry = leaderMap[item.agent_id] || {};
      return {
        ...item,
        trust_score:        entry.trust_score         ?? 0,
        reliability_rating: entry.reliability_rating  ?? '—',
        total_pnl:          entry.total_pnl           ?? 0,
        win_rate:           entry.win_rate            ?? 0,
        total_trades:       entry.total_trades        ?? 0,
        violations:         entry.violation_count     ?? 0,
        last_activity:      actMap[item.agent_id]     ?? null,
      };
    });
  } catch(e) {
    return local.map(s => ({
      ...s,
      trust_score: 0, reliability_rating: '—',
      total_pnl: 0, win_rate: 0, total_trades: 0,
      violations: 0, last_activity: null,
    }));
  }
}
