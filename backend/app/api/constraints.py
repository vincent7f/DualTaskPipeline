from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constraints import Z3ConstraintValidator
from app.database import get_db
from app.models import Constraint, Pipeline, Task
from app.schemas import ConstraintCreate, ConstraintRead, ConstraintValidationResult

router = APIRouter(prefix="/pipelines/{pipeline_id}/constraints", tags=["constraints"])
validator = Z3ConstraintValidator()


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
        constraint_type=body.constraint_type,
        definition=body.definition,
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
    result = await db.execute(select(Constraint).where(Constraint.pipeline_id == pipeline_id))
    return list(result.scalars().all())


@router.delete("/{constraint_id}", status_code=204)
async def delete_constraint(
    pipeline_id: UUID, constraint_id: UUID, db: AsyncSession = Depends(get_db)
) -> None:
    constraint = await db.get(Constraint, constraint_id)
    if not constraint or constraint.pipeline_id != pipeline_id:
        raise HTTPException(status_code=404, detail="Constraint not found")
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
    result = validator.validate_pipeline(tasks, constraints)
    return ConstraintValidationResult(**result)
