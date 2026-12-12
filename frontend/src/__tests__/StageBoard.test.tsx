import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { StageBoard } from '../components/StageBoard';

// WebSocket 훅 목킹 (연결되지 않은 상태)
vi.mock('../hooks/useWebSocket', () => ({
  useWebSocket: () => ({
    isConnected: false,
    connect: vi.fn(),
    disconnect: vi.fn(),
  }),
}));

// 백엔드 API 클라이언트 목킹 (StageBoard가 실제 사용하는 서비스)
vi.mock('../services/api', () => ({
  api: {
    getIssues: vi.fn().mockResolvedValue([]),
    getRepos: vi.fn().mockResolvedValue([]),
    createIssue: vi.fn(),
    updateStage: vi.fn()
  }
}));

describe('StageBoard', () => {
  it('10개의 단계별 컬럼이 표시된다', () => {
    render(<StageBoard />);
    // 10단계 시스템: 대기, 착수, 기획, 디자인, 개발, QA, 배포, 확인, 재고, 종료
    expect(screen.getByText('대기')).toBeInTheDocument();
    expect(screen.getByText('착수')).toBeInTheDocument();
    expect(screen.getByText('기획')).toBeInTheDocument();
    expect(screen.getByText('디자인')).toBeInTheDocument();
    expect(screen.getByText('개발')).toBeInTheDocument();
    expect(screen.getByText('QA')).toBeInTheDocument();
    expect(screen.getByText('배포')).toBeInTheDocument();
    expect(screen.getByText('확인')).toBeInTheDocument();
    expect(screen.getByText('재고')).toBeInTheDocument();
    expect(screen.getByText('종료')).toBeInTheDocument();
  });

  it('대시보드 컨테이너가 접근성 역할로 표시된다', () => {
    render(<StageBoard />);
    expect(screen.getByRole('application', { name: '대시보드' })).toBeInTheDocument();
  });

  it('이슈가 없을 때 빈 상태 메시지를 표시한다', () => {
    render(<StageBoard />);
    expect(screen.getAllByText('이슈가 없습니다').length).toBeGreaterThan(0);
  });
});
