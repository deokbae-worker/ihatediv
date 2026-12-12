"""Development Agent 테스트"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from agents.development import DevelopmentAgent


@pytest.fixture
def mock_llm_client():
    """LLM 클라이언트 목"""
    client = Mock()
    client.chat = AsyncMock(return_value="===FILE: test.py===\nprint('test')\n===END_FILE===")
    return client


@pytest.fixture
def mock_github_client():
    """GitHub 클라이언트 목"""
    client = Mock()
    client.get_issue = Mock(return_value={"title": "Test Issue", "body": "Test Body"})
    client.add_labels = Mock()
    return client


@pytest.fixture
def development_agent(mock_llm_client, mock_github_client):
    """Development Agent 인스턴스"""
    return DevelopmentAgent(mock_llm_client, mock_github_client)


class TestDevelopmentAgent:
    """DevelopmentAgent 테스트"""

    def test_agent_initialization(self, mock_llm_client, mock_github_client):
        """에이전트 초기화 테스트"""
        agent = DevelopmentAgent(mock_llm_client, mock_github_client)

        assert agent.llm is mock_llm_client
        assert agent.github is mock_github_client
        assert agent.workspace is not None

    @pytest.mark.asyncio
    async def test_execute_with_valid_repo(self, development_agent, mock_llm_client, mock_github_client):
        """유효한 저장소로 작업 실행"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "test/repo",
            "previous_results": {}
        }

        # When
        result = await development_agent.execute(task)

        # Then
        assert result["status"] == "success"
        assert result["pr_url"] is not None
        mock_llm_client.chat.assert_once()

    @pytest.mark.asyncio
    async def test_execute_with_invalid_repo_format(self, development_agent, mock_llm_client):
        """잘못된 저장소 형식으로 작업 실행"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "invalid-repo",
            "previous_results": {}
        }

        # When
        result = await development_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "형식" in result["message"]

    @pytest.mark.asyncio
    async def test_execute_with_missing_repo(self, development_agent, mock_llm_client):
        """저장소 정보 없이 작업 실행"""
        # Given
        task = {
            "issue_number": 1,
            "previous_results": {}
        }

        # When
        result = await development_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "정보" in result["message"]

    @pytest.mark.asyncio
    async def test_execute_with_incomplete_data(self, development_agent, mock_github_client):
        """데이터 불완전으로 작업 실행"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "test/repo"
            # previous_results 없음
        }

        # When
        github = Mock()
        github.get_issue.return_value = {"title": "Test", "body": ""}
        result = await development_agent.execute(task)

        # Then
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_execute_with_zero_issue_number(self, development_agent, mock_llm_client):
        """이슈 번호 1로 작업 실행"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "test/repo",
            "previous_results": {}
        }

        # When
        result = await development_agent.execute(task)

        # Then
        assert result["status"] == "success"
