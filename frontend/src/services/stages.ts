// 이슈 단계(stage/* 라벨)의 화면 이름. 보드 칸 순서도 이 순서를 따른다 (대기 → 개발 → 배포 → QA → 종료, v2.0.0)
export const STAGE_NAMES: Record<string, string> = {
  pending: '대기',
  development: '개발',
  deploy: '배포',
  qa: 'QA',
  closed: '종료'
};

// 에이전트·서버가 처리하는 단계 (이 칸에 있는데 실행·대기·PR 감시 어디에도 없으면 멈춘 것)
export const AGENT_STAGES = new Set(['development', 'deploy']);

// 없앤 단계 라벨이 남은 이슈를 보일 칸 (옛 기획 및 디자인 → 개발. 서버가 처리할 때 라벨도 옮긴다)
const LEGACY_STAGES: Record<string, string> = { planning: 'development' };

/** 화면에서 쓸 단계 id (소문자, 옛 단계는 지금 단계로, 모르는 값은 대기) */
export function normalizeStage(stage?: string | null): string {
  const value = (stage ?? '').toLowerCase();
  const mapped = LEGACY_STAGES[value] ?? value;
  return mapped in STAGE_NAMES ? mapped : 'pending';
}
