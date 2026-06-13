from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constraints import AIConstraintValidator
from app.database import get_db
from app.models import Constraint, ConstraintType, Pipeline, Task
from app.schemas import ConstraintCreate, ConstraintRead, ConstraintUpdate, ConstraintValidationResult

router = APIRouter(prefix="/pipelines/{pipeline_id}/constraints", tags=["constraints"])
validator = AIConstraintValidator()


async def _get_constraint(db: AsyncSession, pipeline_id: UUID, constraint_id: UUID) -> Constraint:
    constraint = await db.get(Constraint, constraint_id)
    if not constraint or constraint.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Constraint not found")
    return constraint


@router.post("", response_model=ConstraintRead, status_code=201)
async def create_constraint(
    pipeline_id: UUID, body: ConstraintCreate, db: AsyncSession = Depends(get_db)
) -> Constraint:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    constraint = Constraint(
        pipeline_id=pipeline_id,
        name=body.name,
        description=body.description,
        constraint_type=ConstraintType.NATURAL_LANGUAGE,
        definition={},
        task_ids=[str(tid) for tid in body.task_ids],
    )
    db.add(constraint)
    await db.flush()
    await db.refresh(constraint)
    return constraint


@router.get("", response_model=list[ConstraintRead])
async def list_constraints(
    pipeline_id: UUID, db: AsyncSession = Depends(get_db)
) -> list[Constraint]:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    result = await db.execute(select(Constraint).where(Constraint.pipeline_id == pipeline_id))
    return list(result.scalars().all())


@router.get("/{constraint_id}", response_model=ConstraintRead)
async def get_constraint(
    pipeline_id: UUID, constraint_id: UUID, db: AsyncSession = Depends(get_db)
) -> Constraint:
    return await _get_constraint(db, pipeline_id, constraint_id)


@router.patch("/{constraint_id}", response_model=ConstraintRead)
async def update_constraint(
    pipeline_id: UUID,
    constraint_id: UUID,
    body: ConstraintUpdate,
    db: AsyncSession = Depends(get_db),
) -> Constraint:
    constraint = await _get_constraint(db, pipeline_id, constraint_id)
    updates = body.model_dump(exclude_unset=True)
    if "name" in updates:
        constraint.name = updates["name"]
    if "description" in updates:
        constraint.description = updates["description"]
    if "task_ids" in updates:
        constraint.task_ids = [str(tid) for tid in updates["task_ids"]]
    await db.flush()
    await db.refresh(constraint)
    return constraint


@router.delete("/{constraint_id}", status_code=204)
async def delete_constraint(
    pipeline_id: UUID, constraint_id: UUID, db: AsyncSession = Depends(get_db)
) -> None:
    constraint = await _get_constraint(db, pipeline_id, constraint_id)
    await db.delete(constraint)


@router.post("/validate", response_model=ConstraintValidationResult)
async def validate_constraints(
    pipeline_id: UUID, db: AsyncSession = Depends(get_db)
) -> ConstraintValidationResult:
    pipeline = await db.get(Pipeline, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    tasks_result = await db.execute(select(Task).where(Task.pipeline_id == pipeline_id))
    constraints_result = await db.execute(select(Constraint).where(Constraint.pipeline_id == pipeline_id))
    tasks = list(tasks_result.scalars().all())
    constraints = list(constraints_result.scalars().all())
    result = await validator.validate_pipeline(tasks, constraints)
    return ConstraintValidationResult(**result)
