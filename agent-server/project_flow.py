"""
새 프로젝트 자동 진행: 대시보드에서 저장소를 요청하면 사람 없이 끝까지 간다 (Orchestrator가 물려받는다)

  저장소 생성(라우터) → 기본 설정 → 개발 뼈대 PR(CI 통과 뒤 병합) → AGENTS.md → 문서 온보딩(ROADMAP·기본 문서)
  → ROADMAP을 작은 이슈로 쪼개 디자인 기준부터 한 번에 하나씩 기획·디자인·개발

진행은 "프로젝트 계획" 이슈 하나가 맡는다. 단계마다 완료 코멘트를 남기므로, 서버가 다시 켜지면 복구 순찰이 그 이슈를
대기로 다시 시작하고 끝난 단계는 건너뛰며 이어 간다.
"""

import asyncio
import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import agent_runner
import onboarding
import inspection_fix
import mac_notify
from logger import get_logger
from task_types import Stage, normalize_header
from project_setup import ProjectForm, render_agents_md

logger = get_logger("orchestrator")

# 프로젝트 계획 이슈 표식과, 양식 값을 본문에 담아 두는 표식 (서버를 다시 켜도 이어 가려고)
PLAN_MARKER = "<!-- project-plan -->"
FORM_RE = re.compile(r"<!--\s*project-form:\s*(\{.*?\})\s*-->", re.S)
# ROADMAP 작업 이슈 표식: 어느 계획에서 몇 번째인지 (차례 실행에 쓴다)
ITEM_RE = re.compile(r"<!--\s*plan-item:\s*parent=(\d+)\s+order=(\d+)\s*-->")

# 단계별 완료 코멘트 머리말 (이어 갈 때 끝난 단계를 알아보는 표식)
SETUP_DONE = "## 🏗️ 저장소 설정을 마쳤어요"
SCAFFOLD_DONE = "## 🏗️ 개발 뼈대를 병합했어요"
AGENTS_DONE = "## 🏗️ AGENTS.md를 준비했어요"
BASE_DOCS_DONE = "## 🏗️ 기본 문서를 준비했어요"
DESIGN_DOC_DONE = "## 🎨 디자인 기준을 정했어요"
DOCS_STARTED = "## 🏗️ 프로젝트 문서를 작성하고 있어요"
PLAN_DONE = "## 🗺️ 로드맵 작업을 등록했어요"
SCAFFOLD_BRANCH_PREFIX = "chore/scaffold-"

# 한 번에 만드는 작업 이슈 최대 수 (너무 큰 ROADMAP은 앞부분부터)
MAX_PLAN_ITEMS = int(os.getenv("MAX_PLAN_ITEMS", "30"))
# 이 말이 들어간 절은 이번 범위가 아니다 (백로그·미정)
_SKIP_SECTION = re.compile(r"백로그|backlog|out of scope|미정|마일스톤 요약|변경 이력|history|changelog", re.I)
_DESIGN_TASK = re.compile(r"디자인\s*시스템|디자인\s*토큰|design\s*system|design\s*token", re.I)
# 화면이 없는 작업(구조·품질·테스트·CI·데이터 등)은 개발자가 정할 일이라 기획·디자인 없이 바로 개발로 보낸다
_DEV_TASK = re.compile(
    r"아키텍처|구조|기반|품질|린트|포맷|테스트|빌드|문서|데이터\s*(?:모델|계층)|상태\s*관리|타입|성능|관측|모니터링|로깅|"
    r"인프라|설정|환경|의존성|보안|백엔드|데이터베이스|인증|인가|세션|권한|스키마|마이그레이션|서버|"
    # 외부 서비스 연동·데이터 수집도 화면이 없다 (CineHouse #12 "외부 연동: TMDB…"가 디자인 지시를 받음)
    r"연동|통합|파이프라인|수집|캐싱|동기화|"
    r"\b(?:lint|tests?|ci|cd|build|docs|seo|api|db|auth|integration|sync)\b",
    re.I,
)
DESIGN_ITEM = (
    "디자인 기준(디자인 시스템) 정하기",
    "`AGENTS.md`의 디자인 레퍼런스와 서비스 성격을 바탕으로 색·글꼴·간격 토큰과 공통 컴포넌트(버튼·입력·카드 등)를 만들고, "
    "`docs/DESIGN.md`에 기준을 정리합니다. 이후의 모든 화면은 이 기준을 따릅니다.",
)


def plan_body(form_data: Dict[str, Any], description: str) -> str:
    """프로젝트 계획 이슈 본문 (양식 값을 숨은 표식으로 담는다)"""
    return (
        f"{PLAN_MARKER}\n<!-- project-form: {json.dumps(form_data, ensure_ascii=False)} -->\n"
        # 사람이 읽는 부분은 짧게: 무엇을 만드는지와 진행 순서 한 줄 (양식 값은 위 숨은 표식에 있다)
        f"**서비스:** {description or '(없음)'}\n\n"
        "서버가 자동 진행: 저장소 설정 → 개발 뼈대 → AGENTS.md → 기본 문서 → 디자인 기준 → ROADMAP → ROADMAP 작업 차례로 개발\n"
    )


def _stage_label(issue: Dict[str, Any]) -> Optional[str]:
    return next((l.split("/", 1)[1] for l in issue.get("labels", []) if l.startswith("stage/")), None)


def form_of(body: Optional[str]) -> Optional[ProjectForm]:
    m = FORM_RE.search(body or "")
    if not m:
        return None
    try:
        return ProjectForm.parse(json.loads(m.group(1)))
    except ValueError:
        return None


def is_plan(body: Optional[str]) -> bool:
    return PLAN_MARKER in (body or "")


def item_of(body: Optional[str]) -> Optional[Tuple[int, int]]:
    """작업 이슈면 (계획 이슈 번호, 차례)"""
    m = ITEM_RE.search(body or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def plan_item_stage(title: str) -> str:
    """ROADMAP 작업이 처음 갈 단계. 디자인 기준과 화면 작업은 기획·디자인, 나머지는 바로 개발.
    분류(대분류: 작업) 앞부분으로 판단하고, 분류가 없으면 제목 전체로 본다"""
    if _DESIGN_TASK.search(title):
        return "planning"
    category = title.split(":", 1)[0] if ":" in title else title
    return "development" if _DEV_TASK.search(category) else "planning"


def waiting_items(issues: List[Dict[str, Any]]) -> set:
    """차례가 아직 안 온 작업 이슈 번호 (같은 계획에서 앞 차례가 열려 있는 것). 복구 순찰이 건너뛴다"""
    first: Dict[int, int] = {}
    for i in issues:
        item = item_of(i.get("body"))
        if item:
            first[item[0]] = min(first.get(item[0], item[1]), item[1])
    return {
        i["number"] for i in issues
        if (item := item_of(i.get("body"))) and item[1] > first[item[0]]
    }


def _clean_cell(text: str) -> str:
    return re.sub(r"[*`]", "", text).strip()


def parse_roadmap(md: str) -> List[Tuple[str, str]]:
    """ROADMAP에서 아직 안 한 작업 (절 제목, 작업) 목록. 표(상태가 DONE·완료가 아닌 행)와 체크리스트(- [ ])를 모두 읽는다"""
    items: List[Tuple[str, str]] = []
    section, skip = "", False
    task_col = status_col = epic_col = None
    for raw in md.splitlines():
        line = raw.strip()
        heading = re.match(r"^#{2,4}\s+(.*)", line)
        if heading:
            section = _clean_cell(heading.group(1))
            skip = bool(_SKIP_SECTION.search(section))
            task_col = status_col = epic_col = None
            continue
        if skip:
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if task_col is None:
                # 머리 행: 작업 열과 상태 열의 위치를 찾는다
                for idx, c in enumerate(cells):
                    if re.search(r"작업|task", c, re.I) and task_col is None:
                        task_col = idx
                    if re.search(r"상태|status", c, re.I):
                        status_col = idx
                    if re.search(r"대분류|epic", c, re.I):
                        epic_col = idx
                continue
            if set("".join(cells)) <= set(":- "):
                continue
            if task_col < len(cells):
                status = _clean_cell(cells[status_col]) if status_col is not None and status_col < len(cells) else ""
                if not re.search(r"DONE|완료", status, re.I):
                    task = _clean_cell(cells[task_col])
                    # 대분류(예: 디자인 시스템)를 앞에 붙여 제목만 보고도 무슨 작업인지 알게 한다
                    epic = _clean_cell(cells[epic_col]) if epic_col is not None and epic_col < len(cells) else ""
                    items.append((section, f"{epic}: {task}" if epic else task))
            continue
        check = re.match(r"^[-*]\s+\[( |x|X)\]\s+(.*)", line)
        if check and check.group(1) == " ":
            items.append((section, _clean_cell(check.group(2))))
    return [(s, t) for s, t in items if t][:MAX_PLAN_ITEMS]


# 한국어·영어·숫자·문장부호가 아닌 글자 (모델이 섞어 쓴 키릴·한자 등). 제목·본문에서 지운다
_FOREIGN = re.compile(r"[\u0400-\u04FF\u4E00-\u9FFF\u3040-\u30FF\u0600-\u06FF\u0E00-\u0E7F]+")
# 실제 웹 배포는 아직 하지 않으므로(2026-12-15 대표 결정) 배포 작업은 이슈로 만들지 않는다
_DEPLOY_TASK = re.compile(r"배포|deploy|vercel|netlify|cloudflare|github pages", re.I)


def mark_roadmap_done(md: str, title: str) -> str:
    """ROADMAP에서 이 작업(이슈 제목) 행의 상태를 DONE으로 바꾼 글을 돌려준다(못 찾으면 그대로).
    모델이 매번 ROADMAP 상태·진행률을 고치느라 요청을 여러 번 써서 서버가 기계적으로 한다"""
    want = _clean_text(title)[:120]
    lines = md.splitlines()
    task_col = status_col = epic_col = None
    for i, raw in enumerate(lines):
        line = raw.strip()
        if re.match(r"^#{2,4}\s+", line):
            task_col = status_col = epic_col = None
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if task_col is None:
                for idx, c in enumerate(cells):
                    if re.search(r"작업|task", c, re.I) and task_col is None:
                        task_col = idx
                    if re.search(r"상태|status", c, re.I):
                        status_col = idx
                    if re.search(r"대분류|epic", c, re.I):
                        epic_col = idx
                continue
            if set("".join(cells)) <= set(":- ") or status_col is None or max(task_col, status_col) >= len(cells):
                continue
            task = _clean_cell(cells[task_col])
            epic = _clean_cell(cells[epic_col]) if epic_col is not None and epic_col < len(cells) else ""
            name = _clean_text(f"{epic}: {task}" if epic else task)[:120]
            if name == want:
                # 상태 칸만 바꾸고 나머지 칸과 표 모양은 그대로 둔다
                cells[status_col] = "DONE"
                indent = raw[: len(raw) - len(raw.lstrip())]
                lines[i] = indent + "| " + " | ".join(cells) + " |"
                break
            continue
        check = re.match(r"^(\s*[-*]\s+)\[ \](\s+)(.*)", raw)
        if check and _clean_text(_clean_cell(check.group(3)))[:120] == want:
            lines[i] = f"{check.group(1)}[x]{check.group(2)}{check.group(3)}"
            break
    return "\n".join(lines) + ("\n" if md.endswith("\n") else "")


def _clean_text(text: str) -> str:
    return re.sub(r"\s{2,}", " ", _FOREIGN.sub("", text)).strip()


def plan_items(md: str) -> List[Tuple[str, str]]:
    """만들 작업 이슈 (제목, 설명): 다른 나라 글자는 지우고 배포 작업은 빼며, 디자인 기준 작업이 없으면 맨 앞에 넣는다"""
    tasks = [(_clean_text(s), _clean_text(t)) for s, t in parse_roadmap(md)]
    tasks = [(s, t) for s, t in tasks if t and not _DEPLOY_TASK.search(t)]
    # 제목에는 접두사 없이 작업 내용만 쓴다 (어느 절의 작업인지는 본문에 남긴다)
    # 화면에는 작업 내용만 보이고, 어느 절의 작업인지는 숨은 표식으로 남긴다 (모델은 읽는다)
    items = [(t[:120], f"<!-- roadmap-section: {s} -->\n{t}") for s, t in tasks]
    if not any(_DESIGN_TASK.search(t) for _, t in tasks):
        items.insert(0, DESIGN_ITEM)
    return items


class ProjectMixin:
    """새 프로젝트 진행 (self.github, self.process_stage, self.create_onboarding_issue 등 Orchestrator의 속성을 쓴다)"""

    def start_project_advance(self, repo: str, issue_number: int):
        """프로젝트 계획을 백그라운드로 진행한다 (CI를 기다리는 동안 작업 큐를 붙잡지 않고, 도는 동안 작업 중으로 표시)"""
        key = self.issue_key(repo, issue_number)
        if key in self._deliveries and not self._deliveries[key].done():
            return
        job = asyncio.create_task(self._advance_project(repo, issue_number))
        self._deliveries[key] = job
        self._delivery_since[key] = time.time()

        def _done(_j, k=key):
            self._deliveries.pop(k, None)
            self._delivery_since.pop(k, None)

        job.add_done_callback(_done)

    async def _advance_project(self, repo: str, issue_number: int):
        try:
            await self._project_steps(repo, issue_number)
        except Exception as e:
            logger.warning(f"새 프로젝트 진행 실패 ({repo}#{issue_number}): {e}")
            await asyncio.to_thread(
                self.github.add_comment, repo, issue_number,
                f"## ⚠️ 새 프로젝트 진행이 멈췄어요\n\n{e}\n\n복구 순찰이 끊긴 단계부터 다시 시도해요(3번까지).",
            )
            mac_notify.notify(f"작업 멈춤: {repo.split('/')[-1]} 새 프로젝트", str(e), key=f"project:{repo}")

    async def _say(self, repo: str, issue_number: int, header: str, note: str):
        await asyncio.to_thread(self.github.add_comment, repo, issue_number, f"{header}\n\n{note}")

    async def _project_steps(self, repo: str, issue_number: int):
        """끝나지 않은 단계부터 차례로 진행한다 (각 단계는 다시 해도 안전하다)"""
        github = self.github
        issue = await asyncio.to_thread(github.get_issue, repo, issue_number)
        form = form_of(issue.get("body")) or ProjectForm.parse({})
        # 옛 제목으로 달린 단계 코멘트도 끝난 단계로 본다
        done = {normalize_header(c.get("body", "").split("\n", 1)[0]) for c in await asyncio.to_thread(github.get_comments, repo, issue_number)}

        if SETUP_DONE not in done:
            notes = []
            for label, fn in (("Dependabot 보안 경고", github.enable_vulnerability_alerts), ("Dependabot 보안 업데이트", github.enable_security_updates)):
                try:
                    await asyncio.to_thread(fn, repo)
                    notes.append(f"- {label}를 켰어요.")
                    if fn == github.enable_security_updates:
                        # 켠 시각을 남겨야 자동 점검이 Dependabot의 수정 PR을 24시간 기다린다 (없으면 곧바로 "대표 조치 필요"로 올렸다)
                        inspection_fix.mark_security_updates_enabled(repo)
                except Exception as e:
                    notes.append(f"- {label}를 켜지 못했어요: {e} (자동 점검이 다시 시도해요)")
            await self._say(repo, issue_number, SETUP_DONE, "\n".join(notes))

        if SCAFFOLD_DONE not in done:
            await self._ensure_scaffold(repo, issue_number, form)

        if AGENTS_DONE not in done:
            note = await commit_agents_md(github, repo, form)
            await self._say(repo, issue_number, AGENTS_DONE, note)

        if BASE_DOCS_DONE not in done:
            # 양식과 package.json만으로 정확히 만들 수 있는 기본 문서는 모델 없이 서버가 만든다 (빠르고 리뷰 지적이 적다)
            note = await commit_base_docs(github, repo, form)
            await self._say(repo, issue_number, BASE_DOCS_DONE, note)

        if DESIGN_DOC_DONE not in done:
            # 디자이너(gemma)가 레퍼런스를 브라우저로 직접 열어 보고 docs/DESIGN.md를 쓴다 (이후 모든 화면의 기준)
            note = await self._commit_design_doc(repo, form)
            await self._say(repo, issue_number, DESIGN_DOC_DONE, note)

        if DOCS_STARTED not in done:
            # 문답(1단계)은 양식이, 기본 문서(3단계)는 위 단계가 대신하므로 ROADMAP(2단계)만 모델이 쓴다.
            # 끝나면 이 이슈를 대기로 다시 시작한다 (finish_onboarding_step이 3단계를 건너뜀)
            step = await self.create_onboarding_issue(repo, 2, issue_number)
            await self._say(repo, issue_number, DOCS_STARTED, f"#{step.get('number')}에서 전체 작업 계획(`docs/ROADMAP.md`)을 만들고 있어요.")
            return

        if PLAN_DONE not in done:
            opened = await asyncio.to_thread(github.get_issues, repo, "open")
            if any(onboarding.parent_of(i.get("body")) == issue_number for i in opened):
                return  # 문서 온보딩이 아직 진행 중
            await self._create_plan_items(repo, issue_number)

    async def _ensure_scaffold(self, repo: str, issue_number: int, form: ProjectForm):
        """개발 뼈대: 이미 있으면 건너뛰고, 열린 뼈대 PR이 있으면 이어서 감시하고, 없으면 만들어 PR을 올린다"""
        from delivery import DeliveryPipeline
        import scaffold

        github = self.github
        if scaffold.has_scaffold(await asyncio.to_thread(github.read_file, repo, "package.json")):
            await self._say(repo, issue_number, SCAFFOLD_DONE, "기본 브랜치에 이미 개발 뼈대(package.json)가 있어 그대로 써요.")
            return
        pulls = await asyncio.to_thread(github.repo_snapshot, repo)
        existing = next((p for p in pulls.get("open_pulls", []) if p["title"].startswith("chore: 개발 뼈대")), None)
        if existing:
            pr_number = existing["number"]
            branch = (await asyncio.to_thread(github.get_pr_info, repo, pr_number))["branch"]
        else:
            owner, name = repo.split("/", 1)
            branch = f"{SCAFFOLD_BRANCH_PREFIX}{int(time.time())}"
            token = os.getenv("GITHUB_TOKEN", "")
            agent = self.get_agent(Stage.DEVELOPMENT)
            workspace = agent.workspace

            def build() -> None:
                path = workspace.ensure_repo(owner, name, token)
                workspace.create_branch(path, branch)
                scaffold.build_scaffold(path, form)
                workspace.commit_changes(path, f"chore: 개발 뼈대 ({scaffold.framework_of(form)}, {form.package_manager})")
                workspace.push_branch(path, branch, token)

            await asyncio.to_thread(build)
            base = await asyncio.to_thread(github.default_branch, repo)
            pr = await asyncio.to_thread(
                github.create_pr, repo, f"chore: 개발 뼈대 ({scaffold.framework_of(form)})",
                f"관련 이슈: #{issue_number}\n\n공식 생성 도구로 만든 개발 뼈대와 CI, `dependabot.yml`입니다(ihatediv가 자동으로 만듦).",
                branch, base,
            )
            pr_number = pr["number"]

        async def progress(message: str):
            await asyncio.to_thread(github.add_comment, repo, issue_number, f"🏗️ **개발 뼈대**: {message}")

        await progress(f"PR #{pr_number}의 CI를 기다리고 있어요(리뷰는 기다리지 않아요). 실패하면 개발 에이전트가 고쳐요.")
        # 서버가 정해진 방식으로 만든 뼈대라 CodeRabbit 리뷰는 기다리지 않고 CI만 본다
        fixer = self.tracked_fixer(repo, issue_number, self.get_agent(Stage.DEVELOPMENT).fix_pull_request)
        result = await DeliveryPipeline(github, fixer, progress, None, use_review=False).run(repo, issue_number, pr_number, branch)
        if not result.merged:
            raise RuntimeError(f"개발 뼈대 PR #{pr_number}을 병합하지 못했어요: {result.message}")
        await self._say(repo, issue_number, SCAFFOLD_DONE, f"PR #{pr_number}을 병합했어요. {result.message}")

    async def _commit_design_doc(self, repo: str, form: ProjectForm) -> str:
        """디자이너가 쓴 DESIGN.md를 PR로 올려 바로 병합한다 (문서라 리뷰를 기다리지 않는다). 이미 있으면 그대로 쓴다"""
        import designer

        github = self.github
        if (await asyncio.to_thread(github.read_file, repo, designer.DESIGN_PATH)).strip():
            return f"저장소에 `{designer.DESIGN_PATH}`가 이미 있어 그대로 써요."
        content = None
        if await asyncio.to_thread(agent_runner.enabled, "designer"):
            content = await asyncio.to_thread(designer.write_design_doc, repo, form.design_refs)
        if not content:
            # 디자이너를 못 돌리면 막지 않는다: ROADMAP 첫 작업(디자인 기준)에서 개발자가 정한다
            return "디자이너를 실행하지 못해 디자인 기준은 첫 작업에서 정해요."
        base = await asyncio.to_thread(github.default_branch, repo)
        branch = f"docs/design-{int(time.time())}"
        await asyncio.to_thread(github.create_branch, repo, base, branch)
        await asyncio.to_thread(github.put_file, repo, designer.DESIGN_PATH, content, "docs: 디자인 기준(DESIGN.md) 추가", branch)
        pr = await asyncio.to_thread(
            github.create_pr, repo, "docs: 디자인 기준(DESIGN.md) 추가",
            "디자이너 에이전트가 디자인 레퍼런스를 브라우저로 열어 보고 쓴 디자인 기준입니다.", branch, base,
        )
        merged = await asyncio.to_thread(github.squash_merge_pr, repo, pr["number"])
        if not merged.get("merged"):
            raise RuntimeError(f"디자인 기준 PR #{pr['number']}을 병합하지 못했어요: {merged.get('message')}")
        return f"디자인 레퍼런스를 직접 보고 `{designer.DESIGN_PATH}`를 써서 PR #{pr['number']}로 병합했어요."

    async def _create_plan_items(self, repo: str, issue_number: int):
        """ROADMAP을 작업 이슈로 쪼개고 첫 작업을 시작한 뒤, 계획 이슈를 닫는다"""
        roadmap = await asyncio.to_thread(self.github.read_file, repo, "docs/ROADMAP.md")
        items = plan_items(roadmap)
        created = []
        for order, (title, desc) in enumerate(items, 1):
            # 보이는 내용은 작업과 순서 한 줄만. 개발 에이전트에게 주는 지시는 숨은 표식에 둔다 (모델은 본문 전체를 읽는다)
            body = (
                f"<!-- plan-item: parent={issue_number} order={order} -->\n"
                "<!-- 끝나면 docs/ROADMAP.md에서 이 작업의 상태를 완료로 바꾼다 -->\n"
                f"{desc}\n\n#{issue_number} 계획의 {order}번째 작업"
            )
            issue = await asyncio.to_thread(self.github.create_issue, repo, title, body, ["priority/보통", "stage/pending"])
            created.append(issue["number"])
        listing = "\n".join(f"{n}. #{num}" for n, num in enumerate(created, 1)) or "(ROADMAP에서 남은 작업을 찾지 못했어요)"
        await self._close_without_qa(
            repo, issue_number, PLAN_DONE,
            f"`docs/ROADMAP.md`에서 작업 {len(created)}개를 이슈로 만들었어요. 한 번에 하나씩 차례로 진행하고 있어요.\n\n{listing}",
        )
        if created:
            await self.process_stage("pending", created[0], repo)

    async def start_next_plan_item(self, repo: str, closed_body: Optional[str]):
        """작업 이슈 하나가 끝나면 같은 계획의 다음 차례를 시작한다 (미리 기획을 마쳤으면 지금 단계부터 이어 간다)"""
        item = item_of(closed_body)
        if not item:
            return
        opened = await asyncio.to_thread(self.github.get_issues, repo, "open")
        # 방금 닫은 이슈가 목록에 잠깐 남아 있을 수 있어(GitHub 목록 지연) 끝난 작업보다 뒤 차례만 고른다
        same = sorted(
            ((it[1], i) for i in opened if (it := item_of(i.get("body"))) and it[0] == item[0] and it[1] > item[1]),
            key=lambda pair: pair[0],
        )
        if same and not self._is_active(repo, same[0][1]["number"]):
            nxt = same[0][1]
            await self.process_stage(_stage_label(nxt) or "pending", nxt["number"], repo)
        elif not same:
            # 마지막 작업이 끝났다: 화면 전체를 한 번 검수한다 (작업마다 하던 검수를 모았다)
            await self._final_review(repo, item[0])

    async def _final_review(self, repo: str, parent: int):
        """ROADMAP이 끝난 뒤 디자이너가 화면 전체를 한 번 검수하고, 고칠 점이 있으면 반영 작업 하나를 바로 개발로 보낸다(한 번만)"""
        import designer

        marker = f"<!-- final-review: parent={parent} -->"
        issues = await asyncio.to_thread(self.github.get_issues, repo, "all")
        if any(marker in (i.get("body") or "") for i in issues) or not await asyncio.to_thread(agent_runner.enabled, "designer"):
            return
        try:
            passed, result = await asyncio.to_thread(designer.final_review, repo)
        except Exception as e:
            logger.warning(f"마지막 디자인 검수를 하지 못했어요 ({repo}): {e}")
            return
        if passed:
            await asyncio.to_thread(self.github.add_comment, repo, parent, f"## 🔍 마지막 디자인 검수: 통과\n\n{result}")
            return
        if not result:
            # 결과가 없으면 통과로 적지 않는다: 앱이 뜨지 않았거나 검수가 끝까지 못 간 것이라 대표가 화면을 직접 봐야 한다
            logger.warning(f"마지막 디자인 검수 결과를 얻지 못했어요 ({repo})")
            await asyncio.to_thread(
                self.github.add_comment, repo, parent,
                "## 🔍 마지막 디자인 검수: 결과 없음\n\n두 번 시도했지만 검수 결과를 얻지 못했어요. "
                "앱이 뜨지 않았거나(환경변수·빌드 오류) 검수가 끝까지 가지 못했을 수 있어요. 화면을 직접 확인해 주세요.",
            )
            return
        body = f"{marker}\n마지막 디자인 검수에서 나온 고칠 점을 반영합니다.\n\n{result}"
        issue = await asyncio.to_thread(
            self.github.create_issue, repo, "디자인 검수 반영: 화면 전체", body, ["priority/보통", "stage/development"],
        )
        await self.process_stage("development", issue["number"], repo)

    async def prepare_next_plan_item(self, repo: str, current_body: Optional[str]):
        """앞 작업이 PR 감시(CI·리뷰 대기)에 들어가면, 다음 작업 하나의 대기 검토·기획·디자인을 미리 시작한다.
        코드는 건드리지 않는 단계라 겹쳐도 충돌하지 않는다. 개발은 차례가 와야 시작한다(_advance가 막는다)"""
        item = item_of(current_body)
        if not item:
            return
        opened = await asyncio.to_thread(self.github.get_issues, repo, "open")
        later = sorted(
            ((it[1], i) for i in opened if (it := item_of(i.get("body"))) and it[0] == item[0] and it[1] > item[1]),
            key=lambda pair: pair[0],
        )
        if not later:
            return
        nxt = later[0][1]
        if (_stage_label(nxt) or "pending") == "pending" and not self._is_active(repo, nxt["number"]):
            await self.process_stage("pending", nxt["number"], repo)

    async def is_plan_item_turn(self, repo: str, body: Optional[str]) -> bool:
        """작업 이슈가 지금 차례인지 (같은 계획에서 앞 차례가 열려 있지 않음). 작업 이슈가 아니면 항상 True"""
        item = item_of(body)
        if not item:
            return True
        opened = await asyncio.to_thread(self.github.get_issues, repo, "open")
        earlier = [i for i in opened if (it := item_of(i.get("body"))) and it[0] == item[0] and it[1] < item[1]]
        for issue in earlier:
            # 목록에는 방금 닫힌 이슈가 잠깐 남을 수 있어, 이슈 하나를 다시 조회해 정말 열려 있는지 본다
            fresh = await asyncio.to_thread(self.github.get_issue, repo, issue["number"])
            if fresh.get("state", "open") == "open":
                return False
        return True


async def commit_base_docs(github: Any, repo: str, form: ProjectForm) -> str:
    """기본 문서 5종을 한 PR로 올려 바로 병합한다 (서버가 만든 문서라 리뷰를 기다리지 않는다)"""
    import project_docs

    # 이미 기본 문서가 있으면(옛 흐름이나 사람이 만든 저장소) 덮어쓰지 않는다. CHANGELOG로 알아본다
    if (await asyncio.to_thread(github.read_file, repo, "CHANGELOG.md")).strip():
        return "저장소에 기본 문서(CHANGELOG.md)가 이미 있어 그대로 써요."
    package_json = await asyncio.to_thread(github.read_file, repo, "package.json")
    files = project_docs.base_docs(repo, form, package_json)
    base = await asyncio.to_thread(github.default_branch, repo)
    branch = f"docs/base-docs-{int(time.time())}"
    await asyncio.to_thread(github.create_branch, repo, base, branch)
    for path, content in files.items():
        await asyncio.to_thread(github.put_file, repo, path, content, f"docs: 기본 문서 {path}", branch)
    pr = await asyncio.to_thread(
        github.create_pr, repo, "docs: 기본 문서 (README·CHANGELOG·CLAUDE·DEVELOPMENT·DEPLOYMENT)",
        "양식과 package.json으로 서버가 만든 기본 문서입니다(v0.1.0).", branch, base,
    )
    merged = await asyncio.to_thread(github.squash_merge_pr, repo, pr["number"])
    if not merged.get("merged"):
        raise RuntimeError(f"기본 문서 PR #{pr['number']}을 병합하지 못했어요: {merged.get('message')}")
    return f"기본 문서 {len(files)}종({', '.join(files)})을 PR #{pr['number']}로 올려 병합했어요."


async def commit_agents_md(github: Any, repo: str, form: ProjectForm) -> str:
    """양식으로 만든 AGENTS.md를 PR로 올려 병합한다. 이미 있으면 덮어쓰지 않는다 (결과 안내 문구 반환)"""
    if (await asyncio.to_thread(github.get_agents_md, repo)).strip():
        return "저장소에 있던 `AGENTS.md`를 그대로 써요(양식 내용으로 덮어쓰지 않음)."
    content = render_agents_md(repo, form)
    if not content:
        raise RuntimeError("templates/AGENTS.md 틀을 읽지 못했어요")
    base = await asyncio.to_thread(github.default_branch, repo)
    # 다시 시도해도 이름이 겹치지 않도록 시각을 붙인다
    branch = f"chore/agents-md-{int(time.time())}"
    await asyncio.to_thread(github.create_branch, repo, base, branch)
    await asyncio.to_thread(github.put_file, repo, "AGENTS.md", content, "docs: 새 프로젝트 양식으로 AGENTS.md 추가", branch)
    pr = await asyncio.to_thread(
        github.create_pr, repo, "docs: 새 프로젝트 양식으로 AGENTS.md 추가",
        "대시보드의 새 프로젝트 양식(기술 스택, 서비스 개요, 주요 기능, 디자인 레퍼런스)으로 만든 에이전트 규칙입니다.", branch, base
    )
    merged = await asyncio.to_thread(github.squash_merge_pr, repo, pr["number"])
    if not merged.get("merged"):
        raise RuntimeError(f"AGENTS.md PR #{pr['number']}을 병합하지 못했어요: {merged.get('message')}")
    return f"양식으로 만든 `AGENTS.md`를 PR #{pr['number']}로 올려 병합했어요."
