"""대기 검토(Triage)와 기획 및 디자인 합성 에이전트, 단계별 모델 설정 테스트"""
import pytest
from unittest.mock import AsyncMock, Mock

from agents.triage import TriageAgent
from agents.plan_design import PlanDesignAgent
from agents.planning import PlanningAgent
from agents.development import DevelopmentAgent


def _github():
    gh = Mock()
    gh.get_issue = Mock(return_value={"title": "버튼 색 변경", "body": "파란색으로", "labels": []})
    gh.add_comment = Mock()
    gh.replace_label_group = Mock()
    return gh


@pytest.mark.asyncio
@pytest.mark.parametrize("answer,expected", [
    ("NEXT: development\nREASON: 작고 명확한 수정입니다.", "development"),
    ("NEXT: planning\nREASON: 요구사항이 불분명합니다.", "planning"),
    ("잘 모르겠습니다", "planning"),  # 형식이 틀리면 안전하게 기획부터
])
async def test_triage_routes_issue(answer, expected):
    llm = Mock()
    llm.chat = AsyncMock(return_value=answer)
    gh = _github()
    result = await TriageAgent(llm, gh).execute({"repo": "o/r", "issue_number": 3})

    assert result["status"] == "success"
    gh.replace_label_group.assert_called_once_with("o/r", 3, "stage/", f"stage/{expected}")
    assert "대기 검토" in gh.add_comment.call_args.args[2]


@pytest.mark.asyncio
async def test_plan_design_runs_both_and_moves_to_development_once():
    llm = Mock()
    llm.chat = AsyncMock(return_value="문서 내용")
    gh = _github()
    result = await PlanDesignAgent(llm, gh).execute({"repo": "o/r", "issue_number": 4})

    assert result["status"] == "success"
    # 기획 코멘트 + 디자인 코멘트, 라벨은 마지막에 한 번만 개발로
    comments = [c.args[2] for c in gh.add_comment.call_args_list]
    assert any("설계 문서" in c for c in comments) and any("디자인 문서" in c for c in comments)
    gh.replace_label_group.assert_called_once_with("o/r", 4, "stage/", "stage/development")


@pytest.mark.asyncio
async def test_plan_design_stops_when_planning_fails():
    llm = Mock()
    llm.chat = AsyncMock(return_value="x")
    gh = _github()
    agent = PlanDesignAgent(llm, gh)
    agent.planner.execute = AsyncMock(return_value={"status": "error", "message": "실패", "data": None})
    agent.designer.execute = AsyncMock()
    result = await agent.execute({"repo": "o/r", "issue_number": 5})

    assert result["status"] == "error"
    agent.designer.execute.assert_not_called()
    gh.replace_label_group.assert_not_called()


def test_stage_models_are_configurable(monkeypatch):
    """기획·디자인은 PLANNING_MODEL, 개발은 DEVELOPMENT_MODEL, 없으면 AGENT_MODEL/DEFAULT_MODEL"""
    monkeypatch.setenv("PLANNING_MODEL", "gemma-test")
    monkeypatch.setenv("DEVELOPMENT_MODEL", "qwen-test")
    monkeypatch.setenv("DEFAULT_MODEL", "fallback")
    assert PlanningAgent(Mock(), Mock()).model == "gemma-test"
    assert PlanDesignAgent(Mock(), Mock()).model == "gemma-test"
    assert TriageAgent(Mock(), Mock()).model == "gemma-test"
    assert DevelopmentAgent(Mock(), Mock()).model == "qwen-test"

    monkeypatch.delenv("PLANNING_MODEL")
    monkeypatch.delenv("DEVELOPMENT_MODEL")
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    assert PlanningAgent(Mock(), Mock()).model == "fallback"
    assert DevelopmentAgent(Mock(), Mock()).model == "fallback"
