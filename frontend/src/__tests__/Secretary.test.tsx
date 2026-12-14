import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ApiIssue, ServerStatus } from '../services/api';
import { secretaryAlerts } from '../services/secretary';

vi.mock('../services/api', () => ({
  api: {
    getStatus: vi.fn().mockResolvedValue({ llm: 'unhealthy', current: null, queued: [], deliveries: [] })
  }
}));

import { Secretary } from '../components/Secretary';

const issue = (id: number, stage: string, priority: ApiIssue['priority'] = '보통'): ApiIssue => ({
  id, title: `이슈 ${id}`, stage, repo: 'deokbae-worker/CineHouse', labels: [], priority
});

const idle: ServerStatus = { llm: 'healthy', current: null, queued: [], deliveries: [] };
const base = { statusFailed: false, wsDown: false, now: 0 };

describe('secretaryAlerts', () => {
  it('문제가 없으면 알림이 없다', () => {
    expect(secretaryAlerts({ ...base, issues: [issue(1, 'pending')], status: idle })).toEqual([]);
  });

  it('개발 칸에 있지만 처리 중인 작업이 없으면 병목으로 알린다', () => {
    const alerts = secretaryAlerts({ ...base, issues: [issue(1, 'development')], status: idle });
    expect(alerts).toEqual([expect.objectContaining({ kind: '병목', text: expect.stringContaining('CineHouse#1') })]);
  });

  it('PR 감시 중이거나 줄 서 있는 이슈는 멈춘 것으로 보지 않는다', () => {
    const status = { ...idle, queued: ['deokbae-worker/CineHouse#1'], deliveries: ['deokbae-worker/CineHouse#2'] };
    expect(secretaryAlerts({ ...base, issues: [issue(1, 'planning'), issue(2, 'development')], status })).toEqual([]);
  });

  it('오래 실행 중인 단계는 지연으로 알린다', () => {
    const status = { ...idle, current: { repo: 'deokbae-worker/CineHouse', issue: 1, stage: 'development', started_at: 0 } };
    const alerts = secretaryAlerts({ ...base, now: 45 * 60 * 1000, issues: [issue(1, 'development')], status });
    expect(alerts).toEqual([expect.objectContaining({ kind: '병목', text: expect.stringContaining('45분째') })]);
  });

  it('오래 걸리는 PR 감시와 GitHub 요청 한도 임박을 알린다', () => {
    const status = { ...idle, deliveries: ['deokbae-worker/CineHouse#1'], delivery_since: { 'deokbae-worker/CineHouse#1': 0 }, github_remaining: 50 };
    const alerts = secretaryAlerts({ ...base, now: 40 * 60 * 1000, issues: [issue(1, 'development')], status });
    expect(alerts.map(a => a.kind)).toEqual(['이상', '병목']);
    expect(alerts[0].text).toContain('50회');
    expect(alerts[1].text).toContain('CineHouse#1의 PR 감시');
  });

  it('이상을 긴급보다 먼저 알린다 (LLM 꺼짐, QA 대기, 중요도 높음)', () => {
    const alerts = secretaryAlerts({ ...base, issues: [issue(3, 'qa'), issue(4, 'pending', '높음')], status: { ...idle, llm: 'unhealthy' } });
    expect(alerts.map(a => a.kind)).toEqual(['이상', '긴급', '긴급']);
  });
});

describe('Secretary', () => {
  it('비서 버튼을 누르면 알림 목록이 열리고 Escape로 닫힌다', async () => {
    const user = userEvent.setup();
    render(<Secretary issues={[]} wsDown={false} />);

    const button = await screen.findByRole('button', { name: '비서: 알림 1건' });
    expect(button).toHaveAttribute('aria-expanded', 'false');

    await user.click(button);
    expect(screen.getByRole('region', { name: '비서 알림' })).toHaveTextContent('LM Studio');

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('region', { name: '비서 알림' })).not.toBeInTheDocument();
    expect(button).toHaveFocus();
  });
});
