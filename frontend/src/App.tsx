import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { api, type Pipeline, type Task } from "./api/client";
import { ConstraintEditor } from "./components/ConstraintEditor";
import { PipelineCanvas } from "./components/PipelineCanvas";
import { ProposalReview } from "./components/ProposalReview";
import { TaskPanel } from "./components/TaskPanel";
import "./styles.css";

const queryClient = new QueryClient();

function AppShell() {
  const qc = useQueryClient();
  const [pipelineId, setPipelineId] = useState<string | null>(null);
  const [selectedTask, setSelectedTask] = useState<Task | null>(null);
  const [highlights, setHighlights] = useState<
    Record<string, "upstream" | "downstream" | "constraint">
  >({});

  const pipelinesQuery = useQuery({
    queryKey: ["pipelines"],
    queryFn: api.listPipelines,
  });

  const tasksQuery = useQuery({
    queryKey: ["tasks", pipelineId],
    queryFn: () => api.listTasks(pipelineId!),
    enabled: !!pipelineId,
  });

  const edgesQuery = useQuery({
    queryKey: ["edges", pipelineId],
    queryFn: () => api.listEdges(pipelineId!),
    enabled: !!pipelineId,
  });

  const constraintsQuery = useQuery({
    queryKey: ["constraints", pipelineId],
    queryFn: () => api.listConstraints(pipelineId!),
    enabled: !!pipelineId,
  });

  const proposalsQuery = useQuery({
    queryKey: ["proposals", pipelineId],
    queryFn: () => api.listProposals(pipelineId!),
    enabled: !!pipelineId,
    refetchInterval: 5000,
  });

  const [validation, setValidation] = useState<{
    valid: boolean;
    violations: Array<Record<string, unknown>>;
  } | null>(null);

  const createPipeline = useMutation({
    mutationFn: () => api.createPipeline({ name: `Pipeline ${Date.now()}` }),
    onSuccess: (p) => {
      qc.invalidateQueries({ queryKey: ["pipelines"] });
      setPipelineId(p.id);
    },
  });

  const createTask = useMutation({
    mutationFn: () =>
      api.createTask(pipelineId!, {
        title: `Task ${(tasksQuery.data?.length ?? 0) + 1}`,
        position_x: 100 + (tasksQuery.data?.length ?? 0) * 180,
        position_y: 100,
        payload: {},
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tasks", pipelineId] }),
  });

  const updateTask = useMutation({
    mutationFn: ({
      taskId,
      body,
    }: {
      taskId: string;
      body: Partial<Task>;
    }) => api.updateTask(pipelineId!, taskId, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tasks", pipelineId] }),
  });

  const submitChange = useMutation({
    mutationFn: ({ taskId, patch }: { taskId: string; patch: Array<Record<string, unknown>> }) =>
      api.submitChange(pipelineId!, taskId, patch),
    onSuccess: (proposals) => {
      qc.invalidateQueries({ queryKey: ["proposals", pipelineId] });
      qc.invalidateQueries({ queryKey: ["tasks", pipelineId] });
      const hl: Record<string, "upstream" | "downstream" | "constraint"> = {};
      for (const p of proposals) {
        hl[p.target_task_id] = p.direction === "upstream" ? "upstream" : p.direction === "constraint" ? "constraint" : "downstream";
      }
      setHighlights(hl);
    },
  });

  const createEdge = useMutation({
    mutationFn: ({ sourceId, targetId }: { sourceId: string; targetId: string }) =>
      api.createEdge(pipelineId!, { source_id: sourceId, target_id: targetId }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["edges", pipelineId] }),
  });

  const createConstraint = useMutation({
    mutationFn: (body: Parameters<typeof api.createConstraint>[1]) =>
      api.createConstraint(pipelineId!, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["constraints", pipelineId] }),
  });

  const approveProposal = useMutation({
    mutationFn: (id: string) => api.approveProposal(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["proposals", pipelineId] });
      qc.invalidateQueries({ queryKey: ["tasks", pipelineId] });
    },
  });

  const rejectProposal = useMutation({
    mutationFn: (id: string) => api.rejectProposal(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["proposals", pipelineId] }),
  });

  const currentPipeline: Pipeline | undefined = useMemo(
    () => pipelinesQuery.data?.find((p) => p.id === pipelineId),
    [pipelinesQuery.data, pipelineId]
  );

  useEffect(() => {
    if (!selectedTask || !tasksQuery.data) return;
    const updated = tasksQuery.data.find((t) => t.id === selectedTask.id);
    if (updated && updated !== selectedTask) {
      setSelectedTask(updated);
    }
  }, [tasksQuery.data, selectedTask]);

  return (
    <div className="app">
      <header>
        <h1>Task Pipeline</h1>
        <div className="toolbar">
          <button onClick={() => createPipeline.mutate()}>新建 Pipeline</button>
          <select
            value={pipelineId ?? ""}
            onChange={(e) => {
              setPipelineId(e.target.value || null);
              setSelectedTask(null);
              setHighlights({});
            }}
          >
            <option value="">选择 Pipeline</option>
            {pipelinesQuery.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          {pipelineId && <button onClick={() => createTask.mutate()}>添加任务</button>}
        </div>
        {currentPipeline && <span className="subtitle">{currentPipeline.name}</span>}
      </header>

      <main>
        <section className="center">
          {pipelineId ? (
            <PipelineCanvas
              tasks={tasksQuery.data ?? []}
              edges={edgesQuery.data ?? []}
              selectedTaskId={selectedTask?.id ?? null}
              highlights={highlights}
              onSelectTask={setSelectedTask}
              onConnect={(sourceId, targetId) =>
                createEdge.mutate({ sourceId, targetId })
              }
              onNodeDragStop={(taskId, x, y) =>
                updateTask.mutate({ taskId, body: { position_x: x, position_y: y } })
              }
            />
          ) : (
            <div className="empty-state">创建或选择一个 Pipeline 开始</div>
          )}
        </section>
        <aside className="sidebar">
          <TaskPanel
            task={selectedTask}
            onSave={(taskId, title, payload, status) =>
              updateTask.mutate({ taskId, body: { title, payload, status } })
            }
            onSubmitChange={(taskId, patch) => submitChange.mutate({ taskId, patch })}
          />
          {pipelineId && (
            <>
              <ConstraintEditor
                tasks={tasksQuery.data ?? []}
                constraints={constraintsQuery.data ?? []}
                onCreate={(body) => createConstraint.mutate(body)}
                onValidate={async () => {
                  const result = await api.validateConstraints(pipelineId);
                  setValidation(result);
                }}
                validation={validation}
              />
              <ProposalReview
                proposals={proposalsQuery.data ?? []}
                tasks={tasksQuery.data ?? []}
                onApprove={(id) => approveProposal.mutate(id)}
                onReject={(id) => rejectProposal.mutate(id)}
              />
            </>
          )}
        </aside>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppShell />
    </QueryClientProvider>
  );
}
