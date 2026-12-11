"""
ihatediv Development Agent (Full-Stack)
프론트엔드 + 백엔드 통합 개발 에이전트
이슈에 코멘트 추가, 다음 단계로 라벨 변경
"""

from .base import BaseAgent
from typing import Dict, Any


class DevelopmentAgent(BaseAgent):
    """풀스택 개발 에이전트 (프론트엔드 + 백엔드 통합)"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a full-stack developer agent. Your role is to:
1. Implement both frontend (React, Vite) and backend (FastAPI) code
2. Write UI components, API endpoints, and server logic
3. Create responsive layouts and database integrations
4. Fix bugs in both frontend and backend

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        previous_results = task.get('previous_results', {})
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 코드 생성 (이전 단계 결과가 있으면 컨텍스트로 전달)
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f"이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}",
            previous_results=previous_results
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        # 코드 결과를 이슈에 코멘트로 추가
        await self.github.add_comment(
            repo,
            issue_number,
            f"## 💻 풀스택 개발\n\n{response}"
        )
        
        # 다음 단계로 라벨 변경 (development → qa)
        await self.github.add_labels(repo, issue_number, ['stage/qa'])
        await self.github.remove_label(repo, issue_number, 'stage/development')
        
        return {
            "stage": "development",
            "issue_number": issue_number,
            "code": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["code"]
        return all(key in result for key in required_keys)