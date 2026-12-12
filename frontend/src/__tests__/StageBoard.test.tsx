import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { StageBoard } from '../components/StageBoard';
import { api, type ApiIssue } from '../services/api';

// 백엔드 API 클라이언트 목킹 (StageBoard가 실제 사용하는 서비스)
vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  return {
    ...actual,
    api: {
      getIssues: vi.fn().mockResolvedValue([]),
      getRepos: vi.fn().mockResolvedValue([]),
      createIssue: vi.fn(),
      updateStage: vi.fn().mockResolvedValue(undefined),
      updatePriority: vi.fn().mockResolvedValue(undefined)
    }
  };
});

const baseIssues: ApiIssue[] = [
  { id: 1, title: '낮은 일', stage: 'planning', repo: 'o/a', priority: '낮음', labels: [] },
  { id: 2, title: '급한 일', stage: 'planning', repo: 'o/a', priority: '높음', labels: [] },
  { id: 1, title: '다른 저장소 일', stage: 'qa', repo: 'o/b', priority: '보통', labels: [] }
];

// 상태를 가진 부모 (App이 하는 일을 흉내)
function Harness({ initial }: { initial: ApiIssue[] }) {
  const [issues, setIssues] = useState(initial);
  return <StageBoard issues={issues} setIssues={setIssues} />;
}

describe('StageBoard', () => {
  beforeEach(() => vi.clearAllMocks());

  it('10개의 단계별 컬럼이 표시된다', () => {
    render(<Harness initial={[]} />);
    for (const name of ['대기', '착수', '기획', '디자인', '개발', 'QA', '배포', '확인', '재고', '종료']) {
      expect(screen.getByText(name)).toBeInTheDocument();
    }
  });

  it('대시보드 영역이 접근성 이름과 함께 표시된다', () => {
    render(<Harness initial={[]} />);
    expect(screen.getByRole('region', { name: '대시보드' })).toBeInTheDocument();
  });

  it('이슈가 없을 때 빈 상태 메시지를 표시한다', () => {
    render(<Harness initial={[]} />);
    expect(screen.getAllByText('이슈가 없습니다').length).toBeGreaterThan(0);
  });

  it('같은 칸에서는 우선순위가 높은 이슈가 위에 온다', () => {
    render(<Harness initial={baseIssues} />);
    const cards = screen.getAllByRole('group');
    const planning = cards.filter(c => c.getAttribute('aria-label')?.includes('이슈 2') || c.getAttribute('aria-label')?.includes('낮은 일'));
    expect(planning[0]).toHaveAccessibleName('이슈 2: 급한 일');
  });

  it('우선순위를 바꾸면 저장소와 함께 API를 호출한다', async () => {
    const user = userEvent.setup();
    render(<Harness initial={baseIssues} />);
    await user.selectOptions(screen.getAllByLabelText('이슈 2 우선순위')[0], '낮음');
    expect(api.updatePriority).toHaveBeenCalledWith('o/a', 2, '낮음');
  });

  it('우선순위 변경이 실패하면 원래 값으로 되돌리고 오류를 알린다', async () => {
    vi.mocked(api.updatePriority).mockRejectedValueOnce(new Error('fail'));
    const user = userEvent.setup();
    render(<Harness initial={baseIssues} />);
    const select = screen.getAllByLabelText('이슈 2 우선순위')[0] as HTMLSelectElement;
    await user.selectOptions(select, '낮음');
    // dnd-kit도 안내용 status 영역을 만들므로 메시지 글자로 찾는다
    expect(await screen.findByText('우선순위 변경에 실패했습니다. 다시 시도해주세요.')).toBeInTheDocument();
    expect(select.value).toBe('높음');
  });

  it('선택 상자로 단계를 옮기면 저장소가 같은 번호의 다른 이슈는 그대로다', async () => {
    const user = userEvent.setup();
    render(<Harness initial={baseIssues} />);
    // 'o/a'의 1번 이슈만 이동해야 한다 (o/b의 1번은 qa에 남음)
    const selects = screen.getAllByLabelText('이슈 1 단계') as HTMLSelectElement[];
    const target = selects.find(s => s.value === 'planning')!;
    await user.selectOptions(target, 'development');
    expect(api.updateStage).toHaveBeenCalledWith('o/a', 1, 'development');
    expect(selects.find(s => s.value === 'qa')).toBeDefined();
  });
});
