# DEVELOPMENT.md

> 로컬 개발 환경 세팅, 협업 규칙 및 테스트 실행 정책입니다.

## 1. 로컬 개발 환경 세팅

### 사전 요구사항
- Node.js 20.x 이상 (LTS 권장)
- Python 3.11 이상
- LM Studio 또는 Ollama (LLM 서버)

### 프론트엔드 (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

### 에이전트 서버 (FastAPI)
```bash
cd agent-server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 환경 변수 설정
cp .env.example .env
# .env 파일 수정: GITHUB_TOKEN, LLM_BASE_URL 등

# 서버 실행
uvicorn main:app --reload
```

## 2. Git 브랜치 및 커밋 컨벤션

### 브랜치 전략
- `main`: 프로덕션 배포 브랜치 (직접 Push 금지)
- `feat/<이슈번호>-<기능명>`: 신규 기능 개발
- `fix/<이슈번호>-<버그명>`: 버그 수정
- `chore/<작업명>`: 설정, 빌드, 문서 수정

### 커밋 메시지 (Conventional Commits)
- `feat:` 새로운 기능 추가
- `fix:` 버그 수정
- `refactor:` 기능 변경 없는 코드 구조 개선
- `test:` 테스트 코드 추가 및 수정
- `docs:` 문서 수정
- `chore:` 패키지 매니저, CI/CD, 기타 설정 변경

## 3. 테스트 환경 및 실행 정책

### 프론트엔드
- **린트**: `npm run lint` (oxlint)
- **빌드 검증**: `npm run build`

### 에이전트 서버
- 일반 테스트는 보류 (나중에 추가 예정)

## 4. PR(Pull Request) 체크리스트
- [ ] `npm run lint` 통과 확인
- [ ] `npm run build` 통과 확인
- [ ] UI 변경 시 전/후 스크린샷 첨부

## 5. 자주 겪는 트러블슈팅

### LLM 연결 오류
- **원인:** LM Studio 또는 Ollama 서버가 실행되지 않은 경우
- **해결:** `LLM_BASE_URL` 환경 변수 확인 및 LLM 서버 실행 상태 점검

### GitHub API 인증 실패
- **원인:** `GITHUB_TOKEN`이 만료되었거나 권한이 없는 경우
- **해결:** GitHub Personal Access Token 재발급 후 `.env` 파일 업데이트

## 7. 서버 자동 시작 및 외부 접근 (2026-12-12 추가)

### launchd 서비스 등록
서버를 자동으로 시작하려면 launchd 설정을 사용합니다:

```bash
# launchd 에이전트 등록
launchctl load ~/Library/LaunchAgents/com.ihatediv.servers.plist

# 상태 확인
./scripts/start-servers.sh status

# 서버 시작/중지
./scripts/start-servers.sh start
./scripts/start-servers.sh stop
```

### Tailscale Funnel을 통한 외부 접근
로컬 머신에서 실행 중인 서버를 외부에서 접근할 수 있도록 Tailscale Funnel을 사용합니다:

```bash
# Caddy 리버스 프록시 설정
caddy start --config scripts/Caddyfile

# Tailscale Funnel 활성화
tailscale funnel --bg 8080
```

**외부 접근 URL**:
```
https://ryushin0-macbookpro.tail82a564.ts.net/
```

**라우팅 구조**:
- `/api/*` → Caddy (8080) → localhost:8000 (백엔드)
- `/ws/*` → Caddy (8080) → localhost:8000 (WebSocket)
- `/*` → Caddy (8080) → frontend/dist (프론트엔드)

### API 인증
모든 API 엔드포인트는 X-API-Key 헤더를 요구합니다:

```bash
# 환경 변수 설정 (.env)
IHATEDIV_API_KEY=your-secret-key-here

# API 요청 예시
curl -H "X-API-Key: your-secret-key" http://localhost:8000/api/issues
```

**인증이 필요한 엔드포인트**:
- `/api/issues` — 이슈 목록 조회
- `/api/update-stage` — 단계 변경
- `/api/approvals/*` — 승인 관련

**인증이 불필요한 엔드포인트**:
- `/health` — 헬스 체크
- `/` — 루트 경로

