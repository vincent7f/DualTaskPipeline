import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useCallback, useEffect, useMemo } from "react";
import type { Task, TaskEdge } from "../../api/client";
import { TaskNode, type TaskNodeData } from "./TaskNode";

const nodeTypes = { taskNode: TaskNode };

interface PipelineCanvasProps {
  tasks: Task[];
  edges: TaskEdge[];
  selectedTaskId: string | null;
  highlights: Record<string, "upstream" | "downstream" | "constraint">;
  onSelectTask: (task: Task) => void;
  onConnect: (sourceId: string, targetId: string) => void;
  onNodeDragStop: (taskId: string, x: number, y: number) => void;
}

export function PipelineCanvas({
  tasks,
  edges,
  selectedTaskId,
  highlights,
  onSelectTask,
  onConnect,
  onNodeDragStop,
}: PipelineCanvasProps) {
  const initialNodes: Node[] = useMemo(
    () =>
      tasks.map((task) => ({
        id: task.id,
        type: "taskNode",
        position: { x: task.position_x, y: task.position_y },
        data: {
          task,
          highlight: highlights[task.id] ?? (selectedTaskId === task.id ? "downstream" : null),
          onSelect: onSelectTask,
        } satisfies TaskNodeData,
      })),
    [tasks, highlights, selectedTaskId, onSelectTask]
  );

  const initialEdges: Edge[] = useMemo(
    () =>
      edges.map((edge) => ({
        id: edge.id,
        source: edge.source_id,
        target: edge.target_id,
        animated: edge.edge_type === "feeds",
        label: edge.edge_type,
      })),
    [edges]
  );

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [flowEdges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  const handleConnect = useCallback(
    (connection: Connection) => {
      if (connection.source && connection.target) {
        onConnect(connection.source, connection.target);
      }
      setEdges((eds) => addEdge({ ...connection, animated: true }, eds));
    },
    [onConnect, setEdges]
  );

  return (
    <div className="canvas-wrap">
      <ReactFlow
        nodes={nodes}
        edges={flowEdges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={handleConnect}
        nodeTypes={nodeTypes}
        fitView
        onNodeDragStop={(_, node) => onNodeDragStop(node.id, node.position.x, node.position.y)}
      >
        <Background />
        <MiniMap />
        <Controls />
      </ReactFlow>
    </div>
  );
}
