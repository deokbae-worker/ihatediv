import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { IssueDetailModal } from '../components/IssueDetailModal';
import { api } from '../services/api';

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
        issue={{ id: 7, title: '스타일 기반', stage: 'kickoff', repo: 'o/r', priority: '보통', labels: [], body: '<!-- plan-item: parent=1 order=1 -->\n작업 설명' }}
        stageName="착수"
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

describe('IssueDetailModal 소요 시간과 멈춤', () => {
  const closed = { id: 9, title: '검색', stage: 'closed', repo: 'o/r', priority: '보통' as const, labels: [], body: '' };

  it('종료한 이슈는 종료까지 걸린 시간을 전체와 단계별로 보여 준다 (0초인 구간은 뺀다)', async () => {
    vi.mocked(api.getIssueActivity).mockResolvedValueOnce({
      comments: [],
      pulls: [],
      timeline: { total_seconds: 3900, closed: true, stages: { pending: 120, kickoff: 180, waiting: 0, development: 1200, qa: 2400 } }
    });
    render(<IssueDetailModal issue={closed} stageName="종료" onClose={vi.fn()} onPriorityChange={vi.fn()} />);
    const duration = await screen.findByRole('group', { name: '소요 시간' });
    expect(duration).toHaveTextContent('종료까지 1시간 5분');
    expect(within(duration).getByText('개발').nextElementSibling).toHaveTextContent('20분');
    expect(within(duration).getByText('QA').nextElementSibling).toHaveTextContent('40분');
    expect(within(duration).queryByText('답 대기')).not.toBeInTheDocument();
  });

  it('진행 중인 이슈는 지금까지의 경과와 답을 기다린 시간을 따로 보여 준다', async () => {
    vi.mocked(api.getIssueActivity).mockResolvedValueOnce({
      comments: [],
      pulls: [],
      timeline: { total_seconds: 1900, closed: false, stages: { pending: 60, kickoff: 40, waiting: 1800 } }
    });
    render(<IssueDetailModal issue={{ ...closed, stage: 'kickoff' }} stageName="착수" onClose={vi.fn()} onPriorityChange={vi.fn()} />);
    const duration = await screen.findByRole('group', { name: '소요 시간' });
    expect(duration).toHaveTextContent('지금까지 31분 40초');
    expect(within(duration).getByText('답 대기').nextElementSibling).toHaveTextContent('30분');
  });

  it('멈춘 이슈는 멈춤 표시와 서버가 남긴 사유를 보여 준다', async () => {
    vi.mocked(api.getIssueActivity).mockResolvedValueOnce({
      comments: [{ user: 'bot', body: '## ⚠️ QA를 멈췄어요\n\nCodeRabbit 리뷰가 오지 않았어요', created_at: '2026-12-18T01:00:00+00:00' }],
      pulls: []
    });
    const onResume = vi.fn();
    const issue = { ...closed, stage: 'qa', stopped: true };
    render(<IssueDetailModal issue={issue} stageName="QA" onClose={vi.fn()} onPriorityChange={vi.fn()} onResume={onResume} />);
    expect(await screen.findByText(/⚠️ QA를 멈췄어요 아래 진행 기록을 확인한 뒤 다시 진행을 누르면 이 단계부터 이어 갑니다/)).toBeInTheDocument();
    expect(screen.getByText('멈춤')).toBeInTheDocument();
    // 같은 칸에는 끌어 놓을 수 없어 버튼으로 다시 진행한다 (test-4: 대기로 갔다가 QA로 두 번 옮겨야 했다)
    await userEvent.setup().click(screen.getByRole('button', { name: '다시 진행' }));
    expect(onResume).toHaveBeenCalledWith(issue);
  });

  it('맨 아래 가로 전체 닫기 버튼으로도 닫힌다 (스크롤하면 위쪽 X가 멀어서)', async () => {
    const onClose = vi.fn();
    render(<IssueDetailModal issue={{ ...closed, stage: 'qa' }} stageName="QA" onClose={onClose} onPriorityChange={vi.fn()} />);
    const buttons = await screen.findAllByRole('button', { name: '닫기' });
    // 위쪽 X 아이콘과 맨 아래 버튼 두 개다
    expect(buttons).toHaveLength(2);
    await userEvent.setup().click(buttons[1]);
    expect(onClose).toHaveBeenCalled();
  });
});
