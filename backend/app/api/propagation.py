from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.propagation import PropagationEngine
from app.database import get_db
from app.models import PropagationProposal, ProposalStatus
from app.schemas import ProposalDecision, PropagationProposalRead

router = APIRouter(tags=["propagation"])
engine = PropagationEngine()


@router.get("/pipelines/{pipeline_id}/proposals", response_model=list[PropagationProposalRead])
async def list_proposals(
    pipeline_id: UUID,
    status: ProposalStatus | None = Query(default=ProposalStatus.PENDING),
    db: AsyncSession = Depends(get_db),
) -> list[PropagationProposal]:
    query = select(PropagationProposal).where(PropagationProposal.pipeline_id == pipeline_id)
    if status:
        query = query.where(PropagationProposal.status == status)
    result = await db.execute(query.order_by(PropagationProposal.created_at.desc()))
    return list(result.scalars().all())


@router.get("/proposals/{proposal_id}", response_model=PropagationProposalRead)
async def get_proposal(proposal_id: UUID, db: AsyncSession = Depends(get_db)) -> PropagationProposal:
    proposal = await db.get(PropagationProposal, proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return proposal


@router.post("/proposals/{proposal_id}/approve", response_model=PropagationProposalRead)
async def approve_proposal(
    proposal_id: UUID, body: ProposalDecision, db: AsyncSession = Depends(get_db)
) -> PropagationProposal:
    proposal = await db.get(PropagationProposal, proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    try:
        await engine.approve_proposal(db, proposal, actor=body.actor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.refresh(proposal)
    return proposal


@router.post("/proposals/{proposal_id}/reject", response_model=PropagationProposalRead)
async def reject_proposal(
    proposal_id: UUID, body: ProposalDecision, db: AsyncSession = Depends(get_db)
) -> PropagationProposal:
    proposal = await db.get(PropagationProposal, proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    try:
        await engine.reject_proposal(proposal)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await db.refresh(proposal)
    return proposal
