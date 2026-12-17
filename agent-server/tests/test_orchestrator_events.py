"""오케스트레이터 진행 이벤트 테스트"""
import pytest
from unittest.mock import AsyncMock, patch

from orchestrator import Orchestrator, Stage, Task


@pytest.mark.asyncio
async def test_agent_events_are_broadcast():
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "success", "output": {}}
    task = Task(stage=Stage.DEVELOPMENT, issue_number=1, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "get_issue", return_value={"body": "", "labels": ["stage/development"]}), \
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
    task = Task(stage=Stage.DEVELOPMENT, issue_number=1, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "get_issue", return_value={"body": "", "labels": ["stage/development"]}), \
         patch.object(orch.github, "add_comment"), \
         patch("websocket.manager.broadcast", new=AsyncMock()) as broadcast:
        with pytest.raises(RuntimeError):
            await orch._execute_task(task)

    types = [c.args[0]["type"] for c in broadcast.call_args_list]
    assert types == ["agent_started", "agent_failed"]


# ---- QA 단계와 연쇄 실행 ----

@pytest.mark.asyncio
async def test_qa_stage_only_requests_check_without_agent():
    """QA 단계는 에이전트 없이 대표에게 화면 확인을 요청만 한다"""
    orch = Orchestrator()
    task = Task(stage=Stage.QA, issue_number=6, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent") as get_agent, \
         patch.object(orch.github, "add_comment"), \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch("approval.ApprovalQueue.request_approval") as request:
        await orch._execute_task(task)

    get_agent.assert_not_called()
    request.assert_called_once_with(6, "qa", "o/r")


@pytest.mark.asyncio
async def test_pending_goes_straight_to_development_without_agent():
    """대기는 대기 검토 없이 바로 개발로 옮긴다 (v2.0.0: 에이전트를 부르지 않는다)"""
    orch = Orchestrator()
    task = Task(stage=Stage.PENDING, issue_number=7, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent") as get_agent, \
         patch.object(orch.github, "get_issue", return_value={"body": "그냥 이슈", "labels": ["stage/pending"]}), \
         patch.object(orch.github, "replace_label_group") as relabel, \
         patch.object(orch, "process_stage", new=AsyncMock()) as process, \
         patch("websocket.manager.broadcast", new=AsyncMock()):
        await orch._execute_task(task)

    get_agent.assert_not_called()
    relabel.assert_called_once_with("o/r", 7, "stage/", "stage/development")
    process.assert_awaited_once_with("development", 7, "o/r", chained=True)


@pytest.mark.asyncio
async def test_development_to_qa_chain_requests_human_check():
    """개발 및 배포가 끝나 QA로 넘어가면 그 단계가 이어서 실행된다(대표 확인 요청)"""
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "success", "output": {}}
    task = Task(stage=Stage.DEVELOPMENT, issue_number=8, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "get_issue", return_value={"labels": ["stage/qa"]}), \
         patch.object(orch, "process_stage", new=AsyncMock()) as process, \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch.object(orch.cache, "save"):
        await orch._execute_task(task)

    process.assert_awaited_once_with("qa", 8, "o/r", chained=True)


@pytest.mark.asyncio
async def test_chain_stops_after_max_repeats():
    """같은 단계가 연쇄로 너무 많이 반복되면 멈추고 안내 코멘트를 남긴다"""
    from orchestrator import MAX_CHAIN_PER_STAGE
    orch = Orchestrator()

    with patch.object(orch.github, "add_comment") as comment:
        for _ in range(MAX_CHAIN_PER_STAGE):
            await orch.process_stage("development", 18, "o/r", chained=True)
            orch._queued_tasks.clear()
        comment.assert_not_called()
        await orch.process_stage("development", 18, "o/r", chained=True)

    comment.assert_called_once()
    # 사용자가 직접 옮기면 횟수가 지워져 다시 실행된다
    await orch.process_stage("development", 18, "o/r")
    assert not any(k.startswith("o/r#18:") for k in orch._chain_counts)


@pytest.mark.asyncio
async def test_agent_error_result_is_reported_on_the_issue():
    """에이전트가 오류를 돌려주면(권한 없음, PR 생성 실패 등) 이유를 이슈 코멘트로 남긴다"""
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.return_value = {"status": "error", "message": "PR 생성 실패: 403 권한 없음"}
    task = Task(stage=Stage.DEVELOPMENT, issue_number=9, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "add_comment") as comment, \
         patch.object(orch.github, "get_issue", return_value={"labels": ["stage/development"]}), \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch.object(orch.cache, "save"):
        await orch._execute_task(task)

    assert "PR 생성 실패: 403 권한 없음" in comment.call_args.args[2]


@pytest.mark.asyncio
async def test_agent_exception_is_reported_on_the_issue():
    orch = Orchestrator()
    agent = AsyncMock()
    agent.execute.side_effect = RuntimeError("LLM API 오류: Connection error.")
    task = Task(stage=Stage.DEVELOPMENT, issue_number=9, repo_owner="o", repo_name="r")

    with patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch.github, "get_issue", return_value={"body": "", "labels": ["stage/development"]}), \
         patch.object(orch.github, "add_comment") as comment, \
         patch("websocket.manager.broadcast", new=AsyncMock()):
        with pytest.raises(RuntimeError):
            await orch._execute_task(task)

    assert "Connection error" in comment.call_args.args[2]
