# ihatediv 프로젝트 검수 보고서

- 검수일: 2026-12-13
- 기준 커밋: `a2cc020` (main, origin/main과 동일)
- 범위: `agent-server/`(FastAPI), `frontend/`(React), `scripts/`(Caddy·기동 스크립트), 테스트
- 방법: 소스 전체 정독과 정적 분석, 백엔드 테스트·프론트엔드 린트·빌드·테스트 실행, `logs/backend.log` 확인
- 한계: 검수 시점에 서버(8000·8080)가 꺼져 있어 실제 WebSocket 연결과 API 호출은 재현하지 못했다. 아래 항목은 코드와 로그로 확인한 것이며, "확인 방법"에 재현 절차를 적었다.

## 0. 요약

| 항목 | 결과 |
|---|---|
| 백엔드 테스트 | 59개 통과 |
| 프론트엔드 린트 | 경고 2건 (`set-state-in-effect`), 오류 없음 |
| 프론트엔드 빌드 | 통과 |
| 프론트엔드 테스트 | 16개 통과 |

테스트가 모두 통과하는데도 사용자가 겪는 두 문제(실시간 통신, 우선순위 변경)가 재현된다. 테스트가 실제 결함이 있는 경로를 검사하지 않기 때문이다(9장).

**실시간 통신 불가의 원인은 하나가 아니라 여러 개가 겹쳐 있다.** 가장 큰 것은 이벤트 루프 블로킹(1.1)이고, 연결 폭증(1.2), 재연결 폭주(1.3), 기동 스크립트 결함(1.4)이 더해진다.

**우선순위 변경 불가의 원인은 기능이 구현되지 않은 것이다.** 변경 API, 변경 UI, 생성 시 라벨 저장이 모두 없다(2장).

---

## 1. 실시간 통신 문제

### 1.1 [치명] 동기 호출이 이벤트 루프를 막는다
`async def` 핸들러 안에서 동기 라이브러리를 그대로 호출한다. 호출이 끝날 때까지 서버 전체(WebSocket 포함)가 멈춘다.

- `agent-server/llm/client.py:36` — `async def chat` 안에서 동기 `OpenAI` 클라이언트로 `chat.completions.create(timeout=30)`을 호출한다. 재시도까지 하면 최대 약 90초 이상 멈춘다. 로컬 `qwen` 모델은 응답이 느려서 에이전트가 도는 동안 대시보드가 사실상 정지한다.
- `agent-server/git_client/client.py` 전체 — PyGithub(동기)을 `main.py`의 `async def` 핸들러(`/api/issues`, `/api/update-stage`, `/api/repos`)에서 직접 호출한다. 이슈 목록은 저장소마다 `labels` 조회가 추가로 발생해 느리다.
- `git_client/client.py:30,44` — rate limit에 걸리면 `time.sleep(wait_time)`으로 최대 수십 분을 동기 대기한다. 이 동안 서버가 완전히 멈춘다.
- `/health`, `/health/llm`, `/health/github`도 `health.py`의 동기 네트워크 호출을 `async def`에서 직접 부른다(`health.py` 내부 구현은 `OpenAI`·`Github` 동기 클라이언트 사용으로 추정, 세부 줄은 확인하지 않음).

수정 방향: `AsyncOpenAI` 사용, GitHub 호출은 `await asyncio.to_thread(...)` 또는 핸들러를 일반 `def`로 바꿔 스레드풀에서 실행, `time.sleep`은 `await asyncio.sleep` 또는 즉시 오류 반환.

### 1.2 [높음] 한 화면에서 WebSocket을 3개 연다
`useWebSocket()`이 호출될 때마다 새 연결을 만든다. `App.tsx:15`, `StageBoard.tsx:39`, `ConnectionStatus.tsx:15` 세 곳에서 호출하므로 브라우저 하나가 연결 3개를 쓴다. `logs/backend.log`에도 "WebSocket 클라이언트 연결됨"이 3개씩 반복된다.

- 메시지 한 건이 오면 `ws-message` 리스너가 두 곳(`App.tsx:32`, `StageBoard.tsx:63`)이라 `GET /api/issues`가 연결 3개 × 리스너 2개 = 최대 6회 호출된다. 이슈 목록 조회는 GitHub API를 부르므로 1.1과 합쳐져 서버가 더 오래 멈추고 rate limit도 빨리 소진된다.
- `ConnectionStatus`가 보여 주는 "실시간" 표시는 자기 연결 하나의 상태일 뿐이다.
- `App`과 `StageBoard`가 각각 `issues` 상태를 따로 들고 같은 API를 따로 호출한다(상태 중복).

수정 방향: 연결은 앱 최상단에서 한 번만 열고 Context로 공유한다. 이슈 상태도 한 곳에서만 관리한다.

### 1.3 [높음] 의도적으로 끊어도 재연결한다 (재연결 폭주)
`useWebSocket.ts:109`의 `onclose`는 무조건 `scheduleReconnect()`를 호출한다. `disconnect()`(143행)는 `ws.current.close()`를 부르므로 `onclose`가 다시 실행되어 재연결이 예약된다. 언마운트 후에도 연결이 되살아난다. React 개발 모드의 StrictMode에서는 연결이 중복된다.

- `disconnect()`는 `reconnectTimeout`을 지우지만, 그 뒤에 발생하는 `onclose`가 새 타임아웃을 만든다.
- `onerror`와 `onclose`가 모두 상태를 바꿔 재연결 카운터가 불필요하게 늘어난다. 최대 10회 뒤에는 영구 포기하고 복구 수단(수동 재연결 버튼, 페이지 가시성 복귀 시 재시도)이 없다.
- 하트비트가 없다. 서버는 `ping`에 `pong`을 답하는 코드가 있으나(`main.py:447`) 클라이언트가 `ping`을 보내지 않는다. 터널(Tailscale Funnel)·프록시가 유휴 연결을 조용히 끊어도 클라이언트는 연결됨으로 믿는다.

수정 방향: `onclose`에서 "의도적 종료" 플래그를 확인, `disconnect()`에서 `onclose`를 비우고 닫기, 주기적 `ping`과 `pong` 타임아웃, 가시성 복귀 시 재연결.

### 1.4 [높음] 기동 스크립트의 리다이렉션 오류로 로그와 PID가 어긋난다
`scripts/start-servers.sh` 18, 24, 37, 42행에 따옴표 위치가 틀린 곳이 있다.

```
nohup venv/bin/python main.py > "$LOG_DIR/backend.log 2>&1" &
```

따옴표 안에 `2>&1`이 들어가 `logs/backend.log 2>&1`이라는 이름의 파일이 생기고(실제로 `logs/` 아래에 그런 파일이 있다), stderr는 리다이렉트되지 않는다. 로그를 찾을 때 파일 이름이 틀려 혼란이 생긴다.

- 백엔드를 `python main.py`로 띄운다. 이 경우 `main.py:471`의 `uvicorn.run(...)`이 모듈 중간에서 서버를 블로킹으로 시작하므로, 그 아래(475행 이후)의 **승인 API 6개가 등록되지 않는다**(1.5).
- `caddy start`는 스스로 데몬화하고 즉시 종료한다. 그 뒤 `$!`로 저장한 PID는 이미 죽은 프로세스라 `stop`이 Caddy를 종료하지 못한다(`caddy stop`을 따로 호출해 우연히 처리됨).
- `set -e`와 `|| true` 혼용으로 빌드 실패 시에도 구 `dist`로 계속 서비스될 수 있다.
- 경로가 `/Users/ryushin0/...`로 하드코딩되어 있다(Caddyfile 18행도 동일).
- `start_agent_server.sh`는 `uvicorn main:app`을 쓰므로 방식이 다르다. 진입점이 두 가지라 어느 쪽으로 띄웠는지에 따라 동작이 달라진다.

### 1.5 [높음] `main.py` 구조 결함
- `if __name__ == "__main__": uvicorn.run(...)`(471행)이 승인 API 정의(479행~)보다 위에 있다. `python main.py`로 실행하면 `/api/approvals`, `/api/approval/*`가 등록되지 않아 404가 된다. `uvicorn main:app`으로 띄우면 정상이다.
- `Orchestrator`가 두 번 만들어진다. `main.py:54`와 `orchestrator.py:365`(전역 인스턴스). 각자 큐와 워커를 갖게 되어 잠금과 중복 제거가 공유되지 않는다.
- `@app.on_event`는 FastAPI에서 더 이상 권장하지 않는다(lifespan 사용).
- `main.py:399` `/health/notifications`에서 지역 변수 `manager`가 전역 WebSocket `manager`를 가린다(동작은 하지만 위험).

### 1.6 [중간] WebSocket 연결 관리 결함
`agent-server/websocket.py`

- `disconnect()`가 `list.remove()`라서 이미 없는 연결이면 `ValueError`가 난다.
- `broadcast()`가 전송 실패한 연결을 목록에서 제거하지 않는다. 죽은 연결이 계속 쌓이고, 매번 실패와 `print`를 반복한다.
- `broadcast()`가 연결을 순차 전송한다. 느린 클라이언트 하나가 전체 전송을 지연시킨다.
- `main.py:453` `/ws`는 `WebSocketDisconnect`만 잡는다. 그 밖의 예외(`RuntimeError` 등)가 나면 `disconnect`가 호출되지 않아 연결이 새는다. `/ws/updates`(457행)도 같다.
- `/ws/updates`는 프론트엔드가 쓰지 않는 죽은 엔드포인트다.
- 서버 푸시 메시지에 `type`만 있고 변경된 이슈 내용이 없어, 클라이언트가 매번 전체 목록을 다시 받는다(1.2와 결합해 부하가 커짐).

### 1.7 [중간] 낙관적 업데이트가 서버 응답과 충돌한다
`StageBoard.tsx:146` 드롭 시 화면을 먼저 바꾸고 `POST /api/update-stage`를 보낸다. 서버는 응답 전에 `issue_updated`를 방송하고, 모든 클라이언트(자기 자신 포함)가 `GET /api/issues`를 다시 호출한다. GitHub의 라벨 반영이 늦으면(최종 일관성) 재조회 결과가 옛 단계라서 카드가 원래 칸으로 되돌아갔다가 다시 이동하는 깜빡임이 생긴다. 방송을 `update_stage`의 GitHub 호출 완료 후에 하는 것은 맞지만, 서버가 변경된 이슈의 새 상태를 메시지에 담아 클라이언트가 재조회 없이 반영하는 것이 안전하다.

### 1.8 [중간] 배포 환경 설정
- `scripts/Caddyfile`: `route` 블록 안에서는 지시문이 쓴 순서대로 실행된다. `file_server`가 `try_files`보다 앞에 있어 SPA 딥링크(예: `/foo`)가 `index.html`로 폴백되지 않고 404가 될 수 있다(`try_files`를 `file_server` 앞에 두어야 함). 서버가 꺼져 있어 확인하지 못했다.
- `vite.config.ts`에 개발 서버 프록시(`/api`, `/ws`)가 없다. `npm run dev`로 띄우면 `/api`와 `/ws`가 Vite로 가서 404가 되고, 프론트엔드 단독 개발 시 실시간 기능을 확인할 수 없다. 개발 서버는 Caddy(8080) 경유로만 동작한다.
- WebSocket 경로(`/ws`)는 API 키 인증이 없다. `/api/*`는 Caddy가 키를 주입하지만 `/ws`는 인증 없이 누구나 연결해 모든 이벤트를 받는다(Tailscale Funnel로 외부 공개 중이므로 노출됨).

---

## 2. 우선순위 변경 불가

### 2.1 [치명] 기능이 구현되어 있지 않다
- 백엔드에 우선순위를 바꾸는 엔드포인트가 없다. `main.py`에서 `priority`는 이슈 목록에서 `priority/*` 라벨을 읽는 코드(245~250행)뿐이다.
- 프론트엔드 `services/api.ts`에 우선순위 변경 함수가 없다. `StageBoard.tsx`에는 우선순위를 배지로 보여 주기만 하고, 카드에서 바꾸는 UI가 없다. `onIssueClick`은 `App.tsx`에서 전달하지도 않는다(`<StageBoard />`).
- **이슈 생성 시에도 우선순위가 저장되지 않는다.** `IssueModal`은 `priority`를 전송하지만(`api.ts:65`), `main.py:182` `create_issue`는 `priority`를 읽지 않고 `labels`도 넘기지 않는다. 결과적으로 모든 이슈가 기본값 "보통"으로 보이고, 사용자가 고른 "높음/낮음"은 조용히 버려진다.

### 2.2 [높음] 저장 형식 문제
- 우선순위가 `priority/높음`처럼 한글 라벨에 의존한다. GitHub 라벨은 존재해야 부착되며, 없는 라벨을 `add_to_labels`로 붙이면 자동 생성되지만 색과 설명이 없어 관리가 어렵다. 영문 키(`priority/high`)와 화면용 한글 변환을 분리하는 편이 안전하다.
- 목록 응답이 `priority`를 자유 문자열로 내보낸다(`models.py:23` `str`). 허용값 검증(Enum)이 없어 라벨이 오타여도 그대로 노출된다.
- 같은 칸 안의 정렬이 없다. 우선순위가 있어도 카드는 GitHub 반환 순서로만 쌓여 "높음"이 위로 오지 않는다.

### 2.3 [높음] `update-stage`가 항상 첫 번째 저장소로 간다 (멀티 저장소 결함)
`main.py:292`는 `GITHUB_REPO`(= `GITHUB_REPOS`의 첫 항목)만 쓴다. 요청 본문에 `repo`가 없고(`api.ts:72`도 보내지 않음) 이슈 번호만으로 조회하므로, 두 번째 이하 저장소의 이슈를 옮기면 다른 저장소의 같은 번호 이슈 라벨을 바꾸거나 404가 난다. 이슈 번호는 저장소별로 겹치므로 `StageBoard`의 `key={issue.id}`, `draggedIssue.id` 비교도 같이 충돌한다. 우선순위 변경 API도 같은 방식으로 만들면 같은 문제가 생기므로 `repo`를 필수로 해야 한다.

---

## 3. 백엔드 기능 결함

### 3.1 [치명] `GitHubClient.add_comment`가 없다
`orchestrator.py:263,299`, `agents/planning.py:56`, `agents/design.py:58`, `agents/qa.py:83,104,119`가 `self.github.add_comment(...)`를 호출하는데 `git_client/client.py`에는 이 메서드가 없다(위 파일 전체를 확인함). 실제 실행하면 `AttributeError`가 난다. 에이전트가 결과를 이슈에 남기는 핵심 동작과 배포 승인 요청 코멘트가 모두 실패한다. 오케스트레이터는 일부를 `except Exception`으로 삼키고 `print`만 하므로 겉으로는 조용히 실패한다. 테스트는 `Mock()`을 쓰기 때문에 잡지 못했다(9장).

### 3.2 [높음] 존재하지 않는 단계로 작업을 만들면 조용히 죽는다
`orchestrator.py:20`의 `Stage` Enum은 5개(`planning`~`deploy`)뿐인데, 화면과 API는 10단계(`pending`, `kickoff`, `confirm`, `review`, `closed` 포함)를 허용한다(`main.py:285`). `main.py:316` `asyncio.create_task(orchestrator.process_stage(stage=new_stage...))`에서 `Stage("pending")`이 `ValueError`가 된다. `create_task`로 띄운 작업이라 예외가 호출자에게 전달되지 않고 "Task exception was never retrieved"로 사라진다. 사용자는 성공 응답만 본다. 웹훅(`main.py:142`)도 같다.

### 3.3 [높음] 단계 변경이 에이전트를 두 번 실행시킨다
`update_stage`가 라벨을 바꾸면 GitHub이 `labeled` 웹훅을 다시 보낸다. 서버는 웹훅 처리(`main.py:142`)와 `update_stage` 안(316행)에서 각각 `process_stage`를 호출한다. 같은 작업이 두 번 큐에 들어갈 수 있다. 중복 제거는 `_queued_tasks`로 하지만 키가 `단계:이슈번호`뿐이라(저장소 미포함) 다른 저장소의 같은 이슈 번호 작업을 중복으로 오판해 버린다. 또 워커가 작업을 꺼낸 뒤에야 키를 지우므로 처리 중에 들어온 같은 작업은 큐에 한 번 더 들어간다.

### 3.4 [높음] `update_stage`의 라벨 처리 순서
- `stage/*` 라벨을 제거하는 호출을 하나씩 순차 실행하고(302~304행), 그다음 `new_labels`(기존 라벨 전부 + 새 라벨)를 `add_labels`로 다시 붙인다. 이미 있는 라벨을 다시 추가하는 불필요한 호출이다. 제거와 추가 사이에서 실패하면 이슈에 `stage/*` 라벨이 하나도 없는 상태가 된다(롤백 없음).
- 라벨 제거 시 존재하지 않는 라벨이면 404 → `_handle_github_error`가 `Exception`으로 바꿔 전체 실패가 된다.
- 한 호출에 get_repo + get_issue를 매번 반복해 API 호출이 많다(`remove_label`, `add_labels`마다 각각 `get_repo`와 `get_issue`).

### 3.5 [중간] 승인 API 인증과 로직
- `POST /api/approval/request`(`main.py:560`)에 `verify_api_key` 의존성이 없다. 누구나 승인 요청을 만들 수 있다. 다른 승인 API는 모두 인증이 있다.
- 승인·거부가 단계를 `"deploy"`로 고정한다(514, 536행).
- `Orchestrator._execute_task`가 배포 단계에서 승인 상태가 없으면 승인 요청만 만들고 끝낸다. 승인 후 배포를 다시 시작하는 코드가 없다. 승인 API는 `approval_updated`를 방송할 뿐 `process_stage`를 호출하지 않는다. 즉 승인해도 배포가 실행되지 않는다.
- `_restore_pending_approvals`는 `self.github.owner`·`repo` 속성을 읽는데 `GitHubClient`에 없어서 항상 하드코딩 폴백 `deokbae-worker/ihatediv`가 쓰인다.

### 3.6 [중간] 기타
- `GITHUB_WEBHOOK_SECRET`이 비어 있으면 서명 검증을 건너뛴다(`main.py:96`). 비밀값 미설정 시 누구나 웹훅을 호출해 에이전트를 실행시킬 수 있다. API 키 인증처럼 "미설정이면 거부"가 안전하다.
- `main.py:127`은 `repository`가 없으면 `"None/None"`을 만든다.
- `GITHUB_REPO` 기본값에 `deokbae-worker/ihatediv`가 하드코딩되어 있다(`main.py:40,44`).
- `LLM_BASE_URL`·`DEFAULT_MODEL`을 `.env`에서 읽으나 코드 기본 모델명은 `qwen2.5-coder-32b`다(`llm/client.py:30`). 프로젝트가 `qwen3` 계열로 바뀌었다면 `.env`와 `docs`·`README`의 모델명이 일치하는지 확인이 필요하다. 또한 `max_tokens=4096`, `temperature=0.7`이 고정이다.
- `main.py`가 쓰는 `LM_STUDIO_URL`, `OLLAMA_URL`(46~47행)은 어디서도 쓰이지 않는다.
- `logs/backend.log`에서 `/health` 호출 직후 `GET /v1/models` 404가 반복된다. `health.py`가 LLM 서버를 확인하는 요청이 `/v1/models` 404로 끝나고, 일부 `/health`는 503이다. LLM 서버(LM Studio 등)가 꺼져 있거나 주소가 다르면 `/health`가 503이 되고, 외부 모니터링이 이를 장애로 판단한다.
- `agent-server/approval_queue.db`와 `cache/`의 SQLite가 상대 경로라면 실행 위치에 따라 DB가 달라진다(`start-servers.sh`는 `agent-server`로 `cd`하지만 `start_agent_server.sh`도 그렇게 하므로 현재는 동일).
- 로깅이 `print`와 `logger`로 섞여 있어 `print` 출력은 구조화 로그에 남지 않는다(`orchestrator.py`, `git_client`, `llm`).

---

## 4. 프론트엔드 결함

- [중간] 린트 경고 2건: `App.tsx:29`, `StageBoard.tsx:60`의 effect 안 동기 `setState`(`loadIssues` 호출). 데이터 로딩 라이브러리(TanStack Query 등)나 이벤트 기반 구조로 바꾸면 해소된다.
- [중간] `StageBoard.tsx:120`의 드래그 고스트가 `innerHTML`에 `issue.title`을 그대로 넣는다. 제목에 HTML이 있으면 문서에 삽입된다(DOM XSS). GitHub 이슈 제목은 외부 입력이므로 `textContent`로 넣어야 한다. 로컬 드래그 이미지라 노출 범위는 좁지만 AGENTS.md가 요구하는 입력 검증 원칙에 어긋난다.
- [중간] 접근성: 카드가 `draggable` + `role="button"`인데 키보드로 단계를 옮길 방법이 없다(WCAG 2.5.7 드래그 대안 필요). `role="application"`을 칸반 전체에 쓰면 스크린 리더의 탐색 모드가 꺼진다. `onIssueClick`이 연결되지 않아 카드의 `role="button"`은 눌러도 아무 일도 없다. 모바일 터치는 HTML5 드래그를 지원하지 않아 터치 기기에서 단계 변경이 불가능하다(`grid-cols-1` 모바일 레이아웃을 지원하지만 이동 수단이 없음).
- [중간] `api.ts` `request`는 응답 본문을 `response.json()`으로 받고 타입을 단언한다. AGENTS.md의 "외부 입력은 Zod 등으로 검증" 규칙과 다르다. 오류 시 서버의 `detail` 메시지를 버리고 상태 코드만 보여 준다.
- [중간] `IssueModal`: `getRepos()` 실패 시 `.catch`가 없어 "저장소를 불러오는 중..."이 영원히 남는다. 포커스 가두기, `Escape`로 닫기, 닫힌 뒤 트리거로 포커스 복귀가 없다(AGENTS.md 5장과 전역 규칙 위반). 우선순위 선택 그룹에 `aria-pressed`/`role="group"`이 없고 `<label>`이 입력과 연결되지 않는다(`IssueModal.tsx:151`). 이슈 생성 후 `setRepo('')` 때문에 다음에 열 때 저장소를 다시 불러올 때까지 비어 있다. 하드코딩된 제외 저장소 `deokbae-worker/deokbae-worker`가 코드에 박혀 있다.
- [낮음] 캐시된 `dist`가 콘솔 오류 없이 오래된 번들을 쓸 수 있다(`start-servers.sh` 재빌드 실패 시, 1.4).
- [낮음] `src/types/api.d.ts`와 `frontend/src/types/api.d.ts`가 두 곳에 있다(루트 `src/`는 자동 생성물이 잘못된 위치에 커밋된 것으로 보인다).
- [낮음] 루트에 `check.png`, 루트와 `frontend/public`에 로고 PNG가 중복 커밋되어 있다.

---

## 5. 보안

| 심각도 | 내용 | 위치 |
|---|---|---|
| 높음 | `/ws`가 인증 없이 전체 이벤트를 방송 | `main.py:431`, Caddyfile |
| 높음 | 웹훅 비밀값 미설정 시 서명 검증 생략 | `main.py:96` |
| 중간 | `POST /api/approval/request`에 인증 없음 | `main.py:560` |
| 중간 | CORS 설정이 없고, 키는 Caddy가 주입하므로 Funnel로 공개된 URL에 접근하는 누구든 대시보드의 모든 API(이슈 생성, 단계 변경, 승인)를 키 없이 사용 가능 | Caddyfile `header_up X-API-Key` |
| 낮음 | 서버 오류 메시지(`str(e)`)를 그대로 클라이언트에 반환 | `main.py` 여러 곳 |

3번째 항목이 가장 중요하다. API 키를 Caddy가 대신 붙여 주므로 키 인증이 사실상 무력화된다. Tailscale Funnel은 인터넷에 공개되므로, 사용자 인증(예: Caddy `basicauth` 또는 Tailscale 신원 헤더 검증) 없이는 외부 누구나 승인·배포를 조작할 수 있다.

(`agent-server/.env`는 `.gitignore`로 제외되어 있고 저장소에 추적되지 않음을 확인했다. 값은 열람하지 않았다.)

---

## 6. 에이전트 구조

- 에이전트가 단계별로 항상 새 인스턴스를 만든다(`get_agent`가 호출될 때마다 5개를 전부 생성). 비용은 작지만 불필요하다.
- 작업 결과를 `issue_results[이슈번호]`로만 저장해 저장소가 다르면 결과가 섞인다(3.3과 같은 원인).
- LLM 응답이 느리거나 실패할 때 사용자에게 보이는 진행 상태가 없다. 대시보드에 "진행 중/실패" 표시가 없고 WebSocket 메시지도 단계 변경 시점에만 나간다. 에이전트 시작·완료·실패 이벤트를 방송하면 "실시간"의 체감이 크게 좋아진다.
- 작은 로컬 모델(qwen 계열)이 만든 결과를 검증하는 단계(출력 형식 검사, 길이 제한, 재시도)가 없다. `max_tokens=4096` 고정이라 긴 코드 생성이 잘릴 수 있다.

---

## 7. 문서·규칙 불일치

- `AGENTS.md`는 "린트 + 빌드를 PR 전에 통과"만 요구하지만 린트 경고가 남아 있다.
- 단계가 문서와 코드에서 다르다. AGENTS.md는 5단계(기획→디자인→개발→QA→배포), 화면과 API는 10단계, 오케스트레이터는 5단계(3.2).
- 에이전트 서버 `version`이 `1.0.0`으로 고정이고 프론트엔드는 `0.7.0`이다. `CHANGELOG.md`와의 대응이 문서에 없다.
- `.coderabbit.yaml`, CI(`.github/workflows/ci.yml`)가 있으나 이번 검수에서는 CI 실행 결과를 확인하지 않았다(`gh run list` 미실행).

---

## 8. 우선순위별 수정 계획 (제안)

### 1차 — 사용자가 겪는 문제 해소
1. 이벤트 루프 블로킹 제거(1.1): `AsyncOpenAI`, GitHub 호출 `asyncio.to_thread`, `time.sleep` 제거.
2. WebSocket 연결을 앱 전체에서 하나로 통합하고(1.2), `onclose` 재연결 조건과 하트비트를 고친다(1.3).
3. `main.py`의 `__main__` 블록을 파일 맨 끝으로 옮기고 `Orchestrator` 인스턴스를 하나로 합친다(1.5). 기동 스크립트의 따옴표를 고친다(1.4).
4. 우선순위 기능을 구현한다(2장): `PATCH /api/issues/{repo}/{number}/priority`(repo 포함), 생성 시 `priority/*` 라벨 저장, 카드에서 변경하는 UI, 같은 칸 안 정렬, 변경 시 방송.
5. `GitHubClient.add_comment`를 구현한다(3.1).

### 2차 — 정합성
6. `update-stage`와 우선순위 API에 `repo`를 추가하고 프론트엔드 키를 `repo#id`로 바꾼다(2.3).
7. 10단계 중 에이전트가 없는 단계는 `process_stage`를 호출하지 않는다(3.2). 웹훅과 `update-stage`의 중복 실행을 막는다(3.3).
8. 승인 후 배포를 이어서 실행하는 흐름을 만든다(3.5). `approval/request`에 인증을 추가한다.
9. `/ws`에 인증(토큰 쿼리 또는 첫 메시지)을 붙이고, 외부 공개 시 사용자 인증을 추가한다(5장).

### 3차 — 품질
10. 테스트를 보강한다(9장). 접근성(모달 포커스 관리, 키보드로 단계 이동)과 린트 경고를 정리한다(4장).
11. 에이전트 진행 상태 이벤트(시작/완료/실패)를 방송해 화면에 표시한다(6장).

---

## 9. 테스트가 못 잡은 이유

- 백엔드 테스트 59개는 `GitHubClient`와 `LLMClient`를 `Mock()`/`AsyncMock`으로 바꾼다. 그래서 `add_comment` 미구현(3.1), 동기 호출의 루프 블로킹(1.1)이 드러나지 않는다.
- `test_main.py`에는 WebSocket 테스트가 없고 우선순위 관련 테스트도 없다. 승인 API 라우트가 `python main.py` 실행 시 등록되지 않는 문제(1.5)도 검사하지 않는다.
- 프론트엔드 `StageBoard.test.tsx`는 `useWebSocket`을 통째로 `vi.mock`으로 대체하므로 연결 수, 재연결 동작, 이벤트 리스너 중복(1.2, 1.3)을 검사하지 못한다.
- E2E(`e2e/basic-flow.spec.ts`)는 CI 통과 조건에 포함되는지 확인하지 못했다.

권장 테스트: (1) `Mock(spec=GitHubClient)`로 존재하지 않는 메서드 호출 차단, (2) FastAPI `TestClient.websocket_connect`로 방송·끊김·죽은 연결 정리 검사, (3) 훅 단위 테스트로 `disconnect` 후 재연결 안 함 검사, (4) 우선순위 API의 계약 테스트, (5) 이벤트 루프 지연 측정 테스트(핸들러 실행 중 `/health`가 응답하는지).

---

## 10. 확인 방법 (재현 절차)

서버를 켠 뒤 다음으로 확인한다.

1. 연결 수: 브라우저 한 탭을 열고 `grep -c "WebSocket 클라이언트 연결됨" logs/backend.log`가 3씩 늘어나는지 확인한다(1.2).
2. 루프 블로킹: LLM 에이전트를 실행하는 동안 다른 터미널에서 `curl -m 5 localhost:8000/` 응답 지연을 잰다(1.1).
3. 우선순위 저장: 이슈 등록 모달에서 "높음"을 선택해 등록한 뒤 GitHub의 라벨에 `priority/*`가 붙었는지 본다(2.1). 현재 코드에서는 붙지 않는다.
4. `python main.py`로 띄운 뒤 `curl -i localhost:8000/api/approvals`가 404인지 본다(1.5).
5. `pytest`에서 `Mock()`을 `Mock(spec=GitHubClient)`로 바꿔 `add_comment` 실패를 재현한다(3.1).

---

## 11. 조치 현황 (브랜치 `fix/realtime-priority`, v0.8.0)

| 보고서 항목 | 상태 | 비고 |
|---|---|---|
| 1.1 이벤트 루프 차단 | 부분 해결 | LLM(`AsyncOpenAI`), `/api/*`의 GitHub 호출(`to_thread`), rate limit `sleep` 제거 완료. 에이전트 내부의 동기 `self.github.*` 호출과 `health.py`는 남아 있음 |
| 1.2 연결 3개 | 해결 | 연결·이슈 상태를 `App` 한 곳으로 통합, 재조회 300ms 합치기 |
| 1.3 재연결 폭주 | 해결 | 의도적 종료 플래그, 하트비트, 탭 복귀 복구 |
| 1.4 기동 스크립트 | 해결 | 리다이렉션 수정, `uvicorn main:app`으로 실행. Caddy PID 문제는 남음 |
| 1.5 main.py 구조 | 해결 | `__main__`을 파일 끝으로, Orchestrator 단일화. `python main.py` 실행으로 승인 API 403(등록됨) 확인 |
| 1.6 WebSocket 관리 | 해결 | 죽은 연결 정리, 병렬 전송과 타임아웃, 중복 해제 안전, `/ws/updates` 삭제 |
| 1.7 낙관적 업데이트 충돌 | 부분 해결 | 방송을 GitHub 변경 뒤로 유지. 메시지에 새 상태를 담는 방식은 미적용 |
| 1.8 Caddy·dev 프록시 | 해결 | `try_files` 순서, Vite 프록시. `/ws` 인증은 미적용 |
| 2.1 우선순위 | 해결 | 변경 API, 카드 UI, 생성 시 라벨 저장, 정렬 |
| 2.2 라벨 형식 | 미적용 | 한글 라벨 유지(기존 이슈와 호환) |
| 2.3 멀티 저장소 | 해결 | `update-stage`와 `update-priority`에 `repo`, 프론트 키 `repo#id` |
| 3.1 `add_comment` | 해결 | 구현과 존재 확인 테스트 추가 |
| 3.2 없는 단계 | 해결 | 에이전트 단계만 작업 등록 |
| 3.3 중복 실행 | 부분 해결 | 작업 키에 저장소 포함. 웹훅과 `update-stage`의 이중 등록은 큐 중복 제거에 의존 |
| 3.4 라벨 처리 | 해결 | `replace_label_group` 한 번 호출 |
| 3.5 승인 | 부분 해결 | `approval/request` 인증 추가. 승인 후 배포 재개는 미구현 |
| 4 프론트엔드 | 부분 해결 | `innerHTML` 제거, 단계 선택 상자, `role="application"` 제거. 모달 포커스 관리·Zod 검증은 미적용 |
| 5 보안 | 부분 해결 | `/ws` 인증, 웹훅 비밀값 필수화, Funnel 공개 시 사용자 인증은 미적용 |
| 6 에이전트 진행 이벤트 | 미적용 | |

검증: 백엔드 pytest 68개 통과(신규 9개), 프론트엔드 vitest 20개 통과(신규 4개), `tsc` 오류 없음, 빌드 통과, 린트 경고 1건(기존 `set-state-in-effect`), `caddy validate` 통과. 실제 브라우저에서의 WebSocket 실시간 동작은 서버를 재기동해 확인하지 못했다.

### 11-1. 후속 조치 (PR #69~#72, v0.8.1~0.9.0)

- 1.1 이벤트 루프 차단: 에이전트 내부 GitHub 호출과 헬스 체크도 스레드 실행으로 전환해 **해결**(#71)
- 3.5 승인: 승인 시 배포 재개(#69), 배포 후 승인 소진(#70), 대시보드 승인 패널(#72)로 **해결**. 승인 요청에 저장소 정보가 없어 기본 저장소로 재개하는 한계가 남음
- 6 에이전트 진행 이벤트: `agent_started`, `agent_finished`, `agent_failed` 방송(#71)으로 **해결**(별도 진행 표시 UI는 없음)
- 5 보안: 기동 스크립트를 Tailscale Serve 전용으로 변경(#69). **실제 적용은 서버 재기동 때**이며 그전까지 Funnel이 켜져 있음. `/ws` 인증과 웹훅 비밀값 필수화는 미적용

### 11-2. 확인 단계와 문서 정정 (2026-12-13, v0.17.0)

- 노트(Obsidian `ihatediv.md`)의 10단계 정의를 `docs/WORKFLOW.md`로 옮기고, **배포 후 확인 단계**(승인→종료, 반려→재고)를 구현했다. 배포 전 승인은 폐기.
- 웹훅이 닿지 않는 환경에서도 파이프라인이 이어지도록, 에이전트가 단계 라벨을 바꾸면 오케스트레이터가 다음 에이전트를 이어서 실행한다(같은 단계 연쇄 3회 제한).
- 이 보고서 작성 당시 놓친 결함을 추가로 발견해 수정했다: QA가 FAIL이어도 배포로 넘어가던 문제, 옛 단계 라벨이 남던 문제, 배포 에이전트의 `await` 누락, launchd 자동 시작이 `Operation not permitted`로 실패하는 문제(문서에만 기록, 시스템 권한이라 코드로 해결하지 않음).
- README·ARCHITECTURE·API·DEVELOPMENT·DEPLOYMENT·AGENTS·docs/agents의 잘못된 서술을 실제 구현에 맞게 정정했다.

