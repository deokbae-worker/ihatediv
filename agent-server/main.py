"""
ihatediv Agent Server - FastAPI 앱
앱을 만들고 시작·종료(오케스트레이터)를 처리하며, 기능별 라우터(routers/)를 연결한다
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from common import APP_VERSION, logger
from health import get_health_status
from orchestrator import orchestrator
from routers import approvals, github_webhook, inspection, issues, system

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """서버 시작 시 오케스트레이터를 켜고, 종료 시 멈춘다 (on_event 대신 lifespan 사용)"""
    logger.info("Agent Server 시작", version=APP_VERSION)
    await orchestrator.start()
    # 주기적으로 저장소를 점검해 이상 항목을 스스로 이슈로 등록한다 (대표가 점검 탭에서 누르지 않아도 되게)
    auto_inspect = asyncio.create_task(inspection.auto_inspect_loop())

    # 헬스 체크 (동기 함수라 스레드에서 실행해 이벤트 루프를 막지 않는다)
    health = await asyncio.to_thread(get_health_status)
    logger.info("시작 헬스 체크", **health)

    yield  # 이 시점부터 요청을 받는다

    logger.info("Agent Server 종료")
    auto_inspect.cancel()
    await orchestrator.stop()


app = FastAPI(title="ihatediv Agent Server", version=APP_VERSION, lifespan=lifespan)

# 기능별 라우터 연결 (경로는 그대로: /api/*, /health*, /ws, /webhook/github)
for module in (system, issues, approvals, inspection, github_webhook):
    app.include_router(module.router)


# uvicorn 직접 실행은 모든 라우트가 등록된 뒤 파일 맨 끝에서 시작한다
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
