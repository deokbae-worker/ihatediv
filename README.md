# ihatediv
![대시보드](docs/images/dashboard.png)

![착수 질문: 기획자가 묻고 대표가 보기를 골라 답해요](docs/images/kickoff.png)

이슈 등록부터 착수·개발·QA(병합), 저장소 점검까지 로컬 LLM 에이전트가 이어서 처리해 주는 멀티 에이전트 대시보드예요.

## 한눈에 보기
GitHub 이슈 하나를 등록하면, 맥에서 도는 로컬 모델이 그 이슈를 코드로 만들어 병합까지 끝내 주는 자동 개발 대시보드예요. 사람은 일을 맡기고 필요한 질문에만 답하면 돼요. 그 사이의 기획·구현·검사·PR·리뷰 반영·병합은 서버와 모델이 이어서 처리해요. 한 줄로 말하면 이래요: **대표는 할 일을 적고 보기를 고르고, 기획자가 정리하고, 개발자가 만들고, 서버가 검사와 리뷰와 병합을 지켜 주는 1인 개발팀.**

**누가 일하나요**
- **대표(사람)**: 이슈를 등록하고, 기획자가 묻는 객관식 질문에 보기를 골라 답해요. 서버가 스스로 넘기지 못해 멈춘 이슈만 확인하면 돼요
- **기획자(에이전트)**: 개발 전에 이슈를 확인해 꼭 필요한 것만 묻고, 답을 반영한 기획서(목표·할 일·하지 않는 것·완료 기준)를 써요. 새 프로젝트의 디자인 기준도 써요
- **개발자(에이전트)**: 기획서대로 코드를 쓰고, CI 실패와 리뷰 지적을 고쳐요
- 기획자와 개발자는 지금 같은 모델(qwen4 35B A3B)을 써요. LM Studio에서 문맥 131072, preset `Qwen4 35B A3B`로 고정해 두었어요(`.env`에 `LLM_REQUIRED_PRESET`을 적으면 서버가 그 설정인지 확인한 뒤에 써요)

**이슈가 지나가는 길**
1. **대기**: 등록하면 줄을 서요. 먼저 등록한 순서대로 처리하고, 중요도 높음만 맨 앞에 서요. 대표가 일부러 대기로 옮긴 카드는 보류돼요
2. **착수**: 기획자가 이슈를 확인해요. 확인할 것이 있으면 객관식으로 묻고(대표가 답할 때까지 그 이슈만 기다려요), 기획서를 써서 개발자에게 넘겨요
3. **개발**: 개발자가 Docker 안에서 저장소 사본을 직접 읽고·고치고·검사(lint·타입·테스트·빌드)를 돌려 통과시켜요. 화면 작업이면 디자인 레퍼런스 사이트를 브라우저로 열어 전체 레이아웃을 캡처하고 구조를 분석한 뒤 구현해요. 검사를 통과하면 PR을 올려요
4. **QA**: 서버가 PR을 지켜봐요. CodeRabbit 리뷰를 PR당 한 번 요청하고, CI가 실패하거나 중요한 지적이 있으면 개발자가 고쳐 다시 올려요(최대 3번). CI가 통과하고 리뷰를 받으면 병합하고 릴리스까지 만들어요. 중요도 높음은 병합된 코드의 CI를 한 번 더 확인해요
5. **종료**: 이슈가 닫히고, 종료까지 걸린 시간이 단계별로 기록돼요

**여러 이슈가 쌓이면**: 모델이 하는 일(착수·개발)은 한 번에 하나씩, **등록한 순서대로** 해요. **중요도 높음(점검의 심각)만 줄 맨 앞에 서서** 진행 중인 작업이 끝나면 가장 먼저 시작해요(진행 중인 작업을 도중에 멈추지는 않아요). 같은 저장소의 다음 개발은 앞 PR이 병합된 뒤 최신 main에서 시작하고, 그사이 다른 저장소의 일과 착수는 먼저 진행돼요. 점검 등급은 심각 = 높음, 경고 = 보통, 주의 = 낮음으로 등록돼요. 작업 하나에 20~50분이 걸리니, 많이 쌓으면 뒤 이슈는 몇 시간 뒤에 시작돼요. 자세한 내용은 [WORKFLOW.md](docs/WORKFLOW.md#여러-이슈가-쌓이면)에 있어요.

**새 프로젝트도 한 번에**: 저장소 이름·기술 스택·디자인 레퍼런스·기능 목록만 적으면 서버가 저장소 생성 → 개발 뼈대·CI → 규칙 문서(`AGENTS.md`) → 기획자가 레퍼런스를 분석한 디자인 기준(`DESIGN.md`) → 화면 하나 크기의 작업으로 나눈 계획(ROADMAP)까지 만들어요. 그중 **MVP 작업(Phase 0·1, 4~6개)만** 하나씩 착수 → 개발 → QA로 끝내요. MVP가 끝나면 알림과 함께 멈추고, 대표가 화면을 확인해 방향을 정한 뒤 고도화(Phase 2 이후)를 시작해요.

**사람이 없어도 도는 것**: 10분마다 끊긴 작업을 다시 잇는 복구 순찰, 30분마다 관리 중인 저장소의 상태(CI·보안 경고·릴리스)를 점검해 문제를 이슈로 올리고 고치는 자동 점검, 화면 왼쪽 아래에서 지금 봐야 할 것을 알려 주는 비서가 있어요.

## 목차
- [한눈에 보기](#한눈에-보기)
- [주요 기능](#주요-기능)
- [기술 스택](#기술-스택)
- [프로젝트 구조](#프로젝트-구조)
- [개발 환경 설정](#개발-환경-설정)
- [관련 문서](#관련-문서)
- [기여](#기여)
- [라이선스](#라이선스)

## 주요 기능
- **5단계 칸반 보드**: 대기 → 착수 → 개발 → QA → 종료로 이어져요. 등록하면 줄을 서고(등록순, 높음만 맨 앞), 차례가 오면 착수(기획서) → 개발(PR) → QA(CI·리뷰 반영·병합·릴리스)로 넘어가요. 카드를 끌어 옮기면 그 단계가 실행돼요
- **착수 질문**: 기획자가 개발 전에 확인할 것을 객관식으로 물어요(이슈마다 한 차례, 3문항까지). 대표는 보기를 고르거나 직접 적어 답하고, 답은 기획서에 그대로 반영돼요
- **에이전트 둘, 모델 하나**: 기획자와 개발자가 지금은 같은 qwen4-35b-a3b를 써요(`PLANNER_MODEL`·`DEVELOPMENT_MODEL`로 나중에 따로 정할 수 있어요). 화면 작업에서는 레퍼런스 URL을 직접 열어 전체 레이아웃을 캡처하고 구조를 분석한 뒤 구현해요(LM Studio preset `Qwen4 35B A3B` 고정)
- **자동 개발·QA**: 개발자가 PR을 올리면 서버가 CodeRabbit 리뷰를 요청해요(PR당 한 번, 수정 커밋은 CI만 봐요). CI 실패와 리뷰 지적은 개발자가 고치고(최대 3회), CI가 통과하고 리뷰를 받으면 squash 병합해요(CodeRabbit 무료 한도에 걸리면 안내된 시각까지 기다렸다가 다시 요청하고, 그래도 15분 안에 오지 않으면 병합하지 않고 멈춰요)
- **사람 확인 단계 없음**: 보통·낮음은 병합으로, 높음은 병합된 기본 브랜치 CI 확인(자동 QA)으로 종료해요. 서버가 스스로 넘기지 못한 이슈만 카드에 **멈춤**으로 표시하고 대표에게 알려요(상세보기의 **다시 진행** 버튼을 누르면 그 단계부터 이어 가요)
- **소요 시간 기록**: 종료 코멘트와 상세 창에 이슈가 종료까지 걸린 시간을 전체와 단계별(대기·착수·답 대기·개발·QA)로 남겨요
- **스스로 복구**: 복구 순찰이 재시작·장애로 끊긴 작업과 PR 감시를 10분마다 다시 시작해요
- **새 프로젝트 한 번에**: 등록 창의 프로젝트 탭에서 저장소 이름·기술 스택(백엔드 포함)·디자인 레퍼런스·외부 API를 넣으면 저장소 생성 → 개발 뼈대(공식 생성 도구 + CI) → AGENTS.md → ROADMAP·기본 문서 → ROADMAP의 MVP 작업을 하나씩 착수·개발·QA까지 자동으로 진행해요
- **점검 탭**: 계정의 저장소마다 현재 버전·열린 PR·최신 PR과 이상(CI 실패·CI 없음·의존성 보안 경고·릴리스 누락·오래된 PR)을 심각·경고·주의·정상으로 보여 줘요. 30분마다 새 항목을 스스로 이슈로 등록해 끝까지 처리해요(설정은 GitHub API로 직접, 의존성 보안은 Dependabot 보안 업데이트, CI가 통과한 봇 PR은 병합, 실패한 봇 PR은 개발자가 수정)
- **비서**: 좌측 하단에서 이상(서버·LM Studio·연결), 긴급(답을 기다리는 착수 질문, 멈춘 이슈, 중요도 높음), 병목(오래 실행, 끊긴 작업)을 알려 줘요
- **실시간 갱신**: WebSocket 알림과 브라우저에 보관한 목록으로 화면을 바로 보여 줘요

## 기술 스택
- **프론트엔드:** React 19, Vite, TypeScript, Tailwind CSS, `@dnd-kit/react`, Zod
- **에이전트 서버:** Python 3.11+, FastAPI, PyGithub, SQLite
- **LLM:** LM Studio / Ollama (OpenAI 호환, 기획자 `PLANNER_MODEL`·개발자 `DEVELOPMENT_MODEL`, 지금은 둘 다 qwen4-35b-a3b, 문맥 131072, preset `Qwen4 35B A3B`)
- **테스트:** Vitest, Testing Library, axe, Playwright, pytest
- **배포:** GitHub Actions(CI), Caddy + Tailscale Serve(tailnet 전용)

## 프로젝트 구조
```
frontend/                  React 대시보드
├─ src/components/         StageBoard, RepoHealthPanel(점검), IssueModal(+NewProjectFields), IssueDetailModal, KickoffPanel(착수 질문), AgentSummary(현황판), Secretary(비서), ConnectionStatus
├─ src/hooks/              useWebSocket, useModalFocus
├─ src/services/           api(Zod 검증·목록 보관), secretary(알림 규칙), stages(단계 이름), projectForm(양식 목록), wsMessages, format
├─ src/__tests__/          Vitest + Testing Library (+ axe)
├─ e2e/                    Playwright
└─ public/                 글꼴, 아이콘, 매니페스트

agent-server/              FastAPI 에이전트 오케스트레이터
├─ main.py                 앱 생성·시작/종료, 라우터 연결
├─ common.py               공용 설정(저장소 목록·에이전트 시작·상수)
├─ routers/                issues(이슈·새 프로젝트·진행 기록), kickoff(착수 질문·답변), inspection(저장소 점검), system(헬스·비서 현황·WebSocket)
├─ repo_health.py          저장소 점검 판정 규칙(심각·경고·주의·정상)
├─ orchestrator.py         단계→에이전트 매핑, 작업 큐, 연쇄 실행 (+ recovery.py 복구 순찰, after_merge.py 병합 뒤 처리, task_types.py)
├─ kickoff.py              착수 문답 형식(객관식 질문·답변·진행 상태)
├─ durations.py            이슈 소요 시간 계산(전체·단계별)
├─ delivery.py             QA 단계의 PR 감시(CodeRabbit 리뷰 요청·CI·리뷰 반영·병합)
├─ auto_qa.py              자동 QA(병합 뒤 기본 브랜치 CI 확인)
├─ inspection_fix.py       점검 이슈 자동 처리(재점검·API 조치·봇 PR 정리)
├─ project_flow.py         새 프로젝트 자동 진행(설정·뼈대·문서·ROADMAP 작업 이슈)
├─ scaffold.py             개발 뼈대(공식 생성 도구 + CI + dependabot.yml + .coderabbit.yaml)
├─ project_docs.py         새 프로젝트 기본 문서 5종(서버가 템플릿으로)
├─ onboarding.py, project_setup.py  프로젝트 문서 작성 이슈([프로젝트 설정]), 양식 → AGENTS.md
├─ agent_runner.py         OpenCode 실행기(Docker 안, 화면 작업은 브라우저 이미지)
├─ designer.py             디자인 기준(DESIGN.md) 작성: 기획자가 브라우저로 레퍼런스를 캡처·분석
├─ agents/                 planner(기획자: 착수), development(개발자)
├─ skills/                 에이전트별 역할 지침 SKILL.md (system 프롬프트로 사용)
├─ git_client/, llm/       GitHub·LLM 클라이언트
└─ tests/                  pytest

scripts/                   setup.sh(처음 설정), ihatediv(실행 명령: on·off·status·open), ihatediv-on.applescript·install-launcher.sh(더블클릭 실행 앱 원본과 다시 만들기), start-servers.sh(start·stop·restart·status), watchdog.sh·install-autostart.sh(자동 시작·재시작), ship.sh(병합·릴리스), Caddyfile
templates/                 AGENTS.md(10년 차 시니어 지침)·ROADMAP·기본 문서 틀
docs/                      설치·사용·흐름·구조·API·개발 문서 (아래 관련 문서)
```

## 개발 환경 설정
화면을 어떻게 쓰는지는 [사용 가이드(USER-GUIDE.md)](./docs/USER-GUIDE.md)를 보세요. 처음 설치한다면 [설치 안내(SETUP.md)](./docs/SETUP.md)를 차례로 따라 하면 돼요. 요약하면 이래요.

```bash
# 준비: macOS(Apple Silicon), Node.js 24 이상, Python 3.11 이상, Docker, LM Studio(모델 하나 받아 두기)

# 1) 처음 설정 (여러 번 실행해도 안전해요. 에이전트가 작업 중일 때는 실행하지 마세요)
./scripts/setup.sh

# 2) agent-server/.env 맨 위의 두 줄을 적고 setup.sh를 한 번 더 실행해요
#    GITHUB_TOKEN=...        GitHub 토큰 (범위: repo, workflow)
#    DEVELOPMENT_MODEL=...   LM Studio에 받아 둔 모델 이름 (이 한 줄만 바꾸면 모델이 바뀌어요)

# 3) 켜기·끄기·상태·화면 열기 (프로젝트 폴더의 "ihatediv on" 앱을 더블클릭해도 켜져요)
ihatediv on
ihatediv status
ihatediv open

# 검사
cd agent-server && venv/bin/python -m pytest tests/
cd frontend && npm run lint && npm test -- --run && npm run build && npm run test:e2e
```

## 관련 문서
처음이라면 위에서부터 차례로 읽으면 돼요.

1. [설치 안내 (SETUP.md)](./docs/SETUP.md): 준비물, 설정, 모델 바꾸기, 문제 해결, 설정 값 모음
2. [사용 가이드 (USER-GUIDE.md)](./docs/USER-GUIDE.md): 각 단계의 의미, 이슈 등록·착수 질문·다시 진행 등 화면 사용법, 점검·비서 기준
3. [워크플로우 (WORKFLOW.md)](./docs/WORKFLOW.md): 단계마다 서버와 에이전트가 하는 일, 새 프로젝트 자동 진행, 복구 순찰·자동 점검
4. [아키텍처 (ARCHITECTURE.md)](./docs/ARCHITECTURE.md): 구성, 코드 구조, 데이터 흐름, 보안
5. [API (API.md)](./docs/API.md): 엔드포인트, WebSocket 메시지
6. [개발·운영 가이드 (DEVELOPMENT.md)](./docs/DEVELOPMENT.md): 개발 환경, 테스트, 릴리스, 서버 실행·로그·자동 시작·롤백
7. [변경 기록 (CHANGELOG.md)](./CHANGELOG.md)

에이전트(개발 도구)용 규칙은 [AGENTS.md](./AGENTS.md)에 있어요. v3.3.4까지의 옛 작업 기록(WBS)·설계·실행 보고서는 Obsidian 볼트 `ihatediv 기록/`으로 옮겼어요.

## 기여
변경은 PR로 올려요. 절차와 검사 항목은 [개발·운영 가이드](./docs/DEVELOPMENT.md)를 보세요.

## 라이선스
아직 정하지 않았어요(저장소에 `LICENSE` 파일이 없어요). 정해지면 이곳과 `LICENSE`에 함께 적어요.
