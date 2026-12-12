import { useState, useEffect } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';
import { api } from '../services/api';

interface Issue {
  id: number;
  title: string;
  stage: string;
  repo: string;
  priority: string;
  labels: string[];
}

interface StageBoardProps {
  onIssueClick?: (issue: Issue) => void;
}

export function StageBoard({ onIssueClick }: StageBoardProps) {
  const [issues, setIssues] = useState<Issue[]>([]);
  const [draggedIssue, setDraggedIssue] = useState<Issue | null>(null);
  const [dragOverStage, setDragOverStage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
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

  // 단계별 이슈 그룹화 (10단계 시스템)
  const issuesByStage: Record<string, Issue[]> = {
    pending: [],      // 대기
    kickoff: [],      // 착수
    planning: [],     // 기획
    design: [],       // 디자인
    development: [],  // 개발
    qa: [],           // QA
    deploy: [],       // 배포
    confirm: [],      // 확인
    review: [],       // 재검토
    closed: []        // 종료
  };

  issues.forEach(issue => {
    const stage = issue.stage?.toLowerCase() || 'pending';
    if (issuesByStage[stage]) {
      issuesByStage[stage].push(issue);
    } else {
      issuesByStage.pending.push(issue);
    }
  });

  // 10단계 시스템: 단계별 담당자 아이콘 매핑
  const columns = [
    { id: 'pending', name: '대기', image: '/images/representative.png' },
    { id: 'kickoff', name: '착수', image: '/images/planner.png' },
    { id: 'planning', name: '기획', image: '/images/planner.png' },
    { id: 'design', name: '디자인', image: '/images/designer.png' },
    { id: 'development', name: '개발', image: '/images/developer.png' },
    { id: 'qa', name: 'QA', image: '/images/qa.png' },
    { id: 'deploy', name: '배포', image: '/images/developer.png' },
    { id: 'confirm', name: '확인', image: '/images/representative.png' },
    { id: 'review', name: '재검토', image: '/images/planner.png' },
    { id: 'closed', name: '종료', image: '/images/representative.png' }
  ];

  const handleDragStart = (e: React.DragEvent, issue: Issue) => {
    setDraggedIssue(issue);

    // 커스텀 고스트 이미지 생성 (반투명한 카드 형태)
    const ghost = document.createElement('div');
    ghost.className = 'drag-ghost';
    ghost.innerHTML = `
      <div style="background: rgba(16, 185, 129, 0.15); border: 2px solid #10b981; border-radius: 6px; padding: 8px 12px; font-size: 12px; color: #10b981; max-width: 200px;">
        <div style="font-weight: bold; margin-bottom: 4px;">#${issue.id}</div>
        <div style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">${issue.title}</div>
      </div>
    `;
    ghost.style.position = 'absolute';
    ghost.style.top = '-1000px';
    document.body.appendChild(ghost);

    // 드래그 이미지 설정 (마우스 포인터 기준 오프셋)
    e.dataTransfer.setDragImage(ghost, 100, 20);
    e.dataTransfer.effectAllowed = 'move';

    // 드래그 시작 후 고스트 제거 (브라우저가 이미지 캡처 후)
    setTimeout(() => document.body.removeChild(ghost), 0);
  };

  const handleDragOver = (e: React.DragEvent, stageId: string) => {
    e.preventDefault();
    setDragOverStage(stageId);
  };

  const handleDragLeave = () => {
    setDragOverStage(null);
  };

  const handleDrop = async (newStage: string) => {
    if (!draggedIssue) return;

    const issueId = draggedIssue.id;
    const oldStage = draggedIssue.stage;

    // 낙관적 업데이트 (optimistic update)
    setIssues(prev =>
      prev.map(issue =>
        issue.id === issueId ? { ...issue, stage: newStage } : issue
      )
    );

    try {
      // 백엔드에 단계 변경 요청 (라벨 수정 + 에이전트 할당 트리거)
      await api.updateStage(issueId, newStage);
      setFeedback({ type: 'success', message: `이슈 #${issueId}가 ${newStage} 단계로 이동했습니다.` });
    } catch (error) {
      // 실패 시 원래 단계로 롤백
      setIssues(prev =>
        prev.map(issue =>
          issue.id === issueId ? { ...issue, stage: oldStage } : issue
        )
      );
      setFeedback({ type: 'error', message: '단계 변경에 실패했습니다. 다시 시도해주세요.' });
      console.error('단계 변경 실패:', error);
    } finally {
      setDraggedIssue(null);
      setDragOverStage(null);
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4 h-full" role="application" aria-label="대시보드">
      {columns.map((column, columnIndex) => (
        <div
          key={column.id}
          className={`rounded-lg p-4 flex flex-col transition-colors ${
            dragOverStage === column.id ? 'bg-crt-line/20 border-2 border-crt-fg' : ''
          }`}
          data-stage={column.id}
          onDragOver={(e) => handleDragOver(e, column.id)}
          onDragLeave={handleDragLeave}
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
                  className={`rounded-md p-3 mb-2 cursor-move transition-all border border-crt-line ${
                    draggedIssue?.id === issue.id ? 'opacity-30 scale-95' : 'hover:bg-crt-line/10'
                  }`}
                  draggable
                  onDragStart={(e) => handleDragStart(e, issue)}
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
                    {issue.priority && (
                      <span className={`text-xs px-2 py-1 rounded ${
                        issue.priority === '높음' ? 'bg-red-500/20 text-red-400' :
                        issue.priority === '보통' ? 'bg-yellow-500/20 text-yellow-400' :
                        'bg-blue-500/20 text-blue-400'
                      }`}>
                        {issue.priority}
                      </span>
                    )}
                  </div>
                  <h4 className="text-sm font-medium">{issue.title}</h4>
                  {issue.repo && (
                    <p className="text-xs text-crt-dim mt-1 truncate" title={issue.repo}>
                      {issue.repo}
                    </p>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      ))}

      {/* 드래그 중 상태 표시 */}
      {draggedIssue && (
        <div className="fixed bottom-20 left-1/2 -translate-x-1/2 px-4 py-2 rounded-lg shadow-lg z-50 bg-crt-fg/20 border border-crt-fg text-crt-fg">
          <span className="font-mono">#{draggedIssue.id}</span> 이동 중...
        </div>
      )}

      {/* 단계 변경 피드백 메시지 */}
      {feedback && (
        <div
          className={`fixed bottom-4 left-1/2 -translate-x-1/2 px-4 py-2 rounded-lg shadow-lg z-50 ${
            feedback.type === 'success' ? 'bg-green-500/20 text-green-400 border border-green-500' : 'bg-red-500/20 text-red-400 border border-red-500'
          }`}
          role="status"
        >
          {feedback.message}
        </div>
      )}
    </div>
  );
}
