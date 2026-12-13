"""
ihatediv Deploy Agent
배포 결과 보고 (배포 후 확인 단계의 승인은 오케스트레이터가 요청한다)
"""

from .base import BaseAgent
from typing import Dict, Any


class DeployAgent(BaseAgent):
    """배포 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a deployment agent. Your role is to:
1. Summarize what was deployed
2. Report deployment results

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")

        # 저장소 정보 검증
        if not repo:
            return {"status": "error", "message": "저장소 정보가 없습니다. 'owner/repo' 형식이어야 합니다.", "data": None}
        if '/' not in repo:
            return {"status": "error", "message": "저장소 형식이 올바르지 않습니다. 'owner/repo' 형식이어야 합니다.", "data": None}

        # 이슈 번호 검증
        if not issue_number:
            return {"status": "info", "message": "이슈 번호가 없습니다. 작업을 진행할 수 없습니다.", "data": None}

        # 이슈 조회
        issue = await self.gh("get_issue", repo, issue_number)
        
        # 이전 단계 결과를 컨텍스트로 전달
        context = ""
        previous_results = task.get('previous_results', {})
        if previous_results:
            for stage_name, result in previous_results.items():
                content = result.get('message', '') or str(result)
                context += f"\n[{stage_name} 단계 결과]\n{content[:500]}\n"
        
        # LLM에 배포 결과 보고 요청
        prompt = f"""이슈 #{issue_number}의 배포 작업을 진행합니다.

{context}

이슈 내용:
#{issue_number}: {issue.get('title', '')}

{issue.get('body', '')[:500]}

배포 결과를 보고해주세요."""
        
        # chat은 비동기 함수이므로 await 해야 응답 문자열을 받는다
        response = await self.llm.chat(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt}
            ],
            model=self.model
        )
        
        return {
            "status": "success",
            "message": response,
            "data": {"issue_number": issue_number, "repo": repo}
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["status", "message"]
        return all(key in result for key in required_keys)
