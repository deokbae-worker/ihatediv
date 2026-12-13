"""
ihatediv Triage Agent (대기 단계 검토)
이슈가 대기에 들어오면 기획 및 디자인 담당자(gemma)와 풀스택 개발자(qwen)가 순서대로 살펴보고,
자기 일감이면 맡는다.

1. 기획 및 디자인 담당자가 먼저 본다: 기획·디자인이 필요하면 맡는다 → 기획 및 디자인 단계
2. 맡지 않으면 풀스택 개발자가 본다: 바로 구현할 수 있으면 맡는다 → 개발 및 배포 단계
3. 둘 다 맡지 않으면(개발자도 정보가 부족하다고 하면) 안전하게 기획부터 진행한다

두 판단과 사유는 모두 이슈 코멘트로 남긴다. 기획형 이슈는 gemma만 로드되고,
바로 개발형은 어차피 다음 단계에서 쓸 qwen이 로드되므로 JIT 자동 로드에서 낭비가 없다.
"""

import re
from typing import Dict, Any, Tuple
from .base import BaseAgent


class TriageAgent(BaseAgent):
    """대기 이슈 분류 에이전트 (순차 맡기)"""

    MODEL_ENV = "PLANNING_MODEL"  # 기획 및 디자인 담당자 모델 (self.model)

    PLANNER_PROMPT = """
You are the planner/designer of a small team. A new issue arrived.
Decide whether YOU should take it now, i.e. it needs planning or UI/UX design first
(unclear requirements, a new feature, a screen/flow that must be designed).
If it is a small, clear change that can be implemented right away, do NOT take it.

Answer in exactly two lines:
CLAIM: yes|no
REASON: <one short sentence in Korean>
"""

    DEVELOPER_PROMPT = """
You are the full-stack developer of a small team. The planner/designer passed on this issue.
Decide whether YOU can implement it right away without further planning or design
(bug fix, typo, copy change, config, a clearly described small change).
If requirements are still unclear, do NOT take it.

Answer in exactly two lines:
CLAIM: yes|no
REASON: <one short sentence in Korean>
"""

    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        # 풀스택 개발자는 개발 모델로 판단한다
        self.developer_model = self.resolve_model("DEVELOPMENT_MODEL")

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        repo = task.get("repo", "")
        issue_number = task.get("issue_number")
        if not repo or "/" not in repo:
            return {"status": "error", "message": "저장소 형식이 올바르지 않습니다. 'owner/repo' 형식이어야 합니다.", "data": None}
        if not issue_number:
            return {"status": "info", "message": "이슈 번호가 없습니다.", "data": None}

        issue = await self.gh("get_issue", repo, issue_number)
        user_text = f"이슈 #{issue_number}: {issue['title']}\n\n{issue['body'][:2000]}"
        rules = await self.project_rules(repo)

        # 1. 기획 및 디자인 담당자가 먼저 본다
        planner_claim, planner_reason = await self._judge(self.system_with_rules(self.PLANNER_PROMPT, rules), user_text, self.model, default_claim=True)
        lines = [f"- 기획 및 디자인 담당자: {'맡겠습니다' if planner_claim else '맡지 않겠습니다'} — {planner_reason}"]

        if planner_claim:
            next_stage = "planning"
        else:
            # 2. 맡지 않으면 풀스택 개발자가 본다
            dev_claim, dev_reason = await self._judge(self.system_with_rules(self.DEVELOPER_PROMPT, rules), user_text, self.developer_model, default_claim=False)
            lines.append(f"- 풀스택 개발자: {'맡겠습니다' if dev_claim else '맡지 않겠습니다'} — {dev_reason}")
            # 3. 둘 다 맡지 않으면 안전하게 기획부터
            next_stage = "development" if dev_claim else "planning"
            if not dev_claim:
                lines.append("- 둘 다 바로 맡지 않아 기획 및 디자인부터 진행합니다.")

        stage_name = "기획 및 디자인" if next_stage == "planning" else "개발 및 배포"
        await self.gh(
            "add_comment", repo, issue_number,
            "## 🧭 대기 검토\n\n" + "\n".join(lines) + f"\n\n➡️ **{stage_name}** 단계로 이동합니다."
        )
        await self.gh("replace_label_group", repo, issue_number, "stage/", f"stage/{next_stage}")

        return {"status": "success", "message": f"{stage_name}으로 보냄", "data": {"next_stage": next_stage}}

    async def _judge(self, system: str, user: str, model: str, default_claim: bool) -> Tuple[bool, str]:
        """한 담당자의 판단을 받는다. 형식이 틀리면 default_claim으로 처리한다
        (기획은 '맡는다', 개발자는 '맡지 않는다'가 기본이라 불확실하면 기획으로 간다)"""
        response = await self.llm.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            model=model,
        )
        return self._parse(response, default_claim)

    @staticmethod
    def _parse(response: str, default_claim: bool) -> Tuple[bool, str]:
        m = re.search(r"CLAIM:\s*(yes|no)", response, re.IGNORECASE)
        claim = (m.group(1).lower() == "yes") if m else default_claim
        r = re.search(r"REASON:\s*(.+)", response)
        reason = r.group(1).strip() if r else "판단 형식이 불분명합니다."
        return claim, reason

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        return all(key in result for key in ["status", "message"])
