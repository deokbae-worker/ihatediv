"""
ihatediv Agent Server - FastAPI Application
GitHub 웹훅을 받아서 에이전트를 트리거하는 오케스트레이터
"""

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
import os
import json
import asyncio
from dotenv import load_dotenv
from websocket import manager
from orchestrator import Orchestrator, Stage

load_dotenv()

app = FastAPI(title="ihatediv Agent Server", version="1.0.0")

# 환경 변수
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "deokbae-worker/ihatediv")
LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/v1")

# 오케스트레이터 초기화 및 시작
orchestrator = Orchestrator()


@app.on_event("startup")
async def startup_event():
    """서버 시작 시 오케스트레이터 초기화"""
    await orchestrator.start()


@app.on_event("shutdown")
async def shutdown_event():
    """서버 종료 시 오케스트레이터 중지"""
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
    """
    body = await request.json()
    
    # 라벨 변경 이벤트만 처리
    if body.get("action") != "labeled":
        return JSONResponse({"status": "ignored", "reason": "not a label event"})
    
    # 라벨에서 단계 추출 (stage/planning, stage/design, etc.)
    label = body.get("label", {}).get("name", "")
    if not label.startswith("stage/"):
        return JSONResponse({"status": "ignored", "reason": "not a stage label"})
    
    stage = label.replace("stage/", "")
    issue_number = body.get("issue", {}).get("number")
    repo_owner = body.get("repository", {}).get("owner", {}).get("login")
    repo_name = body.get("repository", {}).get("name")
    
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
    
    return JSONResponse({
        "status": "accepted",
        "stage": stage,
        "issue": issue_number
    })


@app.get("/api/issues")
async def get_issues():
    """이슈 목록 조회 (대시보드용)"""
    try:
        issues = orchestrator.github.get_issues(GITHUB_REPO, state="open")
        
        # 각 이슈를 단계별 카드로 변환
        result = []
        for issue in issues:
            # stage/* 라벨에서 단계 추출
            stage = "planning"  # 기본값
            for label in issue.get("labels", []):
                if label.startswith("stage/"):
                    stage = label.replace("stage/", "")
                    break
            
            result.append({
                "id": issue["number"],
                "title": issue["title"],
                "stage": stage,
                "labels": issue.get("labels", [])
            })
        
        return JSONResponse({"issues": result})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"이슈 조회 실패: {str(e)}")


@app.post("/api/update-stage")
async def update_stage(request: Request):
    """이슈 단계 변경 (드래그 앤 드롭)"""
    body = await request.json()
    
    issue_id = body.get("issue_id")
    new_stage = body.get("stage")  # planning, design, development, qa, deploy
    
    if not issue_id or not new_stage:
        raise HTTPException(status_code=400, detail="issue_id와 stage는 필수입니다")
    
    # 유효한 단계인지 확인
    valid_stage = new_stage in ["planning", "design", "development", "qa", "deploy"]
    if not valid_stage:
        raise HTTPException(status_code=400, detail="유효하지 않은 단계입니다")
    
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
        
        return JSONResponse({
            "status": "success",
            "issue_id": issue_id,
            "new_stage": new_stage,
            "message": f"이슈 #{issue_id}의 단계가 {new_stage}(으)로 변경되었습니다"
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"단계 변경 실패: {str(e)}")


@app.get("/health")
async def health():
    """헬스 체크"""
    return {"status": "healthy"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 연결 (실시간 업데이트)"""
    await manager.connect(websocket)
    try:
        while True:
            # 클라이언트로부터 메시지 수신 (양방향 통신)
            data = await websocket.receive_text()
            # TODO: 받은 메시지 처리 (예: 상태 요청)
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.websocket("/ws/updates")
async def websocket_updates(websocket: WebSocket):
    """실시간 업데이트 전용 WebSocket"""
    await manager.connect(websocket)
    try:
        # 연결 유지 (클라이언트는 메시지전송하지 않음, 수신만)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
