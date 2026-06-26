"""
Normalizer — converts raw GetAgent API responses into AgentSnapshot format.
Handles both the list endpoint shape and direct detail endpoint shape.
"""
from core.adapters.agent_source import AgentSnapshot


def normalize(raw: dict) -> AgentSnapshot:
    """
    Map raw GetAgent playbook data → AgentSnapshot.
    Tolerant of missing fields — defaults to safe zeros.
    """
    perf  = raw.get("performance") or raw.get("official_metrics") or {}
    risk  = raw.get("risk") or {}
    tags  = raw.get("tags") or []

    agent_id = (
        raw.get("id")
        or raw.get("strategy_id")
        or raw.get("version_id")
        or "unknown"
    )
    name = raw.get("name") or raw.get("display_name") or agent_id

    # PnL — try multiple field paths
    pnl = float(
        perf.get("pnl")
        or perf.get("total_return_pct")
        or raw.get("pnl")
        or 0
    )

    # Win rate — GetAgent may return 0-1 or 0-100
    win_rate_raw = float(
        perf.get("winRate")
        or perf.get("win_rate")
        or raw.get("winRate")
        or 0
    )
    win_rate = win_rate_raw * 100 if win_rate_raw <= 1 else win_rate_raw

    total_trades = int(
        perf.get("trades")
        or perf.get("total_trades")
        or raw.get("totalTrades")
        or 0
    )

    max_drawdown = abs(float(
        risk.get("drawdown")
        or perf.get("max_drawdown_pct")
        or raw.get("maxDrawdown")
        or 0
    ))

    avg_holding = float(
        raw.get("avgHoldingTime")
        or raw.get("avg_holding_time")
        or 4.0
    )

    risk_level = int(
        risk.get("score")
        or raw.get("riskLevel")
        or raw.get("risk_level")
        or 3
    )

    sharpe = perf.get("sharpe_ratio") or perf.get("sharpe") or raw.get("sharpeRatio")

    last_trade = (
        raw.get("lastTradeAt")
        or raw.get("last_trade_at")
        or raw.get("published_at")
        or ""
    )

    return AgentSnapshot(
        id=agent_id,
        name=name,
        provider="getagent",
        pnl=round(pnl, 4),
        win_rate=round(win_rate, 2),
        total_trades=total_trades,
        max_drawdown=round(max_drawdown, 2),
        avg_holding_time=avg_holding,
        last_trade_at=last_trade,
        risk_level=min(max(risk_level, 1), 10),
        sharpe_ratio=float(sharpe) if sharpe else None,
        strategy_type=_infer_strategy(tags),
        trading_symbols=raw.get("trading_symbols") or ["BTCUSDT"],
    )


def _infer_strategy(tags: list[str]) -> str:
    _map = {
        "trend": "trend_following", "ema": "trend_following",
        "momentum": "momentum", "mean-reversion": "mean_reversion",
        "grid": "market_making", "arbitrage": "arbitrage",
    }
    for tag in tags:
        for key, val in _map.items():
            if key in tag.lower():
                return val
    return "trend_following"
