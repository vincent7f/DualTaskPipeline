import { useEffect, useState } from "react";
import type { Task } from "../../api/client";

interface TaskPanelProps {
  task: Task | null;
  onSave: (
    taskId: string,
    title: string,
    payload: Record<string, unknown>,
    status: Task["status"]
  ) => void;
  onSubmitChange: (taskId: string, patch: Array<Record<string, unknown>>) => void;
}

export function TaskPanel({ task, onSave, onSubmitChange }: TaskPanelProps) {
  const [title, setTitle] = useState("");
  const [payloadJson, setPayloadJson] = useState("{}");
  const [status, setStatus] = useState<Task["status"]>("todo");

  useEffect(() => {
    if (task) {
      setTitle(task.title);
      setPayloadJson(JSON.stringify(task.payload, null, 2));
      setStatus(task.status);
    }
  }, [task]);

  if (!task) {
    return <div className="panel empty">选择任务节点进行编辑</div>;
  }

  const apply = () => {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      alert("任务名称不能为空");
      return;
    }
    try {
      const payload = JSON.parse(payloadJson) as Record<string, unknown>;
      onSave(task.id, trimmedTitle, payload, status);
    } catch {
      alert("Payload JSON 格式无效");
    }
  };

  const propagate = () => {
    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      alert("任务名称不能为空");
      return;
    }
    try {
      const payload = JSON.parse(payloadJson) as Record<string, unknown>;
      const patch: Array<Record<string, unknown>> = [];
      if (trimmedTitle !== task.title) {
        patch.push({ op: "replace", path: "/title", value: trimmedTitle });
      }
      if (status !== task.status) {
        patch.push({ op: "replace", path: "/status", value: status });
      }
      if (JSON.stringify(payload) !== JSON.stringify(task.payload)) {
        patch.push({ op: "replace", path: "/payload", value: payload });
      }
      if (patch.length === 0) return;
      onSubmitChange(task.id, patch);
    } catch {
      alert("Payload JSON 格式无效");
    }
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
      <label>
        Payload (JSON)
        <textarea
          rows={12}
          value={payloadJson}
          onChange={(e) => setPayloadJson(e.target.value)}
        />
      </label>
      <div className="row">
        <button onClick={apply}>保存</button>
        <button className="primary" onClick={propagate}>
          提交变更并传播
        </button>
      </div>
    </div>
  );
}
