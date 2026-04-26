# Real-Life Hedging Recommendation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current interest-based market recommender with a real-life hedging recommendation flow that turns occupation and day-to-day concerns into risk themes, direct hedges, indirect hedges, and grouped user-facing recommendations.

**Architecture:** Keep the existing FastAPI -> OpenCode business server -> MCP structure, but change the business semantics from `analyzer -> searcher -> recommender` to `risk-profiler -> hedge-searcher -> hedge-recommender`. Normalize input into a structured risk profile, carry structured JSON-like payloads between stages, and persist grouped hedge analysis records instead of generic preference recommendations.

**Tech Stack:** Python 3.11+, FastAPI, WebSocket, SQLAlchemy async, OpenCode Server, local Polymarket MCP, pytest, ruff.

---

## File Map

- Modify: `src/orchestrator.py`
  - Replace plain text chaining with structured risk-topic workflow.
- Modify: `src/ws_handler.py`
  - Accept structured `profile` payloads and preserve backward compatibility with freeform `user_profile`.
- Modify: `src/db/models.py`
  - Redefine recommendation record fields around risk analysis instead of preference-only storage.
- Modify: `src/db/schema.sql`
  - Keep schema aligned with the updated model.
- Modify: `src/mcp_server/polymarket.py`
  - Add reusable market filtering helpers and normalized hedge candidate fields.
- Modify: `opencode-server/.opencode/agents/analyzer.md`
  - Rename behavior to risk profiling.
- Modify: `opencode-server/.opencode/agents/searcher.md`
  - Search by hedge directions and require direct vs indirect hedge output.
- Modify: `opencode-server/.opencode/agents/recommender.md`
  - Output grouped hedge recommendations by risk theme.
- Modify: `README.md`
  - Replace interest-based language with risk-hedging product language.
- Modify: `DESIGN.md`
  - Remove or replace obsolete interest-based design summary.
- Create: `tests/test_profile_normalization.py`
  - Lock down structured input normalization behavior.
- Modify: `tests/test_orchestrator.py`
  - Add workflow tests for grouped risk themes and persisted hedge records.
- Modify: `tests/test_ws_handler.py`
  - Add tests for structured `profile` request payload handling.
- Modify: `tests/test_db_models.py`
  - Update persistence tests for new fields.
- Modify: `tests/test_polymarket_mcp.py`
  - Add tests for filtered active-market hedge candidate normalization.

---

### Task 1: Normalize Request Input Into Risk Profiles

**Files:**
- Create: `tests/test_profile_normalization.py`
- Modify: `src/orchestrator.py`
- Modify: `src/ws_handler.py`

- [ ] **Step 1: Write the failing normalization tests**

```python
import pytest

from src.orchestrator import normalize_profile_input


def test_normalize_structured_profile_keeps_fields():
    payload = {
        "occupation": "Uber司机",
        "income_source": "每天接单收入",
        "cost_structure": ["油费", "车辆维护"],
        "concerns": ["油价上涨", "订单减少"],
        "risk_preference": "保守",
    }

    result = normalize_profile_input(payload=payload, user_profile=None)

    assert result["occupation"] == "Uber司机"
    assert result["concerns"] == ["油价上涨", "订单减少"]


def test_normalize_freeform_profile_wraps_text():
    result = normalize_profile_input(
        payload=None,
        user_profile="我是 Uber 司机，担心油价上涨。",
    )

    assert result["freeform_summary"] == "我是 Uber 司机，担心油价上涨。"
    assert result["occupation"] == ""
    assert result["concerns"] == []
```

- [ ] **Step 2: Run the new tests to confirm failure**

Run: `uv run python -m pytest tests/test_profile_normalization.py -q`

Expected: FAIL because `normalize_profile_input` does not exist yet.

- [ ] **Step 3: Add the minimal normalization helper**

```python
def normalize_profile_input(payload: dict | None, user_profile: str | None) -> dict:
    if payload:
        return {
            "occupation": payload.get("occupation", ""),
            "income_source": payload.get("income_source", ""),
            "cost_structure": payload.get("cost_structure", []),
            "concerns": payload.get("concerns", []),
            "risk_preference": payload.get("risk_preference", ""),
            "freeform_summary": "",
        }

    return {
        "occupation": "",
        "income_source": "",
        "cost_structure": [],
        "concerns": [],
        "risk_preference": "",
        "freeform_summary": user_profile or "",
    }
```

- [ ] **Step 4: Route WebSocket requests through the new helper**

```python
profile = normalize_profile_input(
    payload=message.get("profile"),
    user_profile=message.get("user_profile", ""),
)

await self._orchestrator.execute_recommendation_workflow(
    customer_id=customer_id,
    external_id=customer_id,
    profile=profile,
    request_id=request_id,
)
```

- [ ] **Step 5: Re-run the normalization tests**

Run: `uv run python -m pytest tests/test_profile_normalization.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add tests/test_profile_normalization.py src/orchestrator.py src/ws_handler.py
git commit -m "feat: normalize structured hedging profiles"
```

### Task 2: Redesign Orchestrator Around Risk Themes

**Files:**
- Modify: `src/orchestrator.py`
- Modify: `tests/test_orchestrator.py`

- [ ] **Step 1: Write failing orchestrator tests for grouped risk-theme flow**

```python
@pytest.mark.asyncio
async def test_builds_risk_profiler_prompt_from_structured_profile():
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
    assert "concerns: 油价上涨" in prompt


@pytest.mark.asyncio
async def test_recommendation_event_uses_grouped_risk_payload():
    result = parse_recommendation_payload(
        preferences='{"risk_topics":[{"name":"燃油成本上涨"}]}',
        recommendations='{"risk_topics":[{"name":"燃油成本上涨","direct_hedges":[],"indirect_hedges":[]}]}',
        reasoning='{"overall_notes":"none"}',
    )

    assert result["risk_topics"][0]["name"] == "燃油成本上涨"
```

- [ ] **Step 2: Run the orchestrator tests to confirm failure**

Run: `uv run python -m pytest tests/test_orchestrator.py -q`

Expected: FAIL because the prompt builder and grouped parser do not exist.

- [ ] **Step 3: Add explicit prompt builders for the three stages**

```python
def build_risk_profiler_prompt(profile: dict) -> str:
    concerns = ", ".join(profile.get("concerns", []))
    costs = ", ".join(profile.get("cost_structure", []))
    return (
        "Analyze this user's real-life risk exposure for hedging.\n\n"
        f"occupation: {profile.get('occupation', '')}\n"
        f"income_source: {profile.get('income_source', '')}\n"
        f"cost_structure: {costs}\n"
        f"concerns: {concerns}\n"
        f"risk_preference: {profile.get('risk_preference', '')}\n"
        f"freeform_summary: {profile.get('freeform_summary', '')}"
    )
```

- [ ] **Step 4: Parse stage output into grouped payloads instead of flat strings**

```python
def parse_json_like_text(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw_text": text}


def parse_recommendation_payload(preferences: str, recommendations: str, reasoning: str) -> dict:
    profiler = parse_json_like_text(preferences)
    searcher = parse_json_like_text(recommendations)
    recommender = parse_json_like_text(reasoning)
    return {
        "risk_profile": profiler,
        "risk_topics": searcher.get("risk_topics", []),
        "overall_notes": recommender.get("overall_notes", recommender),
    }
```

- [ ] **Step 5: Change workflow execution to pass `profile` instead of freeform-only text**

```python
if step.name == "analyzer":
    input_text = build_risk_profiler_prompt(profile)
elif step.name == "searcher":
    input_text = f"Find hedge candidates for these risk topics:\n\n{step_results['analyzer']}"
elif step.name == "recommender":
    input_text = f"Generate grouped hedge recommendations from these candidates:\n\n{step_results['searcher']}"
```

- [ ] **Step 6: Re-run orchestrator tests**

Run: `uv run python -m pytest tests/test_orchestrator.py -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/orchestrator.py tests/test_orchestrator.py
git commit -m "feat: redesign workflow around risk themes"
```

### Task 3: Persist Hedge Analysis Records Instead of Preference Records

**Files:**
- Modify: `src/db/models.py`
- Modify: `src/db/schema.sql`
- Modify: `tests/test_db_models.py`

- [ ] **Step 1: Write failing database model tests for hedging fields**

```python
def test_create_recommendation_request_supports_hedging_fields():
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

    assert request.occupation == "Uber司机"
    assert request.direct_hedges == '[]'
```

- [ ] **Step 2: Run the DB model tests to confirm failure**

Run: `uv run python -m pytest tests/test_db_models.py -q`

Expected: FAIL because the new fields are missing.

- [ ] **Step 3: Replace old preference-centric fields in the SQLAlchemy model**

```python
class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    session_id = Column(String(255), nullable=False)
    customer_id = Column(String(36), ForeignKey("customers.id"), nullable=False)
    occupation = Column(Text, nullable=False)
    income_source = Column(Text, nullable=False)
    cost_structure = Column(Text, nullable=False)
    concerns = Column(Text, nullable=False)
    risk_profile = Column(Text, nullable=False)
    direct_hedges = Column(Text, nullable=False)
    indirect_hedges = Column(Text, nullable=False)
    overall_recommendation = Column(Text, nullable=False)
    hedge_reasoning = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
```

- [ ] **Step 4: Update the request model and schema SQL to match**

```sql
CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    occupation TEXT NOT NULL,
    income_source TEXT NOT NULL,
    cost_structure TEXT NOT NULL,
    concerns TEXT NOT NULL,
    risk_profile TEXT NOT NULL,
    direct_hedges TEXT NOT NULL,
    indirect_hedges TEXT NOT NULL,
    overall_recommendation TEXT NOT NULL,
    hedge_reasoning TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

- [ ] **Step 5: Re-run DB model tests**

Run: `uv run python -m pytest tests/test_db_models.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/db/models.py src/db/schema.sql tests/test_db_models.py
git commit -m "feat: persist grouped hedge analysis fields"
```

### Task 4: Improve Polymarket Search For Hedge Usefulness

**Files:**
- Modify: `src/mcp_server/polymarket.py`
- Modify: `tests/test_polymarket_mcp.py`

- [ ] **Step 1: Write failing tests for active-market filtering**

```python
@pytest.mark.asyncio
async def test_search_markets_filters_closed_and_zero_liquidity_markets():
    payload = {
        "events": [{
            "markets": [
                {"id": "closed-1", "question": "old", "closed": True, "liquidity": "0", "volume24hr": 0, "outcomes": '["Yes","No"]', "outcomePrices": '["0.5","0.5"]'},
                {"id": "active-1", "question": "new", "closed": False, "liquidity": "1000", "volume24hr": 500, "outcomes": '["Yes","No"]', "outcomePrices": '["0.55","0.45"]'},
            ]
        }]
    }

    ...
    assert payload["markets"][0]["id"] == "active-1"
```

- [ ] **Step 2: Run the MCP tests to confirm failure**

Run: `uv run python -m pytest tests/test_polymarket_mcp.py -q`

Expected: FAIL because filtering is too permissive.

- [ ] **Step 3: Add a focused viability filter**

```python
def is_viable_market(market: dict) -> bool:
    if market.get("closed"):
        return False
    if float(market.get("liquidity", 0) or 0) <= 0:
        return False
    if float(market.get("volume24hr", 0) or 0) <= 0:
        return False
    return True
```

- [ ] **Step 4: Apply the filter before normalizing search results**

```python
for event in data.get("events", []):
    for market in event.get("markets", []):
        if not is_viable_market(market):
            continue
        markets.append(_normalize_market(market))
```

- [ ] **Step 5: Re-run MCP tests**

Run: `uv run python -m pytest tests/test_polymarket_mcp.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/mcp_server/polymarket.py tests/test_polymarket_mcp.py
git commit -m "feat: filter viable hedge candidate markets"
```

### Task 5: Rewrite Business Agents For Hedging Semantics

**Files:**
- Modify: `opencode-server/.opencode/agents/analyzer.md`
- Modify: `opencode-server/.opencode/agents/searcher.md`
- Modify: `opencode-server/.opencode/agents/recommender.md`

- [ ] **Step 1: Add a failing integration-style prompt contract test**

```python
def test_searcher_prompt_mentions_direct_and_indirect_hedges():
    text = Path("opencode-server/.opencode/agents/searcher.md").read_text()
    assert "direct hedge" in text.lower()
    assert "indirect hedge" in text.lower()
```

- [ ] **Step 2: Run the targeted prompt contract test to confirm failure**

Run: `uv run python -m pytest tests/test_agent_prompts.py -q`

Expected: FAIL if the prompt file or wording is missing.

- [ ] **Step 3: Rewrite analyzer as a risk-profiler**

```md
You are a real-life risk profiler.

Your job is to read occupation background, income source, cost structure, and concerns,
then output structured risk topics with:
- name
- severity
- why_it_matters
- hedge_directions
```

- [ ] **Step 4: Rewrite searcher to output direct and indirect hedge groups**

```md
For each risk topic:
- produce direct hedge candidates
- produce indirect hedge candidates
- attach correlation_strength and hedge_reason
- do not return a flat market list
```

- [ ] **Step 5: Rewrite recommender to group final output by risk topic**

```md
Return grouped recommendations by risk topic.
For each topic include:
- direct hedges
- indirect hedges
- recommendation summary
- reasons for rejecting weak candidates
```

- [ ] **Step 6: Re-run the prompt contract test**

Run: `uv run python -m pytest tests/test_agent_prompts.py -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add opencode-server/.opencode/agents/*.md tests/test_agent_prompts.py
git commit -m "feat: retarget business agents for hedging recommendations"
```

### Task 6: Return Grouped Recommendation Payloads Over WebSocket

**Files:**
- Modify: `src/ws_handler.py`
- Modify: `tests/test_ws_handler.py`

- [ ] **Step 1: Write a failing WebSocket handler test for structured profile input**

```python
@pytest.mark.asyncio
async def test_handle_recommend_accepts_profile_payload(handler):
    websocket = AsyncMock()
    await handler.connect(websocket, "customer-123")
    handler._orchestrator = AsyncMock()

    await handler.handle_message(
        "customer-123",
        {
            "type": "recommend",
            "request_id": "req-1",
            "profile": {
                "occupation": "Uber司机",
                "concerns": ["油价上涨"],
            },
        },
    )

    handler._orchestrator.execute_recommendation_workflow.assert_awaited_once()
```

- [ ] **Step 2: Run the WebSocket tests to confirm failure**

Run: `uv run python -m pytest tests/test_ws_handler.py -q`

Expected: FAIL because the handler still assumes freeform-only input.

- [ ] **Step 3: Update the request handling path to prefer `profile` when present**

```python
profile_payload = message.get("profile")
user_profile = message.get("user_profile", "")

if not profile_payload and not user_profile:
    await self._send_error(customer_id, request_id, "profile or user_profile is required")
    return
```

- [ ] **Step 4: Re-run the WebSocket tests**

Run: `uv run python -m pytest tests/test_ws_handler.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/ws_handler.py tests/test_ws_handler.py
git commit -m "feat: accept structured hedging requests over websocket"
```

### Task 7: Replace Obsolete Product Docs

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`

- [ ] **Step 1: Rewrite README product summary and request examples**

```md
基于 OpenCode Server 的现实风险对冲推荐系统。
用户输入职业背景、收入来源、成本结构和担忧点，
系统识别风险主题并在 Polymarket 中寻找直接对冲和替代对冲标的。
```

- [ ] **Step 2: Replace the old DESIGN.md overview with a short pointer to the new spec**

```md
# Deprecated Design

This file described the earlier interest-based recommender.
The approved product direction now lives in:

`docs/superpowers/specs/2026-04-26-real-life-hedging-design.md`
```

- [ ] **Step 3: Run a quick doc grep to confirm old interest-based wording is gone from top-level docs**

Run: `grep -R "兴趣推荐\|偏好推荐" README.md DESIGN.md`

Expected: no matches.

- [ ] **Step 4: Commit**

```bash
git add README.md DESIGN.md
git commit -m "docs: replace old recommender design with hedging product docs"
```

### Task 8: Final Verification And End-to-End Validation

**Files:**
- Modify as needed: any failing file from earlier tasks

- [ ] **Step 1: Run the full test suite**

Run: `uv run python -m pytest tests/ -q`

Expected: all tests pass.

- [ ] **Step 2: Run lint checks**

Run: `uv run ruff check src/ tests/`

Expected: `All checks passed!`

- [ ] **Step 3: Verify business OpenCode server health**

Run: `curl -s http://127.0.0.1:4097/global/health`

Expected: `{"healthy":true,...}`

- [ ] **Step 4: Run a real WebSocket request using structured profile input**

```python
await ws.send(json.dumps({
    "type": "recommend",
    "request_id": "req-final",
    "profile": {
        "occupation": "Uber司机",
        "income_source": "每天接单收入",
        "cost_structure": ["油费", "车辆维护"],
        "concerns": ["油价上涨", "订单减少"],
        "risk_preference": "保守"
    }
}))
```

Expected:
- analyzer output contains `risk_topics`
- searcher output contains `direct_hedges` or `indirect_hedges`
- final recommendation is grouped by risk topic

- [ ] **Step 5: Commit final integration-safe adjustments**

```bash
git add .
git commit -m "feat: deliver real-life hedging recommendation workflow"
```

---

## Self-Review

- Spec coverage: the plan covers new input modeling, risk-theme orchestration, hedge persistence, market viability filtering, prompt rewrites, WebSocket payload changes, docs replacement, and end-to-end validation.
- Placeholder scan: no TBD/TODO placeholders remain in task steps.
- Type consistency: the plan consistently uses `profile`, `risk_topics`, `direct_hedges`, `indirect_hedges`, `overall_recommendation`, and `hedge_reasoning` across tasks.
