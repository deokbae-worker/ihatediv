import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { KanbanBoard } from '../components/KanbanBoard';

// WebSocket 훅 목킹 (연결되지 않은 상태)
vi.mock('../hooks/useWebSocket', () => ({
  useWebSocket: () => ({
    isConnected: false,
    connect: vi.fn(),
    disconnect: vi.fn(),
  }),
}));

describe('KanbanBoard', () => {
  it('5개의 단계별 컬럼이 표시된다', () => {
    render(<KanbanBoard />);
    expect(screen.getByText('작업 대기')).toBeInTheDocument();
    expect(screen.getByText('기획 및 디자인')).toBeInTheDocument();
    expect(screen.getByText('개발')).toBeInTheDocument();
    expect(screen.getByText('QA')).toBeInTheDocument();
    expect(screen.getByText('배포')).toBeInTheDocument();
  });

  it('대시보드 컨테이너가 접근성 역할로 표시된다', () => {
    render(<KanbanBoard />);
    expect(screen.getByRole('application', { name: '대시보드' })).toBeInTheDocument();
  });

  it('이슈가 없을 때 빈 상태 메시지를 표시한다', () => {
    render(<KanbanBoard />);
    expect(screen.getAllByText('이슈가 없습니다').length).toBeGreaterThan(0);
  });
});
