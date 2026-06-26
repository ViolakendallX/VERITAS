"""
Normalizer — converts raw GetAgent API response into AgentSnapshot.
Verified against actual GetAgent API field names.
"""
from core.adapters.agent_source import AgentSnapshot


def normalize(raw: dict) -> AgentSnapshot:
    """
    Maps GetAgent playbook response → AgentSnapshot.
    Field paths confirmed from live API response.
    """
    summary = (raw.get("official_metrics") or {}).get("summary") or {}
    tags    = raw.get("tags") or []

    agent_id = raw.get("strategy_id") or raw.get("id") or "unknown"
    name     = raw.get("display_name") or raw.get("name") or agent_id

    total_return = float(summary.get("total_return_pct") or 0)
    win_rate_raw = float(summary.get("win_rate") or 0)      # 0–1 float
    win_rate     = round(win_rate_raw * 100, 2)             # → 0–100
    total_trades = int(summary.get("total_trades") or 0)
    max_drawdown = abs(float(summary.get("max_drawdown_pct") or 0))
    sharpe       = summary.get("sharpe_ratio")
    profit_factor= float(summary.get("profit_factor") or 1.0)

    # Derive risk level from sharpe + drawdown
    risk_level = max(1, min(10, round(10 - (float(sharpe) if sharpe else 0) * 2 + max_drawdown / 5)))

    return AgentSnapshot(
        id=agent_id,
        name=name,
        provider="getagent",
        pnl=round(total_return, 4),
        win_rate=win_rate,
        total_trades=total_trades,
        max_drawdown=round(max_drawdown, 4),
        avg_holding_time=4.0,
        last_trade_at=raw.get("published_at") or raw.get("last_trade_at") or "",
        risk_level=min(max(risk_level, 1), 10),
        sharpe_ratio=round(float(sharpe), 4) if sharpe else None,
        strategy_type=_infer_strategy(tags),
        trading_symbols=raw.get("trading_symbols") or ["BTCUSDT"],
    )


def _infer_strategy(tags: list[str]) -> str:
    _map = {
        "trend": "trend_following", "ema": "trend_following",
        "consensus": "trend_following", "multi-ema": "trend_following",
        "momentum": "momentum", "mean-reversion": "mean_reversion",
        "grid": "market_making", "arbitrage": "arbitrage",
    }
    for tag in tags:
        for key, val in _map.items():
            if key in tag.lower():
                return val
    return "trend_following"
