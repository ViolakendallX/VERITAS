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

/** Fetch full portfolio data — merges API trust scores with local subscriptions */
async function getPortfolio() {
  const localSubs = _getLocal();
  if (!localSubs.length) return [];

  // Get trust scores and stats from API for each subscribed agent
  try {
    const r    = await fetch('/api/subscriptions');
    const d    = await r.json();
    const api  = d.subscriptions || [];
    const map  = Object.fromEntries(api.map(s => [s.agent_id, s]));

    return localSubs.map(local => ({
      ...local,
      trust_score:        map[local.agent_id]?.trust_score        ?? 0,
      reliability_rating: map[local.agent_id]?.reliability_rating ?? '—',
      total_pnl:          map[local.agent_id]?.total_pnl          ?? 0,
      win_rate:           map[local.agent_id]?.win_rate           ?? 0,
      total_trades:       map[local.agent_id]?.total_trades       ?? 0,
      violations:         map[local.agent_id]?.violations         ?? 0,
      last_activity:      map[local.agent_id]?.last_activity      ?? null,
    }));
  } catch(e) {
    // API unreachable — return local data with zeros
    return localSubs.map(s => ({
      ...s,
      trust_score: 0, reliability_rating: '—',
      total_pnl: 0, win_rate: 0, total_trades: 0,
      violations: 0, last_activity: null,
    }));
  }
}
