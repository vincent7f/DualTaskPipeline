import { useEffect, useMemo, useState } from "react";
import type { Constraint, Task } from "../../api/client";
import { PayloadEditor, payloadToRows, rowsToPayload, type PayloadRow } from "../PayloadEditor";

interface TaskPanelProps {
  task: Task | null;
  tasks: Task[];
  constraints: Constraint[];
  onSelectConstraint?: (constraint: Constraint) => void;
  onSave: (
    taskId: string,
    title: string,
    payload: Record<string, unknown>,
    status: Task["status"]
  ) => void;
  onSubmitChange: (taskId: string, patch: Array<Record<string, unknown>>) => void;
}

export function TaskPanel({
  task,
  tasks,
  constraints,
  onSelectConstraint,
  onSave,
  onSubmitChange,
}: TaskPanelProps) {
  const [title, setTitle] = useState("");
  const [payloadRows, setPayloadRows] = useState<PayloadRow[]>([]);
  const [status, setStatus] = useState<Task["status"]>("todo");

  useEffect(() => {
    if (task) {
      setTitle(task.title);
      setPayloadRows(payloadToRows(task.payload));
      setStatus(task.status);
    }
  }, [task]);

  const taskMap = useMemo(() => Object.fromEntries(tasks.map((t) => [t.id, t])), [tasks]);

  const linkedConstraints = useMemo(() => {
    if (!task) return [];
    return constraints.filter((c) => c.task_ids.includes(task.id));
  }, [task, constraints]);

  if (!task) {
    return <div className="panel empty">选择任务节点进行编辑</div>;
  }

  const resolvePayload = () => {
    const result = rowsToPayload(payloadRows);
    if (result.error) {
      alert(result.error);
      return null;
    }
    return result.payload!;
  };

  const apply = () => {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      alert("任务名称不能为空");
      return;
    }
    const nextPayload = resolvePayload();
    if (!nextPayload) return;
    onSave(task.id, trimmedTitle, nextPayload, status);
  };

  const propagate = () => {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      alert("任务名称不能为空");
      return;
    }
    const nextPayload = resolvePayload();
    if (!nextPayload) return;

    const patch: Array<Record<string, unknown>> = [];
    if (trimmedTitle !== task.title) {
      patch.push({ op: "replace", path: "/title", value: trimmedTitle });
    }
    if (status !== task.status) {
      patch.push({ op: "replace", path: "/status", value: status });
    }
    if (JSON.stringify(nextPayload) !== JSON.stringify(task.payload)) {
      patch.push({ op: "replace", path: "/payload", value: nextPayload });
    }
    if (patch.length === 0) return;
    onSubmitChange(task.id, patch);
  };

  return (
    <div className="panel">
      <label>
        任务名称
        <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label>
        Status
        <select value={status} onChange={(e) => setStatus(e.target.value as Task["status"])}>
          <option value="todo">todo</option>
          <option value="in_progress">in_progress</option>
          <option value="done">done</option>
          <option value="blocked">blocked</option>
        </select>
      </label>
      <div className="payload-section">
        <span className="payload-label">Payload</span>
        <PayloadEditor rows={payloadRows} onRowsChange={setPayloadRows} />
      </div>
      <div className="task-constraints-section">
        <span className="payload-label">横向约束</span>
        {linkedConstraints.length === 0 ? (
          <div className="task-constraints-empty">暂无关联约束</div>
        ) : (
          <ul className="task-constraint-list">
            {linkedConstraints.map((c) => {
              const relatedTasks = c.task_ids
                .filter((id) => id !== task.id)
                .map((id) => taskMap[id]?.title ?? id);
              return (
                <li
                  key={c.id}
                  className={onSelectConstraint ? "clickable" : undefined}
                  onClick={onSelectConstraint ? () => onSelectConstraint(c) : undefined}
                >
                  <strong>{c.name}</strong>
                  <div className="constraint-desc">{c.description}</div>
                  {relatedTasks.length > 0 && (
                    <div className="task-constraint-related">
                      关联任务: {relatedTasks.join("、")}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>
      <div className="row">
        <button onClick={apply}>保存</button>
        <button className="primary" onClick={propagate}>
          提交变更并传播
        </button>
      </div>
    </div>
  );
}
