import { useState, useEffect } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';

interface Issue {
  id: number;
  title: string;
  stage: string;
  labels: string[];
}

interface KanbanBoardProps {
  onIssueClick?: (issue: Issue) => void;
}

export function KanbanBoard({ onIssueClick }: KanbanBoardProps) {
  const [issues, setIssues] = useState<Issue[]>([]);
  const [draggedIssue, setDraggedIssue] = useState<Issue | null>(null);
  const { isConnected, connect, disconnect } = useWebSocket();

  // WebSocket으로 이슈 데이터 수신
  useEffect(() => {
    if (!isConnected) return;

    // 초기 데이터 요청
    connect();

    // 메시지 핸들러
    const handleMessage = (data: unknown) => {
      if (typeof data === 'object' && data !== null && 'type' in data) {
        const msg = data as { type: string; data?: Issue[] };
        if (msg.type === 'issues' && Array.isArray(msg.data)) {
          setIssues(msg.data);
        }
      }
    };

    // WebSocket 메시지 리스너 (전역 이벤트)
    const listener = (event: Event) => {
      handleMessage((event as CustomEvent).detail);
    };

    window.addEventListener('ws-message', listener);

    return () => {
      window.removeEventListener('ws-message', listener);
      disconnect();
    };
  }, [isConnected, connect, disconnect]);

  // 단계별 이슈 그룹화 (작업 대기, 기획 및 디자인, 개발, QA, 배포)
  const issuesByStage: Record<string, Issue[]> = {
    pending: [],
    'planning-design': [],
    development: [],
    qa: [],
    deploy: []
  };

  issues.forEach(issue => {
    const stage = issue.stage?.toLowerCase() || 'pending';
    if (issuesByStage[stage]) {
      issuesByStage[stage].push(issue);
    } else if (stage === 'planning' || stage === 'design') {
      issuesByStage['planning-design'].push(issue);
    } else {
      issuesByStage.pending.push(issue);
    }
  });

  const columns = [
    { id: 'pending', name: '작업 대기', image: '/images/ceo.png' },
    { id: 'planning-design', name: '기획 및 디자인', image: '/images/planning-design.png' },
    { id: 'development', name: '개발', image: '/images/development.png' },
    { id: 'qa', name: 'QA', image: '/images/qa-report.png' },
    { id: 'deploy', name: '배포', image: '/images/ceo.png' }
  ];

  const handleDragStart = (issue: Issue) => {
    setDraggedIssue(issue);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const handleDrop = async (newStage: string) => {
    if (!draggedIssue) return;

    const issueId = draggedIssue.id;

    // 낙관적 업데이트 (optimistic update)
    setIssues(prev =>
      prev.map(issue =>
        issue.id === issueId ? { ...issue, stage: newStage } : issue
      )
    );

    try {
      // 백엔드에 단계 변경 요청
      await fetch(`/api/issues/${issueId}/stage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stage: newStage })
      });
    } catch (error) {
      console.error('단계 변경 실패:', error);
    } finally {
      setDraggedIssue(null);
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4 h-full" role="application" aria-label="대시보드">
      {columns.map((column, columnIndex) => (
        <div
          key={column.id}
          className="rounded-lg p-4 flex flex-col"
          data-stage={column.id}
          onDragOver={handleDragOver}
          onDrop={() => handleDrop(column.id)}
        >
          <div className="flex items-center justify-between mb-4 pb-2 border-b-2 border-crt-line">
            <div className="flex items-center gap-2">
              {column.image ? (
                <img
                  src={column.image}
                  alt=""
                  className="w-8 h-8 rounded-full object-cover"
                />
              ) : (
                <span className="w-8 h-8 rounded-full border-2 border-crt-line flex items-center justify-center text-xs">
                  {columnIndex + 1}
                </span>
              )}
              <span className="font-semibold text-base">{column.name}</span>
            </div>
            <span className="text-crt-dim text-sm">
              {issuesByStage[column.id].length === 0 ? '-' : issuesByStage[column.id].length}
            </span>
          </div>

          <div className="flex-1 overflow-y-auto" data-stage={column.id}>
            {issuesByStage[column.id].length === 0 ? (
              <div className="text-center text-crt-dim py-8">
                <p>이슈가 없습니다</p>
              </div>
            ) : (
              issuesByStage[column.id].map(issue => (
                <div
                  key={issue.id}
                  className="rounded-md p-3 mb-2 cursor-move hover:bg-crt-line/10 transition-colors border border-crt-line"
                  draggable
                  onDragStart={() => handleDragStart(issue)}
                  onClick={() => onIssueClick?.(issue)}
                  role="button"
                  tabIndex={0}
                  aria-label={`이슈 ${issue.id}: ${issue.title}`}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      onIssueClick?.(issue);
                    }
                  }}
                >
                  <div className="flex items-start justify-between mb-2">
                    <span className="text-xs font-mono text-crt-dim">#{issue.id}</span>
                    {issue.labels && issue.labels.length > 0 && (
                      <div className="flex gap-1">
                        {issue.labels.slice(0, 2).map((label: string) => (
                          <span key={label} className="text-xs text-crt-dim px-2 py-1 rounded">
                            {label}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <h4 className="text-sm font-medium">{issue.title}</h4>
                </div>
              ))
            )}
          </div>
        </div>
      ))}

      {draggedIssue && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 btn-inverse px-4 py-2 rounded-lg shadow-lg">
          "{draggedIssue.title}" 이동 중
        </div>
      )}
    </div>
  );
}
