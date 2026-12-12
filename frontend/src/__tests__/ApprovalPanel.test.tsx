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
    expect(screen.queryByRole('region', { name: '배포 승인 대기' })).not.toBeInTheDocument();
  });

  it('승인 버튼을 누르면 승인 API를 호출하고 결과를 알린다', async () => {
    vi.mocked(api.getApprovals)
      .mockResolvedValueOnce([{ issue_number: 7, stage: 'deploy', requested_at: '', repo: 'deokbae-worker/ihatediv' }])
      .mockResolvedValue([]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.click(await screen.findByRole('button', { name: '승인' }));
    expect(api.respondApproval).toHaveBeenCalledWith(7, true);
    expect(await screen.findByRole('status')).toHaveTextContent('이슈 ihatediv#7 배포를 승인했습니다');
  });

  it('거부 버튼을 누르면 거부로 호출한다', async () => {
    vi.mocked(api.getApprovals).mockResolvedValue([{ issue_number: 8, stage: 'deploy', requested_at: '' }]);
    const user = userEvent.setup();
    render(<ApprovalPanel />);
    await user.click(await screen.findByRole('button', { name: '거부' }));
    expect(api.respondApproval).toHaveBeenCalledWith(8, false);
  });
});
