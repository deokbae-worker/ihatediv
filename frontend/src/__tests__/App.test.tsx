import { describe, it, expect, vi } from 'vitest';
import { render, screen, act, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../App';

// 백엔드 API 클라이언트 목킹 (App이 실제 사용하는 서비스)
vi.mock('../services/api', () => ({
  PRIORITIES: ['높음', '보통', '낮음'],
  HEALTH_LEVELS: ['심각', '경고', '주의', '정상'],
  // 보관한 이슈 목록이 없는 첫 방문 상태로 둔다
  issueCache: { read: () => null, write: vi.fn() },
  api: {
    getIssues: vi.fn().mockResolvedValue([]),
    getStatus: vi.fn().mockResolvedValue({ llm: 'healthy', current: null, queued: [], deliveries: [] }),
    getRepoHealth: vi.fn().mockResolvedValue({
      checked_at: '2026-12-15T01:00:00Z',
      repos: [
        {
          repo: 'deokbae-worker/CineHouse', url: 'https://github.com/deokbae-worker/CineHouse', version: '0.1.0', release: 'v0.1.0',
          open_pull_count: 0, latest_pull: { number: 9, title: '프로젝트 시작', url: 'https://github.com/x/pull/9', state: 'merged', created_at: '' },
          ci: 'failure', level: '심각', findings: [{ level: '심각', text: 'main 브랜치 CI 실패 (frontend)' }]
        }
      ]
    }),
    getRepos: vi.fn().mockResolvedValue([]),
    createIssue: vi.fn(),
    updateStage: vi.fn()
  }
}));

describe('App', () => {
  it('헤더에 로고가 표시된다', () => {
    render(<App />);
    // Teko 폰트 텍스트 로고 확인
    expect(screen.getByText('ihatediv')).toBeInTheDocument();
  });

  it('현황판 섹션이 표시된다', () => {
    render(<App />);
    expect(screen.getByLabelText('현황판')).toBeInTheDocument();
  });

  it('이슈 등록 플로팅 버튼이 표시된다', () => {
    render(<App />);
    expect(screen.getByRole('button', { name: '이슈 등록' })).toBeInTheDocument();
  });

  it('맨 위로 버튼은 스크롤을 내렸을 때만 보인다', () => {
    render(<App />);
    expect(screen.queryByRole('button', { name: '맨 위로' })).not.toBeInTheDocument();
    act(() => {
      Object.defineProperty(window, 'scrollY', { value: 500, configurable: true });
      window.dispatchEvent(new Event('scroll'));
    });
    expect(screen.getByRole('button', { name: '맨 위로' })).toBeInTheDocument();
    act(() => {
      Object.defineProperty(window, 'scrollY', { value: 0, configurable: true });
      window.dispatchEvent(new Event('scroll'));
    });
    expect(screen.queryByRole('button', { name: '맨 위로' })).not.toBeInTheDocument();
  });

  it('헤더는 스크롤해도 맨 위에 고정된다', () => {
    render(<App />);
    expect(screen.getByRole('banner')).toHaveClass('sticky', 'top-0');
  });

  it('현황·점검 탭을 헤더 안에 두고, 점검 탭에서 저장소 등급과 이상 항목을 보여 준다', async () => {
    const user = userEvent.setup();
    render(<App />);
    const header = screen.getByRole('banner');
    const status = within(header).getByRole('tab', { name: '현황' });
    expect(status).toHaveAttribute('aria-selected', 'true');

    // 키보드: 오른쪽 화살표로 점검 탭으로 옮긴다
    status.focus();
    await user.keyboard('{ArrowRight}');
    const inspect = screen.getByRole('tab', { name: '점검' });
    expect(inspect).toHaveAttribute('aria-selected', 'true');
    expect(inspect).toHaveFocus();
    expect(window.location.hash).toBe('#inspect');

    const panel = screen.getByRole('tabpanel', { name: '점검' });
    expect(await within(panel).findByRole('link', { name: 'CineHouse' })).toBeInTheDocument();
    expect(within(panel).getByText('v0.1.0')).toBeInTheDocument();
    expect(within(panel).getByText(/main 브랜치 CI 실패/)).toBeInTheDocument();
    // 두 탭은 좌우 슬라이드로 함께 있고, 보이지 않는 현황 슬라이드는 inert로 조작·스크린 리더에서 빠진다
    expect(screen.getByRole('tabpanel', { name: '현황', hidden: true })).toHaveAttribute('inert');
    expect(panel).not.toHaveAttribute('inert');

    await user.click(status);
    expect(screen.getByRole('region', { name: '현황판' })).toBeInTheDocument();
    expect(screen.getByRole('tabpanel', { name: '현황' })).not.toHaveAttribute('inert');
    expect(screen.getByRole('tabpanel', { name: '점검', hidden: true })).toHaveAttribute('inert');
    expect(window.location.hash).toBe('');
  });
});

describe('App 현황 탭 자동 갱신', () => {
  it('점검에서 현황 탭으로 돌아오면 이슈 목록을 다시 읽는다', async () => {
    const { api } = await import('../services/api');
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('tab', { name: '점검' }));
    const before = vi.mocked(api.getIssues).mock.calls.length;
    await user.click(screen.getByRole('tab', { name: '현황' }));
    await vi.waitFor(() => expect(vi.mocked(api.getIssues).mock.calls.length).toBeGreaterThan(before), { timeout: 3000 });
  });
});
