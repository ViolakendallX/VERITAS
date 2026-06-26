"""
GetAgent provider adapter.
When GETAGENT_PLAYBOOK_ID is configured, serves the real playbook as a
first-class agent in the GetAgent tab — same UI as demo agents.
VERITAS observes only — no execution.
"""
import os
from core.adapters.agent_source    import AgentSource, AgentSnapshot
from core.adapters.getagent_playbook import fetch_playbook_data, is_configured
from core.services.normalize        import normalize
from core.services.scoring          import calculate_trust_score


class GetAgentSource(AgentSource):
    """
    Returns the user's configured GetAgent playbook as a scored AgentSnapshot.
    Appears in the GetAgent tab alongside other agents with full UI support.
    """

    async def list_agents(self) -> list[AgentSnapshot]:
        if not is_configured():
            return []
        try:
            raw   = fetch_playbook_data()
            snap  = normalize(raw)
            snap.trust_score = calculate_trust_score(snap)
            return [snap]
        except Exception:
            return []

    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        agents = await self.list_agents()
        match  = next((a for a in agents if a.id == agent_id), None)
        if not match:
            raise ValueError(f"Agent not found: {agent_id}")
        return match

    async def sync(self) -> None:
        await self.list_agents()
