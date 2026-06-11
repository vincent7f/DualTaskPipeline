import { useState } from "react";
import type { Constraint, ConstraintType, Task } from "../../api/client";

interface ConstraintEditorProps {
  tasks: Task[];
  constraints: Constraint[];
  onCreate: (body: {
    name: string;
    constraint_type: ConstraintType;
    definition: Record<string, unknown>;
    task_ids: string[];
  }) => void;
  onValidate: () => void;
  validation: { valid: boolean; violations: Array<Record<string, unknown>> } | null;
}

export function ConstraintEditor({
  tasks,
  constraints,
  onCreate,
  onValidate,
  validation,
}: ConstraintEditorProps) {
  const [name, setName] = useState("Budget cap");
  const [type, setType] = useState<ConstraintType>("field_sum");
  const [selected, setSelected] = useState<string[]>([]);
  const [limit, setLimit] = useState("100000");

  const toggle = (id: string) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const create = () => {
    if (selected.length < 2 && type !== "field_sum") {
      alert("至少选择两个任务");
      return;
    }
    onCreate({
      name,
      constraint_type: type,
      definition: type === "field_sum" ? { field: "budget", limit: Number(limit) } : {},
      task_ids: selected,
    });
  };

  return (
    <div className="panel">
      <h3>横向约束</h3>
      <label>
        名称
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        类型
        <select value={type} onChange={(e) => setType(e.target.value as ConstraintType)}>
          <option value="field_sum">field_sum</option>
          <option value="field_equality">field_equality</option>
          <option value="temporal">temporal</option>
          <option value="status_implication">status_implication</option>
        </select>
      </label>
      {type === "field_sum" && (
        <label>
          Limit
          <input value={limit} onChange={(e) => setLimit(e.target.value)} />
        </label>
      )}
      <div className="task-picks">
        {tasks.map((t) => (
          <label key={t.id}>
            <input
              type="checkbox"
              checked={selected.includes(t.id)}
              onChange={() => toggle(t.id)}
            />
            {t.title}
          </label>
        ))}
      </div>
      <div className="row">
        <button onClick={create}>添加约束</button>
        <button onClick={onValidate}>校验</button>
      </div>
      <ul className="constraint-list">
        {constraints.map((c) => (
          <li key={c.id}>
            {c.name} ({c.constraint_type})
          </li>
        ))}
      </ul>
      {validation && (
        <div className={validation.valid ? "ok" : "err"}>
          {validation.valid ? "约束满足" : `违反 ${validation.violations.length} 项`}
        </div>
      )}
    </div>
  );
}
