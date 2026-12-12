import { useState } from 'react';

interface IssueModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function IssueModal({ isOpen, onClose }: IssueModalProps) {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;

    setIsSubmitting(true);
    try {
      // GitHub API를 통해 이슈 생성
      const response = await fetch('/api/issues', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, description })
      });

      if (!response.ok) throw new Error('이슈 생성 실패');

      // 성공 시 폼 초기화 및 닫기
      setTitle('');
      setDescription('');
      onClose();
    } catch (error) {
      console.error('이슈 등록 실패:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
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
        <div className="flex items-center justify-between px-4 py-3 border-b-2 border-crt-line">
          <h2 id="issue-modal-title" className="text-lg font-semibold text-crt-fg">
            새 이슈 등록
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-crt-dim hover:text-crt-fg transition-colors"
            aria-label="닫기"
          >
            ✕
          </button>
        </div>

        {/* 폼 */}
        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div>
            <label htmlFor="issue-title" className="block text-sm text-crt-dim mb-1">
              제목
            </label>
            <input
              id="issue-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full px-3 py-2 border-2 border-crt-line bg-screen text-crt-fg focus:border-phosphor"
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
              className="w-full px-3 py-2 border-2 border-crt-line bg-screen text-crt-fg focus:border-phosphor"
              placeholder="이슈 내용을 입력하세요"
            />
          </div>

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
              disabled={isSubmitting || !title.trim()}
              className="flex-1 px-4 py-2 bg-phosphor text-screen font-semibold hover:opacity-80 transition-opacity disabled:opacity-50"
            >
              {isSubmitting ? '등록 중...' : '등록'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
