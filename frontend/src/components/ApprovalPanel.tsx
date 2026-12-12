import { useState, useEffect, useCallback } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';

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

  if (loading) return <div className="flex items-center justify-center h-32 text-muted-foreground">로딩 중...</div>;
  if (error) return <div className="text-destructive p-4">{error}</div>;

  const pending = approvals.filter(a => a.status === 'pending');
  const processed = approvals.filter(a => a.status !== 'pending');

  return (
    <div className="w-full">
      <div className="flex items-center justify-between mb-6 pb-4 border-b">
        <h3 className="text-lg font-semibold">🔐 승인 대기열</h3>
        <div className="flex items-center gap-4">
          <span className={`text-sm ${isConnected ? 'text-green-500' : 'text-red-500'}`}>
            {isConnected ? '연결됨' : '연결 끊김'}
          </span>
          <span className="text-sm text-muted-foreground">{pending.length}건 대기</span>
        </div>
      </div>

      {pending.length === 0 ? (
        <div className="text-center text-muted-foreground py-8">대기 중인 승인 요청이 없습니다</div>
      ) : (
        <div className="space-y-4">
          {pending.map((request, index) => (
            <div key={`${request.issue_number}-${index}`} className="bg-card rounded-lg p-4 border">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-mono text-muted-foreground">#{request.issue_number}</span>
                <span className={`text-xs px-2 py-1 rounded ${request.stage === 'planning' ? 'bg-blue-500/10 text-blue-500' : request.stage === 'design' ? 'bg-purple-500/10 text-purple-500' : request.stage === 'development' ? 'bg-green-500/10 text-green-500' : request.stage === 'qa' ? 'bg-yellow-500/10 text-yellow-500' : 'bg-red-500/10 text-red-500'}`}>
                  {request.stage}
                </span>
              </div>

              <div className="flex items-center gap-4 mb-3 text-xs text-muted-foreground">
                <span>
                  {new Date(request.requested_at).toLocaleString('ko-KR')}
                </span>
                {request.retry_count && request.retry_count > 0 && (
                  <span>재시도 {request.retry_count}회</span>
                )}
              </div>

              <div className="flex gap-2">
                <button
                  className="flex-1 px-4 py-2 bg-green-500 text-white rounded-md hover:bg-green-600 transition-colors"
                  onClick={() => handleApprove(request.issue_number)}
                  aria-label={`이슈 #${request.issue_number} 승인`}
                >
                  ✅ 승인
                </button>
                <button
                  className="flex-1 px-4 py-2 bg-red-500 text-white rounded-md hover:bg-red-600 transition-colors"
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
        <div className="mt-8">
          <h4 className="text-base font-semibold mb-4">처리된 요청</h4>
          <div className="space-y-2">
            {processed.slice(0, 10).map((request, index) => (
              <div key={`${request.issue_number}-${index}`} className="flex items-center justify-between py-2 px-3 bg-muted rounded">
                <span className="text-sm font-mono text-muted-foreground">#{request.issue_number}</span>
                <span className={`text-xs ${request.status === 'approved' ? 'text-green-500' : 'text-red-500'}`}>
                  {request.status === 'approved' ? '승인' : '거부'}
                </span>
                <span className="text-xs text-muted-foreground">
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
