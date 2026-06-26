"""
VERITAS Web Server — FastAPI backend serving the trust intelligence dashboard.
Run with: python server.py
"""
import os
import sys
import dataclasses
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel
import uvicorn

from core.database import models as db
from core.engines import trust_scoring, allocation
from core.passport.reputation import get_all_passports, get_passport
from core.leaderboard import rankings
from core.ingestion.event_processor import TradeEvent, process_trade_event


# ── startup ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if not db.get_all_agents():
        _seed()
    yield


app = FastAPI(title="VERITAS Trust Intelligence", lifespan=lifespan)
_static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")


# ── helpers ───────────────────────────────────────────────────────────────────

def _seed() -> None:
    from demo.scenario import seed_database
    seed_database()


def _j(obj: Any) -> Any:
    """Recursively convert dataclasses to dicts."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _j(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, list):
        return [_j(i) for i in obj]
    return obj


# ── routes ────────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/static/index.html")


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/leaderboard")
async def leaderboard():
    passports = get_all_passports()
    entries = rankings.by_trust(passports)

    all_ts = db.get_all_trust_scores()
    agent_names = {a.id: a.name for a in db.get_all_agents()}
    alloc = allocation.recommend(all_ts, agent_names)
    alloc_map = {r.agent_id: r.recommended_pct for r in alloc}

    result = []
    for e in entries:
        d = _j(e)
        d["recommended_pct"] = alloc_map.get(e.agent_id, 0.0)
        result.append(d)
    return {"entries": result}


@app.get("/api/agents")
async def agents():
    return {"agents": _j(db.get_all_agents())}


@app.get("/api/agents/{agent_id}/passport")
async def passport_detail(agent_id: str):
    p = get_passport(agent_id)
    if not p:
        raise HTTPException(status_code=404, detail="Agent not found")
    data = _j(p)
    data["violation_summary"] = p.violation_summary
    data["verification_rate"] = p.verification_rate
    data["score_peak"]   = p.score_peak
    data["score_trough"] = p.score_trough
    return data


@app.get("/api/allocation")
async def get_allocation():
    all_ts = db.get_all_trust_scores()
    agent_names = {a.id: a.name for a in db.get_all_agents()}
    alloc = allocation.recommend(all_ts, agent_names)
    return {"recommendations": _j(alloc)}


@app.get("/api/stats")
async def stats():
    passports = get_all_passports()
    all_violations = []
    for p in passports:
        all_violations.extend(p.violations)
    avg_trust = (
        sum(p.trust_score for p in passports) / len(passports) if passports else 0
    )
    return {
        "total_agents":     len(passports),
        "avg_trust_score":  round(avg_trust, 1),
        "total_violations": len(all_violations),
        "high_violations":  sum(1 for v in all_violations if v.severity == "high"),
    }


# ── demo endpoints ────────────────────────────────────────────────────────────

@app.post("/api/demo/seed")
async def demo_seed():
    _seed()
    return {"ok": True, "message": "Database seeded with 3 agents"}


@app.post("/api/demo/trigger-violation")
async def demo_trigger():
    agent = db.get_agent("agent-alpha-001")
    if not agent:
        raise HTTPException(status_code=400, detail="Run /api/demo/seed first")

    ts_before = db.get_trust_score("agent-alpha-001")
    score_before = ts_before.trust_score if ts_before else None

    event = TradeEvent(
        agent_id="agent-alpha-001",
        symbol="BTCUSDT",
        side="long",
        size=2000.0,
        leverage=8.0,
        pnl=-340.0,
        entry_price=67500.0,
        exit_price=64200.0,
    )
    result = process_trade_event(event)

    return {
        "agent_name":          "Agent Alpha",
        "event":               "BTCUSDT LONG — size 2000 — leverage 8x",
        "verified":            result.verified,
        "verification_reason": result.verification_reason,
        "violations": [
            {
                "type":        v.type,
                "severity":    v.severity,
                "description": v.description,
            }
            for v in result.violations_created
        ],
        "trust_score_before": score_before,
        "trust_score_after":  result.trust_score_after,
        "score_delta":        round(result.trust_score_after - (score_before or result.trust_score_after), 2),
    }


@app.post("/api/demo/reset")
async def demo_reset():
    _seed()
    return {"ok": True, "message": "Demo reset to initial state"}


# ── live trade event (manual submission) ─────────────────────────────────────

class TradeEventRequest(BaseModel):
    agent_id:    str
    symbol:      str
    side:        str
    size:        float
    leverage:    float
    pnl:         float | None = None
    entry_price: float | None = None
    exit_price:  float | None = None


@app.post("/api/events/trade")
async def submit_trade(req: TradeEventRequest):
    agent = db.get_agent(req.agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    event = TradeEvent(**req.model_dump())
    result = process_trade_event(event)
    return {
        "trade_id":            result.trade_id,
        "verified":            result.verified,
        "verification_reason": result.verification_reason,
        "violations": [
            {"type": v.type, "severity": v.severity, "description": v.description}
            for v in result.violations_created
        ],
        "trust_score_before": result.trust_score_before,
        "trust_score_after":  result.trust_score_after,
    }


# ── agent activity log ────────────────────────────────────────────────────────

class ActivityRequest(BaseModel):
    agent_id:      str
    agent_name:    str
    trade_type:    str
    symbol:        str
    position_size: float
    pnl:           float | None = None
    timestamp:     str | None = None


@app.post("/api/activities")
async def store_activity(req: ActivityRequest):
    """
    Store one agent trade activity.
    If the agent is registered in VERITAS, also runs it through
    the trust pipeline so scores update automatically.
    """
    from datetime import timezone
    timestamp = req.timestamp or db.now_iso()

    activity = db.insert_activity(db.AgentActivity(
        id=None,
        agent_id=req.agent_id,
        agent_name=req.agent_name,
        trade_type=req.trade_type,
        symbol=req.symbol,
        position_size=req.position_size,
        pnl=req.pnl,
        timestamp=timestamp,
    ))

    # Bridge: if this agent is registered in VERITAS, run trust pipeline
    trust_update = None
    registered_agent = db.get_agent(req.agent_id)
    if registered_agent:
        side = "long" if req.trade_type in ("BUY", "LONG") else "short"
        event = TradeEvent(
            agent_id=req.agent_id,
            symbol=req.symbol,
            side=side,
            size=req.position_size,
            leverage=1.0,
            pnl=req.pnl,
        )
        result = process_trade_event(event)
        trust_update = {
            "verified":           result.verified,
            "trust_score_before": result.trust_score_before,
            "trust_score_after":  result.trust_score_after,
            "violations":         len(result.violations_created),
        }

    return {"activity": _j(activity), "trust_update": trust_update}


@app.get("/api/activities")
async def get_all_activities():
    """Return all agent activities, newest first."""
    return {"activities": _j(db.get_all_activities())}


@app.get("/api/activities/{agent_id}")
async def get_agent_activities(agent_id: str):
    """Return all activities for one specific agent."""
    activities = db.get_activities_for_agent(agent_id)
    if not activities:
        raise HTTPException(status_code=404, detail=f"No activities found for: {agent_id}")
    return {"activities": _j(activities)}


# ── V2 Monitoring API ────────────────────────────────────────────────────────
# VERITAS observes only — no trade execution, no wallet management.

@app.get("/api/v2/providers")
async def v2_providers():
    """List all available agent providers."""
    from core.services.monitoring import list_providers
    return {"providers": list_providers()}


@app.get("/api/v2/agents")
async def v2_agents(provider: str = "demo"):
    """
    Fetch and score agents from the given provider.
    provider: 'demo' | 'getagent'
    Returns ranked list with trust scores and capital recommendations.
    VERITAS observes only — no execution happens here.
    """
    from core.services.monitoring import refresh_agents
    try:
        agents = await refresh_agents(provider)
        return {
            "provider": provider,
            "count":    len(agents),
            "agents":   agents,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/v2/agents/{agent_id}")
async def v2_agent_detail(agent_id: str, provider: str = "demo"):
    """Get a single agent's full snapshot with trust score."""
    from core.services.monitoring import refresh_agents
    agents = await refresh_agents(provider)
    match  = next((a for a in agents if a["id"] == agent_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Agent not found")
    return match


# ── GetAgent sync ────────────────────────────────────────────────────────────

@app.post("/api/getagent/sync")
async def sync_getagent_agents():
    """
    Pull all published playbooks from GetAgent's public API and register
    them as VERITAS agents with trust scores seeded from official metrics.
    """
    from core.getagent_sync import sync_agents
    try:
        result = sync_agents()
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/getagent/playbooks")
async def list_getagent_playbooks():
    """Fetch the raw GetAgent published playbook list (no auth needed)."""
    from core.getagent_sync import fetch_published_playbooks
    try:
        playbooks = fetch_published_playbooks()
        return {"count": len(playbooks), "playbooks": playbooks}
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


# ── subscriptions ─────────────────────────────────────────────────────────────

class SubscribeRequest(BaseModel):
    agent_id:         str
    agent_name:       str
    allocated_amount: float


@app.post("/api/subscriptions")
async def subscribe(req: SubscribeRequest):
    """Subscribe to an agent with an allocated amount."""
    agent = db.get_agent(req.agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    sub = db.subscribe(req.agent_id, req.agent_name, req.allocated_amount)
    return {"subscribed": True, "subscription": _j(sub)}


@app.delete("/api/subscriptions/{agent_id}")
async def unsubscribe(agent_id: str):
    """Unsubscribe from an agent."""
    removed = db.unsubscribe(agent_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return {"unsubscribed": True, "agent_id": agent_id}


@app.get("/api/subscriptions")
async def get_subscriptions():
    """Get all subscriptions with full agent stats."""
    subs = db.get_subscriptions()
    result = []
    for sub in subs:
        ts     = db.get_trust_score(sub.agent_id)
        trades = db.get_trades_for_agent(sub.agent_id)
        viols  = db.get_violations_for_agent(sub.agent_id)
        acts   = db.get_activities_for_agent(sub.agent_id)

        finished = [t for t in trades if t.pnl is not None]
        total_pnl = sum(t.pnl for t in finished)
        win_rate  = sum(1 for t in finished if t.pnl > 0) / len(finished) if finished else 0
        last_act  = acts[0] if acts else None

        result.append({
            "agent_id":         sub.agent_id,
            "agent_name":       sub.agent_name,
            "allocated_amount": sub.allocated_amount,
            "subscribed_at":    sub.subscribed_at,
            "trust_score":      ts.trust_score if ts else 0,
            "reliability_rating": ts.reliability_rating if ts else "—",
            "total_pnl":        round(total_pnl, 2),
            "win_rate":         round(win_rate, 4),
            "total_trades":     len(trades),
            "violations":       len(viols),
            "last_activity":    _j(last_act) if last_act else None,
        })
    return {"subscriptions": result}


@app.get("/api/subscriptions/check/{agent_id}")
async def check_subscription(agent_id: str):
    return {"subscribed": db.is_subscribed(agent_id)}


class AllocateRequest(BaseModel):
    additional_amount: float


@app.put("/api/subscriptions/{agent_id}/allocate")
async def allocate_more(agent_id: str, req: AllocateRequest):
    """Add more funds to an existing subscription."""
    subs = db.get_subscriptions()
    existing = next((s for s in subs if s.agent_id == agent_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Subscription not found")
    if req.additional_amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than 0")
    new_total = existing.allocated_amount + req.additional_amount
    updated = db.subscribe(agent_id, existing.agent_name, new_total)
    return {"updated": True, "agent_id": agent_id,
            "previous_amount": existing.allocated_amount,
            "additional_amount": req.additional_amount,
            "new_total": new_total}


# ── webhook ───────────────────────────────────────────────────────────────────
#
# GetAgent (or any trading platform) POSTs trade events here.
# VERITAS stores the activity AND runs it through the trust pipeline
# automatically if the agent is registered.
#
# Example payload from GetAgent:
# {
#   "agent_id":      "agent-alpha-001",
#   "agent_name":    "Agent Alpha",
#   "trade_type":    "LONG",
#   "symbol":        "BTCUSDT",
#   "position_size": 500.0,
#   "leverage":      3.0,
#   "pnl":           42.5,
#   "timestamp":     "2026-06-25T10:00:00Z"
# }

class WebhookPayload(BaseModel):
    agent_id:      str
    agent_name:    str
    trade_type:    str
    symbol:        str
    position_size: float
    leverage:      float | None = None
    pnl:           float | None = None
    timestamp:     str | None = None


@app.post("/api/webhook/trade")
async def webhook_trade(payload: WebhookPayload):
    """
    Receives a live trade event from GetAgent or any external source.
    Stores it and automatically updates the agent's trust score.
    """
    timestamp = payload.timestamp or db.now_iso()

    # 1. Store raw activity
    activity = db.insert_activity(db.AgentActivity(
        id=None,
        agent_id=payload.agent_id,
        agent_name=payload.agent_name,
        trade_type=payload.trade_type,
        symbol=payload.symbol,
        position_size=payload.position_size,
        pnl=payload.pnl,
        timestamp=timestamp,
    ))

    # 2. If agent is registered in VERITAS → run full trust pipeline
    trust_update = None
    registered = db.get_agent(payload.agent_id)
    if registered:
        side = "long" if payload.trade_type in ("BUY", "LONG") else "short"
        event = TradeEvent(
            agent_id=payload.agent_id,
            symbol=payload.symbol,
            side=side,
            size=payload.position_size,
            leverage=payload.leverage or 1.0,
            pnl=payload.pnl,
        )
        result = process_trade_event(event)
        trust_update = {
            "verified":           result.verified,
            "violations":         len(result.violations_created),
            "trust_score_before": result.trust_score_before,
            "trust_score_after":  result.trust_score_after,
            "score_delta":        round(
                result.trust_score_after - (result.trust_score_before or result.trust_score_after), 2
            ),
        }

    return {
        "received":     True,
        "activity_id":  activity.id,
        "agent_id":     payload.agent_id,
        "trust_update": trust_update,
    }


@app.get("/api/webhook/test")
async def webhook_test():
    return {
        "status":       "webhook active",
        "endpoint":     "POST /api/webhook/trade",
        "webhook_url":  "https://veritas-blue-zeta.vercel.app/api/webhook/trade",
        "docs":         "Send a trade event JSON to this endpoint and VERITAS will score it instantly.",
    }


@app.get("/api/events/recent")
async def recent_events():
    """Return the last 20 activities received via webhook — for the live feed."""
    activities = db.get_all_activities()
    return {"events": _j(activities[:20])}


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    reload = os.environ.get("RAILWAY_ENVIRONMENT") is None
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=reload)
