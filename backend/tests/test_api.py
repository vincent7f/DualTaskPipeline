import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_pipeline_crud(client: AsyncClient):
    create_resp = await client.post("/pipelines", json={"name": "Test Pipeline", "description": "demo"})
    assert create_resp.status_code == 201
    pipeline = create_resp.json()
    pipeline_id = pipeline["id"]

    list_resp = await client.get("/pipelines")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    get_resp = await client.get(f"/pipelines/{pipeline_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Test Pipeline"


@pytest.mark.asyncio
async def test_task_edge_graph(client: AsyncClient):
    pipeline = (await client.post("/pipelines", json={"name": "Graph Test"})).json()
    pid = pipeline["id"]

    task_a = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "A", "position_x": 0})).json()
    task_b = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "B", "position_x": 200})).json()
    task_c = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "C", "position_x": 400})).json()

    await client.post(
        f"/pipelines/{pid}/edges",
        json={"source_id": task_a["id"], "target_id": task_b["id"], "edge_type": "feeds"},
    )
    await client.post(
        f"/pipelines/{pid}/edges",
        json={"source_id": task_b["id"], "target_id": task_c["id"], "edge_type": "feeds"},
    )

    graph_resp = await client.get(f"/pipelines/{pid}/tasks/{task_b['id']}/graph")
    assert graph_resp.status_code == 200
    graph = graph_resp.json()
    assert task_a["id"] in graph["upstream_ids"]
    assert task_c["id"] in graph["downstream_ids"]
    assert len(graph["nodes"]) == 3


@pytest.mark.asyncio
async def test_change_propagation_heuristic(client: AsyncClient):
    pipeline = (await client.post("/pipelines", json={"name": "Propagation Test"})).json()
    pid = pipeline["id"]

    task_a = (
        await client.post(
            f"/pipelines/{pid}/tasks",
            json={"title": "Requirements", "payload": {"scope": "v1", "deadline": "2026-07-01"}},
        )
    ).json()
    task_b = (
        await client.post(
            f"/pipelines/{pid}/tasks",
            json={"title": "Design", "payload": {"scope": "v1", "deadline": "2026-07-01"}},
        )
    ).json()

    await client.post(
        f"/pipelines/{pid}/edges",
        json={"source_id": task_a["id"], "target_id": task_b["id"], "edge_type": "feeds"},
    )

    change_resp = await client.post(
        f"/pipelines/{pid}/tasks/{task_a['id']}/changes",
        json={
            "patch": [{"op": "replace", "path": "/payload/scope", "value": "v2 with new feature"}],
            "actor": "test",
        },
    )
    assert change_resp.status_code == 200
    proposals = change_resp.json()
    assert len(proposals) >= 1
    assert proposals[0]["target_task_id"] == task_b["id"]

    proposal_id = proposals[0]["id"]
    approve_resp = await client.post(f"/proposals/{proposal_id}/approve", json={"actor": "test"})
    assert approve_resp.status_code == 200

    updated_b = (await client.get(f"/pipelines/{pid}/tasks/{task_b['id']}")).json()
    assert updated_b["payload"]["scope"] == "v2 with new feature"


@pytest.mark.asyncio
async def test_natural_language_constraint(client: AsyncClient):
    pipeline = (await client.post("/pipelines", json={"name": "Constraint Test"})).json()
    pid = pipeline["id"]

    task_d = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "D", "payload": {"budget": 40000}})).json()
    task_e = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "E", "payload": {"budget": 30000}})).json()

    await client.post(
        f"/pipelines/{pid}/constraints",
        json={
            "name": "Budget cap",
            "description": "所有关联任务的 budget 字段总和不超过 100000",
            "task_ids": [task_d["id"], task_e["id"]],
        },
    )

    validate_resp = await client.post(f"/pipelines/{pid}/constraints/validate")
    assert validate_resp.status_code == 200
    assert validate_resp.json()["valid"] is True

    await client.post(
        f"/pipelines/{pid}/tasks/{task_d['id']}/changes",
        json={"patch": [{"op": "replace", "path": "/payload/budget", "value": 80000}]},
    )

    validate_resp2 = await client.post(f"/pipelines/{pid}/constraints/validate")
    assert validate_resp2.status_code == 200
    result = validate_resp2.json()
    assert result["valid"] is False
    assert len(result["violations"]) >= 1


@pytest.mark.asyncio
async def test_constraint_crud(client: AsyncClient):
    pipeline = (await client.post("/pipelines", json={"name": "Constraint CRUD"})).json()
    pid = pipeline["id"]

    task_a = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "A"})).json()
    task_b = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "B"})).json()

    create_resp = await client.post(
        f"/pipelines/{pid}/constraints",
        json={
            "name": "Scope match",
            "description": "A 和 B 的 scope 字段必须相同",
            "task_ids": [task_a["id"], task_b["id"]],
        },
    )
    assert create_resp.status_code == 201
    constraint = create_resp.json()
    cid = constraint["id"]

    list_resp = await client.get(f"/pipelines/{pid}/constraints")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = await client.get(f"/pipelines/{pid}/constraints/{cid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Scope match"

    patch_resp = await client.patch(
        f"/pipelines/{pid}/constraints/{cid}",
        json={"name": "Scope sync", "description": "scope 字段保持一致"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "Scope sync"

    delete_resp = await client.delete(f"/pipelines/{pid}/constraints/{cid}")
    assert delete_resp.status_code == 204

    list_resp2 = await client.get(f"/pipelines/{pid}/constraints")
    assert list_resp2.json() == []


@pytest.mark.asyncio
async def test_upstream_backtrack(client: AsyncClient):
    pipeline = (await client.post("/pipelines", json={"name": "Upstream Test"})).json()
    pid = pipeline["id"]

    dev = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "Dev", "payload": {"open_issues": 0}})).json()
    test = (await client.post(f"/pipelines/{pid}/tasks", json={"title": "Test", "status": "in_progress"})).json()

    await client.post(
        f"/pipelines/{pid}/edges",
        json={"source_id": dev["id"], "target_id": test["id"], "edge_type": "feeds"},
    )

    proposals_resp = await client.post(
        f"/pipelines/{pid}/tasks/{test['id']}/changes",
        json={"patch": [{"op": "replace", "path": "/status", "value": "blocked"}]},
    )
    proposals = proposals_resp.json()
    upstream_proposals = [p for p in proposals if p["direction"] == "upstream"]
    assert len(upstream_proposals) >= 1
