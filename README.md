# Agentic Cost Optimization Tracker

Automate cost optimization tracking for startup workloads using AI agents on AWS.

This project builds an AI agent using the [Strands Agents SDK](https://github.com/strands-agents/strands-agents-python) and [Amazon Bedrock](https://aws.amazon.com/bedrock/) that automatically pulls recommendations from AWS Cost Explorer, AWS Trusted Advisor, and AWS Cost and Usage Reports (CUR), deduplicates and prioritizes them, and generates an executive-ready savings report.

## Architecture

![Architecture Diagram](docs/images/architecture.svg)

The system uses a multi-agent architecture:

1. **Data Collector Agent** — Pulls latest recommendations from Cost Explorer, Trusted Advisor, and CUR via AWS SDK calls
2. **Analyzer Agent** — Deduplicates, compares with previous period, and scores by savings potential
3. **Reporter Agent** — Generates a prioritized executive summary with specific dollar amounts

## Features

- Pulls rightsizing and Savings Plans recommendations from AWS Cost Explorer
- Detects idle resources via AWS Trusted Advisor (ELB, EIP, RDS, EBS)
- Queries CUR via Amazon Athena for resource-level spend analysis
- Deduplicates recommendations across tools by resource ID
- Compares current vs. previous month (period-over-period tracking)
- Scores and prioritizes: P0 (immediate) through P3 (investigate)
- Generates natural language executive summary with dollar amounts
- Gracefully degrades when data sources are unavailable

## Prerequisites

- Python 3.11+
- AWS account with the following configured:
  - AWS Cost Explorer enabled
  - AWS Trusted Advisor (Business or Enterprise Support for full access)
  - CUR configured with Athena integration ([setup guide](https://docs.aws.amazon.com/cur/latest/userguide/cur-query-athena.html))
  - Amazon Bedrock model access for Claude Sonnet
- IAM role/user with required permissions (see [`iam/policy.json`](iam/policy.json))

## Quick Start

```bash
# Clone the repository
git clone https://github.com/nagaaish-dms/agentic-co-tracker.git
cd agentic-cost-optimization-tracker

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure AWS credentials
export AWS_REGION=us-east-1
# Ensure your credentials have the permissions in iam/policy.json

# Run the agent interactively
python src/main.py --account-id 123456789012
```

## Project Structure

```
agentic-cost-optimization-tracker/
├── src/
│   ├── main.py                    # Entry point and orchestrator
│   ├── agents/
│   │   ├── __init__.py
│   │   └── cost_agent.py          # Agent configuration and system prompt
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── cost_explorer.py       # Cost Explorer API tools
│   │   ├── trusted_advisor.py     # Trusted Advisor API tools
│   │   ├── cur_athena.py          # CUR + Athena query tools
│   │   └── s3_state.py            # S3 state management (previous period)
│   └── utils/
│       ├── __init__.py
│       ├── normalizer.py          # Recommendation schema normalization
│       └── scorer.py              # Priority scoring logic
├── tests/
│   ├── test_tools.py
│   ├── test_normalizer.py
│   └── fixtures/                  # Sample API responses for testing
│       ├── ce_rightsizing.json
│       ├── ta_cost_checks.json
│       └── cur_top_spenders.json
├── templates/
│   └── eventbridge_rule.json      # EventBridge schedule template
├── iam/
│   └── policy.json                # IAM policy with required permissions
├── docs/
│   └── images/
│       └── architecture.svg       # Architecture diagram
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

## Usage

### Interactive Mode

```bash
# Analyze a specific account
python src/main.py --account-id 123456789012

# Compare with previous period
python src/main.py --account-id 123456789012 \
  --previous-state s3://my-bucket/2026-05/recommendations.json

# Skip Trusted Advisor (Developer Support plan)
python src/main.py --account-id 123456789012 --skip-trusted-advisor
```

### Scheduled Mode (EventBridge + Lambda)

See [`templates/eventbridge_rule.json`](templates/eventbridge_rule.json) for the CloudFormation template that creates:
- A Lambda function running the agent
- An EventBridge rule triggering monthly on the 1st at 9:00 AM UTC
- An SNS topic for report delivery

## Configuration

Environment variables:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AWS_REGION` | Yes | us-east-1 | AWS Region for API calls |
| `BEDROCK_MODEL_ID` | No | anthropic.claude-sonnet-4-20250514-v1:0 | Bedrock model ID |
| `STATE_BUCKET` | No | None | S3 bucket for period-over-period state |
| `CUR_DATABASE` | No | cur_database | Athena database name for CUR |
| `CUR_TABLE` | No | cur_table | Athena table name for CUR |
| `ATHENA_OUTPUT` | No | None | S3 path for Athena query results |

## Cost

- **Amazon Bedrock**: ~$0.01–$0.05 per agent run (Claude Sonnet inference)
- **Cost Explorer API**: Free
- **Trusted Advisor API**: Included in Business/Enterprise Support
- **Athena**: $5 per TB scanned (typical CUR query: <$0.01)
- **S3 (state storage)**: Negligible

Total estimated cost: **<$0.10 per monthly run**.

## Security

- The agent has **read-only access** to cost data. It cannot modify, terminate, or resize any resources.
- All IAM permissions are scoped to cost and billing APIs only.
- Recommendations require human review before implementation.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

This project is licensed under the MIT-0 License. See [LICENSE](LICENSE).
