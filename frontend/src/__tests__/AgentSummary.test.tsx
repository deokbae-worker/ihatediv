import { describe, it, expect, vi } from 'vitest';
import userEvent from '@testing-library/user-event';
import { render, screen, within } from '@testing-library/react';
import { AgentSummary } from '../components/AgentSummary';
import type { ApiIssue } from '../services/api';

const issue = (id: number, stage: string): ApiIssue => ({ id, title: `t${id}`, stage, repo: 'o/r', labels: [], priority: '보통' });

describe('AgentSummary (현황판)', () => {
  it('대기 / 작업 / 종료 세 칸이고 숫자만 보여 주며 0건은 -로 표시한다', () => {
    render(<AgentSummary issues={[]} onSelect={vi.fn()} />);
    const board = screen.getByRole('region', { name: '현황판' });
    for (const name of ['대기', '작업', '종료']) {
      const label = within(board).getByText(name);
      expect(label.parentElement).toHaveTextContent(`${name}-`);
    }
    expect(within(board).queryByText('착수')).not.toBeInTheDocument();
  });

  it('작업에는 기획 및 디자인, 개발 및 배포, QA 단계가 합산된다', () => {
    render(
      <AgentSummary issues={[issue(1, 'pending'), issue(2, 'planning'), issue(3, 'development'), issue(4, 'qa'), issue(5, 'closed'), issue(6, 'closed')]} onSelect={vi.fn()} />
    );
    const board = screen.getByRole('region', { name: '현황판' });
    expect(within(board).getByText('대기').parentElement).toHaveTextContent('대기1');
    expect(within(board).getByText('작업').parentElement).toHaveTextContent('작업3');
    expect(within(board).getByText('종료').parentElement).toHaveTextContent('종료2');
  });

  it('칸을 누르면 보드의 해당 칸으로 이동한다 (작업은 기획 및 디자인 칸)', async () => {
    const onSelect = vi.fn();
    render(<AgentSummary issues={[issue(1, 'pending')]} onSelect={onSelect} />);
    await userEvent.click(screen.getByRole('button', { name: /^작업 0건/ }));
    expect(onSelect).toHaveBeenCalledWith('stage-planning');
    await userEvent.click(screen.getByRole('button', { name: /^대기 1건/ }));
    expect(onSelect).toHaveBeenLastCalledWith('stage-pending');
  });
});
