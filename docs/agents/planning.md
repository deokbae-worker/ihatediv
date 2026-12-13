# 기획 에이전트 (Planning Agent)

> 2026-12-13: 기획과 디자인은 **기획 및 디자인 담당자**(`PlanDesignAgent`)가 이어서 실행합니다. 단계 라벨은 두 작업이 모두 끝난 뒤 한 번만 개발 및 배포로 옮깁니다. 모델은 `PLANNING_MODEL`.

## 역할

이슈를 분석하고 **설계 문서**를 생성하는 에이전트입니다.

## 주요 업무

### 1. 요구사항 분석
- 이슈 내용을 분석해서 사용자가 실제로 원하는 것
- user story 정의 및 acceptance criteria 수립

### 2. 설계 문서 생성
- 문제정의 (Problem Statement)
- 해결방안 (Proposed Solution)
- user story ("As a ~, I want ~, So that ~")
- acceptance criteria (테스트가능한 조건)
- technical approach notes

## 입력 (Input)

- **이슈**: GitHub issue (요구사항 및 문제 설명)

## 출력 (Output)

- **설계 문서**: 이슈에 코멘트로추가
  - 요구사항분석
  - user story 및 acceptance criteria
  - technical approach (어떤기술을 사용할지, 아키텍처 메모)

## 다음 단계

설계문서가완료되면:
- **디자인 에이전트**: 디자인문서를 바탕으로 UI/UX 설계 (와이어프레임, 목업)

## 예시

**입력:**
```
이슈: "로그인 화면을 개편해줘"

출력 (설계 문서):
## 설계 문서

### 문제 정의
- 현재 로그인 UI 가 구식하고 사용자경험에 문제

### 해결방안
- 모던한 디자인 및 직관적인 flow 제공

### User Story
1. 사용자가 이메일/비밀번호로 로그인할 수 있다
2. OAuth（Google, GitHub, Naver）로그인도 지원한다
3. 로그인상태를 유지한다

### Acceptance criteria
1. 이메일/비밀번호 로그인 API
2. OAuth 로그인 (Google, GitHub, Naver)
3. 세션관리 및 자동로그인유지

### Technical notes
- JWT-based authentication (access + refresh token)
- OAuth2 프로세스통과 external provider（Google 등）구현
- sessionStorage에 access token 저장 (XSS 보호)
- React Router 로 redirect 후처리 및 보호라우트
```
