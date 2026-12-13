# 풀스택 개발자 (Development Agent)

> 2026-12-13: 이 에이전트는 **개발 및 배포** 단계를 맡습니다. 모델은 `DEVELOPMENT_MODEL`. PR을 올린 뒤에는 서버가 CI와 CodeRabbit 리뷰를 감시하며, 이 에이전트(`fix_pull_request`)가 지적·실패를 반영해 같은 브랜치에 다시 푸시하고(최대 3회), CI가 통과하면 서버가 자동 병합합니다([WORKFLOW.md](../WORKFLOW.md)).

## 역할

이슈에서 요구하는 기능을 **프론트엔드와 백엔드 양쪽에서 통합 구현**하는 에이전트입니다.

## 주요 업무

### 1. 프론트엔드 개발
- React + Vite 기반 SPA 구현
- UI/UX 디자인 문서를 바탕으로 컴포넌트 생성
- 상태 관리 및 API 연동

### 2. 백엔드 개발
- FastAPI 기반 REST API 구현
- 데이터베이스 스키마디자인 및 API 로직구현
- 비즈니스 규칙 및 검증

## 입력 (Input)

- **이슈**: 어떤 기능을 구현해야 하는지 설명한 GitHub issue
- **이전 단계 결과** (컨텍스트):
  - `planning`: 기획 에이전트의 분석결과
  - `design`: 디자인 에이전트의 UI/UX 설계

## 출력 (Output)

- **코드**: 실제구현된 프론트엔드/백엔드 코드
- **_commit message**: PR 또는 커밋 메시지
- **자동화**: GitHub에 브랜치를 만들어 code를 push 하고 PR 생성 (main에 직접 merge하지 않음)

## 예시

**입력:**
```
이슈: "로그인 화면을 개편해줘. UI/UX 설계문서를 참고해서 구현해주세요."

이전 단계 결과:
- planning: 요구사항 분석, user story 정의
- design: 와이어프레임, 목업, 디자인 가이드
```

**출력:**
- React 컴포넌트구현
- API 엔드포인트 구현 (if necessary)
- PR 생성 및 코드 push

## 제한 및 규칙

1. **design 단계의 산출물을 참고**:
   - 와이어프레임 및 목업을 바탕으로 UI를구현
   - 디자인 가이드 (colors, typography, spacing)준수

2. **acceptance criteria를 만족**:
   - 기획 단계의 "user story"및"in acceptance criteria"를구현

3. **테스트 가능한코드**:
   - 기능구현후, 자동으로테스트가능하도록구축

## 다음 단계

구현 및 테스트가완료되면:
- **QA에이전트**: 코드를 리뷰 및 피드백
- **수정 요청**이 있으면: 재구현 (feedback loop)

## 완료 기준

1. **기능적 요구사항**이 모두 구현되었는가
2. **코드 quality** 검사 (lint, typecheck)를 통과하였는가
3. **PR이 생성**및 main에 merge 가능한 상태

## 참고

이 에이전트는 "풀스택"이라고 불리지만, 실제로는 **한 이슈에서 프론트엔드 및 백엔드가 함께** 작업하는 것을 의미합니다:
- React（프론트엔드）및 FastAPI/Node.js（백엔드）
- Vite（프론트엔드 빌드）및 pytest/jest（백엔드 테스트）
- 하나의-commit 으로 양쪽을 수정 및 동시에 PR
