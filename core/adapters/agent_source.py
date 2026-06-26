"""
Provider-agnostic agent source interface.
VERITAS only observes — no trade execution, no wallet management.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AgentSnapshot:
    """
    Normalised view of any external trading agent.
    Populated by an AgentSource adapter — never modified by VERITAS directly.
    """
    id:               str
    name:             str
    provider:         str           # "demo" | "getagent" | "copy_trader" | ...
    pnl:              float
    win_rate:         float         # 0–100
    total_trades:     int
    max_drawdown:     float         # 0–100
    avg_holding_time: float         # hours
    last_trade_at:    str
    risk_level:       int           # 1–10
    sharpe_ratio:     Optional[float] = None
    trust_score:      Optional[int]   = None
    strategy_type:    str             = "unknown"
    trading_symbols:  list[str]       = field(default_factory=lambda: ["BTCUSDT"])


class AgentSource(ABC):
    """
    Base interface every provider adapter must implement.
    VERITAS uses these methods to ingest — never to execute.
    """

    @abstractmethod
    async def list_agents(self) -> list[AgentSnapshot]:
        """Return all agents visible from this provider."""

    @abstractmethod
    async def get_agent(self, agent_id: str) -> AgentSnapshot:
        """Return a single agent by ID."""

    @abstractmethod
    async def sync(self) -> None:
        """Refresh cached data from the upstream provider."""
