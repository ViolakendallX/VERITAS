from decimal import Decimal
from typing import Optional

from nautilus_trader.config import StrategyConfig
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.enums import OrderSide, TimeInForce
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.instruments import Instrument
from nautilus_trader.model.objects import Quantity
from nautilus_trader.trading.strategy import Strategy


class VeritasStrategyConfig(StrategyConfig):
    instrument_id: Optional[InstrumentId] = None
    bar_type: Optional[BarType] = None
    instrument_ids: tuple[InstrumentId, ...] = ()
    bar_types: tuple[BarType, ...] = ()
    trade_size: str = "0.01"
    fast_period: int = 8
    medium_period: int = 21
    slow_period: int = 55
    trust_threshold: int = 3


class VeritasStrategy(Strategy):
    """
    Multi-horizon EMA consensus strategy. Enters only when all three EMAs
    are aligned for `trust_threshold` consecutive bars — trust earned, not assumed.
    """

    def __init__(self, config: VeritasStrategyConfig) -> None:
        super().__init__(config)
        self.cfg = config
        self._closes: list[float] = []
        self._fast_ema: Optional[float] = None
        self._medium_ema: Optional[float] = None
        self._slow_ema: Optional[float] = None
        self._prev_direction: int = 0
        self._trust_score: int = 0
        self._position: str = "NONE"
        self._instrument: Optional[Instrument] = None

    def on_start(self) -> None:
        bar_type = self.cfg.bar_type or (
            self.cfg.bar_types[0] if self.cfg.bar_types else None
        )
        instrument_id = self.cfg.instrument_id or (
            self.cfg.instrument_ids[0] if self.cfg.instrument_ids else None
        )
        if bar_type is None or instrument_id is None:
            raise RuntimeError("bar_type and instrument_id must be set")
        self._instrument = self.cache.instrument(instrument_id)
        self.subscribe_bars(bar_type)

    @staticmethod
    def _ema_step(prev: Optional[float], value: float, period: int) -> float:
        if prev is None:
            return value
        alpha = 2.0 / (period + 1)
        return alpha * value + (1.0 - alpha) * prev

    def _consensus_direction(self) -> int:
        if self._fast_ema is None or self._medium_ema is None or self._slow_ema is None:
            return 0
        if self._fast_ema > self._medium_ema > self._slow_ema:
            return 1
        if self._fast_ema < self._medium_ema < self._slow_ema:
            return -1
        return 0

    def on_bar(self, bar: Bar) -> None:
        close = float(bar.close)
        self._closes.append(close)

        self._fast_ema = self._ema_step(self._fast_ema, close, self.cfg.fast_period)
        self._medium_ema = self._ema_step(self._medium_ema, close, self.cfg.medium_period)
        self._slow_ema = self._ema_step(self._slow_ema, close, self.cfg.slow_period)

        warmup = max(self.cfg.slow_period, self.cfg.medium_period, self.cfg.fast_period) + 1
        if len(self._closes) < warmup:
            return

        direction = self._consensus_direction()

        if direction != 0 and direction == self._prev_direction:
            self._trust_score += 1
        else:
            self._trust_score = 1 if direction != 0 else 0
        self._prev_direction = direction

        instrument = self._instrument
        if instrument is None:
            return

        qty = Quantity(Decimal(self.cfg.trade_size), instrument.size_precision)

        # Exit: consensus broken
        if self._position == "LONG" and direction != 1:
            self._close_open(instrument.id, OrderSide.SELL)
            self._position = "NONE"
            return
        if self._position == "SHORT" and direction != -1:
            self._close_open(instrument.id, OrderSide.BUY)
            self._position = "NONE"
            return

        # Entry: trust earned
        if self._position == "NONE" and self._trust_score >= self.cfg.trust_threshold:
            if direction == 1:
                self._submit(instrument.id, OrderSide.BUY, qty)
                self._position = "LONG"
            elif direction == -1:
                self._submit(instrument.id, OrderSide.SELL, qty)
                self._position = "SHORT"

    def _submit(
        self,
        instrument_id: InstrumentId,
        side: OrderSide,
        quantity: Quantity,
    ) -> None:
        order = self.order_factory.market(
            instrument_id=instrument_id,
            order_side=side,
            quantity=quantity,
            time_in_force=TimeInForce.GTC,
        )
        self.submit_order(order)

    def _close_open(self, instrument_id: InstrumentId, side: OrderSide) -> None:
        for position in self.cache.positions_open(instrument_id=instrument_id):
            self._submit(instrument_id, side, position.quantity)

    def on_stop(self) -> None:
        if self._instrument is not None:
            self.cancel_all_orders(self._instrument.id)
            self.close_all_positions(self._instrument.id)
