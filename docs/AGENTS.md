# ihatediv Agents

이 문서는 ihatediv 프로젝트의 에이전트 구조及각 단계별 담당자를 설명합니다.

## 에이전트 구조

```
┌─────────────────────────────────────┐
│  외부用户 (수정 요청 전달)        │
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

- 이슈内容分析及설계文档生成
- user story定义及acceptance criteria 수립
- technical approach notes 작성

### 2. 디자인 에이전트 (Design Agent)
**직무 설명서**: [docs/agents/design.md](docs/agents/design.md)

- UI/UX设计 (와이어프레임, 목업)
- 색상, typography, spacing等디자인 specification
- interaction state及accessibility考虑

### 3. 개발 에이전트 (Development Agent)
**직무 설명서**: [docs/agents/developer.md](docs/agents/developer.md)

- 프론트엔드 (React + Vite)及백엔드 (FastAPI) 통합 구현
- UI/UX及API/로직을 한 사람이 책임지는 통합 개발
- 코드实现及PR 생성

### 4. QA 에이전트 (QA Agent)
**직무 설명서**: [docs/agents/qa.md](docs/agents/qa.md)

- 代码리뷰及테스트自动化
- pnpm test, npm test등 실행
- pass/fail判断及feedback

### 5. 배포 에이전트 (Deploy Agent)
**직무 설명서**: [docs/agents/deploy.md](docs/agents/deploy.md)

- 代码merge及CI/CD pipeline触发
- 배포状态监控及rollback

## 에이전트 간 데이터 흐름

각 단계는 **이전 단계의 결과**를 컨텍스트로 받습니다:

1. **기획**: 이슈内容读取
2. **디자인**: 기획结果 (요구사항分析, user story)
3. **개발**: 기획+디자인结果 (설계文档, UI/UX specification)
4. **QA**: 기획+디자인+개발结果 (요구사항, 设计, 代码)
5. **배포**: 모든이전단계结果 (요구사항, 设计, 代码, 테스트结果)

## 참고

- 각 에이전트는 **BaseAgent**를 상속받으며, `_build_prompt()`메서드를使用하여이전단계결과를컨텍스트로 전달받습니다.
- 에이전트별 직무 설명서는 `docs/agents/` 디렉토리에 있습니다.
