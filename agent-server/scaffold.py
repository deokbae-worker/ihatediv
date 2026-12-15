"""
새 프로젝트 개발 뼈대: 양식에서 고른 프레임워크로 공식 생성 도구를 서버가 직접 실행해 만든다 (모델에게 맡기지 않는다)

- React·Vue: create-vite (react-ts, vue-ts 템플릿)
- Next.js: create-next-app (App Router, TypeScript, ESLint, src/)
그 뒤 고른 패키지 매니저로 설치해 잠금 파일을 만들고, 있는 스크립트만 도는 CI와 dependabot.yml(주 버전 제외)을 넣는다.
나머지 스택(상태 관리, 테스트 도구 등)은 ROADMAP 첫 작업에서 개발 에이전트가 붙인다.
"""

import glob
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from logger import get_logger
from project_setup import ProjectForm

logger = get_logger("scaffold")

# 생성 도구 실행·설치 제한 시간(초)
COMMAND_TIMEOUT = int(os.getenv("SCAFFOLD_TIMEOUT_SECONDS", "600"))
# 생성 결과에서 옮기지 않을 것: git 기록·설치물, 그리고 우리 양식으로 따로 만드는 AGENTS.md·CLAUDE.md(create-next-app이 자체 AGENTS.md를 만든다)
SKIP = {".git", "node_modules", "AGENTS.md", "CLAUDE.md"}


def framework_of(form: ProjectForm) -> str:
    """양식의 스택에서 프레임워크 (없으면 React)"""
    for name in ("Next.js", "Vue", "React"):
        if name in form.stack:
            return name
    return "React"


def _env() -> Dict[str, str]:
    """생성 도구가 쓸 환경: 서버가 launchd로 켜져 PATH에 node가 없을 수 있어 nvm의 node를 찾아 붙인다"""
    env = dict(os.environ)
    if not shutil.which("npm", path=env.get("PATH")):
        candidates = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin")))
        if candidates:
            env["PATH"] = f"{candidates[-1]}:{env.get('PATH', '')}"
    # 대화형 질문·텔레메트리를 끈다
    env.update({"CI": "1", "NEXT_TELEMETRY_DISABLED": "1", "npm_config_yes": "true"})
    return env


def _run(args: List[str], cwd: Path, env: Dict[str, str]) -> str:
    result = subprocess.run(args, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=COMMAND_TIMEOUT)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout)[-800:]
        raise RuntimeError(f"명령 실패 ({' '.join(args[:4])}...): {tail}")
    return result.stdout


def generator_command(form: ProjectForm, target: str) -> List[str]:
    """프레임워크별 생성 명령 (비대화형)"""
    framework = framework_of(form)
    if framework == "Next.js":
        tailwind = "--tailwind" if "Tailwind CSS" in form.stack else "--no-tailwind"
        return [
            "npx", "--yes", "create-next-app@latest", target,
            "--ts", "--eslint", "--app", "--src-dir", tailwind, "--import-alias", "@/*",
            f"--use-{form.package_manager}", "--skip-install", "--disable-git", "--yes",
        ]
    template = "vue-ts" if framework == "Vue" else "react-ts"
    return ["npm", "create", "--yes", "vite@latest", target, "--", "--template", template, "--no-interactive", "--no-immediate"]


def install_command(pm: str) -> List[str]:
    return {"npm": ["npm", "install"], "yarn": ["yarn", "install"], "pnpm": ["pnpm", "install"]}[pm]


def ci_workflow(pm: str, scripts: List[str], pnpm_version: str = "") -> str:
    """있는 스크립트만 도는 CI (설치 → lint → typecheck → test → build)"""
    run = {"npm": "npm run", "yarn": "yarn", "pnpm": "pnpm"}[pm]
    install = {"npm": "npm ci", "yarn": "yarn install --frozen-lockfile", "pnpm": "pnpm install --frozen-lockfile"}[pm]
    steps = []
    if pm == "pnpm":
        steps.append(f"      - uses: pnpm/action-setup@v4\n        with:\n          version: {pnpm_version or 'latest'}\n")
    steps.append(f"      - uses: actions/setup-node@v4\n        with:\n          node-version: 22\n          cache: {pm}\n")
    steps.append(f"      - name: 의존성 설치\n        run: {install}\n")
    names = {"lint": "린트", "typecheck": "타입 검사", "test": "테스트", "build": "빌드"}
    for script in ("lint", "typecheck", "test", "build"):
        if script in scripts:
            steps.append(f"      - name: {names[script]}\n        run: {run} {script}\n")
    return (
        "# 새 프로젝트 기본 CI (ihatediv가 만듦): 패키지에 있는 스크립트만 돌린다\n"
        "name: CI\n\n"
        "on:\n  pull_request:\n  push:\n    branches: [main]\n\n"
        "permissions:\n  contents: read\n\n"
        "concurrency:\n  group: ci-${{ github.ref }}\n  cancel-in-progress: true\n\n"
        "jobs:\n  verify:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        + "".join(steps)
    )


DEPENDABOT_YML = """# Dependabot: 의존성·GitHub Actions 업데이트 PR을 자동으로 만든다 (ihatediv가 만듦)
# 주 버전 업그레이드는 대개 코드 수정이 필요해 CI가 깨지므로 자동 PR을 만들지 않는다
version: 2
updates:
  - package-ecosystem: "npm"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
    ignore:
      - dependency-name: "*"
        update-types: ["version-update:semver-major"]
    groups:
      minor-and-patch:
        update-types: ["minor", "patch"]
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    ignore:
      - dependency-name: "*"
        update-types: ["version-update:semver-major"]
"""


# CodeRabbit 설정: 한국어로 리뷰하고, 사소한 지적을 줄이며(chill), 잠금 파일·문서는 리뷰하지 않는다 (PR 감시 시간을 줄이려고)
CODERABBIT_YML = """# CodeRabbit 리뷰 설정 (ihatediv가 만듦)
language: "ko-KR"
reviews:
  profile: chill
  path_filters:
    - "!**/package-lock.json"
    - "!**/pnpm-lock.yaml"
    - "!**/yarn.lock"
    - "!**/*.md"
"""


def build_scaffold(repo_path: Path, form: ProjectForm) -> List[str]:
    """작업 폴더(저장소 클론)에 뼈대를 만든다. 쓴 최상위 항목 목록을 돌려준다"""
    env = _env()
    with tempfile.TemporaryDirectory(prefix="ihd-scaffold-") as tmp:
        _run(generator_command(form, "app"), Path(tmp), env)
        generated = Path(tmp) / "app"
        if not (generated / "package.json").exists():
            raise RuntimeError("생성 도구가 package.json을 만들지 않았습니다")
        written = []
        for item in generated.iterdir():
            if item.name in SKIP:
                continue
            dest = repo_path / item.name
            if dest.is_dir():
                shutil.rmtree(dest)
            elif dest.exists():
                dest.unlink()
            (shutil.copytree if item.is_dir() else shutil.copy2)(item, dest)
            written.append(item.name)

    # 잠금 파일을 만든다 (CI가 고정 설치를 하도록). 설치물은 커밋하지 않는다
    _run(install_command(form.package_manager), repo_path, env)
    scripts = list(json.loads((repo_path / "package.json").read_text(encoding="utf-8")).get("scripts", {}))
    pnpm_version = _run(["pnpm", "--version"], repo_path, env).strip() if form.package_manager == "pnpm" else ""

    workflows = repo_path / ".github" / "workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    (workflows / "ci.yml").write_text(ci_workflow(form.package_manager, scripts, pnpm_version), encoding="utf-8")
    (repo_path / ".github" / "dependabot.yml").write_text(DEPENDABOT_YML, encoding="utf-8")
    (repo_path / ".coderabbit.yaml").write_text(CODERABBIT_YML, encoding="utf-8")
    gitignore = repo_path / ".gitignore"
    if "node_modules" not in (gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""):
        with open(gitignore, "a", encoding="utf-8") as f:
            f.write("\nnode_modules/\n")
    shutil.rmtree(repo_path / "node_modules", ignore_errors=True)
    return written + [".github", ".coderabbit.yaml"]


def has_scaffold(package_json: Optional[str]) -> bool:
    """기본 브랜치에 package.json이 있으면 뼈대가 이미 있는 것으로 본다"""
    return bool(package_json and package_json.strip())
