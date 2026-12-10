"""
ihatediv Frontend Agent
React代码生成, 이슈에 코멘트追加, 다음 단계로 라벨変更
"""

from .base import BaseAgent
from typing import Dict, Any


class FrontendAgent(BaseAgent):
    """프론트엔드 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a frontend developer agent. Your role is to:
1. Implement UI components (React, Vite)
2. Write CSS/styling code
3. Create responsive layouts
4. Fix frontend bugs

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 코드生成
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}"
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        # 코드结果를 이슈에 코멘트로追加
        await self.github.add_comment(
            repo,
            issue_number,
            f"## 💻 프론트엔드实现\n\n{response}"
        )
        
        # 다음 단계로 라벨変更 (frontend → backend)
        await self.github.add_labels(repo, issue_number, ['stage/backend'])
        await self.github.remove_label(repo, issue_number, 'stage/frontend')
        
        return {
            "stage": "frontend",
            "issue_number": issue_number,
            "code": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력验证"""
        required_keys = ["code"]
        return all(key in result for key in required_keys)