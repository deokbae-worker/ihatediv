"""
ihatediv Agent Orchestrator
라벨 변경 → 에이전트 매핑, 작업 큐 관리
"""

import asyncio
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class Stage(str, Enum):
    """작업 단계"""
    PLANNING = "planning"
    DESIGN = "design"
    FRONTEND = "frontend"
    BACKEND = "backend"
    QA = "qa"
    DEPLOY = "deploy"


@dataclass
class Task:
    """에이전트 작업"""
    stage: Stage
    issue_number: int
    repo_owner: str
    repo_name: str


class Orchestrator:
    """에이전트 오케스트레이터"""
    
    def __init__(self):
        self.task_queue: asyncio.Queue[Task] = asyncio.Queue()
        self.running = False
    
    async def start(self):
        """오케스트레이터 시작"""
        self.running = True
        # TODO: 작업 큐에서 작업을 가져와서 에이전트 실행
        pass
    
    async def stop(self):
        """오케스트레이터 중지"""
        self.running = False
    
    async def enqueue_task(self, task: Task):
        """작업 큐에 추가"""
        await self.task_queue.put(task)
    
    async def process_next_task(self) -> Optional[Task]:
        """다음 작업 처리"""
        try:
            task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)
            # TODO: 해당 단계의 에이전트 실행
            return task
        except asyncio.TimeoutError:
            return None
    
    def get_stage_agent(self, stage: Stage) -> str:
        """단계별 에이전트 이름 반환"""
        agent_map = {
            Stage.PLANNING: "planning-agent",
            Stage.DESIGN: "design-agent",
            Stage.FRONTEND: "frontend-agent",
            Stage.BACKEND: "backend-agent",
            Stage.QA: "qa-agent",
            Stage.DEPLOY: "deploy-agent",
        }
        return agent_map.get(stage, "unknown-agent")


# глобальный 인스턴스
orchestrator = Orchestrator()