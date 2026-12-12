import { useState, useEffect, type Dispatch, type SetStateAction } from 'react';
import { api, PRIORITIES, type ApiIssue, type IssuePriority } from '../services/api';

// 단계 ID → 한국어 이름 매핑 (토스트 메시지용)
const STAGE_NAMES: Record<string, string> = {
  pending: '대기',
  kickoff: '착수',
  planning: '기획',
  design: '디자인',
  development: '개발',
  qa: 'QA',
  deploy: '배포',
  confirm: '확인',
  review: '재고',
  closed: '종료'
};

// 우선순위 정렬 가중치 (높음이 칸 위쪽)
const PRIORITY_ORDER: Record<string, number> = { 높음: 0, 보통: 1, 낮음: 2 };

// 이슈 번호는 저장소마다 겹치므로 저장소+번호를 고유 키로 쓴다
const issueKey = (issue: ApiIssue) => `${issue.repo}#${issue.id}`;

type Issue = ApiIssue;

interface StageBoardProps {
  issues: Issue[];
  setIssues: Dispatch<SetStateAction<Issue[]>>;
  onIssueClick?: (issue: Issue) => void;
}

export function StageBoard({ issues, setIssues, onIssueClick }: StageBoardProps) {
  const [draggedIssue, setDraggedIssue] = useState<Issue | null>(null);
  const [dragOverStage, setDragOverStage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  // 토스트 자동 제거: 메시지가 바뀌면 3초 후 사라진다
  useEffect(() => {
    if (!feedback) return;
    const timer = setTimeout(() => setFeedback(null), 3000);
    return () => clearTimeout(timer);
  }, [feedback]);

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
    review: [],       // 재고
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

  // 같은 칸 안에서는 우선순위 높은 순으로 정렬 (같으면 번호 순)
  Object.values(issuesByStage).forEach(list =>
    list.sort((x, y) =>
      (PRIORITY_ORDER[x.priority ?? '보통'] ?? 1) - (PRIORITY_ORDER[y.priority ?? '보통'] ?? 1) || x.id - y.id
    )
  );

  // 칸반 보드 컬럼 (10단계 시스템)
  const columns = [
    { id: 'pending', name: '대기' },
    { id: 'kickoff', name: '착수' },
    { id: 'planning', name: '기획' },
    { id: 'design', name: '디자인' },
    { id: 'development', name: '개발' },
    { id: 'qa', name: 'QA' },
    { id: 'deploy', name: '배포' },
    { id: 'confirm', name: '확인' },
    { id: 'review', name: '재고' },
    { id: 'closed', name: '종료' }
  ];

  const handleDragStart = (e: React.DragEvent, issue: Issue) => {
    setDraggedIssue(issue);

    // 드래그 데이터 설정 (브라우저별 드롭 이벤트 호환성)
    e.dataTransfer.setData('text/plain', String(issue.id));
    e.dataTransfer.effectAllowed = 'move';

    // 커스텀 고스트 이미지 생성 (반투명한 카드 형태)
    const ghost = document.createElement('div');
    ghost.className = 'drag-ghost';
    ghost.style.cssText =
      'position:absolute;top:-1000px;background:rgba(16,185,129,0.15);border:2px solid #10b981;border-radius:6px;padding:8px 12px;font-size:12px;color:#10b981;max-width:200px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
    // 제목은 외부 입력이므로 innerHTML이 아니라 textContent로 넣는다
    ghost.textContent = `#${issue.id} ${issue.title}`;
    document.body.appendChild(ghost);

    // 드래그 이미지 설정 (마우스 포인터 기준 오프셋)
    e.dataTransfer.setDragImage(ghost, 100, 20);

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

  // 단계 이동 (드래그 앤 드롭·선택 상자 공용)
  const moveIssue = async (issue: Issue, newStage: string) => {
    if (issue.stage === newStage) return;
    const oldStage = issue.stage;

    // 낙관적 업데이트 (optimistic update)
    setIssues(prev => prev.map(i => (issueKey(i) === issueKey(issue) ? { ...i, stage: newStage } : i)));

    try {
      // 백엔드에 단계 변경 요청 (라벨 수정 + 에이전트 할당 트리거)
      await api.updateStage(issue.repo, issue.id, newStage);
      setFeedback({ type: 'success', message: `이슈 #${issue.id}가 ${STAGE_NAMES[newStage] ?? newStage}(으)로 이동했습니다.` });
    } catch (error) {
      // 실패 시 원래 단계로 롤백
      setIssues(prev => prev.map(i => (issueKey(i) === issueKey(issue) ? { ...i, stage: oldStage } : i)));
      setFeedback({ type: 'error', message: '단계 변경에 실패했습니다. 다시 시도해주세요.' });
      console.error('단계 변경 실패:', error);
    }
  };

  // 우선순위 변경
  const changePriority = async (issue: Issue, priority: IssuePriority) => {
    const oldPriority = issue.priority;
    if (oldPriority === priority) return;

    setIssues(prev => prev.map(i => (issueKey(i) === issueKey(issue) ? { ...i, priority } : i)));

    try {
      await api.updatePriority(issue.repo, issue.id, priority);
      setFeedback({ type: 'success', message: `이슈 #${issue.id}의 우선순위를 ${priority}(으)로 바꿨습니다.` });
    } catch (error) {
      setIssues(prev => prev.map(i => (issueKey(i) === issueKey(issue) ? { ...i, priority: oldPriority } : i)));
      setFeedback({ type: 'error', message: '우선순위 변경에 실패했습니다. 다시 시도해주세요.' });
      console.error('우선순위 변경 실패:', error);
    }
  };

  const handleDrop = (newStage: string) => {
    if (!draggedIssue) return;
    const issue = draggedIssue;

    // 드래그 상태는 즉시 해제 (API 완료까지 카드 하이라이트가 남지 않도록)
    setDraggedIssue(null);
    setDragOverStage(null);
    void moveIssue(issue, newStage);
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 h-full" style={{ gap: '40px' }} role="region" aria-label="대시보드">
      {columns.map((column) => (
        <div
          key={column.id}
          className={`rounded-lg flex flex-col transition-colors ${
            dragOverStage === column.id ? 'bg-crt-line/20 border-2 border-crt-fg' : ''
          }`}
          data-stage={column.id}
          onDragOver={(e) => handleDragOver(e, column.id)}
          onDragLeave={handleDragLeave}
          onDrop={() => handleDrop(column.id)}
        >
          <div className="flex items-center justify-between mb-4 pb-2 border-b-2 border-crt-line">
            <div className="flex items-center gap-2">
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
                  key={issueKey(issue)}
                  className={`rounded-md p-3 mb-2 transition-all border border-crt-line ${
                    draggedIssue && issueKey(draggedIssue) === issueKey(issue) ? 'opacity-30 scale-95' : 'hover:bg-crt-line/10'
                  }`}
                  draggable
                  onDragStart={(e) => handleDragStart(e, issue)}
                  onDragEnd={() => { setDraggedIssue(null); setDragOverStage(null); }}
                  onClick={() => onIssueClick?.(issue)}
                  role="group"
                  aria-label={`이슈 ${issue.id}: ${issue.title}`}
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
                  {/* 키보드·터치에서도 쓸 수 있도록 선택 상자로 단계·우선순위를 바꾼다 (드래그 대안) */}
                  <div className="flex gap-2 mt-2">
                    <select
                      aria-label={`이슈 ${issue.id} 단계`}
                      value={issue.stage}
                      onChange={(e) => void moveIssue(issue, e.target.value)}
                      className="flex-1 min-w-0 px-1 py-1 text-xs border border-crt-line bg-screen text-crt-fg"
                    >
                      {columns.map(c => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                      ))}
                    </select>
                    <select
                      aria-label={`이슈 ${issue.id} 우선순위`}
                      value={issue.priority ?? '보통'}
                      onChange={(e) => void changePriority(issue, e.target.value as IssuePriority)}
                      className="flex-1 min-w-0 px-1 py-1 text-xs border border-crt-line bg-screen text-crt-fg"
                    >
                      {PRIORITIES.map(p => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </div>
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

      {/* 단계 변경 피드백 메시지 (3초 후 자동 사라짐) */}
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
