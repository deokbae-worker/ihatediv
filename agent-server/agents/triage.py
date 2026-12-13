"""
ihatediv Triage Agent (대기 단계 검토)
이슈가 대기에 들어오면 기획 및 디자인 담당자와 개발자의 관점으로 내용을 읽고,
기획부터 해야 하는지 바로 개발해도 되는지 판단해 해당 단계로 보낸다.
"""

import re
from typing import Dict, Any
from .base import BaseAgent


class TriageAgent(BaseAgent):
    """대기 이슈 분류 에이전트"""

    MODEL_ENV = "PLANNING_MODEL"

    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You triage new issues for a small team (a planner/designer and a full-stack developer).
Decide where the issue should go next:
- planning: requirements are unclear, a new feature, or UI/UX needs to be designed first.
- development: the change is small and clear (bug fix, typo, copy change, config) and can be implemented right away.

Answer in exactly two lines:
NEXT: planning|development
REASON: <one short sentence in Korean>
"""

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        repo = task.get("repo", "")
        issue_number = task.get("issue_number")
        if not repo or "/" not in repo:
            return {"status": "error", "message": "저장소 형식이 올바르지 않습니다. 'owner/repo' 형식이어야 합니다.", "data": None}
        if not issue_number:
            return {"status": "info", "message": "이슈 번호가 없습니다.", "data": None}

        issue = await self.gh("get_issue", repo, issue_number)
        response = await self.llm.chat(
            [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": f"이슈 #{issue_number}: {issue['title']}\n\n{issue['body'][:2000]}"},
            ],
            model=self.model,
        )

        next_stage, reason = self._parse(response)
        stage_name = "기획 및 디자인" if next_stage == "planning" else "개발 및 배포"
        await self.gh(
            "add_comment", repo, issue_number,
            f"## 🧭 대기 검토\n\n**{stage_name}** 단계부터 진행합니다.\n\n사유: {reason}"
        )
        await self.gh("replace_label_group", repo, issue_number, "stage/", f"stage/{next_stage}")

        return {"status": "success", "message": f"{stage_name}으로 보냄: {reason}", "data": {"next_stage": next_stage}}

    def _parse(self, response: str):
        """응답에서 다음 단계와 사유를 읽는다. 형식이 틀리면 안전하게 기획부터 진행한다"""
        m = re.search(r"NEXT:\s*(planning|development)", response, re.IGNORECASE)
        next_stage = m.group(1).lower() if m else "planning"
        r = re.search(r"REASON:\s*(.+)", response)
        reason = r.group(1).strip() if r else "판단 형식이 불분명해 기획부터 진행합니다."
        return next_stage, reason

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        return all(key in result for key in ["status", "message"])
