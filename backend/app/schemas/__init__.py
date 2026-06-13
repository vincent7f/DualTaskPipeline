from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import EdgeType, ProposalDirection, ProposalStatus, TaskStatus


class PipelineCreate(BaseModel):
    name: str
    description: str | None = None
    task_schema: dict = Field(default_factory=dict)


class PipelineUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    task_schema: dict | None = None


class PipelineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    task_schema: dict
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: str
    task_type: str = "generic"
    status: TaskStatus = TaskStatus.TODO
    payload: dict = Field(default_factory=dict)
    position_x: float = 0.0
    position_y: float = 0.0


class TaskUpdate(BaseModel):
    title: str | None = None
    task_type: str | None = None
    status: TaskStatus | None = None
    payload: dict | None = None
    position_x: float | None = None
    position_y: float | None = None
    version: int | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    title: str
    task_type: str
    status: TaskStatus
    payload: dict
    version: int
    position_x: float
    position_y: float
    created_at: datetime
    updated_at: datetime


class TaskEdgeCreate(BaseModel):
    source_id: UUID
    target_id: UUID
    edge_type: EdgeType = EdgeType.FEEDS
    metadata: dict = Field(default_factory=dict)


class TaskEdgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    pipeline_id: UUID
    source_id: UUID
    target_id: UUID
    edge_type: EdgeType
    metadata: dict = Field(default_factory=dict, validation_alias="metadata_")
    created_at: datetime


class ConstraintCreate(BaseModel):
    name: str
    description: str
    task_ids: list[UUID] = Field(default_factory=list)


class ConstraintUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    task_ids: list[UUID] | None = None


class ConstraintRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    name: str
    description: str
    task_ids: list
    created_at: datetime


class TaskChangeRequest(BaseModel):
    patch: list[dict]
    actor: str = "user"


class ChangeEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    task_id: UUID
    event_type: str
    patch: list
    caused_by_event_id: UUID | None
    actor: str
    created_at: datetime


class PropagationProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pipeline_id: UUID
    source_event_id: UUID
    target_task_id: UUID
    direction: ProposalDirection
    proposed_patch: list
    rationale: str
    confidence: float
    status: ProposalStatus
    constraint_check: dict
    created_at: datetime
    updated_at: datetime


class GraphNode(BaseModel):
    id: UUID
    title: str
    status: TaskStatus
    task_type: str
    position_x: float
    position_y: float


class GraphEdge(BaseModel):
    id: UUID
    source_id: UUID
    target_id: UUID
    edge_type: EdgeType


class TaskGraphRead(BaseModel):
    center_task_id: UUID
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    upstream_ids: list[UUID]
    downstream_ids: list[UUID]
    constraint_linked_ids: list[UUID]


class ConstraintValidationResult(BaseModel):
    valid: bool
    violations: list[dict] = Field(default_factory=list)


class ProposalDecision(BaseModel):
    actor: str = "user"
