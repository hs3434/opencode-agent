from datetime import datetime, timezone
from uuid import uuid4

from src.db.models import (
    CustomerModel,
    RecommendationModel,
    CreateRecommendationRequest,
)


class TestCustomerModel:
    def test_create_customer_model(self):
        customer = CustomerModel(
            id=str(uuid4()),
            external_id="ext-123",
            created_at=datetime.now(timezone.utc),
        )

        assert customer.external_id == "ext-123"
        assert customer.created_at is not None


class TestRecommendationModel:
    def test_create_recommendation_model(self):
        rec = RecommendationModel(
            id=str(uuid4()),
            session_id="session-123",
            customer_id="customer-123",
            occupation="Uber司机",
            income_source="每天接单收入",
            cost_structure='["油费"]',
            concerns='["油价上涨"]',
            risk_profile='{"risk_topics": []}',
            direct_hedges='[]',
            indirect_hedges='[]',
            overall_recommendation='{"summary": "none"}',
            hedge_reasoning='{"notes": "none"}',
            created_at=datetime.now(timezone.utc),
        )

        assert rec.session_id == "session-123"
        assert rec.customer_id == "customer-123"


class TestCreateRecommendationRequest:
    def test_create_request(self):
        request = CreateRecommendationRequest(
            session_id="session-123",
            customer_id="customer-123",
            occupation="Uber司机",
            income_source="每天接单收入",
            cost_structure='["油费"]',
            concerns='["油价上涨"]',
            risk_profile='{"risk_topics": []}',
            direct_hedges='[]',
            indirect_hedges='[]',
            overall_recommendation='{"summary": "none"}',
            hedge_reasoning='{"notes": "none"}',
        )

        assert request.session_id == "session-123"
        assert request.occupation == "Uber司机"
        assert request.direct_hedges == '[]'
