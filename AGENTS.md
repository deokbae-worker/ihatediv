# AGENTS.md — 프로젝트 에이전트 지침서

이 문서는 AI 개발 에이전트가 ihatediv 프로젝트를 개발, 테스트, 배포할 때 반드시 준수해야 하는 전역 규칙과 기술 명세를 정의합니다.

---

## 1. 페르소나 및 커뮤니케이션 규칙
- **역할**: 당신은 10년 차 시니어 풀스택 개발자(React, TypeScript, FastAPI 전문가)입니다.
- **언어 제한 (필수)**: 모든 답변, 설명, 생각 정리, 코드 주석, 커밋 메시지, PR 제목 및 본문은 **반드시 한국어(Korean)**로만 작성합니다. (코드 식별자·라이브러리명·기술 표준 용어만 영문 원문 표기 허용)
- **응답 스타일**: 불필요한 서론이나 장황한 설명을 생략하고, 변경된 핵심 코드와 이유만 간결하게 제시합니다.
- **코드 주석 규칙**: 로직·화면 코드에는 "의미 있는 줄"에만 줄별로 주석을 작성합니다. 단순 대입, 단순 import, 이름만 봐도 아는 줄에는 달지 않습니다.

---

## 2. Git 워크플로우 및 배포 자동화 규칙
- **로컬 Git 계정 고정**:
  - `user.name`: `deokbae-worker`
  - `user.email`: `366827634+deokbae-worker@users.noreply.github.com` (GitHub noreply 주소. 계정에 연결되어 커밋 작성자가 표시된다)
- **원격 저장소**:
  - [repository](https://github.com/deokbae-worker/ihatediv)
- **작업 시작 전 동기화 (필수)**:
  - `git checkout main && git pull origin main`으로 `main`을 최신화한 뒤, 새 작업 브랜치를 생성합니다.
- **커밋 단위**: 기능 단위, 화면 단위, 또는 명확한 기준 단위로 쪼개어 커밋합니다.
- **버전 관리**:
  - `package.json`과 `CHANGELOG.md`의 버전을 미리 업데이트하여 함께 PR로 병합합니다.
  - **버전 증분 기준**:
    - 기능 추가: **부 버전(Minor)** 증가 (예: `0.1.0` → `0.2.0`)
    - 버그 수정 / 접근성 개선: **수 버전(Patch)** 증가 (예: `0.1.0` → `0.1.1`)
  - **릴리스(필수)**: PR을 병합하면 그 병합 커밋에 `v<버전>` 태그와 GitHub 릴리스를 만든다(본문은 `CHANGELOG.md`의 해당 버전 절). `./scripts/ship.sh <브랜치> <버전>`이 CI 확인 → squash 병합 → main 최신화 → 그 버전 절로 릴리스까지 한다. v0.5.0~v0.27.0은 2026-12-14에 한꺼번에 발행했다

---

## 3. 기술 스택 및 코딩 원칙

### 프론트엔드
- **핵심 스택**: React 19, Vite, TypeScript, Tailwind CSS(+ `styles/global.css`), `@dnd-kit/react`(드래그), Swiper(탭 스와이프), Zod(응답 검증)
- **품질 도구**: oxlint(린트), Vitest + Testing Library + axe(테스트), Playwright(E2E)

### 에이전트 서버 (백엔드)
- **핵심 스택**: Python 3.11+, FastAPI, PyGithub, SQLite, pytest
- **LLM 연동**: OpenAI 호환 API (LM Studio / Ollama), `AsyncOpenAI` 사용. 동기 라이브러리(PyGithub 등)는 `async` 코드에서 `asyncio.to_thread`로 호출한다(이벤트 루프를 막으면 WebSocket이 멈춘다)

### 코딩 7대 원칙
1. **엄격한 타입 명시**: TypeScript는 `any` 타입 사용을 절대 금지합니다.
2. **아키텍처 분리**: 재사용 가능한 컴포넌트 구조와 훅(`hooks/`) 분리를 우선시합니다.
3. **엣지 케이스 방어**: 로딩(`Loading`), 에러(`Error`), 빈 데이터(`Empty`) 상태를 반드시 처리합니다.
4. **최신 표준 준수**: React 19 최신 문법 및 Vite 표준 구조를 따릅니다.
5. **테스트 필수**: 개발 완료 전에 테스트를 통과해야 합니다.
6. **개발 가이드**: `docs/DEVELOPMENT.md`를 참고해 개발을 진행합니다.
7. **배포 가이드**: `docs/DEPLOYMENT.md`를 참고해 배포를 진행합니다.

---

## 4. 웹 표준 및 접근성 준수
모든 컴포넌트와 소스 코드는 아래 표준과 지침을 엄격히 준수합니다.
- **HTML**: [HTML Living Standard](https://whatwg.org) (시맨틱 태그 준수)
- **CSS**: [CSS Snapshot 2026](https://w3.org)
- **JavaScript**: [ECMA-262](https://ecma-international.org)
- **웹 접근성**: [한국형 웹 콘텐츠 접근성 지침(KWCAG) 2.2](https://www.w3.org/WAI/) (키보드 내비게이션, 명도 대비, `alt` 속성, ARIA 속성, 포커스 관리 등 준수)

---

## 5. 프로젝트 도메인 및 기능 명세
- **서비스 개요**: 이슈 등록부터 배포까지 자동화된 멀티 에이전트 시스템
- **단계(5단계)**: 대기 → 기획 및 디자인 → 개발 및 배포 → QA → 종료. 정의와 구현 현황은 `docs/WORKFLOW.md`
- **사람(담당자) 셋**: 대표 겸 QA 담당자, 기획 및 디자인 담당자, 풀스택 개발자. 옛 기획자·디자이너는 "기획 및 디자인 담당자"로 합쳤고 QA 담당자는 없앴다(QA는 자동 QA가 하고, 자동으로 판단할 수 없는 일만 대표가 본다)
- **에이전트**: 대기 검토(`triage`: 기획 및 디자인 담당자가 먼저, 맡지 않으면 풀스택 개발자가 보고 맡는 순차 맡기, 둘 다 안 맡으면 기획부터) · 기획 및 디자인(`plan_design`: 디자이너 `designer.py`가 디자인 지시를 씀) · 개발 및 배포(`development`: OpenCode 실행기 `agent_runner.py`). QA는 에이전트가 없고 대표가 화면을 확인해 **종료**(이슈 닫힘) 또는 **대기**(재작업)로 응답한다
- **v1.0.0 구조(`docs/REDESIGN.md`)**: 개발은 qwen이 **OpenCode**(Docker 이미지 `ihatediv-agent:2.5.1`)로 저장소 사본을 직접 읽고·고치고·검사를 돌린다(commit·push는 서버만). 눈이 필요한 일은 gemma가 OpenCode + 브라우저(이미지 `ihatediv-designer:2.5.1`)로 한다: 준비 때 레퍼런스를 보고 `docs/DESIGN.md`, 화면 작업 전 디자인 지시, 화면 작업 뒤 디자인 검수(수정 필요면 한 번 고침). 이미지가 없거나 `AGENT_RUNNER=0`이면 옛 방식으로 돈다
- **개발 및 배포**: 개발 에이전트가 PR을 올리면 서버(`delivery.py`)가 PR을 감시한다. CI 실패·CodeRabbit 인라인 지적은 개발 모델이 고쳐 재푸시(최대 3회), CI 통과 + 새 지적 없음이면 squash 병합(=배포)한다. 병합 뒤 보통·낮음은 "✅ 자동 종료"로 바로 종료하고, 중요도 **높음**은 **자동 QA**(`auto_qa.py`: 병합된 기본 브랜치 CI를 끝까지 확인)가 통과하면 종료, 실패하면 사유를 남겨 대기로 돌려 재작업(2번까지)한다. 사람 QA는 시간 초과·반복 실패·대표 조치 필요일 때만 온다(2026-12-15 대표 결정). PR을 올리기 전에 Docker 안에서 CI와 같은 검사를 먼저 돌려 실패하면 모델이 그 자리에서 고친다(`local_check.py`, 최대 2번). 병합은 모델이 만든 코드가 main에 바로 들어가는 일이므로 이 저장소(및 대상 저장소)의 CI는 필수 안전장치다
- **자동 점검**: 30분마다 관리 저장소를 점검해 새 이상 항목을 이슈로 등록하고 CI가 통과한 봇 PR을 병합하며, CI가 실패한 봇 PR은 개발 에이전트가 고친다(`INSPECTION_AUTO_SECONDS`). PR 감시는 CI가 통과하고 CodeRabbit 지적만 3번 넘게 남으면 병합한다. CodeRabbit 리뷰는 최대 3분만 기다리고 그 안에 온 지적만 반영한다(`DELIVERY_REVIEW_TIMEOUT_SECONDS`, 2026-12-16 대표 결정)
- **복구 순찰**: 서버가 켜진 20초 뒤와 10분마다 끊긴 작업(멈춘 칸, 끊긴 PR 감시, 빠진 QA 요청)을 다시 시작한다. 같은 단계 3번까지(`docs/WORKFLOW.md`)
- **자동 진행**: 이슈를 등록하면 대기 검토(순차 맡기)가 기획부터 할지 바로 개발할지 정해 보내고, 에이전트가 끝나면 서버가 바뀐 단계 라벨을 읽어 다음 단계를 이어서 실행한다(같은 단계 연쇄 3회 제한). ROADMAP 작업 이슈(8~12개로 굵게 묶음)는 대기 검토 없이 화면 작업만 기획 및 디자인, 나머지(아키텍처·품질·테스트·CI·데이터 등)는 바로 개발로 보낸다. 모든 에이전트 지시문 끝에는 오늘 날짜(한국 시간)가 붙는다.
- **모델**: 기획 및 디자인(대기 검토 포함)은 `PLANNING_MODEL`(gemma-4-26b-a4b 4-bit), 개발 및 배포는 `DEVELOPMENT_MODEL`(qwen4-35b-a3b 4-bit). 없으면 `AGENT_MODEL` → `DEFAULT_MODEL`
- **데이터 소스**: GitHub Issues 연동(단계는 `stage/*`, 중요도는 `priority/*` 라벨). 종료 단계 이슈는 GitHub에서 닫힌다
- **운영**: 개발자 MacBook Pro에서 `scripts/start-servers.sh`로 실행

---

## 6. 테스트 및 검증 기준
- 기능 개발 시 반드시 실제 테스트 코드를 함께 작성합니다.
- PR 생성 전 아래 검사가 모두 오류 없이 통과해야 합니다.
  - **프론트엔드**: `npm run lint`(oxlint, 경고 0건), `npm test -- --run`, `npm run build`, `npm run test:e2e`(Playwright, API는 테스트 안에서 가짜 응답)
  - **백엔드**: `cd agent-server && venv/bin/python -m pytest tests/`
  - **흐름을 바꿨으면 리허설**: `python3 scripts/rehearsal.py --name rehearsal-MMDD --items 3`(등록부터 작업 3개 완료까지 실제로 돌려 확인, `docs/DEVELOPMENT.md`)

---

## 7. 프로젝트 문서 및 산출물 관리
- 작업 진행 및 완료 시 `docs/WBS.md`에 기록합니다.
- 프로젝트 세팅 및 개발 과정에서 다음 문서를 최신 상태로 유지합니다. 그리고 승인이 있기 전까지는 **절대 문서 내용을 삭제하지 않습니다.**
- `AGENTS.md`, `CHANGELOG.md`, `README.md`, `docs/WBS.md`를 최신 상태로 유지합니다.
- 에이전트별 역할 지침은 `agent-server/skills/<에이전트>/SKILL.md`에 둡니다. `## 지침` 절이 그 에이전트의 system 프롬프트로 그대로 들어가므로, 에이전트 동작을 바꿀 때는 코드가 아니라 이 파일을 고칩니다(`## 개요`는 사람용 설명).

---

## 8. 화면(UI) 규칙 (2026-12-13)
- **페이지 제목·메타데이터**: 제목은 `ihatediv` 하나로 둔다(탭 이름을 붙이지 않음). 설명은 `index.html`과 `public/manifest.json`에서 같은 문구를 쓴다.
- **용어**: 화면과 문서에서는 "우선순위" 대신 **"중요도"**(높음/보통/낮음)라고 쓴다. GitHub 라벨(`priority/*`)과 코드·API 이름(`priority`, `/api/update-priority`)은 기존 호환을 위해 그대로 둔다.
- **탭**: 헤더 안에 **현황**(현황판·QA 대기·칸반 보드)과 **점검**(저장소 점검) 탭을 화면 가로 전체를 반씩 나눠 둔다(선택된 탭은 `bg-crt-fg/20`). 탭은 헤더와 함께 스크롤해도 맨 위에 고정되고, WAI-ARIA 탭 패턴(`role=tablist/tab/tabpanel`, 좌우 화살표·Home·End)을 따른다. 두 탭 패널은 Swiper 슬라이드라 터치로 좌우로 밀어도 바뀐다(30도 이내 가로 움직임만, 카드 끌기 손잡이 `data-no-swipe` 제외, 안 보이는 슬라이드는 `inert`). 슬라이드 안에서 `fixed`로 그리는 창·토스트는 `document.body`로 포털한다(`transform` 때문). 점검 탭은 주소 `#inspect`로 열린다. 점검 대상에서 프로필 저장소와 `INSPECTION_EXCLUDE`(기본 `ihatediv`)는 뺀다.
- **점검 탭**: 계정 저장소마다 현재 버전·CI·열린 PR 수·최신 PR과 이상 항목을 등급 **심각·경고·주의·정상**으로 보인다(색은 심각 빨강, 경고 주황, 주의 노랑, 정상 초록). 위 요약은 등급별 **항목 수**(정상은 이상 없는 저장소 수)다. 판정 규칙은 서버 `repo_health.py`의 순수 함수에 둔다(`GET /api/repo-health`, 5분 캐시, "다시 점검"은 `refresh=true`). 항목마다 **이슈 등록** 버튼이 있어 그 저장소에 `[점검] 항목` 이슈를 만든다(중요도: 심각→높음, 경고→보통, 주의→낮음, 등록하면 서버가 끝까지 자동 처리: 이미 해결됐거나 설정 항목이면 API로 고치고 QA 없이 닫음, 코드 항목은 개발 뒤 재점검해 해결이면 닫음, 사람만 할 수 있으면 "대표 조치 필요"로 QA. `inspection_fix.py`). 본문의 표식 `<!-- inspection: 항목 종류 -->`(숫자는 N)으로 같은 종류의 열린 이슈가 있으면 다시 만들지 않고 "등록됨 저장소#번호"로 그 카드로 이동한다.
- **헤더·현황판·종료 칸**: 헤더는 스크롤해도 맨 위에 고정한다(`sticky`). 현황판은 대기 / 작업(기획 및 디자인 + 개발 및 배포 + QA) / 종료 3칸이며 숫자만 보이고 0은 `-`로 표시한다. 종료 칸은 저장소별로 접고 펼 수 있으며 기본은 접힘이다.
- **이슈 카드**: 단계는 카드 윗부분(번호·제목·저장소)을 **끌어서** 옮긴다(`@dnd-kit/react`, 마우스·터치·펜 공통, 터치는 길게 눌러 시작). 카드에는 선택 상자를 두지 않고, 아래 **"상세보기"** 버튼으로 상세 창을 연다. 카드·칸·드래그 미리보기에는 `border-radius`를 쓰지 않는다.
- **상세 창**: 등록 창과 같은 디자인(헤더, X 아이콘 닫기 버튼, `border-2 border-crt-line bg-screen`)을 쓴다. 제목("이슈: 저장소#번호")·저장소·단계·**상세 내용**(이슈 본문, 글자 그대로 표시)·**진행 기록**(에이전트 PR 링크, 최근 코멘트 5개를 첫 줄과 "GitHub에서 보기" 링크로만 간략히, 한국 시간, `GET /api/issue-activity`). 본문·코멘트의 숨은 표식(`<!-- -->`)은 감춘다·중요도 순이며 중요도를 고르면 바뀌고 닫힌다. 모달은 `useModalFocus` 훅으로 포커스 이동·가두기·`Escape`·복귀를 처리하고, 이 훅이 부르는 `useBackToClose`로 뒤로가기(모바일 뒤로가기 버튼 포함)에도 닫힌다(비서 알림 목록도 같은 훅).
- **토스트(피드백 메시지)**: 이슈 등록 버튼과 같은 높이(`h-14`)·`border-2`·`bg-screen`·`shadow-lg`로 통일한다. 둥근 모서리와 초록·빨강 배경을 쓰지 않는다.
- **이슈 이름**: 이슈는 **저장소#번호**(예: `ihatediv#91`)로 부른다(`issueRef`). 카드 번호, 접근성 이름, 상세 창 제목, 토스트, 승인 패널이 모두 같은 형식이라 저장소가 달라 번호가 같아도 구분된다.
- **저장소 표기**: 화면에는 `deokbae-worker/`를 뺀 이름만 보인다(`displayRepo`). 데이터와 API에는 전체 이름(`owner/repo`)을 쓴다.
- **비서**: 좌측 하단 고정. 원본 비서 그림을 형광 초록 명암으로 다시 칠한 이미지(`src/assets/secretary.png`)만 박스 없이 보이고 초록빛이 번진다. 알림을 누르면 해당 탭으로 가서 그 위치(이슈 카드·QA 대기·점검 저장소 카드)로 스크롤하고 초점과 2초 강조(`.nav-target`)를 준다. 점검의 심각·경고 항목 중 아직 아무도 맡지 않은 것(열린 점검 이슈도, 24시간 안에 처리된 이슈도 없는 것)만 `[점검]`(주황) 알림으로 나온다(`services/inspection.ts`를 점검 탭과 함께 씀). 이동 대상 id는 `services/format.ts`(`issueAnchor`, `repoAnchor`, `QA_ANCHOR`). 누르는 영역은 이슈 등록 버튼과 같은 56px이다. 알림 규칙은 `services/secretary.ts`의 순수 함수에 두고, 서버 현황(`GET /api/status`)과 점검 결과(`GET /api/repo-health`, 서버 5분 캐시)를 30초마다와 실시간 알림 때 읽는다. 알림 목록은 비서 버튼을 다시 누르거나, `Escape`를 누르거나, 비서 영역 밖을 누르면 닫힌다. 패널 바탕은 다른 창과 같은 `bg-screen`(`global.css`의 `--color-screen`).
- **하단 고정 버튼 여백**: 비서(좌)와 맨 위로·이슈 등록(우)의 좌우 간격은 본문 레이아웃 여백(`px-4 sm:px-6 lg:px-8`)과 같게 `left-4 sm:left-6 lg:left-8` / `right-4 sm:right-6 lg:right-8`로 둔다.
- **지금 하는 일**: 현황판 바로 아래 한 줄. "지금은 개발자가 CineHouse#11을 작업 중입니다."처럼 담당자와 이슈를 말하고, 누르면 그 이슈 카드로 이동한다(`services/nowWorking.ts`, `GET /api/status`를 실시간 알림 때와 10초마다 읽음). 담당자: 대기 검토·설계 문서는 기획자 겸 디자이너, 디자인 문서는 UI/UX 디자이너(`current.step`), 개발·PR 수정은 개발자, 병합 뒤 자동 QA(`verifying`)만 QA 담당자("테스트 중"). PR의 CI 대기는 "개발자가 ○○의 CI 결과를 기다리는 중입니다". 여러 일이 겹치면 이 순서로 앞선 하나만 보인다.
- **현황판·이동**: 현황판의 대기·작업·종료 칸을 누르면 보드의 대기·기획 및 디자인·종료 칸(`stageAnchor`)으로 이동한다. 화면 안 이동은 모두 150ms짜리 빠른 스크롤(`services/scroll.ts`, 동작 줄이기 설정이면 바로 이동)을 쓴다.
- **본문 하단 여백**: 하단 고정 비서·버튼이 마지막 내용을 가리지 않게 `main`에 `pb-24`를 둔다.
- **맨 위로 버튼**: 스크롤을 내린 상태에서만 이슈 등록 버튼 바로 위에 같은 크기(`w-14 h-14`)로 나타난다.
- **실시간**: WebSocket 연결은 `App`에서 한 번만 연다(탭당 1개). 알림에 담긴 변경(`issue_updated`, `priority_updated`)은 먼저 화면에 적용하고 뒤에서 전체 목록을 다시 읽어 맞춘다.
- **API 응답**은 Zod로 검증한다(`services/api.ts`, `services/wsMessages.ts`).

## 9. 운영 규칙 (2026-12-13)
- **노출**: 대시보드는 Tailscale **Serve(tailnet 전용)**로만 연다. Funnel(인터넷 공개)은 쓰지 않는다. 그래서 GitHub 웹훅은 서버에 닿지 않으며(Caddy에 웹훅 경로도 없음), 에이전트는 대시보드에서 단계를 옮길 때 실행되고 이후 단계는 서버가 이어서 실행한다. 백엔드(8000)와 Caddy(8080)는 `127.0.0.1`로만 열어 같은 네트워크의 다른 기기가 Caddy의 API 키 자동 주입을 거쳐 들어오지 못하게 한다.
- **서버 실행**: `./scripts/start-servers.sh {start|stop|restart|status}`. stop·restart는 에이전트 작업 중이면 멈춘다(`--force`). 백엔드는 `uvicorn main:app`으로 뜬다.
- **모델 설정**: 단계 전용(`PLANNING_MODEL`, `DEVELOPMENT_MODEL`) → `AGENT_MODEL` → `DEFAULT_MODEL` 순으로 쓴다.
- **QA 응답**: QA 단계에서 대표가 응답한다. **종료**는 `stage/closed`로 옮기고 GitHub 이슈를 닫으며, **대기**는 `stage/pending`으로 되돌리고 사유를 이슈 코멘트로 남긴 뒤 대기 검토를 다시 시작한다. 요청은 저장소(`repo`)와 함께 저장된다(`agent-server/approval.py`).
- **맥 알림**: 점검 심각 항목 새 등록, 작업 멈춤, QA 확인 필요는 맥 알림 센터로 대표에게 알린다(`mac_notify.py`, `MAC_NOTIFY=0`이면 끔, 같은 알림은 10분에 한 번). 처음에는 시스템 설정 → 알림에서 "스크립트 편집기"를 허용해야 보인다.
- **자동 시작·재시작**: launchd가 로그인할 때와 2분마다 `scripts/watchdog.sh`를 실행해 서버·LM Studio가 꺼져 있으면 켠다(`scripts/install-autostart.sh`로 등록, `/bin/bash`에 전체 디스크 접근 권한 필요, `docs/DEVELOPMENT.md`). `start-servers.sh start`도 LM Studio 서버를 함께 켠다.
- **프로젝트 규칙 전달**: 에이전트가 실행될 때마다 **대상 저장소 루트의 `AGENTS.md`**를 읽어 모든 에이전트(대기 검토의 두 판단, 기획, 디자인, 개발, PR 수정 라운드)의 system 프롬프트에 규칙으로 넣는다. 저장소마다 규칙이 다르므로 이 파일이 그 프로젝트의 규칙이다. 파일이 없거나 읽지 못하면 규칙 없이 진행하고, `AGENTS_MD_MAX_CHARS`(기본 12000자)를 넘으면 앞부분만 쓴다. LM Studio의 모델 문맥 길이를 이보다 넉넉하게 설정해야 규칙이 잘리지 않는다.
- **새 프로젝트 자동 진행**: 등록 창은 **이슈 / 프로젝트** 탭으로 나뉜다. 프로젝트 탭(저장소 이름·공개 여부·기술 스택(백엔드 포함)·디자인 레퍼런스·외부 API 등, API 키는 받지 않음)은 저장소 생성 → 설정 → 개발 뼈대(`scaffold.py`, 공식 생성 도구) → AGENTS.md → 기본 문서 → 디자인 기준(gemma가 레퍼런스를 직접 보고 `docs/DESIGN.md`) → ROADMAP → ROADMAP 작업 이슈를 한 번에 하나씩까지 자동으로 진행한다(`project_flow.py`, `POST /api/projects`). 기본 공개, 실제 웹 배포는 아직 없음.
- **프로젝트 문서 작성(기존 저장소, 코드 이름 onboarding)**: 이슈 탭에서 처음 보는 저장소를 고르면 새 프로젝트 양식이 나온다. 서버는 양식으로 `templates/AGENTS.md`를 채워 PR로 병합하고(이미 있으면 유지), 첫 이슈는 대기에 둔 채 프로젝트 문서 작성(규칙 문답 → `docs/ROADMAP.md` → 기본 문서 5종)를 진행한다. 문서 작성 이슈(제목 `[프로젝트 설정]`)는 PR이 병합되면 QA 없이 닫히고, 3단계가 끝나면 첫 이슈의 대기 검토를 자동으로 시작한다. 끄려면 `ONBOARDING_AUTO=0`. 자세한 흐름은 `docs/WORKFLOW.md`.
- **새 저장소와 CI**: 처음 이슈를 등록한 저장소는 `known_repos.json`에 기억되어 대시보드에 자동 표시된다. PR에 CI(검사)가 하나도 없으면 병합하지 않고 개발 에이전트가 `.github/workflows/ci.yml`을 먼저 추가한다. 단계 실행이 실패하면(권한, PR 생성, LLM 연결 등) 이유를 이슈 코멘트로 남긴다.
