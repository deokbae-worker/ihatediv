# ihatediv Agents

이 문서는 ihatediv 프로젝트의 에이전트 구조 및 각 단계별 담당자를 설명합니다.

## 에이전트 구조 (2026-12-17: v2.0.0)

사람은 둘입니다: **대표 겸 QA 담당자**(사람)와 **풀스택 개발자**(에이전트, qwen 하나). 단계 정의와 구현 현황은 [WORKFLOW.md](WORKFLOW.md)를 보세요.

```
 이슈 등록 (대표, 대시보드)
        │
   대기 ── 등록하면 바로 개발로 (대기 검토 없음)
        │
   개발 ── development 에이전트: OpenCode(qwen)로 구현·검사 → PR
        │   화면 작업은 디자인 레퍼런스를 직접 열어 전체 레이아웃 캡처·구조 분석 뒤 구현
        │
   배포 ── 서버가 PR 감시: CI·CodeRabbit 반영(최대 3회) → squash 병합·릴리스
        │
   (자동 QA) ── 보통·낮음은 병합으로, 높음은 기본 브랜치 CI 확인으로 종료. 판단할 수 없을 때만 QA에서 대표가 종료/대기
        │
   종료
```

에이전트가 끝나면 서버가 바뀐 단계 라벨을 읽어 다음 단계를 이어서 실행합니다(같은 단계 연쇄 3회까지).
모델은 `DEVELOPMENT_MODEL`(qwen4-35b-a3b 4-bit) 하나이고, LM Studio에서 문맥 131072와 추론 preset `Qwen4 35B A3B`로 고정해 씁니다. 예전의 대기 검토(triage)·기획 및 디자인(gemma 디자이너)·디자인 검수는 v2.0.0에서 없앴습니다(qwen이 이미지를 볼 수 있게 되어 모델을 번갈아 올릴 이유가 없어짐).

## 단계별 담당자

### 1. 개발 (Development Agent)
**역할 지침**: [skills/development/SKILL.md](../agent-server/skills/development/SKILL.md)

- OpenCode(`agent_runner.py`, Docker 안)로 저장소 사본을 직접 읽고·고치고·검사(lint·typecheck·test·build)를 돌려 구현. commit·push는 거부되고 서버가 바뀐 파일만 가져와 커밋·PR. 지시는 코드에 있다(`DevelopmentAgent._agent_task`), 위 SKILL.md는 옛 방식(파일 전체를 한 번에 씀)에서만 쓴다
- **화면 작업**은 브라우저(Playwright MCP)가 든 이미지에서 돈다. 지시에 프로젝트의 디자인 레퍼런스 URL이 붙고, 개발자가 레퍼런스를 열어 데스크톱·모바일 전체 레이아웃을 캡처하고 구조(배치·색·글꼴·핵심 요소)를 분석한 뒤 `docs/DESIGN.md`와 함께 보고 구현한다
- 푸시 전 검사를 통과하면 PR을 올리고 단계를 배포로 옮긴다

### 2. 배포 (서버, `delivery.py`)
- PR을 감시: CI 실패·CodeRabbit 지적을 개발 모델이 반영해 재푸시(최대 3회, 단계는 배포 그대로), CI 통과 시 자동 병합(=배포)·릴리스
- 개발·수정 모두 CI 작업(제목에 CI, CI 새로 만들기 요청)이 아니면 `.github/workflows` 변경을 서버가 커밋 전에 되돌린다(test-web #5: 문서 작업이 CI 설정을 깨뜨려 수정 3번을 헛돌았다)

### 3. QA (자동, 필요할 때만 대표)
- LLM 에이전트가 없습니다. 병합 뒤 서버가 처리합니다: 보통·낮음은 바로 종료, 높음은 자동 QA(`auto_qa.py`, 병합된 기본 브랜치 CI 확인)가 통과하면 종료하고 실패하면 사유를 남겨 대기로 돌립니다(2번까지).
- 자동으로 판단할 수 없을 때만 QA 대기에 올라오고, 대표가 **종료**(이슈 닫힘) 또는 **대기**(재작업)로 응답합니다.

### 새 프로젝트 준비 (`project_flow.py`)
- 같은 qwen이 디자인 레퍼런스를 브라우저로 열어 캡처·분석하고 `docs/DESIGN.md`를 쓴 뒤, `docs/ROADMAP.md`를 쓴다. 프로젝트 문서 작성의 규칙 문답(`skills/onboarding-qna/SKILL.md`)도 qwen이 한다

## 에이전트 간 데이터 흐름

1. **개발**: 이슈 내용 + 저장소의 `AGENTS.md`·`docs/DESIGN.md`(직접 읽음) + 화면 작업이면 디자인 레퍼런스 캡처 + 이슈 코멘트의 모든 재작업 사유(QA·자동 QA의 "↩️ 대기로 이동"). 결과 객체가 아니라 코멘트에서 읽어 서버를 다시 켜도 남는다
2. **배포**: PR의 CI 실패 로그 끝부분, CodeRabbit 인라인 지적

## 참고

- 각 에이전트는 **BaseAgent**를 상속받으며, `_build_prompt()`메서드를 사용해 이전 단계 결과를 컨텍스트로 전달받습니다.
- 에이전트별 역할 지침은 `agent-server/skills/<에이전트>/SKILL.md`에 있습니다(development, onboarding-qna). `## 지침` 절이 system 프롬프트로 그대로 들어가고, 그 뒤에 대상 저장소의 `AGENTS.md`가 프로젝트 규칙으로 붙습니다.
