"""Normalize recommendations from different AWS tools into a common schema."""

from pydantic import BaseModel
from typing import Optional
from enum import Enum


class SourceTool(str, Enum):
    COST_EXPLORER = "cost_explorer"
    TRUSTED_ADVISOR = "trusted_advisor"
    CUR = "cur"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Priority(str, Enum):
    P0 = "P0"  # Immediate: high savings, low risk
    P1 = "P1"  # Plan: high savings, needs validation
    P2 = "P2"  # Optimize: medium savings, low effort
    P3 = "P3"  # Investigate: insufficient data or high risk


class Recommendation(BaseModel):
    """Normalized recommendation schema used across all tools."""

    recommendation_id: str
    source_tool: SourceTool
    resource_id: str
    resource_name: Optional[str] = None
    service: str
    region: str
    current_config: str
    recommended_config: str
    monthly_savings: float
    confidence: float = 0.8
    risk_level: RiskLevel = RiskLevel.MEDIUM
    priority: Optional[Priority] = None
    check_name: Optional[str] = None  # Trusted Advisor check name


def normalize_rightsizing(response: dict) -> list[Recommendation]:
    """Normalize Cost Explorer rightsizing recommendations."""
    recommendations = []
    for rec in response.get("RightsizingRecommendations", []):
        if rec["RightsizingType"] == "MODIFY":
            target = rec["ModifyRecommendationDetail"]["TargetInstances"][0]
            current = rec["CurrentInstance"]
            savings = float(
                target["EstimatedMonthlySavings"]["Value"]
            )
            recommendations.append(Recommendation(
                recommendation_id=f"CE-RS-{current['ResourceId']}",
                source_tool=SourceTool.COST_EXPLORER,
                resource_id=current["ResourceId"],
                resource_name=current.get("InstanceName", ""),
                service="EC2",
                region=current.get("Region", "unknown"),
                current_config=current["ResourceDetails"]["EC2ResourceDetails"]["InstanceType"],
                recommended_config=target["ResourceDetails"]["EC2ResourceDetails"]["InstanceType"],
                monthly_savings=savings,
                confidence=0.9,
                risk_level=RiskLevel.MEDIUM,
            ))
        elif rec["RightsizingType"] == "TERMINATE":
            current = rec["CurrentInstance"]
            cost = float(current.get("MonthlyCost", "0"))
            recommendations.append(Recommendation(
                recommendation_id=f"CE-TERM-{current['ResourceId']}",
                source_tool=SourceTool.COST_EXPLORER,
                resource_id=current["ResourceId"],
                resource_name=current.get("InstanceName", ""),
                service="EC2",
                region=current.get("Region", "unknown"),
                current_config=current["ResourceDetails"]["EC2ResourceDetails"]["InstanceType"],
                recommended_config="Terminate",
                monthly_savings=cost,
                confidence=0.85,
                risk_level=RiskLevel.LOW,
            ))
    return recommendations


def normalize_trusted_advisor(result: dict, check_name: str) -> list[Recommendation]:
    """Normalize Trusted Advisor check results."""
    recommendations = []
    for item in result.get("result", {}).get("flaggedResources", []):
        metadata = item.get("metadata", [])
        if len(metadata) < 3:
            continue

        # TA metadata varies by check; extract what's available
        resource_id = metadata[1] if len(metadata) > 1 else "unknown"
        region = metadata[0] if len(metadata) > 0 else "unknown"
        estimated_savings = 0.0

        # Try to extract savings from metadata (varies by check)
        for m in metadata:
            try:
                val = float(m.replace("$", "").replace(",", ""))
                if val > 0:
                    estimated_savings = val
                    break
            except (ValueError, AttributeError):
                continue

        recommendations.append(Recommendation(
            recommendation_id=f"TA-{check_name[:10]}-{resource_id[:20]}",
            source_tool=SourceTool.TRUSTED_ADVISOR,
            resource_id=resource_id,
            service=_infer_service(check_name),
            region=region,
            current_config="Active",
            recommended_config=_infer_action(check_name),
            monthly_savings=estimated_savings,
            confidence=0.8,
            risk_level=RiskLevel.LOW,
            check_name=check_name,
        ))
    return recommendations


def _infer_service(check_name: str) -> str:
    """Infer AWS service from Trusted Advisor check name."""
    name_lower = check_name.lower()
    if "ec2" in name_lower or "instance" in name_lower:
        return "EC2"
    elif "rds" in name_lower:
        return "RDS"
    elif "ebs" in name_lower:
        return "EBS"
    elif "elb" in name_lower or "load balancer" in name_lower:
        return "ELB"
    elif "elastic ip" in name_lower or "eip" in name_lower:
        return "VPC"
    return "Other"


def _infer_action(check_name: str) -> str:
    """Infer recommended action from check name."""
    name_lower = check_name.lower()
    if "idle" in name_lower or "low" in name_lower:
        return "Terminate or downsize"
    elif "unassociated" in name_lower:
        return "Release"
    return "Review and optimize"
