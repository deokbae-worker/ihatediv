import type { ApiIssue, ServerStatus } from './api';
import { issueRef } from './format';

export type AlertKind = '이상' | '긴급' | '병목';

export interface SecretaryAlert {
  kind: AlertKind;
  text: string;
}

// 에이전트 한 단계가 이 시간(분)을 넘겨 실행 중이면 지연으로 본다
export const SLOW_RUN_MINUTES = 30;

// PR 감시(CI·리뷰 반영·병합)가 이 시간(분)을 넘기면 지연으로 본다
export const SLOW_DELIVERY_MINUTES = 30;
// 남은 GitHub API 요청이 이보다 적으면 곧 모든 작업이 막힌다
export const GITHUB_LOW_REMAINING = 200;

// 에이전트가 처리해야 하는 단계 (실행·대기·PR 감시 어디에도 없으면 멈춘 것)
const AGENT_STAGES = new Set(['planning', 'development']);

const STAGE_NAMES: Record<string, string> = { planning: '기획 및 디자인', development: '개발 및 배포' };

interface SecretaryInput {
  issues: ApiIssue[];
  /** 서버 현황 (아직 못 받았으면 null) */
  status: ServerStatus | null;
  /** 서버 현황 조회 실패 여부 (백엔드가 꺼졌을 가능성) */
  statusFailed: boolean;
  /** 실시간 연결이 완전히 끊겼는지 (재연결 중은 제외) */
  wsDown: boolean;
  /** 현재 시각(ms). 테스트에서 고정하려고 받는다 */
  now: number;
}

/** 비서가 알릴 내용을 이상 → 긴급 → 병목 순으로 모은다 */
export function secretaryAlerts({ issues, status, statusFailed, wsDown, now }: SecretaryInput): SecretaryAlert[] {
  const alerts: SecretaryAlert[] = [];
  const ref = (i: ApiIssue) => issueRef(i.repo, i.id);

  // 이상: 서버·모델·연결 문제는 모든 작업을 멈추게 하므로 맨 위에 둔다
  if (statusFailed) alerts.push({ kind: '이상', text: '에이전트 서버에서 현황을 받지 못했습니다. 서버가 켜져 있는지 확인해 주세요.' });
  if (status && status.llm !== 'healthy') alerts.push({ kind: '이상', text: 'LM Studio(로컬 모델)가 응답하지 않습니다. 에이전트가 일을 하지 못합니다.' });
  if (wsDown) alerts.push({ kind: '이상', text: '실시간 연결이 끊겼습니다. 새로고침해 주세요.' });
  const remaining = status?.github_remaining;
  if (remaining != null && remaining < GITHUB_LOW_REMAINING) {
    alerts.push({ kind: '이상', text: `GitHub 요청 한도가 ${remaining}회 남았습니다. 소진되면 재설정(최대 1시간)까지 모든 작업이 멈춥니다.` });
  }

  // 긴급: 대표가 직접 해야 할 일과 중요도 높은 이슈
  const qa = issues.filter(i => i.stage === 'qa');
  if (qa.length > 0) alerts.push({ kind: '긴급', text: `QA 확인을 기다리는 이슈 ${qa.length}건: ${qa.map(ref).join(', ')}` });
  const high = issues.filter(i => i.priority === '높음' && i.stage !== 'closed');
  if (high.length > 0) alerts.push({ kind: '긴급', text: `중요도 높음 이슈 ${high.length}건: ${high.map(ref).join(', ')}` });

  if (status) {
    // 병목: 오래 실행 중인 단계
    const cur = status.current;
    if (cur) {
      const minutes = Math.floor((now / 1000 - cur.started_at) / 60);
      if (minutes >= SLOW_RUN_MINUTES) {
        alerts.push({ kind: '병목', text: `${issueRef(cur.repo, cur.issue)}의 ${STAGE_NAMES[cur.stage] ?? cur.stage} 단계가 ${minutes}분째 실행 중입니다.` });
      }
    }
    // 병목: 오래 걸리는 PR 감시 (CI 대기가 길거나 수정 라운드를 반복 중)
    for (const [key, since] of Object.entries(status.delivery_since ?? {})) {
      const minutes = Math.floor((now / 1000 - since) / 60);
      if (minutes >= SLOW_DELIVERY_MINUTES) {
        const [r, n] = key.split('#');
        alerts.push({ kind: '병목', text: `${issueRef(r, Number(n))}의 PR 감시(CI·리뷰 반영)가 ${minutes}분째 진행 중입니다.` });
      }
    }
    // 병목: 에이전트 단계에 있는데 실행·대기·PR 감시 어디에도 없는 이슈 (서버 재시작 등으로 흐름이 끊김)
    const active = new Set([...status.queued, ...status.deliveries, ...(cur ? [`${cur.repo}#${cur.issue}`] : [])]);
    const stalled = issues.filter(i => AGENT_STAGES.has(i.stage) && !active.has(`${i.repo}#${i.id}`));
    for (const i of stalled) {
      alerts.push({ kind: '병목', text: `${ref(i)}이(가) ${STAGE_NAMES[i.stage]} 칸에 있지만 처리 중인 작업이 없습니다. 칸을 다시 옮겨 시작해 주세요.` });
    }
  }

  return alerts;
}
