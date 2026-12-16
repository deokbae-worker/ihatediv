"""
ihatediv Plan-and-Design Agent (기획 및 디자인 담당자)
기획과 디자인을 한 담당자가 이어서 수행한다: 설계 문서 → 디자인 문서 순서로 이슈에 코멘트를 남기고,
끝나면 개발 및 배포 단계로 넘긴다.
"""

import asyncio
from typing import Dict, Any

import agent_runner
import designer
from .base import BaseAgent
from .planning import PlanningAgent
from .design import DesignAgent


class PlanDesignAgent(BaseAgent):
    """기획 및 디자인 에이전트 (기획 → 디자인을 순서대로 실행)"""

    MODEL_ENV = "PLANNING_MODEL"

    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.planner = PlanningAgent(llm_client, github_client)
        self.designer = DesignAgent(llm_client, github_client)
        # 지금 쓰는 문서 (planning=설계, design=디자인)
        self.step: str | None = None

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        repo = task.get("repo", "")
        issue_number = task.get("issue_number")

        # 디자이너(gemma)가 DESIGN.md와 레퍼런스를 브라우저로 보고 이 화면의 디자인 지시를 쓴다.
        # 글로만 쓰던 설계·디자인 문서 두 개를 대신한다 (실행기를 못 쓰거나 결과가 없으면 옛 방식)
        if await asyncio.to_thread(agent_runner.enabled, "designer"):
            self.step = "design"
            issue = await self.gh("get_issue", repo, issue_number)
            brief = await asyncio.to_thread(designer.write_brief, repo, issue["title"], issue.get("body") or "")
            if brief:
                # 개발 에이전트가 이슈 코멘트에서 이 머리말을 찾아 지시로 읽는다
                await self.gh("add_comment", repo, issue_number, f"## 🎨 디자인 문서\n\n{brief}")
                await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/development")
                return {"status": "success", "message": f"디자인 지시 완료 (이슈 #{issue_number})", "data": {"design": brief}}

        # 1. 기획: 설계 문서 (step은 대시보드의 "지금 하는 일"이 담당자 이름을 고르는 데 쓴다)
        self.step = "planning"
        plan = await self.planner.execute(task)
        if plan.get("status") != "success":
            return plan

        # 2. 디자인: 기획 결과를 이어받아 디자인 문서 (간단한 웹 퍼블리싱 소스 포함 가능)
        previous = dict(task.get("previous_results") or {})
        previous["planning"] = plan
        self.step = "design"
        design = await self.designer.execute({**task, "previous_results": previous})
        if design.get("status") != "success":
            return design

        # 개발 및 배포 단계로 한 번에 넘긴다 (옛 단계 라벨이 남거나 모두 사라지지 않도록 교체)
        await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/development")

        return {
            "status": "success",
            "message": f"기획 및 디자인 완료 (이슈 #{issue_number})",
            "data": {"planning": plan.get("data"), "design": design.get("data")},
        }

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        return all(key in result for key in ["status", "message"])
