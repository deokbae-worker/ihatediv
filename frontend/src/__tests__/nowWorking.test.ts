import { describe, expect, it } from 'vitest';
import type { ServerStatus } from '../services/api';
import { describeWork } from '../services/nowWorking';

const base: ServerStatus = { llm: 'healthy', current: null, queued: [], deliveries: [], fixing: [] };
const cur = (issue: number, stage: string, step?: string) => ({
  ...base,
  current: { repo: 'deokbae-worker/CineHouse', issue, stage, started_at: 0, step }
});

describe('describeWork', () => {
  it('기획(설계)은 기획자 겸 디자이너, 디자인 문서는 UI/UX 디자이너, 개발은 개발자가 작업 중이다', () => {
    expect(describeWork(cur(10, 'planning', 'planning')).text).toBe('지금은 기획자 겸 디자이너가 CineHouse#10을 작업 중입니다.');
    expect(describeWork(cur(10, 'planning', 'design')).text).toBe('지금은 UI/UX 디자이너가 CineHouse#10을 작업 중입니다.');
    expect(describeWork(cur(11, 'development')).text).toBe('지금은 개발자가 CineHouse#11을 작업 중입니다.');
    expect(describeWork(cur(11, 'development')).target).toEqual({ repo: 'deokbae-worker/CineHouse', id: 11 });
  });

  it('모델 작업이 없으면 PR 수정은 개발자, CI 대기는 개발자의 기다림, 자동 QA만 QA 담당자의 테스트로 말한다', () => {
    expect(describeWork({ ...base, fixing: ['deokbae-worker/CineHouse#7'], deliveries: ['deokbae-worker/CineHouse#7'] }).text).toBe(
      '지금은 개발자가 CineHouse#7을 작업 중입니다.'
    );
    expect(describeWork({ ...base, deliveries: ['deokbae-worker/CineHouse#7'] }).text).toBe(
      '지금은 개발자가 CineHouse#7의 CI 결과를 기다리는 중입니다.'
    );
    expect(
      describeWork({ ...base, deliveries: ['deokbae-worker/CineHouse#32'], verifying: ['deokbae-worker/CineHouse#32'] }).text
    ).toBe('지금은 QA 담당자가 CineHouse#32를 테스트 중입니다.');
  });

  it('아무 일도 없으면 쉬고 있다고 하고 이동할 이슈가 없다', () => {
    expect(describeWork(base)).toEqual({ text: '지금은 쉬고 있습니다.', target: null });
  });
});
