# Task Pipeline 系统设计

> 2026-06-11 — 双向任务传播 Pipeline

## 概述

通用项目管理 Pipeline，支持：

- 纵向双向链接（上游/下游）
- 横向约束（CSP/Z3）
- 变更事件溯源
- AI 生成传播提案（JSON Patch）

## 数学模型

| 域 | 模型 | 实现 |
|----|------|------|
| 拓扑 | 有向图 G=(V,E) | NetworkX |
| 传播顺序 | 拓扑排序 / SCC 分层 | NetworkX |
| 影响范围 | BFS + 约束闭包 | ImpactAnalyzer |
| 约束 | CSP / SMT | Z3 + Python 校验 |
| 历史 | Event Sourcing | change_events |
| AI 输出 | Structured JSON Patch | LiteLLM / 启发式 |

## 数据模型

- pipelines, tasks, task_edges, constraints
- change_events, propagation_proposals

## 传播流程

1. 用户提交 JSON Patch → ChangeEvent
2. ImpactAnalyzer 计算影响任务集
3. TopologyService 排序
4. AIPropagator 为每个目标任务生成提案
5. Z3ConstraintValidator 校验
6. 人工 approve/reject → 应用 patch
