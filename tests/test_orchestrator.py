import pytest
from unittest.mock import MagicMock, patch

from src.orchestrator import (
    Orchestrator,
    STEPS,
    build_risk_profiler_prompt,
    parse_json_like_text,
    parse_recommendation_payload,
)
from src.db.models import Database


class TestWorkflowSteps:
    def test_steps_defined(self):
        assert len(STEPS) == 3
        assert STEPS[0].name == "analyzer"
        assert STEPS[1].name == "searcher"
        assert STEPS[2].name == "recommender"

    def test_step_agents(self):
        assert STEPS[0].agent == "analyzer"
        assert STEPS[1].agent == "searcher"
        assert STEPS[2].agent == "recommender"


class TestOrchestrator:
    def test_builds_risk_profiler_prompt_from_structured_profile(self):
        profile = {
            "occupation": "Uber司机",
            "income_source": "每天接单收入",
            "cost_structure": ["油费"],
            "concerns": ["油价上涨"],
            "risk_preference": "保守",
            "freeform_summary": "",
        }

        prompt = build_risk_profiler_prompt(profile)

        assert "occupation: Uber司机" in prompt
        assert "income_source: 每天接单收入" in prompt
        assert "cost_structure: 油费" in prompt
        assert "concerns: 油价上涨" in prompt

    def test_recommendation_event_uses_grouped_risk_payload(self):
        result = parse_recommendation_payload(
            preferences='{"risk_topics":[{"name":"燃油成本上涨"}]}',
            recommendations='{"risk_topics":[{"name":"燃油成本上涨","direct_hedges":[],"indirect_hedges":[]}]}',
            reasoning='{"overall_notes":"none"}',
        )

        assert result["risk_profile"]["risk_topics"][0]["name"] == "燃油成本上涨"
        assert result["risk_topics"][0]["name"] == "燃油成本上涨"
        assert result["overall_notes"] == "none"

    def test_parse_json_like_text_extracts_fenced_json_block(self):
        text = """Here is the result:\n\n```json
{"risk_topics": [{"name": "油价波动风险"}]}
```"""

        parsed = parse_json_like_text(text)

        assert parsed["risk_topics"][0]["name"] == "油价波动风险"

    @pytest.mark.asyncio
    async def test_extract_text_from_parts_simple(self):
        client = MagicMock()
        orchestrator = Orchestrator(opencode_client=client)

        parts = [
            {"type": "text", "text": "Hello world"},
        ]

        result = await orchestrator._extract_text_from_parts(parts)
        assert result == "Hello world"

    @pytest.mark.asyncio
    async def test_extract_text_from_parts_nested(self):
        client = MagicMock()
        orchestrator = Orchestrator(opencode_client=client)

        parts = [
            {
                "type": "content",
                "content": [
                    {"type": "text", "text": "First part"},
                    {"type": "text", "text": "Second part"},
                ],
            }
        ]

        result = await orchestrator._extract_text_from_parts(parts)
        assert result == "First part\nSecond part"

    @pytest.mark.asyncio
    async def test_extract_text_from_parts_mixed(self):
        client = MagicMock()
        orchestrator = Orchestrator(opencode_client=client)

        parts = [
            {"type": "text", "text": "Simple text"},
            {
                "type": "content",
                "content": [
                    {"type": "text", "text": "Nested text"},
                ],
            },
        ]

        result = await orchestrator._extract_text_from_parts(parts)
        assert result == "Simple text\nNested text"

    @pytest.mark.asyncio
    async def test_save_recommendation_uses_awaited_session(self, tmp_path):
        database_url = f"sqlite+aiosqlite:///{tmp_path}/test.db"
        test_db = Database(database_url=database_url)
        await test_db.create_tables()

        client = MagicMock()
        orchestrator = Orchestrator(opencode_client=client)

        with patch("src.orchestrator.db", test_db):
            session = await test_db.get_session()
            try:
                from src.db.models import Customer

                customer = Customer(id="customer-123", external_id="ext-123")
                session.add(customer)
                await session.commit()
            finally:
                await session.close()

            record = await orchestrator._save_recommendation(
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
                hedge_reasoning='{"notes": "why"}',
            )

            assert record.session_id == "session-123"
            assert record.customer_id == "customer-123"

        await test_db.close()
