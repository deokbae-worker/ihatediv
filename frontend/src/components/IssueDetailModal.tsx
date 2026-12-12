import { useRef } from 'react';
import { useModalFocus } from '../hooks/useModalFocus';
import { PRIORITIES, type ApiIssue, type IssuePriority } from '../services/api';

interface IssueDetailModalProps {
  issue: ApiIssue | null;
  stageName: string;
  onClose: () => void;
  onPriorityChange: (issue: ApiIssue, priority: IssuePriority) => void;
}

/** 이슈 상세 창: 내용을 확인하고 우선순위를 바꾼다 (단계는 카드를 끌어서 옮긴다) */
export function IssueDetailModal({ issue, stageName, onClose, onPriorityChange }: IssueDetailModalProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  useModalFocus(issue !== null, dialogRef, onClose);

  if (!issue) return null;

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

      <div className="relative w-full max-w-md mx-4 border-2 border-crt-line bg-screen shadow-lg">
        <div className="flex items-center justify-between px-4 py-2 border-b-2 border-crt-line">
          <h2 id="issue-detail-title" className="text-lg font-semibold text-crt-fg">
            이슈 #{issue.id}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="flex items-center justify-center w-11 h-11 text-crt-dim hover:text-crt-fg transition-colors"
            aria-label="닫기"
          >
            ✕
          </button>
        </div>

        <div className="p-4 space-y-4">
          <p className="text-base font-medium">{issue.title}</p>
          <dl className="text-sm text-crt-dim grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
            <dt>저장소</dt>
            <dd className="text-crt-fg break-all">{issue.repo}</dd>
            <dt>단계</dt>
            <dd className="text-crt-fg">{stageName}</dd>
          </dl>

          <div>
            <span id="issue-detail-priority" className="block text-sm text-crt-dim mb-1">우선순위</span>
            <div className="flex gap-2" role="group" aria-labelledby="issue-detail-priority">
              {PRIORITIES.map(p => (
                <button
                  key={p}
                  type="button"
                  aria-pressed={(issue.priority ?? '보통') === p}
                  onClick={() => {
                    onPriorityChange(issue, p);
                    onClose();
                  }}
                  className={`flex-1 px-3 py-2 min-h-[44px] border-2 transition-colors ${
                    (issue.priority ?? '보통') === p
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
