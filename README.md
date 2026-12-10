# ihatediv

**이슈 등록부터 배포까지 완전 자동화된 멀티 에이전트 시스템**

## 🎯 프로젝트 목표

"로그인 화면을 개편해달라"는 이슈를 홈페이지에 추가하면 기획부터 배포까지 쭉 자동으로 이뤄지는 것을 목표로 합니다.

## 🏗️ 아키텍처

```
┌─────────────────────────────────────┐
│  외부 사용자 (수정 요청 전달)        │
│  - 웹/모바일에서 접근               │
└───────────────┬───────────────────┘
                │ (수정 요청)
         ┌──────▼──────┐
         │  GitHub      │ ← 이슈/PR 생성, 라벨 변경
         │  Issues/PR   │
         └──────┬──────┘
                │ (웹훅: 라벨 변경 감지)
         ┌──────▼──────┐
         │  FastAPI     │ ← 오케스트레이터: 라벨 → 에이전트 매핑
         │  (Mac Mini)  │
         └──────┬──────┘
                │ (에이전트 트리거)
    ┌───────────┼───────────┬───────────┐
    ▼           ▼           ▼           ▼
기획/디자인  프론트엔드   백엔드      QA/배포
에이전트    에이전트     에이전트    에이전트
(Qwen4)    (Qwen4)      (Qwen4)    (Qwen4)
```

## 📁 프로젝트 구조

```
ihatediv/
├── frontend/                  # React + Vite (칸반 보드 UI, PWA)
│   ├── src/
│   │   ├── components/        # KanbanBoard, IssueCard, FilterBar, Column
│   │   ├── hooks/             # useGitHubIssues, useLabels, useDragAndDrop
│   │   ├── lib/               # GitHub API 클라이언트 (octokit)
│   │   └── styles/            # 디자인 시스템 (overflow 제어, 테마)
│   ├── public/                # PWA 아이콘, 매니페스트
│   └── package.json
├── agent-server/              # Python + FastAPI (에이전트 오케스트레이터, Mac Mini)
│   ├── main.py                # FastAPI 앱 (웹훅 엔드포인트)
│   ├── orchestrator.py        # 라벨 → 에이전트 매핑, 작업 큐
│   ├── agents/
│   │   ├── base.py            # 공통 에이전트 인터페이스 (LLM 호출, git, PR)
│   │   ├── planning.py        # 기획 에이전트 (요구사항 분석, 설계)
│   │   ├── design.py          # 디자인 에이전트 (UI/UX, 목업)
│   │   ├── frontend.py        # 프론트엔드 에이전트
│   │   ├── backend.py         # 백엔드 에이전트
│   │   └── qa.py              # QA 에이전트 (리뷰, 테스트)
│   ├── llm/
│   │   └── client.py          # OpenAI 호환 클라이언트 (LM Studio ↔ Ollama)
│   ├── github/
│   │   └── client.py          # 이슈·라벨·PR API (PyGithub)
│   └── requirements.txt
├── docs/                     # 설계 문서
└── README.md
```

## 🚀 빠른 시작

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
source venv/bin  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 환경 변수 설정
cp .env.example .env
# .env 파일 수정:
# - GITHUB_TOKEN
# - LLM_BASE_URL (LM Studio 또는 Ollama)

# 서버 실행
uvicorn main:app --reload
```

## 🔧 설정

### 환경 변수 (.env)

```bash
# GitHub
GITHUB_TOKEN=your_github_token_here
GITHUB_WEBHOOK_SECRET=your_webhook_secret

# LLM (LM Studio 또는 Ollama)
LLM_BASE_URL=http://localhost:1234/v1
LLM_API_KEY=lm-studio
DEFAULT_MODEL=qwen2.5-coder-32b
```

### GitHub 웹훅 설정

1. 저장소 → Settings → Webhooks
2. Payload URL: `http://your-mac-mini-ip:8000/webhook/github`
3. Content type: `application/json`
4. Secret: `(선택)`
5. Events: `Issues` 선택

## 📊 단계별 워크플로우

### 1. 이슈 생성
```
cd agent-server/agents/planning.py (예시)
```

### 2. 설계 문서 생성
```
cd agent-server/agents/design.py (예시)
```

### 3. 프론트엔드 구현
```
cd agent-server/agents/frontend.py (예시)
```

### 4. 백엔드 구현
```
cd agent-server/agents/backend.py (예시)
```

### 5. QA
```
cd agent-server/agents/qa.py (예시)
```

### 6. 배포
```
cd agent-server/agents/deploy.py (예시)
```

## 🎯 핵심 목표

**에이전트별 역할 분류로 작업 효율을 높이는 것**

- 프론트엔드 에이전트는 UI/UX에 집중
- 백엔드 에이전트는 API/로직에 집중
- QA 에이전트는 테스트/리뷰에 집중

각 에이전트가 자신의 전문 영역에서 작업하고, 단계가 바뀌면 다음 에이전트가 자동으로 이어받습니다.

## 📝 기술 스택

- **프론트엔드**: React + Vite (SPA, PWA)
- **에이전트 서버**: Python + FastAPI (Mac Mini 로컬 실행)
- **LLM 모델**: Qwen4 35B A3B (LM Studio → Ollama 전환 예정)
- **데이터 출처**: GitHub Issues/PR 연동

## 🤝 기여

PR과 이슈는 환영합니다!

## 📄 라이선스

이 프로젝트는 MIT 라이선스를 따릅니다.