"""AWS Cost Explorer tools for the cost optimization agent."""

import boto3
from strands import tool
from src.utils.normalizer import normalize_rightsizing, Recommendation


@tool
def get_rightsizing_recommendations(region: str = "us-east-1") -> list[dict]:
    """Pull EC2 rightsizing recommendations from AWS Cost Explorer.

    Analyzes EC2 utilization over a 14-day lookback period and identifies
    instances where CPU and memory are below threshold. Returns normalized
    recommendations with current type, target type, and estimated savings.

    Args:
        region: AWS region for the Cost Explorer client.

    Returns:
        List of normalized recommendation dictionaries.
    """
    ce = boto3.client("ce", region_name=region)
    response = ce.get_rightsizing_recommendation(
        Service="AmazonEC2",
        Configuration={
            "RecommendationTarget": "SAME_INSTANCE_FAMILY",
            "BenefitsConsidered": True,
        },
    )
    recommendations = normalize_rightsizing(response)
    return [r.model_dump() for r in recommendations]


@tool
def get_savings_plan_recommendations(
    term: str = "ONE_YEAR",
    payment_option: str = "NO_UPFRONT",
    lookback_days: str = "SIXTY_DAYS",
    region: str = "us-east-1",
) -> dict:
    """Pull Savings Plans purchase recommendations from AWS Cost Explorer.

    Analyzes on-demand usage patterns and recommends Compute Savings Plans
    commitments with projected monthly savings.

    Args:
        term: Commitment term (ONE_YEAR or THREE_YEARS).
        payment_option: Payment option (NO_UPFRONT, PARTIAL_UPFRONT, ALL_UPFRONT).
        lookback_days: Analysis period (SEVEN_DAYS, THIRTY_DAYS, SIXTY_DAYS).
        region: AWS region for the Cost Explorer client.

    Returns:
        Dictionary with recommended commitment and estimated savings.
    """
    ce = boto3.client("ce", region_name=region)
    response = ce.get_savings_plans_purchase_recommendation(
        SavingsPlansType="COMPUTE_SP",
        TermInYears=term,
        PaymentOption=payment_option,
        LookbackPeriodInDays=lookback_days,
    )

    meta = response.get("SavingsPlansPurchaseRecommendation", {})
    details = meta.get("SavingsPlansPurchaseRecommendationDetails", [])

    summary = {
        "type": "Compute Savings Plan",
        "term": term,
        "payment_option": payment_option,
        "estimated_monthly_savings": 0.0,
        "hourly_commitment": 0.0,
        "coverage_percentage": 0.0,
        "details": [],
    }

    for detail in details:
        savings = float(detail.get("EstimatedMonthlySavingsAmount", "0"))
        commitment = float(detail.get("HourlyCommitmentToPurchase", "0"))
        coverage = float(detail.get("EstimatedSavingsPercentage", "0"))
        summary["estimated_monthly_savings"] += savings
        summary["hourly_commitment"] += commitment
        summary["coverage_percentage"] = max(summary["coverage_percentage"], coverage)
        summary["details"].append({
            "account_id": detail.get("AccountId", ""),
            "savings": savings,
            "commitment": commitment,
        })

    return summary
