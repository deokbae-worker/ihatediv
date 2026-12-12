import { useEffect, useRef, useState } from 'react';
import { useModalFocus } from '../hooks/useModalFocus';
import { api, PRIORITIES, type IssuePriority, type RepoInfo } from '../services/api';

interface IssueModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function IssueModal({ isOpen, onClose }: IssueModalProps) {
  const [repos, setRepos] = useState<RepoInfo[]>([]);
  const [repo, setRepo] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState<IssuePriority>('보통');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [repoError, setRepoError] = useState<string | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  // 모달이 열릴 때마다 저장소 목록을 다시 가져와 추가·삭제를 즉시 반영한다
  useEffect(() => {
    if (!isOpen) return;

    api.getRepos().then(list => {
      setRepoError(null);
      // deokbae-worker/deokbae-worker 저장소는 목록에서 제외한다
      const filtered = list.filter(r => r.full_name !== 'deokbae-worker/deokbae-worker');
      setRepos(filtered);
      // 저장된 선택이 여전히 유효하면 유지, 목록에 없으면 첫 항목으로 초기화
      setRepo(prev => (prev && filtered.some(r => r.full_name === prev) ? prev : filtered[0]?.full_name ?? ''));
    }).catch(err => {
      // 불러오기에 실패하면 "불러오는 중"으로 영원히 남지 않도록 사유를 알린다
      console.error('저장소 목록 로딩 실패:', err);
      setRepoError('저장소 목록을 불러오지 못했습니다. 닫았다가 다시 열어 주세요.');
    });
  }, [isOpen]);

  // 포커스 이동·가두기·Escape·복귀는 공용 훅이 맡는다
  useModalFocus(isOpen, dialogRef, onClose);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!repo || !title.trim()) return;

    setIsSubmitting(true);
    setError(null);
    try {
      // 선택한 저장소에 이슈를 생성한다 (백엔드 프록시 경유)
      await api.createIssue(repo, title.trim(), description, priority);

      // 성공 시 폼 초기화 및 닫기
      setRepo('');
      setTitle('');
      setDescription('');
      setPriority('보통');
      // 대시보드(칸반 보드, 현황판)가 즉시 갱신되도록 변경 이벤트 발생
      window.dispatchEvent(new Event('issues-changed'));
      onClose();
    } catch (err) {
      // 실패 사유를 사용자에게 보여준다 (조용히 실패하지 않도록)
      console.error('이슈 등록 실패:', err);
      setError(err instanceof Error ? err.message : '이슈 등록에 실패했습니다.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      ref={dialogRef}
      className="fixed inset-0 z-50 flex items-center justify-center"
      role="dialog"
      aria-modal="true"
      aria-labelledby="issue-modal-title"
    >
      {/* 배경 오버레이 */}
      <div
        className="absolute inset-0 bg-black/85"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* 모달 내용 */}
      <div className="relative w-full max-w-lg mx-4 border-2 border-crt-line bg-screen shadow-lg">
        {/* 헤더 */}
        <div className="flex items-center justify-between px-4 py-2 border-b-2 border-crt-line">
          <h2 id="issue-modal-title" className="text-lg font-semibold text-crt-fg">
            이슈 등록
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

        {/* 폼: 저장소 - 제목 - 내용 - 우선순위 순 */}
        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div>
            <label htmlFor="issue-repo" className="block text-sm text-crt-dim mb-1">
              저장소
            </label>
            <div className="relative">
              <select
                id="issue-repo"
                value={repo}
                onChange={(e) => setRepo(e.target.value)}
                className="w-full px-3 py-2 pr-10 border-2 border-crt-line bg-screen text-crt-fg focus:border-crt-fg appearance-none"
                required
                aria-describedby={repoError ? 'issue-repo-error' : undefined}
              >
                {repos.length === 0 && <option value="">{repoError ? '불러오기 실패' : '저장소를 불러오는 중...'}</option>}
                {repos.map((r) => (
                  <option key={r.full_name} value={r.full_name}>
                    {r.name}
                  </option>
                ))}
              </select>
              <span className="absolute right-3 top-1/2 -translate-y-1/2 text-crt-dim pointer-events-none">
                ▼
              </span>
            </div>
          </div>

          {repoError && (
            <p id="issue-repo-error" role="alert" className="px-3 py-2 border-2 border-crt-line text-crt-fg text-sm">
              {repoError}
            </p>
          )}

          <div>
            <label htmlFor="issue-title" className="block text-sm text-crt-dim mb-1">
              제목
            </label>
            <input
              id="issue-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full px-3 py-2 border-2 border-crt-line bg-screen text-crt-fg focus:border-crt-fg"
              placeholder="이슈 제목을 입력하세요"
              required
            />
          </div>

          <div>
            <label htmlFor="issue-description" className="block text-sm text-crt-dim mb-1">
              내용
            </label>
            <textarea
              id="issue-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={4}
              className="w-full px-3 py-2 border-2 border-crt-line bg-screen text-crt-fg focus:border-crt-fg"
              placeholder="이슈 내용을 입력하세요"
            />
          </div>

          <div>
            <span id="issue-priority-label" className="block text-sm text-crt-dim mb-1">우선순위</span>
            <div className="flex gap-2" role="group" aria-labelledby="issue-priority-label">
              {PRIORITIES.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setPriority(p)}
                  aria-pressed={priority === p}
                  className={`flex-1 px-3 py-2 border-2 transition-colors ${
                    priority === p
                      ? 'border-crt-fg bg-crt-fg/20 text-crt-fg'
                      : 'border-crt-line text-crt-dim hover:border-crt-fg'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          </div>

          {error && (
            <p role="alert" className="px-3 py-2 border-2 border-crt-line text-crt-fg text-sm">
              {error}
            </p>
          )}

          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 px-4 py-2 border-2 border-crt-line text-crt-fg hover:bg-crt-line/10 transition-colors"
            >
              취소
            </button>
            <button
              type="submit"
              disabled={isSubmitting || !repo || !title.trim()}
              className="flex-1 px-4 py-2 bg-crt-fg/20 border-2 border-crt-line text-crt-fg font-semibold hover:bg-crt-fg/30 transition-colors disabled:opacity-50"
            >
              {isSubmitting ? '등록 중...' : '등록'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
