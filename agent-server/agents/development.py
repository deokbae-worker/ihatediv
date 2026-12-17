"""
ihatediv Development Agent (Full-Stack)
프론트엔드 + 백엔드 통합 개발 에이전트

LLM에게 받은 코드 변경안을 대상 저장소 워크스페이스에 실제로 적용하고,
브랜치를 만들어 커밋·푸시한 뒤 PR을 생성한다.
"""

import os
import re
import asyncio
import time
from datetime import date
from .base import BaseAgent, load_skill
from typing import Dict, Any, List
import policy
import onboarding
import subprocess
from pathlib import Path
from delivery import CONFLICT_MARKER, NO_CI_MARKER
from workspace import WorkspaceManager, refresh_lockfile
import local_check
import agent_runner
import designer
import project_flow
from task_types import DEPLOYED_HEADER, PAUSED_BRANCH_MARK, PAUSED_HEADER, has_header
import mac_notify
from logger import get_logger

# print 대신 구조화 로거로 남겨 logs/backend.log에서 찾을 수 있게 한다
logger = get_logger("development")


# 푸시 전 검사가 실패했을 때 모델에게 고치게 하는 최대 횟수 (그 뒤에는 그대로 푸시하고 CI·PR 감시가 이어받는다)
LOCAL_FIX_ROUNDS = int(os.getenv("LOCAL_FIX_ROUNDS", "2"))

# 빈 응답 뒤 다시 물을 때 붙이는 지시 (생각을 끝없이 이어 가다 한도에 걸린 경우)
BRIEF_RETRY = (
    "\n\n[중요] 앞선 시도에서 생각이 너무 길어져 답을 내지 못했습니다. 생각은 몇 줄로 끝내고, "
    "라이브러리는 공식 문서의 기본 예제 방식을 그대로 쓰며, 곧바로 ===FILE: 형식으로 파일 변경만 출력하세요."
)


class Preempted(Exception):
    """중요도 높은 이슈에 양보하려고 구현을 멈췄다 (branch: 하던 작업을 보관한 브랜치, 보관할 것이 없었으면 빈 문자열)"""

    def __init__(self, changed: List[str], branch: str = ""):
        super().__init__("중요도 높은 이슈에 양보")
        self.changed = changed
        self.branch = branch


# 양보할 때 남긴 코멘트에서 보관 브랜치 이름을 읽는 표식
_PAUSED_BRANCH = re.compile(re.escape(PAUSED_BRANCH_MARK).replace(re.escape("{branch}"), r"(\S+)"))


# 작업 사이 인수인계 문서와 절 이름 (다음 작업이 소스를 처음부터 다시 뒤지지 않게 하는 핵심)
HANDOFF_FILE = "DEVELOPMENT.md"
HANDOFF_HEADER = "## 인수인계"


class DevelopmentAgent(BaseAgent):
    """풀스택 개발 에이전트 (프론트엔드 + 백엔드 통합)"""
    MODEL_ENV = "DEVELOPMENT_MODEL"  # 개발 담당 모델(예: qwen)


    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.workspace = WorkspaceManager()
        # 역할 지침은 skills/development/SKILL.md에서 읽는다
        self.system_prompt = load_skill("development")

    def _build_prompt(self, system: str, user: str, previous_results=None) -> str:
        """프롬프트 생성"""
        prompt = user
        
        if previous_results:
            context = ""
            for stage_name, result in previous_results.items():
                content = result.get('message', '') or str(result)
                context += f"\n[{stage_name} 단계 결과]\n{content[:500]}\n"
            prompt = f"{context}\n---\n{prompt}"
        
        return prompt

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행 (워크스페이스에서 코드 수정 → 커밋 → 푸시 → PR)"""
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

        owner, name = repo.split('/', 1)

        # 이슈 내용 조회
        issue = await self.gh("get_issue", repo, issue_number)

        step = onboarding.step_of(issue.get("body"))

        # 이 이슈의 PR이 이미 열려 있으면 새로 만들지 않고 그 PR을 이어서 감시한다 (재시작·재시도로 중복 PR이 생기지 않게)
        open_pr = await self.gh("open_agent_pull", repo, issue_number)
        if open_pr:
            return {
                "status": "success",
                "message": f"열린 PR #{open_pr['number']}을 이어서 진행합니다",
                "data": {"branch": open_pr["branch"], "pr_url": open_pr["url"], "pr_number": open_pr["number"], "resumed": True},
            }

        # LLM에게 코드 변경안 생성 요청 (이전 단계 결과가 있으면 컨텍스트로 전달)
        rules = await self.project_rules(repo)
        system = self.system_with_rules(self.system_prompt, rules)
        # 온보딩 2·3번: 틀 문서를 함께 보여 준다 (에이전트는 맥의 로컬 경로를 읽을 수 없다)
        templates = onboarding.templates_text(step) if step in (2, 3) else ""
        # 지금 저장소에 어떤 파일·설정이 있는지 먼저 보여 준다. 모르면 진입점 같은 필수 파일을 빠뜨리거나 있는 파일과 어긋나게 쓴다
        # 기획·디자인 문서 전문과 QA 재작업 사유는 이슈 코멘트에서 읽는다 (서버를 다시 켜도 남아 있다)
        comments = await self.gh("get_comments", repo, issue_number) if step == 0 else []
        if step == 0:
            context = self._issue_context(comments)
            if context:
                templates = f"{context}\n\n{templates}".strip()
        # 중요도 높은 이슈에 양보하며 보관해 둔 브랜치가 있으면 그 브랜치에서 이어 간다
        paused_branch = self._paused_branch(comments)
        # 화면 작업은 브라우저 이미지에서 디자인 레퍼런스를 직접 캡처·분석하며 개발한다 (v2.0.0)
        screen = step == 0 and project_flow.is_screen_task(issue["title"])
        refs = designer.design_refs(rules) if screen else []
        overview = ""
        if step != 1:
            try:
                overview = await asyncio.to_thread(self._overview_for, owner, name, os.getenv("GITHUB_TOKEN", ""))
                templates = f"{templates}\n\n## 현재 저장소 구조와 설정 파일\n{overview}".strip()
            except Exception as e:
                logger.warning(f"저장소 구조를 읽지 못했습니다 (없이 진행): {e}")
        prompt = self._build_prompt(
            system=system,
            user=(
                f"이슈 #{issue_number}: {issue['title']}\n\n내용:\n{issue['body']}\n\n"
                f"{templates}\n\n"
                f"위 이슈를 해결하는 코드를 작성해주세요. "
                f"변경할 파일과 내용을 아래 형식으로 출력하세요:\n\n"
                f"===FILE: 파일경로===\n"
                f"파일내용\n"
                # 끝에 쉼표를 두면 user가 문자열이 아니라 튜플이 되어 LLM이 400으로 거부한다
                f"===END_FILE==="
            ),
            # 앞 단계 결과는 위 코멘트 전문으로 대신한다 (결과 객체에는 "완료" 한 줄만 있어 도움이 안 됨)
            previous_results=None,
        )

        agent_task = ""
        role = "screen" if screen else "developer"
        if step == 0 and os.getenv("AGENT_RUNNER", "1") != "0" and not await asyncio.to_thread(agent_runner.enabled, role):
            # 실행기를 못 쓰면 옛 방식(파일 전체를 한 번에 씀)으로 조용히 넘어가지 않고 멈춘다.
            # test-web·test-2: Colima가 꺼진 채 옛 방식으로 돌아 CI 설정을 깨뜨리고 검사 없이 푸시했다. 화면 작업은 레퍼런스도 볼 수 없다
            reasons = " / ".join(await asyncio.to_thread(agent_runner.problems)) or f"실행 이미지({role})를 쓸 수 없어요"
            message = f"개발 실행기를 쓸 수 없어 멈췄어요: {reasons}. 고친 뒤 카드를 개발로 다시 옮겨 주세요."
            mac_notify.notify(f"작업 멈춤: {name}#{issue_number}", message, key=f"stop:{repo}#{issue_number}")
            return {"status": "error", "message": message, "data": None}
        if step == 0 and await asyncio.to_thread(agent_runner.enabled, role):
            # 일반 작업은 OpenCode 에이전트가 직접 읽고·고치고·검사한다 (파일 전체를 한 번에 쓰게 하지 않는다)
            agent_task = self._agent_task(issue_number, issue, context, overview, refs, resumed=bool(paused_branch))
            changes = []
        elif step == 1:
            # 문답 기록은 모델이 고쳐 쓰지 않고 코멘트를 그대로 AGENTS.md 끝에 덧붙인다 (기존 내용 보존)
            comments = await self.gh("get_comments", repo, issue_number)
            record = onboarding.build_qna_record(comments)
            agents_md = await asyncio.to_thread(self.github.get_agents_md, repo)
            if not record or not agents_md:
                return {"status": "error", "message": "반영할 문답이나 AGENTS.md가 없습니다.", "data": None}
            changes = [{"path": "AGENTS.md", "content": onboarding.append_qna(agents_md, record, date.today().isoformat())}]
        else:
            # chat은 메시지 목록을 받는다 (문자열을 넘기면 서버가 거부한다)
            response = await self._ask([{"role": "system", "content": system}, {"role": "user", "content": prompt}])

            # 응답에서 파일 변경 파싱
            changes = self._parse_changes(response)
            if step in (2, 3) and changes:
                changes = self._fix_onboarding_docs(changes, step)

        if not changes and not agent_task:
            saved = self._save_unparsed(repo, issue_number, locals().get("response", ""))
            logger.warning(f"모델 응답에서 파일 변경을 읽지 못했습니다: {saved}")
            return {"status": "error", "message": f"코드 변경이 없습니다. 모델 응답을 서버의 {saved}에 남겼습니다.", "data": None}

        # 정책 검증 (보호 경로, 파일 수 상한)
        validation_ok, reason = policy.validate_changes(changes)
        if not validation_ok:
            return {"status": "error", "message": f"정책 위반: {reason}", "data": None}

        token = os.getenv("GITHUB_TOKEN", "")
        # 재작업 때 병합된 옛 브랜치를 다시 쓰지 않도록 시각을 붙여 매번 새 브랜치를 최신 기본 브랜치에서 만든다.
        # 양보하며 보관한 브랜치가 있으면 그 브랜치에서 이어 간다
        branch_name = paused_branch or f"agent/issue-{issue_number}-{self._slug(issue['title'])}-{time.strftime('%m%d%H%M%S')}"

        try:
            # git 작업은 동기 서브프로세스라 스레드로 실행한다 (이벤트 루프를 막지 않도록)
            changed_files = await self._publish(
                owner, name, token, branch_name, changes,
                f"feat: 이슈 #{issue_number} {self._short_title(issue['title'])}", bool(paused_branch), system, agent_task,
                # ROADMAP 작업 이슈면 서버가 ROADMAP 상태를 DONE으로 바꾼다
                issue["title"] if project_flow.item_of(issue.get("body")) else "",
                # 이어 가기면 그사이 병합된 이슈(끼어든 높음 이슈 등)와 충돌하지 않게 최신 기본 브랜치를 먼저 합친다
                role=role, preemptible=bool(agent_task), merge_default=bool(paused_branch),
                allow_workflows=self._is_ci_task(issue["title"]),
                # 프로젝트 설정 문서 이슈(문답·ROADMAP·기본 문서)는 문서만 바꾼다
                docs_only=step != 0,
            )
        except Preempted as p:
            return await self._pause(repo, issue_number, p)
        except Exception as e:
            return {"status": "error", "message": f"워크스페이스 작업 실패: {str(e)}", "data": None}

        # PR 생성 (CI·CodeRabbit 감시와 병합은 오케스트레이터가 이어받는다)
        try:
            # 기본 브랜치가 main이 아닌 저장소(master 등)도 있으므로 저장소에 물어본다
            base = await self.gh("default_branch", repo)
            pr_data = await self.gh("create_pr",
                repo,
                title=self._pr_title(issue["title"], changed_files),
                body=self._pr_body(issue_number, changed_files),
                head=branch_name,
                base=base,
            )
        except Exception as e:
            return {"status": "error", "message": f"PR 생성 실패: {str(e)} (브랜치 {branch_name}에는 푸시됨)", "data": {"branch": branch_name}}

        # 단계 라벨은 오케스트레이터가 배포로 옮기고 PR을 감시한다 (여기서는 옮기지 않는다)
        return {
            "status": "success",
            "message": f"PR 생성 완료 (브랜치: {branch_name}, 파일 {len(changed_files)}개)",
            "data": {
                "files_changed": changed_files,
                "branch": branch_name,
                "pr_url": pr_data.get("url", ""),
                "pr_number": pr_data.get("number"),
            },
        }

    async def _pause(self, repo: str, issue_number: int, p: "Preempted") -> Dict[str, Any]:
        """양보한 결과를 이슈에 남긴다 (보관 브랜치 표식은 다시 시작할 때 그 브랜치에서 이어 가는 데 쓴다)"""
        kept = (f"그때까지 고친 파일 {len(p.changed)}개는 브랜치 `{p.branch}`에 보관했고, 다시 시작하면 그 브랜치에서 이어 가요.\n\n"
                + PAUSED_BRANCH_MARK.format(branch=p.branch)) if p.branch else "아직 고친 파일이 없어 처음부터 다시 시작해요."
        await self.gh("add_comment", repo, issue_number, f"{PAUSED_HEADER}\n\n중요도 높은 이슈를 먼저 개발하고 있어요. {kept}")
        return {"status": "paused", "message": "중요도 높은 이슈에 양보", "data": {"branch": p.branch}}

    @staticmethod
    def _paused_branch(comments: List[Dict[str, str]]) -> str:
        """가장 최근 양보 코멘트에 남긴 보관 브랜치 (그 뒤에 PR을 올렸거나 없으면 빈 문자열)"""
        for c in reversed(comments):
            body = c.get("body") or ""
            # 양보 뒤에 PR 감시·배포가 있었으면 그 브랜치는 이미 PR이 됐다(병합되면 지워진다)
            if body.startswith("🚚") or has_header(body, DEPLOYED_HEADER):
                return ""
            if body.startswith(PAUSED_HEADER):
                m = _PAUSED_BRANCH.search(body)
                return m.group(1) if m else ""
        return ""

    @staticmethod
    def _fix_onboarding_docs(changes: List[Dict[str, Any]], step: int) -> List[Dict[str, Any]]:
        """온보딩 2·3번 결과를 규칙대로 바로잡는다: ROADMAP·DEPLOYMENT·DEVELOPMENT는 docs/ 아래, CLAUDE.md는 고정 한 줄(3번)"""
        fixed: Dict[str, Dict[str, Any]] = {}
        for ch in changes:
            name = str(ch.get("path", "")).split("/")[-1]
            path = {"ROADMAP.md": "docs/ROADMAP.md"}.get(name) or onboarding.DOC_PATHS.get(name, ch.get("path"))
            fixed[path] = {**ch, "path": path}
        if step == 3:
            # 모델이 CLAUDE.md를 빠뜨려도 항상 만들고, 내용은 항상 고정 문구로 덮어쓴다
            fixed["CLAUDE.md"] = {"path": "CLAUDE.md", "content": onboarding.CLAUDE_MD}
        return list(fixed.values())

    async def _publish(self, owner: str, name: str, token: str, branch: str, changes: List[Dict[str, Any]], message: str,
                       existing: bool, system: str = "", agent_task: str = "", roadmap_title: str = "",
                       role: str = "developer", preemptible: bool = False, merge_default: bool = False,
                       allow_workflows: bool = False, docs_only: bool = False) -> List[str]:
        """변경을 작업공간에 적용하고, 푸시 전 검사를 거쳐 커밋·푸시한다 (existing=True면 이미 원격에 있는 PR 브랜치를 이어서 고친다).
        agent_task가 있으면 변경을 받아 적는 대신 OpenCode 에이전트가 작업 폴더 사본에서 직접 작업한다(docs/REDESIGN.md)"""
        # git 작업은 동기 서브프로세스라 스레드로 실행한다 (이벤트 루프를 막지 않도록)
        repo_path = await asyncio.to_thread(self._prepare_branch, owner, name, token, branch, existing)
        if merge_default:
            conflicts = await asyncio.to_thread(self.workspace.merge_default, repo_path)
            # 충돌 표시가 남은 파일은 개발자가 양쪽 변경을 모두 살려 해결하게 한다 (리허설: 충돌한 PR이 배포에서 멈췄다)
            if conflicts and agent_task:
                agent_task += ("\n\n## 기본 브랜치와 충돌한 파일 (먼저 해결하세요)\n"
                               "멈춘 사이 다른 이슈가 병합되어 아래 파일에 충돌 표시(<<<<<<< ======= >>>>>>>)가 남아 있습니다. "
                               "양쪽 변경을 모두 살려 합치고 충돌 표시를 모두 지운 뒤 작업을 이어 가세요.\n"
                               + "\n".join(f"- {path}" for path in conflicts))
            elif conflicts:
                # 옛 방식(에이전트 없음)은 충돌을 풀 주체가 없어 합치기를 취소한다 (충돌 표시가 커밋되지 않게)
                await asyncio.to_thread(self.workspace.abort_merge, repo_path)
        if agent_task:
            try:
                changed = await self._run_agent(repo_path, agent_task, role, preemptible)
            except Preempted as p:
                # 양보: 그때까지 고친 것을 이 브랜치에 커밋·푸시해 보관한다 (PR은 올리지 않는다)
                if not p.changed:
                    raise
                await asyncio.to_thread(self.workspace.commit_changes, repo_path, f"wip: {message} (중요도 높은 이슈에 양보, 이어서 함)")
                await asyncio.to_thread(self.workspace.push_branch, repo_path, branch, token)
                raise Preempted(p.changed, branch)
            if roadmap_title:
                changed = sorted(set(changed) | set(self._mark_roadmap(repo_path, roadmap_title)))
        else:
            changed = await asyncio.to_thread(self._apply_changes, repo_path, changes)
        changed = await self._check_and_fix(repo_path, changed, system or self.system_prompt, agent_task)
        if docs_only:
            # 문서 작업은 .md만 바꾼다: 설정 파일을 건드려 CI를 깨뜨리지 않게 (test-web #5: ROADMAP 작업이 package.json·.node-version까지 바꿨다)
            changed = await asyncio.to_thread(self._revert_paths, repo_path, changed,
                                              lambda p: not p.endswith(".md"), "문서 작업이 문서가 아닌 파일을 바꿔")
        elif not allow_workflows:
            # CI와 상관없는 작업이 워크플로를 고치면 되돌린다: 모델이 CI 설정을 깨뜨리면 수정 3번을 헛돌고 멈춘다 (test-web #5)
            changed = await asyncio.to_thread(self._revert_paths, repo_path, changed,
                                              lambda p: p.startswith(".github/workflows/"), "CI와 상관없는 작업이 워크플로를 바꿔")
        await asyncio.to_thread(self.workspace.commit_changes, repo_path, message)
        await asyncio.to_thread(self.workspace.push_branch, repo_path, branch, token)
        return changed

    @staticmethod
    def _mark_roadmap(repo_path, title: str) -> List[str]:
        """ROADMAP에서 이 작업을 DONE으로 표시한다 (모델 대신 서버가). 바꿨으면 그 경로"""
        roadmap = repo_path / "docs" / "ROADMAP.md"
        if not roadmap.is_file():
            return []
        md = roadmap.read_text(encoding="utf-8")
        done = project_flow.mark_roadmap_done(md, title)
        if done == md:
            return []
        roadmap.write_text(done, encoding="utf-8")
        return ["docs/ROADMAP.md"]

    @staticmethod
    def _agent_task(issue_number: int, issue: Dict[str, Any], context: str, overview: str = "",
                    refs: List[str] = (), resumed: bool = False) -> str:
        """에이전트에게 줄 작업 지시. {checks}는 실행 직전에 저장소 CI의 검사 명령으로 바뀐다.
        시간 대부분이 모델의 생각과 탐색이라(CineHouse 측정: 작업당 요청 50번, 생성 시간이 전체의 80%) 그 둘을 줄이는 규칙을 둔다"""
        return "\n".join([
            "이 저장소의 AGENTS.md 규칙을 따르세요.",
            "",
            f"## 작업: 이슈 #{issue_number} {issue['title']}",
            (issue.get("body") or "").strip(),
            "",
            f"## 대표의 요청\n{context}" if context else "",
            # 양보로 멈췄다가 다시 시작: 이 브랜치에는 앞서 하던 작업이 커밋돼 있다
            "## 이어서 하기\n이 브랜치에는 앞서 하던 이 작업이 일부 커밋돼 있습니다. `git log -1 -p --stat`으로 무엇을 했는지 확인하고, "
            "처음부터 다시 하지 말고 남은 부분만 이어서 끝내세요.\n" if resumed else "",
            # 화면 작업: 레퍼런스를 직접 캡처·분석한 뒤 구현한다 (디자인 지시·검수 단계를 대신한다)
            "## 화면 작업: 디자인 레퍼런스를 먼저 분석하세요\n" + designer.reference_steps(list(refs))
            + "\n분석이 끝나면 그 구조(영역 배치·비율·색·글꼴·핵심 요소)와 docs/DESIGN.md를 함께 기준으로 삼아 이 작업의 화면을 구현하세요. "
            "구현한 화면이 레퍼런스의 어떤 구조를 옮긴 것인지 마지막 요약에 한 줄로 적으세요.\n" if refs else "",
            "## 해야 할 일",
            # 작업마다 새 대화로 시작하므로 앞 작업의 결과는 문서로 넘겨받는다 (소스를 처음부터 다시 뒤지지 않게)
            f"- 먼저 AGENTS.md, docs/ROADMAP.md, docs/{HANDOFF_FILE}의 '{HANDOFF_HEADER}' 절을 읽으세요. 앞 작업이 남긴 인수인계를 믿고, "
            "이번 작업에 필요한 파일만 여세요. 저장소 전체를 다시 살피지 마세요.",
            "- 필요한 파일을 고쳐서 작업을 끝까지 구현하세요. docs/DESIGN.md가 있으면 그 디자인 기준을 따르세요.",
            "- 패키지가 필요하면 패키지 매니저의 add 명령으로 설치하세요(잠금 파일도 함께 바뀝니다).",
            "- 끝내기 전에 {checks}를 직접 실행해 모두 통과시키세요. 실패하면 고치고 다시 실행하세요.",
            "- git commit과 git push는 하지 마세요(서버가 합니다).",
            # CI 작업이 아니면 서버가 워크플로 변경을 되돌리므로 미리 알려 헛수고를 막는다
            "- .github/workflows 아래 CI 설정은 바꾸지 마세요(CI 작업이 아니면 서버가 되돌립니다)." if not DevelopmentAgent._is_ci_task(issue["title"]) else "",
            "- 마지막에 바꾼 내용을 세 줄로 요약하세요.",
            "",
            "## 빠르게 끝내는 규칙",
            "- 생각은 짧게 하세요. 단계마다 몇 문장만 생각하고 바로 도구를 쓰세요.",
            "- 아래 '저장소 구조와 설정 파일'은 이미 읽은 것으로 보고 다시 읽지 마세요.",
            "- node_modules 안의 라이브러리 소스를 뒤지지 마세요. 공식 문서의 일반적인 사용법대로 쓰고, 막히면 더 단순한 방법을 고르세요.",
            # CineHouse #9: 문서 서식을 파일마다 비교하다 40분 한도를 넘겼다. 서식 검사 실패는 서버가 자동으로 고친다
            "- 서식 검사(prettier 등)는 자동 정리 명령을 한 번 돌리고 넘어가세요. 파일마다 서식을 비교하지 마세요. 남은 서식 문제는 서버가 고칩니다.",
            f"- 끝내기 전에 docs/{HANDOFF_FILE}의 '{HANDOFF_HEADER}' 절(없으면 만듦)을 꼭 갱신하세요. 다음 작업이 소스를 다시 뒤지지 않고 이어 갈 수 있게 "
            "짧은 목록으로: 이번에 만든 것과 파일 위치, 정한 구조와 라이브러리 사용법(설정 방법 포함), 다음 작업이 지켜야 할 규칙·주의점, 남은 문제.",
            "- CHANGELOG.md에 이번 변경을 짧게 적고 버전을 올리세요. docs/ROADMAP.md의 상태·진행률은 서버가 바꾸니 건드리지 마세요. "
            "README는 명령이나 폴더 구조가 바뀐 경우에만 고치세요.",
            f"\n## 저장소 구조와 설정 파일\n{overview}" if overview else "",
        ])

    @staticmethod
    def _agent_fix_task(issue_number: int, issue: Dict[str, Any], failures: List[str], feedback: List[Dict[str, Any]]) -> str:
        """PR 수정 지시: 무엇을 하던 작업인지와 CI 실패·리뷰 지적"""
        lines = [
            "이 저장소의 AGENTS.md 규칙을 따르세요.",
            "",
            f"## 이 브랜치의 작업: 이슈 #{issue_number} {issue['title']}",
            (issue.get("body") or "").strip()[:1500],
            "",
            "## 이 작업의 PR에서 발견된 문제 (모두 고치세요)",
        ]
        lines += [f"- CI 실패: {x}" for x in failures]
        lines += [f"- 코드 리뷰 지적 {f.get('path')}:{f.get('line')}: {(f.get('body') or '')[:800]}" for f in feedback]
        lines += [
            "",
            "## 해야 할 일",
            "- 관련 파일을 직접 읽고 원인을 찾아 고치세요. 지적이 틀렸다고 판단되면 고치지 말고 요약에 이유를 적으세요.",
            "- 끝내기 전에 {checks}를 직접 실행해 모두 통과시키세요.",
            "- git commit과 git push는 하지 마세요(서버가 합니다).",
            "- 마지막에 고친 내용을 세 줄로 요약하세요.",
        ]
        if not DevelopmentAgent._is_ci_task(issue["title"], failures):
            # test-web #5: CI 실패를 워크플로를 다시 쓰는 것으로 고치려다 CI 설정을 깨뜨리고 3번 헛돌았다
            lines.append("- .github/workflows 아래 CI 설정은 바꾸지 마세요(서버가 되돌립니다). CI 실패는 코드·설정 파일 쪽에서 고치고, "
                         "CI 설정 자체가 원인이면 고치지 말고 요약에 그렇게 적으세요.")
        return "\n".join(lines)

    async def _run_agent(self, repo_path, task: str, role: str = "developer", preemptible: bool = False) -> List[str]:
        """OpenCode 에이전트로 작업하고 바뀐 파일 목록을 돌려준다 (아무것도 바꾸지 못하면 예외: 실패 코멘트로 남는다).
        preemptible이면 중요도 높은 이슈가 왔을 때 멈추고 Preempted를 던진다"""
        try:
            checks = local_check.ci_scripts(repo_path, local_check._scripts(repo_path)) if (repo_path / "package.json").exists() else []
        except ValueError:
            # 충돌 표시 등으로 package.json이 깨졌으면 에이전트가 고치도록 일반 안내로 대신한다 (JSONDecodeError도 ValueError)
            checks = []
        pm = local_check.package_manager(repo_path)
        full = task.replace("{checks}", ", ".join(f"{local_check.RUN[pm]} {c}" for c in checks) or "저장소의 검사 스크립트")
        result = await asyncio.to_thread(agent_runner.run, repo_path, full, self.model, role, preemptible)
        if result.preempted:
            raise Preempted(result.changed)
        if not result.changed:
            raise RuntimeError(f"에이전트가 파일을 바꾸지 못했습니다. 실행 기록 끝부분:\n{result.summary[-1500:]}")
        return result.changed

    @staticmethod
    def _is_ci_task(title: str, failures: List[str] = ()) -> bool:
        """워크플로를 바꿔도 되는 작업: CI를 새로 만들어 달라는 PR 수정 요청, 또는 제목에 CI가 든 작업(점검의 CI 실패·CI 없음 등)"""
        return any(f.startswith(NO_CI_MARKER) for f in failures) or bool(re.search(r"\bCI\b", title or ""))

    @classmethod
    def _revert_paths(cls, repo_path, changed: List[str], outside, why: str) -> List[str]:
        """작업 범위 밖(outside(경로)가 참) 변경을 커밋 전에 되돌리고(새 파일은 지움) 나머지 변경 목록을 돌려준다.
        커밋은 git add -A라 changed에 없는 파일도 들어가므로 git status로 찾는다"""
        dirty = [p for p in cls._dirty_files(repo_path) if outside(p)]
        for path in dirty:
            # HEAD에 있던 파일은 되돌리고, 새로 만든 파일은 지운다 (둘 중 해당하지 않는 명령은 조용히 실패한다)
            subprocess.run(["git", "checkout", "HEAD", "--", path], cwd=repo_path, capture_output=True)
            subprocess.run(["git", "clean", "-fq", "--", path], cwd=repo_path, capture_output=True)
        if dirty:
            logger.warning(f"{why} 되돌렸습니다: {', '.join(dirty)}")
        return [p for p in changed if not outside(p)]

    @staticmethod
    def _dirty_files(repo_path) -> List[str]:
        """작업 폴더에서 바뀌었거나 새로 생긴 파일 (git status 기준)"""
        # -uall: 새 폴더 안의 파일도 하나씩 보여 준다 (폴더 이름만 나오면 파일별로 되돌릴지 판단할 수 없다)
        out = subprocess.run(["git", "status", "--porcelain", "-z", "-uall"], cwd=repo_path, capture_output=True, text=True).stdout
        return [entry[3:] for entry in out.split("\0") if len(entry) > 3]

    def _prepare_branch(self, owner: str, name: str, token: str, branch: str, existing: bool):
        repo_path = self.workspace.ensure_repo(owner, name, token)
        if existing:
            self.workspace.checkout_remote_branch(repo_path, branch)
        else:
            self.workspace.create_branch(repo_path, branch)
        return repo_path

    async def _check_and_fix(self, repo_path, changed: List[str], system: str, agent_task: str = "") -> List[str]:
        """푸시 전 검사(Docker 안에서 설치·lint·typecheck·test·build): 실패하면 출력을 모델에게 보여 주고 고치게 한 뒤
        다시 검사한다(최대 LOCAL_FIX_ROUNDS번). 끝내 실패해도 푸시는 한다: CI와 PR 감시가 이어받는다"""
        if not local_check.enabled():
            return changed
        # 설치가 frozen-lockfile이라 잠금 파일을 먼저 맞춘다
        await asyncio.to_thread(refresh_lockfile, repo_path)
        round_no, mechanical = 0, 0
        while True:
            ok, report = await asyncio.to_thread(local_check.run, repo_path)
            if ok:
                logger.info(f"푸시 전 검사 통과 (모델 수정 {round_no}번, 서버 수정 {mechanical}번)")
                return changed
            # 설정 이름이 바뀐 것처럼 서버가 기계적으로 고칠 수 있는 실패는 모델 없이 고치고 다시 검사한다 (모델 수정 횟수에 넣지 않음)
            if mechanical < 3:
                done = await asyncio.to_thread(local_check.fix_known_failure, repo_path, report)
                if done:
                    mechanical += 1
                    logger.info(f"푸시 전 검사: {done}")
                    # 서버가 고친 파일도 커밋에 들어가도록 git이 본 변경을 모두 합친다
                    changed = sorted(set(changed) | set(await asyncio.to_thread(self._dirty_files, repo_path)))
                    await asyncio.to_thread(refresh_lockfile, repo_path)
                    continue
            if round_no == LOCAL_FIX_ROUNDS:
                logger.warning(f"푸시 전 검사가 {LOCAL_FIX_ROUNDS}번 고친 뒤에도 실패해 그대로 푸시합니다(CI·PR 감시가 이어받음)")
                return changed
            if agent_task:
                # 에이전트 방식: 검사 출력을 붙여 에이전트를 다시 돌린다 (파일을 직접 읽고 고치고 다시 검사한다)
                retry = (f"{agent_task}\n\n## 서버의 최종 검사가 실패했습니다. 아래 출력의 문제를 고치고 검사를 다시 통과시키세요\n"
                         f"```\n{report[-3000:]}\n```")
                try:
                    changed = sorted(set(changed) | set(await self._run_agent(repo_path, retry)))
                except RuntimeError as e:
                    logger.warning(f"최종 검사 실패를 에이전트가 고치지 못해 그대로 푸시합니다: {e}")
                    return changed
                await asyncio.to_thread(refresh_lockfile, repo_path)
                round_no += 1
                continue
            prompt = (
                "방금 만든 변경을 CI와 같은 순서(설치 → lint → typecheck → test → build)로 검사했더니 실패했습니다. "
                "실패를 고치는 변경만 출력하세요.\n\n"
                f"## 검사 출력 (끝부분)\n```\n{report}\n```\n\n"
                f"## 이번에 바꾼 파일의 현재 내용\n{await asyncio.to_thread(self._read_files, repo_path, changed)}\n\n"
                "고칠 파일의 전체 내용을 아래 형식으로 출력하세요:\n\n===FILE: 파일경로===\n파일내용\n===END_FILE==="
            )
            fixes = self._parse_changes(await self._ask([{"role": "system", "content": system}, {"role": "user", "content": prompt}]))
            if not fixes or not policy.validate_changes(fixes)[0]:
                logger.warning("푸시 전 검사 실패를 고칠 변경을 받지 못해 그대로 푸시합니다")
                return changed
            changed = sorted(set(changed) | set(await asyncio.to_thread(self._apply_changes, repo_path, fixes)))
            await asyncio.to_thread(refresh_lockfile, repo_path)
            round_no += 1

    async def fix_pull_request(self, repo: str, branch: str, issue_number: int, failures: List[str], feedback: List[Dict[str, Any]]) -> bool:
        """CI 실패와 CodeRabbit 지적을 읽고 코드를 고쳐 같은 PR 브랜치에 푸시한다. 푸시까지 성공하면 True"""
        owner, name = repo.split('/', 1)
        token = os.getenv("GITHUB_TOKEN", "")
        issue = await self.gh("get_issue", repo, issue_number)

        # 지적된 파일의 현재 내용을 프롬프트에 넣는다 (파일 전체를 다시 쓰게 하므로 원문이 필요)
        paths = sorted({f["path"] for f in feedback if f.get("path")})
        repo_path = await asyncio.to_thread(self._checkout_for_fix, owner, name, token, branch)
        # 지름길: CI 실패가 잠금 파일 때문이면 모델 없이 잠금 파일만 맞춰 푸시한다 (모델 수정 한 바퀴 약 10분 → 몇 초).
        # 리뷰 지적이 함께 있으면 쓰지 않는다: 호출자는 지적을 처리한 것으로 기록하므로 건너뛰면 지적이 사라진다
        # CI를 새로 만들어 달라는 요청도 쓰지 않는다: 잠금 파일만 올리고 끝내면 CI 워크플로가 만들어지지 않는다
        ci_request = any(f.startswith(NO_CI_MARKER) for f in failures)
        # 충돌 해결 요청: 기본 브랜치를 합쳐 충돌을 풀어야 해서 잠금 파일 지름길을 쓰지 않는다
        conflict = any(f.startswith(CONFLICT_MARKER) for f in failures)
        if failures and not feedback and not ci_request and not conflict and await asyncio.to_thread(refresh_lockfile, repo_path):
            try:
                await asyncio.to_thread(self.workspace.commit_changes, repo_path, "fix: 잠금 파일을 package.json에 맞춤")
                await asyncio.to_thread(self.workspace.push_branch, repo_path, branch, token)
            except Exception as e:
                # 모델 경로와 같이 실패를 알려 PR 감시가 수정 실패로 처리하게 한다
                logger.warning(f"PR 수정: 잠금 파일 푸시 실패: {e}")
                return False
            logger.info(f"PR 수정: 잠금 파일만 맞춰 모델 없이 푸시했습니다 ({repo}, {branch})")
            return True
        if os.getenv("AGENT_RUNNER", "1") != "0" and not await asyncio.to_thread(agent_runner.enabled):
            # 개발과 같이 옛 방식으로 넘어가지 않는다: 실패로 돌려주면 PR 감시가 멈추고 알린다
            reasons = " / ".join(await asyncio.to_thread(agent_runner.problems)) or "실행 이미지를 쓸 수 없어요"
            logger.warning(f"PR 수정: 개발 실행기를 쓸 수 없어 고치지 않아요 ({repo}#{issue_number}): {reasons}")
            mac_notify.notify(f"PR 수정 멈춤: {name}#{issue_number}", f"개발 실행기를 쓸 수 없어요: {reasons}", key=f"stop:{repo}#{issue_number}")
            return False
        if await asyncio.to_thread(agent_runner.enabled):
            # 에이전트 방식: 실패 기록과 지적을 주고 OpenCode가 직접 읽고 고치고 검사한다
            task = self._agent_fix_task(issue_number, issue, failures, feedback)
            system = self.system_with_rules(self.system_prompt, await self.project_rules(repo))
            try:
                await self._publish(owner, name, token, branch, [], "fix: CI 실패·코드 리뷰 지적 반영", True, system, task,
                                    merge_default=conflict, allow_workflows=self._is_ci_task(issue["title"], failures),
                                    docs_only=onboarding.step_of(issue.get("body")) != 0)
            except Exception as e:
                logger.warning(f"PR 수정(에이전트) 실패: {e}")
                return False
            return True
        if conflict:
            # 옛 방식(파일 전체를 다시 씀)은 충돌 표시를 풀 수 없어 실패로 돌려준다 (PR 감시가 멈추고 알림)
            logger.warning(f"PR 수정: 충돌 해결은 에이전트 실행기가 있어야 해요 ({repo}, {branch})")
            return False
        file_context = self._read_files(repo_path, paths)
        # CI를 새로 만들어야 하는 요청이면, 모델이 명령을 지어내지 않도록 저장소 구조와 설정 파일을 보여 준다
        if any(f.startswith(NO_CI_MARKER) for f in failures):
            file_context += "\n\n## 저장소 구조와 설정 파일\n" + await asyncio.to_thread(self._project_overview, repo_path)

        problems = ""
        if failures:
            problems += "## CI 실패\n" + "\n".join(f"- {x}" for x in failures) + "\n\n"
        if feedback:
            problems += "## 코드 리뷰 지적 (CodeRabbit)\n" + "\n".join(
                f"- {f.get('path')}:{f.get('line')} {f.get('body', '')[:600]}" for f in feedback
            ) + "\n\n"

        context = self._issue_context(await self.gh("get_comments", repo, issue_number))
        prompt = (
            f"이슈 #{issue_number}: {issue['title']}\n\n{issue['body'][:1500]}\n\n"
            f"{context}\n\n"
            f"이 이슈를 구현한 PR에서 아래 문제가 발견됐습니다. 문제를 고치는 변경만 출력하세요.\n\n"
            f"{problems}## 지적된 파일의 현재 내용\n{file_context}\n\n"
            f"고칠 파일의 전체 내용을 아래 형식으로 출력하세요:\n\n===FILE: 파일경로===\n파일내용\n===END_FILE==="
        )
        system = self.system_with_rules(self.system_prompt, await self.project_rules(repo))
        response = await self._ask([{"role": "system", "content": system}, {"role": "user", "content": prompt}])

        changes = self._parse_changes(response)
        if not changes:
            saved = self._save_unparsed(repo, issue_number, response)
            logger.warning(f"PR 수정: 모델 응답에서 파일 변경을 읽지 못했습니다: {saved}")
            return False
        ok, reason = policy.validate_changes(changes)
        if not ok:
            logger.warning(f"PR 수정: 정책 위반으로 푸시하지 않습니다: {reason}")
            return False
        try:
            await self._publish(owner, name, token, branch, changes, "fix: CI 실패·코드 리뷰 지적 반영", True, system,
                                allow_workflows=self._is_ci_task(issue["title"], failures),
                                docs_only=onboarding.step_of(issue.get("body")) != 0)
        except Exception as e:
            logger.warning(f"PR 수정 푸시 실패: {e}")
            return False
        return True

    # 이슈 코멘트 머리말: 옛 기획·디자인 문서(v2.0.0 전 이슈에 남은 것), 대표의 재작업 사유
    PLAN_HEADER = "## 📋 설계 문서"
    DESIGN_HEADER = "## 🎨 디자인 문서"
    REWORK_HEADER = "## ↩️ 대기로 돌려보냈어요"
    # 문서 하나를 프롬프트에 넣는 최대 글자 수 (모델 문맥을 넘지 않게)
    DOC_LIMIT = 8000

    @classmethod
    def _issue_context(cls, comments: List[Dict[str, str]]) -> str:
        """이슈 코멘트에서 최신 기획·디자인 문서 전문과 지금까지의 재작업 사유를 모은다 (없으면 빈 문자열)"""
        bodies = [(c.get("body") or "").strip() for c in comments]
        latest = lambda header: next((b[len(header):].strip() for b in reversed(bodies) if b.startswith(header)), "")
        parts = []
        plan, design = latest(cls.PLAN_HEADER), latest(cls.DESIGN_HEADER)
        if plan:
            parts.append(f"## 기획(설계) 문서\n{plan[:cls.DOC_LIMIT]}")
        if design:
            parts.append(f"## 디자인 문서\n{design[:cls.DOC_LIMIT]}")
        reasons = [b.split("**사유:**", 1)[1].strip() for b in bodies if has_header(b, cls.REWORK_HEADER) and "**사유:**" in b]
        if reasons:
            # 대표가 QA에서 돌려보낸 이유: 이번 작업에서 반드시 고쳐야 한다
            parts.append("## 대표의 재작업 요청 (반드시 반영)\n" + "\n".join(f"- {r}" for r in reasons))
        return "\n\n".join(parts)

    # 프로젝트가 어떤 도구를 쓰는지 알려 주는 파일들 (CI 명령을 정할 근거)
    MANIFESTS = ["package.json", "pyproject.toml", "requirements.txt", "Makefile", "go.mod", "Cargo.toml", "pom.xml", "build.gradle", "Gemfile"]

    def _project_overview(self, repo_path, max_files: int = 200, per_file: int = 3000) -> str:
        """파일 목록(앞 200개)과 설정 파일 내용을 모아 돌려준다"""
        listing = ""
        try:
            out = subprocess.run(["git", "ls-files"], cwd=str(repo_path), capture_output=True, text=True, timeout=60).stdout
            listing = "\n".join(out.splitlines()[:max_files])
        except Exception as e:
            listing = f"(파일 목록을 읽지 못했습니다: {e})"
        parts = [f"### 파일 목록\n{listing}"]
        for name in self.MANIFESTS:
            f = repo_path / name
            if f.is_file():
                parts.append(f"### {name}\n```\n{f.read_text(encoding='utf-8', errors='replace')[:per_file]}\n```")
        return "\n\n".join(parts)

    def _overview_for(self, owner: str, name: str, token: str) -> str:
        """작업 폴더를 기본 브랜치 최신으로 맞추고 파일 목록·설정 파일을 모아 돌려준다"""
        return self._project_overview(self.workspace.ensure_repo(owner, name, token))

    def _checkout_for_fix(self, owner: str, name: str, token: str, branch: str):
        """작업공간을 최신으로 만들고 PR 브랜치로 이동한 뒤 경로를 돌려준다"""
        repo_path = self.workspace.ensure_repo(owner, name, token)
        self.workspace.checkout_remote_branch(repo_path, branch)
        return repo_path

    def _read_files(self, repo_path, paths: List[str], limit: int = 30000) -> str:
        """파일 내용을 모아 하나의 문자열로 (프롬프트가 너무 커지지 않게 전체 길이를 제한)"""
        parts, used = [], 0
        for rel in paths:
            f = (repo_path / rel).resolve()
            # 저장소 밖 경로나 없는 파일은 건너뛴다
            if repo_path.resolve() not in f.parents or not f.is_file():
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            if used + len(text) > limit:
                break
            parts.append(f"### {rel}\n```\n{text}\n```")
            used += len(text)
        return "\n\n".join(parts) or "(파일 내용 없음)"

    # 파일 블록: 모델이 "=== FILE: 경로 ===" 처럼 공백을 넣거나 경로를 `로 감싸도 읽는다
    _FILE_BLOCK = re.compile(r'===\s*FILE:\s*(.+?)\s*===[ \t]*\n(.*?)\n?===\s*END_FILE\s*===', re.DOTALL)
    # 내용 전체를 감싼 코드 블록 울타리 (```lang ... ```)
    _FENCE = re.compile(r'^\s*```[^\n]*\n(.*?)\n?```\s*$', re.DOTALL)

    def _parse_changes(self, response: str) -> List[Dict[str, Any]]:
        """LLM 응답에서 파일 변경 파싱"""
        changes = []
        # 생각 과정(<think>…</think>)에 적은 예시 블록을 변경으로 오해하지 않게 지운다
        response = re.sub(r"<think>.*?</think>", "", response or "", flags=re.DOTALL)
        for match in self._FILE_BLOCK.finditer(response):
            path = match.group(1).strip().strip("`").strip()
            content = match.group(2)
            fenced = self._FENCE.match(content)
            if fenced:
                content = fenced.group(1) + "\n"
            if path and content.strip():
                changes.append({"path": path, "content": content})
        return changes

    async def _ask(self, messages: List[Dict[str, str]]) -> str:
        """모델에 묻는다. 생각만 하다 출력 한도에 걸려 본문이 비면, 생각을 줄이라는 지시를 붙여 한 번 더 묻는다"""
        response = await self.llm.chat(messages, model=self.model)
        if (response or "").strip():
            return response
        logger.warning("개발 모델 응답이 비어 생각을 줄이라는 지시를 붙여 다시 요청합니다")
        retry = [*messages[:-1], {**messages[-1], "content": messages[-1]["content"] + BRIEF_RETRY}]
        return await self.llm.chat(retry, model=self.model)

    @staticmethod
    def _save_unparsed(repo: str, issue_number: int, response: str) -> str:
        """변경을 읽지 못한 모델 응답을 파일로 남긴다 (원인을 볼 수 있게). 저장한 경로"""
        folder = Path(os.getenv("LLM_TRACE_DIR", "logs/llm-responses"))
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{repo.replace('/', '_')}-{issue_number}-{time.strftime('%Y%m%d-%H%M%S')}.txt"
        path.write_text(response or "(빈 응답)", encoding="utf-8")
        return str(path)

    def _apply_changes(self, repo_path, changes: List[Dict[str, Any]]) -> List[str]:
        """변경된 파일을 워크스페이스에 적용"""
        changed = []
        root = repo_path.resolve()
        for change in changes:
            file_path = (repo_path / change['path']).resolve()
            # 정책 검사를 지나쳐도 작업 폴더 밖(심볼릭 링크 포함)에는 절대 쓰지 않는다
            if root not in file_path.parents:
                raise ValueError(f"저장소 밖 경로에는 쓸 수 없습니다: {change['path']}")

            # 하위 디렉토리가 없으면 생성
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(change['content'])

            changed.append(change['path'])

        return changed

    @staticmethod
    def _pr_title(issue_title: str, changed_files: List[str]) -> str:
        """PR 제목: 이슈 제목 앞의 [..] 접두사는 빼고(PR 종류와 겹친다), 문서(.md)만 바뀌면 docs:, 아니면 feat:"""
        title = re.sub(r"^\s*\[[^\]]*\]\s*", "", issue_title).strip() or issue_title
        kind = "docs" if changed_files and all(f.lower().endswith(".md") for f in changed_files) else "feat"
        return f"{kind}: {title[:60]}"

    def _slug(self, title: str) -> str:
        """이슈 제목을 브랜치용 슬러그로 변환"""
        import unicodedata
        # 한글 등 유니코드 유지, 공백만 하이픈으로
        slug = unicodedata.normalize('NFC', title)
        slug = re.sub(r'[^\w\s-]', '', slug, flags=re.UNICODE)
        slug = re.sub(r'[\s]+', '-', slug).strip('-').lower()
        return slug[:30]

    def _short_title(self, title: str) -> str:
        """커밋 메시지용 짧은 제목"""
        return title[:50]

    def _pr_body(self, issue_number: int, changed_files: List[str]) -> str:
        """PR 본문 생성"""
        files_list = '\n'.join(f"- `{f}`" for f in changed_files)

        return f"""
## 이슈 #{issue_number} 완료

**변경된 파일:**
{files_list}

관련 이슈: #{issue_number}
(이슈는 병합 뒤 QA에서 대표가 종료하면 닫힙니다. closes 키워드를 쓰면 병합 순간 닫혀 QA를 건너뛴다)
"""

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["status", "files_changed"]

        return all(key in result for key in required_keys)
