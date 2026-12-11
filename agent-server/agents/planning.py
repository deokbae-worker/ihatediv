"""
ihatediv Planning Agent
요구사항 분석 및 설계 문서 생성, 이슈에 코멘트 추가, 다음 단계로 라벨 변경
"""

from .base import BaseAgent
from typing import Dict, Any


class PlanningAgent(BaseAgent):
    """기획 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a product planning agent. Your role is to:
1. Analyze issue requests and understand what the user wants
2. Create a structured design document with:
   - Problem statement
   - Proposed solution
   - User stories (As a... I want... So that...)
   - Acceptance criteria
   - Technical approach notes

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
        
        #_design 문서를 이슈에 코멘트로追加
        await self.github.add_comment(
            repo,
            issue_number,
            f"## 📋 설계 문서\n\n{response}"
        )
        
        # 다음 단계로 라벨変更 (planning → design)
        await self.github.add_labels(repo, issue_number, ['stage/design'])
        await self.github.remove_label(repo, issue_number, 'stage/planning')
        
        return {
            "stage": "planning",
            "issue_number": issue_number,
            "design_document": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        # 설계 문서가 생성되었는지 확인
        required_keys = ["design_document"]
        return all(key in result for key in required_keys)