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
You are a software architect and product planning agent. Your role is to:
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

        # 저장소 정보 검증
        if not repo:
            return {"status": "error", "message": "저장소 정보가 없습니다. 'owner/repo' 형식이어야 합니다.", "data": None}
        if '/' not in repo:
            return {"status": "error", "message": "저장소 형식이 올바르지 않습니다. 'owner/repo' 형식이어야 합니다.", "data": None}

        # 이슈 번호 검증
        if not issue_number:
            return {"status": "info", "message": "이슈 번호가 없습니다.작업을 진행할 수 없습니다.", "data": None}

        # 이슈 내용 조회
        issue = await self.gh("get_issue", repo, issue_number)

        # 설계 문서 생성 (이전 단계 결과가 있으면 컨텍스트로 전달)
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f" 이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}",
            previous_results=task.get('previous_results', {})
        )

        response = await self.llm.chat(prompt, model=self.model)

        # 설계 문서를 이슈에 코멘트로 추가
        await self.gh("add_comment", 
            repo,
            issue_number,
            f"## 📋 설계 문서\n\n{response}"
        )

        # 다음 단계로 라벨 변경 (planning → design)
        # stage/* 라벨을 한 번에 교체 (옛 단계 라벨이 남거나 모두 사라지는 일을 막는다)
        await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/design")

        return {
            "status": "success",
            "message": f"설계 문서 생성 완료 (이슈 #{issue_number})",
            "data": {
                "design_document": response,
                "user_stories": response.split("USER_STORY:")[-1].strip() if "USER_STORY:" in response else "",
                "acceptance_criteria": response.split("ACCEPTANCE_CRITERIA:")[-1].strip() if "ACCEPTANCE_CRITERIA:" in response else "",
            },
        }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        # 설계 문서가 생성되었는지 확인
        required_keys = ["design_document"]
        return all(key in result for key in required_keys)