import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ApiIssue } from '../services/api';

const mockCreateIssue = vi.fn();

vi.mock('../services/api', () => ({
  HEALTH_LEVELS: ['심각', '경고', '주의', '정상'],
  api: {
    getRepoHealth: vi.fn().mockResolvedValue({
      checked_at: '2026-12-15T01:00:00Z',
      repos: [
        {
          repo: 'deokbae-worker/movie', url: 'u', version: '0.1.0', release: 'v0.1.0', open_pull_count: 2, latest_pull: null,
          ci: 'failure', level: '심각',
          findings: [
            { level: '심각', text: 'main 브랜치 CI 실패 (frontend)' },
            { level: '주의', text: '7일 넘게 열린 PR 2건: #5, #6' }
          ]
        }
      ]
    }),
    get createIssue() {
      return mockCreateIssue;
    }
  }
}));

import { RepoHealthPanel } from '../components/RepoHealthPanel';

describe('RepoHealthPanel 이슈 등록', () => {
  beforeEach(() => mockCreateIssue.mockReset().mockResolvedValue({ number: 12, title: '', body: '' }));

  it('항목의 이슈 등록 버튼을 누르면 등급에 맞는 중요도와 점검 표식으로 이슈를 만든다', async () => {
    const user = userEvent.setup();
    const listener = vi.fn();
    window.addEventListener('issues-changed', listener);
    render(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} />);

    await user.click(await screen.findByRole('button', { name: 'main 브랜치 CI 실패 (frontend): 이슈 등록' }));

    const [repo, title, body, priority] = mockCreateIssue.mock.calls[0];
    expect([repo, title, priority]).toEqual(['deokbae-worker/movie', '[점검] main 브랜치 CI 실패 (frontend)', '높음']);
    expect(body).toContain('<!-- inspection: main 브랜치 CI 실패 -->');
    expect(await screen.findByRole('status')).toHaveTextContent('movie#12을(를) 등록했습니다');
    expect(listener).toHaveBeenCalled();
    // 목록이 새로 읽히기 전에도 바로 '등록됨'으로 바뀌어 다시 누를 수 없다
    expect(screen.getByRole('button', { name: /main 브랜치 CI 실패 \(frontend\): 등록된 이슈 movie#12로 이동/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'main 브랜치 CI 실패 (frontend): 이슈 등록' })).not.toBeInTheDocument();
    window.removeEventListener('issues-changed', listener);
  });

  it('같은 종류의 열린 이슈가 있으면 건수가 바뀌어도 다시 만들지 않는다', async () => {
    const existing: ApiIssue = {
      id: 7, title: '[점검] 7일 넘게 열린 PR 1건: #5', stage: 'pending', repo: 'deokbae-worker/movie', labels: [], priority: '낮음',
      body: '<!-- inspection: N일 넘게 열린 PR N건 -->'
    };
    render(<RepoHealthPanel issues={[existing]} onOpenIssue={vi.fn()} />);
    expect(await screen.findByRole('button', { name: '7일 넘게 열린 PR 2건: #5, #6: 등록된 이슈 movie#7로 이동' })).toBeInTheDocument();
  });

  it('종료된 이슈는 열린 이슈로 보지 않아 다시 등록할 수 있다', async () => {
    const closed: ApiIssue = {
      id: 3, title: '', stage: 'closed', repo: 'deokbae-worker/movie', labels: [], priority: '높음',
      body: '<!-- inspection: main 브랜치 CI 실패 -->'
    };
    render(<RepoHealthPanel issues={[closed]} onOpenIssue={vi.fn()} />);
    expect(await screen.findByRole('button', { name: 'main 브랜치 CI 실패 (frontend): 이슈 등록' })).toBeInTheDocument();
  });

  it('표식이 같은 열린 이슈가 있으면 등록됨 버튼으로 그 카드로 이동한다', async () => {
    const user = userEvent.setup();
    const onOpenIssue = vi.fn();
    const existing: ApiIssue = {
      id: 9, title: '[점검] main 브랜치 CI 실패 (backend)', stage: 'development', repo: 'deokbae-worker/movie', labels: [], priority: '높음',
      body: '<!-- inspection: main 브랜치 CI 실패 -->'
    };
    render(<RepoHealthPanel issues={[existing]} onOpenIssue={onOpenIssue} />);

    await user.click(await screen.findByRole('button', { name: /main 브랜치 CI 실패 \(frontend\): 등록된 이슈 movie#9로 이동/ }));
    expect(onOpenIssue).toHaveBeenCalledWith('deokbae-worker/movie', 9);
    expect(mockCreateIssue).not.toHaveBeenCalled();
  });

  it('위 요약은 저장소 등급이 아니라 등급별 항목 수를 보인다 (정상은 이상 없는 저장소 수)', async () => {
    render(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} />);
    const summary = await screen.findByRole('list', { name: '등급별 항목 수' });
    // 심각 1건·주의 1건이 있는 저장소 하나: 저장소 등급(심각)만 세면 주의가 빠진다
    expect(summary).toHaveTextContent('심각1');
    expect(summary).toHaveTextContent('경고-');
    expect(summary).toHaveTextContent('주의1');
    expect(summary).toHaveTextContent('정상-');
  });

  it('24시간 안에 자동으로 처리돼 닫힌 점검 이슈가 있으면 이슈 등록 대신 처리됨 링크를 보인다', async () => {
    const handled: ApiIssue = {
      id: 15, title: '', stage: 'closed', repo: 'deokbae-worker/movie', labels: [], priority: '높음',
      body: '<!-- inspection: main 브랜치 CI 실패 -->', closed_at: new Date(Date.now() - 3600_000).toISOString()
    };
    render(<RepoHealthPanel issues={[handled]} onOpenIssue={vi.fn()} />);
    const link = await screen.findByRole('link', { name: /main 브랜치 CI 실패 \(frontend\): 처리된 이슈 movie#15/ });
    expect(link).toHaveAttribute('href', 'https://github.com/deokbae-worker/movie/issues/15');
    expect(screen.queryByRole('button', { name: 'main 브랜치 CI 실패 (frontend): 이슈 등록' })).not.toBeInTheDocument();
  });
});

describe('RepoHealthPanel 자동 갱신', () => {
  it('점검 탭에 들어올 때마다(클릭·스와이프) 서버 캐시를 무시하고 최신으로 점검한다. 30초 안에 다시 들어오면 건너뛴다', async () => {
    const { api } = await import('../services/api');
    const get = vi.mocked(api.getRepoHealth);
    get.mockClear();
    const now = vi.spyOn(Date, 'now').mockReturnValue(1_000_000);
    const { rerender } = render(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} active />);
    await screen.findByText('deokbae-worker/movie'.split('/')[1]);
    expect(get).toHaveBeenLastCalledWith(true);
    expect(get).toHaveBeenCalledTimes(1);

    // 10초 뒤 현황으로 갔다가 다시 들어옴: 건너뜀
    rerender(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} active={false} />);
    now.mockReturnValue(1_010_000);
    rerender(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} active />);
    expect(get).toHaveBeenCalledTimes(1);

    // 1분 뒤 다시 들어옴: 새로 점검
    rerender(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} active={false} />);
    now.mockReturnValue(1_070_000);
    rerender(<RepoHealthPanel issues={[]} onOpenIssue={vi.fn()} active />);
    expect(get).toHaveBeenCalledTimes(2);
    now.mockRestore();
  });
});
