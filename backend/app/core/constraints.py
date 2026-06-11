import uuid
from datetime import datetime
from typing import Any

from z3 import Bool, Implies, Int, Not, Real, Solver, sat

from app.models import Constraint, ConstraintType, Task, TaskStatus


class Z3ConstraintValidator:
    """Validate horizontal constraints using Z3 SMT solver."""

    def validate_pipeline(self, tasks: list[Task], constraints: list[Constraint]) -> dict[str, Any]:
        violations: list[dict[str, Any]] = []
        for constraint in constraints:
            result = self._validate_single(tasks, constraint)
            if not result["valid"]:
                violations.extend(result["violations"])
        return {"valid": len(violations) == 0, "violations": violations}

    def validate_with_patch(
        self, tasks: list[Task], constraints: list[Constraint], task_id: uuid.UUID, patch: list[dict]
    ) -> dict[str, Any]:
        simulated = self._apply_patch_to_tasks(tasks, task_id, patch)
        return self.validate_pipeline(simulated, constraints)

    def _apply_patch_to_tasks(
        self, tasks: list[Task], task_id: uuid.UUID, patch: list[dict]
    ) -> list[Task]:
        import copy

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
        if path.startswith("/payload/"):
            key = path.removeprefix("/payload/")
            if op["op"] in ("add", "replace"):
                task.payload[key] = op.get("value")
            elif op["op"] == "remove":
                task.payload.pop(key, None)
        elif path == "/status" and op["op"] == "replace":
            task.status = TaskStatus(op.get("value"))

    def _validate_single(self, tasks: list[Task], constraint: Constraint) -> dict[str, Any]:
        task_map = {t.id: t for t in tasks}
        involved = []
        for tid in constraint.task_ids:
            key = uuid.UUID(str(tid)) if not isinstance(tid, uuid.UUID) else tid
            if key in task_map:
                involved.append(task_map[key])
        if not involved:
            return {"valid": True, "violations": []}

        definition = constraint.definition

        if constraint.constraint_type == ConstraintType.FIELD_SUM:
            return self._validate_field_sum_python(involved, definition, constraint)

        solver = Solver()

        try:
            if constraint.constraint_type == ConstraintType.FIELD_EQUALITY:
                self._add_field_equality(solver, involved, definition)
            elif constraint.constraint_type == ConstraintType.TEMPORAL:
                self._add_temporal(solver, involved, definition)
            elif constraint.constraint_type == ConstraintType.STATUS_IMPLICATION:
                self._add_status_implication(solver, involved, definition)
            else:
                return {"valid": True, "violations": []}
        except Exception as exc:
            return {
                "valid": False,
                "violations": [
                    {
                        "constraint_id": str(constraint.id),
                        "constraint_name": constraint.name,
                        "message": f"Constraint encoding error: {exc}",
                    }
                ],
            }

        if solver.check() == sat:
            return {"valid": True, "violations": []}

        return {
            "valid": False,
            "violations": [
                {
                    "constraint_id": str(constraint.id),
                    "constraint_name": constraint.name,
                    "constraint_type": constraint.constraint_type.value,
                    "message": f"Constraint '{constraint.name}' is violated",
                }
            ],
        }

    def _validate_field_sum_python(
        self, tasks: list[Task], definition: dict, constraint: Constraint
    ) -> dict[str, Any]:
        field = definition.get("field", "budget")
        limit = float(definition.get("limit", 0))
        total = sum(float(self._get_field(t, field) or 0) for t in tasks)
        if total <= limit:
            return {"valid": True, "violations": []}
        return {
            "valid": False,
            "violations": [
                {
                    "constraint_id": str(constraint.id),
                    "constraint_name": constraint.name,
                    "constraint_type": constraint.constraint_type.value,
                    "message": f"Sum of {field} ({total}) exceeds limit ({limit})",
                }
            ],
        }

    @staticmethod
    def _get_field(task: Task, field: str) -> Any:
        if field == "status":
            return task.status.value
        return task.payload.get(field)

    def _add_field_equality(self, solver: Solver, tasks: list[Task], definition: dict) -> None:
        if len(tasks) < 2:
            return
        field_a = definition.get("field_a", definition.get("field", "value"))
        field_b = definition.get("field_b", field_a)
        val_a = self._get_field(tasks[0], field_a)
        val_b = self._get_field(tasks[1], field_b)
        if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)):
            va, vb = Real("a"), Real("b")
            solver.add(va == val_a, vb == val_b, va == vb)
        else:
            ba, bb = Bool("a"), Bool("b")
            solver.add(ba == (str(val_a) == str(val_b)), bb == True, ba == bb)

    def _add_temporal(self, solver: Solver, tasks: list[Task], definition: dict) -> None:
        if len(tasks) < 2:
            return
        end_field = definition.get("end_field", "end_date")
        start_field = definition.get("start_field", "start_date")
        end_val = self._parse_date(self._get_field(tasks[0], end_field))
        start_val = self._parse_date(self._get_field(tasks[1], start_field))
        if end_val is None or start_val is None:
            return
        end_i, start_i = Int("end"), Int("start")
        solver.add(end_i == end_val, start_i == start_val, end_i <= start_i)

    def _add_status_implication(self, solver: Solver, tasks: list[Task], definition: dict) -> None:
        if len(tasks) < 2:
            return
        antecedent_status = definition.get("if_status", TaskStatus.DONE.value)
        consequent_status = definition.get("then_status_not", TaskStatus.BLOCKED.value)
        a_done = tasks[0].status.value == antecedent_status
        b_blocked = tasks[1].status.value == consequent_status
        a, b = Bool("a_done"), Bool("b_blocked")
        solver.add(a == a_done, b == b_blocked, Implies(a, Not(b)))

    @staticmethod
    def _parse_date(value: Any) -> int | None:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return int(value)
        try:
            return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp())
        except ValueError:
            return None

