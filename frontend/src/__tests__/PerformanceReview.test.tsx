import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { PerformanceReview } from '../components/PerformanceReview';

describe('PerformanceReview', () => {
  it('컴포넌트가 렌더링된다', () => {
    render(<PerformanceReview />);
    // 숨겨진 접근성 텍스트와 구분하기 위해 heading 역할로 조회
    expect(screen.getByRole('heading', { name: /성과 지표/ })).toBeInTheDocument();
  });

  it('요약 카드가 표시된다', () => {
    render(<PerformanceReview />);
    expect(screen.getByText('총 이슈')).toBeInTheDocument();
    expect(screen.getByText('완료율')).toBeInTheDocument();
  });

  it('단계별 분포 차트가 렌더링된다', () => {
    render(<PerformanceReview />);
    expect(screen.getByRole('heading', { name: '단계별 분포' })).toBeInTheDocument();
  });
});
