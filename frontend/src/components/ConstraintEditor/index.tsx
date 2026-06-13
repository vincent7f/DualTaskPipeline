import { useEffect, useState } from "react";
import type { Constraint, Task } from "../../api/client";

interface ConstraintEditorProps {
  tasks: Task[];
  constraints: Constraint[];
  selectedConstraint: Constraint | null;
  isCreating: boolean;
  onSelect: (constraint: Constraint | null) => void;
  onStartCreate: () => void;
  onSave: (body: { name: string; description: string; task_ids: string[] }) => void;
  onUpdate: (
    constraintId: string,
    body: { name: string; description: string; task_ids: string[] }
  ) => void;
  onDelete: (constraintId: string) => void;
  onValidate: () => void;
  validation: { valid: boolean; violations: Array<Record<string, unknown>> } | null;
}

export function ConstraintEditor({
  tasks,
  constraints,
  selectedConstraint,
  isCreating,
  onSelect,
  onStartCreate,
  onSave,
  onUpdate,
  onDelete,
  onValidate,
  validation,
}: ConstraintEditorProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  useEffect(() => {
    if (isCreating) {
      setName("新约束");
      setDescription("");
      setSelected([]);
      return;
    }
    if (selectedConstraint) {
      setName(selectedConstraint.name);
      setDescription(selectedConstraint.description);
      setSelected(selectedConstraint.task_ids);
    }
  }, [selectedConstraint, isCreating]);

  const toggle = (id: string) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const save = () => {
    if (!name.trim()) {
      alert("约束名称不能为空");
      return;
    }
    if (!description.trim()) {
      alert("请填写约束描述");
      return;
    }
    if (selected.length === 0) {
      alert("至少选择一个关联任务");
      return;
    }
    const body = {
      name: name.trim(),
      description: description.trim(),
      task_ids: selected,
    };
    if (isCreating) {
      onSave(body);
    } else if (selectedConstraint) {
      onUpdate(selectedConstraint.id, body);
    }
  };

  const remove = () => {
    if (!selectedConstraint || isCreating) return;
    if (!confirm(`确定删除约束「${selectedConstraint.name}」？`)) return;
    onDelete(selectedConstraint.id);
  };

  const editing = isCreating || selectedConstraint !== null;

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>横向约束</h3>
        <button type="button" onClick={onStartCreate}>
          新建
        </button>
      </div>
      <p className="hint">用自然语言描述约束规则，AI 会在校验和传播时自动执行。</p>

      <ul className="constraint-list selectable">
        {constraints.length === 0 ? (
          <li className="constraint-empty">暂无约束</li>
        ) : (
          constraints.map((c) => (
            <li
              key={c.id}
              className={selectedConstraint?.id === c.id && !isCreating ? "selected" : ""}
              onClick={() => onSelect(c)}
            >
              <strong>{c.name}</strong>
              <div className="constraint-desc">{c.description}</div>
            </li>
          ))
        )}
      </ul>

      {!editing ? (
        <div className="panel empty compact">选择约束进行编辑，或点击「新建」</div>
      ) : (
        <>
          <label>
            名称
            <input type="text" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label>
            约束描述
            <textarea
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="例如：所有关联任务的 scope 字段必须相同"
            />
          </label>
          <div className="task-picks">
            <span className="payload-label">关联任务</span>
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
            <button type="button" onClick={save}>{isCreating ? "创建" : "保存"}</button>
            {!isCreating && selectedConstraint && (
              <button type="button" className="danger" onClick={remove}>
                删除
              </button>
            )}
            <button type="button" onClick={onValidate}>AI 校验</button>
          </div>
        </>
      )}

      {validation && (
        <div className={validation.valid ? "ok" : "err"}>
          {validation.valid ? "约束满足" : `违反 ${validation.violations.length} 项`}
          {!validation.valid &&
            validation.violations.map((v, i) => (
              <div key={i} className="violation-msg">
                {String(v.message ?? JSON.stringify(v))}
              </div>
            ))}
        </div>
      )}
    </div>
  );
}
