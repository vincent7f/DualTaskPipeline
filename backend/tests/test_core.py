import uuid

import pytest

from app.core.graph import GraphService
from app.core.impact import ImpactAnalyzer
from app.core.topology import TopologyService
from app.models import Constraint, ConstraintType, EdgeType, Task, TaskEdge, TaskStatus


def _task(tid: uuid.UUID, title: str) -> Task:
    return Task(
        id=tid,
        pipeline_id=uuid.uuid4(),
        title=title,
        status=TaskStatus.TODO,
        payload={},
    )


def _edge(source: uuid.UUID, target: uuid.UUID) -> TaskEdge:
    return TaskEdge(
        id=uuid.uuid4(),
        pipeline_id=uuid.uuid4(),
        source_id=source,
        target_id=target,
        edge_type=EdgeType.FEEDS,
        metadata_={},
    )


def test_graph_upstream_downstream():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    graph = GraphService()
    graph.load_from_edges([_edge(a, b), _edge(b, c)], [_task(a, "A"), _task(b, "B"), _task(c, "C")])

    assert b in graph.downstream(a)
    assert c in graph.downstream(a, depth=2)
    assert a in graph.upstream(c, depth=2)


def test_topology_dag_order():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    graph = GraphService()
    graph.load_from_edges([_edge(a, b), _edge(b, c)], [_task(a, "A"), _task(b, "B"), _task(c, "C")])

    layers = TopologyService().order(graph, {b, c})
    flat = [n for layer in layers for n in layer]
    assert flat.index(b) < flat.index(c)


def test_impact_includes_constraint_linked():
    a, b = uuid.uuid4(), uuid.uuid4()
    graph = GraphService()
    graph.load_from_edges([], [_task(a, "A"), _task(b, "B")])

    constraint = Constraint(
        id=uuid.uuid4(),
        pipeline_id=uuid.uuid4(),
        name="link",
        constraint_type=ConstraintType.FIELD_SUM,
        definition={"field": "budget", "limit": 100},
        task_ids=[str(a), str(b)],
    )
    analyzer = ImpactAnalyzer(graph, [constraint])
    affected = analyzer.closure(a)
    assert b in affected
