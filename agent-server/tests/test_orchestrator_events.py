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
