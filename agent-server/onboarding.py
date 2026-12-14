"""
새 프로젝트 온보딩: 저장소에 AGENTS.md만 올리면 이슈 3개를 순서대로 만들어 문서 체계를 갖춘다.
  1. AGENTS.md를 읽고 질문 → 답변을 AGENTS.md "문답 기록"에 반영
  2. 문답을 바탕으로 docs/ROADMAP.md(WBS) 작성
  3. CHANGELOG/CLAUDE/DEPLOYMENT/DEVELOPMENT/README를 v0.1.0 기준으로 생성
틀 문서는 이 저장소의 templates/ 폴더(TEMPLATES_DIR로 바꿀 수 있음)에서 읽어 에이전트에게 전달한다.
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Optional

# 이슈 본문 맨 위에 넣는 표식: 몇 번째 온보딩 이슈인지, 끝난 뒤 이어서 시작할 첫 이슈(parent)가 몇 번인지 서버가 알아보는 데 쓴다
MARKER_RE = re.compile(r"<!--\s*onboarding:(\d)(?:\s+parent:(\d+))?\s*-->")
LAST_STEP = 3

# 질문 코멘트의 머리말: 몇 차례 질문했는지 세는 데 쓴다
QUESTION_HEADER = "## ❓ 온보딩 질문"
# 대표 답변은 '대기' 사유 코멘트로 남는다 (main._respond_qa가 쓰는 머리말)
ANSWER_HEADER = "## ↩️ 대기로 이동"
QNA_SECTION = "## 문답 기록"
MAX_QUESTION_ROUNDS = 3

# 3번 이슈가 만들 문서: 틀 이름 → 저장소 안 경로 (DEPLOYMENT·DEVELOPMENT는 docs/로 옮긴다)
DOC_PATHS: Dict[str, str] = {
    "CHANGELOG.md": "CHANGELOG.md",
    "CLAUDE.md": "CLAUDE.md",
    "DEPLOYMENT.md": "docs/DEPLOYMENT.md",
    "DEVELOPMENT.md": "docs/DEVELOPMENT.md",
    "README.md": "README.md",
}
# CLAUDE.md는 AGENTS.md를 불러오는 한 줄로 고정하고 이후 고치지 않는다
CLAUDE_MD = "@AGENTS.md\n"

_TITLES = {
    1: "[온보딩 1/3] AGENTS.md 숙지와 문답",
    2: "[온보딩 2/3] 전체 WBS를 docs/ROADMAP.md로 작성",
    3: "[온보딩 3/3] 기본 문서 5종을 v0.1.0 기준으로 생성",
}

_BODIES = {
    1: (
        "저장소 루트의 `AGENTS.md`를 정독하고, 이 프로젝트에 대해 궁금한 것이 있으면 질문하세요.\n\n"
        "- 질문은 이 이슈의 코멘트로 올라오고 카드는 QA 대기로 갑니다.\n"
        "- 대표는 QA 대기 패널의 답변 칸에 답을 적고 **대기**를 누르세요. 더 물을 것이 없으면 자동으로 정리합니다.\n"
        "- 모든 문답은 `AGENTS.md`의 `## 문답 기록`에 추가합니다 (기존 내용은 고치지 않습니다).\n"
        "- 문답 기록 PR이 병합되면 QA 확인 없이 자동으로 종료되고 다음 온보딩으로 넘어갑니다."
    ),
    2: (
        "`AGENTS.md`(문답 기록 포함)를 바탕으로 프로젝트 전체 WBS를 만들어 `docs/ROADMAP.md`로 저장합니다.\n\n"
        "- 틀은 `templates/ROADMAP.md`를 그대로 따릅니다 (아래 첨부).\n"
        "- 이 문서는 작업이 진행될 때 계속 업데이트합니다.\n"
        "- PR이 병합되면 QA 확인 없이 자동으로 종료되고 다음 온보딩으로 넘어갑니다."
    ),
    3: (
        "`CHANGELOG.md`, `CLAUDE.md`, `docs/DEPLOYMENT.md`, `docs/DEVELOPMENT.md`, `README.md`를 `v0.1.0` 기준으로 생성합니다.\n\n"
        "- 틀은 아래 첨부 문서를 그대로 따르고, 내용만 이 프로젝트에 맞게 채웁니다.\n"
        "- `CLAUDE.md`는 `@AGENTS.md` 한 줄로 고정하고 이후 고치지 않습니다.\n"
        "- `DEPLOYMENT.md`, `DEVELOPMENT.md`는 `docs/`에 둡니다. 경로가 바뀌므로 `README.md`의 링크도 맞춥니다.\n"
        "- PR이 병합되면 QA 확인 없이 자동으로 종료됩니다."
    ),
}


def issue_spec(step: int, parent: int = 0) -> Dict[str, str]:
    """온보딩 n번 이슈의 제목과 본문 (본문 맨 위에 표식 포함). parent는 온보딩이 끝나면 시작할 첫 이슈 번호"""
    marker = f"<!-- onboarding:{step} parent:{parent} -->" if parent else f"<!-- onboarding:{step} -->"
    note = f"\n\n온보딩 {LAST_STEP}단계가 모두 끝나면 #{parent}을(를) 자동으로 시작합니다." if parent else ""
    return {"title": _TITLES[step], "body": f"{marker}\n{_BODIES[step]}{note}"}


def parent_of(body: Optional[str]) -> int:
    """온보딩이 끝나면 이어서 시작할 첫 이슈 번호 (없으면 0)"""
    m = MARKER_RE.search(body or "")
    return int(m.group(2)) if m and m.group(2) else 0


def step_of(body: Optional[str]) -> int:
    """이슈 본문이 온보딩 이슈면 단계 번호(1~3), 아니면 0"""
    m = MARKER_RE.search(body or "")
    return int(m.group(1)) if m else 0


def next_step(body: Optional[str]) -> int:
    """이 온보딩 이슈가 끝난 뒤 이어서 만들 단계 번호 (없으면 0)"""
    step = step_of(body)
    return step + 1 if 0 < step < LAST_STEP else 0


def templates_dir() -> Path:
    return Path(os.getenv("TEMPLATES_DIR") or Path(__file__).resolve().parent.parent / "templates")


def read_template(name: str) -> str:
    """틀 문서 하나를 읽는다 (없으면 빈 문자열)"""
    try:
        return (templates_dir() / name).read_text(encoding="utf-8")
    except OSError:
        return ""


def templates_text(step: int) -> str:
    """2·3번 이슈에서 개발 에이전트에게 보여 줄 틀 문서 모음"""
    names: List[str] = ["ROADMAP.md"] if step == 2 else [n for n in DOC_PATHS if n != "CLAUDE.md"]
    parts = []
    for name in names:
        text = read_template(name)
        if text:
            parts.append(f"=== 틀: templates/{name} ===\n{text}\n=== 틀 끝 ===")
    return "\n\n".join(parts)


def count_question_rounds(comments: List[Dict[str, str]]) -> int:
    """지금까지 질문한 차수"""
    return sum(1 for c in comments if (c.get("body") or "").startswith(QUESTION_HEADER))


def build_qna_record(comments: List[Dict[str, str]]) -> str:
    """이슈 코멘트에서 질문과 대표 답변을 모아 AGENTS.md에 덧붙일 문답 기록을 만든다 (모델 없이 그대로 옮긴다)"""
    lines: List[str] = []
    for c in comments:
        body = (c.get("body") or "").strip()
        if body.startswith(QUESTION_HEADER):
            lines.append("**질문**\n" + body[len(QUESTION_HEADER):].strip())
        elif body.startswith(ANSWER_HEADER) and "**사유:**" in body:
            lines.append("**답변**\n" + body.split("**사유:**", 1)[1].strip())
    return "\n\n".join(lines)


def append_qna(agents_md: str, record: str, date: str) -> str:
    """AGENTS.md 맨 끝 `## 문답 기록`에 이번 문답을 덧붙인다 (기존 내용은 그대로, 섹션이 없으면 만든다)"""
    base = agents_md.rstrip("\n")
    if QNA_SECTION not in base:
        base += f"\n\n{QNA_SECTION}\n"
    return f"{base}\n\n### {date}\n\n{record}\n"
