"""
Database layer — SQLite schema, connection management, and data access.
All writes are append-only for agents, violations, trades, and history
to preserve an immutable audit trail.
"""
import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

_default_db = Path(__file__).parent.parent.parent / "veritas.db"
DB_PATH = Path(os.environ.get("DB_PATH", str(_default_db)))

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    id                      TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    strategy_type           TEXT NOT NULL,
    declared_leverage_limit REAL NOT NULL,
    declared_position_limit REAL NOT NULL,
    declared_max_drawdown   REAL NOT NULL,
    risk_limit              REAL NOT NULL,
    created_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trades (
    id          TEXT PRIMARY KEY,
    agent_id    TEXT NOT NULL,
    symbol      TEXT NOT NULL,
    side        TEXT NOT NULL,
    size        REAL NOT NULL,
    leverage    REAL NOT NULL,
    pnl         REAL,
    entry_price REAL,
    exit_price  REAL,
    verified    INTEGER NOT NULL DEFAULT 1,
    timestamp   TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(id)
);

CREATE TABLE IF NOT EXISTS violations (
    id          TEXT PRIMARY KEY,
    agent_id    TEXT NOT NULL,
    type        TEXT NOT NULL,
    severity    TEXT NOT NULL,
    description TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(id)
);

CREATE TABLE IF NOT EXISTS trust_scores (
    agent_id            TEXT PRIMARY KEY,
    trust_score         REAL NOT NULL,
    stability_score     REAL NOT NULL,
    reliability_rating  TEXT NOT NULL,
    pnl_consistency     REAL NOT NULL,
    strategy_discipline REAL NOT NULL,
    risk_management     REAL NOT NULL,
    recovery_capability REAL NOT NULL,
    updated_at          TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(id)
);

CREATE TABLE IF NOT EXISTS trust_score_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id    TEXT NOT NULL,
    trust_score REAL NOT NULL,
    reason      TEXT,
    timestamp   TEXT NOT NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(id)
);

CREATE TABLE IF NOT EXISTS agent_activities (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id      TEXT NOT NULL,
    agent_name    TEXT NOT NULL,
    trade_type    TEXT NOT NULL,
    symbol        TEXT NOT NULL,
    position_size REAL NOT NULL,
    pnl           REAL,
    timestamp     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
    agent_id         TEXT PRIMARY KEY,
    agent_name       TEXT NOT NULL,
    allocated_amount REAL NOT NULL DEFAULT 0,
    subscribed_at    TEXT NOT NULL
);
"""


@dataclass
class Agent:
    id: str
    name: str
    strategy_type: str
    declared_leverage_limit: float
    declared_position_limit: float
    declared_max_drawdown: float
    risk_limit: float
    created_at: str


@dataclass
class Trade:
    id: str
    agent_id: str
    symbol: str
    side: str
    size: float
    leverage: float
    pnl: Optional[float]
    entry_price: Optional[float]
    exit_price: Optional[float]
    verified: bool
    timestamp: str


@dataclass
class Violation:
    id: str
    agent_id: str
    type: str
    severity: str
    description: str
    timestamp: str


@dataclass
class TrustScore:
    agent_id: str
    trust_score: float
    stability_score: float
    reliability_rating: str
    pnl_consistency: float
    strategy_discipline: float
    risk_management: float
    recovery_capability: float
    updated_at: str


@dataclass
class TrustScoreHistory:
    agent_id: str
    trust_score: float
    reason: Optional[str]
    timestamp: str


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def reset_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    init_db()


# --- Agents ---

def insert_agent(agent: Agent) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO agents
               (id, name, strategy_type, declared_leverage_limit,
                declared_position_limit, declared_max_drawdown, risk_limit, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (agent.id, agent.name, agent.strategy_type,
             agent.declared_leverage_limit, agent.declared_position_limit,
             agent.declared_max_drawdown, agent.risk_limit, agent.created_at),
        )


def get_agent(agent_id: str) -> Optional[Agent]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
    if row is None:
        return None
    return Agent(**dict(row))


def get_all_agents() -> list[Agent]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM agents ORDER BY created_at").fetchall()
    return [Agent(**dict(r)) for r in rows]


# --- Trades ---

def insert_trade(trade: Trade) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO trades
               (id, agent_id, symbol, side, size, leverage, pnl,
                entry_price, exit_price, verified, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (trade.id, trade.agent_id, trade.symbol, trade.side,
             trade.size, trade.leverage, trade.pnl,
             trade.entry_price, trade.exit_price,
             int(trade.verified), trade.timestamp),
        )


def get_trades_for_agent(agent_id: str) -> list[Trade]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM trades WHERE agent_id = ? ORDER BY timestamp",
            (agent_id,),
        ).fetchall()
    return [_row_to_trade(r) for r in rows]


def _row_to_trade(row) -> Trade:
    d = dict(row)
    d["verified"] = bool(d["verified"])
    return Trade(**d)


# --- Violations ---

def insert_violation(violation: Violation) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO violations (id, agent_id, type, severity, description, timestamp)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (violation.id, violation.agent_id, violation.type,
             violation.severity, violation.description, violation.timestamp),
        )


def get_violations_for_agent(agent_id: str) -> list[Violation]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM violations WHERE agent_id = ? ORDER BY timestamp",
            (agent_id,),
        ).fetchall()
    return [Violation(**dict(r)) for r in rows]


# --- Trust Scores ---

def upsert_trust_score(ts: TrustScore) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO trust_scores
               (agent_id, trust_score, stability_score, reliability_rating,
                pnl_consistency, strategy_discipline, risk_management,
                recovery_capability, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ts.agent_id, ts.trust_score, ts.stability_score,
             ts.reliability_rating, ts.pnl_consistency,
             ts.strategy_discipline, ts.risk_management,
             ts.recovery_capability, ts.updated_at),
        )


def get_trust_score(agent_id: str) -> Optional[TrustScore]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM trust_scores WHERE agent_id = ?", (agent_id,)
        ).fetchone()
    if row is None:
        return None
    return TrustScore(**dict(row))


def get_all_trust_scores() -> list[TrustScore]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM trust_scores ORDER BY trust_score DESC"
        ).fetchall()
    return [TrustScore(**dict(r)) for r in rows]


# --- Trust Score History ---

def append_trust_history(entry: TrustScoreHistory) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO trust_score_history (agent_id, trust_score, reason, timestamp)
               VALUES (?, ?, ?, ?)""",
            (entry.agent_id, entry.trust_score, entry.reason, entry.timestamp),
        )


def get_trust_history(agent_id: str) -> list[TrustScoreHistory]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT agent_id, trust_score, reason, timestamp
               FROM trust_score_history WHERE agent_id = ? ORDER BY timestamp""",
            (agent_id,),
        ).fetchall()
    return [TrustScoreHistory(**dict(r)) for r in rows]


def new_id() -> str:
    return str(uuid.uuid4())


def now_iso() -> str:
    return datetime.utcnow().isoformat()


# --- Agent Activities ---

@dataclass
class AgentActivity:
    id: Optional[int]
    agent_id: str
    agent_name: str
    trade_type: str
    symbol: str
    position_size: float
    pnl: Optional[float]
    timestamp: str


def insert_activity(activity: AgentActivity) -> AgentActivity:
    with get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO agent_activities
               (agent_id, agent_name, trade_type, symbol, position_size, pnl, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (activity.agent_id, activity.agent_name, activity.trade_type,
             activity.symbol, activity.position_size, activity.pnl, activity.timestamp),
        )
        row = conn.execute(
            "SELECT * FROM agent_activities WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return AgentActivity(**dict(row))


def get_all_activities() -> list[AgentActivity]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_activities ORDER BY id DESC"
        ).fetchall()
    return [AgentActivity(**dict(r)) for r in rows]


def get_activities_for_agent(agent_id: str) -> list[AgentActivity]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_activities WHERE agent_id = ? ORDER BY id DESC",
            (agent_id,),
        ).fetchall()
    return [AgentActivity(**dict(r)) for r in rows]


# --- Subscriptions ---

@dataclass
class Subscription:
    agent_id:         str
    agent_name:       str
    allocated_amount: float
    subscribed_at:    str


def subscribe(agent_id: str, agent_name: str, allocated_amount: float) -> Subscription:
    sub = Subscription(
        agent_id=agent_id,
        agent_name=agent_name,
        allocated_amount=allocated_amount,
        subscribed_at=now_iso(),
    )
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO subscriptions
               (agent_id, agent_name, allocated_amount, subscribed_at)
               VALUES (?, ?, ?, ?)""",
            (sub.agent_id, sub.agent_name, sub.allocated_amount, sub.subscribed_at),
        )
    return sub


def unsubscribe(agent_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM subscriptions WHERE agent_id = ?", (agent_id,))
    return cur.rowcount > 0


def get_subscriptions() -> list[Subscription]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM subscriptions ORDER BY subscribed_at DESC"
        ).fetchall()
    return [Subscription(**dict(r)) for r in rows]


def is_subscribed(agent_id: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM subscriptions WHERE agent_id = ?", (agent_id,)
        ).fetchone()
    return row is not None
