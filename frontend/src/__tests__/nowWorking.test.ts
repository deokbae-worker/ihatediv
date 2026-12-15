import { describe, expect, it } from 'vitest';
import type { ApiIssue, ServerStatus } from '../services/api';
import { describeWork } from '../services/nowWorking';

const issues: ApiIssue[] = [
  { id: 7, title: '스타일 기반: vanilla-extract 설정', stage: 'development', repo: 'deokbae-worker/CineHouse', priority: '보통', labels: [] },
  { id: 8, title: '테스트 기반 구성', stage: 'planning', repo: 'deokbae-worker/CineHouse', priority: '보통', labels: [] }
];
const base: ServerStatus = { llm: 'healthy', current: null, queued: [], deliveries: [], fixing: [] };

describe('describeWork', () => {
  it('지금 모델이 하는 작업을 담당자와 프로젝트·작업 제목으로 말한다', () => {
    const status = { ...base, current: { repo: 'deokbae-worker/CineHouse', issue: 7, stage: 'development', started_at: 0 } };
    expect(describeWork(status, issues)).toBe(
      '지금은 풀스택 개발자가 CineHouse 프로젝트의 스타일 기반: vanilla-extract 설정 작업을 하고 있어요.'
    );
  });

  it('기획 단계는 기획 및 디자인 담당자, PR 수정과 CI 대기도 한 문장으로 이어 말한다', () => {
    const status = {
      ...base,
      current: { repo: 'deokbae-worker/CineHouse', issue: 8, stage: 'planning', started_at: 0 },
      deliveries: ['deokbae-worker/CineHouse#7', 'deokbae-worker/CineHouse#9'],
      fixing: ['deokbae-worker/CineHouse#7']
    };
    expect(describeWork(status, issues)).toBe(
      '지금은 기획 및 디자인 담당자가 CineHouse 프로젝트의 테스트 기반 구성 작업을 하고 있고, ' +
        '풀스택 개발자가 CineHouse 프로젝트의 스타일 기반: vanilla-extract 설정 PR을 고치고 있고, ' +
        'CineHouse 프로젝트의 CineHouse#9 PR의 CI와 리뷰를 기다리고 있어요.'
    );
  });

  it('아무 일도 없으면 쉬고 있다고 한다', () => {
    expect(describeWork(base, issues)).toBe('지금은 쉬고 있어요.');
  });
});
