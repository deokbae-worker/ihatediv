import type { ApiIssue, ServerStatus } from './api';
import { displayRepo, issueRef } from './format';

// 단계별 담당자 (대기 검토·기획·디자인은 기획 및 디자인 담당자, 개발은 풀스택 개발자)
const ROLE: Record<string, string> = {
  pending: '기획 및 디자인 담당자',
  planning: '기획 및 디자인 담당자',
  development: '풀스택 개발자'
};

// "저장소#번호" 키로 이슈 제목을 찾는다 (없으면 번호만 보인다)
const titleOf = (issues: ApiIssue[], repo: string, id: number) =>
  issues.find(i => i.repo === repo && i.id === id)?.title;

// "저장소#번호"(봇 PR은 bot: 머리말)를 "CineHouse 프로젝트의 제목"처럼 읽기 쉬운 말로 바꾼다
const describeKey = (issues: ApiIssue[], key: string) => {
  const m = /^(.+)#(\d+)$/.exec(key.replace(/^bot:/, ''));
  if (!m) return null;
  const [repo, id] = [m[1], Number(m[2])];
  const title = titleOf(issues, repo, id);
  return `${displayRepo(repo)} 프로젝트의 ${title ?? issueRef(repo, id)}`;
};

/** 현황판 아래 "지금 하는 일" 한 문장. 모델 작업 → PR 수정 → CI·리뷰 대기 순으로 이어 말하고, 아무 일도 없으면 쉬고 있다고 한다 */
export function describeWork(status: ServerStatus, issues: ApiIssue[]): string {
  const lines: string[] = [];
  const cur = status.current;
  if (cur) {
    const role = ROLE[cur.stage] ?? '담당자';
    lines.push(`${role}가 ${describeKey(issues, `${cur.repo}#${cur.issue}`)} 작업을 하고 있어요.`);
  }
  const fixing = new Set(status.fixing ?? []);
  for (const key of fixing) {
    const what = describeKey(issues, key);
    if (what) lines.push(`풀스택 개발자가 ${what} PR을 고치고 있어요.`);
  }
  for (const key of status.deliveries) {
    const what = describeKey(issues, key);
    // 고치는 중인 PR은 위에서 말했으므로 기다림으로 다시 말하지 않는다
    if (what && !fixing.has(key)) lines.push(`${what} PR의 CI와 리뷰를 기다리고 있어요.`);
  }
  if (lines.length === 0) return '지금은 쉬고 있어요.';
  // 여러 일은 "~하고 있고, ~하고 있어요."처럼 한 문장으로 잇는다
  return `지금은 ${lines.map((l, i) => (i < lines.length - 1 ? l.replace(/있어요\.$/, '있고,') : l)).join(' ')}`;
}
