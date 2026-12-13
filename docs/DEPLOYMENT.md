# DEPLOYMENT.md

> 배포 구성, 실행 스크립트, 환경 변수 관리 및 롤백 절차입니다.

## 1. 배포 환경 구성

| 환경 | 실행 위치 | 용도 | 비고 |
| :--- | :--- | :--- | :--- |
| **Local** | 개발 머신 | 기능 개발 및 QA 검증 | `npm run dev`, `uvicorn --reload` |
| **Production** | 개발자 MacBook Pro | 현재 실제 운영 | `scripts/start-servers.sh` (아래 7절). launchd 자동 시작은 권한 문제로 동작하지 않음 |
| (선택) Mac Mini | Mac Mini | `deploy.sh`로 구성하는 별도 배포 | launchd/systemd 서비스 파일 생성 |

## 2. 배포 스크립트 (`deploy.sh`)

Mac Mini에서 실행하기 위한 자동화된 배포 스크립트입니다.

### 실행 단계
1. **환경 확인:** Python3, Node.js 설치 여부 점검
2. **프론트엔드 빌드:** `npm install` → `npm run build` (dist/)
3. **의존성 설치:** `python3 -m venv venv` → `pip install -r requirements.txt`
4. **환경 변수 확인:** `.env` 파일 존재 여부 점검
5. **실행 스크립트 생성:** `start_server.sh` (uvicorn 실행)
6. **서비스 파일 생성:**
   - Linux: `ihatediv-agent.service` (systemd)
   - macOS: `com.ihatediv.agent-server.plist` (launchd)

### 실행 방법
```bash
./deploy.sh
```

## 3. 서버 실행 및 관리

### 수동 실행
```bash
./start_agent_server.sh
```

### 로그 확인
```bash
tail -f logs/backend.log          # start-servers.sh로 띄운 경우
tail -f logs/agent-server.log     # start_agent_server.sh로 띄운 경우
```

### 서버 중단
```bash
pkill -f 'uvicorn main:app'
```

### launchd 서비스 등록 (macOS, `deploy.sh`가 만드는 파일 기준)
```bash
cp com.ihatediv.agent-server.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.ihatediv.agent-server.plist
```
> 현재 MacBook에는 `com.ihatediv.servers`(start-servers.sh 실행)가 등록돼 있으나 `Operation not permitted`로 실패합니다. 원인과 해결은 [DEVELOPMENT.md](DEVELOPMENT.md) 6절을 보세요.

## 4. 환경 변수 관리 기준

### 서버 전용 변수 (절대 노출 금지)
- `GITHUB_TOKEN`: GitHub API 접근 토큰
- `GITHUB_WEBHOOK_SECRET`: 웹훅 검증 시크릿 (없으면 웹훅을 503으로 거부)
- `IHATEDIV_API_KEY`: `/api/*` 인증 키 (없으면 모든 API가 503)
- `LLM_API_KEY`: LLM 서버 API 키 (로컬이므로 더미 값 사용 가능)

### 설정 파일 위치
- `agent-server/.env`: 환경 변수 (git 추적 제외)
- `.env.example`: 템플릿 파일

## 5. 배포 전 최종 체크리스트
- [ ] 신규 추가된 환경 변수가 `.env`에 등록되었는가?
- [ ] `CHANGELOG.md`에 주요 변경 사항이 기록되었는가?

## 6. 긴급 롤백(Rollback) 절차
1. 배포 직후 치명적 오류(서버 시작 실패, 핵심 기능 불가) 감지 시 즉시 롤백을 결정합니다.
2. **Git 기반 롤백:** 문제가 된 커밋을 `git revert <commit-hash>`로 되돌린 뒤 `main`에 병합하여 재배포합니다.
3. **서비스 재시작:** `./scripts/start-servers.sh stop && ./scripts/start-servers.sh start`로 재기동합니다(프론트엔드도 다시 빌드됨).
4. 롤백 완료 후 장애 원인을 기록합니다.

---

## 7. 노출 방식과 서버 관리 (2026-12-13)
- **Tailscale Serve(tailnet 전용)**를 쓴다. Funnel(인터넷 공개)은 끈다. `./scripts/start-servers.sh start`가 `tailscale funnel reset` 후 `tailscale serve --bg 8080`을 실행한다.
- 따라서 GitHub 웹훅은 서버에 닿지 않는다(Caddy에도 `/webhook/*` 경로가 없다). 에이전트는 대시보드에서 단계를 옮길 때 실행되고, 이후 단계는 서버가 이어서 실행한다.
- `./scripts/start-servers.sh status`로 백엔드·빌드·Caddy·Funnel 상태를 확인한다(Funnel이 켜져 있으면 경고).
- 백엔드는 `uvicorn main:app`으로 뜨고 로그는 `logs/backend.log`에 쌓인다.
- 코드를 바꾼 뒤에는 `stop` → `start`로 재기동해야 새 프런트엔드 빌드와 백엔드가 적용된다.
