import json
from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection


def _legacy_description(constraint_type: str | None, definition: Any) -> str:
    if isinstance(definition, str):
        try:
            definition = json.loads(definition)
        except json.JSONDecodeError:
            definition = {}
    if not isinstance(definition, dict):
        definition = {}

    if constraint_type == "field_sum":
        field = definition.get("field", "budget")
        limit = definition.get("limit", 0)
        return f"所有关联任务的 {field} 字段总和不超过 {limit}"
    if constraint_type == "field_equality":
        field = definition.get("field_a", definition.get("field", "value"))
        return f"所有关联任务的 {field} 字段必须相同"
    if constraint_type == "temporal":
        end_field = definition.get("end_field", "end_date")
        start_field = definition.get("start_field", "start_date")
        return f"上游任务的 {end_field} 不能晚于下游任务的 {start_field}"
    if constraint_type == "status_implication":
        if_status = definition.get("if_status", "done")
        then_status_not = definition.get("then_status_not", "blocked")
        return f"若任务状态为 {if_status}，则关联任务不能为 {then_status_not}"
    return ""


def upgrade_schema(conn: Connection) -> None:
    inspector = inspect(conn)
    if not inspector.has_table("constraints"):
        return

    columns = {col["name"] for col in inspector.get_columns("constraints")}
    if "description" not in columns:
        conn.execute(text("ALTER TABLE constraints ADD COLUMN description TEXT NOT NULL DEFAULT ''"))

        rows = conn.execute(
            text("SELECT id, constraint_type, definition, description FROM constraints")
        ).fetchall()
        for row in rows:
            row_id, constraint_type, definition, description = row
            if description:
                continue
            legacy = _legacy_description(constraint_type, definition)
            if legacy:
                conn.execute(
                    text("UPDATE constraints SET description = :description WHERE id = :id"),
                    {"description": legacy, "id": row_id},
                )
