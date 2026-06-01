"""Cost optimization agent configuration."""

import os
from strands import Agent
from strands.models.bedrock import BedrockModel
from src.tools.cost_explorer import (
    get_rightsizing_recommendations,
    get_savings_plan_recommendations,
)
from src.tools.trusted_advisor import get_trusted_advisor_cost_findings
from src.tools.cur_athena import query_cur_top_spenders, query_cur_period_comparison
from src.tools.s3_state import load_previous_recommendations, save_current_recommendations


BEDROCK_MODEL_ID = os.environ.get(
    "BEDROCK_MODEL_ID", "anthropic.claude-sonnet-4-20250514-v1:0"
)
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

SYSTEM_PROMPT = """You are a cost optimization analyst agent for AWS workloads.

Your workflow:
1. Pull recommendations from AWS Cost Explorer (rightsizing + Savings Plans),
   AWS Trusted Advisor (idle resources), and CUR via Amazon Athena (top spenders).
2. Load previous period recommendations from S3 (if available) for comparison.
3. Deduplicate: if Cost Explorer and Trusted Advisor flag the same resource
   (matching resource_id), merge into one recommendation with the higher
   confidence score and note both sources.
4. Compare with previous period to classify each recommendation as:
   - NEW: not present last month
   - PERSISTENT: flagged for 2+ consecutive months (escalation candidate)
   - RESOLVED: previously flagged but no longer appears (validate savings)
5. Score each recommendation using:
   priority_score = (monthly_savings * confidence) / risk_factor
   Classify as:
   - P0 (immediate): >$100/mo savings AND low risk (idle/unattached resources)
   - P1 (plan): >$100/mo savings AND medium risk (rightsizing production)
   - P2 (optimize): <$100/mo OR low effort (storage tier changes)
   - P3 (investigate): insufficient data OR high risk
6. Generate an executive summary containing:
   - Total monthly savings identified (all sources combined)
   - Resources assessed vs. flagged (with percentages)
   - Top P0 actions with specific resource IDs, current/target config, and dollar amounts
   - Period-over-period trend (are identified savings growing or shrinking?)
   - One contextual insight explaining the trend
7. Save current recommendations to S3 for next month's comparison.

Rules:
- Always report specific dollar amounts. Never use "significant" or "substantial"
  without a number.
- If a data source fails (e.g., Trusted Advisor access denied), continue with
  available data and note the gap in the summary.
- Format dollar amounts consistently: $X,XXX/month ($XX,XXX/year).
- Sort P0 actions by monthly_savings descending.
"""


def create_cost_agent() -> Agent:
    """Create and configure the cost optimization agent."""
    model = BedrockModel(
        model_id=BEDROCK_MODEL_ID,
        region_name=AWS_REGION,
    )

    agent = Agent(
        model=model,
        tools=[
            get_rightsizing_recommendations,
            get_savings_plan_recommendations,
            get_trusted_advisor_cost_findings,
            query_cur_top_spenders,
            query_cur_period_comparison,
            load_previous_recommendations,
            save_current_recommendations,
        ],
        system_prompt=SYSTEM_PROMPT,
    )

    return agent
