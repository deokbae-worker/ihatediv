"""온보딩(문답 → ROADMAP → 기본 문서) 규칙 테스트"""

import pytest
from unittest.mock import AsyncMock, Mock

import onboarding
from agents.development import DevelopmentAgent
from agents.onboarding_qna import OnboardingQnAAgent


def test_step_marker_and_next():
    body = onboarding.issue_spec(1)["body"]
    assert onboarding.step_of(body) == 1
    assert onboarding.next_step(body) == 2
    assert onboarding.next_step(onboarding.issue_spec(3)["body"]) == 0
    assert onboarding.step_of("일반 이슈") == 0


def test_templates_present():
    assert "WBS" in onboarding.templates_text(2)
    assert "README.md" in onboarding.templates_text(3)


def test_qna_record_and_append_keep_existing():
    comments = [
        {"body": f"{onboarding.QUESTION_HEADER} (1차)\n\n1. 사용자는 누구인가요?"},
        {"body": f"{onboarding.ANSWER_HEADER}\n\n대표가 ...\n\n**사유:** 1인 사용자"},
    ]
    record = onboarding.build_qna_record(comments)
    assert "사용자는 누구인가요" in record and "1인 사용자" in record
    out = onboarding.append_qna("# 규칙\n내용\n", record, "2026-12-13")
    assert out.startswith("# 규칙\n내용")
    assert "## 문답 기록" in out and "1인 사용자" in out


def test_parse_questions():
    assert OnboardingQnAAgent._parse_questions("NONE") == []
    assert OnboardingQnAAgent._parse_questions("서론\n1. 가\n2) 나\n설명") == ["1. 가", "2) 나"]


def test_fix_docs_moves_to_docs_and_fixes_claude():
    changes = [
        {"path": "DEPLOYMENT.md", "content": "d"},
        {"path": "README.md", "content": "r"},
        {"path": "CLAUDE.md", "content": "마음대로"},
    ]
    fixed = {c["path"]: c["content"] for c in DevelopmentAgent._fix_onboarding_docs(changes, 3)}
    assert "docs/DEPLOYMENT.md" in fixed and "DEPLOYMENT.md" not in fixed
    assert fixed["CLAUDE.md"] == "@AGENTS.md\n"


@pytest.mark.asyncio
async def test_qna_asks_then_moves_to_qa():
    github = Mock()
    github.get_comments.return_value = []
    github.get_agents_md.return_value = "# 규칙"
    llm = Mock(chat=AsyncMock(return_value="1. 목표는 무엇인가요?"))
    result = await OnboardingQnAAgent(llm, github).execute({"repo": "o/r", "issue_number": 1})
    assert result["data"]["questions"] == ["1. 목표는 무엇인가요?"]
    github.replace_label_group.assert_called_with("o/r", 1, "stage/", "stage/qa")


@pytest.mark.asyncio
async def test_qna_none_moves_to_development():
    github = Mock()
    github.get_comments.return_value = []
    github.get_agents_md.return_value = "# 규칙"
    llm = Mock(chat=AsyncMock(return_value="NONE"))
    await OnboardingQnAAgent(llm, github).execute({"repo": "o/r", "issue_number": 1})
    github.replace_label_group.assert_called_with("o/r", 1, "stage/", "stage/development")


@pytest.mark.asyncio
async def test_qna_without_agents_md_reports_error():
    github = Mock()
    github.get_comments.return_value = []
    github.get_agents_md.return_value = ""
    result = await OnboardingQnAAgent(Mock(), github).execute({"repo": "o/r", "issue_number": 1})
    assert result["status"] == "error"
