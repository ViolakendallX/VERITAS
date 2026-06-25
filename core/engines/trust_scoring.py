"""
Trust Scoring Engine.

Produces a multi-component Trust Score (0–100) from first principles.
All inputs are pure data — no DB calls inside this module.

Component breakdown (100 pts total before penalties):
  PnL Consistency      25 pts  — win rate + pnl stability
  Strategy Discipline  25 pts  — verified trade ratio
  Risk Management      25 pts  — leverage compliance + drawdown control
  Recovery Capability  15 pts  — ability to bounce back from losing streaks
  Stability Bonus      10 pts  — low variance in historical trust scores

Violation penalties (applied after):
  low     −3 pts each
  medium  −7 pts each
  high    −15 pts each

Score is clamped to [0, 100].

Reliability Rating:
  90–100  Elite
  75–89   Trusted
  60–74   Developing
  40–59   Cautious
  0–39    Flagged
"""
import math
import statistics
from typing import Optional

from core.database.models import Agent, Trade, TrustScore, Violation, TrustScoreHistory, now_iso

_VIOLATION_PENALTIES = {"low": 3, "medium": 7, "high": 15}


def calculate(
    agent: Agent,
    trades: list[Trade],
    violations: list[Violation],
    history: list[TrustScoreHistory],
) -> TrustScore:
    pnl_consistency     = _pnl_consistency(trades)
    strategy_discipline = _strategy_discipline(trades)
    risk_management     = _risk_management(trades, agent)
    recovery_capability = _recovery_capability(trades)
    stability_bonus     = _stability_bonus(history)

    base = (
        pnl_consistency
        + strategy_discipline
        + risk_management
        + recovery_capability
        + stability_bonus
    )

    penalty = sum(_VIOLATION_PENALTIES.get(v.severity, 0) for v in violations)
    raw_score = max(0.0, min(100.0, base - penalty))
    trust_score = round(raw_score, 2)

    stability_score = _stability_score(history, trust_score)

    return TrustScore(
        agent_id=agent.id,
        trust_score=trust_score,
        stability_score=stability_score,
        reliability_rating=_reliability_rating(trust_score),
        pnl_consistency=round(pnl_consistency, 2),
        strategy_discipline=round(strategy_discipline, 2),
        risk_management=round(risk_management, 2),
        recovery_capability=round(recovery_capability, 2),
        updated_at=now_iso(),
    )


# ---------- component scorers (all return values in their stated max range) ----------

def _pnl_consistency(trades: list[Trade], max_pts: float = 25.0) -> float:
    """Win rate × 15 + pnl stability × 10."""
    if not trades:
        return max_pts * 0.5   # neutral starting score for new agents

    finished = [t for t in trades if t.pnl is not None]
    if not finished:
        return max_pts * 0.5

    wins = sum(1 for t in finished if t.pnl > 0)
    win_rate = wins / len(finished)
    win_pts = win_rate * 15.0

    pnls = [t.pnl for t in finished]
    if len(pnls) >= 2:
        std = statistics.stdev(pnls)
        mean_abs = abs(statistics.mean(pnls)) or 1.0
        cv = std / mean_abs          # coefficient of variation
        stability_pts = max(0.0, 10.0 * (1.0 - min(cv / 2.0, 1.0)))
    else:
        stability_pts = 5.0          # neutral for single trade

    return min(max_pts, win_pts + stability_pts)


def _strategy_discipline(trades: list[Trade], max_pts: float = 25.0) -> float:
    """Fraction of trades that passed verification × max_pts."""
    if not trades:
        return max_pts * 0.5
    verified_ratio = sum(1 for t in trades if t.verified) / len(trades)
    return verified_ratio * max_pts


def _risk_management(
    trades: list[Trade],
    agent: Agent,
    max_pts: float = 25.0,
) -> float:
    """
    Leverage compliance (15 pts) + drawdown control (10 pts).
    """
    if not trades:
        return max_pts * 0.5

    # Leverage compliance: % of trades within declared limit
    compliant = sum(1 for t in trades if t.leverage <= agent.declared_leverage_limit)
    leverage_pts = (compliant / len(trades)) * 15.0

    # Drawdown proxy: longest losing streak as a fraction of total trades
    max_streak = _max_losing_streak(trades)
    streak_ratio = max_streak / len(trades) if trades else 0.0
    drawdown_pts = max(0.0, 10.0 * (1.0 - streak_ratio * 2))

    return min(max_pts, leverage_pts + drawdown_pts)


def _recovery_capability(trades: list[Trade], max_pts: float = 15.0) -> float:
    """
    Measures how quickly losses are followed by wins.
    A loss immediately followed by a win = good recovery.
    """
    if len(trades) < 2:
        return max_pts * 0.5

    finished = [t for t in trades if t.pnl is not None]
    if len(finished) < 2:
        return max_pts * 0.5

    recoveries = 0
    opportunities = 0
    for i in range(len(finished) - 1):
        if finished[i].pnl < 0:
            opportunities += 1
            if finished[i + 1].pnl > 0:
                recoveries += 1

    if opportunities == 0:
        return max_pts          # no losses = perfect recovery
    return (recoveries / opportunities) * max_pts


def _stability_bonus(history: list[TrustScoreHistory], max_pts: float = 10.0) -> float:
    """Low variance in historical scores = stability bonus."""
    if len(history) < 3:
        return max_pts * 0.5
    scores = [h.trust_score for h in history[-20:]]   # last 20 snapshots
    std = statistics.stdev(scores) if len(scores) >= 2 else 0.0
    # std of 0 → full bonus; std of 20+ → 0 bonus
    return max(0.0, max_pts * (1.0 - min(std / 20.0, 1.0)))


def _stability_score(
    history: list[TrustScoreHistory],
    current_score: float,
) -> float:
    """Separate 0–100 stability index returned in TrustScore."""
    all_scores = [h.trust_score for h in history] + [current_score]
    if len(all_scores) < 2:
        return 100.0
    std = statistics.stdev(all_scores)
    return round(max(0.0, 100.0 - std * 3), 2)


def _max_losing_streak(trades: list[Trade]) -> int:
    max_streak = streak = 0
    for t in trades:
        if t.pnl is not None and t.pnl < 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    return max_streak


def _reliability_rating(score: float) -> str:
    if score >= 90:
        return "Elite"
    if score >= 75:
        return "Trusted"
    if score >= 60:
        return "Developing"
    if score >= 40:
        return "Cautious"
    return "Flagged"
