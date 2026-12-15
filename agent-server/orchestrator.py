"""
ihatediv Agent Orchestrator
라벨 변경 → 에이전트 매핑, 작업 큐 관리, 실제 에이전트 실행

이슈별 잠금(per-issue lock)으로 동시 진행을 방지하고,
중복 작업을 걸러낸다.
5단계(대기 → 기획 및 디자인 → 개발 및 배포 → QA → 종료)를 다룬다.
- 대기: 검토 에이전트가 기획부터 할지 바로 개발할지 판단해 해당 단계로 보낸다.
- QA: 대표가 화면을 확인하는 사람 단계. 알림을 보내고 종료/대기 응답을 기다린다(main.py의 승인 API가 처리).
에이전트가 단계 라벨을 바꾸면 웹훅 없이도 다음 에이전트를 이어서 실행한다.
"""

import asyncio
import os
import time
from dotenv import load_dotenv
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass
from enum import Enum
import auto_qa
import inspection_fix
import onboarding
from llm.client import LLMClient
from git_client.client import GitHubClient
from cache.sqlite_cache import SQLiteCache, AgentResult
from logger import get_logger

# print 대신 구조화 로거로 남겨 logs/backend.log에서 찾을 수 있게 한다
logger = get_logger("orchestrator")

# 모듈 맨 아래에서 전역 인스턴스를 만들 때 GITHUB_TOKEN 등이 이미 읽혀 있어야 하므로 여기서 먼저 로드한다
load_dotenv()


class Stage(str, Enum):
    """서버가 실행하는 단계 (종료는 서버가 할 일이 없어 제외)"""
    PENDING = "pending"          # 대기: 검토 에이전트가 다음 단계를 판단
    PLANNING = "planning"        # 기획 및 디자인
    DEVELOPMENT = "development"  # 개발 및 배포
    QA = "qa"                    # 에이전트 없음: 대표가 화면을 확인하고 종료/대기를 응답


# 복구 순찰: 끊긴 작업을 찾아 다시 시작하는 주기(초)와, 한 이슈·단계를 자동으로 다시 시작하는 최대 횟수
RECOVERY_INTERVAL_SECONDS = float(os.getenv("RECOVERY_INTERVAL_SECONDS", "600"))
RECOVERY_START_DELAY_SECONDS = float(os.getenv("RECOVERY_START_DELAY_SECONDS", "20"))
MAX_RECOVERY_ATTEMPTS = 3
# 복구 순찰이 남기는 코멘트 머리말
RECOVERY_GIVE_UP_HEADER = "## ⚠️ 자동 재시도 중단"
# PR 병합·릴리스가 끝났다는 코멘트 머리말 (복구 순찰이 "개발은 끝났고 다음 칸으로만 못 넘긴 이슈"를 알아보는 표식)
DEPLOYED_HEADER = "## ✅ 배포 완료"
# 봇 PR 자동 수정: 감시 목록 키 머리말과, 수정을 포기했다는 PR 코멘트 머리말 (다시 고치지 않는 표식)
BOT_FIX_PREFIX = "bot:"
BOT_FIX_STOPPED_HEADER = "## ⚠️ 봇 PR 자동 수정 중단"
# 대표 확인(QA)을 받는 중요도 라벨과, 그 밖의 이슈를 병합 뒤 자동 종료할 때의 코멘트 머리말
QA_PRIORITY_LABEL = "priority/높음"
AUTO_CLOSED_HEADER = "## ✅ 자동 종료"
# 자동 QA 시작 코멘트 머리말 (복구 순찰이 "자동 QA를 기다리다 끊긴 이슈"를 알아보는 표식)
AUTO_QA_STARTED = "🔎 **자동 QA**"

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
    """에이전트 오케스트레이터 (이슈별 잠금 + QA 단계 대표 확인 + SQLite 캐시 포함)"""

    def __init__(self):
        self.task_queue: asyncio.Queue[Task] = asyncio.Queue()
        self.running = False
        self.llm = LLMClient()
        self.github = GitHubClient()

        # SQLite 기반 영구 캐시 (서버 재시작 후에도 상태 유지)
        self.cache = SQLiteCache()

        # 이슈별 에이전트 결과 저장 (메모리 캐시, 이전 단계의 출력물을 다음 에이전트에 전달)
        # 키는 "owner/repo#번호" (이슈 번호는 저장소마다 겹친다)
        self.issue_results: Dict[str, Dict[str, Any]] = {}

        # 이슈별 잠금 (동시 진행 방지)
        self._issue_locks: Dict[str, asyncio.Lock] = {}

        # 큐에 이미 추가된 작업 키 (중복 방지)
        self._queued_tasks: Set[str] = set()

        # 진행 중인 PR 감시(개발 및 배포의 CI·리뷰 반영·병합) 작업. 이슈당 하나만 둔다
        self._deliveries: Dict[str, asyncio.Task] = {}
        # PR 감시를 시작한 시각 (비서가 오래 걸리는 감시를 알린다)
        self._delivery_since: Dict[str, float] = {}

        # 연쇄 실행 횟수 (저장소#이슈:단계 → 횟수). 사용자가 직접 단계를 옮기면 그 이슈의 횟수를 지운다
        self._chain_counts: Dict[str, int] = {}

        # "대표 조치 필요"로 QA에 올린 이슈 (QA 요청 안내 문구를 바꾸는 데 쓴다)
        self._manual_qa: Set[str] = set()
        # 복구 순찰이 다시 시작한 횟수 ("저장소#번호:단계" → 횟수). 단계가 바뀌면 그 이슈 기록을 지운다
        self._recovery_attempts: Dict[str, int] = {}

        # 지금 실행 중인 작업과 시작 시각 (대시보드 비서가 멈춤·지연을 판단하는 데 쓴다)
        self._current: Optional[Dict[str, Any]] = None

    def status(self) -> Dict[str, Any]:
        """대시보드용 작업 현황: 실행 중인 작업, 줄 서 있는 이슈와 PR 감시 중인 이슈(둘 다 저장소#번호)"""
        # 작업 키는 "owner/repo:단계:번호" 형식이다
        queued = [f"{k.split(':')[0]}#{k.split(':')[-1]}" for k in self._queued_tasks]
        return {
            "current": self._current,
            "queued": sorted(queued),
            "deliveries": [k for k, job in self._deliveries.items() if not job.done()],
            "delivery_since": dict(self._delivery_since),
            "github_remaining": self.github.remaining_requests(),
        }

    @staticmethod
    def issue_key(repo: str, issue_number: int) -> str:
        """저장소까지 포함한 이슈 식별자 (예: owner/repo#3)"""
        return f"{repo}#{issue_number}"

    def forget_issue(self, repo: str, issue_number: int) -> None:
        """종료된 이슈의 기록을 지운다 (결과 DB·메모리 결과·잠금·연쇄 횟수가 계속 쌓이지 않도록)

        종료 뒤 다시 열어 재작업하면 이전 단계 결과 없이 새로 시작한다.
        """
        key = self.issue_key(repo, issue_number)
        self.issue_results.pop(key, None)
        lock = self._issue_locks.get(key)
        # 실행 중인 작업이 잡고 있는 잠금은 지우지 않는다
        if lock is not None and not lock.locked():
            self._issue_locks.pop(key, None)
        for k in [k for k in self._chain_counts if k.startswith(f"{key}:")]:
            del self._chain_counts[k]
        try:
            self.cache.delete(issue_number, repo=repo)
        except Exception as e:
            logger.warning(f"결과 기록 정리 실패 (무시): {e}")

    def _get_issue_lock(self, repo: str, issue_number: int) -> asyncio.Lock:
        """이슈 잠금 반환 (없으면 생성). 다른 저장소의 같은 번호 이슈와 서로 막지 않도록 저장소별로 둔다"""
        key = self.issue_key(repo, issue_number)
        if key not in self._issue_locks:
            self._issue_locks[key] = asyncio.Lock()
        return self._issue_locks[key]

    async def start(self):
        """오케스트레이터 시작"""
        self.running = True

        # 서버 재시작 시 SQLite 캐에서 이전 결과 로드
        self._load_cache_to_memory()

        # 작업 큐에서 작업을 가져와서 에이전트 실행
        asyncio.create_task(self._worker())
        # 재시작·장애로 끊긴 작업을 스스로 찾아 이어서 한다 (사람이 칸을 다시 옮기지 않아도 되게)
        asyncio.create_task(self._recovery_loop())

    def _load_cache_to_memory(self):
        """SQLite 캐시에서 메모리로 결과 로드 (서버 재시작 시 복원)"""
        try:
            all_results = self.cache.get_all(limit=1000)

            for entry in all_results:
                issue_num = entry.get('issue_number')
                stage = entry.get('stage')
                if issue_num and stage:
                    # 저장소가 빈 예전 기록은 "#번호" 키가 되어 어느 저장소 이슈와도 섞이지 않는다
                    key = self.issue_key(entry.get('repo', ''), issue_num)
                    self.issue_results.setdefault(key, {})[stage] = {
                        'status': entry.get('status', 'unknown'),
                        'output': entry.get('output', {}),
                        'duration_ms': entry.get('duration_ms', 0),
                        'timestamp': entry.get('timestamp', '')
                    }

            if all_results:
                logger.info(f"SQLite 캐시에서 {len(all_results)}개 결과 로드")
        except Exception as e:
            logger.warning(f"캐시 로드 실패 (무시하고 계속): {e}")

    async def stop(self):
        """오케스트레이터 중지"""
        self.running = False

    async def _worker(self):
        """작업 큐를 처리하는 워커"""
        while self.running:
            try:
                task = await asyncio.wait_for(self.task_queue.get(), timeout=1.0)

                # 이슈별 잠금 획득 (동시 진행 방지)
                lock = self._get_issue_lock(f"{task.repo_owner}/{task.repo_name}", task.issue_number)
                async with lock:
                    # 잠금을 획득해도 큐에 다른 작업이 있으면건너뛰지 않고 실행
                    self._current = {
                        "repo": f"{task.repo_owner}/{task.repo_name}",
                        "issue": task.issue_number,
                        "stage": task.stage.value,
                        "started_at": time.time(),
                    }
                    try:
                        await self._execute_task(task)
                    finally:
                        self._current = None
                        # 실패해도 대기열 표시를 지운다 (남으면 같은 작업을 다시 시작해도 "중복"으로 무시되고, 비서도 멈춤을 모른다)
                        self._queued_tasks.discard(task.key())
                        self.task_queue.task_done()

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.warning(f"작업 처리 중 오류: {e}")

    async def _execute_task(self, task: Task):
        """작업을 실행"""
        repo = f"{task.repo_owner}/{task.repo_name}"

        # QA 단계: 에이전트 없이 대표에게 화면 확인(종료/대기)을 요청만 한다
        if task.stage == Stage.QA:
            await self._request_qa_check(task, repo)
            return

        # 점검 이슈는 대기 검토 전에 다시 점검해, 이미 해결됐거나 API로 고칠 수 있으면 개발 없이 끝낸다
        # (기획·개발 단계에서 다시 시작된 점검 이슈도 같은 처리를 받는다: 모델이 고칠 수 없는 항목을 개발로 넘기지 않게)
        if task.stage in (Stage.PENDING, Stage.PLANNING, Stage.DEVELOPMENT) and await self._handle_inspection_start(task, repo):
            return

        agent = await self._agent_for(task, repo)

        if not agent:
            logger.warning(f"{task.stage}에 대한 에이전트를 찾을 수 없습니다.")
            return

        # 이전 단계의 결과 조회 (에이전트 간 데이터 흐름)
        previous_results = self.issue_results.get(self.issue_key(repo, task.issue_number), {})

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
            await self._report_failure(task, repo, str(e))
            raise

        # 에이전트가 오류를 돌려줬으면(예: 권한 없음, PR 생성 실패) 이유를 이슈에 남긴다
        if result.get('status') == 'error':
            await self._report_failure(task, repo, result.get('message', ''))

        # 에이전트가 라벨(단계)을 바꿨을 수 있으므로 대시보드가 다시 읽도록 알린다
        await self._notify("agent_finished", task, repo, status=result.get('status', 'unknown'))

        # 결과 저장 (메모리 + SQLite 영구 캐시)
        self.issue_results.setdefault(self.issue_key(repo, task.issue_number), {})[task.stage.value] = result

        # SQLite 캐시에도 저장 (서버 재시작 후에도 유지)
        try:
            self.cache.save(AgentResult(
                repo=repo,
                issue_number=task.issue_number,
                stage=task.stage.value,
                status=result.get('status', 'unknown'),
                # 에이전트는 결과를 data에 담는다 (output만 읽으면 늘 빈 값이 저장됐다)
                output=result.get('output') or result.get('data') or {},
                duration_ms=result.get('duration_ms', 0)
            ))
        except Exception as e:
            logger.warning(f"캐시 저장 실패 (무시하고 계속): {e}")

        if result.get('status') == 'success':
            logger.info(f"작업 완료: {task.stage}")

        # 개발 에이전트가 PR을 올렸으면 CI·리뷰 반영·병합 감시를 따로 띄운다.
        # 오래 걸리므로 워커를 막지 않고, 단계 라벨은 병합된 뒤에 QA로 옮긴다
        data = result.get('data') or {}
        if task.stage == Stage.DEVELOPMENT and result.get('status') == 'success' and data.get('pr_number'):
            self._start_delivery(task, repo, data)
            return

        await self._advance(task, repo, result)

    async def _recovery_loop(self):
        """서버가 켜진 뒤 잠시 기다렸다가, 이후 주기마다 복구 순찰을 돈다"""
        await asyncio.sleep(RECOVERY_START_DELAY_SECONDS)
        while self.running:
            try:
                from common import all_repos
                await self.recover(all_repos())
            except Exception as e:
                logger.warning(f"복구 순찰 실패 (다음 주기에 다시): {e}")
            await asyncio.sleep(RECOVERY_INTERVAL_SECONDS)

    def _is_active(self, repo: str, issue_number: int) -> bool:
        """이 이슈에 실행 중·대기 중·PR 감시 중인 일이 있는지"""
        key = self.issue_key(repo, issue_number)
        cur = self._current
        if cur and cur["repo"] == repo and cur["issue"] == issue_number:
            return True
        if key in self._deliveries and not self._deliveries[key].done():
            return True
        return any(k.startswith(f"{repo}:") and k.endswith(f":{issue_number}") for k in self._queued_tasks)

    async def recover(self, repos: List[str]) -> List[str]:
        """끊긴 작업을 찾아 다시 시작한다 (다시 시작한 "저장소#번호:단계" 목록을 돌려준다)

        - 개발 및 배포: 열린 에이전트 PR이 있으면 PR 감시를 다시 붙이고, 없으면 개발을 다시 시작
        - 기획 및 디자인, 대기(대기 검토): 그 단계를 다시 시작. 온보딩이 끝나길 기다리는 첫 이슈는 건드리지 않는다
        - QA: 확인 요청이 빠져 있으면 다시 만든다
        LLM이 필요한 단계는 LM Studio가 응답할 때만 다시 시작하고, 같은 단계는 MAX_RECOVERY_ATTEMPTS번까지만 자동으로 다시 한다.
        """
        from approval import get_approval_queue
        from health import check_llm_connection

        llm_ok = (await asyncio.to_thread(check_llm_connection)).get("status") == "healthy"
        restarted: List[str] = []
        for repo in repos:
            try:
                issues = await asyncio.to_thread(self.github.get_issues, repo, "open")
            except Exception as e:
                logger.warning(f"복구 순찰: 이슈 목록을 읽지 못했습니다 ({repo}): {e}")
                continue
            # 온보딩이 끝나면 자동으로 시작될 첫 이슈 번호들 (그 전에는 대기에 두는 것이 정상)
            waiting = {onboarding.parent_of(i.get("body")) for i in issues if onboarding.step_of(i.get("body"))}
            for issue in issues:
                number = issue["number"]
                stage = next((l.split("/", 1)[1] for l in issue.get("labels", []) if l.startswith("stage/")), "pending")
                if stage == "closed" or self._is_active(repo, number):
                    continue
                if stage == "qa":
                    pending = get_approval_queue().get_approval_status(number, "qa", repo)
                    if not pending or pending.get("status") != "pending":
                        await self.process_stage("qa", number, repo)
                        restarted.append(f"{repo}#{number}:qa")
                    continue
                if stage == "pending" and number in waiting:
                    continue
                if stage == "development":
                    pr = await asyncio.to_thread(self.github.open_agent_pull, repo, number)
                    if pr:
                        # PR 감시는 LLM 없이도 CI를 기다릴 수 있으므로 바로 다시 붙인다
                        if self._take_attempt(repo, number, "delivery"):
                            self._resume_delivery(repo, number, pr)
                            restarted.append(f"{repo}#{number}:delivery")
                        continue
                    comments = await asyncio.to_thread(self.github.get_comments, repo, issue["number"])
                    last = comments[-1].get("body", "") if comments else ""
                    if last.startswith(DEPLOYED_HEADER) or last.startswith(AUTO_QA_STARTED):
                        # 병합·배포는 끝났는데 다음 칸으로 넘기기 전에(또는 자동 QA를 기다리다) 끊겼다: 개발을 다시 하지 않고 다음 단계로.
                        # 자동 QA는 최대 20분 걸리므로 순찰을 붙잡지 않게 따로 돌리고, 도는 동안은 작업 중으로 표시한다
                        self._start_after_merge(repo, number, issue.get("body"))
                        restarted.append(f"{repo}#{number}:after-merge")
                        continue
                if stage not in ("pending", "planning", "development") or not llm_ok:
                    continue
                if self._take_attempt(repo, number, stage):
                    await self.process_stage(stage, number, repo)
                    restarted.append(f"{repo}#{number}:{stage}")
        if restarted:
            logger.info(f"복구 순찰: {len(restarted)}건 다시 시작 {restarted}")
        return restarted

    def _take_attempt(self, repo: str, issue_number: int, stage: str) -> bool:
        """복구 순찰이 이 이슈·단계를 한 번 더 다시 시작해도 되는지 (한도 안이면 횟수를 세고 True)

        한도에 닿는 마지막 시도에는, 그 시도도 끝나지 않으면 한 번만 알리도록 걸어 둔다.
        """
        key = f"{repo}#{issue_number}:{stage}"
        # 단계가 바뀌었으면 이전 단계 기록은 지운다 (새 단계는 새로 센다)
        for k in [k for k in self._recovery_attempts if k.startswith(f"{repo}#{issue_number}:") and k != key]:
            del self._recovery_attempts[k]
        attempts = self._recovery_attempts.get(key, 0)
        if attempts >= MAX_RECOVERY_ATTEMPTS:
            return False
        self._recovery_attempts[key] = attempts + 1
        if attempts + 1 == MAX_RECOVERY_ATTEMPTS:
            asyncio.create_task(self._warn_give_up(repo, issue_number, "development" if stage == "delivery" else stage))
        return True

    async def _warn_give_up(self, repo: str, issue_number: int, stage: str):
        """마지막 자동 재시도가 끝난 뒤에도 그 단계에 머물러 있으면 한 번만 알린다"""
        await asyncio.sleep(5)
        while self._is_active(repo, issue_number):
            await asyncio.sleep(30)
        try:
            issue = await asyncio.to_thread(self.github.get_issue, repo, issue_number)
            if f"stage/{stage}" not in issue.get("labels", []):
                return
            await asyncio.to_thread(
                self.github.add_comment, repo, issue_number,
                f"{RECOVERY_GIVE_UP_HEADER}\n\n{stage} 단계를 자동으로 {MAX_RECOVERY_ATTEMPTS}번 다시 시도했지만 끝나지 않았습니다. "
                "위 실패 코멘트를 확인해 주세요. 원인을 해결한 뒤 카드를 옮기면 다시 시작합니다."
            )
        except Exception as e:
            logger.warning(f"자동 재시도 중단 코멘트 실패 (무시): {e}")

    async def fix_bot_pull(self, repo: str, pr_number: int, branch: str) -> bool:
        """CI가 실패한 봇 PR(Dependabot 등)을 개발 에이전트가 고치고 CI 통과 뒤 병합하게 한다 (시작했으면 True)

        이슈가 없으므로 PR 번호를 이슈 번호로 쓴다 (GitHub에서 PR도 이슈라 코멘트·본문을 그대로 읽고 쓴다).
        봇 PR 수정은 한 번에 하나만 돌리고, 한 번 중단된 PR은 다시 고치지 않는다.
        """
        if any(k.startswith(BOT_FIX_PREFIX) and not job.done() for k, job in self._deliveries.items()):
            return False
        key = f"{BOT_FIX_PREFIX}{repo}#{pr_number}"
        comments = await asyncio.to_thread(self.github.get_comments, repo, pr_number)
        if any((c.get("body") or "").startswith(BOT_FIX_STOPPED_HEADER) for c in comments):
            return False
        job = asyncio.create_task(self._fix_bot_pull(repo, pr_number, branch))
        self._deliveries[key] = job
        job.add_done_callback(lambda _j: self._deliveries.pop(key, None))
        return True

    async def _fix_bot_pull(self, repo: str, pr_number: int, branch: str):
        from delivery import DeliveryPipeline, DeliveryResult

        async def progress(message: str):
            await asyncio.to_thread(self.github.add_comment, repo, pr_number, f"🤖 **봇 PR 자동 수정**: {message}")

        await progress("CI가 실패해 개발 에이전트가 고칩니다. CI가 통과하면 병합합니다.")
        agent = self.get_agent(Stage.DEVELOPMENT)
        try:
            result = await DeliveryPipeline(self.github, agent.fix_pull_request, progress, None).run(repo, pr_number, pr_number, branch)
        except Exception as e:
            result = DeliveryResult(False, f"수정 중 오류가 났습니다: {e}")
        if result.merged:
            logger.info(f"봇 PR 자동 수정 뒤 병합: {repo}#{pr_number}")
            return
        await asyncio.to_thread(
            self.github.add_comment, repo, pr_number,
            f"{BOT_FIX_STOPPED_HEADER}\n\n{result.message}\n\n자동으로 다시 고치지 않습니다. 업그레이드를 계획해서 직접 진행하거나 PR을 닫아 주세요.",
        )

    def _start_after_merge(self, repo: str, issue_number: int, body: Optional[str]):
        """병합 뒤 처리를 백그라운드로 시작한다 (PR 감시와 같은 목록에 올려 순찰·비서가 작업 중으로 본다)"""
        key = self.issue_key(repo, issue_number)
        job = asyncio.create_task(self._finish_after_merge(repo, issue_number, body))
        self._deliveries[key] = job
        self._delivery_since[key] = time.time()

        def _done(_j, k=key):
            self._deliveries.pop(k, None)
            self._delivery_since.pop(k, None)

        job.add_done_callback(_done)

    def _resume_delivery(self, repo: str, issue_number: int, pr: Dict[str, Any]):
        """열린 에이전트 PR의 감시를 다시 붙인다 (서버 재시작·감시 중단 뒤)"""
        owner, name = repo.split("/", 1)
        task = Task(stage=Stage.DEVELOPMENT, issue_number=issue_number, repo_owner=owner, repo_name=name)
        self._start_delivery(task, repo, {"pr_number": pr["number"], "branch": pr["branch"], "resumed": True})

    async def _report_failure(self, task: Task, repo: str, message: str):
        """단계 실행이 실패한 이유를 이슈 코멘트로 남긴다 (서버 로그를 열어 보지 않아도 알 수 있도록)"""
        try:
            await asyncio.to_thread(
                self.github.add_comment, repo, task.issue_number,
                f"## ⚠️ {task.stage.value} 단계 실행 실패\n\n{message[:800]}\n\n원인을 해결한 뒤 카드를 다시 옮기면 다시 시도합니다."
            )
        except Exception as e:
            logger.warning(f"실패 안내 코멘트 실패 (무시): {e}")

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
            logger.warning(f"진행 알림 실패 (무시): {e}")

    async def _advance(self, task: Task, repo: str, result: Dict[str, Any]):
        """에이전트가 끝난 뒤 다음으로 넘어간다.

        에이전트가 바꾼 단계 라벨을 읽어, 서버가 실행하는 단계면 이어서 실행한다
        (웹훅이 없어도 대기 → 기획 및 디자인 → 개발 및 배포 → QA 흐름이 이어지도록).
        """
        try:
            issue = await asyncio.to_thread(self.github.get_issue, repo, task.issue_number)
            current = next((l.split("/", 1)[1] for l in issue.get("labels", []) if l.startswith("stage/")), None)
            if current and current != task.stage.value and current in {s.value for s in Stage}:
                await self.process_stage(current, task.issue_number, repo, chained=True)
        except Exception as e:
            logger.warning(f"다음 단계 진행 실패 (이슈 #{task.issue_number}): {e}")

    def _start_delivery(self, task: Task, repo: str, data: Dict[str, Any]):
        """PR 감시를 백그라운드 작업으로 시작한다 (이슈당 하나)"""
        key = f"{repo}#{task.issue_number}"
        if key in self._deliveries and not self._deliveries[key].done():
            logger.info(f"이미 PR 감시 중입니다: {key}")
            return
        job = asyncio.create_task(self._deliver(task, repo, data))
        self._deliveries[key] = job
        self._delivery_since[key] = time.time()

        def _done(_j, k=key):
            self._deliveries.pop(k, None)
            self._delivery_since.pop(k, None)

        job.add_done_callback(_done)

    async def _deliver(self, task: Task, repo: str, data: Dict[str, Any]):
        """CI 통과·CodeRabbit 반영·병합까지 감시하고, 병합되면 QA로 넘긴다. 실패하면 이유를 이슈에 남기고 멈춘다"""
        from delivery import DeliveryPipeline, DeliveryResult

        issue_number = task.issue_number
        agent = self.get_agent(Stage.DEVELOPMENT)

        async def progress(message: str):
            await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"🚚 **개발 및 배포**: {message}")
            await self._notify("delivery_update", task, repo, message=message)

        async def is_active() -> bool:
            issue = await asyncio.to_thread(self.github.get_issue, repo, issue_number)
            return "stage/development" in issue.get("labels", [])

        if data.get("resumed"):
            await progress(f"PR #{data['pr_number']} 감시를 이어서 합니다 (서버가 다시 켜졌거나 감시가 멈췄던 PR).")
        else:
            await progress(f"PR #{data['pr_number']}을 올렸습니다. CI와 CodeRabbit 리뷰를 기다립니다.")
        pipeline = DeliveryPipeline(self.github, agent.fix_pull_request, progress, is_active)
        try:
            result = await pipeline.run(repo, issue_number, data["pr_number"], data["branch"])
        except Exception as e:
            result = DeliveryResult(False, f"감시 중 오류가 났습니다: {e}")

        if result.aborted:
            return
        if not result.merged:
            try:
                await asyncio.to_thread(
                    self.github.add_comment, repo, issue_number,
                    f"## ⚠️ 자동 배포 중단\n\n{result.message}\n\nPR을 직접 확인한 뒤, 다시 진행하려면 카드를 대기 또는 개발 및 배포로 옮겨 주세요."
                )
            except Exception as e:
                logger.warning(f"배포 중단 코멘트 실패 (무시): {e}")
            await self._notify("agent_failed", task, repo, error=result.message)
            return

        await self._after_merge(repo, issue_number, result.message)

    async def _after_merge(self, repo: str, issue_number: int, merge_message: str):
        """PR이 병합된 뒤의 처리: 릴리스 → 배포 완료 코멘트 → (온보딩이면) 닫고 다음 차례 / (아니면) QA로"""
        release_note = await self._release_after_merge(repo)
        try:
            await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"{DEPLOYED_HEADER}\n\n{merge_message}{release_note}")
            issue = await asyncio.to_thread(self.github.get_issue, repo, issue_number)
            await self._finish_after_merge(repo, issue_number, issue.get("body"))
        except Exception as e:
            logger.info(f"병합 뒤 다음 단계로 넘기지 못했습니다 (이슈 #{issue_number}, 복구 순찰이 이어서 넘긴다): {e}")

    async def _finish_after_merge(self, repo: str, issue_number: int, body: Optional[str]):
        """배포가 끝난 이슈를 다음 칸으로: 온보딩이면 닫고 다음 차례, 점검 이슈는 해결이 확인되면 닫고, 아니면 QA"""
        if onboarding.step_of(body):
            await self._close_onboarding_issue(repo, issue_number, body)
            return
        key = inspection_fix.marker_key(body)
        if key:
            try:
                resolved = not await inspection_fix.still_present(self.github, repo, key)
            except Exception as e:
                logger.warning(f"병합 뒤 재점검 실패 (QA로 넘김): {e}")
                resolved = False
            if resolved:
                await self._close_resolved(repo, issue_number, "병합 뒤 다시 점검해 이 항목이 해결된 것을 확인했습니다.")
                return
            # 고쳤는데도 항목이 남았으면 중요도와 관계없이 대표가 본다
            await self._move_to_qa(repo, issue_number)
            return
        # 보통·낮음은 CI 통과·병합으로 끝낸다. 높음은 자동 QA(병합 뒤 기본 브랜치 CI)로 확인한다 (2026-12-15 대표 결정)
        issue = await asyncio.to_thread(self.github.get_issue, repo, issue_number)
        if QA_PRIORITY_LABEL not in issue.get("labels", []):
            await self._close_without_qa(
                repo, issue_number, AUTO_CLOSED_HEADER,
                "중요도가 높음이 아니라 추가 확인 없이 종료합니다. 문제가 있으면 이슈를 다시 열거나 카드를 대기로 옮겨 주세요.",
            )
            return
        await self._run_auto_qa(repo, issue_number)

    async def _run_auto_qa(self, repo: str, issue_number: int):
        """중요도 높음 이슈의 자동 QA: 통과면 종료, 실패면 사유를 남기고 대기로(재작업), 판단할 수 없으면 대표에게"""
        await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"{AUTO_QA_STARTED}: 병합된 기본 브랜치의 CI를 확인합니다.")
        try:
            passed, detail = await auto_qa.verify(self.github, repo)
        except Exception as e:
            passed, detail = None, f"자동 QA를 하지 못했습니다: {e}"
        if passed:
            await self._close_without_qa(repo, issue_number, auto_qa.PASSED_HEADER, f"{detail}\n\n대표 확인 없이 종료합니다.")
            return
        if passed is False:
            comments = await asyncio.to_thread(self.github.get_comments, repo, issue_number)
            if auto_qa.rework_count(comments) < auto_qa.MAX_REWORKS:
                # 개발 에이전트가 읽는 재작업 사유 형식(↩️ 대기로 이동 / **사유:**)으로 남겨 다음 개발에 반영되게 한다
                await asyncio.to_thread(
                    self.github.add_comment, repo, issue_number,
                    f"## ↩️ 대기로 이동\n\n{auto_qa.FAILED_NOTE}. 자동으로 대기로 돌려보내 다시 작업합니다.\n\n**사유:** 병합 뒤 기본 브랜치 CI 실패를 고쳐 주세요.\n{detail}",
                )
                await asyncio.to_thread(self.github.replace_label_group, repo, issue_number, "stage/", "stage/pending")
                await self._broadcast_stage(issue_number, repo, "pending")
                await self.process_stage("pending", issue_number, repo, chained=True)
                return
            detail = f"자동 QA 실패로 {auto_qa.MAX_REWORKS}번 재작업했지만 기본 브랜치 CI가 여전히 실패합니다.\n{detail}"
        # 시간 초과·반복 실패: 대표가 본다
        await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"{inspection_fix.MANUAL_HEADER}\n\n{detail}")
        self._manual_qa.add(self.issue_key(repo, issue_number))
        await self._move_to_qa(repo, issue_number)

    async def _handle_inspection_start(self, task: Task, repo: str) -> bool:
        """점검 이슈의 대기 검토 전 처리 (처리를 끝냈으면 True, 평소처럼 대기 검토로 보낼 것이면 False)"""
        try:
            issue = await asyncio.to_thread(self.github.get_issue, repo, task.issue_number)
        except Exception as e:
            # 이슈를 못 읽으면 판단하지 않고 평소 대기 검토로 보낸다
            logger.warning(f"점검 이슈 확인 실패 (대기 검토로 진행): {e}")
            return False
        key = inspection_fix.marker_key(issue.get("body"))
        if not key:
            return False
        outcome, note = await inspection_fix.handle_start(self.github, repo, key)
        if outcome == inspection_fix.RESOLVED:
            await self._close_resolved(repo, task.issue_number, note)
            return True
        if outcome == inspection_fix.HANDED_OFF:
            await self._close_without_qa(repo, task.issue_number, inspection_fix.HANDED_OFF_HEADER, note)
            return True
        if outcome == inspection_fix.MANUAL:
            await asyncio.to_thread(self.github.add_comment, repo, task.issue_number, f"{inspection_fix.MANUAL_HEADER}\n\n{note}")
            # QA 요청 안내를 "화면 확인" 대신 "조치 후 종료"로 남기도록 표시해 둔다
            self._manual_qa.add(self.issue_key(repo, task.issue_number))
            await self._move_to_qa(repo, task.issue_number)
            return True
        return False

    async def _close_resolved(self, repo: str, issue_number: int, note: str):
        """해결이 확인된 점검 이슈를 QA 없이 닫는다"""
        await self._close_without_qa(repo, issue_number, inspection_fix.RESOLVED_HEADER, f"{note}\n\n대표 확인 없이 종료합니다.")

    async def _close_without_qa(self, repo: str, issue_number: int, header: str, note: str):
        """사유 코멘트를 남기고 QA 없이 종료한다"""
        await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"{header}\n\n{note}")
        await asyncio.to_thread(self.github.replace_label_group, repo, issue_number, "stage/", "stage/closed")
        await asyncio.to_thread(self.github.set_issue_state, repo, issue_number, "closed")
        await self._broadcast_stage(issue_number, repo, "closed")

    async def _release_after_merge(self, repo: str) -> str:
        """병합으로 CHANGELOG 버전이 올라갔으면 그 버전의 태그·릴리스를 만든다 (코멘트에 붙일 안내, 없으면 빈 문자열)"""
        try:
            tag = await asyncio.to_thread(self.github.release_from_changelog, repo)
            return f"\n\n릴리스 `{tag}`를 발행했습니다." if tag else ""
        except Exception as e:
            logger.warning(f"릴리스를 만들지 못했습니다 (배포는 완료): {e}")
            return ""

    async def _close_onboarding_issue(self, repo: str, issue_number: int, body: Optional[str]):
        """온보딩 이슈는 문서만 만드는 단계라 QA 확인 없이 닫고 다음 온보딩(또는 기다리던 첫 이슈)으로 넘어간다"""
        await asyncio.to_thread(self.github.replace_label_group, repo, issue_number, "stage/", "stage/closed")
        await asyncio.to_thread(self.github.set_issue_state, repo, issue_number, "closed")
        await self._broadcast_stage(issue_number, repo, "closed")
        await self.finish_onboarding_step(repo, body)

    async def _move_to_qa(self, repo: str, issue_number: int):
        """QA로 옮기고 대표에게 확인을 요청한다"""
        await asyncio.to_thread(self.github.replace_label_group, repo, issue_number, "stage/", "stage/qa")
        # PR 본문의 closes 키워드 등으로 병합 순간 닫혔으면 QA 동안 보드에 보이도록 다시 연다
        await asyncio.to_thread(self.github.set_issue_state, repo, issue_number, "open")
        await self._broadcast_stage(issue_number, repo, "qa")
        await self.process_stage("qa", issue_number, repo, chained=True)

    async def create_onboarding_issue(self, repo: str, step: int, parent: int = 0) -> Dict[str, Any]:
        """온보딩 n번 이슈를 만들고 시작한다 (1번은 대기에서 문답, 2·3번은 틀 문서를 받아 바로 개발 및 배포)"""
        from websocket import manager

        spec = onboarding.issue_spec(step, parent)
        stage = "pending" if step == 1 else "development"
        issue = await asyncio.to_thread(
            self.github.create_issue, repo, spec["title"], spec["body"], ["priority/보통", f"stage/{stage}"]
        )
        await manager.broadcast({"type": "issue_created", "repo": repo, "number": issue.get("number")})
        asyncio.create_task(self.process_stage(stage, issue.get("number"), repo))
        logger.info("온보딩 이슈 생성", repo=repo, step=step, number=issue.get("number"), parent=parent)
        return issue

    async def finish_onboarding_step(self, repo: str, body: Optional[str]):
        """끝난 온보딩 이슈의 다음 차례: 다음 온보딩 이슈를 만들고, 마지막이면 기다리던 첫 이슈를 시작한다"""
        parent = onboarding.parent_of(body)
        following = onboarding.next_step(body)
        if following:
            await self.create_onboarding_issue(repo, following, parent)
            return
        if onboarding.step_of(body) == onboarding.LAST_STEP and parent:
            try:
                await asyncio.to_thread(
                    self.github.add_comment, repo, parent,
                    "## ▶️ 온보딩 완료\n\n규칙 문답, 전체 WBS, 기본 문서가 준비되어 이 이슈의 대기 검토를 시작합니다."
                )
            except Exception as e:
                logger.warning(f"온보딩 완료 코멘트 실패 (무시): {e}")
            await self.process_stage("pending", parent, repo)

    async def _broadcast_stage(self, issue_number: int, repo: str, new_stage: str):
        """단계가 바뀐 것을 화면에 알린다"""
        from websocket import manager
        await manager.broadcast({
            "type": "issue_updated",
            "issue_id": issue_number,
            "repo": repo,
            "new_stage": new_stage
        })

    async def _request_qa_check(self, task: Task, repo: str):
        """QA 단계: 대표에게 화면 확인을 요청한다 (종료 → 이슈 닫힘, 대기 → 재작업)"""
        from approval import get_approval_queue
        from websocket import manager

        get_approval_queue().request_approval(task.issue_number, Stage.QA.value, repo)
        await manager.broadcast({"type": "approval_updated", "issue": task.issue_number, "repo": repo, "status": "pending"})

        manual = self.issue_key(repo, task.issue_number) in self._manual_qa
        self._manual_qa.discard(self.issue_key(repo, task.issue_number))
        what = (
            "서버가 자동으로 처리할 수 없는 항목입니다. 위 \"대표 조치 필요\" 코멘트대로 조치한 뒤 **종료**를 눌러 주세요."
            if manual else "개발 및 배포가 끝났습니다. 화면을 확인해 주세요."
        )
        body = (
            "## ✅ ihatediv QA 확인 요청\n\n"
            f"{what}\n\n"
            "- **종료**: 이슈를 닫습니다.\n"
            "- **대기**: 대기 단계로 돌려보내 재작업합니다.\n\n"
            "대시보드의 QA 대기 패널에서 선택하세요.\n\n---\n*ihatediv 자동화 시스템*"
        )
        try:
            await asyncio.to_thread(self.github.add_comment, repo, task.issue_number, body)
        except Exception as e:
            logger.warning(f"QA 확인 요청 코멘트 실패 (무시): {e}")

    async def _agent_for(self, task: Task, repo: str):
        """단계별 에이전트. 온보딩 1번 이슈(AGENTS.md 문답)는 대기 단계에서 분류 대신 문답 에이전트가 맡는다"""
        if task.stage == Stage.PENDING:
            try:
                issue = await asyncio.to_thread(self.github.get_issue, repo, task.issue_number)
                if onboarding.step_of(issue.get("body")) == 1:
                    from agents.onboarding_qna import OnboardingQnAAgent
                    return OnboardingQnAAgent(self.llm, self.github)
            except Exception as e:
                logger.warning(f"온보딩 여부 확인 실패 (일반 분류로 진행): {e}")
        return self.get_agent(task.stage)

    def get_agent(self, stage: Stage):
        """단계에 해당하는 에이전트 반환 (QA는 사람 단계라 없음)"""
        from agents.triage import TriageAgent
        from agents.plan_design import PlanDesignAgent
        from agents.development import DevelopmentAgent

        agent_map = {
            Stage.PENDING: TriageAgent,
            Stage.PLANNING: PlanDesignAgent,
            Stage.DEVELOPMENT: DevelopmentAgent,
        }
        agent_cls = agent_map.get(stage)
        return agent_cls(self.llm, self.github) if agent_cls else None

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
                logger.warning(f"{issue_key}의 {stage} 단계가 연쇄로 {MAX_CHAIN_PER_STAGE}회를 넘어 중단합니다.")
                try:
                    await asyncio.to_thread(
                        self.github.add_comment, repo, issue_number,
                        f"⚠️ {stage} 단계가 자동으로 {MAX_CHAIN_PER_STAGE}회 반복돼 멈췄습니다. 내용을 확인한 뒤 직접 단계를 옮겨 주세요."
                    )
                except Exception as e:
                    logger.warning(f"중단 안내 코멘트 실패 (무시): {e}")
                return

        task_key = task.key()
        if task_key in self._queued_tasks:
            logger.info(f"중복 작업 감지, 건너뜀: {task_key}")
            return

        # 잠금 상태를 확인하고 대기 (이미 진행 중이면)
        lock = self._get_issue_lock(repo, issue_number)
        if lock.locked():
            logger.info(f"이슈 #{issue_number}가 이미 처리 중입니다. 대기열에 추가합니다.")

        self._queued_tasks.add(task_key)
        await self.task_queue.put(task)
        logger.info(f"{stage} 단계 작업이 큐에 추가되었습니다. 이슈 번호: #{issue_number}")

    def get_stage_agent(self, stage: Stage) -> str:
        """단계별 담당 이름 반환"""
        agent_map = {
            Stage.PENDING: "triage-agent",
            Stage.PLANNING: "plan-design-agent",
            Stage.DEVELOPMENT: "development-agent",
            Stage.QA: "representative",
        }
        return agent_map.get(stage, "unknown-agent")


# 전역 인스턴스
orchestrator = Orchestrator()
