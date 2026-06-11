import uuid
from collections import deque

import networkx as nx

from app.core.graph import GraphService
from app.models import Constraint


class ImpactAnalyzer:
    """Compute affected task closure via BFS on graph + constraint links."""

    def __init__(self, graph: GraphService, constraints: list[Constraint], max_depth: int = 5) -> None:
        self.graph = graph
        self.constraints = constraints
        self.max_depth = max_depth
        self._constraint_map = self._build_constraint_map(constraints)

    @staticmethod
    def _build_constraint_map(constraints: list[Constraint]) -> dict[uuid.UUID, set[uuid.UUID]]:
        mapping: dict[uuid.UUID, set[uuid.UUID]] = {}
        for constraint in constraints:
            for task_id in constraint.task_ids:
                key = uuid.UUID(str(task_id))
                linked = {uuid.UUID(str(tid)) for tid in constraint.task_ids if str(tid) != str(task_id)}
                mapping.setdefault(key, set()).update(linked)
        return mapping

    def closure(self, origin_task_id: uuid.UUID) -> set[uuid.UUID]:
        affected: set[uuid.UUID] = set()
        queue: deque[tuple[uuid.UUID, int]] = deque([(origin_task_id, 0)])
        seen = {origin_task_id}

        while queue:
            current, depth = queue.popleft()
            if depth >= self.max_depth:
                continue

            neighbors = (
                self.graph.upstream(current, depth=1)
                | self.graph.downstream(current, depth=1)
                | self._constraint_map.get(current, set())
            )
            for neighbor in neighbors:
                if neighbor not in seen:
                    seen.add(neighbor)
                    affected.add(neighbor)
                    queue.append((neighbor, depth + 1))

        return affected

    def direction_from_origin(self, origin: uuid.UUID, target: uuid.UUID) -> str:
        if target in self.graph.downstream(origin, depth=self.max_depth):
            return "downstream"
        if target in self.graph.upstream(origin, depth=self.max_depth):
            return "upstream"
        if target in self._constraint_map.get(origin, set()):
            return "constraint"
        return "constraint"
