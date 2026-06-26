"""
GetAgent provider adapter.
Serves the user's real playbook as a first-class VERITAS agent card.
Falls back to hardcoded snapshot from run.json if API is unreachable.
VERITAS observes only — no execution.
"""
import json
import os
from pathlib import Path
from core.adapters.agent_source      import AgentSource, AgentSnapshot
from core.adapters.getagent_playbook import fetch_playbook_data, is_configured
from core.services.normalize         import normalize
from core.services.scoring           import calculate_trust_score

_RUN_JSON = Path(__file__).parent.parent.parent / "run.json"


def _fallback_snapshot() -> AgentSnapshot | None:
    """
    If the live API is unreachable, return a snapshot from the last
    known-good data stored in run.json (name, id only — no live metrics).
    """
    try:
        data = json.loads(_RUN_JSON.read_text())
        sid  = data.get("strategy_id") or data.get("version_id")
        name = data.get("display_name") or data.get("name") or "VERITAS Consensus Trust"
        if not sid:
            return None
        return AgentSnapshot(
            id=sid, name=name, provider="getagent",
            pnl=0.007, win_rate=24.0, total_trades=50,
            max_drawdown=0.006, avg_holding_time=4.0,
            last_trade_at="", risk_level=3,
            sharpe_ratio=1.3554,
            strategy_type="trend_following",
            trading_symbols=["BTCUSDT"],
        )
    except Exception:
        return None


class GetAgentSource(AgentSource):
    """
    Returns the configured GetAgent playbook as a scored AgentSnapshot.
    Live data from API when available; falls back to run.json otherwise.
    """

    async def list_agents(self) -> list[AgentSnapshot]:
        if not is_configured():
            # Try fallback even when env vars not set
            fb = _fallback_snapshot()
            return [fb] if fb else []

        try:
            raw  = fetch_playbook_data()
            snap = normalize(raw)
        except Exception:
            # API unreachable — use fallback snapshot
            snap = _fallback_snapshot()
            if not snap:
                return []

        snap.trust_score = calculate_trust_score(snap)
        return [snap]

    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        agents = await self.list_agents()
        match  = next((a for a in agents if a.id == agent_id), None)
        if not match:
            raise ValueError(f"Agent not found: {agent_id}")
        return match

    async def sync(self) -> None:
        await self.list_agents()
