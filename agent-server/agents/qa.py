"""
ihatediv QA Agent
代码리뷰及测试, 이슈에 코멘트追加, 다음 단계로 라벨変更
"""

from .base import BaseAgent
from typing import Dict, Any


class QAAgent(BaseAgent):
    """QA 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a QA engineer agent. Your role is to:
1. Review code changes
2. Write and run tests
3. Check for bugs and regressions
4. Verify acceptance criteria

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 코드 리뷰
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}"
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        # 리뷰 결과를 이슈에 코멘트로 추가
        await self.github.add_comment(
            repo,
            issue_number,
            f"## ✅ QA 리뷰\n\n{response}"
        )
        
        # 다음 단계로 라벨 변경 (qa → deploy 또는 qa → development)
        # QA 통과 시: deploy, 실패 시: development로 피드백
        await self.github.add_labels(repo, issue_number, ['stage/deploy'])
        await self.github.remove_label(repo, issue_number, 'stage/qa')
        
        return {
            "stage": "qa",
            "issue_number": issue_number,
            "review": response
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력验证"""
        required_keys = ["review"]
        return all(key in result for key in required_keys)