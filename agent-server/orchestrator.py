"""
ihatediv Agent Orchestrator
라벨 변경 → 에이전트 매핑, 작업 큐 관리, 실제 에이전트 실행

이슈별 잠금(per-issue lock)으로 동시 진행을 방지하고,
중복 작업을 걸러낸다.
배포가 끝나면 이슈를 확인 단계로 옮기고 대표에게 승인·반려를 요청한다.
승인하면 종료, 반려하면 재고 단계로 이동한다(main.py의 승인 API가 처리).
에이전트가 단계 라벨을 바꾸면(예: 기획→디자인) 웹훅 없이도 다음 에이전트를 이어서 실행한다.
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
    CONFIRM = "confirm"  # 에이전트 없음: 대표에게 승인·반려를 요청하는 단계


# 같은 이슈가 같은 단계를 연쇄로 다시 도는 최대 횟수 (QA FAIL → 개발 → QA 무한 반복 방지)
MAX_CHAIN_PER_STAGE = 3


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
    """에이전트 오케스트레이터 (이슈별 잠금 + 확인 단계 승인 + SQLite 캐시 포함)"""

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

        # 연쇄 실행 횟수 (저장소#이슈:단계 → 횟수). 사용자가 직접 단계를 옮기면 그 이슈의 횟수를 지운다
        self._chain_counts: Dict[str, int] = {}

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
        repo = f"{task.repo_owner}/{task.repo_name}"

        # 확인 단계: 에이전트 없이 대표에게 승인·반려를 요청만 한다
        if task.stage == Stage.CONFIRM:
            await self._request_confirmation(task, repo)
            return

        agent = self.get_agent(task.stage)

        if not agent:
            print(f"{task.stage}에 대한 에이전트를 찾을 수 없습니다.")
            return

        # 이전 단계의 결과 조회 (에이전트 간 데이터 흐름)
        previous_results = self.issue_results.get(task.issue_number, {})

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

        if result.get('status') == 'success':
            print(f"작업 완료: {task.stage}")

        await self._advance(task, repo, result)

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

    async def _advance(self, task: Task, repo: str, result: Dict[str, Any]):
        """에이전트가 끝난 뒤 다음으로 넘어간다.

        - 배포가 성공하면 확인 단계로 옮기고 승인을 요청한다.
        - 그 밖에는 에이전트가 바꾼 단계 라벨을 읽어, 에이전트가 있는 단계면 이어서 실행한다
          (웹훅이 없어도 기획→디자인→개발→QA 흐름이 이어지도록).
        """
        try:
            if task.stage == Stage.DEPLOY:
                if result.get('status') == 'success':
                    await asyncio.to_thread(
                        self.github.replace_label_group, repo, task.issue_number, "stage/", "stage/confirm"
                    )
                    await self._broadcast_stage(task.issue_number, repo, "confirm")
                    await self._request_confirmation(
                        Task(Stage.CONFIRM, task.issue_number, task.repo_owner, task.repo_name), repo
                    )
                return

            issue = await asyncio.to_thread(self.github.get_issue, repo, task.issue_number)
            current = next((l.split("/", 1)[1] for l in issue.get("labels", []) if l.startswith("stage/")), None)
            if current and current != task.stage.value and current in {s.value for s in Stage}:
                await self.process_stage(current, task.issue_number, repo, chained=True)
        except Exception as e:
            print(f"다음 단계 진행 실패 (이슈 #{task.issue_number}): {e}")

    async def _broadcast_stage(self, issue_number: int, repo: str, new_stage: str):
        """단계가 바뀐 것을 화면에 알린다"""
        from websocket import manager
        await manager.broadcast({
            "type": "issue_updated",
            "issue_id": issue_number,
            "repo": repo,
            "new_stage": new_stage
        })

    async def _request_confirmation(self, task: Task, repo: str):
        """확인 단계: 승인 요청을 만들고 대표에게 알린다 (승인→종료, 반려→재고)"""
        from approval import get_approval_queue
        from websocket import manager
        from notification import get_notification_manager

        get_approval_queue().request_approval(task.issue_number, Stage.CONFIRM.value, repo)
        await manager.broadcast({"type": "approval_updated", "issue": task.issue_number, "repo": repo, "status": "pending"})

        body = (
            "## ✅ ihatediv 확인 요청\n\n"
            "배포가 끝났습니다. 배포된 화면을 확인해 주세요.\n\n"
            "- **승인**: 종료 단계로 이동합니다.\n"
            "- **반려**: 재고(재검토) 단계로 이동합니다.\n\n"
            "대시보드의 확인 대기 패널에서 선택하세요.\n\n---\n*ihatediv 자동화 시스템*"
        )
        try:
            await asyncio.to_thread(self.github.add_comment, repo, task.issue_number, body)
        except Exception as e:
            print(f"확인 요청 코멘트 실패 (무시): {e}")

        try:
            await get_notification_manager().send_approval_request(
                task.issue_number, repo, "ihatediv", "배포가 끝났습니다. 확인 후 승인 또는 반려해 주세요."
            )
        except Exception as e:
            print(f"확인 요청 알림 실패 (무시): {e}")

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

    async def process_stage(self, stage: str, issue_number: int, repo: str, chained: bool = False):
        """단계 처리 (메인 API·연쇄 실행에서 호출)

        이슈별 잠금과 중복 제거를 통해 동일 작업의 동시 실행을 방지한다.
        chained=True는 에이전트가 단계를 넘겨 이어지는 실행이며, 같은 단계를 너무 여러 번 돌면 멈춘다.
        """
        task = Task(
            stage=Stage(stage),
            issue_number=issue_number,
            repo_owner=repo.split('/')[0],
            repo_name=repo.split('/')[1]
        )

        # 사용자가 직접 옮긴 경우는 그 이슈의 연쇄 횟수를 지우고, 연쇄 실행은 횟수를 센다
        issue_key = f"{repo}#{issue_number}"
        if not chained:
            for k in [k for k in self._chain_counts if k.startswith(f"{issue_key}:")]:
                del self._chain_counts[k]
        else:
            count_key = f"{issue_key}:{stage}"
            self._chain_counts[count_key] = self._chain_counts.get(count_key, 0) + 1
            if self._chain_counts[count_key] > MAX_CHAIN_PER_STAGE:
                print(f"{issue_key}의 {stage} 단계가 연쇄로 {MAX_CHAIN_PER_STAGE}회를 넘어 중단합니다.")
                try:
                    await asyncio.to_thread(
                        self.github.add_comment, repo, issue_number,
                        f"⚠️ {stage} 단계가 자동으로 {MAX_CHAIN_PER_STAGE}회 반복돼 멈췄습니다. 내용을 확인한 뒤 직접 단계를 옮겨 주세요."
                    )
                except Exception as e:
                    print(f"중단 안내 코멘트 실패 (무시): {e}")
                return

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
