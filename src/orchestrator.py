import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Callable, Optional
from uuid import uuid4

from src.opencode_client import OpenCodeClient
from src.config import settings
from src.db import db, Recommendation, Customer, CreateRecommendationRequest

logger = logging.getLogger(__name__)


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


def parse_json_like_text(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    marker = "```json"
    start = text.find(marker)
    if start != -1:
        start += len(marker)
        end = text.find("```", start)
        if end != -1:
            candidate = text[start:end].strip()
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidate = text[first_brace:last_brace + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    return {"raw_text": text}


def parse_recommendation_payload(
    preferences: str,
    recommendations: str,
    reasoning: str,
) -> dict:
    profiler = parse_json_like_text(preferences)
    searcher = parse_json_like_text(recommendations)
    recommender = parse_json_like_text(reasoning)
    return {
        "risk_profile": profiler,
        "risk_topics": searcher.get("risk_topics", []),
        "overall_notes": recommender.get("overall_notes", recommender),
    }


class WorkflowStep:
    def __init__(
        self,
        name: str,
        agent: str,
        description: str,
    ):
        self.name = name
        self.agent = agent
        self.description = description


STEPS = [
    WorkflowStep("analyzer", "analyzer", "分析用户画像"),
    WorkflowStep("searcher", "searcher", "搜索市场标的"),
    WorkflowStep("recommender", "recommender", "生成推荐方案"),
]


class SessionManager:
    def __init__(self):
        self._sessions: dict[str, tuple[str, datetime]] = {}
        self._lock = asyncio.Lock()

    async def get_session(self, customer_id: str) -> Optional[str]:
        async with self._lock:
            if customer_id in self._sessions:
                session_id, created_at = self._sessions[customer_id]
                if datetime.utcnow() - created_at < timedelta(
                    seconds=settings.session_ttl_seconds
                ):
                    return session_id
                else:
                    del self._sessions[customer_id]
            return None

    async def set_session(self, customer_id: str, session_id: str):
        async with self._lock:
            self._sessions[customer_id] = (session_id, datetime.utcnow())

    async def remove_session(self, customer_id: str):
        async with self._lock:
            if customer_id in self._sessions:
                del self._sessions[customer_id]


session_manager = SessionManager()


class Orchestrator:
    def __init__(
        self,
        opencode_client: OpenCodeClient,
        ws_handler: Optional[Callable] = None,
    ):
        self.client = opencode_client
        self.ws_handler = ws_handler

    async def _send_ws(self, message: dict):
        if self.ws_handler:
            await self.ws_handler(message)

    async def _get_or_create_session(
        self, customer_id: str, external_id: str
    ) -> str:
        existing = await session_manager.get_session(customer_id)
        if existing:
            logger.info(f"Reusing existing session {existing} for customer {customer_id}")
            return existing

        session = await db.get_session()
        async with session:
            customer = await session.get(Customer, customer_id)
            if not customer:
                customer = Customer(id=customer_id, external_id=external_id)
                session.add(customer)
                await session.commit()

        session = await self.client.create_session(
            title=f"推荐-{external_id[:8]}"
        )
        await session_manager.set_session(customer_id, session.id)
        logger.info(f"Created new session {session.id} for customer {customer_id}")
        return session.id

    async def _extract_text_from_parts(self, parts: list[dict]) -> str:
        texts = []
        for part in parts:
            if isinstance(part, dict):
                if part.get("type") == "text":
                    texts.append(part.get("text", ""))
                elif part.get("type") == "content":
                    for item in part.get("content", []):
                        if isinstance(item, dict) and item.get("type") == "text":
                            texts.append(item.get("text", ""))
        return "\n".join(texts)

    async def _execute_step(
        self,
        session_id: str,
        step: WorkflowStep,
        input_text: str,
        request_id: str,
    ) -> str:
        await self._send_ws({
            "type": "step_start",
            "step": step.name,
            "request_id": request_id,
        })

        try:
            response = await self.client.send_message(
                session_id=session_id,
                parts=[{"type": "text", "text": input_text}],
                agent=step.agent,
            )
        except Exception as e:
            error_msg = str(e) or type(e).__name__
            logger.error(f"Step {step.name} error: {type(e).__name__}: {error_msg}")
            raise

        result = await self._extract_text_from_parts(response.parts)
        logger.info(f"Step {step.name} raw output ({len(result)} chars): {result[:200]}")

        await self._send_ws({
            "type": "step_complete",
            "step": step.name,
            "result": result,
            "request_id": request_id,
        })

        return result

    async def execute_recommendation_workflow(
        self,
        customer_id: str,
        external_id: str,
        user_profile: str,
        request_id: str,
        profile: dict | None = None,
    ) -> dict:
        session_id = await self._get_or_create_session(customer_id, external_id)

        try:
            step_results = {}
            normalized_profile = profile or normalize_profile_input(None, user_profile)

            for step in STEPS:
                if step.name == "analyzer":
                    input_text = build_risk_profiler_prompt(normalized_profile)
                elif step.name == "searcher":
                    input_text = (
                        f"Find hedge candidates for these risk topics:\n\n"
                        f"{step_results['analyzer']}"
                    )
                elif step.name == "recommender":
                    input_text = (
                        f"Generate grouped hedge recommendations from these candidates:\n\n"
                        f"{step_results['searcher']}"
                    )
                else:
                    input_text = ""

                result = await self._execute_step(
                    session_id, step, input_text, request_id
                )
                step_results[step.name] = result

            recommendation_id = str(uuid4())
            await self._save_recommendation(
                session_id=session_id,
                customer_id=customer_id,
                occupation=normalized_profile.get("occupation", ""),
                income_source=normalized_profile.get("income_source", ""),
                cost_structure=json.dumps(normalized_profile.get("cost_structure", []), ensure_ascii=False),
                concerns=json.dumps(normalized_profile.get("concerns", []), ensure_ascii=False),
                risk_profile=step_results["analyzer"],
                direct_hedges=step_results["searcher"],
                indirect_hedges=step_results["searcher"],
                overall_recommendation=step_results["recommender"],
                hedge_reasoning=step_results["recommender"],
            )

            await self._send_ws({
                "type": "recommendation",
                "request_id": request_id,
                "preferences": step_results["analyzer"],
                "recommendations": step_results["searcher"],
                "reasoning": step_results["recommender"],
                "grouped": parse_recommendation_payload(
                    preferences=step_results["analyzer"],
                    recommendations=step_results["searcher"],
                    reasoning=step_results["recommender"],
                ),
                "db_record_id": recommendation_id,
            })

            return {
                "preferences": step_results["analyzer"],
                "recommendations": step_results["searcher"],
                "reasoning": step_results["recommender"],
                "grouped": parse_recommendation_payload(
                    preferences=step_results["analyzer"],
                    recommendations=step_results["searcher"],
                    reasoning=step_results["recommender"],
                ),
                "db_record_id": recommendation_id,
            }

        except Exception as e:
            error_msg = str(e) or type(e).__name__
            logger.error(f"Workflow error: {error_msg}")
            await self._send_ws({
                "type": "error",
                "request_id": request_id,
                "message": error_msg,
            })
            raise

    async def _save_recommendation(
        self,
        session_id: str,
        customer_id: str,
        occupation: str,
        income_source: str,
        cost_structure: str,
        concerns: str,
        risk_profile: str,
        direct_hedges: str,
        indirect_hedges: str,
        overall_recommendation: str,
        hedge_reasoning: str,
    ) -> Recommendation:
        request = CreateRecommendationRequest(
            session_id=session_id,
            customer_id=customer_id,
            occupation=occupation,
            income_source=income_source,
            cost_structure=cost_structure,
            concerns=concerns,
            risk_profile=risk_profile,
            direct_hedges=direct_hedges,
            indirect_hedges=indirect_hedges,
            overall_recommendation=overall_recommendation,
            hedge_reasoning=hedge_reasoning,
        )

        session = await db.get_session()
        async with session:
            record = Recommendation(**request.model_dump())
            session.add(record)
            await session.commit()
            await session.refresh(record)
            return record
