"""Tests for the recommendation normalizer."""

from src.utils.normalizer import Recommendation, SourceTool, RiskLevel
from src.utils.scorer import assign_priority, prioritize_all, Priority


class TestScorer:
    """Test priority scoring logic."""

    def test_p0_high_savings_low_risk(self):
        rec = Recommendation(
            recommendation_id="test-1",
            source_tool=SourceTool.TRUSTED_ADVISOR,
            resource_id="eip-123",
            service="VPC",
            region="us-east-1",
            current_config="Allocated",
            recommended_config="Release",
            monthly_savings=150.0,
            confidence=0.9,
            risk_level=RiskLevel.LOW,
        )
        scored = assign_priority(rec)
        assert scored.priority == Priority.P0

    def test_p1_high_savings_medium_risk(self):
        rec = Recommendation(
            recommendation_id="test-2",
            source_tool=SourceTool.COST_EXPLORER,
            resource_id="i-0abc123",
            service="EC2",
            region="us-east-1",
            current_config="m5.2xlarge",
            recommended_config="m5.large",
            monthly_savings=285.0,
            confidence=0.9,
            risk_level=RiskLevel.MEDIUM,
        )
        scored = assign_priority(rec)
        assert scored.priority == Priority.P1

    def test_prioritize_all_sorts_correctly(self):
        recs = [
            Recommendation(
                recommendation_id="low", source_tool=SourceTool.CUR,
                resource_id="x", service="S3", region="us-east-1",
                current_config="a", recommended_config="b",
                monthly_savings=20.0, risk_level=RiskLevel.MEDIUM,
            ),
            Recommendation(
                recommendation_id="high", source_tool=SourceTool.TRUSTED_ADVISOR,
                resource_id="y", service="ELB", region="us-east-1",
                current_config="Active", recommended_config="Terminate",
                monthly_savings=500.0, risk_level=RiskLevel.LOW,
            ),
        ]
        sorted_recs = prioritize_all(recs)
        assert sorted_recs[0].recommendation_id == "high"
        assert sorted_recs[0].priority == Priority.P0
