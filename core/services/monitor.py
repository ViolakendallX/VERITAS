"""
Playbook monitor service.
Fetches → normalises → scores → returns dashboard-ready data.
VERITAS only observes. No execution.
"""
from dataclasses import asdict
from core.adapters.getagent_playbook import fetch_playbook_data, is_configured
from core.services.normalize         import normalize
from core.services.scoring           import calculate_trust_score, reliability_rating, allocate_capital


async def monitor_playbook() -> dict:
    """
    Full pipeline: fetch → normalize → score → return dashboard-ready dict.
    All fields are guaranteed to be present (never undefined in JS).
    """
    if not is_configured():
        return {"status": "not_configured"}

    raw   = fetch_playbook_data()
    agent = normalize(raw)
    score = calculate_trust_score(agent)
    data  = asdict(agent)

    # Ensure every dashboard field is typed correctly — no None values
    data["pnl"]                    = float(data.get("pnl") or 0)
    data["win_rate"]               = float(data.get("win_rate") or 0)
    data["total_trades"]           = int(data.get("total_trades") or 0)
    data["max_drawdown"]           = float(data.get("max_drawdown") or 0)
    data["risk_level"]             = int(data.get("risk_level") or 0)
    data["sharpe_ratio"]           = float(data["sharpe_ratio"]) if data.get("sharpe_ratio") else None
    data["trust_score"]            = score
    data["reliability_rating"]     = reliability_rating(score)
    data["recommended_allocation"] = allocate_capital(score)
    data["status"]                 = "live"
    return data
