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
    Full pipeline for a single GetAgent playbook:
      fetch → normalize → score → return
    """
    if not is_configured():
        return {
            "status":  "not_configured",
            "message": "Set GETAGENT_PLAYBOOK_ID and GETAGENT_API_KEY environment variables",
        }

    raw   = fetch_playbook_data()
    agent = normalize(raw)
    score = calculate_trust_score(agent)
    data  = asdict(agent)
    data.update({
        "trust_score":               score,
        "reliability_rating":        reliability_rating(score),
        "recommended_allocation":    allocate_capital(score),
        "status":                    "live",
    })
    return data
