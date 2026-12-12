import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from '../App';

// GitHub 서비스 목킹
vi.mock('../services/github', () => ({
  githubService: {
    fetchIssues: vi.fn().mockResolvedValue([]),
    getIssuesStats: vi.fn().mockResolvedValue({
      totalIssues: 0,
      completedIssues: 0,
      averageCompletionTime: '0시간',
      stageData: []
    })
  }
}));

describe('App', () => {
  it('헤더에 로고와 버전이 표시된다', () => {
    render(<App />);
    // 로고 이미지는 장식용(인접 워드마크가 이름을 제공)이므로 alt 없이 존재만 확인
    const logo = document.querySelector('header img');
    expect(logo).toBeInTheDocument();
    expect(screen.getByText('ihatediv')).toBeInTheDocument();
    // 버전은 package.json에서 주입되므로 특정 값이 아닌 형식으로 검사
    expect(screen.getByText(/^v\d+\.\d+\.\d+$/)).toBeInTheDocument();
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
