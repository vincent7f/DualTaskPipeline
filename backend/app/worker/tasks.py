import asyncio
import uuid

from sqlalchemy import select

from app.core.propagation import PropagationEngine
from app.database import async_session_factory
from app.models import ChangeEvent
from app.worker.celery_app import celery_app


@celery_app.task(name="propagate_change")
def propagate_change_task(event_id: str) -> int:
    return asyncio.run(_propagate_async(uuid.UUID(event_id)))


async def _propagate_async(event_id: uuid.UUID) -> int:
    engine = PropagationEngine()
    async with async_session_factory() as db:
        result = await db.execute(select(ChangeEvent).where(ChangeEvent.id == event_id))
        event = result.scalar_one_or_none()
        if not event:
            return 0
        proposals = await engine.propagate(db, event)
        await db.commit()
        return len(proposals)
