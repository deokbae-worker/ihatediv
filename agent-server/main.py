"""
ihatediv Agent Server - FastAPI Application
GitHub 웹훅을 받아서 에이전트를 트리거하는 오케스트레이터
구조화된 로깅, 헬스 체크, 외부 알림 포함
"""

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect, Header, Depends
from fastapi.responses import JSONResponse
from auth import verify_api_key
from models import (
    RepoListResponse, IssueListResponse, IssueCreateResponse,
    StageUpdateRequest, StageUpdateResponse
)
import os
import json
import asyncio
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from websocket import manager
from orchestrator import orchestrator, Stage
from webhook import verify_github_signature
from logger import get_logger
from health import get_health_status
from notification import get_notification_manager
import time
import onboarding
from project_setup import ProjectForm, render_agents_md
from repos import load_known_repos, remember_repo

load_dotenv()

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """서버 시작 시 오케스트레이터를 켜고, 종료 시 멈춘다 (on_event 대신 lifespan 사용)"""
    logger.info("Agent Server 시작", version="1.0.0")
    await orchestrator.start()

    # 헬스 체크 (동기 함수라 스레드에서 실행해 이벤트 루프를 막지 않는다)
    health = await asyncio.to_thread(get_health_status)
    logger.info("시작 헬스 체크", **health)

    yield  # 이 시점부터 요청을 받는다

    logger.info("Agent Server 종료")
    await orchestrator.stop()


app = FastAPI(title="ihatediv Agent Server", version="1.0.0", lifespan=lifespan)

# 환경 변수
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")

# 멀티 리포지토리 지원: GITHUB_REPOS (쉼표 구분) 또는 GITHUB_REPO (단일, 폴백)
def _parse_repos() -> list[str]:
    """저장소 목록 파싱: GITHUB_REPOS(쉼표 구분) 우선, 없으면 GITHUB_REPO"""
    repos_env = os.getenv("GITHUB_REPOS", "")
    if repos_env:
        # 쉼표로 구분된 저장소 목록 (공백 제거, 빈 문자열 제외)
        return [r.strip() for r in repos_env.split(",") if r.strip()]
    # 폴백: 단일 저장소 (하위 호환성)
    return [os.getenv("GITHUB_REPO", "deokbae-worker/ihatediv")]

GITHUB_REPOS = _parse_repos()
# 단일 저장소 참조용 (기본값: 첫 번째 저장소)
GITHUB_REPO = GITHUB_REPOS[0] if GITHUB_REPOS else "deokbae-worker/ihatediv"

LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/v1")

# 로거 및 알림 관리자
logger = get_logger("agent_server")
notification_manager = get_notification_manager()

# 오케스트레이터는 orchestrator 모듈의 전역 인스턴스 하나만 사용한다 (큐·잠금 공유)

# 대시보드에 보여 주는 닫힌(종료) 이슈의 저장소별 최대 개수 (닫힌 이슈가 쌓여도 목록 조회가 느려지지 않도록)
CLOSED_ISSUE_LIMIT = 50

# 에이전트가 실제로 처리하는 단계 (그 외 단계는 라벨만 바꾸고 에이전트는 실행하지 않음)
AGENT_STAGES = {s.value for s in Stage}

# 중요도(화면 표기) 값과 GitHub 라벨 접두사 (라벨 이름 priority/* 는 기존 호환을 위해 유지)
VALID_PRIORITIES = ("높음", "보통", "낮음")
PRIORITY_PREFIX = "priority/"


def _all_repos() -> list:
    """대시보드가 보여 줄 저장소: .env의 GITHUB_REPOS + 이슈를 등록하면서 기억된 저장소 (중복 제거)"""
    return list(dict.fromkeys([*GITHUB_REPOS, *load_known_repos()]))


def _start_agent(stage: str, issue_number: int, repo: str):
    """에이전트 단계일 때만 오케스트레이터에 작업 등록 (없는 단계는 무시)"""
    if stage in AGENT_STAGES:
        asyncio.create_task(
            orchestrator.process_stage(stage=stage, issue_number=issue_number, repo=repo)
        )


async def _commit_agents_md(repo: str, form: ProjectForm) -> str:
    """양식으로 만든 AGENTS.md를 PR로 올려 병합한다. 이미 있으면 덮어쓰지 않는다 (결과 안내 문구 반환)"""
    github = orchestrator.github
    if (await asyncio.to_thread(github.get_agents_md, repo)).strip():
        return "저장소에 있던 `AGENTS.md`를 그대로 씁니다(양식 내용으로 덮어쓰지 않음)."
    content = render_agents_md(repo, form)
    if not content:
        raise RuntimeError("templates/AGENTS.md 틀을 읽지 못했습니다")

    base = await asyncio.to_thread(github.default_branch, repo)
    # 다시 시도해도 이름이 겹치지 않도록 시각을 붙인다
    branch = f"chore/agents-md-{int(time.time())}"
    await asyncio.to_thread(github.create_branch, repo, base, branch)
    await asyncio.to_thread(github.put_file, repo, "AGENTS.md", content, "docs: 새 프로젝트 양식으로 AGENTS.md 추가", branch)
    pr = await asyncio.to_thread(
        github.create_pr, repo, "docs: 새 프로젝트 양식으로 AGENTS.md 추가",
        "대시보드의 새 프로젝트 양식(기술 스택, 서비스 개요, 주요 기능, 디자인 레퍼런스)으로 만든 에이전트 규칙입니다.", branch, base
    )
    merged = await asyncio.to_thread(github.squash_merge_pr, repo, pr["number"])
    if not merged.get("merged"):
        raise RuntimeError(f"AGENTS.md PR #{pr['number']}을 병합하지 못했습니다: {merged.get('message')}")
    return f"양식으로 만든 `AGENTS.md`를 PR #{pr['number']}로 올려 병합했습니다."


async def _setup_new_project(repo: str, parent: int, form: "ProjectForm | None"):
    """처음 보는 저장소의 첫 이슈: AGENTS.md를 준비하고 온보딩을 시작한다. 첫 이슈는 온보딩이 끝나면 자동으로 시작된다"""
    github = orchestrator.github
    try:
        note = await _commit_agents_md(repo, form) if form else ""
        issue = await orchestrator.create_onboarding_issue(repo, 1, parent)
        message = (
            "## ⏳ 온보딩 뒤에 시작\n\n"
            f"처음 보는 저장소라 온보딩 3단계(#{issue.get('number')} 문답 → ROADMAP → 기본 문서)를 먼저 진행합니다. "
            "끝나면 이 이슈의 대기 검토를 자동으로 시작합니다."
        )
        if note:
            message += f"\n\n{note}"
    except Exception as e:
        logger.warning("새 프로젝트 준비 실패", repo=repo, error=str(e))
        message = (
            f"## ⚠️ 새 프로젝트 준비 실패\n\n{e}\n\n"
            "원인을 해결한 뒤 이 카드를 기획 및 디자인으로 옮기면 온보딩 없이 바로 시작합니다."
        )
    try:
        await asyncio.to_thread(github.add_comment, repo, parent, message)
    except Exception as e:
        logger.warning("새 프로젝트 안내 코멘트 실패", repo=repo, error=str(e))


@app.post("/api/onboarding")
async def start_onboarding(request: Request, api_key: str = Depends(verify_api_key)):
    """새 프로젝트 온보딩 시작: 저장소 루트 AGENTS.md를 바탕으로 이슈 3개를 순서대로 진행한다"""
    body = await request.json()
    repo = body.get("repo")
    if not repo or "/" not in repo:
        raise HTTPException(status_code=400, detail="repo는 owner/repo 형식이어야 합니다")
    try:
        issue = await orchestrator.create_onboarding_issue(repo, 1)
    except Exception as e:
        logger.error("온보딩 시작 실패", repo=repo, error=str(e))
        raise HTTPException(status_code=500, detail=f"온보딩 시작 실패: {str(e)}")
    remember_repo(repo)
    return JSONResponse({"status": "success", "issue": issue})


@app.get("/")
async def root():
    """서버 상태 확인"""
    return {
        "status": "ok",
        "service": "ihatediv Agent Server",
        "version": "1.0.0"
    }

@app.post("/webhook/github")
async def github_webhook(request: Request):
    """
    GitHub 웹훅 엔드포인트
    라벨 변경 이벤트를 받아서 해당 에이전트를 트리거
    서명 검증 및 로깅 포함
    """
    # 서명 검증 (X-Hub-Signature-256)
    signature = request.headers.get("X-Hub-Signature-256", "")
    
    # 원본 본문 읽기 (서명 검증을 위해)
    body = await request.body()
    
    # 비밀값이 없으면 누구나 에이전트를 실행시킬 수 있으므로 웹훅을 받지 않는다 (미설정 시 거부)
    if not GITHUB_WEBHOOK_SECRET:
        logger.warning("GITHUB_WEBHOOK_SECRET 미설정: 웹훅 거부")
        raise HTTPException(status_code=503, detail="Webhook secret is not configured")

    if not verify_github_signature(body, signature, GITHUB_WEBHOOK_SECRET):
        logger.warning("웹훅 서명 검증 실패")
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 본문 파싱
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        logger.error("잘못된 JSON 요청")
        raise HTTPException(status_code=400, detail="Invalid JSON")
    
    # 라벨 변경 이벤트만 처리
    action = payload.get("action")
    if action != "labeled":
        return JSONResponse({"status": "ignored", "reason": "not a label event"})
    
    # 라벨에서 단계 추출 (stage/planning, stage/design, etc.)
    label = payload.get("label", {}).get("name", "")
    if not label.startswith("stage/"):
        return JSONResponse({"status": "ignored", "reason": "not a stage label"})
    
    # 이슈 정보 추출
    issue = payload.get("issue", {})
    issue_number = issue.get("number")
    issue_title = issue.get("title", "")
    
    # 저장소 정보 추출
    repository = payload.get("repository", {})
    repo_owner = repository.get("owner", {}).get("login")
    repo_name = repository.get("name")
    repo_full_name = f"{repo_owner}/{repo_name}"
    
    # 단계 추출
    stage = label.replace("stage/", "")
    
    logger.info(
        "웹훅 수신",
        action=action,
        stage=stage,
        issue_number=issue_number,
        repo=repo_full_name,
        sender=payload.get("sender", {}).get("login")
    )
    
    if not repo_owner or not repo_name:
        raise HTTPException(status_code=400, detail="repository 정보가 없습니다")

    # 작업 큐에 추가 및 에이전트 트리거 (에이전트가 없는 단계는 건너뜀)
    _start_agent(stage, issue_number, repo_full_name)

    # WebSocket으로 클라이언트에 알림 (저장소 포함: 번호가 저장소마다 겹치므로)
    await manager.broadcast({
        "type": "stage_changed",
        "stage": stage,
        "issue": issue_number,
        "repo": repo_full_name
    })
    
    # 알림 전송 (단계 변경)
    await notification_manager.send_stage_update(stage, issue_number, True)
    
    return JSONResponse({
        "status": "accepted",
        "stage": stage,
        "issue": issue_number
    })

@app.get("/api/repos", response_model=RepoListResponse)
async def get_repos(api_key: str = Depends(verify_api_key)):
    """계정의 저장소 목록 조회 (이슈 등록 모달용)"""
    logger.info("저장소 목록 조회 요청")

    try:
        # 동기 PyGithub 호출은 스레드로 보내 이벤트 루프(WebSocket)를 막지 않는다
        repos = await asyncio.to_thread(orchestrator.github.get_repos)
        # 대시보드가 이미 아는 저장소인지 표시한다 (모르면 이슈 등록 창이 새 프로젝트 양식을 보여 준다)
        known = set(_all_repos())
        for r in repos:
            r["known"] = r.get("full_name") in known

        logger.info("저장소 목록 조회 완료", count=len(repos))
        return JSONResponse({"repos": repos})

    except Exception as e:
        logger.error("저장소 목록 조회 실패", error=str(e))
        raise HTTPException(status_code=500, detail=f"저장소 목록 조회 실패: {str(e)}")


@app.post("/api/issues", response_model=IssueCreateResponse)
async def create_issue(request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 생성 (저장소별 동적 호출)"""
    body = await request.json()

    repo = body.get("repo")  # 형식: "owner/repo"
    title = body.get("title")
    description = body.get("description", "")
    priority = body.get("priority") or "보통"

    if not repo:
        raise HTTPException(status_code=400, detail="repo는 필수입니다")

    if not title:
        raise HTTPException(status_code=400, detail="title은 필수입니다")

    if priority not in VALID_PRIORITIES:
        raise HTTPException(status_code=400, detail="유효하지 않은 중요도입니다")

    logger.info("이슈 생성 요청", repo=repo, title=title, priority=priority)

    try:
        # 선택한 중요도를 priority/* 라벨로 함께 저장 (동기 호출은 스레드로 실행)
        issue = await asyncio.to_thread(
            orchestrator.github.create_issue, repo, title, description, [f"{PRIORITY_PREFIX}{priority}"]
        )

        logger.info("이슈 생성 완료", repo=repo, number=issue.get("number"))

        # WebSocket으로 이슈 생성 알림 (다른 클라이언트 대시보드 갱신용)
        await manager.broadcast({
            "type": "issue_created",
            "repo": repo,
            "number": issue.get("number")
        })

        # 이 저장소를 기억해 두면 .env를 고치지 않아도 이후 대시보드에 이슈가 보인다
        is_new_repo = remember_repo(repo)

        # 처음 보는 저장소면 첫 이슈를 바로 시작하지 않고 AGENTS.md 준비 → 온보딩을 먼저 한다 (ONBOARDING_AUTO=0이면 끔).
        # 온보딩 3단계가 끝나면 서버가 이 이슈의 대기 검토를 자동으로 시작한다. GitHub 작업이 길어 응답을 막지 않도록 따로 돌린다
        if is_new_repo and os.getenv("ONBOARDING_AUTO", "1") != "0" and not onboarding.step_of(description):
            form = ProjectForm.parse(body["project"]) if body.get("project") is not None else None
            asyncio.create_task(_setup_new_project(repo, issue.get("number"), form))
        else:
            # 대기 검토: 기획부터 할지 바로 개발할지 모델이 판단해 해당 단계로 보낸다
            _start_agent("pending", issue.get("number"), repo)

        return JSONResponse({
            "status": "success",
            "issue": issue
        })

    except Exception as e:
        logger.error("이슈 생성 실패", repo=repo, error=str(e))
        raise HTTPException(status_code=500, detail=f"이슈 생성 실패: {str(e)}")


def _to_dashboard_issue(issue: dict, repo: str) -> dict:
    """GitHub 이슈를 대시보드 형식으로 바꾼다 (단계·중요도는 stage/*·priority/* 라벨에서 읽는다)"""
    labels = issue.get("labels", [])
    stage = next((l.replace("stage/", "") for l in labels if l.startswith("stage/")), "pending")
    priority = next((l.replace(PRIORITY_PREFIX, "") for l in labels if l.startswith(PRIORITY_PREFIX)), "보통")
    return {
        "id": issue["number"],
        "title": issue["title"],
        "stage": stage,
        "repo": issue.get("repo", repo),
        "priority": priority,
        "body": issue.get("body", ""),
        "labels": labels,
    }


# 이슈 목록 캐시: 탭 여러 개·연속 알림이 몇 초 안에 같은 목록을 GitHub에서 여러 번 읽지 않게 한다 (0이면 끔)
ISSUES_CACHE_SECONDS = float(os.getenv("ISSUES_CACHE_SECONDS", "5"))
_issues_cache: dict = {"at": 0.0, "body": None}
_issues_lock = asyncio.Lock()
# 이슈 목록이 바뀌었을 수 있는 방송 (이때 캐시를 비운다)
_ISSUE_CHANGE_TYPES = {"issue_created", "issue_updated", "stage_changed", "priority_updated", "agent_finished", "approval_updated"}


def _on_broadcast(message: dict):
    """목록이 바뀌는 알림이 나가면 캐시를 비워, 화면이 다시 읽을 때 새 목록을 받게 한다"""
    if message.get("type") in _ISSUE_CHANGE_TYPES:
        _issues_cache["at"] = 0.0


manager.listeners.append(_on_broadcast)


@app.get("/api/issues", response_model=IssueListResponse)
async def get_issues(api_key: str = Depends(verify_api_key)):
    """이슈 목록 조회 (대시보드용, 멀티 리포지토리 지원). 몇 초 동안은 같은 결과를 함께 쓴다"""
    # 동시에 들어온 요청은 잠금에서 기다렸다가 먼저 읽은 결과를 받는다 (GitHub 호출 1번)
    async with _issues_lock:
        if _issues_cache["body"] is not None and time.time() - _issues_cache["at"] < ISSUES_CACHE_SECONDS:
            return JSONResponse(_issues_cache["body"])
        body = await _load_issue_list()
        _issues_cache.update(at=time.time(), body=body)
        return JSONResponse(body)


async def _load_issue_list() -> dict:
    """모든 저장소의 이슈를 GitHub에서 읽는다"""
    repos = _all_repos()
    logger.info("이슈 목록 조회 요청", repos=repos)

    try:
        async def fetch_repo(repo: str) -> list:
            """한 저장소의 열린 이슈와 최근 종료 이슈를 동시에 읽는다 (실패하면 빈 목록)"""
            try:
                # 종료 단계 이슈는 GitHub에서 닫혀 있으므로 따로 읽는다 (최근 것만)
                opened, closed = await asyncio.gather(
                    asyncio.to_thread(orchestrator.github.get_issues, repo, "open"),
                    asyncio.to_thread(
                        orchestrator.github.get_issues, repo, "closed", ["stage/closed"], CLOSED_ISSUE_LIMIT
                    ),
                )
            except Exception as repo_error:
                # 특정 저장소 조회 실패 시 로그만 남기고 다른 저장소는 계속 보여 준다
                logger.warning("저장소 이슈 조회 실패", repo=repo, error=str(repo_error))
                return []
            return [_to_dashboard_issue(issue, repo) for issue in opened + closed]

        # 저장소마다 GitHub 왕복이 1~2초씩 걸리므로 차례로 읽지 않고 한꺼번에 읽는다
        per_repo = await asyncio.gather(*(fetch_repo(repo) for repo in repos))
        all_issues = [issue for issues in per_repo for issue in issues]

        logger.info("이슈 목록 조회 완료", count=len(all_issues), repos=len(repos))
        return {"issues": all_issues, "repos": repos}

    except Exception as e:
        logger.error("이슈 목록 조회 실패", error=str(e))
        raise HTTPException(status_code=500, detail=f"이슈 조회 실패: {str(e)}")

@app.get("/api/issue-activity")
async def get_issue_activity(repo: str, number: int, api_key: str = Depends(verify_api_key)):
    """상세 창용 이슈 진행 기록: 최근 코멘트와 에이전트 PR"""
    if "/" not in repo:
        raise HTTPException(status_code=400, detail="repo는 owner/repo 형식이어야 합니다")
    try:
        return await asyncio.to_thread(orchestrator.github.issue_activity, repo, number)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"진행 기록 조회 실패: {e}")


@app.get("/api/status")
async def get_status(api_key: str = Depends(verify_api_key)):
    """대시보드 비서용 현황: LLM 서버 상태와 오케스트레이터 작업 현황 (실행 중·대기·PR 감시)"""
    from health import check_llm_connection

    llm = await asyncio.to_thread(check_llm_connection)
    return {"llm": llm.get("status", "unknown"), **orchestrator.status()}


@app.post("/api/update-stage", response_model=StageUpdateResponse)
async def update_stage(request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 단계 변경 (드래그 앤 드롭). repo를 보내면 해당 저장소, 없으면 기본 저장소를 사용"""
    body = await request.json()

    issue_id = body.get("issue_id")
    new_stage = body.get("stage")
    repo = body.get("repo") or GITHUB_REPO

    if not issue_id or not new_stage:
        raise HTTPException(status_code=400, detail="issue_id와 stage는 필수입니다")

    # 유효한 단계인지 확인 (5단계: 대기, 기획 및 디자인, 개발 및 배포, QA, 종료)
    valid_stages = ["pending", "planning", "development", "qa", "closed"]
    if new_stage not in valid_stages:
        raise HTTPException(status_code=400, detail="유효하지 않은 단계입니다")

    logger.info("단계 변경 요청", issue_id=issue_id, new_stage=new_stage, repo=repo)

    try:
        # stage/* 라벨을 한 번의 호출로 교체 (중간 실패로 라벨이 사라지는 것을 방지)
        await asyncio.to_thread(
            orchestrator.github.replace_label_group, repo, issue_id, "stage/", f"stage/{new_stage}"
        )

        # 종료는 GitHub 이슈를 닫고, 그 밖의 단계로 옮기면(다시 열기 포함) 연다
        await asyncio.to_thread(
            orchestrator.github.set_issue_state, repo, issue_id, "closed" if new_stage == "closed" else "open"
        )

        # 종료한 이슈는 에이전트 기록을 정리한다 (결과 DB·메모리가 계속 쌓이지 않도록)
        if new_stage == "closed":
            orchestrator.forget_issue(repo, issue_id)

        # QA가 아닌 곳으로 옮기면 대기 중이던 QA 확인 요청은 취소한다 (패널에 남지 않도록)
        if new_stage != "qa":
            from approval import get_approval_queue
            get_approval_queue().cancel_approval(issue_id, "qa", repo)

        # 변경이 끝난 뒤에 알린다 (클라이언트 재조회 시 최신 상태가 보이도록)
        await manager.broadcast({
            "type": "issue_updated",
            "issue_id": issue_id,
            "repo": repo,
            "new_stage": new_stage
        })

        # 에이전트가 있는 단계만 작업 등록. 대기로 직접 옮긴 것은 자동 검토하지 않는다(보류 의도일 수 있음)
        if new_stage != "pending":
            _start_agent(new_stage, issue_id, repo)

        logger.info("단계 변경 완료", issue_id=issue_id, new_stage=new_stage)

        return JSONResponse({
            "status": "success",
            "issue_id": issue_id,
            "new_stage": new_stage,
            "message": f"이슈 #{issue_id}의 단계가 {new_stage}(으)로 변경되었습니다"
        })

    except Exception as e:
        logger.error("단계 변경 실패", issue_id=issue_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"단계 변경 실패: {str(e)}")


@app.post("/api/update-priority")
async def update_priority(request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 중요도 변경 (priority/* 라벨 교체). repo는 필수: 이슈 번호가 저장소마다 겹치기 때문"""
    body = await request.json()

    issue_id = body.get("issue_id")
    repo = body.get("repo")
    priority = body.get("priority")

    if not issue_id or not repo:
        raise HTTPException(status_code=400, detail="issue_id와 repo는 필수입니다")

    if priority not in VALID_PRIORITIES:
        raise HTTPException(status_code=400, detail="유효하지 않은 중요도입니다")

    logger.info("중요도 변경 요청", issue_id=issue_id, repo=repo, priority=priority)

    try:
        await asyncio.to_thread(
            orchestrator.github.replace_label_group, repo, issue_id, PRIORITY_PREFIX, f"{PRIORITY_PREFIX}{priority}"
        )

        await manager.broadcast({
            "type": "priority_updated",
            "issue_id": issue_id,
            "repo": repo,
            "priority": priority
        })

        return JSONResponse({
            "status": "success",
            "issue_id": issue_id,
            "repo": repo,
            "priority": priority
        })

    except Exception as e:
        logger.error("중요도 변경 실패", issue_id=issue_id, repo=repo, error=str(e))
        raise HTTPException(status_code=500, detail=f"중요도 변경 실패: {str(e)}")


@app.get("/health")
async def health():
    """전체 헬스 체크 (컴포넌트 상태 및 외부 API 연결 확인)"""
    logger.info("헬스 체크 요청")
    
    health_status = await asyncio.to_thread(get_health_status)
    status_code = 200 if health_status["status"] == "healthy" else 503
    
    return JSONResponse(
        status_code=status_code,
        content=health_status
    )

@app.get("/health/llm")
async def health_llm():
    """LLM 서비스 헬스 체크"""
    from health import check_llm_connection
    
    llm_status = await asyncio.to_thread(check_llm_connection)
    status_code = 200 if llm_status["status"] == "healthy" else 503
    
    return JSONResponse(
        status_code=status_code,
        content=llm_status
    )

@app.get("/health/github")
async def health_github():
    """GitHub API 헬스 체크 (Rate limit 정보 포함)"""
    from health import check_github_connection
    
    github_status = await asyncio.to_thread(check_github_connection)
    
    # Rate limit 정보 포함
    response = {
        "status": github_status["status"],
        "timestamp": github_status["timestamp"],
    }
    
    if github_status.get("rate_limit"):
        response["rate_limit"] = github_status["rate_limit"]
    else:
        response["rate_limit"] = {}
    
    if github_status.get("user"):
        response["user"] = github_status["user"]
    
    # 전체health getStatus
    overall_health = await asyncio.to_thread(get_health_status)
    response["overall"] = overall_health["status"]
    response["components"] = {
        "llm": overall_health["components"]["llm"]["status"],
        "github": overall_health["components"]["github"]["status"]
    }
    
    return response

@app.get("/health/notifications")
async def health_notifications():
    """알림 시스템 헬스 체크"""
    from notification import get_notification_manager
    
    manager = get_notification_manager()
    
    if not manager.providers:
        return JSONResponse({
            "status": "disabled",
            "message": "알림 제공자가 설정되지 않았습니다",
            "providers": []
        })
    
    # 각 제공자 상태 확인
    provider_status = {}
    for name, provider in manager.providers.items():
        try:
            # 테스트 메시지 전송 (실제 전송은 X)
            is_connected = await provider.test_connection()
            provider_status[name] = {
                "status": "connected" if is_connected else "disconnected",
                "enabled": True
            }
        except Exception as e:
            provider_status[name] = {
                "status": "error",
                "message": str(e),
                "enabled": True
            }
    
    return JSONResponse({
        "status": "active" if any(p["status"] == "connected" for p in provider_status.values()) else "inactive",
        "providers": provider_status,
        "config_file": ".env (SLACK_WEBHOOK_URL, WEBHOOK_URL)"
    })

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 연결 (실시간 업데이트). 클라이언트의 ping에 pong으로 응답"""
    await manager.connect(websocket)
    logger.info("WebSocket 클라이언트 연결됨")

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                if message.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except json.JSONDecodeError:
                # 로거의 첫 인자 이름(message)과 겹치면 TypeError로 연결이 끊기므로 raw로 쓴다
                logger.warning("잘못된 JSON 메시지 수신", raw=data)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        # 예기치 못한 오류에도 연결이 목록에 남지 않도록 아래 finally에서 정리
        logger.warning("WebSocket 오류", error=str(e))
    finally:
        manager.disconnect(websocket)
        logger.info("WebSocket 클라이언트 연결 해제")


# ============================================================================
# 승인 메커니즘 API (Approval Mechanism)
# ============================================================================

# QA 대기 요청별 마지막 에이전트 코멘트 ((저장소, 번호, 요청 시각) → 본문)
_qa_comment_cache: dict = {}


@app.get("/api/approvals")
async def get_approvals(api_key: str = Depends(verify_api_key)):
    """QA 확인 대기 목록 (FIFO). 종료하면 이슈가 닫히고, 대기로 돌리면 재작업한다"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    pending = [a for a in queue.get_pending_approvals() if a.get("stage") == "qa"]

    # 대표가 무엇을 확인·답변해야 하는지 알 수 있도록 에이전트의 마지막 코멘트(질문 등)를 함께 준다
    async def with_comment(item: dict) -> dict:
        repo = item.get("repo")
        if not repo:
            return item
        # 같은 요청(요청 시각이 같음)의 코멘트는 다시 읽지 않는다. 새 질문으로 다시 요청되면 시각이 바뀌어 새로 읽는다
        key = (repo, item["issue_number"], item.get("requested_at"))
        if key in _qa_comment_cache:
            return {**item, "last_comment": _qa_comment_cache[key]} if _qa_comment_cache[key] else item
        try:
            comments = await asyncio.to_thread(orchestrator.github.get_comments, repo, item["issue_number"])
        except Exception as e:
            logger.warning("QA 대기 코멘트 조회 실패", repo=repo, error=str(e))
            return item
        # 서버가 자동으로 남기는 QA 확인 요청 안내는 건너뛰고 그 앞의 에이전트 코멘트를 보여 준다
        last = next(
            (b[:3000] for b in ((c.get("body") or "").strip() for c in reversed(comments))
             if b and not b.startswith("## ✅ ihatediv QA 확인 요청")),
            "",
        )
        # 오래된 요청이 계속 쌓이지 않도록 일정 크기를 넘으면 비운다
        if len(_qa_comment_cache) > 200:
            _qa_comment_cache.clear()
        _qa_comment_cache[key] = last
        return {**item, "last_comment": last} if last else item

    pending = list(await asyncio.gather(*(with_comment(a) for a in pending)))

    logger.info("QA 확인 대기 목록 조회", count=len(pending))
    return JSONResponse({"approvals": pending})


@app.get("/api/approval/{issue_number}")
async def get_approval_status(issue_number: int, repo: str | None = None, api_key: str = Depends(verify_api_key)):
    """특정 이슈의 QA 확인 요청 상태 조회 (?repo=owner/repo로 저장소를 지정)"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    status = queue.get_approval_status(issue_number, "qa", repo)

    if not status:
        raise HTTPException(status_code=404, detail="QA 확인 요청을 찾을 수 없습니다")

    return JSONResponse({"approval": status})


async def _respond_qa(issue_number: int, request: Request, approved: bool):
    """QA 확인 응답 처리: 종료(approve)→이슈를 닫고 closed, 대기(reject)→pending으로 되돌려 재작업.
    대기로 돌릴 때는 사유를 이슈 코멘트로 남기고 대기 검토를 다시 시작한다"""
    from approval import get_approval_queue

    body = await request.json()
    comment = body.get("comment", "")

    queue = get_approval_queue()
    # 이슈 번호는 저장소마다 겹치므로 화면이 보낸 저장소의 요청만 찾는다 (없으면 가장 최근 요청)
    pending = queue.get_approval_status(issue_number, "qa", body.get("repo"))
    # 대기 중인 요청이 없으면(이미 처리됐거나 취소됨) 단계를 또 옮기지 않는다
    if not pending or pending.get("status") != "pending":
        raise HTTPException(status_code=409, detail="대기 중인 QA 확인 요청이 없습니다")

    repo = body.get("repo") or pending.get("repo") or GITHUB_REPO
    next_stage = "closed" if approved else "pending"

    try:
        await asyncio.to_thread(
            orchestrator.github.replace_label_group, repo, issue_number, "stage/", f"stage/{next_stage}"
        )
        await asyncio.to_thread(
            orchestrator.github.set_issue_state, repo, issue_number, "closed" if approved else "open"
        )
    except Exception as e:
        logger.error("QA 응답 처리 실패", issue_number=issue_number, error=str(e))
        raise HTTPException(status_code=500, detail=f"단계 이동 실패: {str(e)}")

    result = queue.respond_to_approval(issue_number, "qa", approved=approved, comment=comment, repo=pending.get("repo"))
    if approved:
        # 종료한 이슈는 에이전트 기록을 정리한다
        orchestrator.forget_issue(repo, issue_number)

    # 온보딩 이슈를 직접 종료해도 다음 차례(다음 온보딩 또는 기다리던 첫 이슈)로 넘어간다
    if approved:
        try:
            current = await asyncio.to_thread(orchestrator.github.get_issue, repo, issue_number)
            if onboarding.step_of(current.get("body")):
                await orchestrator.finish_onboarding_step(repo, current.get("body"))
        except Exception as e:
            logger.warning("다음 온보딩 진행 실패", repo=repo, error=str(e))

    if not approved:
        reason = comment.strip() or "사유 없음"
        try:
            await asyncio.to_thread(
                orchestrator.github.add_comment, repo, issue_number,
                f"## ↩️ 대기로 이동\n\n대표가 화면을 확인하고 재작업이 필요하다고 판단해 대기 단계로 돌려보냈습니다.\n\n**사유:** {reason}"
            )
        except Exception as e:
            logger.warning("대기 이동 코멘트 실패", error=str(e))

    await manager.broadcast({"type": "issue_updated", "issue_id": issue_number, "repo": repo, "new_stage": next_stage})
    await manager.broadcast({
        "type": "approval_updated",
        "issue": issue_number,
        "repo": repo,
        "status": "approved" if approved else "rejected"
    })

    # 재작업: 대기 검토를 다시 시작한다
    if not approved:
        _start_agent("pending", issue_number, repo)

    logger.info("QA 응답 처리", issue_number=issue_number, approved=approved, next_stage=next_stage)
    return JSONResponse({"status": "success", "approval": result, "new_stage": next_stage})


@app.post("/api/approval/{issue_number}/approve")
async def approve_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """QA 확인 → 종료 (이슈를 닫음)"""
    return await _respond_qa(issue_number, request, approved=True)


@app.post("/api/approval/{issue_number}/reject")
async def reject_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """QA 확인 → 대기 (재작업)"""
    return await _respond_qa(issue_number, request, approved=False)


@app.get("/api/approval/history/{issue_number}")
async def get_approval_history(issue_number: int, repo: str | None = None, api_key: str = Depends(verify_api_key)):
    """이슈의 승인/거부 히스토리 조회"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    history = queue.get_history(issue_number, limit=20, repo=repo)

    return JSONResponse({"history": history, "total": len(history)})


@app.post("/api/approval/request")
async def request_approval(request: Request, api_key: str = Depends(verify_api_key)):
    """승인 요청 생성 (오케스트레이터에서 사용)"""
    from approval import get_approval_queue

    body = await request.json()

    issue_number = body.get("issue_number")
    stage = body.get("stage", "qa")

    if not issue_number:
        raise HTTPException(status_code=400, detail="issue_number는 필수입니다")

    queue = get_approval_queue()
    result = queue.request_approval(issue_number, stage, body.get("repo"))

    return JSONResponse({"status": "success", "approval": result})


# uvicorn 직접 실행은 모든 라우트가 등록된 뒤 파일 맨 끝에서 시작한다
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
