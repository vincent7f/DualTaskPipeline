# Task Pipeline — 双向传播系统

通用任务 Pipeline：任务间纵向双向链接、横向约束、变更传播与 AI 修改提案。

## 架构

- **后端**: FastAPI + SQLAlchemy + PostgreSQL + NetworkX + Z3 + Celery + LiteLLM
- **前端**: React + Vite + React Flow + TanStack Query
- **数学模型**: 有向图拓扑、BFS 影响闭包、CSP/SMT 约束校验、事件溯源、JSON Patch 传播

## 快速开始

### 1. 启动基础设施

```bash
cp .env.example .env
docker compose up -d postgres redis
```

### 2. 后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt   # Windows
uvicorn app.main:app --reload --port 8000
```

可选 Celery worker（需 Redis，设置 `USE_CELERY=true`）:

```bash
celery -A app.worker.celery_app worker --loglevel=info
```

### 3. 前端

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173 ，API 通过 `/api` 代理到 8000。

### 4. 测试

```bash
cd backend
pytest tests/ -v
```

## 核心 API

| Method | Path | 说明 |
|--------|------|------|
| POST | `/pipelines/{id}/tasks/{tid}/changes` | 提交变更并触发传播 |
| GET | `/pipelines/{id}/tasks/{tid}/graph` | 上下游子图 |
| GET | `/pipelines/{id}/proposals?status=pending` | 待审 AI 提案 |
| POST | `/proposals/{id}/approve` | 批准提案 |
| POST | `/pipelines/{id}/constraints/validate` | 校验约束 |

OpenAPI 文档: http://localhost:8000/docs

## 约束类型 (MVP)

1. `field_equality` — 字段相等
2. `field_sum` — 字段求和上限
3. `temporal` — 时序约束
4. `status_implication` — 状态蕴含

## AI 传播

- 无 `OPENAI_API_KEY` 时使用启发式传播（开发/测试默认）
- 配置 `OPENAI_API_KEY` 和 `LITELLM_MODEL` 启用 LiteLLM 结构化 JSON Patch 提案

## 验收场景

- **纵向传播**: A→B→C，修改 A.scope，B/C 收到 AI 提案
- **横向约束**: D/E budget 之和 ≤ limit，超限校验失败
- **上游回溯**: 测试任务 blocked，上游开发任务收到提案

## 项目结构

```
task-pipeline/
├── backend/app/          # FastAPI 应用
│   ├── api/              # REST 路由
│   └── core/             # 图、传播、约束、AI
├── frontend/src/         # React UI
├── docker-compose.yml
└── docs/superpowers/specs/
```
