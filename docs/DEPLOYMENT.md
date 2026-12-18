# DEPLOYMENT.md

> 배포 구성, 실행 스크립트, 환경 변수 관리 및 롤백 절차입니다.

## 1. 배포 환경 구성

| 환경 | 실행 위치 | 용도 | 비고 |
| :--- | :--- | :--- | :--- |
| **Local** | 개발 머신 | 기능 개발 및 검증 | `npm run dev`, `uvicorn main:app --reload` |
| **Production** | 개발자 MacBook Pro | 실제 운영 | `scripts/start-servers.sh` (아래 7절) |

> Mac Mini용 `deploy.sh`, 옛 실행 스크립트 `start_agent_server.sh`, `agent-server/install.sh`, launchd 자동 시작은 쓰지 않아 v0.25.1에서 지웠습니다. 부팅 뒤에는 `./scripts/start-servers.sh start`를 직접 실행합니다.

## 2. 처음 설정 (`scripts/setup.sh`)

도구 확인 → 파이썬·프런트엔드 패키지 설치 → `.env` 점검 → LM Studio 서버 확인 → 서버 시작 → 상태 확인을 한 번에 합니다. 여러 번 실행해도 안전하지만 서버를 껐다 켜므로 에이전트가 작업 중일 때는 실행하지 않습니다.

```bash
./scripts/setup.sh
```

## 3. 서버 실행 및 관리

```bash
./scripts/start-servers.sh start    # 백엔드 + 프런트엔드 빌드 + Caddy + Tailscale Serve
./scripts/start-servers.sh status   # 상태 확인 (Funnel이 켜져 있으면 경고)
./scripts/start-servers.sh stop
```

### 로그 (`logs/`)
| 파일 | 내용 |
| :--- | :--- |
| `backend.log` | 백엔드(uvicorn)와 에이전트 로그 |
| `build.log` | 프런트엔드 빌드 |
| `caddy.log` | Caddy |
| `tailscale.log` | Tailscale Serve 설정 |
| `agent-server/logs/agent_server.log` | 같은 백엔드 로그의 구조화(JSON 줄) 사본. 검색·집계용 (`LOG_FILE`) |

```bash
tail -f logs/backend.log
```

## 4. 환경 변수 관리 기준

### 서버 전용 변수 (절대 노출 금지)
- `GITHUB_TOKEN`: GitHub API 접근 토큰
- `PLANNER_MODEL`: 기획자 모델 (선택, 없으면 개발자와 같은 모델). `GITHUB_WEBHOOK_SECRET`은 v3.0.0에서 웹훅과 함께 없앴다(남아 있어도 무시됨)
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
3. **서비스 재시작:** `./scripts/start-servers.sh restart`로 재기동합니다(프론트엔드도 다시 빌드됨). 에이전트가 실행 중이거나 대기열에 작업이 있으면 멈추지 않고 그 작업을 알려 줍니다(`setup.sh`도 같음). 그래도 멈추려면 `--force`를 붙입니다. 끊긴 작업과 PR 감시는 다시 켠 뒤 복구 순찰이 이어 갑니다.
4. 롤백 완료 후 장애 원인을 기록합니다.

---

## 7. 노출 방식과 서버 관리 (2026-12-13)
- **Tailscale Serve(tailnet 전용)**를 쓴다. Funnel(인터넷 공개)은 끈다. `./scripts/start-servers.sh start`가 `tailscale funnel reset` 후 `tailscale serve --bg 8080`을 실행한다.
- 따라서 GitHub 웹훅은 쓰지 않는다(v3.0.0에서 코드도 없앰). 에이전트는 이슈를 등록하거나 대시보드에서 단계를 옮길 때 실행되고, 이후 단계는 서버가 이어서 실행한다.
- 백엔드는 `uvicorn main:app`으로 뜨고 로그는 `logs/backend.log`에 쌓인다.
- 코드를 바꾼 뒤에는 `stop` → `start`로 재기동해야 새 프런트엔드 빌드와 백엔드가 적용된다.
