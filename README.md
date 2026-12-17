# ihatediv
![대시보드](docs/images/dashboard.png)
이슈 등록부터 개발·배포, 저장소 점검까지 로컬 LLM 에이전트가 이어서 처리하는 멀티 에이전트 대시보드

## 한눈에 보기
GitHub 이슈 하나를 등록하면, 맥에서 도는 로컬 모델이 그 이슈를 코드로 만들어 병합까지 끝내 주는 자동 개발 대시보드다. 사람은 일을 맡기고 결과만 확인하며, 그 사이의 구현·검사·PR·리뷰 반영·병합은 서버와 모델이 이어서 처리한다. 한 줄로: **대표는 할 일을 적고, qwen 하나가 레퍼런스를 보고 만들고, 서버가 검사와 병합을 지켜 주는 1인 개발팀.**

**누가 일하나**
- **대표(사람)**: 이슈를 등록하고, 자동으로 판단할 수 없는 일만 QA에서 "종료" 또는 "다시 해(대기)"로 답한다
- **풀스택 개발자(qwen4 35B A3B 하나)**: 코드를 쓰는 유일한 모델. 예전에는 디자인을 보는 모델(gemma)과 코드를 쓰는 모델(qwen)을 번갈아 올렸지만, 이제 qwen이 이미지를 볼 수 있어 혼자 다 한다. LM Studio에서 문맥 131072, preset `Qwen4 35B A3B`로 고정하고, 서버는 매번 그 설정인지 확인한 뒤에 쓴다

**이슈가 지나가는 길**
1. **대기**: 등록하는 순간 바로 개발로 넘어간다. 대표가 일부러 대기로 옮긴 카드만 보류된다
2. **개발**: qwen이 Docker 안에서 저장소 사본을 직접 읽고·고치고·검사(lint·타입·테스트·빌드)를 돌려 통과시킨다. 화면 작업이면 디자인 레퍼런스 사이트를 브라우저로 열어 전체 레이아웃을 캡처하고 구조를 분석한 뒤 구현한다. 검사를 통과하면 PR을 올린다
3. **배포**: 서버가 PR을 지켜본다. CI가 실패하거나 CodeRabbit이 중요한 지적을 하면 qwen이 고쳐 다시 올리고(최대 3번), 통과하면 병합하고 릴리스까지 만든다
4. **QA**: 대부분은 거치지 않는다. 보통·낮음은 병합으로 끝나고, 높음은 병합된 코드의 CI를 한 번 더 확인한다. 그래도 판단이 안 서는 것만 대표에게 올라온다
5. **종료**: 이슈가 닫히고 저장소별로 모인다

**여러 이슈가 쌓이면**: 개발은 한 번에 하나씩, **중요도가 높은 것부터**(높음 → 보통 → 낮음, 같은 중요도는 들어온 순서) 한다. **중요도 높음(점검의 심각)은 줄 맨 앞에 서서** 진행 중인 개발이 끝나면 가장 먼저 시작한다(진행 중인 개발을 도중에 멈추지는 않는다). 같은 저장소의 다음 개발은 앞 PR이 병합된 뒤 최신 main에서 시작한다. 점검 등급은 심각 = 높음, 경고 = 보통, 주의 = 낮음으로 등록된다. 앞 이슈가 배포(CI 대기)로 넘어가면 다음 이슈 개발이 시작되므로 "개발 하나 + 배포 여러 개"가 함께 돌 수 있다. 작업 하나에 20~50분이 걸리므로 많이 쌓으면 뒤 이슈는 몇 시간 뒤에 시작된다. 자세히는 [WORKFLOW.md](docs/WORKFLOW.md#여러-이슈가-쌓이면)

**새 프로젝트도 한 번에**: 저장소 이름·기술 스택·디자인 레퍼런스·기능 목록만 적으면 서버가 저장소 생성 → 개발 뼈대·CI → 규칙 문서(`AGENTS.md`) → qwen이 레퍼런스를 분석한 디자인 기준(`DESIGN.md`) → 화면 하나 크기의 작업 6~8개로 나눈 계획(ROADMAP)까지 만들고, 그중 **MVP 작업(Phase 0·1)만** 하나씩 개발 → 배포로 끝낸다. MVP가 끝나면 멈추고, 대표가 화면을 확인해 방향을 정한 뒤 고도화(Phase 2 이후)를 시작한다.

**사람이 없어도 도는 것**: 10분마다 끊긴 작업을 다시 잇는 복구 순찰, 30분마다 관리 중인 저장소의 상태(CI·보안 경고·릴리스)를 점검해 문제를 이슈로 올리고 고치는 자동 점검, 화면 왼쪽 아래에서 지금 봐야 할 것을 알려 주는 비서.

## 목차
- [한눈에 보기](#한눈에-보기)
- [주요 기능](#주요-기능)
- [기술 스택](#기술-스택)
- [프로젝트 구조](#프로젝트-구조)
- [개발 환경 설정](#개발-환경-설정)
- [관련 문서](#관련-문서)

## 주요 기능
- **5단계 칸반 보드**: 대기 → 개발 → 배포 → QA → 종료. 등록하면 바로 개발이 시작되고, PR을 올리면 배포(CI·리뷰 반영·병합·릴리스)로 이어진다. 카드를 끌어 옮기면 그 단계가 실행된다
- **모델 하나**: qwen4-35b-a3b 하나가 개발과 디자인 레퍼런스 분석을 모두 한다. 화면 작업에서는 레퍼런스 URL을 직접 열어 전체 레이아웃을 캡처하고 구조를 분석한 뒤 구현한다(LM Studio preset `Qwen4 35B A3B` 고정)
- **자동 개발·배포**: 개발 에이전트가 PR을 올리면 서버가 CI·CodeRabbit 지적을 고쳐(최대 3회) 통과하면 squash 병합한다
- **자동 QA**: 보통·낮음은 병합으로, 높음은 병합된 기본 브랜치 CI 확인(자동 QA)으로 종료한다. 자동으로 판단할 수 없는 일만 QA 대기 패널에서 대표가 종료 또는 대기(재작업)로 응답
- **스스로 복구**: 복구 순찰이 재시작·장애로 끊긴 작업과 PR 감시를 10분마다 다시 시작한다
- **새 프로젝트 한 번에**: 등록 창의 프로젝트 탭에서 저장소 이름·기술 스택(백엔드 포함)·디자인 레퍼런스·외부 API를 넣으면 저장소 생성 → 개발 뼈대(공식 생성 도구 + CI) → AGENTS.md → ROADMAP·기본 문서 → ROADMAP 작업을 하나씩 개발·배포까지 자동으로 진행한다
- **점검 탭**: 계정의 저장소마다 현재 버전·열린 PR·최신 PR과 이상(CI 실패·CI 없음·의존성 보안 경고·릴리스 누락·오래된 PR)을 심각·경고·주의·정상으로 보여 주고, 30분마다 새 항목을 스스로 이슈로 등록해 끝까지 처리한다(설정은 GitHub API로 직접, 의존성 보안은 Dependabot 보안 업데이트, CI가 통과한 봇 PR은 병합, 실패한 봇 PR은 개발 에이전트가 수정)
- **비서**: 좌측 하단에서 이상(서버·LM Studio·연결), 긴급(QA 대기, 중요도 높음), 병목(오래 실행, 멈춘 이슈)을 알린다
- **실시간 갱신**: WebSocket 알림과 브라우저에 보관한 목록으로 화면을 바로 보여 준다

## 기술 스택
- **프론트엔드:** React 19, Vite, TypeScript, Tailwind CSS, `@dnd-kit/react`, Zod
- **에이전트 서버:** Python 3.11+, FastAPI, PyGithub, SQLite
- **LLM:** LM Studio / Ollama (OpenAI 호환, 모델 `DEVELOPMENT_MODEL` 하나: qwen4-35b-a3b, 문맥 131072, preset `Qwen4 35B A3B`)
- **테스트:** Vitest, Testing Library, axe, Playwright, pytest
- **배포:** GitHub Actions(CI), Caddy + Tailscale Serve(tailnet 전용)

## 프로젝트 구조
```
frontend/                  React 대시보드
├─ src/components/         StageBoard, RepoHealthPanel(점검), IssueModal(+NewProjectFields), IssueDetailModal, ApprovalPanel(QA 대기), AgentSummary(현황판), Secretary(비서), ConnectionStatus
├─ src/hooks/              useWebSocket, useModalFocus
├─ src/services/           api(Zod 검증·목록 보관), secretary(알림 규칙), stages(단계 이름), projectForm(양식 목록), wsMessages, format
├─ src/__tests__/          Vitest + Testing Library (+ axe)
├─ e2e/                    Playwright
└─ public/                 글꼴, 담당자 이미지, 아이콘, 매니페스트

agent-server/              FastAPI 에이전트 오케스트레이터
├─ main.py                 앱 생성·시작/종료, 라우터 연결
├─ common.py               공용 설정(저장소 목록·에이전트 시작·상수)
├─ routers/                issues(이슈·새 프로젝트), approvals(QA 응답), inspection(저장소 점검), system(헬스·비서 현황·WebSocket), github_webhook
├─ repo_health.py          저장소 점검 판정 규칙(심각·경고·주의·정상)
├─ orchestrator.py         단계→에이전트 매핑, 작업 큐, 연쇄 실행 (+ recovery.py 복구 순찰, after_merge.py 병합 뒤 처리, task_types.py)
├─ delivery.py             PR 감시(CI·리뷰 반영·병합)
├─ auto_qa.py              자동 QA(병합 뒤 기본 브랜치 CI 확인)
├─ inspection_fix.py       점검 이슈 자동 처리(재점검·API 조치·봇 PR 정리)
├─ project_flow.py         새 프로젝트 자동 진행(설정·뼈대·문서·ROADMAP 작업 이슈)
├─ scaffold.py             개발 뼈대(공식 생성 도구 + CI + dependabot.yml + .coderabbit.yaml)
├─ project_docs.py         새 프로젝트 기본 문서 5종(서버가 템플릿으로)
├─ onboarding.py, project_setup.py  프로젝트 문서 작성 이슈([프로젝트 설정]), 양식 → AGENTS.md
├─ agent_runner.py         OpenCode 실행기(Docker 안, 화면 작업은 브라우저 이미지, docs/REDESIGN.md)
├─ designer.py             디자인 기준(DESIGN.md) 작성: qwen이 브라우저로 레퍼런스를 캡처·분석
├─ agents/                 development, onboarding_qna
├─ skills/                 에이전트별 역할 지침 SKILL.md (system 프롬프트로 사용)
├─ git_client/, llm/       GitHub·LLM 클라이언트
└─ tests/                  pytest

scripts/                   setup.sh, start-servers.sh(start·stop·restart·status), watchdog.sh·install-autostart.sh(자동 시작·재시작), ship.sh(병합·릴리스), Caddyfile
templates/                 AGENTS.md(10년 차 시니어 지침)·ROADMAP·기본 문서 틀
docs/                      설계·운영 문서
```

## 개발 환경 설정
```bash
# Node.js 24 이상, Python 3.11 이상, LM Studio(또는 Ollama)가 있어야 합니다
# agent-server/.env 에 GITHUB_TOKEN, IHATEDIV_API_KEY, 모델 이름을 적습니다 (자세히는 docs/GUIDE.md)

# 처음 설정부터 서버 시작까지 한 번에 (에이전트가 작업 중일 때는 실행하지 마세요)
./scripts/setup.sh

# 서버 켜기·끄기·상태 (백엔드 + 프론트엔드 빌드 + Caddy + Tailscale Serve)
./scripts/start-servers.sh start

# 검사
cd agent-server && venv/bin/python -m pytest tests/
cd frontend && npm run lint && npm test -- --run && npm run build && npm run test:e2e
```

## 관련 문서
- [운영 안내 (GUIDE.md)](./docs/GUIDE.md): 아키텍처, 환경 변수, 단계별 워크플로우, 새 프로젝트 시작, 화면 사용법
- [워크플로우 (WORKFLOW.md)](./docs/WORKFLOW.md)
- [작업 기록 (WBS.md)](./docs/WBS.md)
- [개발 가이드 (DEVELOPMENT.md)](./docs/DEVELOPMENT.md)
- [배포 가이드 (DEPLOYMENT.md)](./docs/DEPLOYMENT.md)
- [API (API.md)](./docs/API.md)
