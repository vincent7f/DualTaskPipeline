import uuid
from typing import Any

import networkx as nx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EdgeType, Task, TaskEdge


class GraphService:
    """NetworkX-backed graph for pipeline task topology."""

    def __init__(self) -> None:
        self._graph = nx.DiGraph()
        self._edge_meta: dict[tuple[uuid.UUID, uuid.UUID], dict[str, Any]] = {}

    def clear(self) -> None:
        self._graph.clear()
        self._edge_meta.clear()

    def load_from_edges(self, edges: list[TaskEdge], tasks: list[Task]) -> None:
        self.clear()
        for task in tasks:
            self._graph.add_node(
                task.id,
                title=task.title,
                status=task.status.value,
                task_type=task.task_type,
                position_x=task.position_x,
                position_y=task.position_y,
            )
        for edge in edges:
            if edge.edge_type == EdgeType.RELATES:
                continue
            self._graph.add_edge(edge.source_id, edge.target_id, edge_type=edge.edge_type.value, edge_id=edge.id)
            self._edge_meta[(edge.source_id, edge.target_id)] = {
                "edge_id": edge.id,
                "edge_type": edge.edge_type.value,
                "metadata": edge.metadata_,
            }

    @classmethod
    async def from_pipeline(cls, db: AsyncSession, pipeline_id: uuid.UUID) -> "GraphService":
        tasks_result = await db.execute(select(Task).where(Task.pipeline_id == pipeline_id))
        edges_result = await db.execute(select(TaskEdge).where(TaskEdge.pipeline_id == pipeline_id))
        tasks = list(tasks_result.scalars().all())
        edges = list(edges_result.scalars().all())
        service = cls()
        service.load_from_edges(edges, tasks)
        return service

    def upstream(self, task_id: uuid.UUID, depth: int = 5) -> set[uuid.UUID]:
        return self._bfs(task_id, direction="upstream", depth=depth)

    def downstream(self, task_id: uuid.UUID, depth: int = 5) -> set[uuid.UUID]:
        return self._bfs(task_id, direction="downstream", depth=depth)

    def _bfs(self, task_id: uuid.UUID, direction: str, depth: int) -> set[uuid.UUID]:
        if task_id not in self._graph:
            return set()
        visited: set[uuid.UUID] = set()
        frontier = {task_id}
        for _ in range(depth):
            next_frontier: set[uuid.UUID] = set()
            for node in frontier:
                if direction == "downstream":
                    neighbors = set(self._graph.successors(node))
                else:
                    neighbors = set(self._graph.predecessors(node))
                for neighbor in neighbors:
                    if neighbor not in visited and neighbor != task_id:
                        visited.add(neighbor)
                        next_frontier.add(neighbor)
            frontier = next_frontier
            if not frontier:
                break
        return visited

    def direction_between(self, source_task_id: uuid.UUID, target_task_id: uuid.UUID) -> str | None:
        if self._graph.has_edge(source_task_id, target_task_id):
            return "downstream"
        if self._graph.has_edge(target_task_id, source_task_id):
            return "upstream"
        return None

    def edge_metadata(self, source_id: uuid.UUID, target_id: uuid.UUID) -> dict[str, Any]:
        return self._edge_meta.get((source_id, target_id), self._edge_meta.get((target_id, source_id), {}))

    def subgraph_around(self, task_id: uuid.UUID, depth: int = 3) -> tuple[set[uuid.UUID], list[tuple[uuid.UUID, uuid.UUID, dict]]]:
        nodes = {task_id} | self.upstream(task_id, depth) | self.downstream(task_id, depth)
        edges: list[tuple[uuid.UUID, uuid.UUID, dict]] = []
        for u, v, data in self._graph.edges(data=True):
            if u in nodes and v in nodes:
                meta = self._edge_meta.get((u, v), {})
                edges.append((u, v, {**data, **meta}))
        return nodes, edges

    @property
    def graph(self) -> nx.DiGraph:
        return self._graph
