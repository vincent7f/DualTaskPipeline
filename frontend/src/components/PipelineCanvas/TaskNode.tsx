import { Handle, Position, type NodeProps } from "@xyflow/react";
import type { Task, TaskStatus } from "../api/client";

const statusColors: Record<TaskStatus, string> = {
  todo: "#64748b",
  in_progress: "#2563eb",
  done: "#16a34a",
  blocked: "#dc2626",
};

export interface TaskNodeData {
  task: Task;
  highlight?: "upstream" | "downstream" | "constraint" | null;
  onSelect: (task: Task) => void;
}

export function TaskNode({ data }: NodeProps) {
  const { task, highlight, onSelect } = data as TaskNodeData;
  const border =
    highlight === "upstream"
      ? "#dc2626"
      : highlight === "downstream"
        ? "#2563eb"
        : highlight === "constraint"
          ? "#ca8a04"
          : statusColors[task.status];

  return (
    <div
      className="task-node"
      style={{ borderColor: border }}
      onClick={() => onSelect(task)}
    >
      <Handle type="target" position={Position.Left} />
      <strong>{task.title}</strong>
      <div className="task-meta">{task.status}</div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
