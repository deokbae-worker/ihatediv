import type { ServerStatus } from './api';
import { issueRef } from './format';

/** 현황판 아래 "지금 하는 일" 한 줄과, 누르면 이동할 이슈 */
export interface WorkLine {
  text: string;
  target: { repo: string; id: number } | null;
}

// 단계(기획·디자인은 그 안의 문서까지)별 담당자
const roleOf = (stage: string, step?: string | null) => {
  if (stage === 'planning') return step === 'design' ? 'UI/UX 디자이너' : '기획자 겸 디자이너';
  if (stage === 'pending') return '기획자 겸 디자이너';
  return '개발자';
};

// 번호 끝자리를 읽은 소리에 받침이 있으면 '을', 없으면 '를' (영·일·삼·육·칠·팔 → 을, 이·사·오·구 → 를. 예: #10을, #32를)
const objectParticle = (id: number) => ('013678'.includes(String(id % 10)) ? '을' : '를');

const parseKey = (key: string) => {
  const m = /^(.+)#(\d+)$/.exec(key.replace(/^bot:/, ''));
  return m ? { repo: m[1], id: Number(m[2]) } : null;
};

const line = (who: string, target: { repo: string; id: number }, doing: string): WorkLine => ({
  text: `지금은 ${who}가 ${issueRef(target.repo, target.id)}${objectParticle(target.id)} ${doing} 중입니다.`,
  target
});

/** 지금 하는 일 한 가지: 모델 작업 → PR 수정 → 자동 QA → PR의 CI 결과 기다림 순으로 가장 앞선 것만 말한다.
 *  QA 담당자는 병합 뒤 자동 QA가 실제로 돌 때만 나온다 (PR의 CI 대기는 개발 및 배포 단계의 일이다) */
export function describeWork(status: ServerStatus): WorkLine {
  const cur = status.current;
  if (cur) return line(roleOf(cur.stage, cur.step), { repo: cur.repo, id: cur.issue }, '작업');
  const fixing = (status.fixing ?? []).map(parseKey).find(Boolean);
  if (fixing) return line('개발자', fixing, '작업');
  const verifying = (status.verifying ?? []).map(parseKey).find(Boolean);
  if (verifying) return line('QA 담당자', verifying, '테스트');
  const verifyingKeys = new Set(status.verifying ?? []);
  const watching = status.deliveries.filter(k => !verifyingKeys.has(k)).map(parseKey).find(Boolean);
  if (watching) {
    return { text: `지금은 개발자가 ${issueRef(watching.repo, watching.id)}의 CI 결과를 기다리는 중입니다.`, target: watching };
  }
  return { text: '지금은 쉬고 있습니다.', target: null };
}
