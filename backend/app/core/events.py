import uuid
from typing import Any

import jsonpatch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChangeEvent, EventType, Task


class EventStore:
    """Append-only change event log with fold-to-state."""

    async def append(
        self,
        db: AsyncSession,
        *,
        pipeline_id: uuid.UUID,
        task_id: uuid.UUID,
        event_type: EventType,
        patch: list[dict],
        actor: str = "system",
        caused_by_event_id: uuid.UUID | None = None,
    ) -> ChangeEvent:
        event = ChangeEvent(
            pipeline_id=pipeline_id,
            task_id=task_id,
            event_type=event_type,
            patch=patch,
            actor=actor,
            caused_by_event_id=caused_by_event_id,
        )
        db.add(event)
        await db.flush()
        return event

    async def get_task_events(
        self, db: AsyncSession, task_id: uuid.UUID, limit: int = 100
    ) -> list[ChangeEvent]:
        result = await db.execute(
            select(ChangeEvent)
            .where(ChangeEvent.task_id == task_id)
            .order_by(ChangeEvent.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def apply_patch_to_task(
        self,
        db: AsyncSession,
        task: Task,
        patch: list[dict],
        *,
        pipeline_id: uuid.UUID,
        event_type: EventType,
        actor: str,
        caused_by_event_id: uuid.UUID | None = None,
    ) -> ChangeEvent:
        task_dict = self._task_to_dict(task)
        patched = jsonpatch.apply_patch(task_dict, patch, in_place=False)
        task.title = patched.get("title", task.title)
        task.task_type = patched.get("task_type", task.task_type)
        if "status" in patched:
            from app.models import TaskStatus

            task.status = TaskStatus(patched["status"])
        if "payload" in patched:
            task.payload = patched["payload"]
        if "position_x" in patched:
            task.position_x = patched["position_x"]
        if "position_y" in patched:
            task.position_y = patched["position_y"]
        task.version += 1
        await db.flush()

        return await self.append(
            db,
            pipeline_id=pipeline_id,
            task_id=task.id,
            event_type=event_type,
            patch=patch,
            actor=actor,
            caused_by_event_id=caused_by_event_id,
        )

    @staticmethod
    def _task_to_dict(task: Task) -> dict[str, Any]:
        return {
            "title": task.title,
            "task_type": task.task_type,
            "status": task.status.value,
            "payload": dict(task.payload),
            "position_x": task.position_x,
            "position_y": task.position_y,
        }

    async def fold_task_state(self, db: AsyncSession, task: Task) -> dict[str, Any]:
        events = await self.get_task_events(db, task.id, limit=1000)
        state = self._task_to_dict(task)
        for event in reversed(events):
            try:
                state = jsonpatch.apply_patch(state, event.patch, in_place=False)
            except jsonpatch.JsonPatchConflict:
                continue
        return state
