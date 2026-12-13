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
  │ FastAPI :8000  │◀─────▶│ GitHub       │ 이슈(단계·중요도 라벨), 코멘트, PR
  │ 오케스트레이터 │       └──────────────┘
  │ + WebSocket    │       ┌──────────────┐
  └─────┬──────────┘◀─────▶│ LLM 서버     │ LM Studio / Ollama (OpenAI 호환)
        │                  └──────────────┘
  대기(검토) → 기획 및 디자인 → 개발 및 배포 → QA(대표 확인) → 종료  (QA에서 "대기"로 돌리면 재작업)
```

- 카드를 끌어 단계를 옮기면 해당 단계의 에이전트가 실행되고, 이후 단계는 에이전트가 끝날 때마다 이어서 실행됩니다. 단계별 정의와 구현 현황은 [docs/WORKFLOW.md](docs/WORKFLOW.md)를 보세요.
- 현재 운영 기기는 개발자의 MacBook Pro이며(`scripts/start-servers.sh`), Mac Mini 배포용 `deploy.sh`도 남아 있습니다.

## 프로젝트 구조

```
ihatediv/
├── frontend/                  # React 19 + Vite + TypeScript + Tailwind (대시보드)
│   ├── src/
│   │   ├── components/        # StageBoard, IssueModal, IssueDetailModal, ApprovalPanel(QA 대기), AgentSummary(현황판), ConnectionStatus
│   │   ├── hooks/             # useWebSocket, useModalFocus
│   │   ├── services/          # api(Zod 검증), wsMessages, format
│   │   └── __tests__/         # Vitest + Testing Library (+ axe)
│   ├── e2e/                   # Playwright
│   └── public/                # 글꼴, 담당자 이미지, 아이콘, 매니페스트
├── agent-server/              # Python + FastAPI (에이전트 오케스트레이터)
│   ├── main.py                # API, WebSocket, 웹훅, QA 응답(종료·대기)
│   ├── orchestrator.py        # 단계→에이전트 매핑, 작업 큐, 연쇄 실행, 확인 요청
│   ├── approval.py            # QA 확인 요청 저장소 (SQLite)
│   ├── agents/                # base, triage(대기 검토), plan_design(기획 및 디자인), planning, design, development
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

처음 설정부터 서버 시작까지(도구 확인, 파이썬·프런트 패키지, `.env` 점검, LM Studio 서버, 서버 시작, 상태 확인)는 명령 하나로 됩니다. 여러 번 실행해도 안전하지만 서버를 껐다 켜므로, 에이전트가 작업 중일 때는 실행하지 마세요.

```bash
./scripts/setup.sh
```

서버만 켜고 끄려면(운영: 백엔드 + 프론트엔드 빌드 + Caddy + Tailscale Serve):

```bash
./scripts/start-servers.sh start    # stop, status 도 있음
```

백엔드(8000)와 Caddy(8080)는 이 맥 안(127.0.0.1)에서만 열립니다. 대시보드는 Tailscale Serve 주소로만 접속합니다.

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
DEFAULT_MODEL=qwen2.5-coder-32b        # 기본 모델. 단계별 지정이 없으면 에이전트도 이 값을 따름
# PLANNING_MODEL=gemma-4-26b-a4b       # 대기 검토, 기획 및 디자인
# DEVELOPMENT_MODEL=qwen4-35b-a3b      # 개발 및 배포
```

### GitHub 웹훅 설정 (선택, 현재는 사용하지 않음)

현재 운영은 Tailscale Serve(tailnet 전용)라 GitHub이 서버에 닿지 못하므로 웹훅은 쓰지 않습니다. 에이전트는 대시보드에서 카드를 옮길 때 실행되고, 이후 단계는 서버가 이어서 실행합니다. 웹훅을 쓰려면 서버를 인터넷에 공개하고 Caddy에 `/webhook/*` 경로를 추가해야 합니다.

1. 저장소 → Settings → Webhooks
2. Payload URL: `https://<공개 주소>/webhook/github`
3. Content type: `application/json`
4. Secret: **필수** (`.env`의 `GITHUB_WEBHOOK_SECRET`과 같은 값. 서버에 값이 없으면 웹훅을 503으로 거부)
5. Events: `Issues` 선택 (`stage/*` 라벨이 붙은 이벤트만 처리)

## 단계별 워크플로우

이슈는 5단계(**대기 → 기획 및 디자인 → 개발 및 배포 → QA → 종료**)를 지나갑니다. 사람은 셋입니다: 대표 겸 QA 담당자, 기획 및 디자인 담당자, 풀스택 개발자. 단계 정의와 **지금 실제로 자동화된 범위**는 [docs/WORKFLOW.md](docs/WORKFLOW.md)에 표로 정리했습니다.

### 1. 대기
대표가 대시보드의 `+` 버튼으로 이슈를 등록합니다(저장소, 제목, 내용, 중요도). 이슈는 "대기"에 생성되고, 두 담당자가 **순서대로** 살펴봅니다. 기획 및 디자인 담당자(gemma)가 먼저 보고 기획·디자인이 필요하면 맡고, 맡지 않으면 풀스택 개발자(qwen)가 보고 바로 구현할 수 있으면 맡습니다. 둘 다 맡지 않으면 기획부터 진행합니다(두 판단의 사유는 이슈 코멘트).

### 2. 기획 및 디자인
![기획 및 디자인 담당자](frontend/public/images/planner.png)

기획 및 디자인 담당자(gemma 계열 모델, `PLANNING_MODEL`)가 설계 문서와 디자인 문서를 이슈 코멘트로 남기고 다음 단계로 전달합니다.

### 3. 개발 및 배포
![풀스택 개발자](frontend/public/images/developer.png)

풀스택 개발자(qwen 계열 모델, `DEVELOPMENT_MODEL`)가 코드를 만들고 PR을 올립니다. 서버가 PR을 감시해 **CI 실패와 CodeRabbit 지적이 있으면 모델이 고쳐 다시 푸시(최대 3번)** 하고, CI가 통과하고 새 지적이 없으면 **자동으로 병합(배포)** 한 뒤 QA로 넘깁니다. 자세한 규칙과 중단 조건은 [docs/WORKFLOW.md](docs/WORKFLOW.md)를 보세요.

### 4. QA (대표)
![대표](frontend/public/images/representative.png)

대표에게 이슈 코멘트와 알림(설정한 경우)이 가고, 대시보드 상단의 **QA 대기** 패널에 올라옵니다. 화면을 확인한 뒤:
- **종료** → 이슈가 닫히고 "종료"로 이동
- **대기** → "대기"로 돌아가 재작업 (사유가 이슈 코멘트로 남고 대기 검토를 다시 시작)

### 5. 종료
정상적으로 끝난 이슈가 모입니다. 저장소별로 접고 펼 수 있고 기본은 접힘입니다(저장소마다 최근 50개).

## 새 프로젝트 시작하기

유신이 할 일은 **둘뿐**입니다.
1. GitHub에서 저장소를 만든다 — **"Add a README file"을 체크**해서 `main` 브랜치와 첫 커밋이 생기게 한다.
2. 그 프로젝트용 **`AGENTS.md`를 저장소 루트(`main`)에 올린다.** 설치·테스트·빌드 명령을 한 줄씩 적어 두면 CI를 만들 때 쓴다.

그 뒤는 자동입니다. 대시보드의 이슈 등록 창에서 새 저장소를 고르고 이슈를 등록하면:
- 저장소가 서버에 **자동으로 기억**되어(`agent-server/known_repos.json`) `.env`를 고치지 않아도 보드에 보입니다.
- 에이전트가 `AGENTS.md`를 규칙으로 읽습니다.
- 저장소에 CI가 없으면 **병합하지 않고** 개발 에이전트가 `.github/workflows/ci.yml`을 먼저 PR에 추가하며, 그 CI가 통과해야 병합합니다.
- 권한이 없거나 단계 실행이 실패하면 그 이유가 이슈 코멘트로 남습니다.

CodeRabbit(GitHub 앱 설치)은 선택이며, `GITHUB_TOKEN`은 `repo`와 `workflow` 범위가 필요합니다(워크플로 파일을 푸시하려면 `workflow`). 자세한 내용은 [docs/WORKFLOW.md](docs/WORKFLOW.md).

## 핵심 목표

**에이전트별 역할 분류로 작업 효율을 높이는 것**

- **기획 및 디자인 에이전트**: 대기 이슈 검토, 요구사항 분석, UI/UX 설계
- **풀스택 개발 에이전트**: 프론트엔드 + 백엔드 통합 구현, PR 생성
- **QA는 대표가 직접**: 화면을 확인하고 종료 또는 대기로 응답

각 에이전트가 자신의 전문 영역에서 작업하고, 단계가 바뀌면 다음 단계가 자동으로 이어집니다. QA에서 "대기"로 돌리면 재작업 프로세스가 다시 돕니다.

## 기술 스택

- **프론트엔드**: React 19 + Vite + TypeScript + Tailwind (SPA, PWA), 드래그 `@dnd-kit/react`, 응답 검증 Zod
- **에이전트 서버**: Python + FastAPI (개발자 기기에서 로컬 실행)
- **LLM 모델**: LM Studio/Ollama의 모델을 `.env`로 지정합니다. 기획 및 디자인(대기 검토 포함)은 `PLANNING_MODEL`(gemma-4-26b-a4b 4-bit), 개발 및 배포는 `DEVELOPMENT_MODEL`(qwen4-35b-a3b 4-bit). 없으면 `AGENT_MODEL` → `DEFAULT_MODEL` 순으로 따릅니다. 모델 이름은 LM Studio에 로드된 이름과 같아야 합니다.
- **데이터 출처**: GitHub Issues 연동 (단계는 `stage/*`, 중요도는 `priority/*` 라벨)

## 기여

변경은 PR로 올립니다. 절차와 검사 항목은 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)를 보세요.

## 라이선스

아직 정하지 않았습니다(저장소에 `LICENSE` 파일이 없습니다). 정해지면 이곳과 `LICENSE`에 함께 적습니다.

## 화면 사용법 (2026-12-13)
- **접속**: Tailscale에 로그인한 기기에서 `https://ryushin0-macbookpro.tail82a564.ts.net/`(tailnet 전용, 인터넷 공개 아님).
- **단계 이동**: 카드 윗부분을 끌어서 다른 칸에 놓는다(터치는 길게 눌러서 시작).
- **중요도 변경 / 상세 내용 보기**: 카드의 "상세보기" 버튼 → 상세 창에서 중요도(높음·보통·낮음) 선택.
- **이슈 등록**: 우측 하단 `+` 버튼. 그 위의 `↑` 버튼은 스크롤을 내렸을 때만 나타나는 "맨 위로" 버튼.
- **QA 확인**: QA 단계에 온 이슈가 있으면 상단에 "QA 대기" 패널이 나타난다. **종료**를 누르면 이슈가 닫히고, **대기**를 누르면 재작업을 위해 대기로 돌아간다.
- **종료 칸**: 저장소별로 접혀 있고, 눌러서 펼친다.
- **헤더**: 스크롤해도 맨 위에 고정된다. 현황판은 대기 / 작업(기획 및 디자인 + 개발 및 배포 + QA) / 종료 세 칸이다.
