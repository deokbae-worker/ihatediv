import { useState, useEffect, useCallback } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';
import './ApprovalPanel.css';

interface ApprovalRequest {
  issue_number: number;
  stage: string;
  status: 'pending' | 'approved' | 'rejected';
  requested_at: string;
  responded_at?: string;
  response_comment?: string;
  retry_count?: number;
}

export function ApprovalPanel() {
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { isConnected } = useWebSocket();

  const fetchApprovals = useCallback(async () => {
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
  }, []);

  // WebSocket 메시지 리스너 (실시간 업데이트)
  useEffect(() => {
    const handleWsMessage = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      
      if (detail?.type === 'approval_updated') {
        // 승인 상태가 변경되면 목록 새로고침
        fetchApprovals();
      }
    };

    window.addEventListener('ws-message', handleWsMessage);
    
    return () => {
      window.removeEventListener('ws-message', handleWsMessage);
    };
  }, [fetchApprovals]);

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
  }, [fetchApprovals]);

  if (loading) return <div className="approval-panel-loading">로딩 중...</div>;
  if (error) return <div className="approval-panel-error">{error}</div>;

  const pending = approvals.filter(a => a.status === 'pending');
  const processed = approvals.filter(a => a.status !== 'pending');

  return (
    <div className="approval-panel">
      <div className="approval-header">
        <h3>🔐 승인 대기열</h3>
        <div className="approval-status">
          <span className={`connection-indicator ${isConnected ? 'connected' : 'disconnected'}`}>
            {isConnected ? '연결됨' : '연결 끊김'}
          </span>
          <span className="approval-count">{pending.length}건 대기</span>
        </div>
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
                {request.retry_count && request.retry_count > 0 && (
                  <span className="approval-retry-count">
                    재시도 {request.retry_count}회
                  </span>
                )}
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
