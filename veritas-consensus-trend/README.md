# VERITAS Consensus Trust

策略 / Strategy

VERITAS Consensus Trust is a trend-following BTC perpetual futures strategy built on
a single principle: trust should be earned through consistent, repeatable behavior —
not granted on the first signal. The strategy only commits capital when three
independent moving-average horizons have agreed on the same direction for a qualifying
streak of bars, treating that accumulated alignment as a trust score. The higher the
score, the more confident the signal; if consensus breaks, the position closes
immediately and the score resets.

This design maps directly to the VERITAS philosophy: agents (or strategies) that
demonstrate disciplined, consistent behavior over time earn more trust and more
capital allocation. Those that flip erratically — like a consensus that forms and
breaks within a few bars — earn nothing.

## 开仓 / Entry

The strategy computes three exponential moving averages of the hourly close price:
a fast horizon, a medium horizon, and a slow horizon. On each bar it checks whether
all three are stacked in strict order:

- **Long signal**: fast > medium > slow — all horizons agree the price trend is upward
- **Short signal**: fast < medium < slow — all horizons agree the trend is downward
- **No signal**: any horizon out of order — incomplete consensus, no trade

Consecutive bars where the same directional consensus holds increment a trust counter.
A new position is opened only once this counter reaches the configured trust threshold,
meaning the consensus has been consistently present for at least that many bars. The
first bar that crosses the threshold triggers the market order; all subsequent bars in
the same consensus continue the position without adding to it.

## 平仓 / Exit

There is no separate take-profit or stop-loss. The strategy exits when the consensus
breaks — any of the three horizons crossing out of alignment. At that point:

1. The open position is closed with a market order at the current bar close
2. The trust counter resets to zero
3. No new position opens until the threshold is re-earned

This keeps entry and exit rules symmetric: a position lives exactly as long as the
three-horizon consensus holds. The cost of this design is that exits may lag in fast
reversals; the benefit is that the strategy does not get shaken out by brief spikes
or noise.

## Parameters / 参数

| Parameter | Default | Effect |
|---|---|---|
| `trust_threshold` | 3 | Bars of consecutive consensus required before entry. Higher = fewer, more patient trades. |
| `leverage` | 3 | Multiplies position size. Does not change entry logic; affects P&L amplitude only. |
| `margin_budget` | 100 USDT | Platform uses this as the denominator for strategy return %. |
| `trading_symbols` | BTCUSDT | Target perpetual contract. |

## Backtest Metrics / 回测指标

The backtest runs on hourly BTC perpetual data from Binance. The platform rewrites
`total_return_pct` on a per-strategy basis (`net_pnl / margin_budget * 100`). Account
return and strategy return will differ when the starting balance in the replay differs
from the margin budget.

Key metrics reported:
- `total_return_pct` — strategy return (net PnL ÷ margin budget)
- `max_drawdown_pct` — largest peak-to-trough account drawdown during the replay
- `win_rate` — fraction of closed trades that were profitable
- `total_trades` — count of completed round-trips
- `sharpe_ratio` — risk-adjusted return (finite only when trades exist)
- `profit_factor` — gross profit ÷ gross loss

## 风险 / Risk

- **Choppy markets**: The three-horizon alignment is fragile in range-bound or oscillating
  price action. The strategy will open and close positions rapidly, accumulating fees
  and small losses without trend reward.
- **Slippage on exits**: When consensus breaks on a large gap candle, the exit market
  order may fill significantly worse than the close price used in replay.
- **Leverage risk**: At the default leverage, a single sustained move against the position
  can draw down a meaningful fraction of the margin budget. Raise leverage only if you
  accept proportionally higher drawdown.
- **Past performance**: Historical backtest metrics reflect one set of market conditions.
  They are not a guarantee of future performance and should not be interpreted as a
  forward return estimate.
