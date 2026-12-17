# ihatediv Agent Server API 문서

> FastAPI 자동 생성 Swagger/OpenAPI 문서: `http://localhost:8000/docs`

## 목차
- [인증](#인증)
- [API 엔드포인트](#api-엔드포인트)
- [WebSocket](#websocket)
- [헬스 체크](#헬스-체크)

## 인증

- **`/api/*`**: `X-API-Key: <IHATEDIV_API_KEY>` 헤더가 필요합니다(없으면 403, 키가 틀리면 403, 서버에 키가 없으면 503). 운영에서는 Caddy가 이 헤더를 붙이므로 브라우저는 신경 쓰지 않아도 됩니다.
- **`POST /webhook/github`**: GitHub 서명으로 검증합니다. `X-Hub-Signature-256: sha256=<signature>`, 계산은 `HMAC-SHA256(body, GITHUB_WEBHOOK_SECRET)`. `GITHUB_WEBHOOK_SECRET`이 없으면 503, 서명이 틀리면 401.
- **인증 없음**: `/`, `/health*`, `/ws`(WebSocket)

## API 엔드포인트

### 루트
```
GET /
```
서버 상태 확인

**Response**
```json
{
  "status": "ok",
  "service": "ihatediv Agent Server",
  "version": "1.0.0"
}
```

### 웹훅
```
POST /webhook/github
```
GitHub 웹훅 이벤트 처리 (라벨 변경 → 에이전트 트리거)

**Headers**
- `X-Hub-Signature-256`: 웹훅 서명

**Request**
```json
{
  "action": "labeled",
  "issue": {"number": 1, "title": "..."},
  "label": {"name": "stage/development"},
  "repository": {...}
}
```

**Response**
```json
{
  "status": "accepted",
  "stage": "planning",
  "issue": 1
}
```

### 이슈 목록 조회
```
GET /api/issues
```
`GITHUB_REPOS`(쉼표 구분, 없으면 `GITHUB_REPO`)와 이슈를 등록하면서 기억된 저장소의 **열린 이슈**와, 저장소마다 최근 **종료(닫힌) 이슈 50개**(`stage/closed` 라벨)를 모아 돌려줍니다(PR은 제외). 쿼리 파라미터는 없습니다.

**Response**
```json
{
  "issues": [
    {
      "id": 1,
      "title": "US-3: 기기 설치 페이지",
      "stage": "development",
      "repo": "deokbae-worker/ihatediv",
      "priority": "보통",
      "body": "이슈 본문",
      "labels": ["priority/보통", "stage/development"]
    }
  ],
  "repos": ["deokbae-worker/ihatediv"]
}
```
`stage`는 `stage/*` 라벨(없으면 `pending`; 옛 라벨은 화면에서 대기로 보임), `priority`(화면 표기는 "중요도")는 `priority/*` 라벨(없으면 `보통`)에서 읽습니다.

### 단계 변경
```
POST /api/update-stage
```
이슈 라벨을 수정하여 단계 변경 (드래그 앤 드롭)

**Request**
```json
{
  "issue_id": 123,
  "stage": "planning",
  "repo": "deokbae-worker/ihatediv"
}
```
`stage`는 `pending, planning, development, qa, closed` 중 하나이고, `repo`를 생략하면 기본 저장소를 씁니다. `closed`로 옮기면 GitHub 이슈가 닫히고, 다른 단계로 옮기면 다시 열립니다.

**Response**
```json
{
  "status": "success",
  "issue_id": 123,
  "new_stage": "planning",
  "message": "이슈 #123의 단계가 planning(으)로 변경되었습니다"
}
```

## WebSocket

### 연결
```
WS /ws
```
실시간 업데이트를 위한 WebSocket 연결

**CLIENT → SERVER**
```json
{ "type": "ping" }
```
서버는 `{"type": "pong"}`으로 답합니다(25초마다 보내 연결이 살아 있는지 확인). 단계 변경은 WebSocket이 아니라 `POST /api/update-stage`로 합니다.

**SERVER → CLIENT** (전체 목록은 아래 "추가된 엔드포인트와 메시지"를 보세요)
```json
// 이슈 단계가 바뀜
{ "type": "issue_updated", "issue_id": 123, "repo": "deokbae-worker/ihatediv", "new_stage": "planning" }

// GitHub 웹훅으로 단계 라벨이 붙음
{ "type": "stage_changed", "stage": "planning", "issue": 123, "repo": "deokbae-worker/ihatediv" }
```

## 헬스 체크

### 전체 헬스 체크
```
GET /health
```
LLM 및 GitHub API 연결 상태 확인

**Response**
```json
{
  "status": "healthy",
  "timestamp": 1234567890,
  "components": {
    "llm": {
      "status": "healthy",
      "base_url": "http://localhost:1234/v1",
      "response_time_ms": 100.0
    },
    "github": {
      "status": "healthy",
      "username": "deokbae-worker",
      "rate_limit": {
        "remaining": 4999,
        "limit": 5000,
        "reset": 1234567890
      },
      "response_time_ms": 200.0
    }
  }
}
```

### LLM 헬스 체크
```
GET /health/llm
```
LLM 서버 연결 상태 확인

**Response**
```json
{
  "status": "healthy",
  "base_url": "http://localhost:1234/v1",
  "response_time_ms": 100.0,
  "timestamp": 1234567890
}
```

### GitHub 헬스 체크
```
GET /health/github
```
GitHub API 연결 상태 및 rate limit 정보 확인

**Response**
```json
{
  "status": "healthy",
  "timestamp": 1234567890,
  "user": "deokbae-worker",
  "rate_limit": {
    "remaining": 4999,
    "limit": 5000,
    "reset": 1234567890
  }
}
```

## 환경 변수

### 필수
- `GITHUB_TOKEN`: GitHub API 토큰 (required)
- `GITHUB_REPO`: 대상 저장소 (owner/repo 형식, default: deokbae-worker/ihatediv). 여러 저장소는 `GITHUB_REPOS`(쉼표 구분)로 지정하면 이쪽이 우선합니다
- `IHATEDIV_API_KEY`: `/api/*` 인증 키 (없으면 모든 API가 503)
- `GITHUB_WEBHOOK_SECRET`: 웹훅 서명 검증 비밀값 (없으면 웹훅 거부)

### 선택
- `LLM_BASE_URL`: LLM API 서버 URL (default: http://localhost:1234/v1, LM Studio)
- `LLM_API_KEY`: API 키 (로컬이므로 더미 값 가능)
- `DEFAULT_MODEL`: 기본 모델명 (default: qwen2.5-coder-32b)
- `AGENT_RESULTS_DB`, `APPROVAL_DB_PATH`, `AGENT_WORKSPACE_ROOT`: 에이전트 결과 DB·QA 승인 DB·작업 폴더 경로 (테스트는 임시 경로)
- `LOG_FILE`: 구조화 로그(JSON 줄) 파일 (default: `agent-server/logs/agent_server.log`. 화면 출력은 `logs/backend.log`)
- `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`: 모델 한 번 답변의 최대 토큰(생각 토큰 포함)과 온도 (default: 32768, 0.7). 생각하기를 끌 수 없는 개발 모델이 생각에만 한도를 다 써 본문이 비지 않게 넉넉히 둔다
- `ONBOARDING_AUTO`: 새 저장소 첫 이슈 때 AGENTS.md 준비·프로젝트 문서 작성을 먼저 진행 (default: 1, 0이면 끔)
- `TEMPLATES_DIR`: 틀 문서 위치(AGENTS.md·ROADMAP·기본 문서) (default: 저장소의 `templates/`)
- `AGENT_GIT_NAME`, `AGENT_GIT_EMAIL`: 에이전트 커밋 작성자 (default: `deokbae-worker`, 그 계정의 GitHub noreply 주소)
- `ISSUES_CACHE_SECONDS`: `/api/issues` 캐시 시간 (default: 5, 0이면 끔)
- `REPO_HEALTH_CACHE_SECONDS`: `/api/repo-health` 캐시 시간 (default: 300)
- `INSPECTION_EXCLUDE`: 점검에서 뺄 저장소 이름, 쉼표 구분 (default: `ihatediv`. 프로필 저장소는 항상 뺌)
- `KNOWN_REPOS_FILE`: 처음 이슈를 등록한 저장소를 기억하는 파일 (default: `agent-server/known_repos.json`)
- `AGENTS_MD_MAX_CHARS`: 대상 저장소의 `AGENTS.md`를 에이전트 프롬프트에 넣을 최대 글자 수 (default: 12000, 넘으면 앞부분만)
- `MAC_NOTIFY`(default: 1): 대표에게 맥 알림 센터로 알린다(점검 "심각" 항목 새 등록, 작업 멈춤(자동 재시도·자동 배포·새 프로젝트·봇 PR 수정 중단), QA 확인 필요). 같은 알림은 10분 안에 한 번만. 0이면 끈다(`mac_notify.py`)
- `LOCAL_CHECK`(default: 1), `LOCAL_FIX_ROUNDS`(default: 2), `LOCAL_CHECK_IMAGE`(default: `node:22-bookworm`), `LOCAL_CHECK_TIMEOUT_SECONDS`(default: 1200): 푸시 전 검사. 개발 에이전트가 커밋하기 전에 Docker 안에서 저장소 CI 파일이 부르는 패키지 스크립트를 같은 순서로(설치 뒤, e2e 제외. CI 파일이 없으면 lint → typecheck → test → build) 돌리고, 실패하면 출력을 모델에게 보여 줘 고치게 한 뒤 다시 검사한다. 작업 폴더는 읽기 전용으로 넘긴다. 0이면 끈다
- `LLM_THINK_LIMIT_SECONDS`(default: 150): 응답을 stream으로 받으며, 본문 없이 생각만 이 시간을 넘기면 끊고 빈 응답으로 돌려준다(개발 에이전트는 "짧게 생각하고 바로 출력하라"며 한 번 다시 묻는다). 0이면 끈다
- `LLM_TIMEOUT_SECONDS`: LLM 호출 한 번의 제한 시간 (default: 1200, JIT 모델 로드와 긴 답변(32768토큰은 초당 약 58토큰으로 9분 반)을 기다릴 수 있게)
- `AGENT_MODEL`: 에이전트 전용 모델명 (없으면 `DEFAULT_MODEL`)
- `DEVELOPMENT_MODEL`: 모든 단계에서 쓰는 모델명 하나 (예: qwen4-35b-a3b-mlx, 없으면 `AGENT_MODEL` → `DEFAULT_MODEL`). LM Studio에서 그 모델의 기본 preset이 `LLM_REQUIRED_PRESET`(기본 `Qwen4 35B A3B`)인지 쓰기 전에 확인하고, 아니면 작업을 멈추고 알린다. 서버와 OpenCode의 모든 요청 본문에 `preset`을 싣고 temperature는 보내지 않는다(LM Studio는 모델 기본 preset을 API 요청에 적용하지 않는다, 2026-12-17 실측)
- `DELIVERY_*`: PR 감시 시간·횟수 (`DELIVERY_POLL_SECONDS`=20, `DELIVERY_CI_TIMEOUT_SECONDS`=1200, `DELIVERY_CI_GRACE_SECONDS`=90, `DELIVERY_REVIEW_GRACE_SECONDS`=120, `DELIVERY_REVIEW_TIMEOUT_SECONDS`=180(리뷰는 최대 3분만 기다리고 그 안에 온 지적만 반영), `DELIVERY_MAX_FIX_ROUNDS`=3)

## 로깅

모든 API 요청은 구조화된 JSON 로그로 기록:
- 타임스탬프, 레벨, 메시지, 컨텍스트 데이터
- 에이전트 실행 결과, 오류 발생 시 스택 트레이스
- 로그 파일: `logs/backend.log` (`scripts/start-servers.sh`로 띄운 경우)

## 개발 가이드

1. **로컬 실행**:
   ```bash
   cd agent-server
   source venv/bin/activate
   uvicorn main:app --reload   # 운영은 scripts/start-servers.sh
   ```

2. **API 문서 확인**:
   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`

3. **테스트 실행**:
   ```bash
   venv/bin/python -m pytest tests/
   ```

4. **헬스 체크**:
   ```bash
   curl http://localhost:8000/health
   ```

---

## 추가된 엔드포인트와 메시지 (2026-12-13)

모든 `/api/*`는 `X-API-Key` 인증이 필요하다(Caddy가 주입).

### 이슈 목록 (`GET /api/issues`) 응답 변경
각 이슈에 `priority`(중요도: 높음/보통/낮음)와 `body`(상세 내용)가 포함된다. PR은 제외한다.

### 이슈 등록 (`POST /api/issues`)
본문 `{repo, title, description, priority?}`. `priority`는 `높음|보통|낮음`(기본 `보통`)이며 `priority/<값>` 라벨로 저장된다. 그 외 값은 400.

처음 보는 저장소면 첫 이슈를 바로 개발하지 않고, `project`(선택) 양식으로 AGENTS.md를 만든 뒤 프로젝트 문서 작성을 시작한다(응답은 이슈 생성 직후 바로 돌아오고 준비는 뒤에서 진행). 문서 작성이 끝나면 이 이슈의 개발이 자동으로 시작된다.
```json
{"repo": "owner/new", "title": "프로젝트 시작", "description": "", "priority": "보통",
 "project": {"overview": "영화 OTT", "stack": ["React", "TypeScript", "Vitest"], "package_manager": "pnpm",
             "features": "작품 탐색\n검색", "design_refs": "https://example.com",
             "apis": "TMDB https://developer.themoviedb.org"}}
```
`package_manager`는 `npm|pnpm|yarn`(그 밖이면 `npm`), `features`·`design_refs`·`apis`는 여러 줄 글이나 목록, 값은 길이·개수를 제한해 한 줄로 정리한다. `apis`에서 키처럼 보이는 값은 `[키 삭제됨]`으로 바뀌고, 계획 이슈 본문에는 이렇게 정리한 양식만 저장한다(모르는 키는 버림).

### 새 프로젝트 (`POST /api/projects`)
저장소를 새로 만들고 끝까지 자동으로 진행한다. 본문 `{name, private?, description?, project?}`.
- `name`: 영문·숫자·`.-_` 100자 이하(그 밖이면 400, 저장소를 만들지 않음). `private` 기본 `false`(공개)
- `project`: `POST /api/issues`의 프로젝트 설정 양식과 같다. 이 값으로 `templates/AGENTS.md`를 채운다
- 응답 `{status, repo: "owner/name", issue}`. `issue`는 진행을 맡는 "[프로젝트 설정] 준비와 계획" 이슈이며, 서버가 설정 → 개발 뼈대 → AGENTS.md → 프로젝트 문서(ROADMAP·기본 문서) → ROADMAP 작업 이슈 순으로 진행한다([WORKFLOW.md](WORKFLOW.md) 참고)

### 저장소 목록 (`GET /api/repos`)
`{repos: [{name, full_name, private, known}]}`. `known`은 대시보드가 이미 아는 저장소(`.env`의 `GITHUB_REPOS` 또는 `known_repos.json`)인지 나타내며, `false`면 등록 창의 이슈 탭이 프로젝트 설정 양식을 보여 준다.

### 단계 변경 (`POST /api/update-stage`)
본문 `{issue_id, stage, repo?}`. `repo`가 없으면 기본 저장소. `development`(개발)는 개발 에이전트가 실행되고, `deploy`(배포)는 열린 에이전트 PR의 감시를 시작하며(PR이 없으면 개발부터), `qa`는 대표에게 화면 확인 요청이 만들어진다. `pending`(대기)으로 옮기면 보류하고, `closed`(종료)는 이슈를 닫는다. `qa`가 아닌 곳으로 옮기면 대기 중이던 QA 요청은 취소된다. 이슈 등록(`POST /api/issues`) 직후에는 개발이 자동으로 시작된다. 옛 `planning` 단계는 없다(v2.0.0).

### 중요도 변경 (`POST /api/update-priority`)
본문 `{issue_id, repo, priority}`(`repo` 필수). `priority/*` 라벨을 교체하고 `priority_updated`를 방송한다.

### QA 확인 응답 (종료·대기)
배포가 끝나 `qa` 단계가 되면 대표에게 화면 확인 요청이 만들어집니다. **종료**하면 `closed`로 이동하고 GitHub 이슈를 닫으며, **대기**로 돌리면 `pending`으로 되돌리고 개발을 다시 시작합니다(재작업). 자세한 흐름은 [WORKFLOW.md](WORKFLOW.md).
- `GET /api/approvals`: QA 대기 목록(`issue_number`, `stage`=`qa`, `requested_at`, `repo`)
- `GET /api/approval/{issue}`: 해당 이슈의 QA 요청 상태 (없으면 404)
- `POST /api/approval/{issue}/approve`: **종료**. 본문 `{"comment"?, "repo"?}`
- `POST /api/approval/{issue}/reject`: **대기로 돌림**. `comment`가 사유로 이슈 코멘트에 남음
- 대기 중인 요청이 없으면 두 API 모두 409를 돌려주고 단계를 옮기지 않습니다
- `GET /api/approval/history/{issue}`: 응답 이력
- `POST /api/approval/request`: QA 요청을 직접 만듭니다(인증 필요, 기본 단계 `qa`)

### 비서용 현황 (`GET /api/status`, 2026-12-14)
대시보드 좌측 하단 비서(30초마다)와 현황판 아래 "지금 하는 일"(10초마다)이 실시간 알림 때도 읽는다.
```json
{"llm": "healthy", "current": {"repo": "owner/repo", "issue": 1, "stage": "development", "started_at": 1797203558.0, "step": null}, "queued": ["owner/repo#1"], "deliveries": ["owner/repo#3"], "fixing": ["owner/repo#3"]}
```
`current.step`은 v2.0.0부터 항상 `null`이다(옛 기획·디자인 단계의 문서 구분), `fixing`은 모델이 PR을 고치는 중인 이슈, `verifying`은 병합 뒤 자동 QA(기본 브랜치 CI 확인) 중인 이슈다.
- `llm`: LM Studio 상태(`healthy`가 아니면 비서가 이상으로 알림)
- `current`: 지금 실행 중인 작업(없으면 `null`), `started_at`은 유닉스 초
- `queued`: 줄 서 있는 이슈, `deliveries`: PR 감시(CI·리뷰 반영·병합) 중인 이슈. 둘 다 `owner/repo#번호`
- `delivery_since`: PR 감시 시작 시각(`owner/repo#번호` → 유닉스 초), `github_remaining`: 직전 응답 기준 남은 GitHub 요청 수(모르면 `null`)

### 이슈 진행 기록 (`GET /api/issue-activity?repo=owner/repo&number=N`, 2026-12-14)
상세 창용. `{comments: [{user, body, created_at, url}], pulls: [{number, url, state: open|closed|merged}]}`. 코멘트는 최근 5개(본문 전체, `url`은 GitHub 코멘트 주소. 화면은 첫 줄과 링크만 보임), PR은 브랜치가 `agent/issue-<번호>-`인 최근 PR.

### 저장소 점검 (`GET /api/repo-health[?refresh=true]`, 2026-12-15)
점검 탭·비서용. 계정 소유 저장소(프로필 저장소와 `INSPECTION_EXCLUDE` 제외)마다 GitHub에서 읽어 판정한다. 결과는 `REPO_HEALTH_CACHE_SECONDS`(기본 300초) 동안 함께 쓰고 `refresh=true`면 새로 점검한다.
```json
{"checked_at": "2026-12-15T01:46:29+00:00",
 "repos": [{"repo": "owner/r", "url": "...", "version": "0.1.0", "release": "v0.1.0", "open_pull_count": 0,
            "latest_pull": {"number": 9, "title": "...", "url": "...", "state": "merged", "created_at": "..."},
            "ci": "success", "level": "주의", "findings": [{"level": "주의", "text": "..."}]}]}
```
- `level`: 심각·경고·주의·정상(항목 중 가장 무거운 것), 저장소는 무거운 등급 순
- `version`: CHANGELOG 맨 위 버전(없으면 최신 릴리스 태그), `ci`: 기본 브랜치 최신 커밋의 검사 상태(success·failure·pending·none)
- 한 저장소를 점검하지 못하면 그 저장소만 `경고`와 사유로 표시한다

### 캐시
`GET /api/issues`는 `ISSUES_CACHE_SECONDS`(기본 5초) 동안 같은 결과를 쓰고, 목록이 바뀌는 알림(`issue_created`, `issue_updated`, `stage_changed`, `priority_updated`, `agent_finished`, `approval_updated`)이 나가면 바로 비운다.

### WebSocket 메시지 (`/ws`)
클라이언트: `{"type":"ping"}` → 서버 `{"type":"pong"}`.
서버 방송: `issue_created`, `issue_updated`(`issue_id`,`repo`,`new_stage`), `priority_updated`(`issue_id`,`repo`,`priority`), `stage_changed`, `approval_updated`, `agent_started`·`agent_finished`·`agent_failed`(`stage`,`issue`,`repo`), `delivery_update`(PR 감시 진행 메시지, `message`).

### 웹훅 (`POST /webhook/github`)
`GITHUB_WEBHOOK_SECRET`이 없으면 503으로 거부하고, 서명이 틀리면 401.
