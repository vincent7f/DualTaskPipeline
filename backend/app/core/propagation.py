import json
import uuid
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.ai_propagator import AIPropagator, AIProposalResult
from app.core.constraints import Z3ConstraintValidator
from app.core.events import EventStore
from app.core.graph import GraphService
from app.core.impact import ImpactAnalyzer
from app.core.topology import TopologyService
from app.models import (
    ChangeEvent,
    Constraint,
    EventType,
    PropagationProposal,
    ProposalDirection,
    ProposalStatus,
    Task,
)


class PropagationEngine:
    """Orchestrate impact analysis, AI proposal generation, and constraint checks."""

    def __init__(self) -> None:
        self.event_store = EventStore()
        self.topology = TopologyService()
        self.validator = Z3ConstraintValidator()
        self.ai = AIPropagator()

    async def propagate(
        self,
        db: AsyncSession,
        source_event: ChangeEvent,
        *,
        sync: bool = False,
    ) -> list[PropagationProposal]:
        pipeline_id = source_event.pipeline_id
        graph = await GraphService.from_pipeline(db, pipeline_id)
        constraints = await self._load_constraints(db, pipeline_id)
        tasks = await self._load_tasks(db, pipeline_id)
        task_map = {t.id: t for t in tasks}

        analyzer = ImpactAnalyzer(graph, constraints, max_depth=settings.propagation_max_depth)
        affected = analyzer.closure(source_event.task_id)
        layers = self.topology.order(graph, affected)

        proposals: list[PropagationProposal] = []
        origin_task = task_map.get(source_event.task_id)

        for layer in layers:
            for task_id in layer:
                if task_id == source_event.task_id:
                    continue
                target_task = task_map.get(task_id)
                if not target_task or not origin_task:
                    continue

                direction_str = analyzer.direction_from_origin(source_event.task_id, task_id)
                direction = ProposalDirection(direction_str)

                ai_result = await self.ai.generate(
                    source_change={
                        "task_id": str(source_event.task_id),
                        "task_title": origin_task.title,
                        "patch": source_event.patch,
                    },
                    target_task={
                        "id": str(target_task.id),
                        "title": target_task.title,
                        "status": target_task.status.value,
                        "payload": target_task.payload,
                    },
                    direction=direction_str,
                    edge_context=graph.edge_metadata(source_event.task_id, task_id),
                    constraints=[self._constraint_summary(c) for c in constraints if task_id in c.task_ids],
                )

                if ai_result.confidence < settings.ai_confidence_threshold:
                    continue

                constraint_check = self.validator.validate_with_patch(
                    tasks, constraints, target_task.id, ai_result.proposed_patch
                )

                proposal = PropagationProposal(
                    pipeline_id=pipeline_id,
                    source_event_id=source_event.id,
                    target_task_id=target_task.id,
                    direction=direction,
                    proposed_patch=ai_result.proposed_patch,
                    rationale=ai_result.rationale,
                    confidence=ai_result.confidence,
                    status=ProposalStatus.PENDING,
                    constraint_check=constraint_check,
                )
                db.add(proposal)
                proposals.append(proposal)

        await db.flush()
        return proposals

    async def approve_proposal(
        self, db: AsyncSession, proposal: PropagationProposal, actor: str = "user"
    ) -> ChangeEvent:
        if proposal.status != ProposalStatus.PENDING:
            raise ValueError("Proposal is not pending")

        if not proposal.constraint_check.get("valid", True):
            raise ValueError("Cannot approve proposal with constraint violations")

        task_result = await db.execute(select(Task).where(Task.id == proposal.target_task_id))
        task = task_result.scalar_one()

        event = await self.event_store.apply_patch_to_task(
            db,
            task,
            proposal.proposed_patch,
            pipeline_id=proposal.pipeline_id,
            event_type=EventType.PROPOSAL_APPLIED,
            actor=actor,
            caused_by_event_id=proposal.source_event_id,
        )
        proposal.status = ProposalStatus.APPROVED
        await db.flush()
        return event

    async def reject_proposal(self, proposal: PropagationProposal) -> None:
        if proposal.status != ProposalStatus.PENDING:
            raise ValueError("Proposal is not pending")
        proposal.status = ProposalStatus.REJECTED

    @staticmethod
    async def _load_constraints(db: AsyncSession, pipeline_id: uuid.UUID) -> list[Constraint]:
        result = await db.execute(select(Constraint).where(Constraint.pipeline_id == pipeline_id))
        return list(result.scalars().all())

    @staticmethod
    async def _load_tasks(db: AsyncSession, pipeline_id: uuid.UUID) -> list[Task]:
        result = await db.execute(select(Task).where(Task.pipeline_id == pipeline_id))
        return list(result.scalars().all())

    @staticmethod
    def _constraint_summary(constraint: Constraint) -> dict[str, Any]:
        return {
            "name": constraint.name,
            "type": constraint.constraint_type.value,
            "definition": constraint.definition,
        }
