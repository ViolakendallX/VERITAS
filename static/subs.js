/**
 * VERITAS Subscription Store
 * localStorage is the source of truth on the client side.
 * API calls are made in parallel but localStorage wins for display.
 * This bridges Vercel's stateless serverless limitation until a
 * persistent database (Supabase) is connected.
 */

const SUBS_KEY = 'veritas_subscriptions';

function _getLocal() {
  try { return JSON.parse(localStorage.getItem(SUBS_KEY) || '[]'); }
  catch { return []; }
}

function _saveLocal(subs) {
  localStorage.setItem(SUBS_KEY, JSON.stringify(subs));
}

/** Get all subscriptions — local store is authoritative */
function getSubscriptions() {
  return _getLocal();
}

/** Check if agent is subscribed */
function isSubscribed(agentId) {
  return _getLocal().some(s => s.agent_id === agentId);
}

/** Get set of subscribed agent IDs */
function getSubscribedIds() {
  return new Set(_getLocal().map(s => s.agent_id));
}

/** Subscribe to an agent — saves locally AND calls API */
async function subscribeTo(agentId, agentName, allocatedAmount) {
  const sub = {
    agent_id:         agentId,
    agent_name:       agentName,
    allocated_amount: allocatedAmount,
    subscribed_at:    new Date().toISOString(),
  };

  // Save locally first — instant and reliable
  const subs    = _getLocal().filter(s => s.agent_id !== agentId);
  subs.unshift(sub);
  _saveLocal(subs);

  // Also call API (best effort — Vercel may or may not persist it)
  try {
    await fetch('/api/subscriptions', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ agent_id: agentId, agent_name: agentName, allocated_amount: allocatedAmount }),
    });
  } catch(e) { /* API failed — local store is enough for demo */ }

  return sub;
}

/** Unsubscribe — removes locally AND calls API */
async function unsubscribeFrom(agentId) {
  const subs = _getLocal().filter(s => s.agent_id !== agentId);
  _saveLocal(subs);

  try {
    await fetch(`/api/subscriptions/${agentId}`, { method: 'DELETE' });
  } catch(e) { /* best effort */ }
}

/** Allocate more funds — updates locally AND calls API */
async function allocateMore(agentId, additionalAmount) {
  const subs    = _getLocal();
  const idx     = subs.findIndex(s => s.agent_id === agentId);
  if (idx < 0) throw new Error('Not subscribed');

  const prev        = subs[idx].allocated_amount;
  const newTotal    = prev + additionalAmount;
  subs[idx]         = { ...subs[idx], allocated_amount: newTotal };
  _saveLocal(subs);

  try {
    await fetch(`/api/subscriptions/${agentId}/allocate`, {
      method:  'PUT',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ additional_amount: additionalAmount }),
    });
  } catch(e) { /* best effort */ }

  return { previous_amount: prev, additional_amount: additionalAmount, new_total: newTotal };
}

/** Fetch full portfolio data — merges leaderboard trust scores with local subscriptions */
async function getPortfolio() {
  const localSubs = _getLocal();
  if (!localSubs.length) return [];

  try {
    // Leaderboard always has live trust scores, win rates, PnL — seeded on every startup
    const [leaderRes, actRes] = await Promise.all([
      fetch('/api/leaderboard'),
      fetch('/api/events/recent'),
    ]);
    const leaderData   = await leaderRes.json();
    const actData      = await actRes.json();
    const entries      = leaderData.entries || [];
    const activities   = actData.events    || [];

    // Build lookup maps
    const leaderMap = Object.fromEntries(entries.map(e => [e.agent_id, e]));
    const actMap    = {};
    for (const a of activities) {
      if (!actMap[a.agent_id]) actMap[a.agent_id] = a; // most recent per agent
    }

    return localSubs.map(local => {
      const entry = leaderMap[local.agent_id] || {};
      return {
        ...local,
        trust_score:        entry.trust_score         ?? 0,
        reliability_rating: entry.reliability_rating  ?? '—',
        total_pnl:          entry.total_pnl           ?? 0,
        win_rate:           entry.win_rate            ?? 0,
        total_trades:       entry.total_trades        ?? 0,
        violations:         entry.violation_count     ?? 0,
        last_activity:      actMap[local.agent_id]    ?? null,
      };
    });
  } catch(e) {
    return localSubs.map(s => ({
      ...s,
      trust_score: 0, reliability_rating: '—',
      total_pnl: 0, win_rate: 0, total_trades: 0,
      violations: 0, last_activity: null,
    }));
  }
}
