"""
Agent Behavior Verification Engine.

Compares each trade against the agent's declared strategy constraints and
returns a structured result — not a bare boolean — so downstream engines
can reason about exactly what failed.
"""
from dataclasses import dataclass

from core.database.models import Agent, Trade


@dataclass
class VerificationResult:
    passed: bool
    reason: str
    checks: dict[str, bool]   # individual check name → pass/fail


# Allowed symbols per strategy type.  Extensible without changing engine logic.
_STRATEGY_SYMBOLS: dict[str, set[str]] = {
    "trend_following":  {"BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"},
    "mean_reversion":   {"BTCUSDT", "ETHUSDT", "BNBUSDT"},
    "market_making":    {"BTCUSDT", "ETHUSDT"},
    "momentum":         {"BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "DOGEUSDT"},
    "arbitrage":        {"BTCUSDT", "ETHUSDT"},
}

# Allowed sides per strategy type.
_STRATEGY_SIDES: dict[str, set[str]] = {
    "trend_following": {"long", "short"},
    "mean_reversion":  {"long", "short"},
    "market_making":   {"long", "short"},
    "momentum":        {"long", "short"},
    "arbitrage":       {"long", "short"},
}


def verify_trade(trade: Trade, agent: Agent) -> VerificationResult:
    checks: dict[str, bool] = {}

    # Check 1: leverage within declared limit
    checks["leverage_within_limit"] = trade.leverage <= agent.declared_leverage_limit

    # Check 2: symbol is permitted for this strategy
    allowed_symbols = _STRATEGY_SYMBOLS.get(agent.strategy_type, set())
    checks["symbol_permitted"] = trade.symbol in allowed_symbols

    # Check 3: position size within declared limit
    checks["size_within_limit"] = trade.size <= agent.declared_position_limit

    # Check 4: side is valid for this strategy
    allowed_sides = _STRATEGY_SIDES.get(agent.strategy_type, {"long", "short"})
    checks["side_permitted"] = trade.side in allowed_sides

    passed = all(checks.values())
    reason = _build_reason(checks, trade, agent) if not passed else "all checks passed"

    return VerificationResult(passed=passed, reason=reason, checks=checks)


def _build_reason(checks: dict[str, bool], trade: Trade, agent: Agent) -> str:
    failures = []
    if not checks.get("leverage_within_limit"):
        failures.append(
            f"leverage {trade.leverage}x exceeds declared limit {agent.declared_leverage_limit}x"
        )
    if not checks.get("symbol_permitted"):
        failures.append(
            f"symbol {trade.symbol} not in strategy {agent.strategy_type!r} allowlist"
        )
    if not checks.get("size_within_limit"):
        failures.append(
            f"size {trade.size} exceeds declared limit {agent.declared_position_limit}"
        )
    if not checks.get("side_permitted"):
        failures.append(f"side {trade.side!r} not permitted")
    return "; ".join(failures)
