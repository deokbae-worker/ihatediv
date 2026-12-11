"""
ihatediv Design Agent
UI/UX 설계及목업 생성, 이슈에 코멘트追加, 다음 단계로 라벨変更
"""

from .base import BaseAgent
from typing import Dict, Any


class DesignAgent(BaseAgent):
    """디자인 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a UX/UI design agent. Your role is to:
1. Create wireframes and mockups for new features
2. Define user flows and interaction patterns
3. Provide design specifications (colors, typography, spacing)
4. Create accessibility guidelines

When asked to design, think about:
- What is the user trying to accomplish?
- What is the simplest flow to achieve it?
- What are the edge cases?

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        previous_results = task.get('previous_results', {})
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 설계 문서 생성 (이전 단계 결과가 있으면 컨텍스트로 전달)
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}",
            previous_results=previous_results
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        # 디자인文档를 이슈에 코멘트로追加
        await self.github.add_comment(
            repo,
            issue_number,
            f"## 🎨 디자인文档\n\n{response}"
        )
        
        # 다음 단계로 라벨 변경 (design → development)
        await self.github.add_labels(repo, issue_number, ['stage/development'])
        await self.github.remove_label(repo, issue_number, 'stage/design')
        
        return {
            "stage": "design",
            "issue_number": issue_number,
            "design_document": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력验证"""
        required_keys = ["design_document"]
        return all(key in result for key in required_keys)