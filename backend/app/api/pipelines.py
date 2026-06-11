from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Pipeline
from app.schemas import PipelineCreate, PipelineRead, PipelineUpdate

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.post("", response_model=PipelineRead, status_code=201)
async def create_pipeline(body: PipelineCreate, db: AsyncSession = Depends(get_db)) -> Pipeline:
    pipeline = Pipeline(name=body.name, description=body.description, task_schema=body.task_schema)
    db.add(pipeline)
    await db.flush()
    await db.refresh(pipeline)
    return pipeline


@router.get("", response_model=list[PipelineRead])
async def list_pipelines(db: AsyncSession = Depends(get_db)) -> list[Pipeline]:
    result = await db.execute(select(Pipeline).order_by(Pipeline.created_at.desc()))
    return list(result.scalars().all())


@router.get("/{pipeline_id}", response_model=PipelineRead)
async def get_pipeline(pipeline_id: UUID, db: AsyncSession = Depends(get_db)) -> Pipeline:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return pipeline


@router.patch("/{pipeline_id}", response_model=PipelineRead)
async def update_pipeline(
    pipeline_id: UUID, body: PipelineUpdate, db: AsyncSession = Depends(get_db)
) -> Pipeline:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(pipeline, field, value)
    await db.flush()
    await db.refresh(pipeline)
    return pipeline


@router.delete("/{pipeline_id}", status_code=204)
async def delete_pipeline(pipeline_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    await db.delete(pipeline)
