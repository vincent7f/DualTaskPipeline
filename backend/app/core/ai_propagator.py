import json
import re
from typing import Any

from pydantic import BaseModel, Field

from app.config import settings


class AIProposalResult(BaseModel):
    proposed_patch: list[dict] = Field(default_factory=list)
    rationale: str = ""
    confidence: float = 0.0


class AIPropagator:
    """Generate JSON Patch proposals via LiteLLM or heuristic fallback."""

    async def generate(
        self,
        *,
        source_change: dict[str, Any],
        target_task: dict[str, Any],
        direction: str,
        edge_context: dict[str, Any],
        constraints: list[dict[str, Any]],
    ) -> AIProposalResult:
        if settings.openai_api_key:
            try:
                return await self._generate_with_llm(
                    source_change, target_task, direction, edge_context, constraints
                )
            except Exception:
                pass
        return self._generate_heuristic(source_change, target_task, direction, constraints)

    async def _generate_with_llm(
        self,
        source_change: dict[str, Any],
        target_task: dict[str, Any],
        direction: str,
        edge_context: dict[str, Any],
        constraints: list[dict[str, Any]],
    ) -> AIProposalResult:
        import litellm

        prompt = f"""You are a task pipeline propagation assistant.
Given a source task change, propose a JSON Patch (RFC 6902) for the target task.

Direction: {direction}
Source change: {json.dumps(source_change, ensure_ascii=False)}
Target task: {json.dumps(target_task, ensure_ascii=False)}
Edge context: {json.dumps(edge_context, ensure_ascii=False)}
Constraints: {json.dumps(constraints, ensure_ascii=False)}

Respond ONLY with valid JSON:
{{"proposed_patch": [...], "rationale": "...", "confidence": 0.0-1.0}}

Patch paths must use /payload/<field> or /status. Keep changes minimal and justified."""

        response = await litellm.acompletion(
            model=settings.litellm_model,
            messages=[{"role": "user", "content": prompt}],
            api_key=settings.openai_api_key or None,
        )
        content = response.choices[0].message.content or ""
        parsed = self._parse_json_response(content)
        return AIProposalResult(**parsed)

    def _generate_heuristic(
        self,
        source_change: dict[str, Any],
        target_task: dict[str, Any],
        direction: str,
        constraints: list[dict[str, Any]],
    ) -> AIProposalResult:
        patch: list[dict] = []
        rationale_parts: list[str] = []
        source_patch = source_change.get("patch", [])

        for op in source_patch:
            path = op.get("path", "")
            if path.startswith("/payload/"):
                field = path.removeprefix("/payload/")
                if field in target_task.get("payload", {}) or direction == "downstream":
                    patch.append({"op": "replace", "path": f"/payload/{field}", "value": op.get("value")})
                    rationale_parts.append(f"Sync field '{field}' from upstream change")

        if not patch and direction == "upstream":
            for op in source_patch:
                if op.get("path") == "/status" and op.get("value") == "blocked":
                    patch.append({"op": "replace", "path": "/status", "value": "in_progress"})
                    rationale_parts.append("Downstream blocker requires upstream attention")

        for constraint in constraints:
            if constraint.get("type") == "field_sum":
                field = constraint.get("definition", {}).get("field", "budget")
                limit = constraint.get("definition", {}).get("limit")
                if limit is not None and field in target_task.get("payload", {}):
                    rationale_parts.append(f"Check {field} against sum limit {limit}")

        confidence = 0.75 if patch else 0.4
        return AIProposalResult(
            proposed_patch=patch,
            rationale="; ".join(rationale_parts) or f"Heuristic {direction} propagation",
            confidence=confidence,
        )

    @staticmethod
    def _parse_json_response(content: str) -> dict[str, Any]:
        content = content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\n?", "", content)
            content = re.sub(r"\n?```$", "", content)
        return json.loads(content)
