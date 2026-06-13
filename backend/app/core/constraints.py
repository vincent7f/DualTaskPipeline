import copy
import json
import re
import uuid
from typing import Any

from app.config import settings
from app.models import Constraint, Task, TaskStatus


class AIConstraintValidator:
    """Validate horizontal constraints via LLM natural-language rules."""

    async def validate_pipeline(
        self, tasks: list[Task], constraints: list[Constraint]
    ) -> dict[str, Any]:
        violations: list[dict[str, Any]] = []
        for constraint in constraints:
            result = await self._validate_single(tasks, constraint)
            if not result["valid"]:
                violations.extend(result["violations"])
        return {"valid": len(violations) == 0, "violations": violations}

    async def validate_with_patch(
        self,
        tasks: list[Task],
        constraints: list[Constraint],
        task_id: uuid.UUID,
        patch: list[dict],
    ) -> dict[str, Any]:
        simulated = self._apply_patch_to_tasks(tasks, task_id, patch)
        relevant = [c for c in constraints if str(task_id) in {str(tid) for tid in c.task_ids}]
        if not relevant:
            return {"valid": True, "violations": []}
        return await self.validate_pipeline(simulated, relevant)

    def _apply_patch_to_tasks(
        self, tasks: list[Task], task_id: uuid.UUID, patch: list[dict]
    ) -> list[Task]:
        cloned: list[Task] = []
        for task in tasks:
            t = copy.copy(task)
            t.payload = copy.deepcopy(task.payload)
            t.status = task.status
            if t.id == task_id:
                for op in patch:
                    self._apply_op(t, op)
            cloned.append(t)
        return cloned

    @staticmethod
    def _apply_op(task: Task, op: dict) -> None:
        path = op.get("path", "")
        if path == "/payload" and op["op"] == "replace":
            task.payload = dict(op.get("value") or {})
        elif path.startswith("/payload/"):
            key = path.removeprefix("/payload/")
            if op["op"] in ("add", "replace"):
                task.payload[key] = op.get("value")
            elif op["op"] == "remove":
                task.payload.pop(key, None)
        elif path == "/status" and op["op"] == "replace":
            task.status = TaskStatus(op.get("value"))
        elif path == "/title" and op["op"] == "replace":
            task.title = str(op.get("value", task.title))

    async def _validate_single(self, tasks: list[Task], constraint: Constraint) -> dict[str, Any]:
        task_map = {t.id: t for t in tasks}
        involved: list[Task] = []
        for tid in constraint.task_ids:
            key = uuid.UUID(str(tid)) if not isinstance(tid, uuid.UUID) else tid
            if key in task_map:
                involved.append(task_map[key])
        if not involved:
            return {"valid": True, "violations": []}

        if settings.openai_api_key:
            try:
                return await self._validate_with_llm(involved, constraint)
            except Exception:
                pass

        return self._validate_heuristic(involved, constraint)

    async def _validate_with_llm(self, tasks: list[Task], constraint: Constraint) -> dict[str, Any]:
        import litellm

        task_context = [
            {
                "id": str(t.id),
                "title": t.title,
                "status": t.status.value,
                "payload": t.payload,
            }
            for t in tasks
        ]
        prompt = f"""You are a constraint validator for a task pipeline.
Given related tasks and a natural-language constraint rule, decide whether the rule is satisfied.

Constraint name: {constraint.name}
Rule: {constraint.description}
Related tasks: {json.dumps(task_context, ensure_ascii=False)}

Respond ONLY with valid JSON:
{{"valid": true, "violations": []}}
or
{{"valid": false, "violations": [{{"message": "explain the violation in Chinese"}}]}}"""

        response = await litellm.acompletion(
            model=settings.litellm_model,
            messages=[{"role": "user", "content": prompt}],
            api_key=settings.openai_api_key or None,
        )
        content = response.choices[0].message.content or ""
        parsed = self._parse_json_response(content)
        valid = bool(parsed.get("valid", True))
        violations = parsed.get("violations") or []
        if not valid and not violations:
            violations = [{"message": f"约束 '{constraint.name}' 未满足"}]
        return {
            "valid": valid,
            "violations": [
                {
                    "constraint_id": str(constraint.id),
                    "constraint_name": constraint.name,
                    **v,
                }
                for v in violations
            ],
        }

    def _validate_heuristic(self, tasks: list[Task], constraint: Constraint) -> dict[str, Any]:
        desc = constraint.description
        desc_lower = desc.lower()

        if "budget" in desc_lower or "预算" in desc:
            numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", desc)]
            if numbers:
                limit = numbers[-1]
                total = sum(float(t.payload.get("budget") or 0) for t in tasks)
                if total > limit:
                    return {
                        "valid": False,
                        "violations": [
                            {
                                "constraint_id": str(constraint.id),
                                "constraint_name": constraint.name,
                                "message": f"预算总和 {total} 超过限制 {limit}",
                            }
                        ],
                    }

        if "相同" in desc or "一致" in desc or "equal" in desc_lower:
            field_match = re.search(r"['\"]?(\w+)['\"]?\s*字段", desc)
            field = field_match.group(1) if field_match else "scope"
            values = [t.payload.get(field) for t in tasks if field in t.payload]
            if len(values) >= 2 and len(set(map(str, values))) > 1:
                return {
                    "valid": False,
                    "violations": [
                        {
                            "constraint_id": str(constraint.id),
                            "constraint_name": constraint.name,
                            "message": f"任务 {field} 字段不一致: {values}",
                        }
                    ],
                }

        return {"valid": True, "violations": []}

    @staticmethod
    def _parse_json_response(content: str) -> dict[str, Any]:
        content = content.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\n?", "", content)
            content = re.sub(r"\n?```$", "", content)
        return json.loads(content)
