"""Entry point for the Agentic Cost Optimization Tracker."""

import argparse
import os
from datetime import datetime

from src.agents.cost_agent import create_cost_agent


def main():
    parser = argparse.ArgumentParser(
        description="Automate cost optimization tracking using AI agents on AWS."
    )
    parser.add_argument(
        "--account-id",
        required=True,
        help="AWS Account ID to analyze.",
    )
    parser.add_argument(
        "--previous-state",
        default="",
        help="S3 path to previous period recommendations (s3://bucket/key).",
    )
    parser.add_argument(
        "--skip-trusted-advisor",
        action="store_true",
        help="Skip Trusted Advisor (for Developer/Basic Support plans).",
    )
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "us-east-1"),
        help="AWS Region for API calls.",
    )
    args = parser.parse_args()

    # Set environment
    os.environ["AWS_REGION"] = args.region

    # Create agent
    agent = create_cost_agent()

    # Build prompt
    now = datetime.now()
    skip_ta = " Skip Trusted Advisor." if args.skip_trusted_advisor else ""
    previous_state = (
        f" Compare with previous period at {args.previous_state}."
        if args.previous_state
        else " No previous period data available; report current state only."
    )

    prompt = (
        f"Analyze cost optimization opportunities for AWS account {args.account_id}. "
        f"Current date: {now.strftime('%Y-%m-%d')}. "
        f"Pull recommendations from Cost Explorer and CUR for month {now.month}, year {now.year}."
        f"{'' if args.skip_trusted_advisor else ' Also pull Trusted Advisor findings.'}"
        f"{previous_state}"
        f" Generate a prioritized executive summary."
    )

    print(f"\n{'='*60}")
    print(f"Cost Optimization Tracker")
    print(f"Account: {args.account_id}")
    print(f"Date: {now.strftime('%Y-%m-%d')}")
    print(f"Region: {args.region}")
    print(f"{'='*60}\n")

    # Run agent
    result = agent(prompt)

    print(f"\n{'='*60}")
    print("EXECUTIVE SUMMARY")
    print(f"{'='*60}\n")
    print(result)


if __name__ == "__main__":
    main()
