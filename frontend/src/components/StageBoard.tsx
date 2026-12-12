import { useState, useEffect, type Dispatch, type SetStateAction } from 'react';
import { DragDropProvider, DragOverlay, useDraggable, useDroppable } from '@dnd-kit/react';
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

// 우선순위 배지 색
const priorityBadgeClass = (priority?: string) =>
  priority === '높음' ? 'bg-red-500/20 text-red-400' :
  priority === '보통' ? 'bg-yellow-500/20 text-yellow-400' :
  'bg-blue-500/20 text-blue-400';

// 카드 윗부분(번호·우선순위 배지·제목·저장소): 드래그로 잡는 영역이자 드래그 중 미리보기에도 쓴다
function CardSummary({ issue }: { issue: Issue }) {
  return (
    <>
      <div className="flex items-start justify-between mb-2">
        <span className="text-xs font-mono text-crt-dim">#{issue.id}</span>
        {issue.priority && (
          <span className={`text-xs px-2 py-1 rounded ${priorityBadgeClass(issue.priority)}`}>{issue.priority}</span>
        )}
      </div>
      <h4 className="text-sm font-medium">{issue.title}</h4>
      {issue.repo && (
        <p className="text-xs text-crt-dim mt-1 truncate" title={issue.repo}>
          {issue.repo}
        </p>
      )}
    </>
  );
}

interface ColumnProps {
  id: string;
  name: string;
  count: number;
  children: React.ReactNode;
}

// 단계 칸: 카드를 놓을 수 있는 영역 (마우스·터치·키보드 공통)
function Column({ id, name, count, children }: ColumnProps) {
  const { ref, isDropTarget } = useDroppable({ id });
  return (
    <div
      ref={ref}
      className={`rounded-lg flex flex-col transition-colors ${isDropTarget ? 'bg-crt-line/20 border-2 border-crt-fg' : ''}`}
      data-stage={id}
    >
      <div className="flex items-center justify-between mb-4 pb-2 border-b-2 border-crt-line">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-base">{name}</span>
        </div>
        <span className="text-crt-dim text-sm">{count === 0 ? '-' : count}</span>
      </div>
      <div className="flex-1" data-stage={id}>
        {count === 0 ? (
          <div className="text-center text-crt-dim py-8">
            <p>이슈가 없습니다</p>
          </div>
        ) : (
          children
        )}
      </div>
    </div>
  );
}

interface CardProps {
  issue: Issue;
  columns: Array<{ id: string; name: string }>;
  onClick?: () => void;
  onMove: (stage: string) => void;
  onPriority: (priority: IssuePriority) => void;
}

// 이슈 카드: 윗부분을 잡고 끌어 옮기고, 아래 선택 상자는 키보드·보조기기용 대안
function Card({ issue, columns, onClick, onMove, onPriority }: CardProps) {
  const { ref, handleRef, isDragging } = useDraggable({ id: issueKey(issue) });
  return (
    <div
      ref={ref}
      className={`rounded-md p-3 mb-2 transition-all border border-crt-line ${isDragging ? 'opacity-30' : 'hover:bg-crt-line/10'}`}
      role="group"
      aria-label={`이슈 ${issue.id}: ${issue.title}`}
    >
      {/* 이 영역만 드래그 손잡이: 아래 선택 상자 조작과 충돌하지 않는다 (터치는 길게 눌러 시작) */}
      <div ref={handleRef} onClick={onClick} className="cursor-grab touch-manipulation">
        <CardSummary issue={issue} />
      </div>
      <div className="flex gap-2 mt-2">
        <select
          aria-label={`이슈 ${issue.id} 단계`}
          value={issue.stage}
          onChange={(e) => onMove(e.target.value)}
          className="flex-1 min-w-0 px-1 py-1 text-xs border border-crt-line bg-screen text-crt-fg"
        >
          {columns.map(c => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select
          aria-label={`이슈 ${issue.id} 우선순위`}
          value={issue.priority ?? '보통'}
          onChange={(e) => onPriority(e.target.value as IssuePriority)}
          className="flex-1 min-w-0 px-1 py-1 text-xs border border-crt-line bg-screen text-crt-fg"
        >
          {PRIORITIES.map(p => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>
      </div>
    </div>
  );
}

interface StageBoardProps {
  issues: Issue[];
  setIssues: Dispatch<SetStateAction<Issue[]>>;
  onIssueClick?: (issue: Issue) => void;
}

export function StageBoard({ issues, setIssues, onIssueClick }: StageBoardProps) {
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

  // 드롭 처리: 놓은 칸이 있고 취소(Esc 등)가 아니면 그 단계로 이동
  const handleDragEnd = (event: { canceled: boolean; operation: { source: { id: unknown } | null; target: { id: unknown } | null } }) => {
    if (event.canceled) return;
    const { source, target } = event.operation;
    if (!source || !target) return;
    const issue = issues.find(i => issueKey(i) === source.id);
    if (issue) void moveIssue(issue, String(target.id));
  };

  return (
    <DragDropProvider onDragEnd={handleDragEnd}>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 h-full" style={{ gap: '40px' }} role="region" aria-label="대시보드">
        {columns.map((column) => (
          <Column key={column.id} id={column.id} name={column.name} count={issuesByStage[column.id].length}>
            {issuesByStage[column.id].map(issue => (
              <Card
                key={issueKey(issue)}
                issue={issue}
                columns={columns}
                onClick={() => onIssueClick?.(issue)}
                onMove={(stage) => void moveIssue(issue, stage)}
                onPriority={(priority) => void changePriority(issue, priority)}
              />
            ))}
          </Column>
        ))}

        {/* 드래그 중에는 칸의 스크롤 영역에 잘리지 않도록 별도 층에 카드 미리보기를 그린다 */}
        <DragOverlay>
          {(source) => {
            const issue = issues.find(i => issueKey(i) === source.id);
            return issue ? (
              <div className="rounded-md p-3 border-2 border-crt-fg bg-screen shadow-lg max-w-xs">
                <CardSummary issue={issue} />
              </div>
            ) : null;
          }}
        </DragOverlay>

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
    </DragDropProvider>
  );
}
