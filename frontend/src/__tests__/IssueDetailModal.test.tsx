import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { IssueDetailModal } from '../components/IssueDetailModal';

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return {
    ...actual,
    api: {
      getIssueActivity: vi.fn().mockResolvedValue({
        comments: [
          {
            user: 'deokbae-worker',
            body: '<!-- x -->\n## 🎨 디자인 문서\n\n아주 긴 본문 내용',
            created_at: '2026-12-15T11:08:58+00:00',
            url: 'https://github.com/o/r/issues/7#issuecomment-1'
          }
        ],
        pulls: []
      })
    }
  };
});

describe('IssueDetailModal 진행 기록', () => {
  it('코멘트는 첫 줄과 GitHub 링크만 보이고 본문·표식은 숨긴다', async () => {
    render(
      <IssueDetailModal
        issue={{ id: 7, title: '스타일 기반', stage: 'planning', repo: 'o/r', priority: '보통', labels: [], body: '<!-- plan-item: parent=1 order=1 -->\n작업 설명' }}
        stageName="기획 및 디자인"
        onClose={vi.fn()}
        onPriorityChange={vi.fn()}
      />
    );
    expect(await screen.findByText('🎨 디자인 문서')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /GitHub에서 보기/ })).toHaveAttribute('href', 'https://github.com/o/r/issues/7#issuecomment-1');
    expect(screen.queryByText(/아주 긴 본문 내용/)).not.toBeInTheDocument();
    // 상세 내용도 숨은 표식 없이 보인다
    expect(screen.getByRole('region', { name: '상세 내용' })).toHaveTextContent(/^작업 설명$/);
    // 시각은 한국 시간
    expect(screen.getByText(/2026-12-15 20:08/)).toBeInTheDocument();
  });
});
