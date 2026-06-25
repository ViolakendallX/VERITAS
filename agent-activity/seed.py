"""
Run this file ONCE to add sample data to your database.
Command: python seed.py
"""
import urllib.request
import json

# The URL of our running API server
BASE_URL = "http://localhost:8001"

# Sample trade activities from 3 fake agents
SAMPLE_ACTIVITIES = [
    {
        "agent_id":      "alpha-001",
        "agent_name":    "Agent Alpha",
        "trade_type":    "BUY",
        "symbol":        "BTCUSDT",
        "position_size": 1000.0,
        "pnl":           85.50,
        "timestamp":     "2026-06-20T10:00:00Z",
    },
    {
        "agent_id":      "alpha-001",
        "agent_name":    "Agent Alpha",
        "trade_type":    "SELL",
        "symbol":        "BTCUSDT",
        "position_size": 1000.0,
        "pnl":           -32.10,
        "timestamp":     "2026-06-21T14:30:00Z",
    },
    {
        "agent_id":      "beta-002",
        "agent_name":    "Agent Beta",
        "trade_type":    "LONG",
        "symbol":        "ETHUSDT",
        "position_size": 500.0,
        "pnl":           41.20,
        "timestamp":     "2026-06-22T09:15:00Z",
    },
    {
        "agent_id":      "beta-002",
        "agent_name":    "Agent Beta",
        "trade_type":    "CLOSE",
        "symbol":        "ETHUSDT",
        "position_size": 500.0,
        "pnl":           -18.75,
        "timestamp":     "2026-06-23T11:00:00Z",
    },
    {
        "agent_id":      "gamma-003",
        "agent_name":    "Agent Gamma",
        "trade_type":    "SHORT",
        "symbol":        "SOLUSDT",
        "position_size": 250.0,
        "pnl":           None,
        "timestamp":     "2026-06-24T16:45:00Z",
    },
]


def post(data: dict) -> dict:
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/activities",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


if __name__ == "__main__":
    print("Seeding sample activities...\n")
    for activity in SAMPLE_ACTIVITIES:
        result = post(activity)
        print(f"  Saved: [{result['id']}] {result['agent_name']} — {result['trade_type']} {result['symbol']} | PnL: {result['pnl']}")
    print(f"\nDone! {len(SAMPLE_ACTIVITIES)} activities added.")
    print(f"View all at: {BASE_URL}/activities")
