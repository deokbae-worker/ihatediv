import { test, expect } from '@playwright/test';

test.describe('기본 흐름 테스트', () => {
  test('메인 페이지가 정상 로드된다', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('h1')).toContainText('ihatediv');
  });

  test('탭 내비게이션이 동작한다', async ({ page }) => {
    await page.goto('/');
    
    const kanbanTab = page.locator('button', { hasText: '작업보드' });
    const flowTab = page.locator('button', { hasText: '흐름도' });
    const performanceTab = page.locator('button', { hasText: '성과 지표' });
    
    await kanbanTab.click();
    await expect(kanbanTab).toHaveClass(/active/);
    
    await flowTab.click();
    await expect(flowTab).toHaveClass(/active/);
    
    await performanceTab.click();
    await expect(performanceTab).toHaveClass(/active/);
  });
});
