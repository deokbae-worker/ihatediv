# ihatediv 아키텍처

## 시스템 개요

ihatediv는 이슈 등록부터 배포까지를 단계별 에이전트로 자동화하는 시스템입니다. 이슈는 GitHub Issues에 저장되고, 단계는 `stage/*` 라벨, 긴급도는 `priority/*` 라벨로 표현합니다. 단계별 정의와 구현 현황은 [WORKFLOW.md](WORKFLOW.md)를 보세요.

## 전체 구조

```
  브라우저 (PC·폰, Tailscale에 로그인한 기기)
        │  https (tailnet 전용, Tailscale Serve)
  ┌─────▼─────┐
  │  Caddy    │  :8080  /api/* → 백엔드 (X-API-Key 주입)
  │           │         /ws    → 백엔드 (WebSocket)
  │           │         그 외  → frontend/dist (정적 파일)
  └─────┬─────┘
        │
  ┌─────▼──────────┐        ┌──────────────┐
  │ FastAPI :8000  │◀──────▶│ GitHub API   │ 이슈·라벨·코멘트·PR (PyGithub)
  │ 오케스트레이터 │        └──────────────┘
  │ + WebSocket    │        ┌──────────────┐
  │                │◀──────▶│ LLM 서버     │ OpenAI 호환 (LM Studio / Ollama)
  └────────────────┘        └──────────────┘
```

- 운영 기기는 현재 개발자의 MacBook Pro(`ryushin0-macbookpro`)입니다. `scripts/start-servers.sh`가 백엔드, 프론트엔드 빌드, Caddy, Tailscale Serve를 띄웁니다.
- GitHub 웹훅(`POST /webhook/github`)도 구현돼 있지만, Funnel(인터넷 공개)을 끈 상태라 GitHub이 서버에 닿지 못합니다. 에이전트는 **대시보드에서 카드를 옮길 때** 실행되고, 이후 단계는 오케스트레이터가 이어서 실행합니다.

## 컴포넌트 구조

### 1. Agent Server (FastAPI)
```
agent-server/
├── main.py              # FastAPI 앱: API, WebSocket, 웹훅, 확인 단계 승인·반려
├── orchestrator.py      # 작업 큐, 단계→에이전트 매핑, 연쇄 실행, 확인 단계 요청
├── approval.py          # 확인 단계 승인 요청 저장소 (SQLite)
├── websocket.py         # WebSocket 연결 관리·방송
├── auth.py              # X-API-Key 인증
├── webhook.py           # GitHub 웹훅 서명 검증
├── notification.py      # 외부 알림 (이메일, Slack, 웹훅)
├── health.py, logger.py, metrics.py, policy.py, workspace.py
│
├── agents/              # 단계별 에이전트 (BaseAgent 상속, async execute)
│   ├── planning.py, design.py, development.py, qa.py, deploy.py
│
├── llm/client.py        # AsyncOpenAI 기반 클라이언트 (재시도 포함)
├── git_client/client.py # GitHub 클라이언트 (동기 PyGithub, 에이전트·API에서는 스레드로 호출)
├── cache/               # 에이전트 결과 SQLite 캐시
└── tests/               # pytest
```

### 2. Frontend (React 19 + Vite + TypeScript, Tailwind)
```
frontend/src/
├── App.tsx                  # WebSocket 연결(탭당 1개), 이슈 상태, 맨 위로 버튼
├── components/
│   ├── StageBoard.tsx       # 10단계 칸반 보드, 드래그 앤 드롭(@dnd-kit/react)
│   ├── IssueDetailModal.tsx # 이슈 상세 창 (상세 내용, 긴급도 변경)
│   ├── IssueModal.tsx       # 이슈 등록 창
│   ├── ApprovalPanel.tsx    # 확인 대기 패널 (승인·반려)
│   ├── AgentSummary.tsx     # 현황판
│   ├── ConnectionStatus.tsx # 실시간 연결 상태 표시
│   └── error/               # ErrorBoundary
├── hooks/
│   ├── useWebSocket.ts      # 연결, 하트비트, 재연결
│   └── useModalFocus.ts     # 모달 포커스 이동·가두기·Escape·복귀
├── services/
│   ├── api.ts               # API 클라이언트 (Zod로 응답 검증)
│   ├── wsMessages.ts        # WebSocket 알림을 화면 상태에 적용 (Zod 검증)
│   └── format.ts            # 저장소 표기, 이슈 이름(저장소#번호)
├── styles/global.css        # 전역 스타일 (CRT 테마)
└── __tests__/               # Vitest + Testing Library (+ axe 접근성)
frontend/e2e/                # Playwright E2E
```

## 데이터 흐름

### 1. 카드를 옮겨 에이전트 실행
```
대시보드: 카드를 "기획" 칸으로 끌어 놓음
   │  POST /api/update-stage {repo, issue_id, stage}
   ▼
FastAPI: stage/* 라벨 교체(GitHub) → WebSocket으로 issue_updated 방송
   │  에이전트가 있는 단계면 오케스트레이터 큐에 등록
   ▼
오케스트레이터: 기획 에이전트 실행 (agent_started 방송)
   │  LLM 호출 → 이슈 코멘트 → 라벨을 stage/design으로 교체
   ▼
오케스트레이터: 바뀐 라벨을 읽어 디자인 에이전트를 이어서 실행 (연쇄, 같은 단계 최대 3회)
   ▼ ... 개발 → QA(FAIL이면 개발로) → 배포
배포 성공: stage/confirm으로 이동, 확인 요청(이슈 코멘트·알림·대시보드 패널)
   ▼
대표: 승인 → 종료 / 반려 → 재고(사유를 이슈 코멘트로 기록)
```

### 2. 실시간 갱신
- 서버가 `issue_created`, `issue_updated`, `priority_updated`, `approval_updated`, `agent_started`·`agent_finished`·`agent_failed` 등을 방송합니다([API.md](API.md) 참고).
- 클라이언트는 알림에 담긴 변경(단계·긴급도)을 먼저 화면에 적용하고, 300ms 뒤 전체 목록을 다시 읽어 맞춥니다.
- 연결이 끊기면 지수 백오프로 재연결하고, 25초마다 ping을 보내 죽은 연결을 감지합니다.

### 3. 에이전트 간 데이터 흐름
오케스트레이터가 이슈별 이전 단계 결과(`issue_results`)를 메모리와 SQLite 캐시에 보관하고, 다음 에이전트의 `previous_results`로 넘깁니다. 에이전트는 `BaseAgent._build_prompt()`로 이를 프롬프트에 포함합니다.

## 에이전트 구조

```python
class PlanningAgent(BaseAgent):
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        issue = await self.gh("get_issue", repo, issue_number)       # 동기 GitHub 호출은 스레드로
        prompt = self._build_prompt(system=..., user=..., previous_results=task.get("previous_results"))
        response = await self.llm.chat(prompt, model=self.model)      # AsyncOpenAI
        await self.gh("add_comment", repo, issue_number, response)    # 결과를 이슈 코멘트로
        await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/design")
        return {"status": "success", "message": response, "data": {...}}
```

- 모델은 `AGENT_MODEL`, 없으면 `DEFAULT_MODEL`, 없으면 코드 기본값을 씁니다.
- QA는 `PASS`면 배포로, `FAIL`이면 개발로 라벨을 바꿉니다. 배포 에이전트는 라벨을 바꾸지 않고, 오케스트레이터가 성공 시 확인 단계로 옮깁니다.

## 기술 스택

### Backend
- FastAPI (Python 3.11+, CI는 3.11), PyGithub, OpenAI SDK(AsyncOpenAI), SQLite, pytest

### Frontend
- React 19, TypeScript, Vite, Tailwind CSS, `@dnd-kit/react`(드래그), Zod(응답 검증)
- 테스트: Vitest + Testing Library + axe, Playwright(E2E), 린트: oxlint

### 운영
- Caddy(리버스 프록시·정적 서빙), Tailscale Serve(tailnet 전용), `scripts/start-servers.sh`

## 보안 고려사항

1. **API 인증**: 모든 `/api/*`는 `X-API-Key`가 필요합니다. Caddy가 서버 쪽에서 키를 붙이므로 브라우저에는 키가 없고, 접근 제어는 **tailnet(Tailscale 로그인한 기기만)**이 맡습니다. `IHATEDIV_API_KEY`가 서버에 없으면 모든 API가 503입니다.
2. **웹훅**: `GITHUB_WEBHOOK_SECRET`이 없으면 503으로 거부하고, 서명(`X-Hub-Signature-256`, HMAC-SHA256)이 틀리면 401입니다.
3. **`/ws`**: 별도 인증이 없습니다(tailnet 전용이라 미적용).
4. **토큰·비밀값**은 `agent-server/.env`에만 두고 git에서 제외합니다.
5. **GitHub 속도 제한**: 대기 중 `sleep`하지 않고 즉시 오류로 돌려줍니다(서버가 멈추지 않도록).

## 모니터링

- 로그: `logs/backend.log`(백엔드), `logs/caddy.log`, `logs/build.log`
- 헬스 체크: `GET /health`, `/health/llm`, `/health/github`, `/health/notifications`
- 알림(선택): 이메일(SMTP), Slack, 일반 웹훅. 확인 단계 요청 때 대표에게 보냅니다.
