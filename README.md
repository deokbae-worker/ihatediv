# ihatediv

**이슈 등록부터 배포까지 완전 자동화된 멀티 에이전트 시스템**

## 프로젝트 목표

"로그인 화면을 개편해달라"는 이슈를 홈페이지에 추가하면 기획부터 배포까지 쭉 자동으로 이뤄지는 것을 목표로 합니다.

## 아키텍처

```
  브라우저 (PC·폰, Tailscale에 로그인한 기기)
        │  https (tailnet 전용)
  ┌─────▼─────┐
  │  Caddy    │ :8080  /api/*, /ws → 백엔드 / 그 외 → 프론트엔드 빌드(frontend/dist)
  └─────┬─────┘
  ┌─────▼──────────┐       ┌──────────────┐
  │ FastAPI :8000  │◀─────▶│ GitHub       │ 이슈(단계·긴급도 라벨), 코멘트, PR
  │ 오케스트레이터 │       └──────────────┘
  │ + WebSocket    │       ┌──────────────┐
  └─────┬──────────┘◀─────▶│ LLM 서버     │ LM Studio / Ollama (OpenAI 호환)
        │                  └──────────────┘
  기획 → 디자인 → 개발 → QA → 배포 → (확인: 대표 승인 → 종료 / 반려 → 재고)
```

- 카드를 끌어 단계를 옮기면 해당 단계의 에이전트가 실행되고, 이후 단계는 에이전트가 끝날 때마다 이어서 실행됩니다. 단계별 정의와 구현 현황은 [docs/WORKFLOW.md](docs/WORKFLOW.md)를 보세요.
- 현재 운영 기기는 개발자의 MacBook Pro이며(`scripts/start-servers.sh`), Mac Mini 배포용 `deploy.sh`도 남아 있습니다.

## 프로젝트 구조

```
ihatediv/
├── frontend/                  # React 19 + Vite + TypeScript + Tailwind (대시보드)
│   ├── src/
│   │   ├── components/        # StageBoard, IssueModal, IssueDetailModal, ApprovalPanel, AgentSummary, ConnectionStatus
│   │   ├── hooks/             # useWebSocket, useModalFocus
│   │   ├── services/          # api(Zod 검증), wsMessages, format
│   │   └── __tests__/         # Vitest + Testing Library (+ axe)
│   ├── e2e/                   # Playwright
│   └── public/                # 글꼴, 담당자 이미지, 아이콘, 매니페스트
├── agent-server/              # Python + FastAPI (에이전트 오케스트레이터)
│   ├── main.py                # API, WebSocket, 웹훅, 확인 단계 승인·반려
│   ├── orchestrator.py        # 단계→에이전트 매핑, 작업 큐, 연쇄 실행, 확인 요청
│   ├── approval.py            # 확인 단계 승인 요청 저장소 (SQLite)
│   ├── agents/                # base, planning, design, development, qa, deploy
│   ├── llm/client.py          # OpenAI 호환 비동기 클라이언트
│   ├── git_client/client.py   # GitHub 클라이언트 (PyGithub)
│   └── tests/                 # pytest
├── scripts/                   # start-servers.sh, Caddyfile
├── docs/                      # 설계·운영 문서 (WORKFLOW, ARCHITECTURE, API, DEVELOPMENT, DEPLOYMENT, WBS)
└── README.md
```

## 빠른 시작

### 프론트엔드

```bash
cd frontend
npm install
npm run dev
```

### 에이전트 서버

```bash
cd agent-server
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 환경 변수 설정
cp .env.example .env
# .env 파일 수정:
# - GITHUB_TOKEN
# - IHATEDIV_API_KEY (없으면 /api/*가 모두 503)
# - LLM_BASE_URL, DEFAULT_MODEL (LM Studio 또는 Ollama의 모델 이름과 같게)

# 서버 실행
uvicorn main:app --reload
```

실제 운영(백엔드 + 프론트엔드 빌드 + Caddy + Tailscale Serve)은 한 번에:

```bash
./scripts/start-servers.sh start    # stop, status 도 있음
```

테스트:

```bash
cd agent-server && venv/bin/python -m pytest tests/
cd frontend && npm run lint && npm test -- --run && npm run build
```

## 설정

### 환경 변수 (.env)

```bash
# GitHub
GITHUB_TOKEN=your_github_token_here
GITHUB_REPO=owner/repo                 # 여러 저장소면 GITHUB_REPOS=owner/a,owner/b
GITHUB_WEBHOOK_SECRET=your_webhook_secret   # 웹훅을 쓸 때만. 없으면 웹훅은 503으로 거부됨

# API 인증 (Caddy가 /api/* 요청에 X-API-Key로 붙여 줌)
IHATEDIV_API_KEY=your-secret-api-key

# LLM (LM Studio 또는 Ollama)
LLM_BASE_URL=http://localhost:1234/v1
LLM_API_KEY=lm-studio
DEFAULT_MODEL=qwen2.5-coder-32b        # 에이전트도 이 값을 따름 (AGENT_MODEL로 따로 지정 가능)
```

### GitHub 웹훅 설정 (선택, 현재는 사용하지 않음)

현재 운영은 Tailscale Serve(tailnet 전용)라 GitHub이 서버에 닿지 못하므로 웹훅은 쓰지 않습니다. 에이전트는 대시보드에서 카드를 옮길 때 실행되고, 이후 단계는 서버가 이어서 실행합니다. 웹훅을 쓰려면 서버를 인터넷에 공개하고 Caddy에 `/webhook/*` 경로를 추가해야 합니다.

1. 저장소 → Settings → Webhooks
2. Payload URL: `https://<공개 주소>/webhook/github`
3. Content type: `application/json`
4. Secret: **필수** (`.env`의 `GITHUB_WEBHOOK_SECRET`과 같은 값. 서버에 값이 없으면 웹훅을 503으로 거부)
5. Events: `Issues` 선택 (`stage/*` 라벨이 붙은 이벤트만 처리)

## 단계별 워크플로우

이슈 등록부터 종료까지 10단계(대기 → 착수 → 기획 → 디자인 → 개발 → QA → 배포 → 확인 → 재고/종료)이며, 단계마다 담당자가 있습니다. 담당자별 정의와 **지금 실제로 자동화된 범위**는 [docs/WORKFLOW.md](docs/WORKFLOW.md)에 표로 정리했습니다.

### 1. 이슈 등록
대표가 대시보드의 `+` 버튼으로 이슈를 등록합니다(저장소, 제목, 내용, 긴급도). 이슈는 "대기"에 생성됩니다.

### 2. 기획 · 디자인 · 개발 · QA · 배포 (자동)
카드를 "기획"으로 끌어 놓으면 에이전트가 이어서 실행됩니다.

| 담당 | 하는 일 |
|---|---|
| ![기획자](frontend/public/images/planner.png) 기획 | 이슈를 분석해 설계 문서를 이슈 코멘트로 남깁니다 |
| ![디자이너](frontend/public/images/designer.png) 디자인 | 기획 결과를 바탕으로 UI/UX 설계 문서를 남깁니다 |
| ![개발자](frontend/public/images/developer.png) 개발 | 설계에 맞춰 코드를 만들고 PR을 생성합니다 |
| ![QA](frontend/public/images/qa.png) QA | 테스트·빌드와 코드 리뷰로 PASS/FAIL을 판정합니다. FAIL이면 개발로 되돌립니다(같은 단계 연쇄 3회까지) |
| 배포 | 배포 보고서를 이슈에 남기고 확인 단계로 이동합니다(실제 merge·배포 스크립트 실행은 아직 없음) |

### 3. 확인 (대표)
![대표](frontend/public/images/representative.png)

배포가 끝나면 이슈가 "확인"으로 이동하고, 대표에게 이슈 코멘트와 알림(설정한 경우)이 갑니다. 대시보드 상단의 **확인 대기** 패널에서 배포된 화면을 확인한 뒤:
- **승인** → "종료"로 이동 (완료)
- **반려** → "재고"로 이동 (사유가 이슈 코멘트로 남음)

### 4. 재고
반려된 이슈가 모입니다. QA가 확인한 뒤 원하는 단계로 다시 옮깁니다(자동 재배정은 아직 없음).

## 핵심 목표

**에이전트별 역할 분류로 작업 효율을 높이는 것**

- **기획/디자인 에이전트**: 요구사항 분석, UI/UX 설계
- **풀스택 개발 에이전트**: 프론트엔드 + 백엔드 통합 구현
- **QA에이전트**: 테스트, 리뷰, 보고 (자동 테스트 실행 및 pass/fail 판단)
- **배포 에이전트**: 배포 결과 보고. 이후 대표가 확인 단계에서 승인·반려

각 에이전트가 자신의 전문 영역에서 작업하고, 단계가 바뀌면 다음 에이전트가 자동으로 이어받습니다. QA 실패 시 development 로 피드백 루프가 작동합니다.

## 기술 스택

- **프론트엔드**: React 19 + Vite + TypeScript + Tailwind (SPA, PWA), 드래그 `@dnd-kit/react`, 응답 검증 Zod
- **에이전트 서버**: Python + FastAPI (개발자 기기에서 로컬 실행)
- **LLM 모델**: LM Studio/Ollama가 제공하는 모델 하나를 모든 에이전트가 공유합니다(`.env`의 `DEFAULT_MODEL`, 에이전트만 다르게 하려면 `AGENT_MODEL`). 지금은 qwen 계열(4-bit 양자화)로 개발·검증하고 있으며, 에이전트별로 다른 모델을 자동 배정하는 기능은 없습니다.
- **데이터 출처**: GitHub Issues 연동 (단계는 `stage/*`, 긴급도는 `priority/*` 라벨)

## 기여

변경은 PR로 올립니다. 절차와 검사 항목은 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)를 보세요.

## 라이선스

아직 정하지 않았습니다(저장소에 `LICENSE` 파일이 없습니다). 정해지면 이곳과 `LICENSE`에 함께 적습니다.

## 화면 사용법 (2026-12-13)
- **접속**: Tailscale에 로그인한 기기에서 `https://ryushin0-macbookpro.tail82a564.ts.net/`(tailnet 전용, 인터넷 공개 아님).
- **단계 이동**: 카드 윗부분을 끌어서 다른 칸에 놓는다(터치는 길게 눌러서 시작).
- **긴급도 변경 / 상세 내용 보기**: 카드의 "상세보기" 버튼 → 상세 창에서 긴급도(높음·보통·낮음) 선택.
- **이슈 등록**: 우측 하단 `+` 버튼. 그 위의 `↑` 버튼은 스크롤을 내렸을 때만 나타나는 "맨 위로" 버튼.
- **확인(승인·반려)**: 배포가 끝나 확인 단계에 온 이슈가 있으면 상단에 "확인 대기" 패널이 나타난다. 승인하면 종료, 반려하면 재고로 이동한다.
