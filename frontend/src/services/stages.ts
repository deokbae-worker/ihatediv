// 이슈 단계(stage/* 라벨)의 화면 이름. 보드 칸 순서도 이 순서를 따른다 (대기 → 기획 및 디자인 → 개발 및 배포 → QA → 종료)
export const STAGE_NAMES: Record<string, string> = {
  pending: '대기',
  planning: '기획 및 디자인',
  development: '개발 및 배포',
  qa: 'QA',
  closed: '종료'
};

// 에이전트가 처리하는 단계 (이 칸에 있는데 실행·대기·PR 감시 어디에도 없으면 멈춘 것)
export const AGENT_STAGES = new Set(['planning', 'development']);
