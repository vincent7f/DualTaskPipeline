from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Pipeline, Task, TaskEdge
from app.schemas import TaskEdgeCreate, TaskEdgeRead

router = APIRouter(prefix="/pipelines/{pipeline_id}/edges", tags=["edges"])


@router.post("", response_model=TaskEdgeRead, status_code=201)
async def create_edge(
    pipeline_id: UUID, body: TaskEdgeCreate, db: AsyncSession = Depends(get_db)
) -> TaskEdge:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    for task_id in (body.source_id, body.target_id):
        task = await db.get(Task, task_id)
        if not task or task.pipeline_id != pipeline_id:
            raise HTTPException(status_code=400, detail=f"Task {task_id} not in pipeline")

    if body.source_id == body.target_id:
        raise HTTPException(status_code=400, detail="Self-loop not allowed")

    edge = TaskEdge(
        pipeline_id=pipeline_id,
        source_id=body.source_id,
        target_id=body.target_id,
        edge_type=body.edge_type,
        metadata_=body.metadata,
    )
    db.add(edge)
    await db.flush()
    await db.refresh(edge)
    return edge


@router.get("", response_model=list[TaskEdgeRead])
async def list_edges(pipeline_id: UUID, db: AsyncSession = Depends(get_db)) -> list[TaskEdge]:
    result = await db.execute(select(TaskEdge).where(TaskEdge.pipeline_id == pipeline_id))
    return list(result.scalars().all())


@router.delete("/{edge_id}", status_code=204)
async def delete_edge(
    pipeline_id: UUID, edge_id: UUID, db: AsyncSession = Depends(get_db)
) -> None:
    edge = await db.get(TaskEdge, edge_id)
    if not edge or edge.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Edge not found")
    await db.delete(edge)
