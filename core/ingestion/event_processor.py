"""
Data ingestion layer — normalises incoming trading events and routes them
through the verification → violation → trust-scoring pipeline.
"""
from dataclasses import dataclass
from typing import Optional

from core.database import models as db
from core.engines import verification, violation, trust_scoring


@dataclass
class TradeEvent:
    """Raw event emitted by a Bitget AI agent."""
    agent_id: str
    symbol: str
    side: str           # 'long' | 'short'
    size: float
    leverage: float
    pnl: Optional[float] = None
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None


@dataclass
class ProcessResult:
    trade_id: str
    verified: bool
    verification_reason: str
    violations_created: list[db.Violation]
    trust_score_before: Optional[float]
    trust_score_after: float


def process_trade_event(event: TradeEvent) -> ProcessResult:
    """
    Full pipeline: ingest → verify → detect violations → recalculate trust.
    Returns a ProcessResult so the caller can inspect every decision made.
    """
    agent = db.get_agent(event.agent_id)
    if agent is None:
        raise ValueError(f"Unknown agent: {event.agent_id}")

    # Capture current score before this event changes it
    current_ts = db.get_trust_score(event.agent_id)
    score_before = current_ts.trust_score if current_ts else None

    # 1. Persist the raw trade
    trade = db.Trade(
        id=db.new_id(),
        agent_id=event.agent_id,
        symbol=event.symbol,
        side=event.side,
        size=event.size,
        leverage=event.leverage,
        pnl=event.pnl,
        entry_price=event.entry_price,
        exit_price=event.exit_price,
        verified=True,
        timestamp=db.now_iso(),
    )

    # 2. Verify against declared strategy
    v_result = verification.verify_trade(trade, agent)
    trade.verified = v_result.passed
    db.insert_trade(trade)

    # 3. Detect violations from this trade
    new_violations = violation.detect_violations(trade, agent, v_result)
    for v in new_violations:
        db.insert_violation(v)

    # 4. Recalculate trust score
    all_trades = db.get_trades_for_agent(event.agent_id)
    all_violations = db.get_violations_for_agent(event.agent_id)
    history = db.get_trust_history(event.agent_id)
    new_score = trust_scoring.calculate(agent, all_trades, all_violations, history)
    db.upsert_trust_score(new_score)

    reason = _build_history_reason(v_result, new_violations)
    db.append_trust_history(db.TrustScoreHistory(
        agent_id=event.agent_id,
        trust_score=new_score.trust_score,
        reason=reason,
        timestamp=db.now_iso(),
    ))

    return ProcessResult(
        trade_id=trade.id,
        verified=v_result.passed,
        verification_reason=v_result.reason,
        violations_created=new_violations,
        trust_score_before=score_before,
        trust_score_after=new_score.trust_score,
    )


def _build_history_reason(
    v_result: "verification.VerificationResult",
    violations: list[db.Violation],
) -> str:
    if not violations and v_result.passed:
        return "compliant trade"
    parts = []
    if not v_result.passed:
        parts.append(f"unverified: {v_result.reason}")
    for viol in violations:
        parts.append(f"{viol.severity} violation: {viol.type}")
    return "; ".join(parts)
