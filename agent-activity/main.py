from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from datetime import datetime, timezone
from database import get_connection, create_table
from models import ActivityIn, ActivityOut

# Create the FastAPI app
app = FastAPI(title="VERITAS — Agent Activity Storage")

# When the server starts, make sure the database table exists
@app.on_event("startup")
def startup():
    create_table()
    print("Database ready.")


# ─────────────────────────────────────────────
# SERVE THE WEB PAGE
# URL: /
# ─────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def home():
    return FileResponse("index.html")


# ─────────────────────────────────────────────
# ENDPOINT 1: Store a new activity
# Method: POST
# URL:    /activities
# ─────────────────────────────────────────────
@app.post("/activities", response_model=ActivityOut)
def store_activity(activity: ActivityIn):
    """
    Receives one trade event from a Bitget agent and saves it to the database.

    Example body:
    {
        "agent_id": "alpha-001",
        "agent_name": "Agent Alpha",
        "trade_type": "BUY",
        "symbol": "BTCUSDT",
        "position_size": 500.0,
        "pnl": 42.5
    }
    """
    # Auto-fill the timestamp if the agent didn't send one
    timestamp = activity.timestamp or datetime.now(timezone.utc).isoformat()

    conn = get_connection()
    cursor = conn.execute(
        """
        INSERT INTO agent_activities
            (agent_id, agent_name, trade_type, symbol, position_size, pnl, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            activity.agent_id,
            activity.agent_name,
            activity.trade_type,
            activity.symbol,
            activity.position_size,
            activity.pnl,
            timestamp,
        ),
    )
    conn.commit()

    # Read back the row we just saved (so we can return it with its new id)
    row = conn.execute(
        "SELECT * FROM agent_activities WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    conn.close()

    return dict(row)


# ─────────────────────────────────────────────
# ENDPOINT 2: Get ALL activities
# Method: GET
# URL:    /activities
# ─────────────────────────────────────────────
@app.get("/activities", response_model=list[ActivityOut])
def get_all_activities():
    """
    Returns every activity stored in the database, newest first.
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM agent_activities ORDER BY id DESC"
    ).fetchall()
    conn.close()

    return [dict(r) for r in rows]


# ─────────────────────────────────────────────
# ENDPOINT 3: Get activities for ONE agent
# Method: GET
# URL:    /activities/{agent_id}
# Example: /activities/alpha-001
# ─────────────────────────────────────────────
@app.get("/activities/{agent_id}", response_model=list[ActivityOut])
def get_agent_activities(agent_id: str):
    """
    Returns all activities for a specific agent, newest first.
    Useful for showing one agent's full trade history.
    """
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM agent_activities WHERE agent_id = ? ORDER BY id DESC",
        (agent_id,),
    ).fetchall()
    conn.close()

    if not rows:
        raise HTTPException(status_code=404, detail=f"No activities found for agent: {agent_id}")

    return [dict(r) for r in rows]


# ─────────────────────────────────────────────
# HEALTH CHECK
# Method: GET
# URL:    /health
# ─────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "VERITAS Agent Activity Storage"}


# Run the server when you execute this file directly
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
