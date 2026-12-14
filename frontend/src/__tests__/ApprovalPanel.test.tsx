import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApprovalPanel } from '../components/ApprovalPanel';
import { api } from '../services/api';

vi.mock('../services/api', () => ({
  api: {
    getApprovals: vi.fn(),
    respondApproval: vi.fn().mockResolvedValue(undefined)
  }
}));

describe('ApprovalPanel', () => {
  beforeEach(() => vi.clearAllMocks());

  it('대기 건이 없으면 아무것도 표시하지 않는다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([]);
    render(<ApprovalPanel />);
    await waitFor(() => expect(api.getApprovals).toHaveBeenCalled());
    expect(screen.queryByRole('region', { name: 'QA 대기' })).not.toBeInTheDocument();
  });

  it('종료 버튼을 누르면 종료로 응답하고 결과를 알린다', async () => {
    vi.mocked(api.getApprovals)
      .mockResolvedValueOnce([{ issue_number: 7, stage: 'deploy', requested_at: '', repo: 'deokbae-worker/ihatediv' }])
      .mockResolvedValue([]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.click(await screen.findByRole('button', { name: '종료' }));
    expect(api.respondApproval).toHaveBeenCalledWith(7, true, '', 'deokbae-worker/ihatediv');
    expect(await screen.findByRole('status')).toHaveTextContent('이슈 ihatediv#7을(를) 종료했습니다');
  });

  it('대기 버튼을 누르면 재작업(대기)으로 응답한다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([{ issue_number: 8, stage: 'deploy', requested_at: '' }]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.click(await screen.findByRole('button', { name: '대기' }));
    expect(api.respondApproval).toHaveBeenCalledWith(8, false, '', undefined);
  });

  it('저장소가 달라 번호가 같은 두 요청은 답변을 따로 받고 각자 저장소로 응답한다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([
      { issue_number: 1, stage: 'qa', requested_at: '', repo: 'o/a' },
      { issue_number: 1, stage: 'qa', requested_at: '', repo: 'o/b' }
    ]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    const boxes = await screen.findAllByRole('textbox', { name: /답변 또는 사유/ });
    await user.type(boxes[1], 'B만');
    expect(boxes[0]).toHaveValue('');
    await user.click(screen.getAllByRole('button', { name: '대기' })[1]);
    expect(api.respondApproval).toHaveBeenCalledWith(1, false, 'B만', 'o/b');
  });

  it('답변 칸에 적은 내용을 대기 응답과 함께 보낸다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([{ issue_number: 9, stage: 'qa', requested_at: '' }]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.type(await screen.findByRole('textbox', { name: /답변 또는 사유/ }), '사용자는 1인입니다');
    await user.click(screen.getByRole('button', { name: '대기' }));
    expect(api.respondApproval).toHaveBeenCalledWith(9, false, '사용자는 1인입니다', undefined);
  });
});

describe('ApprovalPanel 마지막 코멘트', () => {
  it('에이전트의 마지막 코멘트(질문)를 보여 준다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([{ issue_number: 2, stage: 'qa', requested_at: '', last_comment: '1. 목표는 무엇인가요?' }]);
    render(<ApprovalPanel />);
    expect(await screen.findByText('1. 목표는 무엇인가요?')).toBeInTheDocument();
  });
});

describe('ApprovalPanel 질문별 답변', () => {
  it('질문마다 답변칸을 두고 번호를 붙여 합쳐 보낸다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([
      { issue_number: 3, stage: 'qa', requested_at: '', last_comment: '## ❓ 온보딩 질문 (1차)\n\n1. 목표는?\n2. 사용자는?' }
    ]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.type(await screen.findByRole('textbox', { name: '1. 목표는?' }), '영화 예매');
    await user.click(screen.getByRole('button', { name: '대기' }));
    expect(api.respondApproval).toHaveBeenCalledWith(3, false, '1. 영화 예매\n2. (답변 없음)', undefined);
  });
});

describe('ApprovalPanel 처리 중 표시', () => {
  it('응답을 보내는 동안 버튼에 처리 중을 보여 주고 누를 수 없게 한다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([{ issue_number: 4, stage: 'qa', requested_at: '' }]);
    let finish: () => void = () => {};
    vi.mocked(api.respondApproval).mockImplementationOnce(() => new Promise<void>(resolve => { finish = resolve; }));
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.click(await screen.findByRole('button', { name: '대기' }));
    const busyButtons = await screen.findAllByRole('button', { name: '처리 중...' });
    expect(busyButtons[0]).toBeDisabled();
    finish();
  });
});
