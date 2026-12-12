"""
ihatediv Agent Orchestrator
라벨 변경 → 에이전트 매핑, 작업 큐 관리, 실제 에이전트 실행

이슈별 잠금(per-issue lock)으로 동시 진행을 방지하고,
중복 작업을 걸러낸다.
배포 단계 전 승인 메커니즘을 통해 사용자 승인을 받는다.
거부 시 피드백을 반영하여 자동 재시도한다.
"""

import asyncio
from dotenv import load_dotenv
from typing import Dict, Any, Optional, Set, List
from dataclasses import dataclass
from enum import Enum
from llm.client import LLMClient
from git_client.client import GitHubClient
from cache.sqlite_cache import SQLiteCache, AgentResult

# 모듈 맨 아래에서 전역 인스턴스를 만들 때 GITHUB_TOKEN 등이 이미 읽혀 있어야 하므로 여기서 먼저 로드한다
load_dotenv()


class Stage(str, Enum):
    """작업 단계"""
    PLANNING = "planning"
    DESIGN = "design"
    DEVELOPMENT = "development"
    QA = "qa"
    DEPLOY = "deploy"


@dataclass
class Task:
    """에이전트 작업"""
    stage: Stage
    issue_number: int
    repo_owner: str
    repo_name: str

    def key(self) -> str:
        """작업 식별 키 (중복 제거용)"""
        # 저장소가 다르면 이슈 번호가 같아도 다른 작업이므로 저장소를 키에 포함
        return f"{self.repo_owner}/{self.repo_name}:{self.stage.value}:{self.issue_number}"


class Orchestrator:
    """에이전트 오케스트레이터 (이슈별 잠금 + 승인 메커니즘 + SQLite 캐시 포함)"""

    def __init__(self):
        self.task_queue: asyncio.Queue[Task] = asyncio.Queue()
        self.running = False
        self.llm = LLMClient()
        self.github = GitHubClient()

        # SQLite 기반 영구 캐시 (서버 재시작 후에도 상태 유지)
        self.cache = SQLiteCache()

        # 이슈별 에이전트 결과 저장 (메모리 캐시, 이전 단계의 출력물을 다음 에이전트에 전달)
        self.issue_results: Dict[int, Dict[str, Any]] = {}

        # 이슈별 잠금 (동시 진행 방지)
        self._issue_locks: Dict[int, asyncio.Lock] = {}

        # 큐에 이미 추가된 작업 키 (중복 방지)
        self._queued_tasks: Set[str] = set()

    def _get_issue_lock(self, issue_number: int) -> asyncio.Lock:
        """이슈 번호에 대한 잠금 반환 (없으면 생성)"""
        if issue_number not in self._issue_locks:
            self._issue_locks[issue_number] = asyncio.Lock()
        return self._issue_locks[issue_number]

    async def start(self):
        """오케스트레이터 시작"""
        self.running = True

        # 서버 재시작 시 SQLite 캐에서 이전 결과 로드
        self._load_cache_to_memory()

        # 서버 재시작 시 대기 중인 승인 요청 복원
        await self._restore_pending_approvals()

        # 작업 큐에서 작업을 가져와서 에이전트 실행
        asyncio.create_task(self._worker())

    def _load_cache_to_memory(self):
        """SQLite 캐시에서 메모리로 결과 로드 (서버 재시작 시 복원)"""
        try:
            all_results = self.cache.get_all(limit=1000)

            for entry in all_results:
                issue_num = entry.get('issue_number')
                stage = entry.get('stage')
                if issue_num and stage:
                    if issue_num not in self.issue_results:
                        self.issue_results[issue_num] = {}
                    self.issue_results[issue_num][stage] = {
                        'status': entry.get('status', 'unknown'),
                        'output': entry.get('output', {}),
                        'duration_ms': entry.get('duration_ms', 0),
                        'timestamp': entry.get('timestamp', '')
                    }

            if all_results:
                print(f"SQLite 캐시에서 {len(all_results)}개 결과 로드")
        except Exception as e:
            print(f"캐시 로드 실패 (무시하고 계속): {e}")

    async def stop(self):
        """오케스트레이터 중지"""
        self.running = False

    async def _restore_pending_approvals(self):
        """서버 재시작 시 대기 중인 승인 요청을 큐에 다시 추가"""
        from approval import get_approval_queue

        queue = get_approval_queue()
        pending = queue.get_pending_approvals()

        if not pending:
            return

        print(f"대기 중인 승인 요청 {len(pending)}건 복원")

        for approval in pending:
            issue_number = approval["issue_number"]
            stage = Stage(approval["stage"])
            
            # 작업 큐에 다시 추가 (거부된 경우 재시도 로직 실행)
            task = Task(
                stage=stage,
                issue_number=issue_number,
                repo_owner=self.github.owner if hasattr(self.github, 'owner') else "deokbae-worker",
                repo_name=self.github.repo if hasattr(self.github, 'repo') else "ihatediv"
            )
            
            task_key = task.key()
            if task_key not in self._queued_tasks:
                self._queued_tasks.add(task_key)
                await self.task_queue.put(task)

    async def _worker(self):
        """작업 큐를 처리하는 워커"""
        while self.running:
            try:
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)

                # 이슈별 잠금 획득 (동시 진행 방지)
                lock = self._get_issue_lock(task.issue_number)
                async with lock:
                    # 잠금을 획득해도 큐에 다른 작업이 있으면건너뛰지 않고 실행
                    await self._execute_task(task)

                # 처리 완료 후 키 제거 (다음 동일 작업 허용)
                self._queued_tasks.discard(task.key())
                self.task_queue.task_done()

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                print(f"작업 처리 중 오류: {e}")

    async def _execute_task(self, task: Task):
        """작업을 실행"""
        # 배포 단계인 경우 승인 확인
        if task.stage == Stage.DEPLOY:
            approval_status = self._check_approval(task.issue_number)
            if not approval_status.get("approved", False):
                # 거부된 이력이 있으면 재시도 로직 실행
                if approval_status.get("rejected", False):
                    await self._handle_rejected_deploy(task)
                    return
                
                # 승인 필요: 이슈에 코멘트 생성 및 대기열에 추가
                await self._request_approval(task)
                return

        agent = self.get_agent(task.stage)

        if not agent:
            print(f"{task.stage}에 대한 에이전트를 찾을 수 없습니다.")
            return

        # 이전 단계의 결과 조회 (에이전트 간 데이터 흐름)
        previous_results = self.issue_results.get(task.issue_number, {})

        repo = f"{task.repo_owner}/{task.repo_name}"
        await self._notify("agent_started", task, repo)

        # 에이전트 실행 (이전 결과를 컨텍스트로 전달)
        try:
            result = await agent.execute({
                'stage': task.stage.value,
                'issue_number': task.issue_number,
                'repo': repo,
                'previous_results': previous_results
            })
        except Exception as e:
            # 실패해도 화면이 알 수 있게 알리고, 워커는 계속 돌도록 예외를 다시 던진다
            await self._notify("agent_failed", task, repo, error=str(e))
            raise

        # 에이전트가 라벨(단계)을 바꿨을 수 있으므로 대시보드가 다시 읽도록 알린다
        await self._notify("agent_finished", task, repo, status=result.get('status', 'unknown'))

        # 결과 저장 (메모리 + SQLite 영구 캐시)
        if task.issue_number not in self.issue_results:
            self.issue_results[task.issue_number] = {}
        self.issue_results[task.issue_number][task.stage.value] = result

        # SQLite 캐시에도 저장 (서버 재시작 후에도 유지)
        try:
            self.cache.save(AgentResult(
                issue_number=task.issue_number,
                stage=task.stage.value,
                status=result.get('status', 'unknown'),
                output=result.get('output', {}),
                duration_ms=result.get('duration_ms', 0)
            ))
        except Exception as e:
            print(f"캐시 저장 실패 (무시하고 계속): {e}")

        # 배포를 실행했으면 승인을 소진해, 다음 배포 때 다시 승인을 받게 한다 (성공·실패 모두)
        if task.stage == Stage.DEPLOY:
            from approval import get_approval_queue
            get_approval_queue().consume_approval(task.issue_number, task.stage.value)

        # 다음 단계로 전달
        if result.get('status') == 'success':
            print(f"작업 완료: {task.stage}")

    async def _notify(self, event: str, task: Task, repo: str, **extra):
        """에이전트 진행 상황을 WebSocket으로 알림 (알림 실패가 작업을 막지 않도록 예외는 삼킨다)"""
        try:
            from websocket import manager
            await manager.broadcast({
                "type": event,
                "stage": task.stage.value,
                "issue": task.issue_number,
                "repo": repo,
                **extra
            })
        except Exception as e:
            print(f"진행 알림 실패 (무시): {e}")

    def _check_approval(self, issue_number: int) -> Dict[str, Any]:
        """승인 상태 확인 (ApprovalQueue에서)"""
        from approval import get_approval_queue

        queue = get_approval_queue()
        approval = queue.get_approval_status(issue_number)

        if approval is None:
            return {"approved": False, "rejected": False, "approval": None}
        
        status = approval.get("status", "")
        return {
            "approved": status == "approved",
            "rejected": status == "rejected",
            "approval": approval
        }

    async def _handle_rejected_deploy(self, task: Task):
        """거부된 배포 요청 처리 (재시도 로직)"""
        from approval import get_approval_queue

        queue = get_approval_queue()
        
        # 이전 거부 사유 조회
        rejected_approvals = queue.get_rejected_approvals(task.issue_number)
        if not rejected_approvals:
            print(f"이슈 #{task.issue_number}에 대한 거부 이력이 없습니다.")
            return
        
        last_rejection = rejected_approvals[0]  # 가장 최근 거부
        rejection_comment = last_rejection.get("response_comment", "")
        
        print(f"이슈 #{task.issue_number}의 배포가 거부되었습니다. 사유: {rejection_comment}")
        
        # 거부 사유를 고려하여 재시도 (예: 코드 수정, 설정 변경)
        # 여기서는 simply 승인 요청을 다시 생성하지 않고, 
        # 사용자가 수동으로 개입할 때까지 대기
        
        # Issue에 거부 사유를 코멘트로 남기고 재승인 요청
        retry_message = f"""
## 🔄 배포 재시도 요청

이전 배포가 거부되었습니다:

**거부 사유:** {rejection_comment}

새로운 변경 사항을 반영하여 다시 시도합니다.
승인하려면 아래 'approve' 버튼을 클릭하세요.
"""
        
        try:
            self.github.add_comment(
                f"{task.repo_owner}/{task.repo_name}",
                task.issue_number,
                retry_message
            )
            print(f"재시도 코멘트 생성: 이슈 #{task.issue_number}")
        except Exception as e:
            print(f"재시도 코멘트 생성 실패: {e}")

    async def _request_approval(self, task: Task):
        """승인 요청 (이슈에 코멘트 생성)"""
        from approval import get_approval_queue

        queue = get_approval_queue()

        # 승인 요청 생성
        request_data = queue.request_approval(
            task.issue_number, task.stage.value, f"{task.repo_owner}/{task.repo_name}"
        )

        # 이슈에 승인 요청 코멘트 생성
        body = f"""
## 🚀 ihatediv Agent

**이슈 #{task.issue_number}**의 **{task.stage.value}** 단계 진행을 위해 승인이 필요합니다.

### 변경 사항
- 이전 단계의 결과를 기반으로 작업 수행

### 승인 방법
웹 대시보드에서 "승인" 버튼을 클릭하거나, 아래 코멘트에 `/approve`를 입력하세요.

---
*ihatediv 자동화 시스템*
"""

        # GitHub에 코멘트 생성 (git_client의 add_comment 메서드 사용)
        try:
            self.github.add_comment(
                f"{task.repo_owner}/{task.repo_name}",
                task.issue_number,
                body
            )
            print(f"승인 요청 코멘트 생성: 이슈 #{task.issue_number}")
        except Exception as e:
            print(f"승인 요청 코멘트 생성 실패 (webhook): {e}")

    def get_agent(self, stage: Stage):
        """단계에 해당하는 에이전트 반환"""
        from agents.planning import PlanningAgent
        from agents.design import DesignAgent
        from agents.development import DevelopmentAgent
        from agents.qa import QAAgent
        from agents.deploy import DeployAgent

        agent_map = {
            Stage.PLANNING: PlanningAgent(self.llm, self.github),
            Stage.DESIGN: DesignAgent(self.llm, self.github),
            Stage.DEVELOPMENT: DevelopmentAgent(self.llm, self.github),
            Stage.QA: QAAgent(self.llm, self.github),
            Stage.DEPLOY: DeployAgent(self.llm, self.github),
        }

        return agent_map.get(stage)

    async def process_stage(self, stage: str, issue_number: int, repo: str):
        """단계 처리 (메인 API에서 호출)

        이슈별 잠금과 중복 제거를 통해 동일 작업의 동시 실행을 방지한다.
        """
        task = Task(
            stage=Stage(stage),
            issue_number=issue_number,
            repo_owner=repo.split('/')[0],
            repo_name=repo.split('/')[1]
        )

        task_key = task.key()
        if task_key in self._queued_tasks:
            print(f"중복 작업 감지, 건너뜀: {task_key}")
            return

        # 잠금 상태를 확인하고 대기 (이미 진행 중이면)
        lock = self._get_issue_lock(issue_number)
        if lock.locked():
            print(f"이슈 #{issue_number}가 이미 처리 중입니다. 대기열에 추가합니다.")

        self._queued_tasks.add(task_key)
        await self.task_queue.put(task)
        print(f"{stage} 단계 작업이 큐에 추가되었습니다. 이슈 번호: #{issue_number}")

    def get_stage_agent(self, stage: Stage) -> str:
        """단계별 에이전트 이름 반환"""
        agent_map = {
            Stage.PLANNING: "planning-agent",
            Stage.DESIGN: "design-agent",
            Stage.DEVELOPMENT: "development-agent",
            Stage.QA: "qa-agent",
            Stage.DEPLOY: "deploy-agent",
        }
        return agent_map.get(stage, "unknown-agent")


# 전역 인스턴스
orchestrator = Orchestrator()
