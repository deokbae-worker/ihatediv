"""
ihatediv Backend Agent
API 구현 및 로직 작성
"""

from .base import BaseAgent
from typing import Dict, Any


class BackendAgent(BaseAgent):
    """백엔드 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a backend developer agent. Your role is to:
1. Implement API endpoints and server logic
2. Write database and integration code
3. Fix backend bugs

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 코드 작성
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}"
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        return {
            "stage": "backend",
            "issue_number": issue_number,
            "code": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["code"]
        return all(key in result for key in required_keys)