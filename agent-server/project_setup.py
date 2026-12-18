"""
새 프로젝트 양식(기술 스택·서비스 개요·주요 기능·디자인 레퍼런스)으로 그 저장소의 AGENTS.md를 만든다.
틀은 templates/AGENTS.md이며, 모델 없이 양식 값을 그대로 채운다(같은 입력이면 같은 결과).
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List

import onboarding
from workspace import commit_author

# 값 하나의 최대 길이와 목록 최대 개수 (양식은 사람이 입력하는 외부 값이므로 제한한다)
MAX_TEXT = 1000
MAX_ITEM = 200
MAX_ITEMS = 30

PACKAGE_MANAGERS = {"npm": "npm run", "pnpm": "pnpm", "yarn": "yarn"}

# 컴포저블을 쓰는 프레임워크 (나머지는 커스텀 훅)
VUE_STACK = {"Vue"}
DEPLOY_TARGETS = {"Vercel", "Netlify", "Cloudflare Pages", "GitHub Pages"}
# 양식의 백엔드 묶음 (고르면 역할이 풀스택이 되고 ROADMAP에 API·DB 작업이 들어간다)
BACKEND_STACK = {"Next.js Route Handlers", "Supabase", "PostgreSQL"}


def _clean(value: Any, limit: int) -> str:
    """한 줄 값으로 정리한다 (줄바꿈·앞뒤 공백 제거, 길이 제한)"""
    return " ".join(str(value or "").split())[:limit]


def _lines(value: Any) -> List[str]:
    """여러 줄 입력이나 목록을 항목 목록으로 바꾼다 (빈 줄 제외, 개수·길이 제한)"""
    items = value if isinstance(value, list) else str(value or "").splitlines()
    cleaned = [_clean(v, MAX_ITEM) for v in items]
    return [v for v in cleaned if v][:MAX_ITEMS]


# 키처럼 보이는 값(영문과 숫자가 섞인 20자 이상, 주소 경로의 일부가 아닌 것. `api_key=`·`?key=` 뒤의 값도 포함). 양식 값은 공개 저장소의 이슈·AGENTS.md에 들어가므로 지운다
_SECRET = re.compile(r"(?<![\w/.-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{20,}(?![\w/.-])")
SECRET_REMOVED = "[키 삭제됨]"


def _apis(value: Any) -> List[str]:
    """외부 API 칸: 이름·문서 주소만 남기고 키처럼 보이는 값은 지운다"""
    items = value if isinstance(value, list) else str(value or "").splitlines()
    # 길이를 자르기 전에 지운다 (먼저 자르면 경계에 걸린 키의 앞부분이 남는다)
    return _lines([_SECRET.sub(SECRET_REMOVED, str(v)) for v in items])


@dataclass
class ProjectForm:
    """새 프로젝트 양식 값"""
    overview: str = ""
    stack: List[str] = field(default_factory=list)
    package_manager: str = "npm"
    features: List[str] = field(default_factory=list)
    design_refs: List[str] = field(default_factory=list)
    # 쓸 외부 API(이름·문서 주소). 키는 받지 않는다: 코드는 환경변수로 읽고 실제 키는 대표가 배포처·Secrets에 넣는다
    apis: List[str] = field(default_factory=list)

    @classmethod
    def parse(cls, data: Any) -> "ProjectForm":
        """요청 본문의 project 값을 검사해 양식으로 만든다 (모르는 값은 기본값)"""
        if not isinstance(data, dict):
            data = {}
        pm = data.get("package_manager")
        stack = _lines(data.get("stack"))
        # 언어는 TypeScript로 고정한다 (양식에서 고르지 않는다). 프레임워크 바로 뒤에 넣어 역할 설명이 "React, TypeScript …" 순이 되게 한다
        if "TypeScript" not in stack:
            stack.insert(1 if stack else 0, "TypeScript")
            stack = stack[:MAX_ITEMS]
        return cls(
            overview=_clean(data.get("overview"), MAX_TEXT),
            stack=stack,
            package_manager=pm if pm in PACKAGE_MANAGERS else "npm",
            features=_lines(data.get("features")),
            design_refs=_lines(data.get("design_refs")),
            apis=_apis(data.get("apis")),
        )


def _bullets(items: List[str], empty: str) -> str:
    """5절 하위 목록 (비어 있으면 작업하면서 정한다는 안내)"""
    return "\n".join(f"  - {i}" for i in items) if items else f"  - {empty}"


def _test_commands(form: ProjectForm) -> str:
    """패키지 매니저와 고른 도구에 맞는 검사 명령"""
    run = PACKAGE_MANAGERS[form.package_manager]
    rows = [("린트", f"{run} lint")]
    if "TypeScript" in form.stack:
        rows.append(("타입 체크", f"{run} typecheck"))
    if "Vitest" in form.stack:
        rows.append(("단위 테스트", f"{run} test"))
    if "Playwright" in form.stack:
        rows.append(("E2E 테스트", f"{run} test:e2e"))
    rows.append(("프로덕션 빌드", f"{run} build"))
    return "\n".join(f"  - **{name}**: `{cmd}`" for name, cmd in rows)


def render_agents_md(repo: str, form: ProjectForm) -> str:
    """양식 값으로 AGENTS.md를 만든다 (틀이 없으면 빈 문자열)"""
    template = onboarding.read_template("AGENTS.md")
    if not template:
        return ""

    stack = form.stack
    deploy = [s for s in stack if s in DEPLOY_TARGETS]
    tools = [s for s in stack if s in {"Vitest", "Playwright"}]
    backend = [s for s in stack if s in BACKEND_STACK]
    main_stack = [s for s in stack if s not in DEPLOY_TARGETS and s not in BACKEND_STACK and s not in {"Vitest", "Playwright"}]

    values: Dict[str, str] = {
        # 백엔드를 골랐으면 서버·DB까지 맡는 풀스택, 아니면 프론트엔드 개발자
        "ROLE": "풀스택 개발자" if backend else "프론트엔드 개발자",
        "ROLE_STACK": ", ".join(main_stack[:4]) or "웹 프론트엔드",
        "GIT_NAME": commit_author()[0],
        "GIT_EMAIL": commit_author()[1],
        "REPO": repo,
        "STACK": ", ".join(main_stack) or "작업하면서 정합니다",
        # 백엔드가 없으면 서버가 필요한 기능을 목 데이터로 만든다고 분명히 적는다 (ROADMAP이 이 줄을 보고 작업을 나눈다)
        "BACKEND": ", ".join(backend) or "없음 (서버가 필요한 기능은 목 데이터로 만듭니다)",
        "PACKAGE_MANAGER": form.package_manager,
        # 린트·포맷은 어느 스택이든 두고, 고른 테스트 도구를 덧붙인다
        "QUALITY_TOOLS": ", ".join([*tools, "ESLint", "Prettier"]),
        "TYPE_RULE": (
            "모든 코드는 엄격한 TypeScript 타입을 명시하며, **`any` 타입 사용을 절대 금지**합니다."
            if "TypeScript" in stack else "함수 입력·출력의 형태를 JSDoc 등으로 분명히 적습니다."
        ),
        "REUSE_UNIT": "커스텀 컴포저블(`composables/`)" if any(s in VUE_STACK for s in stack) else "커스텀 훅(`hooks/`)",
        "OVERVIEW": form.overview or "작업하면서 정합니다",
        "FEATURES": _bullets(form.features, "작업하면서 정합니다"),
        "DESIGN_REFS": _bullets(form.design_refs, "없음"),
        "APIS": _bullets(form.apis, "없음"),
        "DEPLOY": ", ".join(deploy) or "미정",
        "TEST_COMMANDS": _test_commands(form),
    }
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template
