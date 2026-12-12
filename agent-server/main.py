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
from dotenv import load_dotenv
from websocket import manager
from orchestrator import Orchestrator, Stage
from webhook import verify_github_signature
from logger import get_logger
from health import get_health_status
from notification import get_notification_manager

load_dotenv()

app = FastAPI(title="ihatediv Agent Server", version="1.0.0")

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

# 오케스트레이터 초기화 및 시작
orchestrator = Orchestrator()


@app.on_event("startup")
async def startup_event():
    """서버 시작 시 오케스트레이터 초기화"""
    logger.info("Agent Server 시작", version="1.0.0")
    await orchestrator.start()
    
    # 헬스 체크 및 알림 전송 (서버 시작)
    health = get_health_status()
    logger.info("시작 헬스 체크", **health)

@app.on_event("shutdown")
async def shutdown_event():
    """서버 종료 시 오케스트레이터 중지"""
    logger.info("Agent Server 종료")
    await orchestrator.stop()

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
    
    # 서명 검증
    if GITHUB_WEBHOOK_SECRET:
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
    
    # 작업 큐에 추가 및 에이전트 트리거 (비동기로)
    asyncio.create_task(
        orchestrator.process_stage(
            stage=stage,
            issue_number=issue_number,
            repo=f"{repo_owner}/{repo_name}"
        )
    )
    
    # WebSocket으로 클라이언트에 알림
    await manager.broadcast({
        "type": "stage_changed",
        "stage": stage,
        "issue": issue_number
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
        repos = orchestrator.github.get_repos()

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

    if not repo:
        raise HTTPException(status_code=400, detail="repo는 필수입니다")

    if not title:
        raise HTTPException(status_code=400, detail="title은 필수입니다")

    logger.info("이슈 생성 요청", repo=repo, title=title)

    try:
        # GitHubClient로 이슈 생성 (PyGithub)
        issue = orchestrator.github.create_issue(repo, title, description)

        logger.info("이슈 생성 완료", repo=repo, number=issue.get("number"))

        # WebSocket으로 이슈 생성 알림 (다른 클라이언트 대시보드 갱신용)
        await manager.broadcast({
            "type": "issue_created",
            "repo": repo,
            "number": issue.get("number")
        })

        return JSONResponse({
            "status": "success",
            "issue": issue
        })

    except Exception as e:
        logger.error("이슈 생성 실패", repo=repo, error=str(e))
        raise HTTPException(status_code=500, detail=f"이슈 생성 실패: {str(e)}")


@app.get("/api/issues", response_model=IssueListResponse)
async def get_issues(api_key: str = Depends(verify_api_key)):
    """이슈 목록 조회 (대시보드용, 멀티 리포지토리 지원)"""
    logger.info("이슈 목록 조회 요청", repos=GITHUB_REPOS)

    try:
        all_issues = []

        # 각 저장소에서 이슈 조회 및 집계
        for repo in GITHUB_REPOS:
            try:
                issues = orchestrator.github.get_issues(repo, state="open")

                for issue in issues:
                    labels = issue.get("labels", [])

                    # stage/* 라벨에서 단계 추출
                    stage = "pending"  # 기본값 (대기)
                    for label in labels:
                        if label.startswith("stage/"):
                            stage = label.replace("stage/", "")
                            break

                    # priority/* 라벨에서 우선순위 추출
                    priority = "보통"  # 기본값
                    for label in labels:
                        if label.startswith("priority/"):
                            priority = label.replace("priority/", "")
                            break

                    all_issues.append({
                        "id": issue["number"],
                        "title": issue["title"],
                        "stage": stage,
                        "repo": issue.get("repo", repo),
                        "priority": priority,
                        "labels": labels
                    })
            except Exception as repo_error:
                # 특정 저장소 조회 실패 시 로그만 남기고 계속 진행
                logger.warning("저장소 이슈 조회 실패", repo=repo, error=str(repo_error))
                continue

        logger.info("이슈 목록 조회 완료", count=len(all_issues), repos=len(GITHUB_REPOS))
        return JSONResponse({"issues": all_issues, "repos": GITHUB_REPOS})

    except Exception as e:
        logger.error("이슈 목록 조회 실패", error=str(e))
        raise HTTPException(status_code=500, detail=f"이슈 조회 실패: {str(e)}")

@app.post("/api/update-stage", response_model=StageUpdateResponse)
async def update_stage(request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 단계 변경 (드래그 앤 드롭)"""
    body = await request.json()
    
    issue_id = body.get("issue_id")
    new_stage = body.get("stage")  # planning, design, development, qa, deploy
    
    if not issue_id or not new_stage:
        raise HTTPException(status_code=400, detail="issue_id와 stage는 필수입니다")
    
    # 유효한 단계인지 확인 (10단계 시스템)
    valid_stages = ["pending", "kickoff", "planning", "design", "development", "qa", "deploy", "confirm", "review", "closed"]
    if new_stage not in valid_stages:
        raise HTTPException(status_code=400, detail="유효하지 않은 단계입니다")
    
    logger.info("단계 변경 요청", issue_id=issue_id, new_stage=new_stage)
    
    try:
        # GitHub에서 이슈 조회 (확인용)
        issue = orchestrator.github.get_issue(GITHUB_REPO, issue_id)
        
        # 라벨에서 기존 stage/* 제거, 새 stage/* 추가
        current_labels = issue.get("labels", [])
        # 'stage'로 시작하는 모든 라벨 제거
        new_labels = [l for l in current_labels if not l.startswith("stage/")]
        # 새 단계 라벨 추가
        new_labels.append(f"stage/{new_stage}")
        
        # 라벨 업데이트 (제거 + 추가)
        for label in current_labels:
            if label.startswith("stage/"):
                orchestrator.github.remove_label(GITHUB_REPO, issue_id, label)
        
        orchestrator.github.add_labels(GITHUB_REPO, issue_id, new_labels)
        
        # WebSocket으로 업데이트 알림
        await manager.broadcast({
            "type": "issue_updated",
            "issue_id": issue_id,
            "new_stage": new_stage
        })
        
        # 오케스트레이터에 단계 변경 알림 (에이전트 할당 트리거)
        asyncio.create_task(
            orchestrator.process_stage(
                stage=new_stage,
                issue_number=issue_id,
                repo=GITHUB_REPO
            )
        )
        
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

@app.get("/health")
async def health():
    """전체 헬스 체크 (컴포넌트 상태 및 외부 API 연결 확인)"""
    logger.info("헬스 체크 요청")
    
    health_status = get_health_status()
    status_code = 200 if health_status["status"] == "healthy" else 503
    
    return JSONResponse(
        status_code=status_code,
        content=health_status
    )

@app.get("/health/llm")
async def health_llm():
    """LLM 서비스 헬스 체크"""
    from health import check_llm_connection
    
    llm_status = check_llm_connection()
    status_code = 200 if llm_status["status"] == "healthy" else 503
    
    return JSONResponse(
        status_code=status_code,
        content=llm_status
    )

@app.get("/health/github")
async def health_github():
    """GitHub API 헬스 체크 (Rate limit 정보 포함)"""
    from health import check_github_connection
    
    github_status = check_github_connection()
    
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
    overall_health = get_health_status()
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
    """WebSocket 연결 (실시간 업데이트)"""
    await manager.connect(websocket)
    logger.info("WebSocket 클라이언트 연결됨")
    
    try:
        while True:
            # 클라이언트로부터 메시지 수신 (양방향 통신)
            data = await websocket.receive_text()
            
            # 받은 메시지 처리 (예: 상태 요청)
            try:
                message = json.loads(data)
                
                #ping 응답
                if message.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            
            except json.JSONDecodeError:
                logger.warning("잘못된 JSON 메시지 수신", message=data)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("WebSocket 클라이언트 연결 해제")

@app.websocket("/ws/updates")
async def websocket_updates(websocket: WebSocket):
    """실시간 업데이트 전용 WebSocket"""
    await manager.connect(websocket)
    
    try:
        # 연결 유지 (클라이언트는 메시지 전송하지 않음, 수신만)
        while True:
            await websocket.receive_text()
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

# ============================================================================
# 승인 메커니즘 API (Approval Mechanism)
# ============================================================================

@app.get("/api/approvals")
async def get_approvals(api_key: str = Depends(verify_api_key)):
    """대기 중인 승인 요청 목록 (FIFO)"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    pending = queue.get_pending_approvals()

    logger.info("승인 요청 목록 조회", count=len(pending))
    return JSONResponse({"approvals": pending})


@app.get("/api/approval/{issue_number}")
async def get_approval_status(issue_number: int, api_key: str = Depends(verify_api_key)):
    """특정 이슈의 승인 상태 조회"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    status = queue.get_approval_status(issue_number)

    if not status:
        raise HTTPException(status_code=404, detail="승인 요청을 찾을 수 없습니다")

    return JSONResponse({"approval": status})


@app.post("/api/approval/{issue_number}/approve")
async def approve_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 승인"""
    from approval import get_approval_queue

    body = await request.json()
    comment = body.get("comment", "")

    queue = get_approval_queue()
    result = queue.respond_to_approval(issue_number, "deploy", approved=True, comment=comment)

    # WebSocket으로 업데이트 알림
    await manager.broadcast({
        "type": "approval_updated",
        "issue": issue_number,
        "status": "approved"
    })

    logger.info("승인 처리", issue_number=issue_number, comment=comment)
    return JSONResponse({"status": "success", "approval": result})


@app.post("/api/approval/{issue_number}/reject")
async def reject_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """이슈 거부"""
    from approval import get_approval_queue

    body = await request.json()
    comment = body.get("comment", "")

    queue = get_approval_queue()
    result = queue.respond_to_approval(issue_number, "deploy", approved=False, comment=comment)

    # WebSocket으로 업데이트 알림
    await manager.broadcast({
        "type": "approval_updated",
        "issue": issue_number,
        "status": "rejected"
    })

    logger.info("승인 거부", issue_number=issue_number, comment=comment)
    return JSONResponse({"status": "success", "approval": result})


@app.get("/api/approval/history/{issue_number}")
async def get_approval_history(issue_number: int, api_key: str = Depends(verify_api_key)):
    """이슈의 승인/거부 히스토리 조회"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    history = queue.get_history(issue_number, limit=20)

    return JSONResponse({"history": history, "total": len(history)})


@app.post("/api/approval/request")
async def request_approval(request: Request):
    """승인 요청 생성 (오케스트레이터에서 사용)"""
    from approval import get_approval_queue

    body = await request.json()

    issue_number = body.get("issue_number")
    stage = body.get("stage", "deploy")

    if not issue_number:
        raise HTTPException(status_code=400, detail="issue_number는 필수입니다")

    queue = get_approval_queue()
    result = queue.request_approval(issue_number, stage)

    return JSONResponse({"status": "success", "approval": result})
