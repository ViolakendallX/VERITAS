from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ActivityIn(BaseModel):
    """
    What we RECEIVE when storing a new activity.
    The agent (or Bitget integration) sends these fields to us.
    """
    agent_id:      str
    agent_name:    str
    trade_type:    str    # e.g. "BUY", "SELL", "LONG", "SHORT", "CLOSE"
    symbol:        str    # e.g. "BTCUSDT"
    position_size: float  # how much was traded in USDT
    pnl:           Optional[float] = None   # profit/loss (can be empty for open trades)
    timestamp:     Optional[str]   = None   # if not provided, we auto-fill it


class ActivityOut(BaseModel):
    """
    What we RETURN when someone reads an activity.
    Same as above, plus the auto-generated id from the database.
    """
    id:            int
    agent_id:      str
    agent_name:    str
    trade_type:    str
    symbol:        str
    position_size: float
    pnl:           Optional[float]
    timestamp:     str
