"""
디자이너(gemma): 브라우저로 디자인 레퍼런스와 완성 화면을 직접 열어 보고 판단한다 (docs/REDESIGN.md)

qwen은 이미지를 못 보므로, 눈이 필요한 일만 gemma가 맡는다.
  1. 프로젝트 준비: 레퍼런스를 캡처해 보고 docs/DESIGN.md를 쓴다
  2. 화면 작업 전: DESIGN.md와 레퍼런스를 보고 그 화면의 디자인 지시(brief)를 쓴다
  3. 화면 작업 뒤: 완성 화면을 띄워 캡처하고 DESIGN.md와 비교해 검수한다
모델이 파일을 안 쓰고 답변으로만 결과를 내도 agent_runner가 마지막 답변을 결과로 받는다.
"""

import os
import re
import subprocess
import threading
from pathlib import Path
from typing import List, Optional, Tuple

import agent_runner
import local_check
from agents.base import BaseAgent
from logger import get_logger
from workspace import WorkspaceManager

logger = get_logger("designer")

DESIGN_PATH = "docs/DESIGN.md"
# 검수 결과 첫 줄 표식 (서버가 통과·수정 필요를 읽는다)
PASS, FAIL = "판정: 통과", "판정: 수정 필요"

# 모든 지시 맨 앞·맨 끝에 둔다 (gemma가 한국어 지시에도 영어로 답한 적이 있다)
_KOREAN = "중요: 모든 글은 한국어로 씁니다. 영어 문장으로 쓰지 마세요(색 값·코드·고유명사만 원문)."
# 실험에서 gemma가 상대 경로로 캡처를 못 찾았다 → 절대 경로를 알려 준다
_CAPTURE_STEPS = (
    "브라우저 도구로 직접 보세요. 순서:\n"
    "1. browser_resize로 창을 1440x900으로 맞춥니다.\n"
    "2. browser_navigate로 주소를 엽니다.\n"
    "3. browser_take_screenshot으로 찍고, 저장된 이미지(/task/shots/ 아래 절대 경로)를 Read로 열어 직접 봅니다.\n"
    "4. browser_resize로 390x844(모바일)로 바꿔 다시 찍어 봅니다."
)


def model() -> str:
    return BaseAgent.resolve_model("PLANNING_MODEL")


def design_doc_task(refs: List[str]) -> str:
    """프로젝트 준비: 레퍼런스를 보고 DESIGN.md를 쓰게 하는 지시"""
    ref_lines = "\n".join(f"- {r}" for r in refs) or "- (레퍼런스 없음: AGENTS.md의 서비스 성격에 맞게 정한다)"
    return "\n\n".join([
        _KOREAN,
        "당신은 이 프로젝트의 UI/UX 디자이너입니다. 먼저 AGENTS.md를 읽어 서비스와 기능을 파악하세요.",
        f"디자인 레퍼런스:\n{ref_lines}",
        _CAPTURE_STEPS if refs else "",
        f"본 것을 바탕으로 `{DESIGN_PATH}`를 작성하세요(파일 쓰기 도구로 저장). 절: 분위기, 색(16진수 값과 용도), "
        "글꼴과 크기 단계, 간격 단계, 레이아웃 구조, 주요 컴포넌트 모양(버튼·입력·카드·내비게이션), 모션, 접근성(대비 4.5:1 이상, 초점 표시).",
        "레퍼런스를 베끼지 말고 이 프로젝트에 맞게 옮기세요. 코드는 고치지 말고, git commit과 push는 하지 마세요.",
        "끝나면 마지막 답변으로 DESIGN.md 전체 내용을 그대로 출력하세요.",
        _KOREAN,
    ])


def brief_task(title: str, body: str) -> str:
    """화면 작업 전: 그 화면의 디자인 지시를 쓰게 하는 지시 (코드는 개발자가 쓴다)"""
    return "\n\n".join([
        _KOREAN,
        # 레퍼런스는 DESIGN.md를 쓸 때 이미 봤다. 여기서 브라우저를 주면 없는 앱 주소를 열다 막혔다(리허설)
        "당신은 이 프로젝트의 UI/UX 디자이너입니다. AGENTS.md와 `docs/DESIGN.md`를 읽으세요. "
        "이번 지시에는 브라우저를 쓰지 않습니다(레퍼런스는 DESIGN.md에 정리돼 있고, 화면은 개발 뒤 검수에서 봅니다).",
        f"이번 작업: {title}\n{body}",
        "개발자가 그대로 구현할 수 있게 이 화면의 디자인 지시를 쓰세요: 화면 구조(영역 순서), 쓸 컴포넌트, "
        "DESIGN.md의 어떤 색·글꼴·간격 토큰을 쓰는지, 상태(로딩·빈 데이터·오류), 모바일 배치, 접근성 주의점.",
        "파일은 고치지 마세요. 결과는 `/task/result.md`에 저장하고 마지막 답변으로도 그대로 출력하세요.",
        _KOREAN,
    ])


def review_task(title: str, pm: str) -> str:
    """화면 작업 뒤: 앱을 띄워 완성 화면을 캡처하고 DESIGN.md와 비교 검수하게 하는 지시"""
    return "\n\n".join([
        _KOREAN,
        "당신은 이 프로젝트의 UI/UX 디자이너이고, 방금 개발된 화면을 검수합니다. 먼저 `docs/DESIGN.md`를 읽으세요.",
        # 의존성은 이미 설치돼 있다. 개발 서버는 백그라운드로 띄워야 다음 도구를 쓸 수 있다
        f"검수할 작업: {title}\n"
        # 개발 서버는 실행기가 미리 띄워 둔다(`{pm} run dev`, 기록은 /tmp/dev.log)
        f"앱은 이미 개발 서버(`{pm} run dev`)로 켜져 있습니다. `cat /tmp/dev.log`로 주소(localhost 포트)를 확인하고, "
        "이 작업이 만든 화면의 경로로 들어가세요. 서버를 다시 켜지 말고, 명령을 백그라운드(&)로 실행하지 마세요"
        "(백그라운드 작업이 남으면 끝나지 않습니다).\n"
        + _CAPTURE_STEPS,
        "DESIGN.md와 비교해 색·글꼴·간격·레이아웃·컴포넌트 모양·모바일 배치·대비를 보세요. 깨진 화면, 빈 화면, 겹침도 봅니다.",
        # 리허설에서 다음 작업(목록 표시)에 들어갈 기능이 없다고 지적했다. 범위 밖 지적은 개발자가 엉뚱한 일을 하게 만든다
        "이 작업 범위만 봅니다. `docs/ROADMAP.md`에서 뒤 작업으로 남은 기능이 아직 없는 것은 지적하지 마세요.",
        f"결과 첫 줄은 `{PASS}` 또는 `{FAIL}` 중 하나로 쓰고, 수정 필요면 고칠 점을 구체적으로(어느 부분, 지금 모습, 바라는 모습) 적으세요. "
        "작은 취향 차이는 통과로 봅니다. 파일은 고치지 마세요. 결과는 `/task/result.md`에 저장하고 마지막 답변으로도 출력하세요.",
        _KOREAN,
    ])


def verdict(result: str) -> Tuple[bool, str]:
    """검수 결과 (통과 여부, 고칠 점). 판정 표식이 없으면 통과로 본다 (검수 실패로 작업을 막지 않는다)"""
    return (FAIL not in result[:200], result.strip())


# 디자이너 전용 클론 (개발자의 작업 폴더와 따로 둔다: 다음 작업 지시를 미리 쓰는 동안 앞 작업의 PR 수정이 돌 수 있다)
_workspace = WorkspaceManager(root=os.getenv("DESIGNER_WORKSPACE_ROOT") or str(WorkspaceManager().root.parent / "workspaces-designer"))
# 디자이너 실행은 한 번에 하나 (같은 클론을 쓰고, LM Studio도 한 번에 하나를 처리한다)
_lock = threading.Lock()


def _reset(repo_path: Path) -> None:
    """디자이너가 남긴 변경을 지운다 (결과는 이미 읽었고, 커밋은 서버가 API로 한다)"""
    subprocess.run(["git", "checkout", "-f", "--", "."], cwd=repo_path, capture_output=True)
    subprocess.run(["git", "clean", "-fdq"], cwd=repo_path, capture_output=True)


def _run(repo: str, task: str, branch: str = "", role: str = "designer") -> agent_runner.RunResult:
    """디자이너 클론을 기본 브랜치(또는 검수할 PR 브랜치) 최신으로 맞추고 OpenCode로 돌린다"""
    owner, name = repo.split("/", 1)
    with _lock:
        path = _workspace.ensure_repo(owner, name, os.getenv("GITHUB_TOKEN", ""))
        _reset(path)
        try:
            if branch:
                _workspace.checkout_remote_branch(path, branch)
            result = agent_runner.run(path, task, model(), role=role)
            doc = path / DESIGN_PATH
            # DESIGN.md를 파일로 썼으면 그 내용을 결과로 쓴다 (지우기 전에 읽는다)
            if DESIGN_PATH in result.changed and doc.is_file():
                result.result = doc.read_text(encoding="utf-8")
            return result
        finally:
            _reset(path)


# 도구를 실제로 부르지 않고 호출을 글로 흉내 낸 흔적 (CineHouse 재생성 때 이 글이 그대로 DESIGN.md가 됐다)
_FAKE_TOOL = re.compile(r"<(?:playwright_browser_\w+|read|write|edit|bash|thought|system-update)\b", re.I)


def usable(text: str) -> bool:
    """디자이너 결과로 쓸 수 있는 글인지: 도구 호출 흉내가 없고 마크다운 제목이 있다"""
    return bool(text) and not _FAKE_TOOL.search(text) and bool(re.search(r"^#{1,3} ", text, re.M))


def write_design_doc(repo: str, refs: List[str]) -> Optional[str]:
    """레퍼런스를 보고 DESIGN.md 내용을 만든다 (파일로 못 쓰면 마지막 답변). 쓸 수 없는 결과면 한 번 다시 하고, 그래도 안 되면 None"""
    for attempt in range(2):
        content = _run(repo, design_doc_task(refs)).result.strip()
        # 너무 짧거나 도구 호출을 흉내 낸 글은 디자인 문서가 아니다
        if len(content) >= 300 and usable(content):
            return content + "\n"
        logger.warning(f"디자인 기준 결과를 쓸 수 없어 다시 합니다({attempt + 1}/2)")
    return None


def write_brief(repo: str, title: str, body: str) -> str:
    """화면 작업의 디자인 지시 (못 쓰거나 쓸 수 없는 결과면 빈 문자열: 옛 방식으로 진행한다)"""
    brief = _run(repo, brief_task(title, body)).result.strip()
    return brief if usable(brief) else ""


def final_review(repo: str) -> Tuple[bool, str]:
    """ROADMAP 작업이 다 끝난 뒤 기본 브랜치의 화면 전체를 한 번 검수한다 (작업마다 검수하면 모델 교체와 수정으로 작업당 20분 넘게 더 들었다)"""
    owner, name = repo.split("/", 1)
    with _lock:
        pm = local_check.package_manager(_workspace.ensure_repo(owner, name, os.getenv("GITHUB_TOKEN", "")))
    title = "화면 전체 (ROADMAP의 모든 화면 작업이 끝난 상태)"
    for attempt in range(2):
        result = _run(repo, review_task(title, pm), role="reviewer").result
        result = "" if _FAKE_TOOL.search(result) else result.strip()
        if result:
            return verdict(result)
        logger.warning(f"마지막 디자인 검수 결과가 없어 다시 합니다({attempt + 1}/2)")
    # 작업별 검수와 달리 마지막 검수는 결과가 없으면 통과가 아니다 (CineHouse: 오류 화면만 보고 결과 없이 끝나 '통과'로 기록됨)
    return (False, "")


def review(repo: str, branch: str, title: str, pm: str) -> Tuple[bool, str]:
    """PR 브랜치의 완성 화면 검수 (통과 여부, 결과 글). 결과가 없으면 통과로 본다"""
    result = _run(repo, review_task(title, pm), branch, role="reviewer").result
    # 판정 줄은 제목이 아니어도 되므로 도구 호출 흉내만 거른다 (쓸 수 없으면 검수 없음 = 통과)
    return verdict("" if _FAKE_TOOL.search(result) else result)
