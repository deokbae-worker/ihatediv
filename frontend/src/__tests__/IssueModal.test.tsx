import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { IssueModal } from '../components/IssueModal';

// API 클라이언트 목킹 — getRepos(저장소 목록)와 createIssue(이슈 생성)만 필요
// vi.mock은 최상위로 호이스팅되므로 getter로 참조를 지연시킨다 (TDZ 방지)
const mockGetRepos = vi.fn();
const mockCreateIssue = vi.fn();
const mockCreateProject = vi.fn();

vi.mock('../services/api', () => ({
  PRIORITIES: ['높음', '보통', '낮음'],
  api: {
    get getRepos() {
      return mockGetRepos;
    },
    get createIssue() {
      return mockCreateIssue;
    },
    get createProject() {
      return mockCreateProject;
    }
  }
}));

const MOCK_REPOS = [
  { name: 'ihatediv', full_name: 'deokbae-worker/ihatediv', private: false },
  { name: 'other-repo', full_name: 'deokbae-worker/other-repo', private: true }
];

describe('IssueModal', () => {
  beforeEach(() => {
    mockGetRepos.mockReset().mockResolvedValue(MOCK_REPOS);
    mockCreateIssue.mockReset().mockResolvedValue({ number: 1, title: '테스트', body: '' });
  });

  it('저장소 → 제목 → 내용 순서로 입력 필드가 표시된다', () => {
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);

    const repoSelect = screen.getByLabelText('저장소');
    const titleInput = screen.getByLabelText('제목');
    const descTextarea = screen.getByLabelText('내용');

    expect(repoSelect).toBeInTheDocument();
    expect(titleInput).toBeInTheDocument();
    expect(descTextarea).toBeInTheDocument();

    // DOM 순서가 저장소 → 제목 → 내용인지 확인
    const fields = [repoSelect, titleInput, descTextarea];
    for (let i = 0; i < fields.length - 1; i++) {
      expect(fields[i].compareDocumentPosition(fields[i + 1])).toBe(
        Node.DOCUMENT_POSITION_FOLLOWING
      );
    }
  });

  it('저장소 셀렉터에 getRepos 응답이 표시된다', async () => {
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);

    // getRepos가 호출될 때까지 대기
    const select = await screen.findByRole('combobox');
    expect(mockGetRepos).toHaveBeenCalledTimes(1);

    // 옵션이 렌더링될 때까지 대기 (저장소가 로드되면 "불러오는 중" 옵션은 사라짐)
    // 옵션 표시 텍스트는 name만 사용 (deokbae-worker/ 제거)
    await screen.findByText('ihatediv');
    const options = select.querySelectorAll('option');
    expect(options.length).toBe(2); // 목킹된 저장소 2개
  });

  it('등록 버튼으로 제출하면 createIssue가 선택한 저장소·제목·내용으로 호출된다', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<IssueModal isOpen={true} onClose={onClose} />);

    // 저장소 선택 (두 번째 옵션)
    const select = await screen.findByRole('combobox');
    await user.selectOptions(select, 'deokbae-worker/other-repo');

    // 제목과 내용 입력
    await user.type(screen.getByLabelText('제목'), '새 기능 추가');
    await user.type(screen.getByLabelText('내용'), '설명 텍스트');

    // 등록 버튼 클릭
    await user.click(screen.getByRole('button', { name: '등록' }));

    // createIssue가 올바른 인자로 호출되었는지 확인 (저장소, 제목, 내용, 우선순위)
    expect(mockCreateIssue).toHaveBeenCalledWith(
      'deokbae-worker/other-repo',
      '새 기능 추가',
      '설명 텍스트',
      '보통'
    );
    // 제출 성공 시 onClose 호출
    expect(onClose).toHaveBeenCalled();
  });

  it('아는 저장소면 프로젝트 설정 양식이 보이지 않는다', async () => {
    mockGetRepos.mockResolvedValue(MOCK_REPOS.map(r => ({ ...r, known: true })));
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);
    await screen.findByRole('option', { name: 'ihatediv' });
    expect(screen.queryByRole('group', { name: '프로젝트 설정' })).not.toBeInTheDocument();
  });

  it('처음 보는 저장소면 프로젝트 설정 양식을 받아 함께 보낸다', async () => {
    const user = userEvent.setup();
    mockGetRepos.mockResolvedValue([{ name: 'movie', full_name: 'deokbae-worker/movie', private: false, known: false }]);
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);

    const form = await screen.findByRole('group', { name: '프로젝트 설정' });
    expect(form).toBeInTheDocument();
    await user.type(screen.getByLabelText('제목'), '프로젝트 시작');
    await user.type(screen.getByLabelText('서비스 개요'), '영화 OTT');
    await user.click(screen.getByRole('checkbox', { name: 'React' }));
    await user.click(screen.getByRole('checkbox', { name: 'Playwright' })); // 기본 선택을 해제
    await user.click(screen.getByRole('radio', { name: 'pnpm' }));
    await user.type(screen.getByLabelText('기타 스택 (쉼표로 구분)'), 'Three.js, GSAP');
    await user.type(screen.getByLabelText('디자인 레퍼런스 (한 줄에 하나, 주소나 설명)'), 'https://example.com');
    await user.click(screen.getByRole('button', { name: '등록' }));

    expect(mockCreateIssue).toHaveBeenCalledWith('deokbae-worker/movie', '프로젝트 시작', '', '보통', {
      overview: '영화 OTT',
      stack: ['TypeScript', 'Vitest', 'React', 'Three.js', 'GSAP'],
      package_manager: 'pnpm',
      features: '',
      design_refs: 'https://example.com',
      apis: ''
    });
  });

  it('닫기(✕) 버튼으로 모달을 닫을 수 있다', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<IssueModal isOpen={true} onClose={onClose} />);

    await user.click(screen.getByRole('button', { name: '닫기' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('취소 버튼으로 모달을 닫을 수 있다', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<IssueModal isOpen={true} onClose={onClose} />);

    await user.click(screen.getByRole('button', { name: '취소' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('제목이 없으면 등록 버튼이 비활성화된다', async () => {
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);

    // 저장소는 선택하되 제목이 없는 상태
    const select = await screen.findByRole('combobox');
    await userEvent.setup().selectOptions(select, 'deokbae-worker/ihatediv');

    const submitBtn = screen.getByRole('button', { name: '등록' });
    expect(submitBtn).toBeDisabled();
  });

  it('isOpen이 false면 아무것도 렌더링하지 않는다', () => {
    const { container } = render(<IssueModal isOpen={false} onClose={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('Escape 키로 닫힌다', async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<IssueModal isOpen onClose={onClose} />);
    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalled();
  });

  it('열리면 모달 안으로 포커스가 이동하고 Tab이 밖으로 나가지 않는다', async () => {
    const user = userEvent.setup();
    render(
      <>
        <button type="button">바깥 버튼</button>
        <IssueModal isOpen onClose={() => {}} />
      </>
    );
    const dialog = screen.getByRole('dialog');
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    for (let i = 0; i < 12; i++) await user.tab();
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
  });

  it('닫으면 열기 전 포커스 위치로 돌아간다', async () => {
    const { rerender } = render(
      <>
        <button type="button">열기</button>
        <IssueModal isOpen={false} onClose={() => {}} />
      </>
    );
    const trigger = screen.getByRole('button', { name: '열기' });
    trigger.focus();
    rerender(
      <>
        <button type="button">열기</button>
        <IssueModal isOpen onClose={() => {}} />
      </>
    );
    rerender(
      <>
        <button type="button">열기</button>
        <IssueModal isOpen={false} onClose={() => {}} />
      </>
    );
    expect(trigger).toHaveFocus();
  });

  it('저장소 목록을 불러오지 못하면 오류를 알린다', async () => {
    mockGetRepos.mockReset().mockRejectedValue(new Error('fail'));
    render(<IssueModal isOpen onClose={() => {}} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('저장소 목록을 불러오지 못했습니다');
  });

  it('중요도 버튼 묶음에 높음이 가장 먼저 시작된다는 안내가 연결돼 있다', () => {
    render(<IssueModal isOpen onClose={() => {}} />);
    expect(screen.getByRole('group', { name: '중요도' })).toHaveAccessibleDescription(/급한 일은 높음.*가장 먼저 시작/);
  });

  it('프로젝트 탭은 설명 문구 없이 바로 프로젝트 설정 칸을 보여 준다', async () => {
    const user = userEvent.setup();
    render(<IssueModal isOpen onClose={() => {}} />);
    await user.click(screen.getByRole('tab', { name: '프로젝트' }));
    expect(screen.getByRole('group', { name: '프로젝트 설정' })).toBeInTheDocument();
    expect(screen.queryByText(/고른 기술 스택으로/)).not.toBeInTheDocument();
    expect(screen.queryByText(/저장소를 새로 만들고/)).not.toBeInTheDocument();
  });

  it('우선순위 버튼이 선택 상태를 알린다', async () => {
    const user = userEvent.setup();
    render(<IssueModal isOpen onClose={() => {}} />);
    await user.click(screen.getByRole('button', { name: '높음' }));
    expect(screen.getByRole('button', { name: '높음' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: '보통' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('프로젝트 탭에서 저장소 이름이 규칙에 맞지 않으면 그 칸에 사유를 연결하고 초점을 옮긴다', async () => {
    const user = userEvent.setup();
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);
    await user.click(screen.getByRole('tab', { name: '프로젝트' }));
    expect(screen.getByRole('tab', { name: '프로젝트' })).toHaveAttribute('aria-selected', 'true');

    const name = screen.getByLabelText('저장소 이름');
    await user.type(name, '나쁜 이름');
    await user.click(screen.getByRole('button', { name: '프로젝트 만들기' }));
    expect(name).toHaveAttribute('aria-invalid', 'true');
    expect(name).toHaveAccessibleDescription(/영문·숫자/);
    expect(name).toHaveFocus();
    expect(mockCreateProject).not.toHaveBeenCalled();
  });

  it('프로젝트 탭에서 만들면 기본은 공개로, 고른 스택·디자인 레퍼런스와 함께 보낸다', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    mockCreateProject.mockReset().mockResolvedValue({ repo: 'deokbae-worker/movie', issue: { number: 1, title: '', body: '' } });
    render(<IssueModal isOpen={true} onClose={onClose} />);
    await user.click(screen.getByRole('tab', { name: '프로젝트' }));

    await user.type(screen.getByLabelText('저장소 이름'), 'movie');
    await user.type(screen.getByLabelText('서비스 개요'), '영화 앱');
    await user.click(screen.getByRole('checkbox', { name: 'Vue' }));
    await user.type(screen.getByLabelText(/디자인 레퍼런스/), 'https://ref.example');
    await user.click(screen.getByRole('button', { name: '프로젝트 만들기' }));

    const [name, isPrivate, project] = mockCreateProject.mock.calls[0];
    expect([name, isPrivate]).toEqual(['movie', false]);
    expect(project.stack).toContain('Vue');
    expect(project.overview).toBe('영화 앱');
    expect(project.design_refs).toBe('https://ref.example');
    expect(onClose).toHaveBeenCalled();
  });

  it('프로젝트 탭에서 백엔드와 외부 API(키 없이)를 함께 보낸다', async () => {
    const user = userEvent.setup();
    mockCreateProject.mockReset().mockResolvedValue({ repo: 'deokbae-worker/movie', issue: { number: 1, title: '', body: '' } });
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);
    await user.click(screen.getByRole('tab', { name: '프로젝트' }));

    await user.type(screen.getByLabelText('저장소 이름'), 'movie');
    await user.click(screen.getByRole('checkbox', { name: 'Supabase' }));
    const apis = screen.getByRole('textbox', { name: /외부 API/ });
    // 키를 적지 말라는 안내가 입력칸 설명으로 연결된다
    expect(apis).toHaveAccessibleDescription(/API 키는 적지 마세요/);
    await user.type(apis, 'TMDB https://developer.themoviedb.org');
    await user.click(screen.getByRole('button', { name: '프로젝트 만들기' }));

    const project = mockCreateProject.mock.calls[0][2];
    expect(project.stack).toContain('Supabase');
    expect(project.apis).toBe('TMDB https://developer.themoviedb.org');
  });

  it('등록 종류 탭은 좌우 화살표로 옮긴다', async () => {
    const user = userEvent.setup();
    render(<IssueModal isOpen={true} onClose={vi.fn()} />);
    screen.getByRole('tab', { name: '이슈' }).focus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: '프로젝트' })).toHaveFocus();
    expect(screen.getByRole('tabpanel', { name: '프로젝트' })).toBeInTheDocument();
  });

  it('뒤로가기(모바일 뒤로가기 버튼)를 누르면 창이 닫힌다', async () => {
    const onClose = vi.fn();
    render(<IssueModal isOpen={true} onClose={onClose} />);
    window.history.back();
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
  });

  it('X로 닫으면 열 때 넣은 방문 기록을 빼서, 다음 뒤로가기가 한 번에 동작한다', async () => {
    const before = window.history.state?.popup;
    const { rerender } = render(<IssueModal isOpen={true} onClose={vi.fn()} />);
    // 열면 같은 주소로 새 팝업 표식이 붙은 기록이 하나 쌓인다
    const opened = window.history.state?.popup;
    expect(opened).toBeDefined();
    expect(opened).not.toBe(before);

    // X를 누르면 부모가 isOpen을 false로 바꾼다 → 열기 전 기록으로 돌아간다
    rerender(<IssueModal isOpen={false} onClose={vi.fn()} />);
    await waitFor(() => expect(window.history.state?.popup).toBe(before));
  });
});

describe('IssueModal 스크롤 잠금', () => {
  it('팝업이 열린 동안 뒤 화면이 스크롤되지 않고, 닫으면 원래대로 돌아온다', () => {
    document.documentElement.style.overflow = '';
    const { rerender } = render(<IssueModal isOpen onClose={() => {}} />);
    expect(document.documentElement.style.overflow).toBe('hidden');
    rerender(<IssueModal isOpen={false} onClose={() => {}} />);
    expect(document.documentElement.style.overflow).toBe('');
  });
});
