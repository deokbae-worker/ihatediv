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
  "label": {"name": "stage/planning"},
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
`GITHUB_REPOS`(쉼표 구분, 없으면 `GITHUB_REPO`)에 등록된 모든 저장소의 **열린 이슈**를 모아 돌려줍니다(PR은 제외). 쿼리 파라미터는 없습니다.

**Response**
```json
{
  "issues": [
    {
      "id": 1,
      "title": "US-3: 기기 설치 페이지",
      "stage": "planning",
      "repo": "deokbae-worker/ihatediv",
      "priority": "보통",
      "body": "이슈 본문",
      "labels": ["priority/보통", "stage/planning"]
    }
  ],
  "repos": ["deokbae-worker/ihatediv"]
}
```
`stage`는 `stage/*` 라벨(없으면 `pending`), `priority`(화면 표기는 "긴급도")는 `priority/*` 라벨(없으면 `보통`)에서 읽습니다.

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
`stage`는 `pending, kickoff, planning, design, development, qa, deploy, confirm, review, closed` 중 하나이고, `repo`를 생략하면 기본 저장소를 씁니다.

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

### 알림 시스템 헬스 체크
```
GET /health/notifications
```
알림 제공자(Slack, 웹훅) 상태 확인

**Response**
```json
{
  "status": "active",
  "providers": {
    "slack": {
      "status": "connected",
      "enabled": true
    },
    "webhook": {
      "status": "connected",
      "enabled": true
    }
  },
  "config_file": ".env (SLACK_WEBHOOK_URL, WEBHOOK_URL)"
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
- `AGENT_MODEL`: 에이전트 전용 모델명 (없으면 `DEFAULT_MODEL`)
- `SLACK_WEBHOOK_URL`: Slack 알림 웹훅 URL (선택)
- `WEBHOOK_URL`: 일반 웹훅 URL (선택)
- `EMAIL_SMTP_SERVER`, `EMAIL_SMTP_PORT`, `EMAIL_USERNAME`, `EMAIL_PASSWORD`, `EMAIL_FROM`, `EMAIL_RECIPIENTS`: 이메일 알림 (선택)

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
각 이슈에 `priority`(긴급도: 높음/보통/낮음)와 `body`(상세 내용)가 포함된다. PR은 제외한다.

### 이슈 등록 (`POST /api/issues`)
본문 `{repo, title, description, priority?}`. `priority`는 `높음|보통|낮음`(기본 `보통`)이며 `priority/<값>` 라벨로 저장된다. 그 외 값은 400.

### 단계 변경 (`POST /api/update-stage`)
본문 `{issue_id, stage, repo?}`. `repo`가 없으면 기본 저장소. 에이전트가 있는 단계(planning·design·development·qa·deploy)는 에이전트가 실행되고, `confirm`은 확인 요청이 만들어진다. 그 밖의 단계(pending·kickoff·review·closed)는 라벨만 바뀐다. `confirm`이 아닌 곳으로 옮기면 대기 중이던 확인 요청은 취소된다.

### 긴급도 변경 (`POST /api/update-priority`)
본문 `{issue_id, repo, priority}`(`repo` 필수). `priority/*` 라벨을 교체하고 `priority_updated`를 방송한다.

### 확인 단계 승인·반려
배포가 끝나면 이슈가 `confirm`(확인) 단계로 이동하고 확인 요청이 만들어집니다. 대표가 승인하면 `closed`(종료), 반려하면 `review`(재고)로 이동합니다. 자세한 흐름은 [WORKFLOW.md](WORKFLOW.md).
- `GET /api/approvals`: 확인 대기 목록(`issue_number`, `stage`=`confirm`, `requested_at`, `repo`)
- `GET /api/approval/{issue}`: 해당 이슈의 확인 요청 상태 (없으면 404)
- `POST /api/approval/{issue}/approve`: 승인 → 종료. 본문 `{"comment"?, "repo"?}`
- `POST /api/approval/{issue}/reject`: 반려 → 재고. 반려 사유(`comment`)를 이슈 코멘트로 남깁니다
- 대기 중인 요청이 없으면 두 API 모두 409를 돌려주고 단계를 옮기지 않습니다
- `GET /api/approval/history/{issue}`: 승인·반려 이력
- `POST /api/approval/request`: 확인 요청을 직접 만듭니다(인증 필요, 기본 단계 `confirm`)

### WebSocket 메시지 (`/ws`)
클라이언트: `{"type":"ping"}` → 서버 `{"type":"pong"}`.
서버 방송: `issue_created`, `issue_updated`(`issue_id`,`repo`,`new_stage`), `priority_updated`(`issue_id`,`repo`,`priority`), `stage_changed`, `approval_updated`, `agent_started`·`agent_finished`·`agent_failed`(`stage`,`issue`,`repo`).

### 웹훅 (`POST /webhook/github`)
`GITHUB_WEBHOOK_SECRET`이 없으면 503으로 거부하고, 서명이 틀리면 401.
