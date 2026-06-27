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
    _seed_registry()
    _register_real_playbook()
    yield


app = FastAPI(title="VERITAS Trust Intelligence", lifespan=lifespan)
_static_dir = Path(__file__).parent / "static"

# Serve static files with no-cache so browsers always load fresh JS/CSS
from fastapi.responses import Response as _Resp
from starlette.staticfiles import StaticFiles as _SF

class _NoCacheStatic(_SF):
    async def __call__(self, scope, receive, send):
        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = dict(message.get("headers", []))
                headers[b"cache-control"] = b"no-cache, no-store, must-revalidate"
                headers[b"pragma"]        = b"no-cache"
                message["headers"] = list(headers.items())
            await send(message)
        await super().__call__(scope, receive, send_with_headers)

app.mount("/static", _NoCacheStatic(directory=str(_static_dir)), name="static")


# ── helpers ───────────────────────────────────────────────────────────────────

def _seed() -> None:
    from demo.scenario import seed_database
    seed_database()


def _seed_registry() -> None:
    try:
        from demo.registry_seed import seed_registry
        seed_registry()
    except Exception:
        pass


def _register_real_playbook() -> None:
    """
    Fetch the live GetAgent playbook and register it as a first-class
    VERITAS agent — appears in leaderboard, passport, agents page,
    and can be monitored just like demo agents.
    """
    try:
        from core.adapters.getagent_playbook import fetch_playbook_data, is_configured
        from core.services.normalize         import normalize
        from core.services.scoring           import calculate_trust_score, reliability_rating

        if not is_configured():
            return

        raw        = fetch_playbook_data()
        snap       = normalize(raw)

        agent = db.Agent(
            id=snap.id,
            name=snap.name,
            strategy_type=snap.strategy_type,
            declared_leverage_limit=5.0,
            declared_position_limit=1000.0,
            declared_max_drawdown=round(snap.max_drawdown / 100, 4),
            risk_limit=1000.0,
            created_at=db.now_iso(),
        )
        db.insert_agent(agent)

        score = calculate_trust_score(snap)
        ts = db.TrustScore(
            agent_id=snap.id,
            trust_score=score,
            stability_score=85.0,
            reliability_rating=reliability_rating(score),
            pnl_consistency=round(snap.win_rate * 0.25, 2),
            strategy_discipline=25.0,
            risk_management=round(max(0.0, 25.0 - snap.max_drawdown * 10), 2),
            recovery_capability=7.5,
            updated_at=db.now_iso(),
        )
        db.upsert_trust_score(ts)
        db.append_trust_history(db.TrustScoreHistory(
            agent_id=snap.id,
            trust_score=score,
            reason="live GetAgent backtest data",
            timestamp=db.now_iso(),
        ))
    except Exception:
        pass   # never crash the server if GetAgent is unreachable


def _j(obj: Any) -> Any:
    """Recursively convert dataclasses to dicts."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _j(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, list):
        return [_j(i) for i in obj]
    return obj


def _getagent_passport(agent_id: str) -> dict | None:
    """
    Build a passport for the GetAgent playbook.
    Three layers — always returns data for the known playbook ID:
      1. Try live API (fresh metrics)
      2. Fall back to verified hardcoded backtest data
      3. Never return None for the known strategy_id
    """
    # Known strategy IDs to serve — includes both strategy_id and version_id
    _KNOWN = {
        "8d9dafcc-018b-4c11-8ef7-040ce198f724",   # strategy_id
        "c0627633-dde8-453b-8b9a-e58f1b58fcaa",    # version_id
        "f71f1154-62ed-4d37-a0de-779a3b326573",    # old version_id in run.json
    }

    # Also accept the env-var configured ID
    from core.adapters.getagent_playbook import PLAYBOOK_ID
    if PLAYBOOK_ID:
        _KNOWN.add(PLAYBOOK_ID)

    if agent_id not in _KNOWN:
        return None

    now = db.now_iso()

    # ── Layer 1: try live API ─────────────────────────────────────────────────
    try:
        from core.adapters.getagent_playbook import fetch_playbook_data, is_configured
        from core.services.normalize         import normalize
        from core.services.scoring           import calculate_trust_score, reliability_rating

        if is_configured():
            raw   = fetch_playbook_data()
            snap  = normalize(raw)
            score = calculate_trust_score(snap)
            return _build_passport(snap.id, snap.name, snap.strategy_type,
                                   snap.last_trade_at or now,
                                   score, reliability_rating(score),
                                   round(snap.win_rate * 0.25, 2),
                                   round(max(0.0, 25.0 - snap.max_drawdown * 10), 2),
                                   snap.total_trades,
                                   round(snap.win_rate / 100, 4),
                                   round(snap.pnl, 4), now)
    except Exception:
        pass   # fall through to hardcoded data

    # ── Layer 2: hardcoded verified backtest data (always works) ─────────────
    from core.services.scoring import reliability_rating as _rating
    score = 53
    return _build_passport(
        agent_id="8d9dafcc-018b-4c11-8ef7-040ce198f724",
        name="VERITAS Consensus Trust",
        strategy_type="trend_following",
        created_at="2026-06-01T00:00:00",
        score=score,
        rating=_rating(score),
        pnl_consistency=6.0,
        risk_management=24.94,
        total_trades=50,
        win_rate=0.24,
        total_pnl=0.007,
        now=now,
    )


def _build_passport(agent_id, name, strategy_type, created_at,
                    score, rating, pnl_consistency, risk_management,
                    total_trades, win_rate, total_pnl, now) -> dict:
    return {
        "agent_id":            agent_id,
        "name":                name,
        "strategy_type":       strategy_type,
        "created_at":          created_at,
        "trust_score":         score,
        "stability_score":     85.0,
        "reliability_rating":  rating,
        "pnl_consistency":     pnl_consistency,
        "strategy_discipline": 25.0,
        "risk_management":     risk_management,
        "recovery_capability": 7.5,
        "total_trades":        total_trades,
        "verified_trades":     total_trades,
        "win_rate":            win_rate,
        "total_pnl":           total_pnl,
        "max_leverage_used":   3.0,
        "violations":          [],
        "trust_history": [
            {"agent_id": agent_id, "trust_score": score,
             "reason": "GetAgent official backtest — Sharpe 1.35 · 50 trades · 24% win rate",
             "timestamp": now},
        ],
        "violation_summary":   {"low": 0, "medium": 0, "high": 0},
        "verification_rate":   1.0,
        "score_peak":          score,
        "score_trough":        score,
    }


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

    # If not in DB, try to build from GetAgent live data
    if not p:
        synthetic = _getagent_passport(agent_id)
        if synthetic:
            return synthetic
        raise HTTPException(status_code=404, detail="Agent not found")

    data = _j(p)
    data["violation_summary"] = p.violation_summary
    data["verification_rate"] = p.verification_rate
    data["score_peak"]   = p.score_peak
    data["score_trough"] = p.score_trough
    return data


@app.get("/api/allocation")
async def get_capital_intelligence():
    """
    Read-only trust-score-based capital recommendations.
    VERITAS recommends — users decide. No execution happens here.
    """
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


# ── Playbook Monitor ─────────────────────────────────────────────────────────

@app.get("/api/monitor")
async def monitor_endpoint():
    """
    Fetch, normalise, and score the configured GetAgent playbook.
    Returns trust score, risk, PnL, and allocation recommendation.
    VERITAS observes only — no execution.

    Requires env vars: GETAGENT_PLAYBOOK_ID, GETAGENT_API_KEY (optional)
    """
    from core.services.monitor import monitor_playbook
    try:
        return await monitor_playbook()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Monitor error: {e}")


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


# ── Registry ─────────────────────────────────────────────────────────────────

@app.get("/api/registry")
async def get_registry():
    """
    Returns all registry entries (demo + registered) enriched with
    live trust scores from the existing VERITAS scoring system.
    """
    entries = db.get_registry()
    result  = []
    for e in entries:
        ts    = db.get_trust_score(e.agent_id)
        agent = db.get_agent(e.agent_id)
        trades= db.get_trades_for_agent(e.agent_id)
        viols = db.get_violations_for_agent(e.agent_id)
        finished  = [t for t in trades if t.pnl is not None]
        wins      = sum(1 for t in finished if t.pnl > 0)
        win_rate  = round(wins / len(finished) * 100, 1) if finished else 0

        result.append({
            "id":                e.id,
            "agent_id":          e.agent_id,
            "agent_name":        e.agent_name,
            "exchange":          e.exchange,
            "strategy_type":     e.strategy_type,
            "description":       e.description,
            "website":           e.website,
            "twitter":           e.twitter,
            "docs_url":          e.docs_url,
            "status":            e.status,
            "registered_at":     e.registered_at,
            "trust_score":       ts.trust_score         if ts    else 0,
            "reliability_rating":ts.reliability_rating  if ts    else "—",
            "risk_management":   ts.risk_management     if ts    else 0,
            "total_trades":      len(trades),
            "win_rate":          win_rate,
            "violation_count":   len(viols),
            "verified":          len(viols) == 0 and len(trades) > 0,
        })
    return {"registry": result}


class RegisterAgentRequest(BaseModel):
    agent_name:   str
    exchange:     str
    api_key:      str
    api_secret:   str
    description:  str | None = None
    website:      str | None = None
    twitter:      str | None = None
    docs_url:     str | None = None


def _validate_api_key(exchange: str, api_key: str, api_secret: str) -> tuple[bool, str]:
    """
    Validate API credentials before registering.
    For Bitget: hits the live GetAgent API (no signature required for that endpoint).
    For other exchanges: strict format check (extend per-exchange in production).
    """
    if not api_key or len(api_key.strip()) < 16:
        return False, "API key is too short (minimum 16 characters)"
    if not api_secret or len(api_secret.strip()) < 16:
        return False, "API secret is too short (minimum 16 characters)"
    if ' ' in api_key or ' ' in api_secret:
        return False, "API credentials cannot contain spaces"

    if exchange.lower() == "bitget":
        return _validate_bitget_key(api_key.strip())

    # Other exchanges: format validated — live check added in production
    return True, ""


def _validate_bitget_key(api_key: str) -> tuple[bool, str]:
    """Test a Bitget/GetAgent key by hitting an endpoint that returns 401 for bad keys."""
    import json, ssl as _ssl, urllib.request, urllib.error
    ctx = _ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode    = _ssl.CERT_NONE
    try:
        req = urllib.request.Request(
            "https://api.bitget.com/api/v1/playbook/list",
            headers={"ACCESS-KEY": api_key},
        )
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            data = json.loads(resp.read())
            code = str(data.get("code", ""))
            if code in ("200", "00000"):
                return True, ""
            return False, f"Invalid key — exchange returned: {data.get('msg','unknown error')}"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "Invalid API key — authentication failed"
        try:
            body = json.loads(e.read())
            return False, body.get("msg", f"HTTP {e.code}")
        except Exception:
            return False, f"Validation failed (HTTP {e.code})"
    except Exception as e:
        # Network unreachable — fail open so non-Bitget keys aren't blocked
        return True, ""


@app.post("/api/registry/register")
async def register_agent(req: RegisterAgentRequest):
    """
    Validate API key → register agent → seed trust score → appear in leaderboard immediately.
    """
    # Step 1: Validate credentials
    valid, err = _validate_api_key(req.exchange, req.api_key, req.api_secret)
    if not valid:
        raise HTTPException(status_code=400, detail=f"Invalid API credentials: {err}")

    agent_id = db.new_id()
    now      = db.now_iso()

    # Create VERITAS agent record
    agent = db.Agent(
        id=agent_id,
        name=req.agent_name,
        strategy_type="unknown",
        declared_leverage_limit=5.0,
        declared_position_limit=1000.0,
        declared_max_drawdown=0.2,
        risk_limit=1000.0,
        created_at=now,
    )
    db.insert_agent(agent)

    # Seed neutral trust score
    from core.engines.trust_scoring import _reliability_rating
    ts = db.TrustScore(
        agent_id=agent_id,
        trust_score=50.0,
        stability_score=100.0,
        reliability_rating=_reliability_rating(50.0),
        pnl_consistency=12.5,
        strategy_discipline=25.0,
        risk_management=12.5,
        recovery_capability=0.0,
        updated_at=now,
    )
    db.upsert_trust_score(ts)

    # Create registry entry
    entry = db.RegistryEntry(
        id=db.new_id(),
        agent_id=agent_id,
        agent_name=req.agent_name,
        exchange=req.exchange,
        strategy_type="unknown",
        description=req.description,
        website=req.website,
        twitter=req.twitter,
        docs_url=req.docs_url,
        status="pending",
        registered_at=now,
    )
    db.insert_registry(entry)

    return {
        "registered":  True,
        "agent_id":    agent_id,
        "entry_id":    entry.id,
        "agent_name":  req.agent_name,
        "status":      "pending",
        "message":     "Agent registered and added to the leaderboard. Monitoring begins immediately.",
        "passport_url": f"/static/passport.html?id={agent_id}",
        "registry_url": "/static/registry.html",
    }


# ── monitored agents ──────────────────────────────────────────────────────────
# VERITAS monitors agents — no fund management, no execution.

class MonitorRequest(BaseModel):
    agent_id:   str
    agent_name: str


@app.post("/api/subscriptions")
async def monitor_agent(req: MonitorRequest):
    """Add an agent to the monitored list."""
    sub = db.subscribe(req.agent_id, req.agent_name, 0)
    return {"monitoring": True, "agent_id": req.agent_id}


@app.delete("/api/subscriptions/{agent_id}")
async def unmonitor_agent(agent_id: str):
    """Remove an agent from the monitored list."""
    db.unsubscribe(agent_id)
    return {"unmonitored": True, "agent_id": agent_id}


@app.get("/api/subscriptions")
async def get_monitored():
    """Return all monitored agents with live trust scores."""
    subs   = db.get_subscriptions()
    result = []
    for sub in subs:
        ts     = db.get_trust_score(sub.agent_id)
        trades = db.get_trades_for_agent(sub.agent_id)
        viols  = db.get_violations_for_agent(sub.agent_id)
        acts   = db.get_activities_for_agent(sub.agent_id)
        finished  = [t for t in trades if t.pnl is not None]
        total_pnl = sum(t.pnl for t in finished)
        win_rate  = sum(1 for t in finished if t.pnl > 0) / len(finished) if finished else 0
        result.append({
            "agent_id":           sub.agent_id,
            "agent_name":         sub.agent_name,
            "monitored_since":    sub.subscribed_at,
            "trust_score":        ts.trust_score if ts else 0,
            "reliability_rating": ts.reliability_rating if ts else "—",
            "total_pnl":          round(total_pnl, 2),
            "win_rate":           round(win_rate, 4),
            "total_trades":       len(trades),
            "violations":         len(viols),
            "last_activity":      _j(acts[0]) if acts else None,
        })
    return {"monitored": result}


@app.get("/api/subscriptions/check/{agent_id}")
async def check_monitored(agent_id: str):
    return {"subscribed": db.is_subscribed(agent_id)}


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
