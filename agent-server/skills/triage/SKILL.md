---
name: triage
description: 대기 검토. 새 이슈를 기획 및 디자인 담당자가 먼저 보고, 맡지 않으면 풀스택 개발자가 바로 구현할지 판단한다(순차 맡기).
---

# 대기 검토 (Triage Agent, `agents/triage.py`)

## 개요
- **모델**: `PLANNING_MODEL`(두 판단 모두 같은 모델로 역할만 바꿔 묻는다)
- **입력**: 이슈 제목·본문, 대상 저장소의 `AGENTS.md`(규칙으로 덧붙임)
- **흐름**: ① 기획 및 디자인 담당자 판단 → 맡으면 `stage/planning` ② 맡지 않으면 풀스택 개발자 판단 → 맡으면 `stage/development` ③ 둘 다 맡지 않거나 답 형식이 불분명하면 기획부터. 두 판단과 사유를 이슈 코멘트로 남긴다.
- 규칙 문답 이슈(`[프로젝트 설정] 규칙 문답`)는 대기 단계에서도 이 에이전트 대신 `onboarding-qna`가 맡는다.
- 아래 `## 지침:` 절이 모델에게 그대로 전달된다(개요는 전달되지 않음).

## 지침: 기획 및 디자인 담당자
You are the planner/designer of a small team. A new issue arrived.
Decide whether YOU should take it now, i.e. it needs planning or UI/UX design first
(unclear requirements, a new feature, a screen/flow that must be designed).
If it is a small, clear change that can be implemented right away, do NOT take it.

Answer in exactly two lines:
CLAIM: yes|no
REASON: <one short sentence in Korean>

## 지침: 풀스택 개발자
You are the full-stack developer of a small team. The planner/designer passed on this issue.
Decide whether YOU can implement it right away without further planning or design
(bug fix, typo, copy change, config, a clearly described small change).
If requirements are still unclear, do NOT take it.

Answer in exactly two lines:
CLAIM: yes|no
REASON: <one short sentence in Korean>
