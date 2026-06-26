"""
V2 Trust Scoring Engine.
Weights (spec):
  Consistency   30  — win rate
  Risk          25  — risk level
  Drawdown      20  — max drawdown
  Longevity     15  — total trades
  Transparency  10  — fixed (agent is visible and trackable)
"""
from core.adapters.agent_source import AgentSnapshot


def calculate_trust_score(a: AgentSnapshot) -> int:
    consistency  = a.win_rate * 0.30
    risk         = (100 - a.risk_level * 10) * 0.25
    drawdown     = (100 - a.max_drawdown) * 0.20
    longevity    = min(a.total_trades / 10, 100) * 0.15
    transparency = 10.0

    score = consistency + risk + drawdown + longevity + transparency
    return max(0, min(100, round(score)))


def reliability_rating(score: int) -> str:
    if score >= 90: return "Elite"
    if score >= 75: return "Trusted"
    if score >= 60: return "Developing"
    if score >= 40: return "Cautious"
    return "Flagged"


def allocate_capital(score: int) -> str:
    if score > 90: return "30%"
    if score > 75: return "15%"
    if score > 60: return "5%"
    return "0%"
