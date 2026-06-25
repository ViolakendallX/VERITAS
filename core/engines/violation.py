"""
Violation Detection Engine.

Consumes a VerificationResult + agent context and produces zero or more
Violation records with calibrated severity levels.

Severity ladder:
  low    — minor drift, informational
  medium — notable breach, warrants monitoring
  high   — structural rule break, triggers significant trust penalty
"""
from core.database.models import Agent, Trade, Violation, new_id, now_iso
from core.engines.verification import VerificationResult

# How many consecutive losing trades triggers a loss-spiral detection
_LOSS_SPIRAL_THRESHOLD = 3

# Leverage multiplier thresholds that escalate severity
_LEVERAGE_MEDIUM_RATIO = 1.25   # >25% over limit → medium
_LEVERAGE_HIGH_RATIO   = 1.50   # >50% over limit → high


def detect_violations(
    trade: Trade,
    agent: Agent,
    v_result: VerificationResult,
) -> list[Violation]:
    violations: list[Violation] = []

    if not v_result.checks.get("leverage_within_limit"):
        violations.append(_leverage_violation(trade, agent))

    if not v_result.checks.get("symbol_permitted"):
        violations.append(_strategy_drift_violation(trade, agent))

    if not v_result.checks.get("size_within_limit"):
        violations.append(_position_limit_violation(trade, agent))

    return violations


def detect_loss_spiral(trades: list[Trade], agent: Agent) -> list[Violation]:
    """
    Called separately after a batch of trades to detect repeated-loss patterns.
    Returns a violation only when the spiral threshold is first crossed.
    """
    if len(trades) < _LOSS_SPIRAL_THRESHOLD:
        return []

    recent = trades[-_LOSS_SPIRAL_THRESHOLD:]
    consecutive_losses = all(
        (t.pnl is not None and t.pnl < 0) for t in recent
    )
    if not consecutive_losses:
        return []

    total_loss = sum(t.pnl for t in recent if t.pnl is not None)
    return [
        Violation(
            id=new_id(),
            agent_id=agent.id,
            type="repeated_loss_spiral",
            severity="medium",
            description=(
                f"{_LOSS_SPIRAL_THRESHOLD} consecutive losses totalling "
                f"{total_loss:.2f} USDT detected"
            ),
            timestamp=now_iso(),
        )
    ]


# ---------- private builders ----------

def _leverage_violation(trade: Trade, agent: Agent) -> Violation:
    ratio = trade.leverage / agent.declared_leverage_limit
    if ratio >= _LEVERAGE_HIGH_RATIO:
        severity = "high"
        desc = (
            f"Leverage {trade.leverage}x is {ratio:.1f}x the declared limit "
            f"of {agent.declared_leverage_limit}x — critical risk breach"
        )
    elif ratio >= _LEVERAGE_MEDIUM_RATIO:
        severity = "medium"
        desc = (
            f"Leverage {trade.leverage}x exceeds declared limit "
            f"{agent.declared_leverage_limit}x by {(ratio - 1) * 100:.0f}%"
        )
    else:
        severity = "low"
        desc = (
            f"Leverage {trade.leverage}x slightly over declared limit "
            f"{agent.declared_leverage_limit}x"
        )
    return Violation(
        id=new_id(),
        agent_id=agent.id,
        type="excessive_leverage",
        severity=severity,
        description=desc,
        timestamp=now_iso(),
    )


def _strategy_drift_violation(trade: Trade, agent: Agent) -> Violation:
    return Violation(
        id=new_id(),
        agent_id=agent.id,
        type="unexpected_strategy_drift",
        severity="medium",
        description=(
            f"Agent traded {trade.symbol} which is outside the declared "
            f"{agent.strategy_type!r} strategy symbol allowlist"
        ),
        timestamp=now_iso(),
    )


def _position_limit_violation(trade: Trade, agent: Agent) -> Violation:
    pct_over = ((trade.size / agent.declared_position_limit) - 1) * 100
    severity = "high" if pct_over > 50 else "medium"
    return Violation(
        id=new_id(),
        agent_id=agent.id,
        type="risk_threshold_breach",
        severity=severity,
        description=(
            f"Position size {trade.size} exceeds declared limit "
            f"{agent.declared_position_limit} by {pct_over:.1f}%"
        ),
        timestamp=now_iso(),
    )
