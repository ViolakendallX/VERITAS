"""
Database layer — dual-backend: PostgreSQL (Vercel/Neon) or SQLite (local).
Set DATABASE_URL env var for PostgreSQL. Falls back to SQLite automatically.
"""
import os
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

DATABASE_URL = os.environ.get("DATABASE_URL")
USE_PG       = bool(DATABASE_URL)

if USE_PG:
    import psycopg2
    import psycopg2.extras
else:
    import sqlite3
    _default_db = Path(__file__).parent.parent.parent / "veritas.db"
    DB_PATH     = Path(os.environ.get("DB_PATH", str(_default_db)))

# Placeholder token differs between backends
PH = "%s" if USE_PG else "?"


# ── Schema ────────────────────────────────────────────────────────────────────

def _schema_statements() -> list[str]:
    if USE_PG:
        return [
            """CREATE TABLE IF NOT EXISTS agents (
                id                      TEXT PRIMARY KEY,
                name                    TEXT NOT NULL,
                strategy_type           TEXT NOT NULL,
                declared_leverage_limit DOUBLE PRECISION NOT NULL,
                declared_position_limit DOUBLE PRECISION NOT NULL,
                declared_max_drawdown   DOUBLE PRECISION NOT NULL,
                risk_limit              DOUBLE PRECISION NOT NULL,
                created_at              TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS trades (
                id          TEXT PRIMARY KEY,
                agent_id    TEXT NOT NULL,
                symbol      TEXT NOT NULL,
                side        TEXT NOT NULL,
                size        DOUBLE PRECISION NOT NULL,
                leverage    DOUBLE PRECISION NOT NULL,
                pnl         DOUBLE PRECISION,
                entry_price DOUBLE PRECISION,
                exit_price  DOUBLE PRECISION,
                verified    INTEGER NOT NULL DEFAULT 1,
                timestamp   TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS violations (
                id          TEXT PRIMARY KEY,
                agent_id    TEXT NOT NULL,
                type        TEXT NOT NULL,
                severity    TEXT NOT NULL,
                description TEXT NOT NULL,
                timestamp   TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS trust_scores (
                agent_id            TEXT PRIMARY KEY,
                trust_score         DOUBLE PRECISION NOT NULL,
                stability_score     DOUBLE PRECISION NOT NULL,
                reliability_rating  TEXT NOT NULL,
                pnl_consistency     DOUBLE PRECISION NOT NULL,
                strategy_discipline DOUBLE PRECISION NOT NULL,
                risk_management     DOUBLE PRECISION NOT NULL,
                recovery_capability DOUBLE PRECISION NOT NULL,
                updated_at          TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS trust_score_history (
                id          SERIAL PRIMARY KEY,
                agent_id    TEXT NOT NULL,
                trust_score DOUBLE PRECISION NOT NULL,
                reason      TEXT,
                timestamp   TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS agent_activities (
                id            SERIAL PRIMARY KEY,
                agent_id      TEXT NOT NULL,
                agent_name    TEXT NOT NULL,
                trade_type    TEXT NOT NULL,
                symbol        TEXT NOT NULL,
                position_size DOUBLE PRECISION NOT NULL,
                pnl           DOUBLE PRECISION,
                timestamp     TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS subscriptions (
                agent_id         TEXT PRIMARY KEY,
                agent_name       TEXT NOT NULL,
                allocated_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                subscribed_at    TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS registry (
                id            TEXT PRIMARY KEY,
                agent_id      TEXT NOT NULL,
                agent_name    TEXT NOT NULL,
                exchange      TEXT NOT NULL,
                strategy_type TEXT NOT NULL,
                description   TEXT,
                website       TEXT,
                twitter       TEXT,
                docs_url      TEXT,
                status        TEXT NOT NULL DEFAULT 'demo',
                registered_at TEXT NOT NULL
            )""",
        ]
    else:
        return ["""
            CREATE TABLE IF NOT EXISTS agents (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, strategy_type TEXT NOT NULL,
                declared_leverage_limit REAL NOT NULL, declared_position_limit REAL NOT NULL,
                declared_max_drawdown REAL NOT NULL, risk_limit REAL NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS trades (
                id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, symbol TEXT NOT NULL,
                side TEXT NOT NULL, size REAL NOT NULL, leverage REAL NOT NULL,
                pnl REAL, entry_price REAL, exit_price REAL,
                verified INTEGER NOT NULL DEFAULT 1, timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS violations (
                id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, type TEXT NOT NULL,
                severity TEXT NOT NULL, description TEXT NOT NULL, timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS trust_scores (
                agent_id TEXT PRIMARY KEY, trust_score REAL NOT NULL,
                stability_score REAL NOT NULL, reliability_rating TEXT NOT NULL,
                pnl_consistency REAL NOT NULL, strategy_discipline REAL NOT NULL,
                risk_management REAL NOT NULL, recovery_capability REAL NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS trust_score_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL,
                trust_score REAL NOT NULL, reason TEXT, timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT, agent_id TEXT NOT NULL,
                agent_name TEXT NOT NULL, trade_type TEXT NOT NULL, symbol TEXT NOT NULL,
                position_size REAL NOT NULL, pnl REAL, timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS subscriptions (
                agent_id TEXT PRIMARY KEY, agent_name TEXT NOT NULL,
                allocated_amount REAL NOT NULL DEFAULT 0, subscribed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS registry (
                id TEXT PRIMARY KEY, agent_id TEXT NOT NULL,
                agent_name TEXT NOT NULL, exchange TEXT NOT NULL,
                strategy_type TEXT NOT NULL, description TEXT,
                website TEXT, twitter TEXT, docs_url TEXT,
                status TEXT NOT NULL DEFAULT 'demo', registered_at TEXT NOT NULL
            );
        """]


# ── Connection ────────────────────────────────────────────────────────────────

@contextmanager
def get_conn():
    if USE_PG:
        conn = psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
    else:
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


def _exec(conn, sql: str, params=()) -> "cursor":
    cur = conn.cursor()
    cur.execute(sql, params)
    return cur


def _fetchone(conn, sql: str, params=()) -> Optional[dict]:
    cur = _exec(conn, sql, params)
    row = cur.fetchone()
    return dict(row) if row else None


def _fetchall(conn, sql: str, params=()) -> list[dict]:
    cur = _exec(conn, sql, params)
    return [dict(r) for r in cur.fetchall()]


def init_db() -> None:
    with get_conn() as conn:
        for stmt in _schema_statements():
            if USE_PG:
                _exec(conn, stmt)
            else:
                conn.executescript(stmt)


def reset_db() -> None:
    if not USE_PG:
        if DB_PATH.exists():
            DB_PATH.unlink()
    init_db()


# ── Dataclasses ───────────────────────────────────────────────────────────────

@dataclass
class Agent:
    id: str; name: str; strategy_type: str
    declared_leverage_limit: float; declared_position_limit: float
    declared_max_drawdown: float; risk_limit: float; created_at: str

@dataclass
class Trade:
    id: str; agent_id: str; symbol: str; side: str
    size: float; leverage: float; pnl: Optional[float]
    entry_price: Optional[float]; exit_price: Optional[float]
    verified: bool; timestamp: str

@dataclass
class Violation:
    id: str; agent_id: str; type: str; severity: str
    description: str; timestamp: str

@dataclass
class TrustScore:
    agent_id: str; trust_score: float; stability_score: float
    reliability_rating: str; pnl_consistency: float
    strategy_discipline: float; risk_management: float
    recovery_capability: float; updated_at: str

@dataclass
class TrustScoreHistory:
    agent_id: str; trust_score: float
    reason: Optional[str]; timestamp: str

@dataclass
class AgentActivity:
    id: Optional[int]; agent_id: str; agent_name: str
    trade_type: str; symbol: str; position_size: float
    pnl: Optional[float]; timestamp: str

@dataclass
class Subscription:
    agent_id: str; agent_name: str
    allocated_amount: float; subscribed_at: str


# ── Agents ────────────────────────────────────────────────────────────────────

def insert_agent(agent: Agent) -> None:
    with get_conn() as conn:
        if USE_PG:
            _exec(conn, f"""
                INSERT INTO agents (id,name,strategy_type,declared_leverage_limit,
                    declared_position_limit,declared_max_drawdown,risk_limit,created_at)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})
                ON CONFLICT (id) DO UPDATE SET
                    name=EXCLUDED.name, strategy_type=EXCLUDED.strategy_type""",
                (agent.id, agent.name, agent.strategy_type, agent.declared_leverage_limit,
                 agent.declared_position_limit, agent.declared_max_drawdown,
                 agent.risk_limit, agent.created_at))
        else:
            _exec(conn, f"""INSERT OR REPLACE INTO agents
                (id,name,strategy_type,declared_leverage_limit,declared_position_limit,
                 declared_max_drawdown,risk_limit,created_at)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})""",
                (agent.id, agent.name, agent.strategy_type, agent.declared_leverage_limit,
                 agent.declared_position_limit, agent.declared_max_drawdown,
                 agent.risk_limit, agent.created_at))


def get_agent(agent_id: str) -> Optional[Agent]:
    with get_conn() as conn:
        row = _fetchone(conn, f"SELECT * FROM agents WHERE id={PH}", (agent_id,))
    return Agent(**row) if row else None


def get_all_agents() -> list[Agent]:
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT * FROM agents ORDER BY created_at")
    return [Agent(**r) for r in rows]


# ── Trades ────────────────────────────────────────────────────────────────────

def insert_trade(trade: Trade) -> None:
    with get_conn() as conn:
        _exec(conn, f"""INSERT INTO trades
            (id,agent_id,symbol,side,size,leverage,pnl,entry_price,exit_price,verified,timestamp)
            VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})""",
            (trade.id, trade.agent_id, trade.symbol, trade.side, trade.size,
             trade.leverage, trade.pnl, trade.entry_price, trade.exit_price,
             int(trade.verified), trade.timestamp))


def get_trades_for_agent(agent_id: str) -> list[Trade]:
    with get_conn() as conn:
        rows = _fetchall(conn,
            f"SELECT * FROM trades WHERE agent_id={PH} ORDER BY timestamp", (agent_id,))
    return [_row_to_trade(r) for r in rows]


def _row_to_trade(d: dict) -> Trade:
    d["verified"] = bool(d["verified"])
    return Trade(**d)


# ── Violations ────────────────────────────────────────────────────────────────

def insert_violation(violation: Violation) -> None:
    with get_conn() as conn:
        _exec(conn, f"""INSERT INTO violations (id,agent_id,type,severity,description,timestamp)
            VALUES ({PH},{PH},{PH},{PH},{PH},{PH})""",
            (violation.id, violation.agent_id, violation.type,
             violation.severity, violation.description, violation.timestamp))


def get_violations_for_agent(agent_id: str) -> list[Violation]:
    with get_conn() as conn:
        rows = _fetchall(conn,
            f"SELECT * FROM violations WHERE agent_id={PH} ORDER BY timestamp", (agent_id,))
    return [Violation(**r) for r in rows]


# ── Trust Scores ──────────────────────────────────────────────────────────────

def upsert_trust_score(ts: TrustScore) -> None:
    with get_conn() as conn:
        if USE_PG:
            _exec(conn, f"""
                INSERT INTO trust_scores
                    (agent_id,trust_score,stability_score,reliability_rating,
                     pnl_consistency,strategy_discipline,risk_management,
                     recovery_capability,updated_at)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})
                ON CONFLICT (agent_id) DO UPDATE SET
                    trust_score=EXCLUDED.trust_score,
                    stability_score=EXCLUDED.stability_score,
                    reliability_rating=EXCLUDED.reliability_rating,
                    pnl_consistency=EXCLUDED.pnl_consistency,
                    strategy_discipline=EXCLUDED.strategy_discipline,
                    risk_management=EXCLUDED.risk_management,
                    recovery_capability=EXCLUDED.recovery_capability,
                    updated_at=EXCLUDED.updated_at""",
                (ts.agent_id, ts.trust_score, ts.stability_score, ts.reliability_rating,
                 ts.pnl_consistency, ts.strategy_discipline, ts.risk_management,
                 ts.recovery_capability, ts.updated_at))
        else:
            _exec(conn, f"""INSERT OR REPLACE INTO trust_scores
                (agent_id,trust_score,stability_score,reliability_rating,
                 pnl_consistency,strategy_discipline,risk_management,
                 recovery_capability,updated_at)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})""",
                (ts.agent_id, ts.trust_score, ts.stability_score, ts.reliability_rating,
                 ts.pnl_consistency, ts.strategy_discipline, ts.risk_management,
                 ts.recovery_capability, ts.updated_at))


def get_trust_score(agent_id: str) -> Optional[TrustScore]:
    with get_conn() as conn:
        row = _fetchone(conn, f"SELECT * FROM trust_scores WHERE agent_id={PH}", (agent_id,))
    return TrustScore(**row) if row else None


def get_all_trust_scores() -> list[TrustScore]:
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT * FROM trust_scores ORDER BY trust_score DESC")
    return [TrustScore(**r) for r in rows]


# ── Trust Score History ───────────────────────────────────────────────────────

def append_trust_history(entry: TrustScoreHistory) -> None:
    with get_conn() as conn:
        _exec(conn, f"""INSERT INTO trust_score_history
            (agent_id,trust_score,reason,timestamp) VALUES ({PH},{PH},{PH},{PH})""",
            (entry.agent_id, entry.trust_score, entry.reason, entry.timestamp))


def get_trust_history(agent_id: str) -> list[TrustScoreHistory]:
    with get_conn() as conn:
        rows = _fetchall(conn, f"""SELECT agent_id,trust_score,reason,timestamp
            FROM trust_score_history WHERE agent_id={PH} ORDER BY timestamp""", (agent_id,))
    return [TrustScoreHistory(**r) for r in rows]


# ── Agent Activities ──────────────────────────────────────────────────────────

def insert_activity(activity: AgentActivity) -> AgentActivity:
    with get_conn() as conn:
        if USE_PG:
            cur = _exec(conn, f"""INSERT INTO agent_activities
                (agent_id,agent_name,trade_type,symbol,position_size,pnl,timestamp)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH}) RETURNING id""",
                (activity.agent_id, activity.agent_name, activity.trade_type,
                 activity.symbol, activity.position_size, activity.pnl, activity.timestamp))
            new_id = cur.fetchone()["id"]
        else:
            cur = _exec(conn, f"""INSERT INTO agent_activities
                (agent_id,agent_name,trade_type,symbol,position_size,pnl,timestamp)
                VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH})""",
                (activity.agent_id, activity.agent_name, activity.trade_type,
                 activity.symbol, activity.position_size, activity.pnl, activity.timestamp))
            new_id = cur.lastrowid
        row = _fetchone(conn, f"SELECT * FROM agent_activities WHERE id={PH}", (new_id,))
    return AgentActivity(**row)


def get_all_activities() -> list[AgentActivity]:
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT * FROM agent_activities ORDER BY id DESC")
    return [AgentActivity(**r) for r in rows]


def get_activities_for_agent(agent_id: str) -> list[AgentActivity]:
    with get_conn() as conn:
        rows = _fetchall(conn,
            f"SELECT * FROM agent_activities WHERE agent_id={PH} ORDER BY id DESC", (agent_id,))
    return [AgentActivity(**r) for r in rows]


# ── Subscriptions ─────────────────────────────────────────────────────────────

def subscribe(agent_id: str, agent_name: str, allocated_amount: float) -> Subscription:
    sub = Subscription(agent_id=agent_id, agent_name=agent_name,
                       allocated_amount=allocated_amount, subscribed_at=now_iso())
    with get_conn() as conn:
        if USE_PG:
            _exec(conn, f"""INSERT INTO subscriptions
                (agent_id,agent_name,allocated_amount,subscribed_at)
                VALUES ({PH},{PH},{PH},{PH})
                ON CONFLICT (agent_id) DO UPDATE SET
                    agent_name=EXCLUDED.agent_name,
                    allocated_amount=EXCLUDED.allocated_amount,
                    subscribed_at=EXCLUDED.subscribed_at""",
                (sub.agent_id, sub.agent_name, sub.allocated_amount, sub.subscribed_at))
        else:
            _exec(conn, f"""INSERT OR REPLACE INTO subscriptions
                (agent_id,agent_name,allocated_amount,subscribed_at)
                VALUES ({PH},{PH},{PH},{PH})""",
                (sub.agent_id, sub.agent_name, sub.allocated_amount, sub.subscribed_at))
    return sub


def unsubscribe(agent_id: str) -> bool:
    with get_conn() as conn:
        cur = _exec(conn, f"DELETE FROM subscriptions WHERE agent_id={PH}", (agent_id,))
    return cur.rowcount > 0


def get_subscriptions() -> list[Subscription]:
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT * FROM subscriptions ORDER BY subscribed_at DESC")
    return [Subscription(**r) for r in rows]


def is_subscribed(agent_id: str) -> bool:
    with get_conn() as conn:
        row = _fetchone(conn, f"SELECT 1 FROM subscriptions WHERE agent_id={PH}", (agent_id,))
    return row is not None


# ── Helpers ───────────────────────────────────────────────────────────────────

def new_id() -> str:
    return str(uuid.uuid4())

def now_iso() -> str:
    return datetime.utcnow().isoformat()


# --- Registry ---

@dataclass
class RegistryEntry:
    id:            str
    agent_id:      str
    agent_name:    str
    exchange:      str
    strategy_type: str
    description:   Optional[str]
    website:       Optional[str]
    twitter:       Optional[str]
    docs_url:      Optional[str]
    status:        str
    registered_at: str


def insert_registry(entry: RegistryEntry) -> None:
    with get_conn() as conn:
        _exec(conn, f"""INSERT OR REPLACE INTO registry
            (id,agent_id,agent_name,exchange,strategy_type,description,
             website,twitter,docs_url,status,registered_at)
            VALUES ({PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH},{PH})""",
            (entry.id, entry.agent_id, entry.agent_name, entry.exchange,
             entry.strategy_type, entry.description, entry.website,
             entry.twitter, entry.docs_url, entry.status, entry.registered_at))


def get_registry() -> list[RegistryEntry]:
    with get_conn() as conn:
        rows = _fetchall(conn, "SELECT * FROM registry ORDER BY registered_at DESC")
    return [RegistryEntry(**r) for r in rows]


def get_registry_entry(entry_id: str) -> Optional[RegistryEntry]:
    with get_conn() as conn:
        row = _fetchone(conn, f"SELECT * FROM registry WHERE id={PH}", (entry_id,))
    return RegistryEntry(**row) if row else None
