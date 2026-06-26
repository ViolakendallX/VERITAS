"""
Demo provider — uses VERITAS seeded agents.
Always available, no external API needed.
"""
from datetime import datetime, timedelta
from core.adapters.agent_source import AgentSource, AgentSnapshot
from core.database import models as db


class DemoSource(AgentSource):
    """
    Reads from the local VERITAS database (Alpha / Beta / Gamma demo agents).
    Used for hackathon demos and offline testing.
    """

    async def list_agents(self) -> list[AgentSnapshot]:
        agents    = db.get_all_agents()
        snapshots = []
        for agent in agents:
            trades    = db.get_trades_for_agent(agent.id)
            ts        = db.get_trust_score(agent.id)
            finished  = [t for t in trades if t.pnl is not None]
            wins      = sum(1 for t in finished if t.pnl > 0)
            win_rate  = round((wins / len(finished) * 100) if finished else 50.0, 1)
            total_pnl = sum(t.pnl for t in finished)
            losses    = [t for t in finished if t.pnl < 0]
            max_dd    = round(abs(min((t.pnl for t in losses), default=0)) / max(abs(total_pnl), 1) * 100, 1)
            max_lev   = max((t.leverage for t in trades), default=1.0)

            snapshots.append(AgentSnapshot(
                id=agent.id,
                name=agent.name,
                provider="demo",
                pnl=round(total_pnl, 2),
                win_rate=win_rate,
                total_trades=len(trades),
                max_drawdown=min(max_dd, 100.0),
                avg_holding_time=4.0,
                last_trade_at=trades[-1].timestamp if trades else datetime.utcnow().isoformat(),
                risk_level=min(int(max_lev * 1.5), 10),
                sharpe_ratio=ts.trust_score / 20 if ts else None,
                trust_score=int(ts.trust_score) if ts else None,
                strategy_type=agent.strategy_type,
                trading_symbols=["BTCUSDT"],
            ))
        return snapshots

    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        agents = await self.list_agents()
        match  = next((a for a in agents if a.id == agent_id), None)
        if not match:
            raise ValueError(f"Agent not found: {agent_id}")
        return match

    async def sync(self) -> None:
        pass  # demo data is always current
