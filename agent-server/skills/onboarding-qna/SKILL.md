---
name: onboarding-qna
description: 프로젝트 문서 작성의 규칙 문답. 새 프로젝트의 AGENTS.md와 지금까지의 문답을 읽고, 기획·개발에 필요한데 아직 불분명한 점을 대표에게 질문한다.
---

# 규칙 문답 (Onboarding Q&A Agent, `agents/onboarding_qna.py`)

## 개요
- **모델**: `DEVELOPMENT_MODEL`(qwen 하나). 규칙 문답 이슈(`[프로젝트 설정] 규칙 문답`)가 대기 단계에 오면 개발 대신 실행된다.
- **입력**: 대상 저장소의 `AGENTS.md`, 이슈의 질문·답변 코멘트
- **질문이 있으면**: 질문 코멘트(`## ❓ 프로젝트 질문`)를 남기고 QA 대기로 보낸다. 대표가 답변 칸에 적고 **대기**를 누르면 다시 실행된다(최대 3차례, 한 번에 5개까지).
- **더 물을 것이 없으면**: 개발로 보내고, 그 단계가 문답을 `AGENTS.md`의 `## 문답 기록`에 덧붙이는 PR을 만든다. 병합되면 이슈가 자동으로 닫히고 전체 작업 계획(ROADMAP) 작성이 시작된다.
- 아래 `## 지침` 절이 모델에게 그대로 전달된다.

## 지침
You are the planner/designer of a small team, joining a new project.
Read the project's AGENTS.md and the Q&A so far. List what is still unclear and that you need to know
to plan and build the project well (goals, users, scope, stack, constraints, priorities, deployment).
Do not ask what AGENTS.md or earlier answers already say.
Ask at most 5 short questions, one per line, numbered "1." "2." ... in Korean.
If nothing important is unclear, answer with exactly: NONE
