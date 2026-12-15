"""기획 → 디자인으로 넘기는 앞 단계 결과가 잘리지 않는지"""

from unittest.mock import Mock, patch

from agents.design import DesignAgent


def test_design_gets_full_plan_document_not_cut_dict():
    """설계 문서 전문(data.design_document)을 넘긴다. dict 문자열 앞 500자만 넘기면 문서가 중간에 끊긴다"""
    plan_doc = "# 설계 문서\n" + "가" * 3000 + "\n끝 문단"
    agent = DesignAgent(Mock(), Mock())
    messages = agent._build_prompt("역할", "이슈", {"planning": {"status": "success", "data": {"design_document": plan_doc}}})
    user = messages[1]["content"]
    assert "끝 문단" in user and "'status'" not in user


import pytest
from unittest.mock import AsyncMock
from agents.development import DevelopmentAgent, BRIEF_RETRY


@pytest.mark.asyncio
async def test_development_retries_once_with_brief_instruction_when_empty():
    """생각만 하다 한도에 걸려 본문이 비면, 생각을 줄이라는 지시를 붙여 한 번 더 묻는다"""
    llm = Mock(chat=AsyncMock(side_effect=["", "===FILE: a.ts===\nx\n===END_FILE==="]))
    agent = DevelopmentAgent(llm, Mock())
    out = await agent._ask([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}])
    assert out.startswith("===FILE")
    retry_messages = llm.chat.await_args_list[1].args[0]
    assert retry_messages[-1]["content"] == "u" + BRIEF_RETRY and retry_messages[0]["content"] == "s"


def test_status_reports_plan_or_design_step_of_current_agent():
    """현황의 current.step으로 기획(설계)·디자인 중 무엇을 하는지 알린다"""
    from orchestrator import Orchestrator
    orch = Orchestrator()
    orch._current = {"repo": "o/r", "issue": 10, "stage": "planning", "started_at": 0}
    orch._current_agent = Mock(step="design")
    with patch.object(orch.github, "remaining_requests", return_value=None):
        assert orch.status()["current"]["step"] == "design"
