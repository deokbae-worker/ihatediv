# 배포 에이전트 (Deploy Agent)

## 역할

**배포 결과 보고**를 담당하는 에이전트입니다.

> 2026-12-13 정정: 이전 설명서는 PR merge, CI/CD 트리거, 모니터링, rollback을 한다고 적었지만 **구현돼 있지 않습니다.** 지금은 이전 단계 결과를 LLM에 넘겨 배포 보고서를 만들어 돌려주는 일만 합니다. 아래 "목표 업무"는 앞으로 구현할 내용입니다.

## 목표 업무 (아직 구현되지 않음)

### 1. 코드 merge 및 PR 관리
- QA 통과된 PR을 main에 merge
- CI/CD pipeline 트리거

### 2. 배포모니터링
-배포상태모니터링
-실패시 rollback

## 입력 (Input)

- **이슈**: 요구사항 및 문제 설명
- **이전 단계 결과** (컨텍스트):
  - `planning`: 기획 및 설계문서
  - `design`: UI/UX 디자인
  - `development`: 코드구현
  - `qa`: 테스트 및 리뷰결과 (pass 판단)

## 출력 (Output)

- **배포결과**: 이슈에 코멘트로추가
  - 배포성공 및 URL
  - 실패시오류 원인 및 rollback

## 다음 단계

배포가 성공하면(2026-12-13 변경):
- 오케스트레이터가 이슈를 **확인**(`stage/confirm`) 단계로 옮기고 대표에게 승인·반려를 요청
- 대표가 승인하면 **종료**(`stage/closed`), 반려하면 **재고**(`stage/review`)로 이동 (자세한 내용은 [WORKFLOW.md](../WORKFLOW.md))

## 예시

**입력:**
```
이슈: "API 구현"

이전 단계 결과:
- planning: 요구사항분석
- design: 디자인문서
- development: 코드구현 (PR)
- qa: 테스트통과

출력 (배포):
## 배포

이슈 #1019의 작업이 deploy 되었습니다.

### Deploy 결과
- **Environment**: Production
- **URL**: https://example.com
- **Commit**: abc123..def456 (main)
- **Duration**: 2 분

### CI/CD Pipeline
Build 및 Push (GitHub Actions)
Test (unit, integration)
Deploy (Vercel etl.)
