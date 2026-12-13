"""
ihatediv Onboarding Q&A Agent (온보딩 1번 이슈: AGENTS.md 숙지와 문답)
기획 및 디자인 담당자(gemma)가 AGENTS.md와 지금까지의 문답을 읽고, 아직 불분명한 점이 있으면 질문한다.
- 질문이 있으면: 이슈에 질문 코멘트를 남기고 QA 대기로 보낸다 (대표가 답변 칸에 적고 '대기'를 누르면 이 에이전트가 다시 돈다)
- 더 물을 것이 없거나 질문을 3차례 했으면: 개발 및 배포 단계로 보낸다 (문답을 AGENTS.md에 덧붙이는 PR은 그 단계가 만든다)
"""

import re
from typing import Dict, Any, List
from .base import BaseAgent
from onboarding import QUESTION_HEADER, MAX_QUESTION_ROUNDS, count_question_rounds, build_qna_record

MAX_QUESTIONS = 5


class OnboardingQnAAgent(BaseAgent):
    """AGENTS.md를 읽고 프로젝트에 대해 묻는 에이전트"""

    MODEL_ENV = "PLANNING_MODEL"

    SYSTEM = """
You are the planner/designer of a small team, joining a new project.
Read the project's AGENTS.md and the Q&A so far. List what is still unclear and that you need to know
to plan and build the project well (goals, users, scope, stack, constraints, priorities, deployment).
Do not ask what AGENTS.md or earlier answers already say.
Ask at most 5 short questions, one per line, numbered "1." "2." ... in Korean.
If nothing important is unclear, answer with exactly: NONE
"""

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        repo = task.get("repo", "")
        issue_number = task.get("issue_number")

        comments = await self.gh("get_comments", repo, issue_number)
        rounds = count_question_rounds(comments)
        questions: List[str] = []

        if rounds < MAX_QUESTION_ROUNDS:
            rules = await self.project_rules(repo)
            if not rules.strip():
                return {"status": "error", "message": "저장소 루트에 AGENTS.md가 없습니다. 먼저 올려 주세요.", "data": None}
            qna = build_qna_record(comments) or "(아직 문답 없음)"
            response = await self.llm.chat(
                [
                    {"role": "system", "content": self.SYSTEM},
                    {"role": "user", "content": f"# AGENTS.md\n{rules}\n\n# 지금까지의 문답\n{qna}"},
                ],
                model=self.model,
            )
            questions = self._parse_questions(response)

        if questions:
            body = f"{QUESTION_HEADER} ({rounds + 1}차)\n\n" + "\n".join(questions) + (
                "\n\nQA 대기 패널의 답변 칸에 답을 적고 **대기**를 누르세요. 질문이 더 필요 없으면 비워 두고 **대기**를 눌러도 됩니다."
            )
            await self.gh("add_comment", repo, issue_number, body)
            await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/qa")
            return {"status": "success", "message": f"질문 {len(questions)}개를 남기고 답변을 기다립니다.", "data": {"questions": questions}}

        # 더 물을 것이 없으면 문답을 AGENTS.md에 반영하는 개발 및 배포 단계로 넘긴다
        await self.gh("add_comment", repo, issue_number, "## ✅ 문답 완료\n\n문답을 `AGENTS.md`의 `## 문답 기록`에 반영하는 PR을 만듭니다.")
        await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/development")
        return {"status": "success", "message": "문답 완료, 개발 및 배포 단계로 이동", "data": None}

    @staticmethod
    def _parse_questions(response: str) -> List[str]:
        """'1. ...' 형태의 줄만 질문으로 본다 (NONE이거나 번호 줄이 없으면 질문 없음)"""
        text = (response or "").strip()
        if not text or text.upper().startswith("NONE"):
            return []
        lines = [ln.strip() for ln in text.splitlines() if re.match(r"^\d+[.)]\s*\S", ln.strip())]
        return lines[:MAX_QUESTIONS]

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        return all(key in result for key in ["status", "message"])
