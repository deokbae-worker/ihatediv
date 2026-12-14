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
      case '/api/issues':
        return json({ issues: ISSUES, repos: ['deokbae-worker/movie'] });
      case '/api/approvals':
        return json({ approvals: [] });
      case '/api/status':
        return json({ llm: 'healthy', current: null, queued: [], deliveries: [] });
      case '/api/repos':
        return json({ repos: [{ name: 'new-app', full_name: 'deokbae-worker/new-app', private: false, known: false }] });
      case '/api/issue-activity':
        return json({
          comments: [{ user: 'bot', body: 'PR #9을 올렸습니다.', created_at: '2026-12-14T06:00:00' }],
          pulls: [{ number: 9, url: 'https://github.com/o/r/pull/9', state: 'open' }]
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
  for (const name of ['대기', '기획 및 디자인', '개발 및 배포', 'QA', '종료']) {
    await expect(board.getByText(name, { exact: true }).first()).toBeVisible();
  }
  await page.getByRole('button', { name: '이슈 movie#1 상세 열기' }).click();
  const dialog = page.getByRole('dialog', { name: '이슈 movie#1' });
  await expect(dialog.getByRole('link', { name: 'PR #9' })).toBeVisible();
  await expect(dialog.getByText('PR #9을 올렸습니다.')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
});

test('처음 보는 저장소를 고르면 새 프로젝트 양식이 나온다', async ({ page }) => {
  await page.getByRole('button', { name: '이슈 등록' }).click();
  const dialog = page.getByRole('dialog', { name: '이슈 등록' });
  await expect(dialog.getByRole('group', { name: '새 프로젝트 설정' })).toBeVisible();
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
