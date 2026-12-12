import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from '../App';

// polling 훅 목킹 (실제 타이머 동작 방지)
vi.mock('../hooks/usePolling', () => ({
  usePolling: () => ({ isPolling: false, lastUpdated: null })
}));

// 백엔드 API 클라이언트 목킹 (App이 실제 사용하는 서비스)
vi.mock('../services/api', () => ({
  api: {
    getIssues: vi.fn().mockResolvedValue([]),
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
});
