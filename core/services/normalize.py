"""
Normalizer — converts raw GetAgent API responses into AgentSnapshot format.
Handles both the list endpoint shape and direct detail endpoint shape.
"""
from core.adapters.agent_source import AgentSnapshot


def normalize(raw: dict) -> AgentSnapshot:
    """
    Map raw GetAgent API playbook data → AgentSnapshot.
    Handles the actual GetAgent response format:
      official_metrics.summary.{net_pnl, win_rate, total_trades, ...}
    """
    # GetAgent actual format: official_metrics.summary
    metrics_root = raw.get("official_metrics") or {}
    summary      = metrics_root.get("summary") or metrics_root
    tags         = raw.get("tags") or []

    agent_id = (
        raw.get("strategy_id")
        or raw.get("id")
        or raw.get("version_id")
        or "unknown"
    )
    name = raw.get("display_name") or raw.get("name") or agent_id

    # PnL — prefer total_return_pct over net_pnl (per-strategy basis)
    pnl = float(
        summary.get("total_return_pct")
        or summary.get("net_pnl")
        or raw.get("pnl")
        or 0
    )

    # Win rate — GetAgent returns 0-1 float, convert to 0-100
    win_rate_raw = float(summary.get("win_rate") or summary.get("win_rate_pct") or 0)
    win_rate     = win_rate_raw * 100 if win_rate_raw <= 1 else win_rate_raw

    total_trades = int(summary.get("total_trades") or summary.get("fill_count") or 0)

    max_drawdown = abs(float(summary.get("max_drawdown_pct") or 0))

    sharpe = summary.get("sharpe_ratio")

    # Risk level: derive from max_drawdown (higher drawdown = higher risk)
    # 0–5% DD → risk 2, 5–15% → 4, 15–30% → 6, 30–50% → 8, >50% → 10
    risk_level = min(int(max_drawdown / 5) + 2, 10) if max_drawdown > 0 else 3

    last_trade = raw.get("last_trade_at") or raw.get("published_at") or ""

    return AgentSnapshot(
        id=agent_id,
        name=name,
        provider="getagent",
        pnl=round(pnl, 4),
        win_rate=round(win_rate, 2),
        total_trades=total_trades,
        max_drawdown=round(max_drawdown, 2),
        avg_holding_time=4.0,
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
