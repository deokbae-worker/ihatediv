import type { ApiIssue } from './api';

// 같은 항목의 이슈를 다시 만들지 않도록 본문에 남기는 표식.
// 바뀌는 부분(: 또는 ( 뒤의 PR 번호·검사 이름)은 빼고, 건수·일수 같은 숫자는 N으로 바꿔 항목 종류만 남긴다 (서버 inspection_fix.finding_key와 같은 규칙)
export const findingKey = (text: string) => text.split(/[:(]/)[0].replace(/\d+(\.\d+)*/g, 'N').trim();
export const findingMarker = (text: string) => `<!-- inspection: ${findingKey(text)} -->`;

// 처리돼 닫힌 점검 이슈를 "처리됨"으로 보는 기간 (서버의 재등록 대기 24시간과 같다)
export const HANDLED_WINDOW_MS = 24 * 60 * 60 * 1000;

/** 점검 항목을 맡은 이슈: 열린 이슈(open) 또는 24시간 안에 처리돼 닫힌 이슈(handled). 아무도 안 맡았으면 undefined */
export function findingIssue(
  issues: ApiIssue[],
  repo: string,
  text: string,
  now: number
): { issue: ApiIssue; state: 'open' | 'handled' } | undefined {
  const marker = findingMarker(text);
  const same = issues.filter(i => i.repo === repo && (i.body ?? '').includes(marker));
  const open = same.find(i => i.stage !== 'closed');
  if (open) return { issue: open, state: 'open' };
  const handled = same.find(i => !!i.closed_at && now - Date.parse(i.closed_at) < HANDLED_WINDOW_MS);
  return handled ? { issue: handled, state: 'handled' } : undefined;
}
