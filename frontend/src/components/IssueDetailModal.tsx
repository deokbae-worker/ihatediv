import { useRef } from 'react';
import { useModalFocus } from '../hooks/useModalFocus';
import { PRIORITIES, type ApiIssue, type IssuePriority } from '../services/api';
import { displayRepo, issueRef } from '../services/format';

interface IssueDetailModalProps {
  issue: ApiIssue | null;
  stageName: string;
  onClose: () => void;
  onPriorityChange: (issue: ApiIssue, priority: IssuePriority) => void;
}

/** 이슈 상세 창: 이슈 등록 창과 같은 디자인. 내용을 확인하고 긴급도를 바꾼다 (단계는 카드를 끌어서 옮긴다) */
export function IssueDetailModal({ issue, stageName, onClose, onPriorityChange }: IssueDetailModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  useModalFocus(issue !== null, dialogRef, onClose);

  if (!issue) return null;
  const current = issue.priority ?? '보통';

  return (
    <div
      ref={dialogRef}
      className="fixed inset-0 z-50 flex items-center justify-center"
      role="dialog"
      aria-modal="true"
      aria-labelledby="issue-detail-title"
    >
      {/* 배경 오버레이 */}
      <div className="absolute inset-0 bg-black/85" onClick={onClose} aria-hidden="true" />

      {/* 모달 내용 */}
      <div className="relative w-full max-w-lg mx-4 max-h-[calc(100dvh-2rem)] overflow-y-auto border-2 border-crt-line bg-screen shadow-lg">
        {/* 헤더 */}
        <div className="flex items-center justify-between px-4 py-2 border-b-2 border-crt-line">
          <h2 id="issue-detail-title" className="text-lg font-semibold text-crt-fg">
            이슈 {issueRef(issue.repo, issue.id)}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="flex items-center justify-center w-8 h-8 text-crt-dim hover:text-crt-fg transition-colors"
            aria-label="닫기"
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="4" y1="4" x2="12" y2="12" />
              <line x1="12" y1="4" x2="4" y2="12" />
            </svg>
          </button>
        </div>

        <div className="p-4 space-y-4">
          <div>
            <span className="block text-sm text-crt-dim mb-1">제목</span>
            <p className="text-crt-fg">{issue.title}</p>
          </div>

          <div>
            <span className="block text-sm text-crt-dim mb-1">저장소</span>
            <p className="text-crt-fg break-all">{displayRepo(issue.repo)}</p>
          </div>

          <div>
            <span className="block text-sm text-crt-dim mb-1">단계</span>
            <p className="text-crt-fg">{stageName}</p>
          </div>

          {/* 상세 내용: 외부 입력이므로 글자 그대로(줄바꿈만 유지) 보여 주고, 길면 안에서 스크롤 */}
          <div>
            <span id="issue-detail-body-label" className="block text-sm text-crt-dim mb-1">상세 내용</span>
            <div
              role="region"
              aria-labelledby="issue-detail-body-label"
              tabIndex={0}
              className="px-3 py-2 border-2 border-crt-line text-crt-fg text-sm whitespace-pre-wrap break-words max-h-48 overflow-y-auto"
            >
              {issue.body?.trim() ? issue.body : <span className="text-crt-dim">내용이 없습니다</span>}
            </div>
          </div>

          <div>
            <span id="issue-detail-priority" className="block text-sm text-crt-dim mb-1">긴급도</span>
            <div className="flex gap-2" role="group" aria-labelledby="issue-detail-priority">
              {PRIORITIES.map(p => (
                <button
                  key={p}
                  type="button"
                  aria-pressed={current === p}
                  onClick={() => {
                    onPriorityChange(issue, p);
                    onClose();
                  }}
                  className={`flex-1 px-3 py-2 border-2 transition-colors ${
                    current === p
                      ? 'border-crt-fg bg-crt-fg/20 text-crt-fg'
                      : 'border-crt-line text-crt-dim hover:border-crt-fg'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
