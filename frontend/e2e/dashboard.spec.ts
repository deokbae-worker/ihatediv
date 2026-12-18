import { test, expect, type Page } from '@playwright/test';

// 화면 흐름만 검사하도록 API 응답을 가짜로 돌려준다 (실제 서버·GitHub에 접속하지 않는다)
const ISSUES = [
  { id: 1, title: '프로젝트 시작', stage: 'development', repo: 'deokbae-worker/movie', labels: [], priority: '높음', body: '첫 이슈' },
  { id: 2, title: '문서 정리', stage: 'closed', repo: 'deokbae-worker/movie', labels: [], priority: '보통', body: '' }
];

async function mockApi(page: Page) {
  await page.route('**/api/**', route => {
    const url = new URL(route.request().url());
    const json = (body: unknown) => route.fulfill({ json: body });
    switch (url.pathname) {
      case '/api/kickoff/questions':
        return json({ questions: [] });
      case '/api/status':
        return json({ llm: 'healthy', current: null, queued: [], deliveries: [] });
      case '/api/repos':
        return json({ repos: [{ name: 'new-app', full_name: 'deokbae-worker/new-app', private: false, known: false }] });
      case '/api/issue-activity':
        return json({
          comments: [{ user: 'bot', body: 'PR #9을 올렸습니다.', created_at: '2026-12-14T06:00:00' }],
          pulls: [{ number: 9, url: 'https://github.com/o/r/pull/9', state: 'open' }],
          timeline: { total_seconds: 1500, closed: false, stages: { pending: 60, kickoff: 240, development: 1200 } }
        });
      case '/api/issues':
        // 이슈 등록(POST)은 만든 번호를 돌려준다
        if (route.request().method() === 'POST') return json({ status: 'success', issue: { number: 3, title: '', body: '' } });
        return json({ issues: ISSUES, repos: ['deokbae-worker/movie'] });
      case '/api/repo-health':
        return json({
          checked_at: '2026-12-15T01:00:00Z',
          repos: [{
            repo: 'deokbae-worker/movie', url: 'https://github.com/deokbae-worker/movie', version: '0.1.0', release: 'v0.1.0',
            open_pull_count: 1, latest_pull: null, ci: 'none', level: '경고',
            findings: [{ level: '경고', text: 'main 브랜치에 CI 검사가 없습니다' }]
          }]
        });
      default:
        return json({});
    }
  });
}

test.beforeEach(async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
});

test('보드에 5단계 칸과 이슈 카드가 보이고, 상세 창에서 진행 기록을 본다', async ({ page }) => {
  await expect(page).toHaveTitle(/ihatediv/);
  const board = page.getByRole('region', { name: '대시보드' });
  for (const name of ['대기', '착수', '개발', 'QA', '종료']) {
    await expect(board.getByText(name, { exact: true }).first()).toBeVisible();
  }
  await page.getByRole('button', { name: '이슈 movie#1 상세 열기' }).click();
  const dialog = page.getByRole('dialog', { name: '이슈: movie#1' });
  await expect(dialog.getByRole('link', { name: 'PR #9' })).toBeVisible();
  // 소요 시간: 진행 중이면 지금까지의 경과를 단계별로 보인다
  await expect(dialog.getByRole('group', { name: '소요 시간' })).toContainText('지금까지 25분');
  await expect(dialog.getByText('PR #9을 올렸습니다.')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
});

test('착수 질문에 보기를 골라 답하면 패널이 사라진다', async ({ page }) => {
  // 기획자가 질문 하나를 보낸 상태. 답을 보내면 목록이 비워진다
  let answered: unknown = null;
  const question = { question: '목록을 어떻게 나눌까요?', options: ['페이지 번호', '더 보기 버튼'], recommended: 0 };
  await page.route('**/api/kickoff/questions', route =>
    route.fulfill({ json: { questions: answered ? [] : [{ repo: 'deokbae-worker/movie', issue_number: 1, requested_at: 'x', questions: [question] }] } })
  );
  await page.route('**/api/kickoff/answer', route => {
    answered = route.request().postDataJSON();
    return route.fulfill({ json: { status: 'success' } });
  });
  await page.reload();

  const panel = page.getByRole('region', { name: '착수 질문' });
  const group = panel.getByRole('group', { name: '1. 목록을 어떻게 나눌까요?' });
  // 기획자 추천이 미리 골라져 있다
  await expect(group.getByRole('radio', { name: /페이지 번호/ })).toBeChecked();
  await group.getByRole('radio', { name: /더 보기 버튼/ }).check();
  await panel.getByRole('button', { name: '답변 보내기' }).click();
  await expect(panel.getByRole('status')).toContainText('movie#1에 답했습니다');
  expect(answered).toEqual({ repo: 'deokbae-worker/movie', issue_number: 1, answers: ['더 보기 버튼'] });
  await expect(panel.getByRole('group', { name: '1. 목록을 어떻게 나눌까요?' })).toBeHidden();
});

test('처음 보는 저장소를 고르면 프로젝트 설정 양식이 나온다', async ({ page }) => {
  await page.getByRole('button', { name: '이슈 등록' }).click();
  const dialog = page.getByRole('dialog', { name: '등록' });
  await expect(dialog.getByRole('group', { name: '프로젝트 설정' })).toBeVisible();
  await expect(dialog.getByRole('checkbox', { name: 'vanilla-extract' })).toBeVisible();
});

test('비서를 누르면 알림이 열리고 Escape로 닫힌다', async ({ page }) => {
  const button = page.getByRole('button', { name: /^비서/ });
  await button.click();
  await expect(page.getByRole('region', { name: '비서 알림' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('region', { name: '비서 알림' })).toBeHidden();
  await expect(button).toBeFocused();
});

test('점검 탭에서 저장소 등급을 보고, 스크롤해도 탭이 위에 고정된다', async ({ page }) => {
  await page.getByRole('tab', { name: '점검' }).click();
  await expect(page).toHaveURL(/#inspect$/);
  const panel = page.getByRole('tabpanel', { name: '점검' });
  await expect(panel.getByRole('link', { name: 'movie' })).toBeVisible();
  await expect(panel.getByText('main 브랜치에 CI 검사가 없습니다')).toBeVisible();

  // 내용을 늘려 스크롤한 뒤에도 탭이 화면 맨 위에 보인다
  await page.evaluate(() => {
    document.body.style.minHeight = '3000px';
    window.scrollTo(0, 1500);
  });
  const box = await page.getByRole('tab', { name: '현황' }).boundingBox();
  expect(box && box.y).toBeLessThan(120);
});

test('비서의 점검 알림을 누르면 점검 탭의 해당 저장소로 이동해 초점을 준다', async ({ page }) => {
  await page.getByRole('button', { name: /^비서/ }).click();
  await page.getByRole('button', { name: /movie 경고/ }).click();
  await expect(page).toHaveURL(/#inspect$/);
  await expect(page.locator('#repo-deokbae-worker--movie')).toBeFocused();
});

test('점검 항목의 이슈 등록 버튼으로 바로 이슈를 만든다', async ({ page }) => {
  await page.getByRole('tab', { name: '점검' }).click();
  const request = page.waitForRequest(r => r.url().endsWith('/api/issues') && r.method() === 'POST');
  await page.getByRole('button', { name: 'main 브랜치에 CI 검사가 없습니다: 이슈 등록' }).click();
  const body = (await request).postDataJSON();
  expect(body).toMatchObject({ repo: 'deokbae-worker/movie', title: '[점검] main 브랜치에 CI 검사가 없습니다', priority: '보통' });
  await expect(page.getByRole('status').filter({ hasText: 'movie#3' })).toBeVisible();
});


test.describe('모바일', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  // 손가락으로 가로로 미는 동작 (Playwright에 스와이프 API가 없어 CDP 터치 이벤트로 보낸다)
  async function swipe(page: Page, fromX: number, toX: number, y: number) {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: fromX, y }] });
    for (let i = 1; i <= 10; i++) {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: fromX + ((toX - fromX) * i) / 10, y }] });
    }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  }

  test('화면을 좌우로 밀어 현황·점검 탭을 오간다', async ({ page }) => {
    const status = page.getByRole('tab', { name: '현황' });
    const inspect = page.getByRole('tab', { name: '점검' });
    await expect(status).toHaveAttribute('aria-selected', 'true');

    // 왼쪽으로 밀면 점검 탭
    await swipe(page, 340, 40, 260);
    await expect(inspect).toHaveAttribute('aria-selected', 'true');
    await expect(page).toHaveURL(/#inspect$/);
    await expect(page.getByRole('tabpanel', { name: '점검' }).getByRole('link', { name: 'movie' })).toBeVisible();

    // 오른쪽으로 밀면 다시 현황 탭
    await swipe(page, 40, 340, 260);
    await expect(status).toHaveAttribute('aria-selected', 'true');
    await expect(page.getByRole('region', { name: '현황판' })).toBeVisible();
  });

  test('현황 중간에서 점검으로 넘기면 미끄러지는 모션 없이 바로 맨 위로 간다', async ({ page }) => {
    // 현황을 길게 만들어 중간까지 내린다 (짧은 점검으로 넘기면 예전에는 높이가 서서히 줄며 화면이 위로 미끄러졌다)
    await page.evaluate(() => {
      const filler = document.createElement('div');
      filler.style.height = '3000px';
      document.getElementById('panel-status')?.appendChild(filler);
    });
    // 슬라이드 높이는 다음 프레임에 맞춰지므로, 문서가 길어진 뒤에 내린다
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeGreaterThan(3000);
    await expect
      .poll(() => page.evaluate(() => { window.scrollTo(0, 1500); return window.scrollY; }))
      .toBeGreaterThan(1000);

    await swipe(page, 340, 40, 300);
    await expect(page.getByRole('tab', { name: '점검' })).toHaveAttribute('aria-selected', 'true');
    // 높이는 전환 효과 없이 바뀌고, 화면은 곧바로 맨 위에 있다
    const transition = await page.evaluate(() => getComputedStyle(document.querySelector('.swiper-wrapper')!).transitionProperty);
    expect(transition).not.toContain('height');
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
  });

  test('탭을 누르면 그 탭의 슬라이드로 넘어간다', async ({ page }) => {
    await page.getByRole('tab', { name: '점검' }).tap();
    await expect(page.getByRole('tabpanel', { name: '점검' }).getByRole('link', { name: 'movie' })).toBeInViewport();
  });

  test('뒤로가기 버튼을 누르면 열린 상세 창만 닫히고 페이지는 그대로다', async ({ page }) => {
    await page.getByRole('button', { name: '이슈 movie#1 상세 열기' }).tap();
    const dialog = page.getByRole('dialog', { name: '이슈: movie#1' });
    await expect(dialog).toBeVisible();

    await page.goBack();
    await expect(dialog).toBeHidden();
    await expect(page.getByRole('region', { name: '현황판' })).toBeVisible();
  });

  test('X로 닫은 뒤 다시 열어도 뒤로가기 한 번에 닫힌다', async ({ page }) => {
    const open = page.getByRole('button', { name: '이슈 등록' });
    await open.tap();
    const dialog = page.getByRole('dialog', { name: '등록' });
    await dialog.getByRole('button', { name: '닫기' }).tap();
    await expect(dialog).toBeHidden();

    await open.tap();
    await expect(dialog).toBeVisible();
    await page.goBack();
    await expect(dialog).toBeHidden();
  });

  test('비서 알림 목록도 뒤로가기로 닫힌다', async ({ page }) => {
    await page.getByRole('button', { name: /^비서/ }).tap();
    await expect(page.getByRole('region', { name: '비서 알림' })).toBeVisible();
    await page.goBack();
    await expect(page.getByRole('region', { name: '비서 알림' })).toBeHidden();
  });
});
