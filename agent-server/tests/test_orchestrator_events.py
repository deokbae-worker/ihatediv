"""오케스트레이터 진행 이벤트 테스트"""
import pytest
from unittest.mock import AsyncMock, patch

from orchestrator import Orchestrator, Stage, Task


@pytest.mark.asyncio
async def test_agent_events_are_broadcast():
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "success", "output": {}}
    task = Task(stage=Stage.PLANNING, issue_number=1, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch("websocket.manager.broadcast", new=AsyncMock()) as broadcast, \
         patch.object(orch.cache, "save"):
        await orch._execute_task(task)

    types = [c.args[0]["type"] for c in broadcast.call_args_list]
    assert types == ["agent_started", "agent_finished"]


@pytest.mark.asyncio
async def test_agent_failure_is_broadcast():
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.side_effect = RuntimeError("boom")
    task = Task(stage=Stage.PLANNING, issue_number=1, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch("websocket.manager.broadcast", new=AsyncMock()) as broadcast:
        with pytest.raises(RuntimeError):
            await orch._execute_task(task)

    types = [c.args[0]["type"] for c in broadcast.call_args_list]
    assert types == ["agent_started", "agent_failed"]


# ---- 확인 단계와 연쇄 실행 ----

@pytest.mark.asyncio
async def test_deploy_success_moves_to_confirm_and_requests_approval():
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "success", "output": {}}
    task = Task(stage=Stage.DEPLOY, issue_number=5, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "replace_label_group") as replace, \
         patch.object(orch.github, "add_comment"), \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch("approval.ApprovalQueue.request_approval") as request, \
         patch("notification.NotificationManager.send_approval_request", new=AsyncMock()), \
         patch.object(orch.cache, "save"):
        await orch._execute_task(task)

    replace.assert_called_once_with("o/r", 5, "stage/", "stage/confirm")
    request.assert_called_once_with(5, "confirm", "o/r")


@pytest.mark.asyncio
async def test_confirm_stage_only_requests_approval_without_agent():
    orch = Orchestrator()
    task = Task(stage=Stage.CONFIRM, issue_number=6, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent") as get_agent, \
         patch.object(orch.github, "add_comment"), \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch("approval.ApprovalQueue.request_approval") as request, \
         patch("notification.NotificationManager.send_approval_request", new=AsyncMock()):
        await orch._execute_task(task)

    get_agent.assert_not_called()
    request.assert_called_once_with(6, "confirm", "o/r")


@pytest.mark.asyncio
async def test_agent_label_change_chains_to_next_stage():
    """에이전트가 단계 라벨을 바꾸면 웹훅 없이도 다음 에이전트를 이어서 실행한다"""
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "success", "output": {}}
    task = Task(stage=Stage.PLANNING, issue_number=7, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "get_issue", return_value={"labels": ["stage/design"]}), \
         patch.object(orch, "process_stage", new=AsyncMock()) as process, \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch.object(orch.cache, "save"):
        await orch._execute_task(task)

    process.assert_awaited_once_with("design", 7, "o/r", chained=True)


@pytest.mark.asyncio
async def test_chain_stops_after_max_repeats():
    """같은 단계가 연쇄로 너무 많이 반복되면 멈추고 안내 코멘트를 남긴다"""
    from orchestrator import MAX_CHAIN_PER_STAGE
    orch = Orchestrator()

    with patch.object(orch.github, "add_comment") as comment:
        for _ in range(MAX_CHAIN_PER_STAGE):
            await orch.process_stage("development", 8, "o/r", chained=True)
            orch._queued_tasks.clear()
        comment.assert_not_called()
        await orch.process_stage("development", 8, "o/r", chained=True)

    comment.assert_called_once()
    # 사용자가 직접 옮기면 횟수가 지워져 다시 실행된다
    await orch.process_stage("development", 8, "o/r")
    assert not any(k.startswith("o/r#8:") for k in orch._chain_counts)
