"""
Monitoring service — fetches agents from any provider, scores them,
returns enriched snapshots ready for the leaderboard.
VERITAS observes only. No execution.
"""
from dataclasses import asdict
from core.adapters.agent_source import AgentSnapshot
from core.adapters.demo_source   import DemoSource
from core.adapters.getagent_source import GetAgentSource
from core.services.scoring import calculate_trust_score, reliability_rating, allocate_capital

_SOURCES = {
    "demo":     DemoSource,
    "getagent": GetAgentSource,
}


async def refresh_agents(provider: str = "demo") -> list[dict]:
    """
    Fetch agents from the given provider, compute trust scores,
    and return a ranked list ready for the dashboard.
    """
    source_cls = _SOURCES.get(provider, DemoSource)
    source     = source_cls()
    agents     = await source.list_agents()

    enriched = []
    for agent in agents:
        score  = agent.trust_score if agent.trust_score is not None else calculate_trust_score(agent)
        rating = reliability_rating(score)
        alloc  = allocate_capital(score)
        d      = asdict(agent)
        d.update({
            "trust_score":        score,
            "reliability_rating": rating,
            "recommended_allocation": alloc,
        })
        enriched.append(d)

    return sorted(enriched, key=lambda x: x["trust_score"], reverse=True)


def list_providers() -> list[dict]:
    return [
        {"id": "demo",     "name": "Demo Agents",    "description": "Seeded test agents for demo"},
        {"id": "getagent", "name": "GetAgent",        "description": "Live published GetAgent playbooks"},
    ]
