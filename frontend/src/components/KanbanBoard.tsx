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
  const [isConnected, connect, disconnect] = useWebSocket();

  // WebSocket으로 이슈 데이터 수신
  useEffect(() => {
    if (!isConnected) return;

    // 초기 데이터 요청
    connect({ type: 'subscribe', resource: 'issues' });

    // 메시지 핸들러
    const handleMessage = (data: any) => {
      if (data.type === 'issues' && Array.isArray(data.data)) {
        setIssues(data.data);
      }
    };

    // WebSocket 메시지 리스너 (globally handled)
    window.addEventListener('ws-message', (event) => {
      handleMessage((event as CustomMessage).detail);
    });

    return () => {
      disconnect();
    };
  }, [isConnected, connect, disconnect]);

  // 단계별 이슈 그룹화
  const issuesByStage = {
    planning: [],
    design: [],
    development: [],
    qa: [],
    deploy: []
  } as Record<string, Issue[]>;

  issues.forEach(issue => {
    const stage = issue.stage?.toLowerCase() || 'planning';
    if (issuesByStage[stage]) {
      issuesByStage[stage].push(issue);
    }
  });

  const columns = [
    { id: 'planning', name: '기획', emoji: '📋' },
    { id: 'design', name: '디자인', emoji: '🎨' },
    { id: 'development', name: '개발', emoji: '💻' },
    { id: 'qa', name: 'QA', emoji: '⚙️' },
    { id: 'deploy', name: '배포', emoji: '🚀' }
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

    // 낙관적 업데이트 ( immediately UI update )
    setIssues(prev =>
      prev.map(issue =>
        issue.id === issueId ? { ...issue, stage: newStage } : issue
      )
    );

    // 백엔드에 단계 변경 요청
    try {
        await fetch(`/api/issues/${issueId}/stage`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ stage: newStage })
        });

        // WebSocket으로 업데이트 알림
        {
            type: 'issue_moved',
            issue: { ...draggedIssue, stage: newStage }
        });

        // 3초 후 "이제 deployment 단계" 메시지
            {
                type: 'notification',
                message: `이제 ${newStage} 단계입니다`,
                level: 'info'
            });
        }

        setDraggedIssue(null);
    };

  return (
    <div className="kanban-board" role="application" aria-label="칸반 보드">
      {columns.map(column => (
        <div
          key={column.id}
          className="kanban-column"
          data-stage={column.id}
          onDragOver={handleDragOver}
          onDrop={() => handleDrop(column.id)}
        >
          <div className="kanban-column-header">
            <span className="kanban-column-title">
              {column.emoji} {column.name}
            </span>
            <span className="kanban-count">
              {issuesByStage[column.id].length}
            </span>
          </div>

          <div className="kanban-cards" data-stage={column.id}>
            {issuesByStage[column.id].length === 0 ? (
              <div className="kanban-empty">
                <p>이슈가 없습니다</p>
              </div>
            ) : (
              issuesByStage[column.id].map(issue => (
                <div
                  key={issue.id}
                  className="kanban-card"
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
                  <div className="kanban-card-header">
                    <span className="kanban-id">#{issue.id}</span>
                    {issue.labels && issue.labels.length > 0 && (
                      <div className="kanban-labels">
                        {issue.labels.slice(0, 2).map((label: string) => (
                          <span key={label} className="kanban-label">
                            {label}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <h4 className="kanban-title">{issue.title}</h4>
                </div>
              ))
            )}

            {issuesByStage[column.id].length > 0 && (
                <div className="notification success">
                    "이제 {column.name} 단계입니다"
                </div>
            )}
          </div>
        </div>
      ))}

      {draggedIssue && (
        <div className="kanban-drag-overlay">
          🔄 "{draggedIssue.title}" 이동 중
        </div>
      )}
    </div>
  );
}
