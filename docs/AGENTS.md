# ihatediv Agents

이 문서는 ihatediv 프로젝트의 에이전트 구조 및 각 단계별 담당자를 설명합니다.

## 에이전트 구조

```
┌─────────────────────────────────────┐
│  외부사용자 (수정 요청 전달)        │
│  - 웹/모바일에서 접근               │
└───────────────┬───────────────────┘
                │ (수정 요청)
         ┌──────▼──────┐
         │  GitHub      │ ← 이슈/PR 생성, 라벨 변경
         │  Issues/PR   │
         └──────┬──────┘
                │ (웹훅: 라벨 변경 감지)
         ┌──────▼──────┐
         │  FastAPI     │ ← 오케스트레이터: 라벨 → 에이전트 매핑
         │  (Mac Mini)  │
         └──────┬──────┘
                │ (에이전트 트리거)
    ┌───────────┼───────────┬───────────┐
    ▼           ▼           ▼           ▼
기획/디자인   개발         QA          배포
에이전트    에이전트     에이전트    에이전트
(Qwen4)    (Qwen4)      (Qwen4)    (Qwen4)
```

## 단계별 담당자

### 1. 기획 에이전트 (Planning Agent)
**직무 설명서**: [docs/agents/planning.md](docs/agents/planning.md)

- 이슈내용분석 및 설계문서생성
- user story 정의 및 acceptance criteria 수립
- technical approach notes 작성

### 2. 디자인 에이전트 (Design Agent)
**직무 설명서**: [docs/agents/design.md](docs/agents/design.md)

- UI/UX 디자인 (와이어프레임, 목업)
- 색상, typography, spacing 등디자인 specification
- interaction state 및 accessibility 고려

### 3. 개발 에이전트 (Development Agent)
**직무 설명서**: [docs/agents/developer.md](docs/agents/developer.md)

- 프론트엔드 (React + Vite)및 백엔드 (FastAPI) 통합 구현
- UI/UX 및 API/로직을 한 사람이 책임지는 통합 개발
- 코드구현 및 PR 생성

### 4. QA에이전트 (QA Agent)
**직무 설명서**: [docs/agents/qa.md](docs/agents/qa.md)

- 코드리뷰 및 테스트자동화
- pnpm test, npm test 등 실행
- pass/fail 판단 및 feedback

### 5. 배포 에이전트 (Deploy Agent)
**직무 설명서**: [docs/agents/deploy.md](docs/agents/deploy.md)

- 코드 merge 및 CI/CD pipeline 트리거
- 배포상태모니터링 및 rollback

## 에이전트 간 데이터 흐름

각 단계는 **이전 단계의 결과**를 컨텍스트로 받습니다:

1. **기획**: 이슈내용읽기
2. **디자인**: 기획결과 (요구사항분석, user story)
3. **개발**: 기획+디자인결과 (설계문서, UI/UX specification)
4. **QA**: 기획+디자인+개발결과 (요구사항, 디자인, 코드)
5. **배포**: 모든이전단계결과 (요구사항, 디자인, 코드, 테스트결과)

## 참고

- 각 에이전트는 **BaseAgent**를 상속받으며, `_build_prompt()`메서드를사용하여이전단계결과를컨텍스트로 전달받습니다.
- 에이전트별 직무 설명서는 `docs/agents/` 디렉토리에 있습니다.
