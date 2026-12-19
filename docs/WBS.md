# ihatediv Work Breakdown Structure (WBS)

## 프로젝트 개요
이슈 등록부터 배포까지 자동화된 멀티 에이전트 시스템 구축

---

## Phase 1: 핵심 파이프라인 완성 (우선순위: 높음)

### 1.1 에이전트 서버 로직 완성
- [x] **QA 피드백 루프 구현**
  - QA 에이전트가 코드 리뷰에서 문제 발견 시 → development 단계로 복귀
  - 기획/디자인 산출물과 개발 결과물의 기대값 불일치 감지 로직
  - LLM 응답에서 "PASS"/"FAIL" 판단 기준 정의 및 파싱

- [x] **에이전트 간 데이터 흐름 완성**
  - 기획 → 디자인: 요구사항 전달
  - 디자인 → 개발: 설계 문서 전달
  - 개발 → QA: 코드 변경사항 전달
  - QA → 배포: 승인된 코드 전달

### 1.2 GitHub API 연동
- [x] 이슈 조회/수정 (라벨 변경)
- [x] 코멘트 추가 (각 단계별 결과 기록)
- [x] PR 생성 및 관리

### 1.3 배포 파이프라인
- [x] 배포 승인 로직 (대표님 승인 필요) — **2026-12-13 변경**: 배포 *전* 승인에서 배포 *후* 확인 단계의 승인(→종료)·반려(→재고)로 바뀜. [WORKFLOW.md](WORKFLOW.md) 참고
- [x] 실제 배포 스크립트 실행
- [x] 배포 결과 보고

---

## Phase 2: 대시보드 및 UI 완성 (우선순위: 중간)

### 2.1 메인 대시보드 재설계
- [x] **KanbanBoard 개선**
  - 단계별 이슈 카드 표시 (작업 대기, 기획 및 디자인, 개발, QA, 배포)
  - 드래그 앤 드롭으로 단계 이동 (수동 오버라이드)
  - 실시간 상태 업데이트 (WebSocket)

- [x] **추가 뷰 컴포넌트**
  - ~~FlowDiagram~~: 삭제됨 (2026-12-12)
  - ~~PerformanceReview~~: 삭제됨 (2026-12-12)

### 2.2 프론트엔드-백엔드 연동
- [x] 에이전트 서버 API 호출 (이슈 조회, 상태 업데이트)
- [x] WebSocket 연결 (실시간 업데이트)
  - [x] Caddy 프록시 설정 수정 (2026-12-13)
    - `Connection: Upgrade`, `Upgrade: websocket` 헤더 명시적 전달
    - `/ws` 및 `/ws/*` 경로에 대한 WebSocket 프록시 설정 강화
  - [x] WebSocket 연결 안정화 (Upgrade 헤더 명시적 전달)
  - [x] ConnectionStatus 컴포넌트 개선
    - 연결됨: 초록 점 + "실시간"
    - 재연결 중: 노란색 점 + 시도 횟수/남은 시간
    - 끊김: 빨간색 점 + "연결 끊김"

---

## Phase 3: 문서화 및 테스트 (우선순위: 중간)

### 3.1 README.md 완성
- [x] 아키텍처 다이어그램 추가
- [x] 설치 및 실행 가이드
- [x] API 문서

### 3.2 테스트 코드 작성
- [x] 에이전트 단위 테스트
- [x] E2E 테스트 (이슈 생성 → 배포까지)

---

## 현재 상태 점검

### 완료된 작업
- 에이전트 구조 리팩토링 (frontend + backend → development 통합)
- 오케스트레이터 업데이트
- KanbanBoard 기본 구조 및 에이전트 서버 연동
- 불필요한 컴포넌트 삭제 (ReportingPath)
- QA 피드백 루프 구현 (자동 테스트 실행 + pass/fail 판단)
- 에이전트 간 데이터 흐름 완성 (이전 단계 결과를 컨텍스트로 전달)
- 각 에이전트별 직무 설명서 작성 (docs/agents/)
- GitHub API 클라이언트에 PR diff 조회 방법 추가
- **워크스페이스 관리**: workspace.py (클론, 브랜치, 커밋, 푸시, 정리)
- **보안 정책**: policy.py (보호 경로, 변경 파일 수 제한, 커밋 메시지 검증)
- **개발 에이전트 실동작**: LLM 출력 파싱, 실제 코드 적용, 브랜치/커밋/푸시/PR 생성
- **QA 기계적 판정**: type-check/test/build exit code 기반 1차 판정, 통과 후에만 LLM 리뷰
- **오케스트레이터 이슈별 잠금**: 중복 작업 방지 (asyncio.Lock + 큐 키 추적)

### 진행 중인 작업
- 배포 파이프라인 구현 완료
- 대시보드 REST API 추가 (GET /api/issues, POST /api/update-stage)
- GITHUB_REPO 환경 변수 설정 (.env.example)
- **단계별 담당자 매핑 수정**: 재고→QA, 종료→check.png (2026-12-12)
- **LLM 모델 설정 문서화**: gemma-4-26b-a4b (기획/디자인), qwen4-35b-a3b (개발/QA)
- **WebSocket 실시간 갱신 수정**: Caddy 프록시 설정 강화 (2026-12-13)
  - WebSocket upgrade 헤더 명시적 전달
  - ConnectionStatus 컴포넌트 상태 표시 개선

### 배포 완료 (2026-12-12)
- [x] **v0.9.0 배포**: PR #53 병합, 서버 재시작 완료
- [x] **멀티 리포지토리 지원**: GITHUB_REPOS 환경 변수 (쉼표 구분)
- [x] **SQLite 캐싱**: 오케스트레이터 상태 영구 저장
- [x] **API 문서 자동화**: Pydantic 응답 모델 + OpenAPI → TypeScript 타입 동기화
- [x] **WebSocket 재연결 UI 강화**: ConnectionStatus 컴포넌트, 재시도 상태 표시
- [x] **에이전트별 이슈 요약**: AgentSummary 컴포넌트, 에이전트별 보유 이슈 수 표시
- [x] **현황판 재설계**: Total/Task로 변경, 완료율·평균 소요 시간 제거
- [x] **헤더 간소화**: 버전 정보 제거, 연결 상태만 표시
- [x] **모달 리사이즈 방지**: 이슈 등록 모달의 내용 리사이즈 차단
- [x] **플로팅 버튼 safe area 대응**: 모바일 홈바 영역에 자동 대응
- **v0.9.0 배포 완료**: 멀티 리포지토리 지원, SQLite 캐싱, API 문서 자동화, WebSocket 재연결 UI 강화


### 2026-12-12 대시보드 및 API 개선 (v0.9.0)
- [x] **멀티 리포지토리 지원**: GITHUB_REPOS 환경 변수 (쉼표 구분), /api/issues에서 여러 저장소 이슈 집계
- [x] **SQLite 캐싱 도입**: orchestrator.py에 SQLiteCache 통합, 서버 재시작 후에도 상태 유지
- [x] **API 문서 자동화**: models.py에 Pydantic 응답 모델 추가, OpenAPI 스키마 → TypeScript 타입 동기화
- [x] **WebSocket 재연결 UI 강화**: ConnectionStatus 컴포넌트, 재시도 상태 표시 (시도 횟수, 남은 시간)
- [x] **에이전트별 이슈 요약**: AgentSummary 컴포넌트, 에이전트별 보유 이슈 수 표시 (0개인 에이전트는 숨김)
- [x] **현황판 재설계**: 총 이슈/완료된 이슈 → Total/Task로 변경, 완료율·평균 소요 시간 제거
- [x] **헤더 간소화**: 버전 정보 제거, 연결 상태만 표시
- [x] **모달 리사이즈 방지**: 이슈 등록 모달의 내용 리사이즈 차단 (CSS)
- [x] **플로팅 버튼 safe area 대응**: 모바일 홈바 영역에 자동 대응 (env(safe-area-inset-bottom))
- [x] **알림 시스템 재시도 큐**: notification.py에 실패한 알림 재시도 로직 추가

### 2026-12-12 UI/UX 개선 (v0.8.0)
- [x] **StageBoard 이름 변경**: KanbanBoard → StageBoard (10단계 시스템에 맞춤)
- [x] **10단계 시스템**: 대기, 착수, 기획, 디자인, 개발, QA, 배포, 확인, 재고, 종료 — **2026-12-13 5단계로 압축**: 대기, 기획 및 디자인, 개발 및 배포, QA(대표), 종료. 아래 "5단계 개편" 참고
  - **담당자 매핑**: 대기=대표, 착수/기획=기획자, 디자인=디자이너, 개발/배포=개발자, QA/재고=QA, 확인=대표, 종료=없음(check.png)
- [x] **Teko 폰트 로고**: 헤더 로고를 Teko 폰트 텍스트로 변경 (이미지 제거)
- [x] **safe area 처리**: 모바일 노치·홈바 대응 (env(safe-area-inset-*))
- [x] **드래그 앤 드롭 강화**: 단계 변경 시 에이전트 자동 할당 트리거
- [x] **이슈 카드 정보 표시**: 저장소·우선순위 표시, 드래그 중 시각적 피드백
- [x] **사각형 플로팅 버튼**: 원형 → 사각형 변경

### 2026-12-12 UI 개편 (v0.6.0)
- [x] **저장소 선택 셀렉터**: 이슈 등록 모달에 저장소 → 제목 → 내용 순 입력, 열 때마다 GitHub API에서 목록 재조회
- [x] **헤더 로고**: 플로피 디스크 SVG 로고 + "ihatediv" 워드마크 ("대시보드" 문구 대체)
- [x] **버전 표시**: 헤더 우측, package.json 버전을 빌드 시점 주입 (자동 반영)
- [x] **이슈 등록 버튼**: 형광 투명색(bg-crt-fg/20) 바탕으로 재디자인
- [x] **닫기 버튼**: ✕ 아이콘 크기 확대 (30px)
- [x] **좌우 간격 통일**: 칸반 보드의 overflow-auto 제거로 현황판과 동일 간격
- [x] **QA 아이콘**: 흰색 배경 제거 (가장자리 플러드 필, 내부 세부 정보 보존)
- [x] **병합**: PR #50 (chore/project-inspection → main, merge commit 7477ce9)

### 잔여 작업 (2026-12-12 기준)
- [x] **이슈 생성 API 부재** → 해결됨 (PR #52): `GET /api/repos`, `POST /api/issues` 엔드포인트 추가
- [x] **단계 변경 요청 경로 불일치** → 해결됨 (PR #52): KanbanBoard가 `POST /api/update-stage` 호출하도록 수정
- [x] **미사용 레거시 정리** → 해결됨 (PR #52): `src/App.css` 삭제
- [ ] **Phase 4 백로그**: GitHub API 통계 조회, WebSocket 실시간 통계 갱신, SQLite 기반 결과 캐시 (아래 백로그 참조)

---

## 기능 백로그 (추가할 만한 기능·요소)

### 1. 테스트 및 품질
- [x] **프론트엔드 단위 테스트**: 컴포넌트 동작, 상태 관리 (Vitest)
- [x] **백엔드 API 통합 테스트** (pytest): GET /api/issues, POST /api/update-stage
- [x] **E2E 테스트**: 이슈 생성 → 단계 이동 → 배포 흐름

### 2. 에러 처리 및 안정성
- [x] **LLM 클라이언트 재시도 로직**: API 호출 실패 시 지수 백오프, 타임아웃 처리
- [x] **GitHub API 에러 핸들링**: rate limit 대응, 토큰 만료 감지 및 알림
- [x] **웹훅 서명 검증**: X-Hub-Signature-256 HMAC 검증

### 3. 모니터링 및 알림
- [x] **구조화된 로깅**: JSON 형식 로그, 에이전트 실행 결과 추적
- [x] **헬스 체크 엔드포인트**: /health (LLM 서버, GitHub API 연결 상태)
- [x] **외부 알림**: 단계 전환 또는 실패 시 Slack/이메일 알림

### 4. 문서화 및 API
- [x] **API 문서**: FastAPI Swagger/OpenAPI 자동 생성, README에 섹션 추가
- [x] **아키텍처 다이어그램**: 시스템 구조 시각화

### 5. UI/UX 개선
- [x] **반응형 디자인**: 모바일 대응 칸반 보드
- [ ] ~~**다크 모드**: 테마 시스템~~ (삭제됨, 2026-12-12)

---

## 개선 백로그 (추가 제안)

### 1. CI 파이프라인 구축
- [x] `.github/workflows/ci.yml` 신설: PR 시 oxlint + Vitest + pytest + build 자동 실행
- [x] 브랜치 보호 규칙과 연동 (CI 통과 후 merge)

### 2. E2E 테스트 보강
- [x] Playwright 설정 추가
- [x] 이슈 생성 → 단계 이동(드래그 앤 드롭) → WebSocket 업데이트 흐름 검증

### 3. WebSocket 자동 재연결
- [x] `useWebSocket` 훅에 지수 백오프 기반 재연결 로직 추가
- [x] 연결 상태(연결/재시도/끊김) UI 표시

### 4. Error Boundary 적용
- [x] 전역 ErrorBoundary 컴포넌트 추가 (앱 전체 크래시 방지)
- [x] 단계별 국소 Error Boundary로 컴포넌트 단위 격리

### 5. 접근성 자동 검사
- [x] axe-core를 Vitest에 통합 (vitest-axe)
- [x] 키보드 내비게이션, 포커스 관리 점검

### 6. 코드 스플리팅
- [ ] ~~탭 3개(작업보드 · 흐름도 · 성과 지표) `React.lazy` 분리~~ (삭제됨, 2026-12-12)
- [ ] ~~초기 번들 크기 감소 및 탭 전환 로딩 상태 처리~~ (삭제됨, 2026-12-12)

---

## QA 판단 기준 (확정)

### 1. 자동 테스트 실행
- **프론트엔드**: 프로젝트 환경에 따라 다른 테스트 실행
  - `pnpm test` (Vitest, Jest 등)
  - `npm test`
  - `pnpm build` (빌드 성공 여부 확인)
- **백엔드**: 일반 테스트는 보류 (나중에 추가)

### 2. 코드 리뷰 대상
- **PR이 올라오면** 코드 리뷰 진행
- GitHub PR의 변경사항을 분석

### 3. pass/fail 판단 기준
- LLM 응답에서 문제/버그/실패/에러 등을 찾음
- 마지막에 명시적으로 "PASS" 또는 "FAIL"을 말함
- 이 결과에 따라 이슈의 라벨이 변경됨 (stage/qa → stage/deploy 또는 stage/development)

---

## 대시보드 구조 (확정, 2026-12-12 수정)

### 메인 인터페이스
- **StageBoard**: 이슈 상태 추적 (10단계: 대기, 착수, 기획, 디자인, 개발, QA, 배포, 확인, 재검토, 종료)
  - 단계별 이슈 카드 표시 (담당자 아이콘 + 카운트)
  - 드래그 앤 드롭으로 단계 이동 (에이전트 자동 할당 트리거)
  - 실시간 상태 업데이트 (WebSocket)
  - 이슈 카드에 저장소·우선순위 표시

### 삭제된 컴포넌트
- ~~ReportingPath.tsx~~: "팀장 → 콘텐츠 운영팀" (이전 프로젝트 잔재)
- ~~FlowDiagram.tsx~~: 흐름도 (2026-12-12 삭제)
- ~~PerformanceReview.tsx~~: 성과 지표 (2026-12-12 삭제)
- ~~ThemeToggle.tsx~~: 테마 전환 버튼 (미작동, 2026-12-12 삭제)
- ~~useTheme.ts~~: 테마 훅 (2026-12-12 삭제)

---

## 참고사항
- 이 WBS는 대표님 피드백에 따라 조정됩니다.

---

## Phase 4: 고도화 및 최적화 (우선순위: 중간)

### 1. 실제 데이터 연동
- [ ] **GitHub API 통계 조회**
  - 이슈 생성/완료 시점 추적 (라벨 변경 시간 기준)
  - 단계별 소요 시간 계산 (planning → design → development → qa → deploy)
  - 저장소별 전체 이슈 수, 완료율, 평균 소요 시간

- [ ] **실시간 통계 업데이트**
  - WebSocket으로 이슈 상태 변경 시 통계 갱신
  - 대시보드 현황판에 실제 데이터 바인딩

### 2. 에이전트 결과 영구 저장
- [ ] **SQLite 기반 캐시 도입**
  - 이슈별 단계별 결과 저장 (기획, 디자인, 개발, QA, 배포)
  - 재시도 시 이전 컨텍스트 자동 로드
  -server restart 후에도 상태 유지

- [ ] **결과 스키마 정의**
  - `AgentResult` dataclass: stage, status, output, timestamp, duration
  - 이슈별 히스토리 타임라인 조회 API

### 3. 재시도 로직 강화
- [ ] **지수 백오프 기반 재시도**
  - LLM API 호출 실패 시 최대 3회 재시도 (1초, 2초, 4초)
  - GitHub API rate limit 대응 (X-RateLimit-Remaining 헤더 확인)
  - 재시도 실패 시 알림 전송

- [ ] **타임아웃 처리**
  - LLM API: 30초 타임아웃
  - GitHub API: 10초 타임아웃
  - 워크스페이스 작업: 5분 타임아웃

### 4. 에이전트 실행 메트릭 추적
- [ ] **구조화된 로깅 강화**
  - 시작/종료 시간, 실행 시간 (ms)
  - 토큰 사용량 (prompt, completion, total)
  - 성공/실패 여부, 에러 메시지

- [ ] **메트릭 대시보드**
  - 에이전트별 실행 횟수, 성공률, 평균 실행 시간
  - 토큰 사용량 추이 (일/주/월)
  - 에러 유형별 분포 (rate limit, timeout, api error)

### 5. 워크스페이스 정리 로직 강화
- [ ] **예외 발생 시 자동 정리**
  - try-finally 패턴으로 예외 발생 시에도 임시 파일 제거
  - 고아 브랜치 (orphan branch) 감지 및 정리
  - 디스크 공간 관리 (500MB 초과 시 오래된 워크스페이스 자동 정리)

- [ ] **동시 실행 방지**
  - 워크스페이스 잠금 파일 (`.lock`)으로 중복 실행 방지
  - 작업 완료 후 lock 파일 제거

### 6. 테스트 커버리지 확대
- [ ] **에이전트 단위 테스트**
  - 각 에이전트의 execute() 메서드 테스트
  - LLM 응답 파싱 로직 테스트 (코드 블록 추출, 형식 검증)
  - 정책 검증 테스트 (보호 경로, 파일 수 상한)

- [ ] **통합 테스트**
  - 워크스페이스 생성 → 코드 수정 → 커밋 → 푸시 전체 흐름
  - 정책 위반 시 WorkspaceError 발생 확인
  - 클린업 예외 없이 동작 확인

- [ ] **E2E 시나리오 테스트**
  - 실제 GitHub 저장소에서 이슈 → PR → merge 흐름
  - agent-server ↔ GitHub API 연동 검증
  - 전체 워크플로우 자동화 테스트 (로컬 → 원격)

### 7. 보안 강화
- [ ] **정규식 기반 경로 검증**
  - 보호 경로 패턴 매칭 강화 (regex 기반)
  - .env, .git, credentials.xml 등 인증 파일 접근 차단
  - read-only 권한 설정 (심 level)

- [ ] **파일 확장자 제한**
  - 허용된 확장자만 커밋 (.py, .md, .txt, .yml, .json, .tsx, .js, .css 등)
  - 실행 파일 (.sh, .exe, .bin) 차단
  - 이미지 및 문서 파일만 업로드 허용

- [ ] **코드 실행 방지**
  - subprocess 호출 시 인자 검증 (shell injection 방지)
  - eval(), exec() 등 동적 코드 실행 함수 금지
  - GIL 하위 호환성 유지 (Python 3.12+)

### 8. UI/UX 개선
- [ ] ~~**테마 시스템 완성**~~ (삭제됨, 2026-12-12: ThemeToggle, useTheme 제거)

- [ ] **반응형 디자인 개선**
  - 모바일 (<768px), 태블릿 (768px-1024px), 데스크톱 (>1024px)
  -터치 입력 지원 (터치 제스처)
  - 모바일에서 칸반 보드 드래그 앤 드롭

- [ ] **접근성 강화**
  - 키보드 내비게이션 (Tab, Enter, Space, ESC)
  - ARIA 레이블 및 스크린 리더 지원
  - 색상 대비 WCAG AA 표준 준수

---

## 참고사항
- 이 WBS는 대표님 피드백에 따라 조정됩니다.

### 9. 자동 코드 리뷰 (CodeRabbit)
- [ ] **CodeRabbit 도입**
  - GitHub App 설치 및 저장소 연동
  - PR 생성 시 자동 코드 리뷰 코멘트 추가
  - 중복 코드, 보안 취약점, 성능 문제 등 자동 분석

- [ ] **리뷰 규칙 커스터마이징**
  - `.coderabbit.yaml` 설정 파일 추가
  - 프로젝트별 리뷰 기준 정의 (Korean comments, strict mode)
  -중국어/한자 문자열 출력 금지 (한국어/영어만)

- [ ] **브랜치 보호 규칙과 연동**
  - CodeRabbit 통과 후 merge 허용
  - required status checks로 CI와 함께 필수 검사 추가

### 10. 승인 메커니즘 (Approval Mechanism)
- [ ] **배포 전 승인 시스템** *(2026-12-13 폐기: 노트의 정의에 맞춰 배포 후 확인 단계 승인으로 대체, 아래 "확인 단계 구현" 참고)*
  - 배포 단계(deploy) 실행 전 사용자 승인 필요
  - 다른 단계(기획, 디자인, 개발, QA)는 자동 진행

- [ ] **승인 요청 UI**
  - 웹 대시보드에서 승인 대기 목록 표시
  - 이슈 내용 및 변경 사항 미리보기
  - "승인" / "거부" 버튼으로_easy한 조작

- [ ] **알림 채널**
  - GitHub Issue 코멘트로 승인 요청 (영구 보존)
  - Slack/이메일 없이 GitHub 네이티브 기능만 사용

- [ ] **동시 승인 요청 처리**
  - FIFO (First-In-First-Out) 방식: 먼저 요청된 것부터 처리

- [ ] **거부 후 재시도**
  - 거부 시 에이전트가 피드백 반영 후 자동 재시도

- [ ] **감사 추적 (Audit Trail)**
  - 승인/거부 기록을 Issue 코멘트에 저장
  - SQLite에 상태 저장 (서버 재시작 시 복원)

- [ ] **타임아웃**
  - 무제한 (자동 거부 없음, 사용자 개입까지 대기)

---

## 승인 메커니즘 결정 사항 (2026-12-12)

### 설계 원칙
1. **최소 개입**: 배포 전에만 승인 요구 (다른 단계는 자동)
2. **영구 기록**: 모든 승인/거부 이력은 Issue 코멘트에 보존
3. **단순한 UX**: 웹 UI에서 버튼 클릭으로_easy한 승인/거부

### 구현 세부 사항
- **승인 범위**: deploy 단계만 (planning, design, development, qa는 자동)
- **동시 처리**: FIFO 큐 (먼저 요청된 승인부터)
- **거부 후 동작**: 자동 재시도 (피드백 반영 후 다시 승인 요청)
- **알림 채널**: GitHub Issue 코멘트만 (Slack/이메일 제외)
- **타임아웃**: 무제한 (자동 거부 없음)

### 데이터 플로우
```
[에이전트 작업 완료]
    ↓
[deploy 단계 시작 전]
    ↓
[승인 요청 코멘트 생성] → Issue에 "@유신님 승인 요청" + 변경 사항 요약
    ↓
[작업 일시정지] → SQLite에 waiting_approval 상태 저장
    ↓
[사용자가 웹 UI에서 버튼 클릭] → 승인/거부
    ↓
[결과에 따라 작업 재개 또는 중단]
```

### 상태 저장 스키마 (SQLite)
```sql
CREATE TABLE approval_queue (
    id INTEGER PRIMARY KEY,
    issue_number INTEGER NOT NULL,
    stage TEXT NOT NULL DEFAULT 'deploy',
    status TEXT NOT NULL DEFAULT 'pending',  -- pending, approved, rejected
    requested_at TEXT NOT NULL,
    responded_at TEXT,
    response_comment TEXT,
    UNIQUE(issue_number, stage)
);
```

---

## Phase 5: 알림 및 버그 수정 (우선순위: 높음)

### 1. 이메일 알림 기능
- [x] **EmailProvider 클래스** (`agent-server/notification.py`)
  - SMTP를 통한 이메일 전송 (HTML + 텍스트 동시)
  - level별 제목 접두사 (`[INFO]`, `[WARNING]`, `[ERROR]`)
  - `send_approval_request()`: 승인 요청 이메일
  - `send_approval_result()`: 승인/거부 결과 알림

- [x] **환경 변수 설정** (`.env.example`)
  - `EMAIL_SMTP_SERVER`: SMTP 서버 주소
  - `EMAIL_SMTP_PORT`: SMTP 포트 (기본: 587)
  - `EMAIL_USERNAME`: SMTP 사용자 이름
  - `EMAIL_PASSWORD`: SMTP 비밀번호 (앱 비밀번호 권장)
  - `EMAIL_FROM`: 발신자 이메일
  - `EMAIL_RECIPIENTS`: 수신자 목록 (쉼표로 구분)

### 2. 승인 메커니즘 버그 수정
- [x] **SQLite 연결 관리** (`agent-server/approval.py`)
  - 싱글턴 + RLock으로 스레드 안전성 확보
  - WAL 모드 (`PRAGMA journal_mode=WAL`)로 동시성 개선
  - `busy_timeout=5000`으로 `database is locked` 오류 방지

- [x] **서버 재시작 시 상태 복원** (`agent-server/orchestrator.py`)
  - `_restore_pending_approvals()`: 대기 중인 승인 요청을 큐에 재추가
  - `start()` 메서드에서 자동 호출

- [x] **거부 후 재시도 로직** (`agent-server/orchestrator.py`)
  - `_handle_rejected_deploy()`: 거부 사유를 반영한 재요청
  - `retry_count` 필드로 재시도 횟수 추적

- [x] **WebSocket 실시간 업데이트** (`frontend/src/components/ApprovalPanel.tsx`)
  - `useWebSocket` 훅으로 실시간 승인 상태 갱신
  - 연결 상태 표시 (연결됨/연결 끊김)
  - 재시도 횟수 표시

### 3. 알림 채널 통합
- [x] **NotificationManager** (`agent-server/notification.py`)
  - 이메일, Slack, 웹훅 동시 전송
  - `send_approval_request()`: 승인 요청 알림 (이메일 + Slack)
  - `send_approval_result()`: 승인/거부 결과 알림

---

## 수정된 파일 요약 (PR #48)

| 파일 | 변경 내용 |
|------|----------|
| `agent-server/approval.py` | SQLite 연결 풀, 스레드 안전 락, retry_count 필드 |
| `agent-server/orchestrator.py` | 서버 재시작 시 상태 복원, 거부 후 재시도 로직 |
| `agent-server/notification.py` | EmailProvider 클래스 추가 (SMTP) |
| `frontend/src/components/ApprovalPanel.tsx` | WebSocket 실시간 업데이트, 연결 상태 표시 |
| `frontend/src/components/ApprovalPanel.css` | 반응형 디자인, 연결 상태 스타일 |
| `agent-server/.env.example` | 이메일 알림 설정 예시 추가 |


---

## 코드베이스 점검 및 버그 수정 (2026-12-12)

전체 코드베이스 점검 결과, 모듈 import를 깨뜨리는 치명적 버그와 전역 규칙(한국어/영어만) 위반 문자가 발견되어 수정했다.

### 치명적 버그 (수정 완료)
- **orchestrator.py:177**: `if approval is None:` 들여쓰기 오류(1칸) → 8칸으로 수정. 모듈 전체 import 실행(IndentationError) 방지
- **policy.py**: 미정의 상수 `MAX_COMMAND_LENGTH` 참조 → `500` 정의 추가. 미정의 `WorkspaceManager()` 인스턴스화 제거
- **main.py:469**: `request_approval` 엔드포인트에서 `get_approval_queue()` 미임포트 → 함수 내 import 추가 (다른 승인 엔드포인트와 동일한 패턴)

### 전역 규칙 위반 문자 (한국어/영어만, 수정 완료)
- `.coderabbit.yaml`, `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/agents/developer.md`,
  `agent-server/approval.py`, `agent-server/health.py`, `agent-server/policy.py`
- 위 파일의 한자·가나 문자를 한국어/영어로 치환 (총 15개)

### 테스트 (수정 완료)
- **test_cache.py**: `AgentResult` 호출 5곳에서 필수 인자 `output` 누락 → `output={}` 추가

### 점검 결과 요약
| 항목 | 상태 |
|------|------|
| 치명적 버그 (import/runtime) | 수정 완료 |
| 한자·가나 문자 위반 | 0건 (전수 치환) |
| pytest | 23 passed, 21 skipped |

> **참고**: skip된 21개는 `@pytest.mark.asyncio` 비동기 테스트로, `pytest-asyncio` 플러그인 미설치로 실행되지 않는다.
> 테스트 커버리지를 확대하려면 `agent-server/requirements.txt`에 `pytest-asyncio`를 추가한 뒤 활성화하면 된다.

---

## GitHub token 및 서버 자동 시작 설정 (2026-12-12)

### GitHub token 문제 수정
**문제**: `git_client/client.py`의 `get_issues()` 메서드가 `labels=None`을 PyGithub에 직접 전달하여 AssertionError 발생

**수정**:
- `labels`가 `None`일 때는 파라미터를 전달하지 않도록 조건문 추가
- `if labels is not None:` 분기로 나누어 처리

**변경 파일**:
- `agent-server/git_client/client.py`: `get_issues()` 메서드 수정

### 서버 자동 시작 (launchd)
**설정 완료**:
- `~/Library/LaunchAgents/com.ihatediv.servers.plist` 생성
- `launchctl load`로 등록 완료
- 로그인 시 자동으로 서버 시작 — **2026-12-13 정정: 실제로는 동작하지 않음.** `Operation not permitted`(종료 코드 126)로 실패한다. macOS 폴더 접근 제한 때문으로 보이며, 해결 전까지는 `start-servers.sh start`를 직접 실행한다(`docs/DEVELOPMENT.md` 6절)

**구성 요소**:
1. 백엔드 (FastAPI, 포트 8000)
2. 프론트엔드 빌드 (정적 파일 서빙용)
3. Caddy (리버스 프록시, 포트 8080)
4. Tailscale Funnel (포트 8080 노출) — **2026-12-13 변경**: Funnel(인터넷 공개) 대신 Serve(tailnet 전용)를 쓴다

**사용 명령어**:
```bash
# 서버 상태 확인
./scripts/start-servers.sh status

# 서버 시작/중지
./scripts/start-servers.sh start
./scripts/start-servers.sh stop
```

### 외부 접근 URL
```
https://ryushin0-macbookpro.tail82a564.ts.net/
```

**라우팅 구조**:
- `/api/*` → Caddy (8080) → localhost:8000 (백엔드)
- `/ws/*` → Caddy (8080) → localhost:8000 (WebSocket)
- `/*` → Caddy (8080) → frontend/dist (프론트엔드)

### API 인증
**방식**: X-API-Key 헤더
**환경 변수**: `IHATEDIV_API_KEY` (`.env`에 설정)

**인증이 필요한 엔드포인트**:
- `/api/issues` — 이슈 목록 조회
- `/api/update-stage` — 단계 변경
- `/api/approvals/*` — 승인 관련

**인증이 불필요한 엔드포인트**:
- `/health` — 헬스 체크
- `/` — 루트 경로

### 테스트 결과
| 요청 | 결과 |
|------|------|
| API Key 없이 | ✅ 403 "API key is required" |
| 잘못된 API Key | ✅ 403 "Invalid API key" |
| 올바른 API Key | ✅ 인증 통과, 이슈 조회 성공 |


---

## 프론트엔드 빌드 오류 수정 (2026-12-12)

### TypeScript 컴파일 오류
**문제**: `verbatimModuleSyntax` 옵션으로 인해 type-only import가 필요함

**수정 파일**:
1. `frontend/src/components/PerformanceReview.tsx`
   - `import { githubService, PerformanceMetrics }` → type-only import로 분리
   ```typescript
   import { githubService } from '../services/github';
   import type { PerformanceMetrics } from '../services/github';
   ```

2. `frontend/src/services/github.ts`
   - `process.env` → `import.meta.env` (Vite 표준)
   - `process.env.GITHUB_TOKEN` → `import.meta.env.VITE_GITHUB_TOKEN`
   - `process.env.GITHUB_OWNER` → `import.meta.env.VITE_GITHUB_OWNER`
   - `process.env.GITHUB_REPO` → `import.meta.env.VITE_GITHUB_REPO`

### 테스트 수정
**문제**: `/api/update-stage`에 API Key 인증을 추가하면서 테스트가 실패함 (403 vs 400)

**수정 파일**:
- `agent-server/tests/test_main.py`
  - 테스트용 API Key 상수 추가 (`TEST_API_KEY`)
  - `auth_headers` 픽스처 추가
  - `test_update_stage_invalid_input`, `test_update_stage_invalid_stage`에 인증 헤더 추가

### 테스트 결과
| 항목 | 상태 |
|------|------|
| pytest | 23 passed, 21 skipped |
| 프론트엔드 빌드 | ✅ 성공 |



---

## 에이전트 서버 오류 점검 및 수정 (2026-12-12)

### 치명적 버그 4건 수정
**문제**: 에이전트 서버의 핵심 로직에 문법 오류 및 미정의 참조가 있었음

**수정 파일**:
1. `agent-server/orchestrator.py`
   - IndentationError 수정 (들여쓰기 오류)
   - `result.get('success')` → `result.get('status') == 'success'` (일관된 API 구조에 맞춤)

2. `agent-server/policy.py`
   - 미정의 참조 2건 수정 (변수명 오타)

3. `agent-server/main.py`
   - `get_approval_queue` 미임포트 오류 수정

### 보안 강화: API Key 인증 (fail-closed)
**문제**: API Key가 설정되지 않으면 기본값으로 폴백되어 보안 취약점 발생

**수정 파일**:
- `agent-server/auth.py` (신규 생성)
  - API Key 미설정 시 503 반환 (fail-closed)
  - 기본값 폴백 제거

### 시간대 처리 통일: timezone-aware UTC
**문제**: datetime 관련 파일들이 서로 다른 시간대 처리 방식을 사용하고 있었음

**수정 파일**:
1. `agent-server/logger.py`
   - `datetime.now(timezone.utc)`로 통일

2. `agent-server/cache/sqlite_cache.py`
   - timezone-aware UTC로 수정

3. `agent-server/approval.py`
   - timezone-aware UTC로 수정

### 에이전트 API 일관성 강화
**문제**: 5개 에이전트가 서로 다른 응답 구조를 사용하고 있었음

**수정 파일**:
1. `agent-server/agents/planning.py`
   - 일관된 API(`status`/`data`/`message`)로 수정 완료
   - 시스템 프롬프트에 "architect" 역할 추가

2. `agent-server/agents/design.py`
   - 일관된 API로 수정 완료
   - 시스템 프롬프트에 "designer" 역할 추가

3. `agent-server/agents/development.py`
   - 일관된 API로 수정 완료
   - `_build_prompt` 메서드 추가
   - git operations를 try-except로 감싸 예외 처리

4. `agent-server/agents/qa.py`
   - 일관된 API로 수정 완료 (저장소/이슈 번호 검증, data 키 구조)
   - `_run_tests` 메서드의 예외 처리 로직 수정

5. `agent-server/agents/deploy.py`
   - 일관된 API로 수정 완료 (LLM 호출 후 결과 반환 구조)

### 테스트 커버리지 확대
**문제**: pytest-asyncio 플러그인이 설치되지 않아 비동기 테스트 실행 불가

**수정 파일**:
1. `agent-server/requirements.txt`
   - `pytest-asyncio==0.24.0` 추가

2. `agent-server/pytest.ini` (신규 생성)
   - `asyncio_mode = auto` 설정

3. `agent-server/tests/test_development_agent.py`
   - 테스트 파일 수정 (assertion 로직 변경)

4. `agent-server/tests/test_qa_agent.py`
   - 테스트 기대값 수정 (`"success"` → `"error"`)

### CJK 위반 15건 수정
**문제**: 코드 주석 및 메시지에 중국어 문자가 포함되어 있었음

**수정 파일**: 7개 파일
- 모든 CJK 문자를 한국어/영어로 변경

### 테스트 결과
| 항목 | 상태 |
|------|------|
| pytest | 44 passed, 2495 warnings |
| 프론트엔드 빌드 | ✅ 성공 |

### 수정 완료일
- 2026-12-12


---

## 프론트엔드 디자인 개편: Tailwind CSS 도입 (2026-12-12)

### Tailwind CSS 설치 및 설정
**문제**: 기존 순수 CSS에서 유틸리티 기반 프레임워크로 전환 필요

**수정 파일**:
1. `frontend/package.json`
   - `tailwindcss`, `postcss`, `autoprefixer`, `@tailwindcss/postcss` 설치

2. `frontend/tailwind.config.js` (신규 생성)
   - FloppyDisk 형광 초록 테마 컬러 적용
   - 픽셀 글꼴 (Galmuri11, GalmuriMono11) 설정

3. `frontend/postcss.config.js` (신규 생성)
   - Tailwind CSS v4 PostCSS 플러그인 설정

### 컴포넌트 리팩토링
**문제**: 기존 커스텀 CSS를 Tailwind 유틸리티 클래스로 전환

**수정 파일**:
1. `frontend/src/App.tsx`
   - Tailwind 클래스로 레이아웃 재구성 (flex, grid, responsive padding)

2. `frontend/src/components/KanbanBoard.tsx`
   - grid 레이아웃, 카드 스타일, 드래그 앤 드롭 UI를 Tailwind로 전환

3. `frontend/src/components/FlowDiagram.tsx`
   - SVG 다이어그램, 범례를 Tailwind 클래스로 전환

4. `frontend/src/components/ApprovalPanel.tsx`
   - 승인 대기열, 카드, 버튼을 Tailwind로 전환

5. `frontend/src/components/PerformanceReview.tsx`
   - 성과 지표 대시보드, 차트를 Tailwind로 전환

### CSS 파일 정리
**수정 파일**:
- `frontend/src/components/KanbanBoard.css` (삭제)
- `frontend/src/components/FlowDiagram.css` (삭제)
- `frontend/src/components/ApprovalPanel.css` (삭제)
- `frontend/src/components/PerformanceReview.css` (삭제)

### 테스트 결과
| 항목 | 상태 |
|------|------|
| npm run build | ✅ 성공 (163ms) |
| CSS 번들 크기 | 13.54 kB (gzip: 3.76 kB) |

### 수정 완료일
- 2026-12-12


---

## 대시보드 리디자인 (2026-12-12)

### 컬럼 구조 변경
**기존**: 기획 | 디자인 | 개발 | QA | 배포 (5개, 이모지 아이콘)
**변경**: 작업 대기 | 기획 및 디자인 | 개발 | QA | 배포 (5개, 프로필 사진)

**수정 파일**:
- `frontend/src/components/KanbanBoard.tsx`
  - 컬럼 ID 변경: `pending`, `planning-design`, `development`, `qa`, `deploy`
  - 이모지 아이콘 → 프로필 사진 (기획 및 디자인, 개발, QA)
  - 카운트 스타일: 배경색 제거, 숫자만 표시

### 삭제된 컴포넌트
- ~~FlowDiagram.tsx~~: 흐름도 (요청에 따라 삭제)
- ~~PerformanceReview.tsx~~: 성과 지표 (요청에 따라 삭제)
- ~~ThemeToggle.tsx~~: 테마 전환 버튼 (미작동, 삭제)
- ~~useTheme.ts~~: 테마 훅 (삭제된 컴포넌트와 함께)

### 추가된 컴포넌트
- **IssueModal.tsx**: 이슈 등록 모달 팝업
  - 제목, 내용 입력 폼
  - GitHub API를 통해 이슈 생성

### App.tsx 재작성
- 메뉴(탭) 제거 → 대시보드 단일 페이지
- "작업보드" → "대시보드" 명칭 변경
- 현황판 섹션 추가 (총 이슈, 완료된 이슈, 완료율, 평균 소요 시간)
- 플로팅 버튼 (우측 하단 "+") → 이슈 등록 모달 열기

### 프로필 사진 추가
- `frontend/public/images/planning-design.png`
- `frontend/public/images/development.png`
- `frontend/public/images/qa-report.jpg`

### 테스트 결과
| 항목 | 상태 |
|------|------|
| npm run build | ✅ 성공 (195ms) |
| npm test | ✅ 9 passed |

### 수정 완료일
- 2026-12-12


---

## 프로젝트 종합 평가 (2026-12-12)

전체적인 아키텍처와 코드 품질에 대한 평가입니다.

### 강점 (Strengths)

1. **명확한 단계 분리**: 10단계 시스템(대기→종료)이 워크플로우를 잘 정의하고, 각 단계별 담당자 아이콘 매핑이 직관적

2. **보안 고려**:
   - Caddy를 통한 API Key 주입 방식으로 브라우저에 토큰 미노출
   - 웹훅 서명 검증, rate limit 대응 등 적절한 에러 핸들링

3. **실시간 업데이트**: WebSocket 연결로 이슈 상태 변경 즉시 반영

4. **테스트 커버리지**: 단위 테스트, 통합 테스트, E2E 테스트 구조가 잘 잡혀 있음

### 개선 제안 (Areas for Improvement)

#### 1. 사용성 (Usability)
- **10단계가 다소 많음**: 간단한 버그 수정 같은 경우 "대기→착수→개발→QA→배포→종료"만 필요할 텐데, 모든 단계를 거치도록 강요하지 않도록 **단계 skip/건너뛰기 기능** 추가 고려
- **드래그 앤 드롭 피드백**: 현재 "이동 중" 메시지보다 시각적으로 **고스트 이미지(반투명한 드래그 객체)**가 더 직관적
- **키보드 단축키**: 파워유저를 위한 빠른 단계 이동 단축키 (예: `1-0` 키로 해당 단계로 이동)

#### 2. 성능 (Performance)
- **번들 크기**: 현재 양호하지만(17KB main), 앞으로 기능이 추가되면 **code splitting** 필수
  - 예: `StageBoard`, `IssueModal`을 `React.lazy`로 분리
- **WebSocket 재연결**: 지수 백오프 로직은 좋지만, **재시도 상태 UI 표시**가 약함 (현재 "연결/재시도/끊김"만)

#### 3. 아키텍처 (Architecture)
- **오케스트레이터 상태 관리**: `issue_results` 딕셔너리가 메모리에만 저장 → 서버 재시작 시 유실
  - **SQLite/Redis 기반 캐싱** 추가 고려 (이미 WBS에 "SQLite 기반 결과 캐시" 백로그 있음)
- **단일 저장소 가정**: `GITHUB_REPO` 환경 변수가 단일 저장소만 지원
  - **멀티 리포지토리 지원** 필요 시 `GITHUB_REPOS` (쉼표 구분)로 확장

#### 4. 개발자 경험 (DX)
- **인라인 코드 주석**: 복잡한 로직(예: QA 피드백 루프, rate limit 대기)에 "왜" 설명 추가
- **API 문서 자동화**: FastAPI Swagger는 좋지만, **프론트엔드 타입 정의와 백엔드 API 스키마 동기화** 도구(예: openapi-typescript) 추가 고려

#### 5. 확장성 (Scalability)
- **에이전트 concurrent 실행**: 현재 이슈별 잠금(`asyncio.Lock`)으로 직렬화
  - 트래픽이 많아지면 **워커 풀(예: Celery, RQ)** 도입 검토
- **알림 시스템**: Slack/이메일 알림은 좋지만, **웹훅 실패 시 재시도 큐** 필요

### 전체 평가

**현재 상태**: MVP를 잘 완성한 상태로, 실제 운영에 필요한 핵심 기능(이슈 관리, 단계 자동화, 실시간 업데이트)이 모두 구현됨.

**다음 우선순위**:
1. **에러 복구 강화**: 드래그 앤 드롭 실패 시 롤백은 좋지만, **자동 재시도 로직** 추가
2. **모바일 최적화**: safe area 처리는 완료, 태블릿/데스크톱 **반응형 그리드** 개선
3. **성능 모니터링**: Lighthouse, Web Vitals 측정 후 **번들 크기 budgets** 설정

전반적으로 **견고한 구조와 좋은 코드 품질**을 가지고 있으며, 문서화(WBS, API, ARCHITECTURE)도 잘 되어 있습니다. 유지보수와 확장성이 높은 설계입니다.

---

## 검수 및 안정화 (2026-12-13)

상세 내용은 당시 루트 `REPORT.md`에 있었다(v0.25.1에서 삭제, git 기록에 남음). 모든 항목은 PR로 병합했다(#68~#87과 이후 PR).

### 실시간 통신
- [x] LLM(`AsyncOpenAI`)·GitHub·헬스 체크의 동기 호출을 스레드/비동기로 전환(이벤트 루프 차단 제거)
- [x] WebSocket 연결을 `App` 한 곳으로 통합(탭당 1개), 하트비트(ping/pong), 의도적 종료 시 재연결 금지, 탭 복귀·네트워크 복구 시 즉시 재연결
- [x] 서버 방송: 죽은 연결 정리, 병렬 전송과 타임아웃, 에이전트 진행 이벤트(`agent_started/finished/failed`)
- [x] 알림에 담긴 변경을 화면에 즉시 적용(반영 지연 단축)

### 긴급도(구 우선순위)
- [x] 긴급도 변경 API(`POST /api/update-priority`, 저장소 필수)와 상세 창 UI
- [x] 이슈 등록 시 선택한 긴급도를 `priority/*` 라벨로 저장
- [x] 같은 칸 안에서 긴급도 순 정렬
- [x] 화면·문서 표기를 "긴급도"로 변경(라벨·코드 이름은 유지)

### 단계 이동·UI
- [x] 드래그 앤 드롭을 `@dnd-kit/react`로 교체(마우스·터치·펜)
- [x] 카드의 선택 상자 제거, "상세보기" 버튼과 상세 창(상세 내용 표시, 등록 창과 같은 디자인)
- [x] 카드·칸에서 `border-radius` 제거, 토스트를 등록 버튼 높이·디자인에 통일
- [x] 저장소 표기에서 `deokbae-worker/` 제거, 맨 위로 버튼 추가
- [x] 이슈 이름을 `저장소#번호`(예: `ihatediv#91`)로 통일(카드·접근성 이름·상세 창·토스트·승인 패널)
- [x] 이슈 등록 모달 접근성(포커스 관리, `Escape`, 로딩 실패 안내), 공용 훅 `useModalFocus`
- [x] API 응답 Zod 검증, 린트 경고 0건

### 백엔드 정합성
- [x] `GitHubClient.add_comment`·`replace_label_group` 구현, 속도 제한 시 `sleep` 제거
- [x] `update-stage`에 `repo` 전달(멀티 저장소), 에이전트 없는 단계 이동 시 작업 등록 생략
- [x] GitHub 이슈 API가 돌려주는 PR을 이슈 목록에서 제외
- [x] 승인: 승인 시 배포 재개, 실행 뒤 승인 소진, 승인 요청에 저장소 저장(DB 자동 마이그레이션), 대시보드 승인 패널
- [x] 웹훅 비밀값이 없으면 웹훅 거부, `approval/request` 인증 추가
- [x] 에이전트 모델이 `DEFAULT_MODEL`을 따르도록 수정, `.env` 로드 순서 수정
- [x] `python main.py` 실행 시 승인 API가 등록되지 않던 문제와 Orchestrator 중복 생성 수정

### 운영
- [x] 기동 스크립트 로그 리다이렉션 수정, Tailscale Serve(tailnet 전용)로 전환(Funnel 끔)
- [x] Caddy SPA 폴백 순서 수정, Vite 개발 서버에 `/api`·`/ws` 프록시
- [x] 중복 파일(루트 로고·`check.png`·`src/types`)과 SQLite 런타임 파일(`*.db-shm`, `*.db-wal`) 정리
- [x] 저장소의 열린 이슈 13개 영구 삭제(사용자 요청)

### 남은 과제
- [ ] 실제 LLM(LM Studio, qwen 모델)으로 에이전트 전체 흐름 실행 검증
- [ ] `/ws` 인증(현재는 tailnet 전용이라 미적용)
- [ ] GitHub 웹훅 재사용 여부 결정(쓰려면 Caddy 경로와 외부 공개 필요)
- [x] 10단계 정의 정리: 노트의 정의와 구현 현황을 `docs/WORKFLOW.md`로 문서화(2026-12-13)
- [ ] 착수 단계의 이슈 분류·WBS 작성 자동화(착수 담당자가 노트에서 기획자/QA로 갈려 있어 먼저 정해야 함)
- [ ] 재고 단계의 담당자 자동 재배정, figma 연동(기획·디자인), 실제 배포 실행(merge·스크립트)

### 확인 단계 구현 (2026-12-13)
- [x] `confirm`(확인) 단계 추가: 배포가 성공하면 이슈를 `stage/confirm`으로 옮기고 승인 요청 생성 + 이슈 코멘트 + 알림(설정된 이메일·Slack·웹훅) + 대시보드 "확인 대기" 패널
- [x] 승인 → `stage/closed`, 반려 → `stage/review`(반려 사유를 이슈 코멘트로 기록), 대기 중인 요청이 없으면 409
- [x] 확인 단계가 아닌 곳으로 카드를 옮기면 대기 중이던 확인 요청 취소
- [x] 에이전트가 끝나면 바뀐 단계 라벨을 읽어 다음 에이전트를 이어서 실행(웹훅 불필요), 같은 단계 연쇄 3회 제한
- [x] QA: FAIL이면 `stage/development`로 되돌리고 PASS일 때만 `stage/deploy`로 이동(이전에는 FAIL이어도 배포로 넘어가고 `stage/qa` 라벨이 남았음)
- [x] 기획·디자인·개발·QA의 단계 라벨 이동을 `replace_label_group` 한 번으로 통일(옛 단계 라벨이 남던 문제 해소)
- [x] 배포 에이전트의 LLM 호출 `await` 누락 수정(이전에는 코루틴 객체가 보고서로 저장됨)
- [x] 문서 정정: README·ARCHITECTURE·API·DEVELOPMENT·DEPLOYMENT·AGENTS·docs/agents의 오래된 서술(웹훅 전제, 존재하지 않는 컴포넌트, 잘못된 요청 형식, 구현되지 않은 배포 기능, 라이선스 등)을 실제에 맞게 수정

### 5단계 개편 (2026-12-13)
- [x] 10단계 → 5단계: 대기 → 기획 및 디자인 → 개발 및 배포 → QA(대표) → 종료 (라벨 `pending, planning, development, qa, closed`)
- [x] 담당자 정리: 대표 겸 QA 담당자, 기획 및 디자인 담당자(기획자+디자이너 통합), 풀스택 개발자. QA 담당자와 QA·배포·디자인 단계 에이전트 삭제
- [x] 대기 검토 에이전트(`triage`): 이슈 등록 시 모델이 기획부터 할지 바로 개발할지 판단해 이동, 사유를 이슈 코멘트로 기록
- [x] `PlanDesignAgent`: 기획 → 디자인 순서 실행, 단계 라벨은 마지막에 한 번만 이동
- [x] 단계별 모델: `PLANNING_MODEL`(gemma-4-26b-a4b), `DEVELOPMENT_MODEL`(qwen4-35b-a3b), 없으면 `AGENT_MODEL` → `DEFAULT_MODEL`
- [x] QA 단계 = 대표 확인: 종료(이슈 닫힘) / 대기(재작업, 대기 검토 재시작). 확인 단계(confirm)·재고(review) 폐기
- [x] 종료 칸: 저장소별 접기 그룹(기본 접힘), 저장소마다 최근 50개 종료 이슈 표시, 종료로 옮기면 이슈 닫힘·다른 단계로 옮기면 다시 열림
- [x] 현황판 3단(대기 / 작업(기획 및 디자인 + 개발 및 배포 + QA) / 종료), 숫자만 표시하고 0은 `-`
- [x] 헤더 상단 고정(sticky), 화면 용어 "긴급도" → "중요도"
- [x] 개발 및 배포: PR 감시(`delivery.py`) — CI 성공 대기, CodeRabbit 인라인 지적과 CI 실패를 개발 모델이 고쳐 재푸시(최대 3회), CI 통과 시 squash 병합 후 QA로 이동, 중단 시 사유를 이슈 코멘트로 기록
- [ ] 실제 LLM으로 기획부터 병합까지 끝까지 실행 검증, 서버 재시작 후 진행 중이던 PR 감시 복구
- [x] 대기 검토를 순차 맡기로 변경: 기획 및 디자인 담당자(gemma)가 먼저 판단 → 안 맡으면 풀스택 개발자(qwen)가 판단 → 둘 다 안 맡으면 기획. 두 판단의 사유를 이슈 코멘트로 기록. JIT 자동 로드에서 모델 로드 낭비가 없는 순서(기획형은 gemma만, 바로 개발형은 다음 단계에서 쓸 qwen)
- [x] 저장소 `AGENTS.md`를 모든 에이전트(대기 검토 두 판단, 기획, 디자인, 개발, PR 수정)의 system 프롬프트에 프로젝트 규칙으로 자동 전달(없으면 규칙 없이 진행, 길면 잘라 표시)
- [x] 개발 에이전트가 LLM에 문자열을 넘기던 호출 형식 오류 수정(메시지 목록으로 호출). 이전에는 모킹 테스트만 있어 실제 LLM에서는 항상 실패했을 호출
- [ ] (아이디어) 이슈 이미지 첨부 + gemma 디자인 브리프, 신규 프로젝트 시작(멀티 업로드·저장소 생성·온보딩 질문과 답변), WBS 파트별 작성
- [x] 새 프로젝트는 "저장소 만들기 + AGENTS.md 올리기"만으로 시작: 처음 이슈를 등록한 저장소를 자동으로 기억해 보드에 표시(`repos.py`)
- [x] CI가 없는 저장소는 병합하지 않고 개발 에이전트가 CI 워크플로를 먼저 추가(저장소 구조·설정 파일을 근거로 제공), 그래도 검사가 없으면 멈춤. 이전에는 CI가 없으면 90초 뒤 검사 없이 병합했음
- [x] 단계 실행 실패(권한·PR 생성·LLM 연결 등)의 이유를 이슈 코멘트로 기록
- [x] 비서(좌측 하단 고정): 이상·긴급·병목 알림, `GET /api/status`(LLM 상태와 실행·대기·PR 감시 현황) (v0.25.0)
- [x] 이슈 목록 조회 속도 개선: 저장소·열림/닫힘 동시 조회와 불필요한 왕복 제거(약 7.6초 → 2.3초), 브라우저 보관 목록 먼저 표시 (v0.25.0)
- [x] 종료 칸 저장소 묶음에 열림 상태 꺾쇠 아이콘 (v0.25.0)
- [x] 점검 수정(v0.25.1): 저장소별 결과·잠금 구분, `bg-screen` 색 등록, 요청 제한 검사 즉시 실패, `print`→로거, 커밋 작성자 noreply, 옛 스크립트·보고서 제거
- [x] 새 프로젝트 양식으로 AGENTS.md 생성(PR 병합), 첫 이슈는 온보딩 뒤 자동 시작, 온보딩 이슈는 병합 시 자동 종료, `.env.example` 허용 (v0.26.0)
- [x] 하단 고정 버튼 여백을 본문과 같게, 양식 스택 정리(vanilla-extract, 백엔드 묶음 제거), 에이전트별 SKILL.md를 실제 지침으로 사용 (v0.27.0)
- [x] 빠진 릴리스 v0.5.0~v0.27.0(45개)을 버전별 병합 커밋에 발행, 병합마다 릴리스를 만드는 규칙 추가
- [x] 버그 수정(v0.27.1): 작업 폴더 밖 쓰기 차단, 병합 시 이슈 닫힘 방지, QA 승인 저장소 구분, 기본 브랜치, 테스트 DB 분리
- [x] 고도화·성능(v0.28.0): CI 로그 전달, 저장소 구조 전달, 자동 릴리스, 비서 알림, 상세 창 진행 기록, 목록 재조회 줄이기, 서버 캐시, 종료 이슈 정리
- [x] 정리(v0.28.1): 전역 CSS·쓰지 않는 파일·알림·지표·메서드 제거, Teko 로컬 글꼴, 단계 이름 공통화, E2E 재작성과 CI 실행
- [x] 리팩토링(v0.28.2): main.py를 라우터 4개와 common.py로 분할, 병합 후 처리 함수 분리, pyflakes 경고 0
- [x] 최종 점검 누락 정리(v0.28.3): 문서 정합성, 환경변수 문서화, 서버 버전 표기, 옛 테스트 스크립트 제거
- [x] 점검 탭(v0.29.0): 저장소별 버전·PR·CI·의존성·릴리스 점검과 등급, 현황·점검 탭(헤더와 함께 고정, 가로 2분할), 비서 알림 이동, 네온 그린 비서
- [x] 점검 항목 이슈 등록 버튼과 중복 방지, 페이지 제목·설명 정리 (v0.30.0)
- [x] 점검 이슈 중복 등록 방지(v0.30.1): 화면 즉시 등록됨, 서버 표식 확인·순차 처리
- [x] 자동화 점검 수정 1(v0.30.2): 기획·디자인 문서와 재작업 사유 전달, 결과 저장 키, 예외 시 대기열 정리, 대기 이동 시 검토, 잘못된 JSON 400
- [x] 자동화 점검 수정 2(v0.31.0): 복구 순찰(재시작·장애 뒤 자동 재시작, 3회 한도), 열린 PR 이어받기·재작업 새 브랜치, 작업 중 재시작 보호, PR 감시 리뷰 코멘트 오류
- [x] 자동화 점검 수정 3(v0.32.0): 점검 이슈를 끝까지 자동 처리(설정은 API로 직접, 해결 확인 뒤 QA 없이 닫기), LLM 호출 직렬화와 모델 적재 실패 재시도
- [x] 대표 개입 최소화(v0.33.0): QA는 중요도 높음만, 오래 열린 봇 PR 자동 병합, 대표 조치용 QA 안내 문구
- [x] 자동 점검(v0.34.0): 30분마다 점검 이슈 자동 등록, 봇 PR 즉시 병합, 리뷰 지적만 남으면 한도 뒤 병합
- [x] 자동 QA(v0.35.0): 중요도 높음도 병합 뒤 기본 브랜치 CI로 확인해 종료·재작업, 테스트 로그를 실제 서버 로그와 분리
- [x] 의존성 보안 경고를 Dependabot 보안 업데이트로 처리, 모델 응답 파싱 보강·원문 기록(v0.36.0)
- [x] CI가 실패한 봇 PR 자동 수정, 보안 업데이트 켠 시각 파일 저장, 개발 지침에 한자 금지·Dependabot 주 버전 제외(v0.37.0)
- [x] 검수 3차 1~9(v0.38.0): 병합 뒤 처리 중복·재시작 버그, 한자 정리·재발 방지, 문서 현행화, 자동 점검 요청 절약, 로그 크기 제한, 점검 탭 처리됨 표시, ship.sh, .impeccable 로컬 제외
- [x] 검수 3차 10~11(v0.38.1): 오케스트레이터 분리(recovery·after_merge·task_types), 점검 탭 지연 로딩
- [x] 자동 시작·재시작 감시(launchd + watchdog.sh), start-servers가 LM Studio도 켬(v0.39.0)
- [x] 새 프로젝트 자동 진행(v0.41.0): 등록 창 이슈/프로젝트 탭, 저장소 생성·설정·개발 뼈대·AGENTS.md·문서·ROADMAP 작업 이슈 차례 실행
- [x] 새 프로젝트 실전 시험(test-repo)에서 나온 수정(v0.41.1~v0.41.8): 준비 중 자동 점검 등록 중지, PR 없는 새 저장소 상태 조회 오류, 이슈 제목 접두사 정리([프로젝트 설정]·[점검]만 유지, 번호·"온보딩" 문구 제거), PR 제목 종류(docs·feat), 양식에서 언어·상태 데이터 제거(TypeScript 고정), 문서 용어 통일
- [x] CineHouse 최종 시험에서 나온 수정(v0.44.1~v0.46.0): 진행 기록 한국 시간, ROADMAP 작업은 대기 검토 없이 화면 작업만 기획·디자인, 개발 모델 출력 한도 32768·대기 1200초, 지시문에 오늘 날짜, 양식에 백엔드 묶음·외부 API 칸(키는 받지 않고 지움)
- [x] 다시 설계(v1.0.0, `docs/REDESIGN.md`): 개발은 OpenCode(qwen, Docker 안)가 직접 읽고·고치고·검사, 디자이너(gemma + 브라우저)가 레퍼런스를 직접 보고 DESIGN.md·디자인 지시·디자인 검수, ROADMAP 8~12개로 묶음
- [x] CineHouse 실행 보고서(`docs/CINEHOUSE-RUN-REPORT.md`, 2026-12-17): 6시간 26분 실행의 단계별 모델·시간, 결과물 치명 문제 3건, 레퍼런스 유사도(기준 약 40%, 화면 약 20%), 시간 단축 방법, Claude 개입 기록
- [x] 탭 스와이프와 뒤로가기로 팝업 닫기(v1.4.0, 2026-12-17): 현황·점검 탭을 Swiper 슬라이드로, 이슈 등록·상세 창과 비서 알림 목록은 뒤로가기(모바일 뒤로가기 버튼 포함)로 닫힘
- [x] CineHouse 보고서 후속 수정(v1.4.1, 2026-12-17): 마지막 검수 거짓 통과·검수 서버 가짜 환경변수·외부 연동 분류·ROADMAP 화면 하나 규칙·새 프로젝트 규칙 틀(E2E·공개 환경변수·CSS 변수). 출력 한도는 측정 결과 유지
- [x] qwen 하나·개발/배포 분리(v2.0.0, 2026-12-17): gemma·기획/디자인 단계·대기 검토·마지막 검수 제거, 화면 작업은 개발 qwen이 레퍼런스 캡처·분석, preset 확인, 중요도 순 처리와 높음 끼어들기, 보드 5칸
- [x] v2.0.0 리허설(rehearsal-1217)과 후속 수정: ROADMAP 작업 PR #27~#33 병합, 높음 끼어들기·PR 충돌 해결 확인. 충돌 해결·충돌 표시가 남은 package.json·남은 병합 상태 정리·CI 작업이 아니면 워크플로 변경 되돌림(test-web #5)
- [x] 안정화(v2.1.0, 2026-12-17): 높음은 진행 중인 개발을 멈추지 않고 줄 맨 앞에만 섬, 같은 저장소의 다음 개발은 앞 PR이 끝난 뒤 시작, 점검 탭 "이상 없음" 문구 제거
- [x] 시작 전 점검(v2.1.1, 2026-12-17): Docker·실행 이미지를 못 쓰면 프로젝트 생성 거부, 개발·PR 수정·디자인 기준은 옛 방식으로 넘어가지 않고 멈춤, watchdog이 Colima를 켜고 status에 Docker 표시(test-2에서 발견)
- [x] 테스트 전 정비(v2.2.0, 2026-12-17): 점검 탭에 들어올 때마다 최신 점검(30초 간격), 프로젝트 설정 문서 이슈는 `.md`만 변경, 기본 문서 병합 뒤 첫 릴리스 v0.1.0 발행
- [x] MVP 우선·화면 정비(v2.3.0, 2026-12-17): ROADMAP은 MVP(Phase 0·1)만 작업 이슈로 만들고 MVP 뒤 멈춤, CodeRabbit 건너뜀 시 수동 리뷰 요청, 현황 탭 진입 시 갱신, 팝업 열린 동안 스크롤 잠금, 탭 패널 최소 높이 화면 높이(test-3에서 결정)
- [x] 단계 개편(v3.0.0, 2026-12-18): 대기 → 착수 → 개발 → QA → 종료, 기획자·개발자 두 에이전트, 착수 객관식 질문과 기획서, 대기는 등록순(높음만 맨 앞), CodeRabbit 리뷰 필수(10분 안에 없으면 멈춤), 멈춤 표시, 종료 시 소요 시간 기록, 옛 QA 단계·QA 담당자·웹훅 제거, watchdog의 LM Studio 상태 오판 수정
- [x] 쉬운 설치(v3.1.0, 2026-12-18): 설치 안내 `docs/SETUP.md`, 실행 명령 `ihatediv on/off/status`, 모델 이름 한 줄 설정(preset 확인은 선택), `setup.sh`가 API 키 생성·모델 목록·실행 이미지 빌드, 경로·계정·주소 고정값 제거, README 어조 변경
- [x] 리뷰 대기 15분(v3.1.1, 2026-12-18): CodeRabbit 리뷰 대기 기본값 10분 → 15분(test-3 #23에서 9분 47초)
- [x] test-4 개선(v3.2.0, 2026-12-18): 다시 진행 버튼, 다음 작업 착수 미리 하기, CodeRabbit 한도 자동 대기, 대표 결정 사항 쌓기·질문 기준 좁히기, 추천 보기 맨 앞, 모바일 착수 질문, 끌어 놓기 지연, 새 프로젝트 준비 표시
- [x] 시간 단축(v3.3.0, 2026-12-18): CodeRabbit 리뷰 PR당 한 번, 디자인 기준 작성 설치 생략·브라우저 조작 제한
- [x] 테스트 전 검수(v3.3.1, 2026-12-18): 문서 옛 표현·개인 주소·설정 예시 누락·정적 검사 지적 정리, CLAUDE.md 추가
- [x] 문서 최신화(v3.3.4, 2026-12-19): 사용 가이드 추가·README 링크, GUIDE.md 옛 내용(담당자 이미지·카드 옮겨 재개·리뷰 규칙) 정리
