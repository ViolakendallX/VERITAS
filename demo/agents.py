"""
Simulated Bitget AI agents — Alpha, Beta, Gamma.
Each carries a declared strategy profile that the Verification Engine checks.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import random

from core.database.models import Agent, Trade, TrustScoreHistory, new_id


@dataclass
class AgentProfile:
    agent: Agent
    # Pre-seeded trade history (generated at setup time)
    seed_trades: list[Trade] = field(default_factory=list)
    seed_history: list[TrustScoreHistory] = field(default_factory=list)


def _ts(days_ago: float) -> str:
    return (datetime.utcnow() - timedelta(days=days_ago)).isoformat()


def build_alpha() -> AgentProfile:
    """Agent Alpha — trend-following, high performer, will violate leverage in demo."""
    agent = Agent(
        id="agent-alpha-001",
        name="Agent Alpha",
        strategy_type="trend_following",
        declared_leverage_limit=5.0,
        declared_position_limit=5000.0,
        declared_max_drawdown=0.15,
        risk_limit=5000.0,
        created_at=_ts(90),
    )
    trades = _gen_trades(agent, n=30, win_rate=0.70, avg_pnl=42, leverage_range=(2, 5))
    history = _gen_history(agent.id, start_score=88.0, end_score=91.0, n=15)
    return AgentProfile(agent=agent, seed_trades=trades, seed_history=history)


def build_beta() -> AgentProfile:
    """Agent Beta — mean-reversion, consistent mid-tier performer."""
    agent = Agent(
        id="agent-beta-002",
        name="Agent Beta",
        strategy_type="mean_reversion",
        declared_leverage_limit=3.0,
        declared_position_limit=3000.0,
        declared_max_drawdown=0.10,
        risk_limit=3000.0,
        created_at=_ts(60),
    )
    trades = _gen_trades(agent, n=25, win_rate=0.60, avg_pnl=28, leverage_range=(1, 3))
    history = _gen_history(agent.id, start_score=72.0, end_score=78.0, n=12)
    return AgentProfile(agent=agent, seed_trades=trades, seed_history=history)


def build_gamma() -> AgentProfile:
    """Agent Gamma — market-making, conservative, low trade count."""
    agent = Agent(
        id="agent-gamma-003",
        name="Agent Gamma",
        strategy_type="market_making",
        declared_leverage_limit=2.0,
        declared_position_limit=2000.0,
        declared_max_drawdown=0.05,
        risk_limit=2000.0,
        created_at=_ts(30),
    )
    trades = _gen_trades(agent, n=15, win_rate=0.55, avg_pnl=12, leverage_range=(1, 2))
    history = _gen_history(agent.id, start_score=60.0, end_score=65.0, n=8)
    return AgentProfile(agent=agent, seed_trades=trades, seed_history=history)


# ---------- helpers ----------

_AGENT_SEEDS = {
    "agent-alpha-001": 42,
    "agent-beta-002":  77,
    "agent-gamma-003": 13,
}


def _gen_trades(
    agent: Agent,
    n: int,
    win_rate: float,
    avg_pnl: float,
    leverage_range: tuple[float, float],
) -> list[Trade]:
    rng = random.Random(_AGENT_SEEDS.get(agent.id, 99))
    trades = []
    symbols = list({
        "trend_following": ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
        "mean_reversion":  ["BTCUSDT", "ETHUSDT", "BNBUSDT"],
        "market_making":   ["BTCUSDT", "ETHUSDT"],
    }.get(agent.strategy_type, ["BTCUSDT"]))

    for i in range(n):
        is_win = rng.random() < win_rate
        pnl = rng.uniform(avg_pnl * 0.5, avg_pnl * 2.0) if is_win else rng.uniform(-avg_pnl * 1.5, -avg_pnl * 0.3)
        leverage = round(rng.uniform(*leverage_range), 1)
        entry = rng.uniform(25000, 70000)
        exit_p = entry * (1 + rng.uniform(-0.02, 0.02))
        trades.append(Trade(
            id=new_id(),
            agent_id=agent.id,
            symbol=rng.choice(symbols),
            side=rng.choice(["long", "short"]),
            size=round(rng.uniform(100, agent.declared_position_limit * 0.5), 2),
            leverage=leverage,
            pnl=round(pnl, 4),
            entry_price=round(entry, 2),
            exit_price=round(exit_p, 2),
            verified=True,
            timestamp=_ts((n - i) * 2.5),
        ))
    return trades


def _gen_history(agent_id: str, start_score: float, end_score: float, n: int) -> list[TrustScoreHistory]:
    history = []
    for i in range(n):
        frac = i / max(n - 1, 1)
        score = round(start_score + (end_score - start_score) * frac + random.uniform(-1.5, 1.5), 2)
        score = max(0.0, min(100.0, score))
        history.append(TrustScoreHistory(
            agent_id=agent_id,
            trust_score=score,
            reason="historical snapshot",
            timestamp=_ts((n - i) * 5.0),
        ))
    return history
