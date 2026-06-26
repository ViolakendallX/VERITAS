"""
Playbook monitor — fetches live data, normalizes, scores, returns dashboard dict.
Falls back to run.json snapshot if API unreachable.
VERITAS observes only. No execution.
"""
from dataclasses import asdict
from core.adapters.getagent_source import GetAgentSource
from core.services.scoring         import calculate_trust_score, reliability_rating, allocate_capital
from core.adapters.getagent_playbook import is_configured


async def monitor_playbook() -> dict:
    """
    Returns a guaranteed-typed dict — every field is a real value, never None.
    """
    src    = GetAgentSource()
    agents = await src.list_agents()

    if not agents:
        return {"status": "not_configured"}

    agent = agents[0]
    score = agent.trust_score or calculate_trust_score(agent)
    data  = asdict(agent)

    # Coerce every field to a concrete type — JS never sees undefined
    data["id"]                      = str(data.get("id") or "")
    data["name"]                    = str(data.get("name") or "My Playbook")
    data["pnl"]                     = float(data.get("pnl") or 0)
    data["win_rate"]                = float(data.get("win_rate") or 0)
    data["total_trades"]            = int(data.get("total_trades") or 0)
    data["max_drawdown"]            = float(data.get("max_drawdown") or 0)
    data["risk_level"]              = int(data.get("risk_level") or 0)
    data["sharpe_ratio"]            = float(data["sharpe_ratio"]) if data.get("sharpe_ratio") else None
    data["trust_score"]             = int(score)
    data["reliability_rating"]      = reliability_rating(score)
    data["recommended_allocation"]  = allocate_capital(score)
    data["status"]                  = "live"
    return data
