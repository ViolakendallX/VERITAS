"""
Leaderboard Rankings.

Provides multiple ranking views over the current trust score snapshot.
All views are read-only projections — no writes.
"""
from dataclasses import dataclass

from core.database import models as db
from core.passport.reputation import ReputationPassport, get_all_passports


@dataclass
class LeaderboardEntry:
    rank: int
    agent_id: str
    name: str
    strategy_type: str
    trust_score: float
    stability_score: float
    reliability_rating: str
    win_rate: float
    total_pnl: float
    total_trades: int
    violation_count: int
    recommended_pct: float = 0.0    # filled in by AllocationEngine caller


def by_trust(passports: list[ReputationPassport] | None = None) -> list[LeaderboardEntry]:
    return _rank(passports, key=lambda p: p.trust_score)


def by_stability(passports: list[ReputationPassport] | None = None) -> list[LeaderboardEntry]:
    return _rank(passports, key=lambda p: p.stability_score)


def by_recovery(passports: list[ReputationPassport] | None = None) -> list[LeaderboardEntry]:
    """Recovery = win_rate after a loss; approximate here as win_rate × trust_score."""
    return _rank(passports, key=lambda p: p.win_rate * p.trust_score)


def _rank(
    passports: list[ReputationPassport] | None,
    key,
) -> list[LeaderboardEntry]:
    if passports is None:
        passports = get_all_passports()
    ranked = sorted(passports, key=key, reverse=True)
    entries = []
    for i, p in enumerate(ranked, start=1):
        entries.append(LeaderboardEntry(
            rank=i,
            agent_id=p.agent_id,
            name=p.name,
            strategy_type=p.strategy_type,
            trust_score=p.trust_score,
            stability_score=p.stability_score,
            reliability_rating=p.reliability_rating,
            win_rate=p.win_rate,
            total_pnl=p.total_pnl,
            total_trades=p.total_trades,
            violation_count=len(p.violations),
        ))
    return entries
