"""Deploy Agent 테스트"""

import pytest
from unittest.mock import Mock, AsyncMock
from agents.deploy import DeployAgent


@pytest.fixture
def mock_llm_client():
    """LLM 클라이언트 목"""
    client = Mock()
    client.chat = AsyncMock(return_value="## 배포 결과\n\n- 배포 성공")
    return client


@pytest.fixture
def mock_github_client():
    """GitHub 클라이언트 목"""
    client = Mock()
    client.get_issue = Mock(return_value={
        "title": "feat: 테스트 이슈",
        "body": "이슈 내용"
    })
    client.add_labels = Mock()
    return client


@pytest.fixture
def deploy_agent(mock_llm_client, mock_github_client):
    """Deploy Agent 인스턴스"""
    return DeployAgent(mock_llm_client, mock_github_client)


class TestDeployAgent:
    """DeployAgent 테스트"""

    def test_agent_initialization(self, mock_llm_client, mock_github_client):
        """에이전트 초기화 테스트"""
        agent = DeployAgent(mock_llm_client, mock_github_client)

        assert agent.llm is mock_llm_client
        assert agent.github is mock_github_client

    @pytest.mark.asyncio
    async def test_execute_issue(self, deploy_agent, mock_llm_client, mock_github_client):
        """이슈 실행 테스트"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "test/repo",
            "previous_results": {}
        }

        # When
        result = await deploy_agent.execute(task)

        # Then
        assert result["status"] == "success"
        mock_llm_client.chat.assert_called()

    @pytest.mark.asyncio
    async def test_execute_repo(self, deploy_agent, mock_llm_client):
        """저장소 실행 테스트"""
        # Given
        task = {
            "repo": "test/repo",
            "previous_results": {}
        }

        # When
        result = await deploy_agent.execute(task)

        # Then
        assert result["status"] == "info"
        assert result["data"] is None

    @pytest.mark.asyncio
    async def test_missing_repo_info(self, deploy_agent, mock_llm_client):
        """저장소 정보 없는 경우"""
        # Given
        task = {
            "issue_number": 1,
            "previous_results": {}
        }

        # When
        result = await deploy_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "정보" in result["message"]

    @pytest.mark.asyncio
    async def test_invalid_repo_format(self, deploy_agent, mock_llm_client):
        """잘못된 저장소 형식"""
        # Given
        task = {
            "issue_number": 1,
            "repo": "invalid",
            "previous_results": {}
        }

        # When
        result = await deploy_agent.execute(task)

        # Then
        assert result["status"] == "error"
        assert "형식" in result["message"]
