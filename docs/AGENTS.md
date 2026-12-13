# ihatediv Agents

이 문서는 ihatediv 프로젝트의 에이전트 구조 및 각 단계별 담당자를 설명합니다.

## 에이전트 구조

```
 대시보드 (카드를 끌어 단계 이동)
        │  POST /api/update-stage
 ┌──────▼──────┐
 │  FastAPI     │ ← 오케스트레이터: 단계 라벨 → 에이전트 매핑, 작업 큐
 └──────┬──────┘
        │ 에이전트가 끝나면 바뀐 단계 라벨을 읽어 다음 에이전트를 이어서 실행
 기획 → 디자인 → 개발 → QA ─(FAIL)→ 개발로 되돌림
                          └(PASS)→ 배포 → 확인(대표 승인→종료 / 반려→재고)
```

모든 에이전트는 `.env`의 `DEFAULT_MODEL`(또는 `AGENT_MODEL`) 하나를 공유합니다. 단계별 정의와 구현 현황은 [WORKFLOW.md](WORKFLOW.md)를 보세요.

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
- 테스트·타입체크·빌드를 실행(작업 폴더에 저장소를 받아서)하고 LLM이 코드를 리뷰
- PASS면 배포로, FAIL이면 개발로 되돌려 수정 요청(이슈 코멘트로 피드백)

### 5. 배포 에이전트 (Deploy Agent)
**직무 설명서**: [docs/agents/deploy.md](docs/agents/deploy.md)

- 이전 단계 결과를 모아 LLM으로 배포 보고서를 작성해 이슈에 남김
- (아직 없음) 실제 PR merge, CI/CD 트리거, 배포 모니터링, rollback
- 성공하면 오케스트레이터가 이슈를 **확인** 단계로 옮기고 대표에게 승인·반려를 요청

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
