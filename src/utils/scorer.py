"""Priority scoring logic for cost optimization recommendations."""

from src.utils.normalizer import Recommendation, Priority, RiskLevel


# Risk multipliers (lower = riskier = lower priority score)
RISK_MULTIPLIERS = {
    RiskLevel.LOW: 1.0,
    RiskLevel.MEDIUM: 0.6,
    RiskLevel.HIGH: 0.3,
}

# Monthly savings thresholds (adjustable per environment)
P0_THRESHOLD = 100.0   # Immediate action
P1_THRESHOLD = 50.0    # Plan for sprint


def score_recommendation(rec: Recommendation) -> float:
    """Calculate priority score: higher = more impactful and safer."""
    risk_mult = RISK_MULTIPLIERS.get(rec.risk_level, 0.5)
    return rec.monthly_savings * rec.confidence * risk_mult


def assign_priority(rec: Recommendation) -> Recommendation:
    """Assign P0-P3 priority based on score and risk."""
    score = score_recommendation(rec)

    if rec.risk_level == RiskLevel.LOW and rec.monthly_savings >= P0_THRESHOLD:
        rec.priority = Priority.P0
    elif rec.monthly_savings >= P1_THRESHOLD:
        rec.priority = Priority.P1
    elif rec.monthly_savings > 0 and rec.confidence >= 0.7:
        rec.priority = Priority.P2
    else:
        rec.priority = Priority.P3

    return rec


def prioritize_all(recommendations: list[Recommendation]) -> list[Recommendation]:
    """Score and sort all recommendations by priority."""
    scored = [assign_priority(r) for r in recommendations]
    # Sort: P0 first, then by monthly_savings descending
    priority_order = {Priority.P0: 0, Priority.P1: 1, Priority.P2: 2, Priority.P3: 3}
    scored.sort(key=lambda r: (priority_order.get(r.priority, 4), -r.monthly_savings))
    return scored
