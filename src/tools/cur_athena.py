"""CUR + Amazon Athena tools for the cost optimization agent."""

import os
import time
import boto3
from strands import tool


CUR_DATABASE = os.environ.get("CUR_DATABASE", "cur_database")
CUR_TABLE = os.environ.get("CUR_TABLE", "cur_table")
ATHENA_OUTPUT = os.environ.get("ATHENA_OUTPUT", "s3://athena-results-bucket/cost-tracker/")


@tool
def query_cur_top_spenders(month: int, year: int, limit: int = 50) -> list[dict]:
    """Query CUR via Amazon Athena for top spending resources.

    Returns the highest-cost resources with usage metrics to identify
    zombie resources (high cost, low utilization).

    Args:
        month: Month number (1-12).
        year: Year (e.g., 2026).
        limit: Maximum number of resources to return.

    Returns:
        List of dictionaries with resource_id, service, monthly_cost, and usage.
    """
    athena = boto3.client("athena")

    query = f"""
        SELECT
            line_item_resource_id AS resource_id,
            product_service_name AS service,
            product_region AS region,
            SUM(line_item_unblended_cost) AS monthly_cost,
            SUM(line_item_usage_amount) AS total_usage,
            COUNT(DISTINCT line_item_usage_start_date) AS active_hours
        FROM {CUR_DATABASE}.{CUR_TABLE}
        WHERE month = '{month}'
          AND year = '{year}'
          AND line_item_resource_id != ''
          AND line_item_line_item_type = 'Usage'
        GROUP BY 1, 2, 3
        ORDER BY 4 DESC
        LIMIT {limit}
    """

    execution = athena.start_query_execution(
        QueryString=query,
        ResultConfiguration={"OutputLocation": ATHENA_OUTPUT},
    )

    execution_id = execution["QueryExecutionId"]
    results = _wait_for_query(athena, execution_id)
    return results


@tool
def query_cur_period_comparison(
    current_month: int,
    previous_month: int,
    year: int,
    resource_ids: list[str] = None,
) -> dict:
    """Compare resource costs between current and previous month.

    Used to validate that previous recommendations resulted in actual savings.

    Args:
        current_month: Current month number.
        previous_month: Previous month number.
        year: Year for both months.
        resource_ids: Optional list of specific resource IDs to compare.

    Returns:
        Dictionary with per-resource cost comparison and delta.
    """
    athena = boto3.client("athena")

    resource_filter = ""
    if resource_ids:
        ids_str = "', '".join(resource_ids[:20])  # Limit to 20 for query safety
        resource_filter = f"AND line_item_resource_id IN ('{ids_str}')"

    query = f"""
        WITH current_costs AS (
            SELECT line_item_resource_id AS resource_id,
                   SUM(line_item_unblended_cost) AS cost
            FROM {CUR_DATABASE}.{CUR_TABLE}
            WHERE month = '{current_month}' AND year = '{year}'
              {resource_filter}
            GROUP BY 1
        ),
        previous_costs AS (
            SELECT line_item_resource_id AS resource_id,
                   SUM(line_item_unblended_cost) AS cost
            FROM {CUR_DATABASE}.{CUR_TABLE}
            WHERE month = '{previous_month}' AND year = '{year}'
              {resource_filter}
            GROUP BY 1
        )
        SELECT
            COALESCE(c.resource_id, p.resource_id) AS resource_id,
            COALESCE(p.cost, 0) AS previous_cost,
            COALESCE(c.cost, 0) AS current_cost,
            COALESCE(c.cost, 0) - COALESCE(p.cost, 0) AS delta
        FROM current_costs c
        FULL OUTER JOIN previous_costs p ON c.resource_id = p.resource_id
        ORDER BY ABS(COALESCE(c.cost, 0) - COALESCE(p.cost, 0)) DESC
        LIMIT 50
    """

    execution = athena.start_query_execution(
        QueryString=query,
        ResultConfiguration={"OutputLocation": ATHENA_OUTPUT},
    )

    execution_id = execution["QueryExecutionId"]
    return _wait_for_query(athena, execution_id)


def _wait_for_query(athena_client, execution_id: str, timeout: int = 60) -> list[dict]:
    """Wait for Athena query to complete and return results."""
    start = time.time()
    while time.time() - start < timeout:
        response = athena_client.get_query_execution(QueryExecutionId=execution_id)
        state = response["QueryExecution"]["Status"]["State"]

        if state == "SUCCEEDED":
            results = athena_client.get_query_results(QueryExecutionId=execution_id)
            return _parse_athena_results(results)
        elif state in ("FAILED", "CANCELLED"):
            reason = response["QueryExecution"]["Status"].get("StateChangeReason", "Unknown")
            return [{"error": f"Query {state}: {reason}"}]

        time.sleep(2)

    return [{"error": "Query timed out"}]


def _parse_athena_results(response: dict) -> list[dict]:
    """Parse Athena query results into list of dictionaries."""
    rows = response.get("ResultSet", {}).get("Rows", [])
    if len(rows) < 2:
        return []

    headers = [col["VarCharValue"] for col in rows[0]["Data"]]
    results = []
    for row in rows[1:]:
        values = [col.get("VarCharValue", "") for col in row["Data"]]
        results.append(dict(zip(headers, values)))

    return results
