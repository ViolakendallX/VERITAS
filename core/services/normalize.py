"""
Normalizer — converts raw GetAgent API playbook response into AgentSnapshot.
Field names verified from live API: official_metrics.summary.*
"""
from core.adapters.agent_source import AgentSnapshot


def normalize(raw: dict) -> AgentSnapshot:
    s    = (raw.get("official_metrics") or {}).get("summary") or {}
    tags = raw.get("tags") or []

    agent_id = raw.get("strategy_id") or raw.get("id") or "unknown"
    name     = raw.get("display_name") or raw.get("name") or agent_id

    # Confirmed field names from live API response
    total_return = float(s.get("total_return_pct") or 0)          # e.g. 0.007 = 0.007%
    win_rate_raw = float(s.get("win_rate") or 0)                   # 0–1 float (0.24)
    win_rate     = round(win_rate_raw * 100, 2)                    # → 24.0
    total_trades = int(s.get("total_trades") or 0)                 # 50
    max_drawdown = abs(float(s.get("max_drawdown_pct") or 0))      # 0.006
    sharpe       = s.get("sharpe_ratio")                           # 1.3554
    profit_factor= float(s.get("profit_factor") or 1.0)            # 1.9503

    # Risk: low drawdown + high sharpe = low risk
    sharpe_f   = float(sharpe) if sharpe else 0
    risk_level = max(1, min(10, round(5 - sharpe_f + max_drawdown)))

    return AgentSnapshot(
        id=agent_id,
        name=name,
        provider="getagent",
        pnl=round(total_return, 4),
        win_rate=win_rate,
        total_trades=total_trades,
        max_drawdown=round(max_drawdown, 4),
        avg_holding_time=4.0,
        last_trade_at=raw.get("published_at") or "",
        risk_level=min(max(risk_level, 1), 10),
        sharpe_ratio=round(sharpe_f, 4) if sharpe_f else None,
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
