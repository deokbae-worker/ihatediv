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
        # 연결 유지 (클라이언트는 메시지发送하지 않음, 수신만)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)