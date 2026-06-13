const API_BASE = "/api";

export type TaskStatus = "todo" | "in_progress" | "done" | "blocked";
export type EdgeType = "feeds" | "blocks" | "relates";
export type ProposalStatus = "pending" | "approved" | "rejected";

export interface Pipeline {
  id: string;
  name: string;
  description: string | null;
  task_schema: Record<string, unknown>;
}

export interface Task {
  id: string;
  pipeline_id: string;
  title: string;
  task_type: string;
  status: TaskStatus;
  payload: Record<string, unknown>;
  version: number;
  position_x: number;
  position_y: number;
}

export interface TaskEdge {
  id: string;
  pipeline_id: string;
  source_id: string;
  target_id: string;
  edge_type: EdgeType;
  metadata: Record<string, unknown>;
}

export interface Constraint {
  id: string;
  pipeline_id: string;
  name: string;
  description: string;
  task_ids: string[];
}

export interface PropagationProposal {
  id: string;
  pipeline_id: string;
  source_event_id: string;
  target_task_id: string;
  direction: "upstream" | "downstream" | "constraint";
  proposed_patch: Array<Record<string, unknown>>;
  rationale: string;
  confidence: number;
  status: ProposalStatus;
  constraint_check: { valid: boolean; violations?: Array<Record<string, unknown>> };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  listPipelines: () => request<Pipeline[]>("/pipelines"),
  createPipeline: (body: { name: string; description?: string }) =>
    request<Pipeline>("/pipelines", { method: "POST", body: JSON.stringify(body) }),
  listTasks: (pipelineId: string) => request<Task[]>(`/pipelines/${pipelineId}/tasks`),
  createTask: (pipelineId: string, body: Partial<Task>) =>
    request<Task>(`/pipelines/${pipelineId}/tasks`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateTask: (pipelineId: string, taskId: string, body: Partial<Task>) =>
    request<Task>(`/pipelines/${pipelineId}/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  submitChange: (pipelineId: string, taskId: string, patch: Array<Record<string, unknown>>) =>
    request<PropagationProposal[]>(`/pipelines/${pipelineId}/tasks/${taskId}/changes`, {
      method: "POST",
      body: JSON.stringify({ patch, actor: "ui" }),
    }),
  listEdges: (pipelineId: string) => request<TaskEdge[]>(`/pipelines/${pipelineId}/edges`),
  createEdge: (
    pipelineId: string,
    body: { source_id: string; target_id: string; edge_type?: EdgeType }
  ) =>
    request<TaskEdge>(`/pipelines/${pipelineId}/edges`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listConstraints: (pipelineId: string) =>
    request<Constraint[]>(`/pipelines/${pipelineId}/constraints`),
  getConstraint: (pipelineId: string, constraintId: string) =>
    request<Constraint>(`/pipelines/${pipelineId}/constraints/${constraintId}`),
  createConstraint: (pipelineId: string, body: Omit<Constraint, "id" | "pipeline_id">) =>
    request<Constraint>(`/pipelines/${pipelineId}/constraints`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateConstraint: (
    pipelineId: string,
    constraintId: string,
    body: Partial<Omit<Constraint, "id" | "pipeline_id">>
  ) =>
    request<Constraint>(`/pipelines/${pipelineId}/constraints/${constraintId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteConstraint: (pipelineId: string, constraintId: string) =>
    request<void>(`/pipelines/${pipelineId}/constraints/${constraintId}`, {
      method: "DELETE",
    }),
  validateConstraints: (pipelineId: string) =>
    request<{ valid: boolean; violations: Array<Record<string, unknown>> }>(
      `/pipelines/${pipelineId}/constraints/validate`,
      { method: "POST" }
    ),
  listProposals: (pipelineId: string, status = "pending") =>
    request<PropagationProposal[]>(`/pipelines/${pipelineId}/proposals?status=${status}`),
  approveProposal: (proposalId: string) =>
    request<PropagationProposal>(`/proposals/${proposalId}/approve`, {
      method: "POST",
      body: JSON.stringify({ actor: "ui" }),
    }),
  rejectProposal: (proposalId: string) =>
    request<PropagationProposal>(`/proposals/${proposalId}/reject`, {
      method: "POST",
      body: JSON.stringify({ actor: "ui" }),
    }),
};
