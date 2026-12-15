"""
점검 API: 계정의 저장소마다 버전·열린 PR·최신 PR과 이상 항목(CI, 의존성, 릴리스, 오래된 PR)을 판정해 돌려준다
"""

import asyncio
import os
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from auth import verify_api_key
from common import logger
from orchestrator import orchestrator
from repo_health import LEVELS, assess
from websocket import manager

router = APIRouter()

# 저장소마다 GitHub 호출이 10번 안팎이라 결과를 잠시 함께 쓴다 (화면의 "다시 점검"은 refresh=true로 새로 읽는다)
REPO_HEALTH_CACHE_SECONDS = float(os.getenv("REPO_HEALTH_CACHE_SECONDS", "300"))
# 점검에서 뺄 저장소 이름 (쉼표 구분). 대시보드 자신(ihatediv)은 점검 대상이 아니다. 프로필 저장소(계정명/계정명)는 항상 뺀다
INSPECTION_EXCLUDE = {n.strip() for n in os.getenv("INSPECTION_EXCLUDE", "ihatediv").split(",") if n.strip()}
_cache: dict = {"at": 0.0, "body": None}
_lock = asyncio.Lock()


def _on_broadcast(message: dict):
    """이슈가 종료되면(점검 이슈 자동 종료 등) 점검 결과도 바뀌었을 수 있어 캐시를 비운다"""
    if message.get("type") == "issue_updated" and message.get("new_stage") == "closed":
        _cache["at"] = 0.0


manager.listeners.append(_on_broadcast)


async def _inspect(full_name: str) -> dict:
    """한 저장소 점검 (실패하면 그 저장소만 '경고'로 표시하고 나머지는 계속)"""
    try:
        snap = await asyncio.to_thread(orchestrator.github.repo_snapshot, full_name)
        return assess(snap)
    except Exception as e:
        logger.warning("저장소 점검 실패", repo=full_name, error=str(e))
        return {
            "repo": full_name, "url": f"https://github.com/{full_name}", "version": None, "release": None,
            "open_pull_count": 0, "latest_pull": None, "ci": None, "level": "경고",
            "findings": [{"level": "경고", "text": f"점검하지 못했습니다: {e}"}],
        }


async def _load() -> dict:
    repos = await asyncio.to_thread(orchestrator.github.get_repos)
    # 프로필 README 저장소(계정명/계정명)와 제외 목록은 점검에서 뺀다
    names = [
        r["full_name"] for r in repos
        if r["full_name"].split("/")[0] != r["name"] and r["name"] not in INSPECTION_EXCLUDE
    ]
    results = await asyncio.gather(*(_inspect(n) for n in names))
    # 무거운 등급이 위로, 같으면 이름순
    results.sort(key=lambda r: (LEVELS.index(r["level"]), r["repo"].lower()))
    return {"checked_at": datetime.now(timezone.utc).isoformat(), "repos": results}


@router.get("/api/repo-health")
async def repo_health(refresh: bool = False, api_key: str = Depends(verify_api_key)):
    """저장소 점검 결과 (등급: 심각·경고·주의·정상)"""
    async with _lock:
        fresh = _cache["body"] is not None and time.time() - _cache["at"] < REPO_HEALTH_CACHE_SECONDS
        if refresh or not fresh:
            _cache.update(at=time.time(), body=await _load())
        return _cache["body"]
