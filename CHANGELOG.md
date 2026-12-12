# Changelog

이 프로젝트의 모든 주요 변경 사항은 이 파일에 기록됩니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 기반으로 하며, 버전 관리는 [Semantic Versioning](https://semver.org/lang/ko/)을 따릅니다.

## 0.12.1 - 2026-12-13

### 수정
- 실수로 커밋돼 있던 SQLite 런타임 파일(`approval_queue.db-shm`, `approval_queue.db-wal`)을 추적 대상에서 제외하고 `.gitignore`에 추가

## 0.12.0 - 2026-12-13

### 변경
- 다른 기기에서 바꾼 단계·우선순위를 WebSocket 알림에 담긴 내용으로 먼저 화면에 적용하고, 뒤에서 전체 목록을 다시 읽어 맞춤(반영 지연 단축)

## 0.11.2 - 2026-12-13

### 변경
- 루트에 중복 커밋된 `check.png`, 로고 PNG 2개, `src/types/api.d.ts` 삭제(같은 파일이 `frontend/` 아래에 있음). 이 중복은 타입 생성 스크립트의 기본 출력 경로(`../src/types/api.d.ts`)가 잘못돼 생긴 것이라 `src/types/api.d.ts`(frontend 기준)로 수정

## 0.11.1 - 2026-12-13

### 수정
- 에이전트가 `.env`의 `DEFAULT_MODEL`을 무시하고 고정 모델명(`qwen2.5-coder-32b`)을 쓰던 문제: `AGENT_MODEL`이 없으면 `DEFAULT_MODEL`을 따름

## 0.11.0 - 2026-12-13

### 추가
- API 응답을 Zod로 검증(형식이 틀리면 화면에 잘못된 데이터가 들어가지 않고 오류로 처리), 서버 오류 사유(`detail`)를 메시지에 표시

### 수정
- 린트 경고 `set-state-in-effect` 해소(초기 로딩을 취소 가능한 비동기 함수로 변경)

## 0.10.1 - 2026-12-13

### 수정
- 이슈 등록 모달 접근성: 열 때 입력으로 포커스 이동, Tab 순환 가두기, `Escape`로 닫기, 닫은 뒤 트리거로 포커스 복귀, 우선순위 버튼에 `aria-pressed`와 그룹 레이블, 저장소 목록 로딩 실패 안내

## 0.10.0 - 2026-12-13

### 추가
- 승인 요청에 저장소를 저장(기존 DB는 `repo` 컬럼을 자동 추가)하고, 승인 시 그 저장소에서 배포를 재개. 승인 패널에 저장소 표시

## 0.9.2 - 2026-12-13

### 수정
- `GITHUB_WEBHOOK_SECRET`이 없으면 서명 검증을 건너뛰던 문제: 이제 웹훅을 503으로 거부

## 0.9.1 - 2026-12-13

### 수정
- 서버 재기동 후 이슈 목록이 비던 문제: 전역 오케스트레이터가 `.env`를 읽기 전에 GitHub 클라이언트를 만들어 토큰이 비어 있었음(`orchestrator.py`에서 `load_dotenv()`를 먼저 호출)

## 0.9.0 - 2026-12-13

### 추가
- **배포 승인 패널**: 대시보드에서 승인 대기 중인 배포를 승인·거부(대기 건이 있을 때만 표시)

## 0.8.3 - 2026-12-13

### 수정
- 에이전트 내부의 GitHub 호출과 헬스 체크가 이벤트 루프를 막던 문제(스레드 실행으로 전환)

### 추가
- 에이전트 진행 이벤트(`agent_started`, `agent_finished`, `agent_failed`)를 WebSocket으로 방송해, 에이전트가 단계를 옮기면 대시보드가 바로 갱신됨

## 0.8.2 - 2026-12-13

### 수정
- 배포를 실행하면 승인을 소진해, 다음 배포 때 다시 승인을 받도록 수정

## 0.8.1 - 2026-12-13

### 수정
- 배포 승인(`/api/approval/{번호}/approve`) 시 보류된 배포 단계를 이어서 실행(본문에 `repo`를 보내면 해당 저장소)

### 변경
- 기동 스크립트가 Tailscale Funnel(인터넷 공개) 대신 Serve(tailnet 전용)를 사용

## 0.8.0 - 2026-12-13

### 추가
- **우선순위 변경**: `POST /api/update-priority`(저장소 필수)와 카드의 우선순위 선택 상자 추가, 같은 칸 안에서 우선순위 순 정렬
- **키보드·터치용 이동**: 카드의 단계 선택 상자(드래그 대안)
- `GitHubClient.add_comment`, `replace_label_group` 추가
- 하트비트(ping/pong), 탭 복귀·네트워크 복구 시 즉시 재연결

### 수정
- 이슈 등록 시 고른 우선순위가 저장되지 않던 문제(`priority/*` 라벨로 저장)
- LLM 호출(`AsyncOpenAI`)과 GitHub 호출(`asyncio.to_thread`)이 이벤트 루프를 막아 WebSocket이 멈추던 문제
- 탭당 WebSocket 3개 연결과 이슈 재조회 중복(연결·상태를 App 한 곳으로 통합, 재조회 합치기)
- 의도적으로 끊어도 재연결하던 문제, 죽은 연결이 방송 목록에 쌓이던 문제
- `python main.py` 실행 시 승인 API가 등록되지 않던 문제, 오케스트레이터 인스턴스 중복
- 단계 변경이 항상 첫 저장소를 대상으로 하던 문제(`repo` 전달), 에이전트가 없는 단계 이동 시 작업이 조용히 죽던 문제
- `POST /api/approval/request` 인증 누락
- 기동 스크립트 로그 리다이렉션 오류, Caddy SPA 폴백 순서
- 드래그 고스트의 `innerHTML` 사용(이슈 제목 삽입)

### 변경
- 개발 서버(`npm run dev`)에서 `/api`, `/ws`를 백엔드로 프록시
- 속도 제한 시 `sleep`으로 대기하지 않고 즉시 실패 처리

## [Unreleased]
<!-- 0.8.0 이전에 쌓인 미분류 항목 (다음 정리 때 버전별로 옮길 것) -->

### Fixed
- **WebSocket 실시간 갱신**: Caddy 프록시 설정 수정으로 WebSocket 연결 안정화
  - `Connection: Upgrade`, `Upgrade: websocket` 헤더 명시적 전달
  - `/ws` 및 `/ws/*` 경로에 대한 WebSocket 프록시 설정 강화

### Changed
- **연결 상태 표시**: `ConnectionStatus` 컴포넌트를 WebSocket 연결 상태로 변경
  - 연결됨: 초록 점 + "실시간"
  - 재연결 중: 노란색 점 + 시도 횟수/남은 시간
  - 끊김: 빨간색 점 + "연결 끊김"

## [0.8.0] - 2026-12-12

### Added
- **10단계 시스템**: 대기, 착수, 기획, 디자인, 개발, QA, 배포, 확인, 재검토, 종료 (기존 5단계 → 10단계 확장)
- **StageBoard 컴포넌트**: KanbanBoard에서 이름 변경 (10단계 시스템에 맞춤)
- **이슈 카드 정보 표시**: 저장소·우선순위 표시, 드래그 중 시각적 피드백
- **에이전트 자동 할당**: 단계 변경 시 orchestrator 트리거하여 해당 담당자 에이전트 실행
- **safe area 처리**: 모바일 노치·홈바 대응 (env(safe-area-inset-*))

### Changed
- **Teko 폰트 로고**: 헤더 로고를 Teko 폰트 텍스트로 변경 (이미지 제거)
- **사각형 플로팅 버튼**: 원형 → 사각형 변경 (UI 일관성)
- **드래그 앤 드롭 강화**: 단계 변경 시 에이전트 자동 할당 트리거, 성공/실패 피드백 메시지

### Removed
- **로고 이미지**: `/images/logo.svg` 사용 제거 (Teko 텍스트 로고로 대체)

---

## [0.7.0] - 2026-12-12

### Added
- **백엔드 API 엔드포인트**: `GET /api/repos`(저장소 목록), `POST /api/issues`(이슈 생성) 추가. 프론트엔드는 더 이상 GitHub API를 직접 호출하지 않음
- **API Key 주입**: Caddy가 `X-API-Key` 헤더를 자동 주입하므로 브라우저에 토큰을 노출하지 않음. `start-servers.sh`가 `.env`에서 키를 읽어 export

### Changed
- **이슈 등록 모달**: 저장소 목록을 `/api/repos`에서, 이슈 생성을 `POST /api/issues`로 호출 (기존 `githubService.fetchRepos()` 직접 호출 제거)
- **칸반 보드 단계 변경**: `/api/update-stage` 엔드포인트 사용 (존재하지 않는 `/api/issues/{id}/stage` 경로 제거)
- **API 클라이언트 신규 생성**: `frontend/src/services/api.ts` — 백엔드 `/api/*` 호출 전담

### Removed
- **App.css**: 미사용 스타일 파일 삭제 (tailwind.config.js는 데드 코드로 유지)

---

## [0.6.0] - 2026-12-12

### Added
- **저장소 선택 셀렉터**: 이슈 등록 모달에서 저장소를 먼저 고른 뒤 제목·내용을 입력 (저장소 → 제목 → 내용 순). 열 때마다 GitHub API에서 목록을 다시 가져와 저장소 추가·삭제가 즉시 반영됨
- **헤더 로고**: 플로피 디스크 SVG 로고 + "ihatediv" 워드마크 ("대시보드" 문구 대체)
- **버전 표시**: 헤더 우측에 현재 버전 표시. `package.json` 버전을 빌드 시점에 주입하므로 버전 변경 시 자동 반영

### Changed
- **이슈 등록 버튼**: 불투명 형광 바탕 → 형광 투명색(`bg-crt-fg/20`) 바탕으로 변경
- **닫기 버튼**: ✕ 아이콘 크기 확대 (30px)
- **칸반 보드 좌우 간격**: `overflow-auto` 제거로 현황판 섹션과 동일 간격 유지 (내부 스크롤바로 인한 여백 차이 제거)
- **QA 아이콘**: 흰색 배경 제거 (가장자리 플러드 필로 투명 PNG 변환, 내부 세부 정보는 보존)

### Removed
- ~~mock data~~: GitHub API 실패 시 더미 데이터 대신 빈 배열 반환

---

## [0.5.0] - 2026-12-12

### Added
- **대시보드 리디자인**: 5단계 칸반 보드 (작업 대기, 기획 및 디자인, 개발, QA, 배포)
- **프로필 사진**: 각 단계별 담당자 이미지 (기획/디자인, 개발, QA)
- **현황판 섹션**: 총 이슈, 완료된 이슈, 완료율, 평균 소요 시간 요약
- **이슈 등록 모달**: 플로팅 버튼(+)으로 여는 모달 팝업

### Changed
- **KanbanBoard.tsx**: 이모지 아이콘 → 프로필 사진, 카운트 스타일 (배경 없는 숫자)
- **App.tsx**: 메뉴(탭) 제거 → 대시보드 단일 페이지, "작업보드" → "대시보드" 명칭 변경

### Removed
- ~~FlowDiagram.tsx~~: 흐름도 (요청에 따라 삭제)
- ~~PerformanceReview.tsx~~: 성과 지표 (요청에 따라 삭제)
- ~~ThemeToggle.tsx~~: 테마 전환 버튼 (미작동, 삭제)
- ~~useTheme.ts~~: 테마 훅 (삭제된 컴포넌트와 함께)

---
## [0.4.0] - 2026-12-12

### Added
- **워크스페이스 관리**: `agent-server/workspace.py` (저장소 클론, 브랜치 생성, 커밋, 푸시, 정리)
- **보안 정책**: `agent-server/policy.py` (보호 경로, 변경 파일 수 제한 50개, 커밋 메시지 검증)
- **개발 에이전트 실동작**: LLM 출력 파싱(`===FILE: path===`), 워크스페이스에 실제 코드 적용, 브랜치/커밋/푸시/PR 생성
- **QA 기계적 판정**: type-check/test/build exit code 기반 1차 판정, 통과 후에만 LLM 리뷰 실행
- **오케스트레이터 이슈별 잠금**: 동일 이슈·단계의 중복 작업 방지 (asyncio.Lock + 큐 키 추적)

### Changed
- **development.py**: 코멘트만 달던 방식에서 실제 코드 수정·PR 생성 방식으로 재작성
- **qa.py**: 하드코딩된 Mac 경로 제거, WorkspaceManager 사용, 기계적 검사 우선 + 모호 시 FAIL

### Fixed
- **qa.py**: `await` 없는 GitHubClient 메서드 호출로 인한 실행 깨짐 수정
- **orchestrator.py**: 동시 작업 처리 시 이슈별 잠금 미적용 문제 수정

---


## [0.3.1] - 2026-12-12

### Fixed
- **로거**: 구조화 컨텍스트를 `print()` 키워드 인자로 전달해 발생하던 서버 시작 실패(`TypeError`) 수정
- **CI**: Node.js 버전을 `lts/*`로 변경 (undici@8.x가 요구하는 Node >= 22.19.0 대응)
- **빌드**: KanbanBoard 문법 오류, 미사용 import, vitest-axe 매처 타입 등 빌드·테스트 오류 수정
- **테스트**: 헬스 체크 테스트에 외부 의존성 목킹 추가

---
## [0.3.0] - 2026-12-12

### Added
- **CI 파이프라인**: GitHub Actions 워크플로우 (oxlint, Vitest, pytest, build)
- **E2E 테스트**: Playwright 기반 기본 흐름 테스트 (작업보드, 흐름도, 성과 지표 탭)
- **WebSocket 자동 재연결**: 지수 백오프 기반 재연결 로직 (최대 10회)
- **ErrorBoundary**: 전역 및 국소 에러 바운더리 컴포넌트
- **접근성 자동 검사**: vitest-axe 기반 접근성 위반 테스트
- **코드 스플리팅**: React.lazy 기반 동적_import, 수동 청크 분리

### Changed
- App.tsx: 코드 스플리팅 및 ErrorBoundary 적용
- vite.config.ts: 수동 청크 설정 추가

---

## [0.2.0] - 2026-12-11

### Added
- 대시보드 REST API: `GET /api/issues` (이슈 목록 + 단계 라벨 매핑), `POST /api/update-stage` (단계 변경)
- WebSocket 실시간 업데이트 브로드캐스트 (`issue_updated` 이벤트)
- 탭 내비게이션 통합 (작업보드 · 흐름도 · 성과 지표 3개 뷰)
- `GITHUB_REPO` 환경 변수 (대시보드에서 조회할 저장소, 기본값 `deokbae-worker/ihatediv`)

### Changed
- 앱 레이아웃 스타일 추가 (헤더, 탭 내비게이션, 콘텐츠 영역)

---

## [0.1.0] - 2026-12-11

### Added
- 프로젝트 초기 구조 구성 (React + Vite 프론트엔드, FastAPI 에이전트 서버)
- 멀티 에이전트 시스템 (기획, 디자인, 개발, QA, 배포)
- GitHub API 연동 (이슈, 라벨, PR 관리)
- LLM 클라이언트 (LM Studio / Ollama)

## 0.9.0 - 2026-12-12

### 추가
- **멀티 리포지토리 지원**: `GITHUB_REPOS` 환경 변수로 여러 저장소의 이슈를 집계하여 표시
- **SQLite 캐싱**: 오케스트레이터 상태를 SQLite에 영구 저장, 서버 재시작 후에도 유지
- **API 문서 자동화**: `models.py에 Pydantic 응답 모델 추가`, OpenAPI 스키마에서 TypeScript 타입 동기화
- **WebSocket 재연결 UI 강화**: `ConnectionStatus` 컴포넌트 추가, 재시도 상태 표시 (시도 횟수, 남은 시간)
- **에이전트별 이슈 요약**: `AgentSummary` 컴포넌트 추가, 에이전트별 보유 이슈 수 표시 (0개인 에이전트는 숨김)
- **알림 시스템 재시도 큐**: `notification.py`에 실패한 알림 재시도 로직 추가

### 변경
- **현황판 재설계**: 총 이슈/완료된 이슈 → Total/Task로 변경, 완료율·평균 소요 시간 제거
- **헤더 간소화**: 버전 정보 제거, 연결 상태만 표시
- **모달 리사이즈 방지**: 이슈 등록 모달의 내용 리사이즈 차단 (CSS)
- **플로팅 버튼 safe area 대응**: 모바일 홈바 영역에 자동 대응 (env(safe-area-inset-bottom))
- **的文 "수정": "새 이슈 등록" → "이슈 등록"**

### 제거
- **버전 표시**: 헤더에서 버전 정보 제거 (연결 상태만 표시)
- **완료율·평균 소요 시간**: 대시보드에서 제거 (에이전트별 이슈 수만 표시)

