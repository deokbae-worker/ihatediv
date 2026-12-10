"""
ihatediv Deploy Agent
배포 스크립트 실행 (merge, CI/CD 트리거)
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
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 배포 실행
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}"
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        return {
            "stage": "deploy",
            "issue_number": issue_number,
            "deployment": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["deployment"]
        return all(key in result for key in required_keys)