"""
Allocation Engine.

Converts trust scores into recommended capital-allocation percentages.
Logic is deterministic and constraint-free — no DB calls.

Rules:
  - Only agents rated Developing (≥60) or above receive allocations.
  - Allocation weight ∝ trust_score² (quadratic bias toward top performers).
  - No single agent may receive more than MAX_SINGLE_ALLOCATION of portfolio.
  - Flagged / Cautious agents receive 0% and a hard warning.
"""
from dataclasses import dataclass
from typing import Optional

from core.database.models import TrustScore

MAX_SINGLE_ALLOCATION = 0.40   # 40% cap per agent
MIN_SCORE_FOR_ALLOCATION = 60.0


@dataclass
class AllocationRecommendation:
    agent_id: str
    agent_name: str
    trust_score: float
    reliability_rating: str
    recommended_pct: float      # 0.0–100.0
    rationale: str


def recommend(
    trust_scores: list[TrustScore],
    agent_names: dict[str, str],
) -> list[AllocationRecommendation]:
    """
    Given a list of TrustScore records and a name lookup dict,
    return allocation recommendations sorted by recommended_pct descending.
    """
    eligible = [ts for ts in trust_scores if ts.trust_score >= MIN_SCORE_FOR_ALLOCATION]
    ineligible = [ts for ts in trust_scores if ts.trust_score < MIN_SCORE_FOR_ALLOCATION]

    # Quadratic weighting on eligible agents
    weights = {ts.agent_id: ts.trust_score ** 2 for ts in eligible}
    total_weight = sum(weights.values()) or 1.0

    raw_alloc = {aid: w / total_weight for aid, w in weights.items()}

    # Apply per-agent cap and renormalise once
    capped = {aid: min(pct, MAX_SINGLE_ALLOCATION) for aid, pct in raw_alloc.items()}
    cap_total = sum(capped.values()) or 1.0
    final_alloc = {aid: round((v / cap_total) * 100, 1) for aid, v in capped.items()}

    results: list[AllocationRecommendation] = []

    for ts in eligible:
        pct = final_alloc.get(ts.agent_id, 0.0)
        results.append(AllocationRecommendation(
            agent_id=ts.agent_id,
            agent_name=agent_names.get(ts.agent_id, ts.agent_id),
            trust_score=ts.trust_score,
            reliability_rating=ts.reliability_rating,
            recommended_pct=pct,
            rationale=_rationale(ts, pct),
        ))

    for ts in ineligible:
        results.append(AllocationRecommendation(
            agent_id=ts.agent_id,
            agent_name=agent_names.get(ts.agent_id, ts.agent_id),
            trust_score=ts.trust_score,
            reliability_rating=ts.reliability_rating,
            recommended_pct=0.0,
            rationale=_ineligible_rationale(ts),
        ))

    return sorted(results, key=lambda r: r.recommended_pct, reverse=True)


def _rationale(ts: TrustScore, pct: float) -> str:
    if ts.trust_score >= 90:
        return f"Elite performer — high conviction allocation of {pct:.1f}%"
    if ts.trust_score >= 75:
        return f"Trusted agent — moderate allocation of {pct:.1f}%"
    return f"Developing track record — conservative allocation of {pct:.1f}%"


def _ineligible_rationale(ts: TrustScore) -> str:
    if ts.trust_score < 40:
        return f"Trust score {ts.trust_score:.1f} — Flagged; capital withheld pending review"
    return f"Trust score {ts.trust_score:.1f} — Cautious; not yet eligible for allocation"
