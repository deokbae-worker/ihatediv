# ihatediv Agent Server API 문서

> FastAPI 자동 생성 Swagger/OpenAPI 문서: `http://localhost:8000/docs`

## 목차
- [인증](#인증)
- [API 엔드포인트](#api-엔드포인트)
- [WebSocket](#websocket)
- [헬스 체크](#헬스-체크)

## 인증

모든 API 요청은 GitHub 웹훅 서명 검증을 거칩니다:
- 헤더: `X-Hub-Signature-256: sha256=<signature>`
- 계산: `HMAC-SHA256(body, GITHUB_WEBHOOK_SECRET)`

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
GET /api/issues?state=open&labels=stage/planning
```
GitHub 이슈 조회 (단계별 보드용)

**Query Parameters**
- `state`: 이슈 상태 (open, closed, all)
- `labels`: 라벨 필터 (쉼표 구분)

**Response**
```json
{
  "issues": [
    {
      "id": 1,
      "title": "US-3: 기기 설치 페이지",
      "stage": "planning",
      "labels": ["story", "feat", "stage/planning"]
    }
  ]
}
```

### 단계 변경
```
POST /api/update-stage
```
이슈 라벨을 수정하여 단계 변경 (드래그 앤 드롭)

**Request**
```json
{
  "issue_id": 123,
  "new_stage": "planning"
}
```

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
// 단계 변경 요청
{
  "type": "update_stage",
  "issue_id": 123,
  "new_stage": "planning"
}
```

**SERVER → CLIENT**
```json
// 단계 변경 알림
{
  "type": "stage_changed",
  "stage": "planning",
  "issue": 123
}

// 이슈 업데이트 알림
{
  "type": "issue_updated",
  "issue_id": 123,
  "new_stage": "planning"
}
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
- `GITHUB_REPO`: 대상 저장소 (owner/repo 형식, default: deokbae-worker/ihatediv)

### 선택
- `LLM_BASE_URL`: LLM API 서버 URL (default: http://localhost:1234/v1, LM Studio)
- `LLM_API_KEY`: API 키 (로컬이므로 더미 값 가능)
- `DEFAULT_MODEL`: 기본 모델명 (default: qwen2.5-coder-32b)
- `SLACK_WEBHOOK_URL`: Slack 알림 웹훅 URL (선택)
- `WEBHOOK_URL`: 일반 웹훅 URL (선택)

## 로깅

모든 API 요청은 구조화된 JSON 로그로 기록:
- 타임스탬프, 레벨, 메시지, 컨텍스트 데이터
- 에이전트 실행 결과, 오류 발생 시 스택 트레이스
- 로그 파일: `logs/agent_server.log`

## 개발 가이드

1. **로컬 실행**:
   ```bash
   cd agent-server
   source venv/bin/activate
   uvicorn main:app --reload
   ```

2. **API 문서 확인**:
   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`

3. **테스트 실행**:
   ```bash
   pytest tests/
   ```

4. **헬스 체크**:
   ```bash
   curl http://localhost:8000/health
   ```
