"""Planning Agent 테스트"""

import pytest
from unittest.mock import Mock, AsyncMock
from agents.planning import PlanningAgent


@pytest.fixture
def mock_llm_client():
    """LLM 클라이언트 목"""
    client = Mock()
    client.chat = AsyncMock(return_value="## 분석 결과\n\n- 요구사항: 테스트입니다")
    return client


@pytest.fixture
def mock_github_client():
    """GitHub 클라이언트 목"""
    client = Mock()
    client.get_issue = Mock(return_value={
        "title": "feat: 테스트 이슈",
        "body": "이슈 내용",
        "comments": []
    })
    client.add_labels = Mock()
    return client


@pytest.fixture
def planning_agent(mock_llm_client, mock_github_client):
    """Planning Agent 인스턴스"""
    return PlanningAgent(mock_llm_client, mock_github_client)


class TestPlanningAgent:
    """PlanningAgent 테스트"""

    def test_agent_initialization(self, mock_llm_client, mock_github_client):
        """에이전트 초기화 테스트"""
        agent = PlanningAgent(mock_llm_client, mock_github_client)

        assert agent.llm is mock_llm_client
        assert agent.github is mock_github_client

    @pytest.mark.asyncio
    async def test_execute_issue(self, planning_agent, mock_llm_client, mock_github_client):
        """이슈 실행 테스트"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "test/repo",
            "previous_results": {}
        }
        mock_llm_client.chat.return_value = """
## 요구사항 분석
- 사용자 로그인 기능

## design
---
USER_STORY: 사용자로서, 로그인할 수 있다.
ACCEPTANCE_CRITERIA:
- username: test
PASSWORD: test1234
"""

        # When
        result = await planning_agent.execute(task)

        # Then
        assert result["status"] == "success"
        assert "user_stories" in result["data"]
        mock_llm_client.chat.assert_called_once()

        # LLM 호출 시 시스템 프롬프트 (역할 지정) 포함 여부
        system_prompt = mock_llm_client.chat.call_args[0][0][0]["content"]
        assert " architect" in system_prompt.lower()

    @pytest.mark.asyncio
    async def test_execute_repo(self, planning_agent, mock_llm_client, mock_github_client):
        """저장소 실행 테스트"""
        # Given
        task = {
            "repo": "test/repo",
            "previous_results": {}
        }

        # When
        result = await planning_agent.execute(task)

        # Then
        assert result["status"] == "info"
        assert result["data"] is None

    @pytest.mark.asyncio
    async def test_missing_repo_info(self, planning_agent, mock_llm_client):
        """저장소 정보 없는 경우"""
        # Given
        task = {
            "issue_number": 1,
            "previous_results": {}
        }

        # When
        result = await planning_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "정보" in result["message"]

    @pytest.mark.asyncio
    async def test_invalid_repo_format(self, planning_agent, mock_llm_client):
        """잘못된 저장소 형식"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "invalid",
            "previous_results": {}
        }

        # When
        result = await planning_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "형식" in result["message"]


def test_agent_model_follows_default_model_env(monkeypatch):
    """AGENT_MODEL이 없으면 .env의 DEFAULT_MODEL을 따른다"""
    from agents.planning import PlanningAgent
    monkeypatch.delenv("AGENT_MODEL", raising=False)
    monkeypatch.setenv("DEFAULT_MODEL", "my-local-model")
    assert PlanningAgent(Mock(), Mock()).model == "my-local-model"
    monkeypatch.setenv("AGENT_MODEL", "agent-only-model")
    assert PlanningAgent(Mock(), Mock()).model == "agent-only-model"
