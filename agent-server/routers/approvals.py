"""
QA 확인 API: QA 대기 목록, 종료(이슈 닫힘)·대기(재작업) 응답, 승인 이력
"""

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

import common
import onboarding
from auth import verify_api_key
from common import logger
from orchestrator import orchestrator
from websocket import manager

router = APIRouter()


# QA 대기 요청별 마지막 에이전트 코멘트 ((저장소, 번호, 요청 시각) → 본문)
_qa_comment_cache: dict = {}


@router.get("/api/approvals")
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


@router.get("/api/approval/{issue_number}")
async def get_approval_status(issue_number: int, repo: str | None = None, api_key: str = Depends(verify_api_key)):
    """특정 이슈의 QA 확인 요청 상태 조회 (?repo=owner/repo로 저장소를 지정)"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    status = queue.get_approval_status(issue_number, "qa", repo)

    if not status:
        raise HTTPException(status_code=404, detail="QA 확인 요청을 찾을 수 없어요")

    return JSONResponse({"approval": status})


async def _respond_qa(issue_number: int, request: Request, approved: bool):
    """QA 확인 응답 처리: 종료(approve)→이슈를 닫고 closed, 대기(reject)→pending으로 되돌려 재작업.
    대기로 돌릴 때는 사유를 이슈 코멘트로 남기고 개발을 다시 시작한다"""
    from approval import get_approval_queue

    body = await common.read_json(request)
    comment = body.get("comment", "")

    queue = get_approval_queue()
    # 이슈 번호는 저장소마다 겹치므로 화면이 보낸 저장소의 요청만 찾는다 (없으면 가장 최근 요청)
    pending = queue.get_approval_status(issue_number, "qa", body.get("repo"))
    # 대기 중인 요청이 없으면(이미 처리됐거나 취소됨) 단계를 또 옮기지 않는다
    if not pending or pending.get("status") != "pending":
        raise HTTPException(status_code=409, detail="대기 중인 QA 확인 요청이 없어요")

    repo = body.get("repo") or pending.get("repo") or common.GITHUB_REPO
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
                f"## ↩️ 대기로 돌려보냈어요\n\n대표가 화면을 확인하고 재작업이 필요하다고 판단해 대기 단계로 돌려보냈어요.\n\n**사유:** {reason}"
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

    # 재작업: 대기를 거쳐 개발을 다시 시작한다 (개발자가 사유를 읽고 고친다)
    if not approved:
        common.start_agent("pending", issue_number, repo)

    logger.info("QA 응답 처리", issue_number=issue_number, approved=approved, next_stage=next_stage)
    return JSONResponse({"status": "success", "approval": result, "new_stage": next_stage})


@router.post("/api/approval/{issue_number}/approve")
async def approve_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """QA 확인 → 종료 (이슈를 닫음)"""
    return await _respond_qa(issue_number, request, approved=True)


@router.post("/api/approval/{issue_number}/reject")
async def reject_issue(issue_number: int, request: Request, api_key: str = Depends(verify_api_key)):
    """QA 확인 → 대기 (재작업)"""
    return await _respond_qa(issue_number, request, approved=False)


@router.get("/api/approval/history/{issue_number}")
async def get_approval_history(issue_number: int, repo: str | None = None, api_key: str = Depends(verify_api_key)):
    """이슈의 승인/거부 히스토리 조회"""
    from approval import get_approval_queue

    queue = get_approval_queue()
    history = queue.get_history(issue_number, limit=20, repo=repo)

    return JSONResponse({"history": history, "total": len(history)})


@router.post("/api/approval/request")
async def request_approval(request: Request, api_key: str = Depends(verify_api_key)):
    """승인 요청 생성 (오케스트레이터에서 사용)"""
    from approval import get_approval_queue

    body = await common.read_json(request)

    issue_number = body.get("issue_number")
    stage = body.get("stage", "qa")

    if not issue_number:
        raise HTTPException(status_code=400, detail="issue_number는 필수입니다")

    queue = get_approval_queue()
    result = queue.request_approval(issue_number, stage, body.get("repo"))

    return JSONResponse({"status": "success", "approval": result})
