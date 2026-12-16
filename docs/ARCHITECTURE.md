# ihatediv 아키텍처

## 시스템 개요

ihatediv는 이슈 등록부터 배포까지를 단계별 에이전트로 자동화하는 시스템입니다. 이슈는 GitHub Issues에 저장되고, 단계는 `stage/*` 라벨(5단계: 대기 → 기획 및 디자인 → 개발 및 배포 → QA → 종료), 중요도는 `priority/*` 라벨로 표현합니다. 단계별 정의와 구현 현황은 [WORKFLOW.md](WORKFLOW.md)를 보세요.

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
├── main.py              # FastAPI 앱 생성, 시작·종료(오케스트레이터), 라우터 연결
├── common.py            # 공용 설정: 저장소 목록, 에이전트 시작, 단계·중요도 상수 (라우터는 common.이름으로 씀)
├── routers/             # issues(이슈·목록 캐시·진행 기록·새 프로젝트(POST /api/projects)·프로젝트 문서 작성), approvals(QA 대기·응답), inspection(저장소 점검), system(헬스·/api/status·/ws), github_webhook
├── repo_health.py       # 저장소 점검 판정 (원자료는 git_client.repo_snapshot)
├── orchestrator.py      # 작업 큐, 단계→에이전트 매핑, 연쇄 실행, PR 감시 시작, QA 요청, 프로젝트 문서 작성 진행, 비서용 현황
├── recovery.py          # 복구 순찰 (Orchestrator가 물려받음)
├── after_merge.py       # 병합 뒤 처리: 자동 종료·자동 QA, 점검 이슈 사전 처리, 봇 PR 수정 (Orchestrator가 물려받음)
├── task_types.py        # Stage·Task와 코멘트 머리말 상수
├── project_flow.py      # 새 프로젝트 자동 진행 (Orchestrator가 물려받음)
├── scaffold.py          # 개발 뼈대: 공식 생성 도구 + 잠금 파일 + CI + dependabot.yml + .coderabbit.yaml
├── project_docs.py      # 새 프로젝트 기본 문서 5종 (양식·package.json으로, 모델 없음)
├── delivery.py          # 개발 및 배포: PR의 CI·CodeRabbit 감시, 수정 요청, 병합 (CI가 없으면 병합 대신 CI 추가 요청)
├── auto_qa.py           # 자동 QA: 중요도 높음 이슈 병합 뒤 기본 브랜치 CI 확인
├── inspection_fix.py    # 점검 이슈 자동 처리: 재점검, 설정 API 조치, Dependabot 보안 업데이트, 봇 PR 정리
├── repos.py             # 처음 이슈를 등록한 저장소 기억 (known_repos.json)
├── onboarding.py        # 프로젝트 문서 작성 이슈 3단계([프로젝트 설정], 표식에 기다리는 이슈 번호 포함)
├── project_setup.py     # 새 프로젝트 양식 → AGENTS.md (templates/AGENTS.md를 채움)
├── approval.py          # QA 확인 요청 저장소 (SQLite)
├── websocket.py         # WebSocket 연결 관리·방송
├── auth.py              # X-API-Key 인증
├── webhook.py           # GitHub 웹훅 서명 검증
├── health.py, logger.py, policy.py, workspace.py
├── agent_runner.py      # OpenCode 실행기: Docker 안에서 개발자·디자이너를 돌리고 바뀐 파일만 가져옴 (agent_runner/Dockerfile, designer/Dockerfile)
├── designer.py          # 디자이너(gemma + 브라우저): DESIGN.md 작성·디자인 지시·디자인 검수 (전용 클론 workspaces-designer/)
│
├── agents/              # 단계별 에이전트 (BaseAgent 상속, async execute)
│   ├── triage.py        # 대기 검토 (순차 맡기: 기획 및 디자인 → 개발자)
│   ├── plan_design.py   # 기획 및 디자인 (디자이너의 디자인 지시, 실행기를 못 쓰면 planning.py → design.py)
│   ├── planning.py, design.py, development.py
│   ├── onboarding_qna.py # 규칙 문답 (대기 단계에서 분류 대신 실행, 새 프로젝트 흐름은 건너뜀)
│
├── skills/<에이전트>/SKILL.md # 에이전트별 역할 지침 (`## 지침` 절이 system 프롬프트, load_skill로 읽음)
├── llm/client.py        # AsyncOpenAI 기반 클라이언트 (재시도 포함)
├── git_client/client.py # GitHub 클라이언트 (동기 PyGithub, 에이전트·API에서는 스레드로 호출)
├── cache/               # 에이전트 결과 SQLite 캐시 (저장소·이슈 번호·단계로 구분)
└── tests/               # pytest
```

### 2. Frontend (React 19 + Vite + TypeScript, Tailwind)
```
frontend/src/
├── App.tsx                  # 고정 헤더와 탭(현황·점검), WebSocket 연결(탭당 1개), 이슈 상태, 맨 위로 버튼
├── components/
│   ├── StageBoard.tsx       # 5단계 칸반 보드, 드래그 앤 드롭(@dnd-kit/react), 종료 칸은 저장소별 접기
│   ├── IssueDetailModal.tsx # 이슈 상세 창 (상세 내용, 중요도 변경)
│   ├── IssueModal.tsx       # 등록 창: 이슈 / 프로젝트 탭 (이슈 탭은 처음 보는 저장소면 새 프로젝트 양식 포함)
│   ├── ProjectRegisterForm.tsx # 프로젝트 탭: 저장소 이름·공개 여부·양식 → POST /api/projects
│   ├── NewProjectFields.tsx # 새 프로젝트 양식 (기술 스택·백엔드·디자인 레퍼런스·외부 API 등)
│   ├── Secretary.tsx        # 좌측 하단 비서 (이상·긴급·병목 알림)
│   ├── RepoHealthPanel.tsx  # 점검 탭: 저장소별 버전·PR·이상 등급 (처음 열 때 불러옴, React.lazy)
│   ├── ApprovalPanel.tsx    # QA 대기 패널 (종료·대기)
│   ├── AgentSummary.tsx     # 현황판 (대기 / 작업 / 종료)
│   ├── ConnectionStatus.tsx # 실시간 연결 상태 표시
│   └── error/               # ErrorBoundary
├── hooks/
│   ├── useWebSocket.ts      # 연결, 하트비트, 재연결
│   └── useModalFocus.ts     # 모달 포커스 이동·가두기·Escape·복귀
├── services/
│   ├── api.ts               # API 클라이언트 (Zod로 응답 검증), 이슈 목록 보관(localStorage)
│   ├── secretary.ts         # 비서 알림 규칙 (순수 함수)
│   ├── stages.ts            # 단계 이름·에이전트 단계 (보드·비서 공용)
│   ├── projectForm.ts       # 새 프로젝트 양식의 스택 목록·기본값
│   ├── wsMessages.ts        # WebSocket 알림을 화면 상태에 적용 (Zod 검증)
│   └── format.ts            # 저장소 표기, 이슈 이름(저장소#번호)
├── styles/global.css        # 전역 스타일 (CRT 테마)
└── __tests__/               # Vitest + Testing Library (+ axe 접근성)
frontend/e2e/                # Playwright E2E
```

## 데이터 흐름

### 1. 이슈 등록부터 종료까지
```
대표: 이슈 등록 (POST /api/issues, 중요도 라벨 포함)
   ▼
대기: 순차 맡기 — gemma(기획 및 디자인)가 먼저 보고, 안 맡으면 qwen(개발)이 보고, 둘 다 안 맡으면 기획부터 (두 판단의 사유를 이슈 코멘트로)
   ▼
기획 및 디자인: 디자이너(gemma)가 DESIGN.md를 보고 디자인 지시 (이슈 코멘트), 끝나면 개발 및 배포로
   ▼
개발 및 배포: OpenCode(qwen)로 구현·검사 → 푸시 전 검사 → (화면) 디자인 검수·한 번 수정 → 브랜치·PR → 서버가 PR 감시(delivery.py): CI·CodeRabbit 반영(최대 3회) → CI 통과 시 squash 병합
   ▼ 서버가 바뀐 단계 라벨을 읽어 이어서 실행 (같은 단계 연쇄 최대 3회)
병합 뒤: 보통·낮음은 바로 종료, 높음은 자동 QA(기본 브랜치 CI) 통과 시 종료·실패 시 사유를 남겨 대기로(재작업, 2번까지)
   ▼ 자동으로 판단할 수 없을 때만
QA: 대표에게 이슈 코멘트·알림, 대시보드 "QA 대기" 패널
   ├─ 종료 → stage/closed, GitHub 이슈 닫힘
   └─ 대기 → stage/pending, 사유 코멘트, 대기 검토 재시작 (재작업)
```
카드를 직접 끌어 옮기면(`POST /api/update-stage`) 해당 단계의 에이전트가 실행됩니다(대기로 옮기면 대기 검토가 다시 돕니다). 끊긴 작업은 복구 순찰이 10분마다 다시 시작합니다. 종료로 옮기면 이슈가 닫히고 다른 단계로 옮기면 다시 열립니다.

### 2. 실시간 갱신
- 서버가 `issue_created`, `issue_updated`, `priority_updated`, `approval_updated`, `agent_started`·`agent_finished`·`agent_failed` 등을 방송합니다([API.md](API.md) 참고).
- 클라이언트는 알림에 담긴 변경(단계·중요도)을 먼저 화면에 적용하고, 300ms 뒤 전체 목록을 다시 읽어 맞춥니다.
- 연결이 끊기면 지수 백오프로 재연결하고, 25초마다 ping을 보내 죽은 연결을 감지합니다.

### 3. 에이전트 간 데이터 흐름
오케스트레이터가 이슈별 이전 단계 결과(`issue_results`)를 메모리와 SQLite 캐시에 보관하고, 다음 에이전트의 `previous_results`로 넘깁니다. 다만 개발 에이전트는 이 결과 대신 **이슈 코멘트**에서 최신 디자인 지시(옛 방식이면 설계·디자인 문서) 전문과 모든 재작업 사유("↩️ 대기로 이동"의 **사유:**)를 읽습니다(결과 객체에는 "완료" 한 줄만 있고, 코멘트는 서버를 다시 켜도 남기 때문).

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

- 모델은 단계 전용(`PLANNING_MODEL`: 대기 검토·기획 및 디자인, `DEVELOPMENT_MODEL`: 개발 및 배포) → `AGENT_MODEL` → `DEFAULT_MODEL` → 코드 기본값 순으로 정합니다.
- 모든 에이전트는 실행할 때 대상 저장소의 `AGENTS.md`를 읽어 system 프롬프트에 프로젝트 규칙으로 덧붙입니다(`BaseAgent.project_rules`, `GitHubClient.get_agents_md`).
- 기획 및 디자인은 `PlanDesignAgent`가 기획과 디자인을 순서대로 실행하고 라벨을 마지막에 한 번만 개발 및 배포로 옮깁니다.
- QA 에이전트와 배포 에이전트는 없습니다. QA는 병합 뒤 서버가 자동으로 하고(`auto_qa.py`, 판단할 수 없을 때만 대표에게 요청), 배포는 개발 및 배포 단계가 맡습니다.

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
- 헬스 체크: `GET /health`, `/health/llm`, `/health/github`
- 알림: 외부 알림(메일·Slack)은 쓰지 않습니다(v0.28.1에서 제거). QA 요청은 이슈 코멘트, 대시보드 QA 대기 패널, 비서로 알립니다.
