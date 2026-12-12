import { useState, useEffect } from 'react';
import './ApprovalPanel.css';

interface ApprovalRequest {
  issue_number: number;
  stage: string;
  status: 'pending' | 'approved' | 'rejected';
  requested_at: string;
  responded_at?: string;
  response_comment?: string;
}

export function ApprovalPanel() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchApprovals = async () => {
    try {
      const response = await fetch('/api/approvals');
      if (!response.ok) throw new Error('승인 목록을 불러오는데 실패했습니다');
      const data = await response.json();
      setApprovals(data.approvals || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : '오류가 발생했습니다');
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async (issueNumber: number, comment?: string) => {
    try {
      const response = await fetch(`/api/approval/${issueNumber}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comment })
      });

      if (!response.ok) throw new Error('승인 처리에 실패했습니다');
      fetchApprovals();
    } catch (err) {
      alert(err instanceof Error ? err.message : '오류가 발생했습니다');
    }
  };

  const handleReject = async (issueNumber: number, comment?: string) => {
    try {
      const response = await fetch(`/api/approval/${issueNumber}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comment })
      });

      if (!response.ok) throw new Error('거부 처리에 실패했습니다');
      fetchApprovals();
    } catch (err) {
      alert(err instanceof Error ? err.message : '오류가 발생했습니다');
    }
  };

  useEffect(() => {
    fetchApprovals();
  }, []);

  if (loading) return <div className="approval-panel-loading">로딩 중...</div>;
  if (error) return <div className="approval-panel-error">{error}</div>;

  const pending = approvals.filter(a => a.status === 'pending');
  const processed = approvals.filter(a => a.status !== 'pending');

  return (
    <div className="approval-panel">
      <div className="approval-header">
        <h3>🔐 승인 대기열</h3>
        <span className="approval-count">{pending.length}건 대기</span>
      </div>

      {pending.length === 0 ? (
        <div className="approval-empty">대기 중인 승인 요청이 없습니다</div>
      ) : (
        <div className="approval-list">
          {pending.map((request, index) => (
            <div key={`${request.issue_number}-${index}`} className="approval-card">
              <div className="approval-card-header">
                <span className="approval-issue">#{request.issue_number}</span>
                <span className={`approval-stage stage-${request.stage}`}>
                  {request.stage}
                </span>
              </div>

              <div className="approval-meta">
                <span className="approval-time">
                  {new Date(request.requested_at).toLocaleString('ko-KR')}
                </span>
              </div>

              <div className="approval-actions">
                <button
                  className="approval-btn approve"
                  onClick={() => handleApprove(request.issue_number)}
                  aria-label={`이슈 #${request.issue_number} 승인`}
                >
                  ✅ 승인
                </button>
                <button
                  className="approval-btn reject"
                  onClick={() => handleReject(request.issue_number)}
                  aria-label={`이슈 #${request.issue_number} 거부`}
                >
                  ❌ 거부
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {processed.length > 0 && (
        <div className="approval-history">
          <h4>처리된 요청</h4>
          <div className="history-list">
            {processed.slice(0, 10).map((request, index) => (
              <div key={`${request.issue_number}-${index}`} className="history-item">
                <span className="history-issue">#{request.issue_number}</span>
                <span className={`history-status status-${request.status}`}>
                  {request.status === 'approved' ? '승인' : '거부'}
                </span>
                <span className="history-time">
                  {request.responded_at
                    ? new Date(request.responded_at).toLocaleString('ko-KR')
                    : '-'}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
