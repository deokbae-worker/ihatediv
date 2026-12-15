"""
푸시 전 검사: CI와 같은 순서(설치 → lint → typecheck → test → build)를 Docker 컨테이너 안에서 먼저 돌린다.

모델이 쓴 코드를 실행하는 일이라 맥에서 직접 돌리지 않는다. 작업 폴더는 읽기 전용으로만 넘기고
컨테이너 안에 복사해서 쓰므로, 모델 코드가 맥의 파일을 바꿀 수 없다. 의존성 내려받기 캐시는 Docker 볼륨에 둔다.
Docker가 없거나 LOCAL_CHECK=0이면 건너뛴다(그때는 지금처럼 CI가 확인한다).
"""

import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import List, Tuple

from logger import get_logger

logger = get_logger("local_check")

# CI(scaffold.ci_workflow)와 같은 Node 버전
IMAGE = os.getenv("LOCAL_CHECK_IMAGE", "node:22-bookworm")
TIMEOUT_SECONDS = int(os.getenv("LOCAL_CHECK_TIMEOUT_SECONDS", "1200"))
# 모델에게 돌려줄 실패 출력 길이 (끝부분이 오류라 끝에서 자른다)
REPORT_CHARS = 6000
SCRIPTS = ("lint", "typecheck", "test", "build")
INSTALL = {"npm": "npm ci", "yarn": "yarn install --frozen-lockfile", "pnpm": "pnpm install --frozen-lockfile"}
RUN = {"npm": "npm run", "yarn": "yarn", "pnpm": "pnpm"}
# 패키지 매니저별 내려받기 캐시 위치 (Docker 볼륨으로 이어 써서 다음 검사가 빨라진다)
CACHE_VOLUMES = ["ihatediv-pnpm-store:/root/.local/share/pnpm/store", "ihatediv-npm-cache:/root/.npm", "ihatediv-yarn-cache:/usr/local/share/.cache/yarn"]


def enabled() -> bool:
    """검사를 할 수 있는지 (끄지 않았고 Docker가 있다)"""
    return os.getenv("LOCAL_CHECK", "1") != "0" and shutil.which("docker") is not None


def package_manager(repo_path: Path) -> str:
    """잠금 파일로 패키지 매니저를 정한다 (없으면 npm)"""
    for lockfile, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("package-lock.json", "npm")):
        if (repo_path / lockfile).exists():
            return pm
    return "npm"


def check_script(repo_path: Path) -> str:
    """컨테이너 안에서 돌릴 셸 명령. 단계마다 머리말을 찍고, 실패하면 거기서 멈춘다 (package.json이 깨졌으면 ValueError)"""
    pm = package_manager(repo_path)
    scripts = json.loads((repo_path / "package.json").read_text(encoding="utf-8")).get("scripts", {})
    if not isinstance(scripts, dict):
        raise ValueError("package.json의 scripts가 객체가 아닙니다")
    steps = [f"echo '### 의존성 설치'", INSTALL[pm]]
    for name in SCRIPTS:
        if name in scripts:
            steps += [f"echo '### {name}'", f"{RUN[pm]} {name}"]
    # node_modules 없이 복사해 맥의 작업 폴더와 섞이지 않게 한다
    return "set -e; cp -a /src/. /app; cd /app; rm -rf node_modules; corepack enable >/dev/null 2>&1 || true; " + "; ".join(steps)


def _is_secret(rel: str) -> bool:
    """컨테이너에 넘기지 않을 비밀값 파일 (.env, .env.* — 변수 이름만 적는 .env.example은 넘긴다)"""
    name = Path(rel).name
    return (name == ".env" or name.startswith(".env.")) and name != ".env.example"


def stage_source(repo_path: Path) -> Path:
    """컨테이너에 넘길 깨끗한 사본을 만든다: git이 아는 파일(커밋 전 새 파일 포함, 무시 파일 제외)만 복사하고
    .git(토큰이 든 origin 주소가 있다)과 비밀값 파일은 뺀다. colima가 홈 폴더만 연결하므로 작업 폴더 옆에 만든다"""
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=repo_path, capture_output=True, text=True, check=True).stdout
    staged = repo_path.parent / f".check-{repo_path.name}-{uuid.uuid4().hex[:8]}"
    for rel in filter(None, out.split("\0")):
        src = repo_path / rel
        if rel.startswith(".git/") or _is_secret(rel) or not src.is_file():
            continue
        dst = staged / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return staged


def docker_command(source: Path, container: str) -> List[str]:
    cmd = ["docker", "run", "--rm", "--name", container, "-e", "CI=true", "-e", "YARN_IGNORE_PATH=1",
           "--mount", f"type=bind,src={source.resolve()},dst=/src,readonly", "-w", "/app"]
    for volume in CACHE_VOLUMES:
        cmd += ["-v", volume]
    return cmd + [IMAGE, "sh", "-c", check_script(source)]


def run(repo_path: Path) -> Tuple[bool, str]:
    """검사를 돌린다. (통과 여부, 실패 출력의 끝부분). 검사할 수 없으면 통과로 본다(CI가 확인한다)"""
    if not enabled() or not (repo_path / "package.json").exists():
        return True, ""
    source = stage_source(repo_path)
    container = f"ihatediv-check-{uuid.uuid4().hex[:12]}"
    try:
        try:
            cmd = docker_command(source, container)
        except ValueError as e:
            # 깨진 package.json은 코드 문제다: 수정 루프로 넘겨 모델이 고치게 한다
            return False, f"package.json을 읽지 못했습니다: {e}"
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        # docker 클라이언트만 끝나고 컨테이너는 계속 돌 수 있어 이름으로 지운다
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=60)
        return False, f"푸시 전 검사가 {TIMEOUT_SECONDS}초 안에 끝나지 않았습니다(무한 대기하는 테스트나 감시 모드가 있는지 확인)."
    except OSError as e:
        logger.warning(f"푸시 전 검사를 실행하지 못했습니다(건너뜀): {e}")
        return True, ""
    finally:
        shutil.rmtree(source, ignore_errors=True)
    if result.returncode == 0:
        return True, ""
    output = (result.stdout or "") + (result.stderr or "")
    # Docker 자체 문제(데몬 꺼짐 등)는 코드 문제가 아니므로 건너뛴다
    if "Cannot connect to the Docker daemon" in output or "docker: Error response from daemon" in output:
        logger.warning(f"Docker를 쓸 수 없어 푸시 전 검사를 건너뜁니다: {output.strip()[:200]}")
        return True, ""
    return False, output[-REPORT_CHARS:]
