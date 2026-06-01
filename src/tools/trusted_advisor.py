"""AWS Trusted Advisor tools for the cost optimization agent."""

import boto3
from strands import tool
from src.utils.normalizer import normalize_trusted_advisor


@tool
def get_trusted_advisor_cost_findings() -> list[dict]:
    """Pull cost optimization findings from AWS Trusted Advisor.

    Queries all checks in the 'cost_optimizing' category and returns
    flagged resources. Requires Business or Enterprise Support plan.

    Returns:
        List of normalized recommendation dictionaries for idle/underutilized resources.
        Returns empty list with error message if insufficient permissions.
    """
    try:
        support = boto3.client("support", region_name="us-east-1")
        checks_response = support.describe_trusted_advisor_checks(language="en")
        cost_checks = [
            c for c in checks_response["checks"]
            if c["category"] == "cost_optimizing"
        ]

        all_recommendations = []
        for check in cost_checks:
            try:
                result = support.describe_trusted_advisor_check_result(
                    checkId=check["id"]
                )
                recs = normalize_trusted_advisor(result, check["name"])
                all_recommendations.extend(recs)
            except Exception as e:
                # Skip individual check failures
                continue

        return [r.model_dump() for r in all_recommendations]

    except support.exceptions.SubscriptionRequiredException:
        return [{
            "error": "Trusted Advisor requires Business or Enterprise Support plan.",
            "source_tool": "trusted_advisor",
            "recommendations": []
        }]
    except Exception as e:
        return [{
            "error": f"Trusted Advisor access failed: {str(e)}",
            "source_tool": "trusted_advisor",
            "recommendations": []
        }]
