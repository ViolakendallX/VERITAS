"""
Seeds demo registry agents into VERITAS.
These agents exist solely to showcase the Registry feature at the hackathon.
Each is clearly labelled status='demo'.
"""
import random
from datetime import datetime, timedelta
from core.database import models as db
from core.engines  import trust_scoring


_DEMO_AGENTS = [
    {
        "id":            "reg-alpha-momentum",
        "agent_id":      "reg-alpha-momentum",
        "agent_name":    "Alpha Momentum Bot",
        "exchange":      "Binance",
        "strategy_type": "trend_following",
        "description":   "Momentum-driven BTC/ETH trend strategy using EMA confluence and volume confirmation.",
        "website":       "https://alphamomentum.io",
        "twitter":       "@AlphaMomentumBot",
        "docs_url":      "https://docs.alphamomentum.io",
        "win_rate":      68.4,
        "total_trades":  312,
        "pnl":           2840.52,
        "max_drawdown":  8.3,
        "leverage":      3.0,
        "symbols":       ["BTCUSDT", "ETHUSDT"],
        "risk_level":    4,
    },
    {
        "id":            "reg-delta-grid",
        "agent_id":      "reg-delta-grid",
        "agent_name":    "DeltaGrid AI",
        "exchange":      "Bybit",
        "strategy_type": "market_making",
        "description":   "Adaptive grid trading across 5 pairs. Profits from range-bound markets with dynamic grid spacing.",
        "website":       "https://deltagrid.ai",
        "twitter":       "@DeltaGridAI",
        "docs_url":      None,
        "win_rate":      71.2,
        "total_trades":  1847,
        "pnl":           1205.88,
        "max_drawdown":  5.1,
        "leverage":      2.0,
        "symbols":       ["BTCUSDT", "ETHUSDT", "SOLUSDT"],
        "risk_level":    3,
    },
    {
        "id":            "reg-nexus-quant",
        "agent_id":      "reg-nexus-quant",
        "agent_name":    "Nexus Quant",
        "exchange":      "OKX",
        "strategy_type": "mean_reversion",
        "description":   "Statistical mean reversion on ETH and SOL with Bollinger Band z-score entry signals.",
        "website":       "https://nexusquant.trade",
        "twitter":       "@NexusQuant",
        "docs_url":      "https://nexusquant.trade/docs",
        "win_rate":      74.6,
        "total_trades":  528,
        "pnl":           4612.30,
        "max_drawdown":  6.7,
        "leverage":      4.0,
        "symbols":       ["ETHUSDT", "SOLUSDT"],
        "risk_level":    4,
    },
    {
        "id":            "reg-pulse-trader",
        "agent_id":      "reg-pulse-trader",
        "agent_name":    "PulseTrader",
        "exchange":      "Bitget",
        "strategy_type": "momentum",
        "description":   "Crypto momentum agent scoring assets on RSI, MACD, and on-chain flow. Trades top-5 by score.",
        "website":       None,
        "twitter":       "@PulseTraderBot",
        "docs_url":      None,
        "win_rate":      59.8,
        "total_trades":  203,
        "pnl":           780.14,
        "max_drawdown":  14.2,
        "leverage":      5.0,
        "symbols":       ["BTCUSDT"],
        "risk_level":    6,
    },
    {
        "id":            "reg-zenai-arb",
        "agent_id":      "reg-zenai-arb",
        "agent_name":    "ZenAI Arbitrage",
        "exchange":      "Multi-Exchange",
        "strategy_type": "arbitrage",
        "description":   "Cross-exchange spot arbitrage between Binance, OKX and Bybit. Latency-optimised execution.",
        "website":       "https://zenai.finance",
        "twitter":       "@ZenAIFinance",
        "docs_url":      "https://zenai.finance/whitepaper",
        "win_rate":      83.1,
        "total_trades":  4201,
        "pnl":           952.66,
        "max_drawdown":  2.4,
        "leverage":      1.0,
        "symbols":       ["BTCUSDT", "ETHUSDT"],
        "risk_level":    2,
    },
]


def _iso(days_ago: float) -> str:
    return (datetime.utcnow() - timedelta(days=days_ago)).isoformat()


def seed_registry() -> None:
    rng = random.Random(42)

    for d in _DEMO_AGENTS:
        # Skip if already seeded
        if db.get_agent(d["agent_id"]):
            continue

        # Create VERITAS Agent record
        agent = db.Agent(
            id=d["agent_id"],
            name=d["agent_name"],
            strategy_type=d["strategy_type"],
            declared_leverage_limit=d["leverage"],
            declared_position_limit=10000.0,
            declared_max_drawdown=d["max_drawdown"] / 100,
            risk_limit=10000.0,
            created_at=_iso(rng.uniform(30, 120)),
        )
        db.insert_agent(agent)

        # Seed realistic trades
        finished = []
        for i in range(d["total_trades"]):
            is_win  = rng.random() < (d["win_rate"] / 100)
            pnl     = rng.uniform(5, 80) if is_win else rng.uniform(-40, -2)
            symbol  = rng.choice(d["symbols"])
            finished.append(db.Trade(
                id=db.new_id(),
                agent_id=d["agent_id"],
                symbol=symbol,
                side=rng.choice(["long", "short"]),
                size=round(rng.uniform(100, 2000), 2),
                leverage=round(rng.uniform(1, d["leverage"]), 1),
                pnl=round(pnl, 4),
                entry_price=round(rng.uniform(20000, 70000), 2),
                exit_price=round(rng.uniform(20000, 70000), 2),
                verified=True,
                timestamp=_iso(rng.uniform(0, 90)),
            ))
        for trade in finished:
            db.insert_trade(trade)

        # Seed trust score history
        base_score = 50 + (d["win_rate"] - 50) * 0.6 + (1 - d["max_drawdown"] / 20) * 10
        for j in range(10):
            score = max(0, min(100, base_score + rng.uniform(-5, 5)))
            db.append_trust_history(db.TrustScoreHistory(
                agent_id=d["agent_id"],
                trust_score=round(score, 2),
                reason="historical snapshot",
                timestamp=_iso((10 - j) * 7.0),
            ))

        # Calculate and upsert trust score
        all_trades  = db.get_trades_for_agent(d["agent_id"])
        all_viols   = db.get_violations_for_agent(d["agent_id"])
        history     = db.get_trust_history(d["agent_id"])
        ts = trust_scoring.calculate(agent, all_trades, all_viols, history)
        db.upsert_trust_score(ts)

        # Insert registry entry
        db.insert_registry(db.RegistryEntry(
            id=d["id"],
            agent_id=d["agent_id"],
            agent_name=d["agent_name"],
            exchange=d["exchange"],
            strategy_type=d["strategy_type"],
            description=d["description"],
            website=d["website"],
            twitter=d["twitter"],
            docs_url=d["docs_url"],
            status="demo",
            registered_at=_iso(rng.uniform(30, 90)),
        ))
