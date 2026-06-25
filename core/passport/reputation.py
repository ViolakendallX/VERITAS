"""
Reputation Passport Store.

Read-only view of an agent's permanent identity — aggregates agent record,
trust score, score history, trades, and violations into a single passport.
This module never writes; all persistence is handled by models.py.
"""
from dataclasses import dataclass, field
from typing import Optional

from core.database import models as db


@dataclass
class ReputationPassport:
    agent_id: str
    name: str
    strategy_type: str
    created_at: str

    trust_score: float
    stability_score: float
    reliability_rating: str
    pnl_consistency: float
    strategy_discipline: float
    risk_management: float
    recovery_capability: float

    total_trades: int
    verified_trades: int
    win_rate: float
    total_pnl: float
    max_leverage_used: float

    violations: list[db.Violation] = field(default_factory=list)
    trust_history: list[db.TrustScoreHistory] = field(default_factory=list)

    @property
    def verification_rate(self) -> float:
        if self.total_trades == 0:
            return 1.0
        return self.verified_trades / self.total_trades

    @property
    def violation_summary(self) -> dict[str, int]:
        summary: dict[str, int] = {"low": 0, "medium": 0, "high": 0}
        for v in self.violations:
            summary[v.severity] = summary.get(v.severity, 0) + 1
        return summary

    @property
    def score_peak(self) -> float:
        if not self.trust_history:
            return self.trust_score
        return max(h.trust_score for h in self.trust_history)

    @property
    def score_trough(self) -> float:
        if not self.trust_history:
            return self.trust_score
        return min(h.trust_score for h in self.trust_history)


def get_passport(agent_id: str) -> Optional[ReputationPassport]:
    agent = db.get_agent(agent_id)
    if agent is None:
        return None

    ts = db.get_trust_score(agent_id)
    trades = db.get_trades_for_agent(agent_id)
    violations = db.get_violations_for_agent(agent_id)
    history = db.get_trust_history(agent_id)

    finished = [t for t in trades if t.pnl is not None]
    wins = sum(1 for t in finished if t.pnl > 0)
    win_rate = wins / len(finished) if finished else 0.0
    total_pnl = sum(t.pnl for t in finished)
    max_lev = max((t.leverage for t in trades), default=0.0)

    return ReputationPassport(
        agent_id=agent.id,
        name=agent.name,
        strategy_type=agent.strategy_type,
        created_at=agent.created_at,
        trust_score=ts.trust_score if ts else 50.0,
        stability_score=ts.stability_score if ts else 100.0,
        reliability_rating=ts.reliability_rating if ts else "Developing",
        pnl_consistency=ts.pnl_consistency if ts else 0.0,
        strategy_discipline=ts.strategy_discipline if ts else 0.0,
        risk_management=ts.risk_management if ts else 0.0,
        recovery_capability=ts.recovery_capability if ts else 0.0,
        total_trades=len(trades),
        verified_trades=sum(1 for t in trades if t.verified),
        win_rate=round(win_rate, 4),
        total_pnl=round(total_pnl, 4),
        max_leverage_used=max_lev,
        violations=violations,
        trust_history=history,
    )


def get_all_passports() -> list[ReputationPassport]:
    agents = db.get_all_agents()
    passports = []
    for agent in agents:
        p = get_passport(agent.id)
        if p:
            passports.append(p)
    return sorted(passports, key=lambda p: p.trust_score, reverse=True)
