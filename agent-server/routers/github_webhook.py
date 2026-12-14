"""
GitHub 웹훅: stage/* 라벨 이벤트를 받아 그 단계의 에이전트를 시작한다 (현재 운영은 tailnet 전용이라 쓰지 않음)
"""

import json
import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

import common
from common import logger
from webhook import verify_github_signature
from websocket import manager

router = APIRouter()


# 환경 변수
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")


@router.post("/webhook/github")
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
    common.start_agent(stage, issue_number, repo_full_name)

    # WebSocket으로 클라이언트에 알림 (저장소 포함: 번호가 저장소마다 겹치므로)
    await manager.broadcast({
        "type": "stage_changed",
        "stage": stage,
        "issue": issue_number,
        "repo": repo_full_name
    })
    
    
    return JSONResponse({
        "status": "accepted",
        "stage": stage,
        "issue": issue_number
    })
