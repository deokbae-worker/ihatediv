import { describe, it, expect, vi } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import App from '../App';

// 백엔드 API 클라이언트 목킹 (App이 실제 사용하는 서비스)
vi.mock('../services/api', () => ({
  PRIORITIES: ['높음', '보통', '낮음'],
  // 보관한 이슈 목록이 없는 첫 방문 상태로 둔다
  issueCache: { read: () => null, write: vi.fn() },
  api: {
    getIssues: vi.fn().mockResolvedValue([]),
    getStatus: vi.fn().mockResolvedValue({ llm: 'healthy', current: null, queued: [], deliveries: [] }),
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
});
