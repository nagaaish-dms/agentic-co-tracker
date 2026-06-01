"""Tests for cost optimization tools."""

import json
import pytest
from unittest.mock import patch, MagicMock
from src.utils.normalizer import normalize_rightsizing, normalize_trusted_advisor, Recommendation


class TestNormalizeRightsizing:
    """Test Cost Explorer rightsizing normalization."""

    def test_modify_recommendation(self):
        response = {
            "RightsizingRecommendations": [{
                "RightsizingType": "MODIFY",
                "CurrentInstance": {
                    "ResourceId": "i-0abc123def456",
                    "InstanceName": "prod-api-server",
                    "Region": "us-east-1",
                    "MonthlyCost": "500.00",
                    "ResourceDetails": {
                        "EC2ResourceDetails": {
                            "InstanceType": "m5.2xlarge"
                        }
                    }
                },
                "ModifyRecommendationDetail": {
                    "TargetInstances": [{
                        "ResourceDetails": {
                            "EC2ResourceDetails": {
                                "InstanceType": "m5.large"
                            }
                        },
                        "EstimatedMonthlySavings": {
                            "Value": "285.00",
                            "Currency": "USD"
                        }
                    }]
                }
            }]
        }

        results = normalize_rightsizing(response)
        assert len(results) == 1
        rec = results[0]
        assert rec.resource_id == "i-0abc123def456"
        assert rec.current_config == "m5.2xlarge"
        assert rec.recommended_config == "m5.large"
        assert rec.monthly_savings == 285.0
        assert rec.service == "EC2"

    def test_terminate_recommendation(self):
        response = {
            "RightsizingRecommendations": [{
                "RightsizingType": "TERMINATE",
                "CurrentInstance": {
                    "ResourceId": "i-0idle999",
                    "InstanceName": "dev-unused",
                    "Region": "us-west-2",
                    "MonthlyCost": "120.00",
                    "ResourceDetails": {
                        "EC2ResourceDetails": {
                            "InstanceType": "t3.medium"
                        }
                    }
                }
            }]
        }

        results = normalize_rightsizing(response)
        assert len(results) == 1
        assert results[0].recommended_config == "Terminate"
        assert results[0].monthly_savings == 120.0

    def test_empty_response(self):
        results = normalize_rightsizing({"RightsizingRecommendations": []})
        assert results == []


class TestNormalizeTrustedAdvisor:
    """Test Trusted Advisor normalization."""

    def test_flagged_resource(self):
        result = {
            "result": {
                "flaggedResources": [{
                    "metadata": ["us-east-1", "i-0abc123", "$50.00", "Low"]
                }]
            }
        }

        recs = normalize_trusted_advisor(result, "Low Utilization Amazon EC2 Instances")
        assert len(recs) == 1
        assert recs[0].source_tool.value == "trusted_advisor"
        assert recs[0].service == "EC2"

    def test_empty_results(self):
        result = {"result": {"flaggedResources": []}}
        recs = normalize_trusted_advisor(result, "Some Check")
        assert recs == []
