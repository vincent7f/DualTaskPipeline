from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import EventStore
from app.core.graph import GraphService
from app.core.propagation import PropagationEngine
from app.database import get_db
from app.models import (
    ChangeEvent,
    Constraint,
    EventType,
    Pipeline,
    PropagationProposal,
    ProposalStatus,
    Task,
    TaskEdge,
)
from app.schemas import (
    ChangeEventRead,
    GraphEdge,
    GraphNode,
    ProposalDecision,
    PropagationProposalRead,
    TaskChangeRequest,
    TaskCreate,
    TaskGraphRead,
    TaskRead,
    TaskUpdate,
)

router = APIRouter(prefix="/pipelines/{pipeline_id}/tasks", tags=["tasks"])

event_store = EventStore()
propagation_engine = PropagationEngine()


async def _get_pipeline(db: AsyncSession, pipeline_id: UUID) -> Pipeline:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return pipeline


@router.post("", response_model=TaskRead, status_code=201)
async def create_task(
    pipeline_id: UUID, body: TaskCreate, db: AsyncSession = Depends(get_db)
) -> Task:
    await _get_pipeline(db, pipeline_id)
    task = Task(pipeline_id=pipeline_id, **body.model_dump())
    db.add(task)
    await db.flush()
    await event_store.append(
        db,
        pipeline_id=pipeline_id,
        task_id=task.id,
        event_type=EventType.TASK_CREATED,
        patch=[{"op": "add", "path": "", "value": body.model_dump()}],
        actor="system",
    )
    await db.refresh(task)
    return task


@router.get("", response_model=list[TaskRead])
async def list_tasks(pipeline_id: UUID, db: AsyncSession = Depends(get_db)) -> list[Task]:
    await _get_pipeline(db, pipeline_id)
    result = await db.execute(select(Task).where(Task.pipeline_id == pipeline_id))
    return list(result.scalars().all())


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(pipeline_id: UUID, task_id: UUID, db: AsyncSession = Depends(get_db)) -> Task:
    await _get_pipeline(db, pipeline_id)
    task = await db.get(Task, task_id)
    if not task or task.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    pipeline_id: UUID, task_id: UUID, body: TaskUpdate, db: AsyncSession = Depends(get_db)
) -> Task:
    await _get_pipeline(db, pipeline_id)
    task = await db.get(Task, task_id)
    if not task or task.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.version is not None and body.version != task.version:
        raise HTTPException(status_code=409, detail="Version conflict")

    patch = []
    for field, value in body.model_dump(exclude_unset=True, exclude={"version"}).items():
        if field == "status":
            patch.append({"op": "replace", "path": "/status", "value": value.value})
        elif field == "payload":
            patch.append({"op": "replace", "path": "/payload", "value": value})
        else:
            patch.append({"op": "replace", "path": f"/{field}", "value": value})

    if patch:
        await event_store.apply_patch_to_task(
            db,
            task,
            patch,
            pipeline_id=pipeline_id,
            event_type=EventType.TASK_UPDATED,
            actor="user",
        )
    await db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    pipeline_id: UUID, task_id: UUID, db: AsyncSession = Depends(get_db)
) -> None:
    await _get_pipeline(db, pipeline_id)
    task = await db.get(Task, task_id)
    if not task or task.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Task not found")
    await db.delete(task)


@router.post("/{task_id}/changes", response_model=list[PropagationProposalRead])
async def submit_task_change(
    pipeline_id: UUID,
    task_id: UUID,
    body: TaskChangeRequest,
    db: AsyncSession = Depends(get_db),
) -> list[PropagationProposal]:
    await _get_pipeline(db, pipeline_id)
    task = await db.get(Task, task_id)
    if not task or task.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Task not found")

    event = await event_store.apply_patch_to_task(
        db,
        task,
        body.patch,
        pipeline_id=pipeline_id,
        event_type=EventType.TASK_UPDATED,
        actor=body.actor,
    )

    from app.config import settings

    if settings.use_celery_enabled:
        try:
            from app.worker.tasks import propagate_change_task

            propagate_change_task.delay(str(event.id))
            return []
        except Exception:
            pass

    return await propagation_engine.propagate(db, event, sync=True)


@router.get("/{task_id}/graph", response_model=TaskGraphRead)
async def get_task_graph(
    pipeline_id: UUID, task_id: UUID, depth: int = 3, db: AsyncSession = Depends(get_db)
) -> TaskGraphRead:
    await _get_pipeline(db, pipeline_id)
    task = await db.get(Task, task_id)
    if not task or task.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Task not found")

    graph = await GraphService.from_pipeline(db, pipeline_id)
    constraints_result = await db.execute(select(Constraint).where(Constraint.pipeline_id == pipeline_id))
    constraints = list(constraints_result.scalars().all())

    upstream_ids = list(graph.upstream(task_id, depth))
    downstream_ids = list(graph.downstream(task_id, depth))
    constraint_linked: set[UUID] = set()
    for c in constraints:
        if task_id in c.task_ids:
            constraint_linked.update(tid for tid in c.task_ids if tid != task_id)

    node_ids, _edge_tuples = graph.subgraph_around(task_id, depth)
    node_ids.update(constraint_linked)

    tasks_result = await db.execute(select(Task).where(Task.pipeline_id == pipeline_id))
    task_map = {t.id: t for t in tasks_result.scalars().all()}

    edges_result = await db.execute(select(TaskEdge).where(TaskEdge.pipeline_id == pipeline_id))
    all_edges = list(edges_result.scalars().all())

    nodes = [
        GraphNode(
            id=tid,
            title=task_map[tid].title,
            status=task_map[tid].status,
            task_type=task_map[tid].task_type,
            position_x=task_map[tid].position_x,
            position_y=task_map[tid].position_y,
        )
        for tid in node_ids
        if tid in task_map
    ]

    edges = [
        GraphEdge(id=e.id, source_id=e.source_id, target_id=e.target_id, edge_type=e.edge_type)
        for e in all_edges
        if e.source_id in node_ids and e.target_id in node_ids
    ]

    return TaskGraphRead(
        center_task_id=task_id,
        nodes=nodes,
        edges=edges,
        upstream_ids=upstream_ids,
        downstream_ids=downstream_ids,
        constraint_linked_ids=list(constraint_linked),
    )


@router.get("/{task_id}/events", response_model=list[ChangeEventRead])
async def get_task_events(
    pipeline_id: UUID, task_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[ChangeEvent]:
    await _get_pipeline(db, pipeline_id)
    return await event_store.get_task_events(db, task_id)
