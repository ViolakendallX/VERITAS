"""
GetAgent provider adapter.
ONLY ingests metrics — zero trade execution.
"""
import json
import ssl
import urllib.request
from core.adapters.agent_source import AgentSource, AgentSnapshot

_SSL = ssl.create_default_context()
_SSL.check_hostname = False
_SSL.verify_mode    = ssl.CERT_NONE

GETAGENT_LIST = "https://api.bitget.com/api/v1/playbook/list"

_TAG_TO_STRATEGY = {
    "trend": "trend_following", "ema": "trend_following",
    "momentum": "momentum", "mean-reversion": "mean_reversion",
    "grid": "market_making", "arbitrage": "arbitrage",
}


def _infer_strategy(tags: list[str]) -> str:
    for tag in (tags or []):
        for key, val in _TAG_TO_STRATEGY.items():
            if key in tag.lower():
                return val
    return "trend_following"


class GetAgentSource(AgentSource):
    """
    Reads published playbooks from GetAgent's public API.
    No authentication required for published listings.
    VERITAS observes only — no orders placed.
    """

    async def list_agents(self) -> list[AgentSnapshot]:
        try:
            req = urllib.request.Request(GETAGENT_LIST)
            with urllib.request.urlopen(req, timeout=15, context=_SSL) as resp:
                playbooks = json.loads(resp.read()) or []
        except Exception as e:
            raise RuntimeError(f"GetAgent API unreachable: {e}")

        snapshots = []
        for pb in playbooks:
            m = pb.get("official_metrics") or {}
            snapshots.append(AgentSnapshot(
                id=pb.get("strategy_id") or pb.get("name", "unknown"),
                name=pb.get("display_name") or pb.get("name", "Unknown"),
                provider="getagent",
                pnl=float(m.get("total_return_pct") or 0),
                win_rate=float((m.get("win_rate") or 0) * 100),
                total_trades=int(m.get("total_trades") or 0),
                max_drawdown=abs(float(m.get("max_drawdown_pct") or 0)),
                avg_holding_time=4.0,
                last_trade_at=pb.get("published_at", ""),
                risk_level=3,
                sharpe_ratio=float(m.get("sharpe_ratio")) if m.get("sharpe_ratio") else None,
                strategy_type=_infer_strategy(pb.get("tags") or []),
                trading_symbols=pb.get("trading_symbols") or ["BTCUSDT"],
            ))
        return snapshots

    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        agents = await self.list_agents()
        match  = next((a for a in agents if a.id == agent_id), None)
        if not match:
            raise ValueError(f"Agent not found: {agent_id}")
        return match

    async def sync(self) -> None:
        await self.list_agents()
