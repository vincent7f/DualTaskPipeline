export interface PayloadRow {
  id: string;
  key: string;
  value: string;
}

function formatValue(value: unknown): string {
  if (value === null) return "null";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}

function parseValue(raw: string): unknown {
  const trimmed = raw.trim();
  if (trimmed === "") return "";
  if (trimmed === "true") return true;
  if (trimmed === "false") return false;
  if (trimmed === "null") return null;
  try {
    return JSON.parse(trimmed);
  } catch {
    return raw;
  }
}

export function payloadToRows(payload: Record<string, unknown>): PayloadRow[] {
  return Object.entries(payload).map(([key, value]) => ({
    id: crypto.randomUUID(),
    key,
    value: formatValue(value),
  }));
}

export function rowsToPayload(rows: PayloadRow[]): {
  payload: Record<string, unknown> | null;
  error?: string;
} {
  const payload: Record<string, unknown> = {};
  const seen = new Set<string>();

  for (const row of rows) {
    const key = row.key.trim();
    if (!key) continue;
    if (seen.has(key)) {
      return { payload: null, error: `重复的 key: ${key}` };
    }
    seen.add(key);
    payload[key] = parseValue(row.value);
  }

  return { payload };
}

interface PayloadEditorProps {
  rows: PayloadRow[];
  onRowsChange: (rows: PayloadRow[]) => void;
}

export function PayloadEditor({ rows, onRowsChange }: PayloadEditorProps) {
  const addRow = () => {
    onRowsChange([...rows, { id: crypto.randomUUID(), key: "", value: "" }]);
  };

  const updateRow = (id: string, field: "key" | "value", text: string) => {
    onRowsChange(rows.map((row) => (row.id === id ? { ...row, [field]: text } : row)));
  };

  const removeRow = (id: string) => {
    onRowsChange(rows.filter((row) => row.id !== id));
  };

  return (
    <div className="payload-editor">
      <div className="payload-header">
        <span>Key</span>
        <span>Value</span>
        <span />
      </div>
      {rows.length === 0 ? (
        <div className="payload-empty">暂无字段，点击下方按钮添加</div>
      ) : (
        rows.map((row) => (
          <div key={row.id} className="payload-row">
            <input
              type="text"
              placeholder="key"
              value={row.key}
              onChange={(e) => updateRow(row.id, "key", e.target.value)}
            />
            <input
              type="text"
              placeholder="value"
              value={row.value}
              onChange={(e) => updateRow(row.id, "value", e.target.value)}
            />
            <button type="button" className="payload-remove" onClick={() => removeRow(row.id)}>
              删除
            </button>
          </div>
        ))
      )}
      <button type="button" className="payload-add" onClick={addRow}>
        添加字段
      </button>
    </div>
  );
}
