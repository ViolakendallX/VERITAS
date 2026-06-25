"""
GetAgent Sync — pulls published playbooks from GetAgent's public API
and registers them as VERITAS agents with seeded trust scores.
"""
import json
import urllib.request
import urllib.error
import ssl
from datetime import datetime
from typing import Optional

from core.database import models as db
from core.engines import trust_scoring

GETAGENT_LIST_URL = "https://api.bitget.com/api/v1/playbook/list"

# Map common tags to VERITAS strategy types
_TAG_MAP = {
    "trend":         "trend_following",
    "ema":           "trend_following",
    "momentum":      "momentum",
    "mean-reversion":"mean_reversion",
    "reversion":     "mean_reversion",
    "market-making": "market_making",
    "grid":          "market_making",
    "arbitrage":     "arbitrage",
}

_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode    = ssl.CERT_NONE


def fetch_published_playbooks() -> list[dict]:
    """Fetch all published playbooks from GetAgent's public API."""
    try:
        req = urllib.request.Request(GETAGENT_LIST_URL)
        with urllib.request.urlopen(req, timeout=15, context=_SSL_CTX) as resp:
            return json.loads(resp.read()) or []
    except Exception as e:
        raise RuntimeError(f"Could not reach GetAgent API: {e}")


def _infer_strategy_type(tags: list[str]) -> str:
    for tag in (tags or []):
        t = tag.lower().replace("_", "-")
        if t in _TAG_MAP:
            return _TAG_MAP[t]
        for key, val in _TAG_MAP.items():
            if key in t:
                return val
    return "trend_following"


def _seed_trust_score(agent: db.Agent, metrics: dict) -> db.TrustScore:
    """
    Bootstrap a trust score from GetAgent's official backtest metrics.
    We have no trade-level data yet so we derive components from summary stats.
    """
    win_rate       = float(metrics.get("win_rate") or 0.5)
    total_return   = float(metrics.get("total_return_pct") or 0)
    max_drawdown   = abs(float(metrics.get("max_drawdown_pct") or 20))
    total_trades   = int(metrics.get("total_trades") or 0)

    # PnL Consistency (25 pts)
    win_pts         = win_rate * 15.0
    return_stability = max(0.0, 10.0 * (1.0 - min(max_drawdown / 30.0, 1.0)))
    pnl_consistency = round(min(25.0, win_pts + return_stability), 2)

    # Strategy Discipline (25 pts) — assume clean slate, no violations
    strategy_discipline = 25.0

    # Risk Management (25 pts)
    leverage_pts   = 20.0  # assume compliant until we see violations
    drawdown_pts   = max(0.0, 5.0 * (1.0 - min(max_drawdown / 20.0, 1.0)))
    risk_management = round(min(25.0, leverage_pts + drawdown_pts), 2)

    # Recovery Capability (15 pts) — neutral, no history
    recovery_capability = 7.5

    # Stability Bonus (10 pts) — no history yet
    stability_bonus = 5.0

    base  = pnl_consistency + strategy_discipline + risk_management + recovery_capability + stability_bonus
    score = round(min(100.0, max(0.0, base)), 2)

    return db.TrustScore(
        agent_id=agent.id,
        trust_score=score,
        stability_score=80.0,
        reliability_rating=trust_scoring._reliability_rating(score),
        pnl_consistency=pnl_consistency,
        strategy_discipline=strategy_discipline,
        risk_management=risk_management,
        recovery_capability=recovery_capability,
        updated_at=db.now_iso(),
    )


def sync_agents() -> dict:
    """
    Main sync function — fetch GetAgent playbooks, register as VERITAS agents,
    seed trust scores from official metrics.
    Returns a summary of what was imported.
    """
    playbooks = fetch_published_playbooks()
    if not playbooks:
        return {"imported": 0, "skipped": 0, "agents": []}

    imported = 0
    skipped  = 0
    results  = []

    for pb in playbooks:
        strategy_id = pb.get("strategy_id") or pb.get("name")
        if not strategy_id:
            skipped += 1
            continue

        # Skip if already registered
        existing = db.get_agent(strategy_id)
        if existing:
            skipped += 1
            results.append({"id": strategy_id, "name": pb.get("display_name"), "status": "already_registered"})
            continue

        metrics = pb.get("official_metrics") or {}
        tags    = pb.get("tags") or []
        symbols = pb.get("trading_symbols") or ["BTCUSDT"]
        max_dd  = abs(float(metrics.get("max_drawdown_pct") or 20))

        agent = db.Agent(
            id=strategy_id,
            name=pb.get("display_name") or pb.get("name") or strategy_id,
            strategy_type=_infer_strategy_type(tags),
            declared_leverage_limit=5.0,
            declared_position_limit=1000.0,
            declared_max_drawdown=round(max_dd / 100, 4),
            risk_limit=1000.0,
            created_at=db.now_iso(),
        )
        db.insert_agent(agent)

        ts = _seed_trust_score(agent, metrics)
        db.upsert_trust_score(ts)

        db.append_trust_history(db.TrustScoreHistory(
            agent_id=agent.id,
            trust_score=ts.trust_score,
            reason="seeded from GetAgent official metrics",
            timestamp=db.now_iso(),
        ))

        imported += 1
        results.append({
            "id":          agent.id,
            "name":        agent.name,
            "trust_score": ts.trust_score,
            "rating":      ts.reliability_rating,
            "status":      "imported",
        })

    return {"imported": imported, "skipped": skipped, "agents": results}
