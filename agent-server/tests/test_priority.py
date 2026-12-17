"""개발 차례(중요도 순)와 중요도 높음 끼어들기 (v2.0.0 대표 결정: 서버 장애 같은 일은 50분을 기다릴 수 없다)"""
import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from orchestrator import Orchestrator
from task_types import PRIORITY_ORDER, PriorityTaskQueue, Stage, Task

HIGH, NORMAL, LOW = PRIORITY_ORDER["높음"], PRIORITY_ORDER["보통"], PRIORITY_ORDER["낮음"]


def _task(number, priority, stage=Stage.DEVELOPMENT):
    return Task(stage=stage, issue_number=number, repo_owner="o", repo_name="r", priority=priority)


@pytest.mark.asyncio
async def test_queue_takes_high_first_then_arrival_order():
    q = PriorityTaskQueue()
    for t in (_task(1, NORMAL), _task(2, LOW), _task(3, HIGH), _task(4, NORMAL)):
        await q.put(t)
    assert [(await q.get()).issue_number for _ in range(4)] == [3, 1, 4, 2]


@pytest.mark.asyncio
async def test_raising_priority_of_a_queued_task_moves_it_ahead():
    q = PriorityTaskQueue()
    await q.put(_task(1, NORMAL))
    await q.put(_task(2, LOW))
    assert q.reprioritize("o/r", 2, HIGH) is True
    assert (await q.get()).issue_number == 2
    assert q.reprioritize("o/r", 99, HIGH) is False


@pytest.mark.asyncio
async def test_queue_join_waits_until_every_task_is_done():
    q = PriorityTaskQueue()
    await q.put(_task(1, NORMAL))
    await q.get()
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(q.join(), timeout=0.05)
    q.task_done()
    await asyncio.wait_for(q.join(), timeout=0.5)


@pytest.mark.asyncio
async def test_high_priority_goes_first_without_stopping_current_development():
    """높음은 줄 맨 앞에 서지만 지금 하는 개발은 끝까지 한다 (멈추고 이어 가는 경로가 불안정해 2026-12-17 대표 결정으로 뺌)"""
    orch = Orchestrator()
    await orch.task_queue.put(_task(4, NORMAL))
    orch._current = {"repo": "o/r", "issue": 1, "stage": "development", "priority": NORMAL, "started_at": 0}
    with patch.object(orch.github, "get_issue", return_value={"labels": ["priority/높음", "stage/pending"]}), \
         patch("agent_runner.request_preempt") as preempt:
        await orch.process_stage("pending", 5, "o/r")
        orch.reprioritize("o/r", 4, "높음")
    preempt.assert_not_called()
    # 둘 다 높음이 되어 먼저 줄 선 4번, 5번 순서로 나온다
    assert [(await orch.task_queue.get()).issue_number for _ in range(2)] == [4, 5]


@pytest.mark.asyncio
async def test_next_development_waits_until_other_pr_of_same_repo_is_done(monkeypatch):
    """같은 저장소의 다른 PR을 감시하는 동안 다음 개발은 기다린다 (병합 전 main에서 갈라져 충돌하지 않게)"""
    orch = Orchestrator()
    watching = asyncio.get_running_loop().create_future()
    orch._deliveries = {"o/r#3": watching, "x/y#1": asyncio.get_running_loop().create_future()}
    real_sleep = asyncio.sleep
    waits = []

    async def fake_sleep(seconds):
        waits.append(seconds)
        watching.set_result(None)  # 앞 PR이 병합됐다
        await real_sleep(0)

    monkeypatch.setattr("orchestrator.asyncio.sleep", fake_sleep)
    await orch._wait_for_open_pulls(_task(5, NORMAL))
    assert len(waits) == 1
    # 다른 저장소의 PR과 자기 이슈의 PR은 기다리지 않는다
    orch._deliveries = {"o/r#5": asyncio.get_running_loop().create_future(), "x/y#1": asyncio.get_running_loop().create_future()}
    await orch._wait_for_open_pulls(_task(5, NORMAL))
    assert len(waits) == 1


@pytest.mark.asyncio
async def test_legacy_planning_stage_moves_to_development():
    """옛 기획 및 디자인 라벨이 남은 이슈는 개발로 옮겨 이어 간다 (다시 열린 옛 이슈 등)"""
    orch = Orchestrator()
    with patch.object(orch.github, "get_issue", return_value={"labels": ["stage/planning"]}), \
         patch.object(orch.github, "replace_label_group") as relabel, \
         patch.object(orch, "_broadcast_stage", new=AsyncMock()):
        await orch.process_stage("planning", 6, "o/r")
    relabel.assert_called_once_with("o/r", 6, "stage/", "stage/development")
    assert (await orch.task_queue.get()).stage == Stage.DEVELOPMENT


@pytest.mark.asyncio
async def test_pr_fix_waits_while_other_high_priority_issue_develops(monkeypatch):
    """중요도 높은 이슈가 개발되는 동안 다른 이슈의 PR 수정(모델 사용)은 미룬다"""
    orch = Orchestrator()
    orch._current = {"repo": "o/r", "issue": 1, "stage": "development", "priority": HIGH, "started_at": 0}
    fixer = AsyncMock(return_value=True)
    real_sleep = asyncio.sleep
    calls = []

    async def fake_sleep(seconds):
        calls.append(seconds)
        orch._current = None  # 높음 개발이 끝났다
        await real_sleep(0)

    monkeypatch.setattr("orchestrator.asyncio.sleep", fake_sleep)
    assert await orch.tracked_fixer("o/r", 9, fixer)() is True
    assert calls and fixer.await_count == 1
    # 높음 개발 중이어도 자기 이슈의 수정은 미루지 않는다
    assert orch.high_priority_developing("o/r", 1) is False


@pytest.mark.asyncio
async def test_paused_task_is_queued_again_with_the_same_turn():
    """양보한 작업은 같은 중요도·순번으로 다시 줄을 서, 그 중요도의 맨 앞에서 이어 간다"""
    orch = Orchestrator()
    paused = _task(1, NORMAL)
    await orch.task_queue.put(paused)
    later = _task(2, NORMAL)
    await orch.task_queue.put(later)
    orch.running = True

    async def run_once(task):
        orch.running = False
        return "requeue" if task.issue_number == 1 else None

    with patch.object(orch, "_execute_task", side_effect=run_once):
        await orch._worker()
    # 1번이 다시 줄을 섰고, 순번이 그대로라 2번보다 먼저 나온다
    assert (await orch.task_queue.get()).issue_number == 1
