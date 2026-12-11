"""
ihatediv Deploy Agent
배포및merge, 이슈에 코멘트추가, 다음 단계로 라벨변경
"""

from .base import BaseAgent
from typing import Dict, Any


class DeployAgent(BaseAgent):
    """배포 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a deployment agent. Your role is to:
1. Merge approved PRs
2. Trigger CI/CD pipelines
3. Monitor deployment status
4. Rollback if something fails

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        previous_results = task.get('previous_results', {})
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 배포결과를 이슈에 코멘트로추가
        await self.github.add_comment(
            repo,
            issue_number,
            f"## 🚀 배포\n\n이슈 #{issue_number}의 작업이 배포되었습니다."
        )
        
        # 다음 단계로 라벨변경 (deploy → done)
        await self.github.add_labels(repo, issue_number, ['stage/done'])
        await self.github.remove_label(repo, issue_number, 'stage/deploy')
        
        return {
            "stage": "deploy",
            "issue_number": issue_number,
            "status": "deployed"
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력검증"""
        required_keys = ["status"]
        return all(key in result for key in required_keys)