# ihatediv Agents

이 문서는 ihatediv 프로젝트의 에이전트 구조 및 각 단계별 담당자를 설명합니다.

## 에이전트 구조 (2026-12-13: 5단계로 개편)

사람은 셋입니다: **대표 겸 QA 담당자**, **기획 및 디자인 담당자**, **풀스택 개발자**. 앞의 둘 중 대표는 사람이고, 나머지 둘은 에이전트(LLM)입니다. 단계 정의와 구현 현황은 [WORKFLOW.md](WORKFLOW.md)를 보세요.

```
 이슈 등록 (대표, 대시보드)
        │
   대기 ── 순차 맡기(triage): 기획 및 디자인 담당자가 먼저, 안 맡으면 개발자가 맡을지 판단
        │
   기획 및 디자인 ── 디자이너(gemma + 브라우저)가 DESIGN.md·레퍼런스를 보고 디자인 지시
        │
   개발 및 배포 ── development 에이전트: OpenCode(qwen)로 구현·검사 → (화면) 디자인 검수 → PR
        │
   (자동 QA) ── 보통·낮음은 병합으로, 높음은 기본 브랜치 CI 확인으로 종료. 판단할 수 없을 때만 QA에서 대표가 종료/대기
        │
   종료
```

에이전트가 끝나면 서버가 바뀐 단계 라벨을 읽어 다음 단계를 이어서 실행합니다(같은 단계 연쇄 3회까지).
기획 및 디자인(대기 검토 포함)은 `PLANNING_MODEL`(gemma-4-26b-a4b 4-bit), 개발 및 배포는 `DEVELOPMENT_MODEL`(qwen4-35b-a3b 4-bit)을 씁니다.

## 단계별 담당자

### 1. 대기 검토 (Triage Agent)
- ① 기획 및 디자인 담당자(`PLANNING_MODEL`)가 먼저 보고 기획·디자인이 필요하면 맡음 → `planning`
- ② 맡지 않으면 풀스택 개발자(`DEVELOPMENT_MODEL`)가 보고 바로 구현할 수 있으면 맡음 → `development`
- ③ 둘 다 맡지 않거나 판단 형식이 불분명하면 기획부터 진행. 두 판단과 사유를 이슈 코멘트로 남김

### 2. 기획 및 디자인 (Plan-Design Agent)
**역할 지침**: [skills/planning/SKILL.md](../agent-server/skills/planning/SKILL.md), [skills/design/SKILL.md](../agent-server/skills/design/SKILL.md)

- v1.0.0: 디자이너(`designer.py`)가 OpenCode로 `docs/DESIGN.md`(준비 때 브라우저로 레퍼런스를 직접 보고 쓴 기준)를 읽고 그 화면의 디자인 지시를 `## 🎨 디자인 문서` 코멘트로 남김. 지시는 코드에 있다(`designer.brief_task`), 위 SKILL.md는 옛 방식에서만 쓴다
- 디자이너의 다른 일: 새 프로젝트 준비 때 `docs/DESIGN.md` 작성, 화면 작업 뒤 디자인 검수(`## 🔍 디자인 검수`, 첫 줄 판정)
- 실행기를 쓸 수 없으면 옛 방식: 설계 문서(요구사항, user story, acceptance criteria) → 디자인 문서를 글로 작성
- 끝나면 개발 및 배포 단계로 전달

### 3. 개발 및 배포 (Development Agent)
**역할 지침**: [skills/development/SKILL.md](../agent-server/skills/development/SKILL.md)

- v1.0.0: OpenCode(`agent_runner.py`, Docker 안)로 저장소 사본을 직접 읽고·고치고·검사(lint·typecheck·test·build)를 돌려 구현. commit·push는 거부되고 서버가 바뀐 파일만 가져와 커밋·PR. 지시는 코드에 있다(`DevelopmentAgent._agent_task`), 위 SKILL.md는 옛 방식(파일 전체를 한 번에 씀)에서만 쓴다
- 디자인 지시가 있는 화면 작업은 디자인 검수 결과가 수정 필요면 한 번 고친 뒤 PR을 올림
- PR을 올리면 서버가 감시: CI 실패·CodeRabbit 지적을 반영해 재푸시(최대 3회), CI 통과 시 자동 병합(=배포)

### 4. QA (자동, 필요할 때만 대표)
- LLM 에이전트가 없습니다. 병합 뒤 서버가 처리합니다: 보통·낮음은 바로 종료, 높음은 자동 QA(`auto_qa.py`, 병합된 기본 브랜치 CI 확인)가 통과하면 종료하고 실패하면 사유를 남겨 대기로 돌립니다(2번까지).
- 자동으로 판단할 수 없을 때만 QA 대기에 올라오고, 대표가 **종료**(이슈 닫힘) 또는 **대기**(재작업)로 응답합니다. 옛 QA 에이전트와 배포 에이전트는 삭제했습니다.

## 에이전트 간 데이터 흐름

각 단계는 **이전 단계의 결과**를 컨텍스트로 받습니다:

1. **대기 검토**: 이슈 내용
2. **기획 및 디자인**: 이슈 내용 + 저장소의 `docs/DESIGN.md`·`AGENTS.md`(디자이너가 직접 읽음)
3. **개발 및 배포**: 이슈 코멘트의 최신 설계·디자인 문서 전문과 모든 재작업 사유(QA·자동 QA의 "↩️ 대기로 이동"). 결과 객체가 아니라 코멘트에서 읽어 서버를 다시 켜도 남는다

## 참고

- 각 에이전트는 **BaseAgent**를 상속받으며, `_build_prompt()`메서드를 사용해 이전 단계 결과를 컨텍스트로 전달받습니다.
- 에이전트별 역할 지침은 `agent-server/skills/<에이전트>/SKILL.md`에 있습니다(triage, planning, design, development, onboarding-qna). `## 지침` 절이 system 프롬프트로 그대로 들어가고, 그 뒤에 대상 저장소의 `AGENTS.md`가 프로젝트 규칙으로 붙습니다.
