# ihatediv 아키텍처

## 시스템 개요

ihatediv는 이슈 등록부터 배포까지 자동화된 멀티 에이전트 시스템입니다.

## 전체 구조

```
┌─────────────────────────────────────┐
│  외부 사용자 (수정 요청 전달)        │
│  - 웹/모바일에서 접근               │
└───────────────┬───────────────────┘
                │ (수정 요청)
         ┌──────▼──────┐
         │  GitHub      │ ← 이슈/PR 생성, 라벨 변경
         │  Issues/PR   │
         └──────┬───────┘
                │ (웹훅: 라벨 변경 감지)
         ┌──────▼──────┐
         │  FastAPI     │ ← 오케스트레이터: 라벨 → 에이전트 매핑
         │  (Mac Mini)  │
         └──────┬───────┘
                │ (에이전트 트리거)
    ┌───────────┼───────────┬───────────┐
    ▼           ▼           ▼           ▼
기획/디자인   개발         QA          배포
에이전트    에이전트     에이전트    에이전트
(Qwen4)    (Qwen4)      (Qwen4)    (Qwen4)
```

## 컴포넌트 구조

### 1. Agent Server (FastAPI)
```
agent-server/
├── main.py              # FastAPI 앱, 웹훅 엔드포인트
├── orchestrator.py      # 작업 큐, 에이전트 매핑, 실행
├── websocket.py         # WebSocket 관리 (실시간 업데이트)
├── logger.py            # 구조화된 로깅 (JSON)
├── health.py            # 헬스 체크 (LLM, GitHub API)
├── notification.py      # 외부 알림 (Slack, 웹훅)
├── webhook.py           # GitHub 웹훅 서명 검증
│
├── agents/              # 각 단계별 에이전트
│   ├── planning.py      # 기획 에이전트
│   ├── design.py        # 디자인 에이전트
│   ├── development.py   # 개발 에이전트
│   ├── qa.py            # QA 에이전트
│   └── deploy.py        # 배포 에이전트
│
├── llm/                 # LLM 클라이언트
│   └── client.py        # OpenAI 호환 API (LM Studio, Ollama)
│
└── git_client/          # GitHub API 클라이언트
    └── client.py        # 이슈, 라벨, PR 관리
```

### 2. Frontend (React + Vite)
```
frontend/
├── src/
│   ├── App.tsx          # 메인 앱 (대시보드 단일 페이지)
│   │
│   ├── components/      # UI 컴포넌트
│   │   ├── KanbanBoard.tsx      # 대시보드 (칸반 보드, 5단계)
│   │   ├── IssueModal.tsx      # 이슈 등록 모달 팝업
│   │   └── ApprovalPanel.tsx   # 승인 대기열 (미사용)
│   │
│   ├── hooks/           # React 훅
│   │   └── useWebSocket.ts    # WebSocket 연결 관리
│   │
│   └── styles/          # CSS 스타일
│       └── global.css   # 전역 스타일 (CRT 테마, 반응형)
│
├── public/
│   ├── fonts/           # 픽셀 글꼴 (Galmuri11, GalmuriMono11)
│   └── images/          # 프로필 사진 (단계별 담당자)
│
└── tests/               # 테스트 코드
    ├── App.test.tsx     # 앱 컴포넌트 테스트
    ├── KanbanBoard.test.tsx  # 칸반보드 테스트
    └── ...              # 다른 컴포넌트 테스트
```

## 데이터 흐름

### 1. 이슈 생성 → 단계 변경
```
사용자: 이슈 생성 (라벨: stage/planning)
    │
    ▼
GitHub: 웹훅 발동 → FastAPI
    │
    ▼
오케스트레이터: 단계 확인 → 기획 에이전트 트리거
    │
    ▼
기획 에이전트: issue 내용 읽기 → LLM 분석 →design 문서 작성
    │
    ▼
GitHub: 라벨 수정 (stage/planning → stage/design)
    │
    ▼
WebSocket: 프론트엔드에 실시간 업데이트
```

### 2. 에이전트 간 데이터 흐름
```
기획_agent → 디자인_agent: 요구사항 명세
    │
    ▼
디자인_agent → 개발_agent: design 문서 (와이어프레임, 스펙)
    │
    ▼
개발_agent → QA_agent: code diff (변경 내용)
    │
    ▼
QA_agent → deploy_agent: approved code (테스트 통과)
    │
    ▼
deploy_agent: CI/CD 파이프라인 실행, 배포
```

## 에이전트 구조

각 에이전트는 BaseAgent를 상속하며, `_build_prompt()`로 이전 단계 결과를 컨텍스트로 받습니다:

```python
class PlanningAgent(BaseAgent):
    """기획 에이전트"""

    def execute(self, context: Dict[str, Any]) -> AgentResult:
        # 1. 이슈 정보 추출
        issue_number = context["issue_number"]

        # 2. 이전 단계 결과 참조 (있는 경우)
        previous_results = context.get("previous_results", {})

        # 3. 프롬프트 구성
        prompt = self._build_prompt(issue_number, previous_results)

        # 4. LLM 호출 (재시도 로직 포함)
        response = self._call_llm(prompt)

        # 5. 결과 파싱 및 저장
        return AgentResult(success=True, data=response)
```

## 기술 스택

### Backend (Agent Server)
- **Framework**: FastAPI (Python 3.11+)
- **LLM**: OpenAI 호환 API (LM Studio, Ollama)
- **GitHub API**: PyGithub
- **WebSocket**: fastapi.websockets
- **로깅**: JSON 구조화 로그 (Python logging)

### Frontend (Dashboard)
- **Framework**: React 19 + TypeScript
- **Build**: Vite
- **스타일**: Vanilla CSS (CSS Variables, 다크 모드)
- **테스트**: Vitest + React Testing Library

### 외부 연동
- **GitHub API**: 이슈, 라벨, PR 관리
- **Webhook**: 이벤트 기반 트리거
- **Slack/웹훅**: 외부 알림 (선택)

## 배포 구조

### Mac Mini (로컬 서버)
```
ihatediv/
├── agent-server/          # FastAPI 에이전트 서버
│   ├── venv/             # Python 가상환경
│   └── .env              # 환경 변수 (git ignore)
│
├── frontend/              # React 대시보드
│   ├── node_modules/     # npm 패키지 (git ignore)
│   └── dist/             # 프로덕션 빌드
│
└── docs/                 # 문서
    ├── WBS.md             # 프로젝트 구조
    ├── ARCHITECTURE.md    # 아키텍처 문서
    └── DEVELOPMENT.md     # 개발 가이드
```

### 프로세스 관리
- **launchd**: macOS 시스템 서비스 (자동 시작)
- **logrotate**: 로그 파일 순환 (90일 유지)

## 보안 고려사항

### 1. 웹훅 서명 검증
- GitHub의 `X-Hub-Signature-256` 헤더 확인
- HMAC-SHA256 서명 검증만 trust

### 2. 토큰 관리
- GitHub_token: 환경 변수로 관리, git ignore
- LLM API_key: 로컬이므로 더미 사용 가능

### 3. Rate Limit
- GitHub API: 시간당 5,000 요청
- LLM 서버: 로컬이므로 제한 없음

## 마이트레이션

### 로그 수집
```bash
# 구조화된 JSON 로그
logs/agent_server.log
```

### 헬스 체크
```bash
# 전체 시스템 상태
GET /health

# 특정 컴포넌트
GET /health/llm
GET /health/github
```

### 알림
- Slack: 단계 변경, 실패 알림
- 웹훅: 커스텀 이벤트 (선택)

## 개발 워크플로우

1. **이슈 생성** → `stage/planning` 라벨
2. **기획 에이전트** → 디자인 문서 작성
3. **디자인 에이전트** → 개발 스펙 작성
4. **개발 에이전트** → code 구현
5. **QA 에이전트** → 코드 리뷰 (pass/fail)
6. **deploy 에이전트** → 배포

각 단계에서:
- GitHub 이슈 코멘트로 결과 기록
- WebSocket으로 실시간 업데이트
- 구조화된 로그 수집
