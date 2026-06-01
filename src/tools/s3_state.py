"""S3 state management for period-over-period comparison."""

import os
import json
from datetime import datetime
import boto3
from strands import tool


STATE_BUCKET = os.environ.get("STATE_BUCKET", "")


@tool
def load_previous_recommendations(s3_path: str = "") -> list[dict]:
    """Load previous period recommendations from S3.

    Args:
        s3_path: Full S3 path (s3://bucket/key). If empty, auto-derives
                 from STATE_BUCKET and previous month.

    Returns:
        List of previous recommendation dictionaries, or empty list if none found.
    """
    if not s3_path and not STATE_BUCKET:
        return []

    try:
        s3 = boto3.client("s3")

        if s3_path:
            # Parse s3://bucket/key format
            parts = s3_path.replace("s3://", "").split("/", 1)
            bucket = parts[0]
            key = parts[1] if len(parts) > 1 else ""
        else:
            bucket = STATE_BUCKET
            # Auto-derive previous month key
            now = datetime.now()
            if now.month == 1:
                prev_month, prev_year = 12, now.year - 1
            else:
                prev_month, prev_year = now.month - 1, now.year
            key = f"{prev_year}-{prev_month:02d}/recommendations.json"

        response = s3.get_object(Bucket=bucket, Key=key)
        data = json.loads(response["Body"].read().decode("utf-8"))
        return data

    except s3.exceptions.NoSuchKey:
        return []
    except Exception as e:
        return [{"error": f"Failed to load previous state: {str(e)}"}]


@tool
def save_current_recommendations(recommendations: list[dict]) -> str:
    """Save current recommendations to S3 for next month comparison.

    Args:
        recommendations: List of recommendation dictionaries to persist.

    Returns:
        S3 path where recommendations were saved, or error message.
    """
    if not STATE_BUCKET:
        return "STATE_BUCKET not configured. Skipping state save."

    try:
        s3 = boto3.client("s3")
        now = datetime.now()
        key = f"{now.year}-{now.month:02d}/recommendations.json"

        s3.put_object(
            Bucket=STATE_BUCKET,
            Key=key,
            Body=json.dumps(recommendations, indent=2, default=str),
            ContentType="application/json",
        )

        return f"s3://{STATE_BUCKET}/{key}"

    except Exception as e:
        return f"Failed to save state: {str(e)}"
