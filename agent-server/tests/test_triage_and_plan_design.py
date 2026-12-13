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


def _llm(*answers):
    """호출 순서대로 답을 돌려주는 LLM 목 (기록된 model 인자로 누가 판단했는지 확인)"""
    llm = Mock()
    llm.chat = AsyncMock(side_effect=list(answers))
    return llm


@pytest.mark.asyncio
async def test_planner_claims_and_developer_is_never_asked(monkeypatch):
    """기획·디자인 담당자가 맡으면 개발자는 보지 않는다 (gemma만 로드)"""
    monkeypatch.setenv("PLANNING_MODEL", "gemma-test")
    monkeypatch.setenv("DEVELOPMENT_MODEL", "qwen-test")
    llm = _llm("CLAIM: yes\nREASON: 요구사항이 불분명합니다.")
    gh = _github()
    result = await TriageAgent(llm, gh).execute({"repo": "o/r", "issue_number": 3})

    assert result["data"]["next_stage"] == "planning"
    assert llm.chat.await_count == 1 and llm.chat.await_args.kwargs["model"] == "gemma-test"
    gh.replace_label_group.assert_called_once_with("o/r", 3, "stage/", "stage/planning")


@pytest.mark.asyncio
async def test_developer_claims_after_planner_passes(monkeypatch):
    """기획 담당자가 안 맡고 개발자가 맡으면 바로 개발 및 배포로 간다 (순서: gemma → qwen)"""
    monkeypatch.setenv("PLANNING_MODEL", "gemma-test")
    monkeypatch.setenv("DEVELOPMENT_MODEL", "qwen-test")
    llm = _llm("CLAIM: no\nREASON: 작고 명확합니다.", "CLAIM: yes\nREASON: 바로 고칠 수 있습니다.")
    gh = _github()
    result = await TriageAgent(llm, gh).execute({"repo": "o/r", "issue_number": 3})

    assert result["data"]["next_stage"] == "development"
    assert [c.kwargs["model"] for c in llm.chat.await_args_list] == ["gemma-test", "qwen-test"]
    comment = gh.add_comment.call_args.args[2]
    assert "기획 및 디자인 담당자" in comment and "풀스택 개발자" in comment and "바로 고칠 수 있습니다" in comment
    gh.replace_label_group.assert_called_once_with("o/r", 3, "stage/", "stage/development")


@pytest.mark.asyncio
async def test_neither_claims_goes_to_planning():
    llm = _llm("CLAIM: no\nREASON: 단순합니다.", "CLAIM: no\nREASON: 정보가 부족합니다.")
    gh = _github()
    result = await TriageAgent(llm, gh).execute({"repo": "o/r", "issue_number": 3})
    assert result["data"]["next_stage"] == "planning"
    assert "둘 다 바로 맡지 않아" in gh.add_comment.call_args.args[2]


@pytest.mark.asyncio
@pytest.mark.parametrize("planner,developer,expected", [
    ("모르겠습니다", None, "planning"),                    # 기획 판단 형식 오류 → 기획이 맡는 쪽(안전)
    ("CLAIM: no\nREASON: x", "모르겠습니다", "planning"),   # 개발자 판단 형식 오류 → 맡지 않음 → 기획
])
async def test_unparseable_answers_fall_back_to_planning(planner, developer, expected):
    llm = _llm(*[a for a in (planner, developer) if a is not None])
    result = await TriageAgent(llm, _github()).execute({"repo": "o/r", "issue_number": 3})
    assert result["data"]["next_stage"] == expected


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
