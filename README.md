# ihatediv

**이슈 등록부터 배포까지 완전 자동화된 멀티 에이전트 시스템**

## 프로젝트 목표

"로그인 화면을 개편해달라"는 이슈를 홈페이지에 추가하면 기획부터 배포까지 쭉 자동으로 이뤄지는 것을 목표로 합니다.

## 아키텍처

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
기획/디자인   개발         QA          배포
에이전트    에이전트     에이전트    에이전트
(Gemma4)   (Qwen4)      (Qwen4)    (Qwen4)
```

## 프로젝트 구조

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
│   │   ├── development.py     # 풀스택 개발 에이전트 (프론트엔드 + 백엔드 통합)
│   │   └── qa.py              # QA에이전트 (리뷰, 테스트)
│   ├── llm/
│   │   └── client.py          # OpenAI 호환 클라이언트 (LM Studio ↔ Ollama)
│   ├── github/
│   │   └── client.py          # 이슈·라벨·PR API (PyGithub)
│   └── requirements.txt
├── docs/                     # 설계 문서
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

## 설정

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

## 단계별 워크플로우

이슈 등록부터 배포까지, 각 단계마다 담당자가 배치되어 자동으로 이어집니다 (Jira와 동일한 구조).

### 1. 이슈 등록
대표님이 GitHub에 수정 요청 이슈를 등록합니다. "로그인 화면을 개편해달라"는 한 마디면 충분합니다.

### 2. 기획 및 디자인
![기획 및 디자인 담당자](기획%20 및%20 디자인.png)

**UI/UX 디자이너**가 이슈를 분석해서 기획안을 만들고 디자인합니다.
- 이슈 내용 분석 → 요구사항 정리 →기획안 작성
- UI/UX 디자인 시각 (와이어프레임, 목업)

### 3. 개발
![풀스택 개발 담당자](풀스택%20 개발.png)

**풀스택 개발자**가 기획안과 디자인을 바탕으로 구현합니다.
- 프론트엔드 (React + Vite)와 백엔드 (FastAPI)를 통합한 풀스택 개발
- UI/UX와 API/로직을 한 사람이 책임지는 통합 개발

### 4. QA 및 보고
![QA 및 보고 담당자](QA%20 및%20 보고.jpg)

**QA 담당자**가 테스트를 진행합니다.
- 기능 테스트, 사용자 시나리오 기반 검증
- 문제 발견 시 풀스택 개발자에게 피드백, 수정 요청

### 5. 승인 및 배포
QA 담당자가 대표님께 보고드린 후, 승인이 있으면 배포까지 이어집니다.
- 테스트 결과 보고 → 대표님 승인 → 자동 배포

## 핵심 목표

**에이전트별 역할 분류로 작업 효율을 높이는 것**

- **기획/디자인 에이전트**: 요구사항 분석, UI/UX 설계
- **풀스택 개발 에이전트**: 프론트엔드 + 백엔드 통합 구현
- **QA에이전트**: 테스트, 리뷰, 보고 (자동 테스트 실행 및 pass/fail 판단)

각 에이전트가 자신의 전문 영역에서 작업하고, 단계가 바뀌면 다음 에이전트가 자동으로 이어받습니다. QA 실패 시 development 로 피드백 루프가 작동합니다.

## 기술 스택

- **프론트엔드**: React + Vite (SPA, PWA)
- **에이전트 서버**: Python + FastAPI (Mac Mini 로컬 실행)
- **LLM 모델**: 
  - 기획/디자인: gemma-4-26b-a4b (4-bit)
  - 개발/QA: qwen4-35b-a3b (4-bit)
- **데이터 출처**: GitHub Issues/PR 연동

## 기여

PR과 이슈는 환영합니다!

## 라이선스

이 프로젝트는 MIT 라이선스를 따릅니다.

## 화면 사용법 (2026-12-13)
- **접속**: Tailscale에 로그인한 기기에서 `https://ryushin0-macbookpro.tail82a564.ts.net/`(tailnet 전용, 인터넷 공개 아님).
- **단계 이동**: 카드 윗부분을 끌어서 다른 칸에 놓는다(터치는 길게 눌러서 시작).
- **긴급도 변경 / 상세 내용 보기**: 카드의 "상세보기" 버튼 → 상세 창에서 긴급도(높음·보통·낮음) 선택.
- **이슈 등록**: 우측 하단 `+` 버튼. 그 위의 `↑` 버튼은 스크롤을 내렸을 때만 나타나는 "맨 위로" 버튼.
- **배포 승인**: 승인 대기가 있으면 상단에 승인 패널이 나타난다.
