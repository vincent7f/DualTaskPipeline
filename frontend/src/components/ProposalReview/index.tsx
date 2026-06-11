import type { PropagationProposal, Task } from "../../api/client";

interface ProposalReviewProps {
  proposals: PropagationProposal[];
  tasks: Task[];
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
}

export function ProposalReview({ proposals, tasks, onApprove, onReject }: ProposalReviewProps) {
  const taskMap = Object.fromEntries(tasks.map((t) => [t.id, t]));

  if (proposals.length === 0) {
    return <div className="panel empty">暂无待审 AI 提案</div>;
  }

  return (
    <div className="panel proposals">
      <h3>传播提案 ({proposals.length})</h3>
      {proposals.map((p) => (
        <article key={p.id} className="proposal-card">
          <header>
            <strong>{taskMap[p.target_task_id]?.title ?? p.target_task_id}</strong>
            <span className={`dir ${p.direction}`}>{p.direction}</span>
          </header>
          <p>{p.rationale}</p>
          <pre>{JSON.stringify(p.proposed_patch, null, 2)}</pre>
          <div className="meta">
            confidence: {p.confidence.toFixed(2)} | constraints:{" "}
            {p.constraint_check.valid ? "OK" : "VIOLATION"}
          </div>
          <div className="row">
            <button
              className="primary"
              disabled={!p.constraint_check.valid}
              onClick={() => onApprove(p.id)}
            >
              批准
            </button>
            <button onClick={() => onReject(p.id)}>拒绝</button>
          </div>
        </article>
      ))}
    </div>
  );
}
