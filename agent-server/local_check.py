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
    """컨테이너 안에서 돌릴 셸 명령. 단계마다 머리말을 찍고, 실패하면 거기서 멈춘다"""
    pm = package_manager(repo_path)
    scripts = json.loads((repo_path / "package.json").read_text(encoding="utf-8")).get("scripts", {})
    steps = [f"echo '### 의존성 설치'", INSTALL[pm]]
    for name in SCRIPTS:
        if name in scripts:
            steps += [f"echo '### {name}'", f"{RUN[pm]} {name}"]
    # node_modules 없이 복사해 맥의 작업 폴더와 섞이지 않게 한다
    return "set -e; cp -a /src/. /app; cd /app; rm -rf node_modules; corepack enable >/dev/null 2>&1 || true; " + "; ".join(steps)


def docker_command(repo_path: Path) -> List[str]:
    cmd = ["docker", "run", "--rm", "-e", "CI=true", "-e", "YARN_IGNORE_PATH=1",
           "--mount", f"type=bind,src={repo_path.resolve()},dst=/src,readonly", "-w", "/app"]
    for volume in CACHE_VOLUMES:
        cmd += ["-v", volume]
    return cmd + [IMAGE, "sh", "-c", check_script(repo_path)]


def run(repo_path: Path) -> Tuple[bool, str]:
    """검사를 돌린다. (통과 여부, 실패 출력의 끝부분). 검사할 수 없으면 통과로 본다(CI가 확인한다)"""
    if not enabled() or not (repo_path / "package.json").exists():
        return True, ""
    try:
        result = subprocess.run(docker_command(repo_path), capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return False, f"푸시 전 검사가 {TIMEOUT_SECONDS}초 안에 끝나지 않았습니다(무한 대기하는 테스트나 감시 모드가 있는지 확인)."
    except OSError as e:
        logger.warning(f"푸시 전 검사를 실행하지 못했습니다(건너뜀): {e}")
        return True, ""
    if result.returncode == 0:
        return True, ""
    output = (result.stdout or "") + (result.stderr or "")
    # Docker 자체 문제(데몬 꺼짐 등)는 코드 문제가 아니므로 건너뛴다
    if "Cannot connect to the Docker daemon" in output or "docker: Error response from daemon" in output:
        logger.warning(f"Docker를 쓸 수 없어 푸시 전 검사를 건너뜁니다: {output.strip()[:200]}")
        return True, ""
    return False, output[-REPORT_CHARS:]
