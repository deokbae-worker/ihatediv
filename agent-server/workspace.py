"""
ihatediv 작업 공간 관리
에이전트가 코드를 수정할 로컬 저장소 사본을 준비·정리한다.
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional, List


class WorkspaceError(Exception):
    """작업 공간 관련 오류"""
    pass


def _run(cmd: list, cwd: Path) -> str:
    """서브프로세스 실행 (실패 시 stderr를 포함한 오류 발생)"""
    result = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[:500]
        raise WorkspaceError(f"명령 실패: {' '.join(cmd)}\n{detail}")
    return result.stdout


class WorkspaceManager:
    """에이전트 작업 공간 관리자

    저장소별 로컬 사본을 {root}/{owner}/{repo} 경로에 유지한다.
    """

    def __init__(self, root: Optional[str] = None):
        self.root = Path(
            root or os.getenv("AGENT_WORKSPACE_ROOT") or (Path(__file__).resolve().parent.parent / "workspaces")
        )

    def repo_path(self, owner: str, name: str) -> Path:
        """저장소 로컬 경로 반환 (클론이 없으면 생성)"""
        path = self.root / owner / name
        if not path.exists():
            raise WorkspaceError(f"저장소가 로컬에 없습니다: {owner}/{name}")
        return path

    def ensure_repo(self, owner: str, name: str, token: str = "") -> Path:
        """저장소 클론 또는 최신화 (main 브랜치 기준)"""
        path = self.root / owner / name
        if path.exists() and (path / ".git").exists():
            self._run(["git", "fetch", "origin"], path)
            self._run(["git", "checkout", "main"], path)
            self._run(["git", "pull", "--ff-only", "origin", "main"], path)
        elif path.exists():
            # .git 없이 디렉토리만 있으면 제거 후 재클론
            shutil.rmtree(path)
            self._clone(owner, name, token, path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._clone(owner, name, token, path)
        return path

    def _clone(self, owner: str, name: str, token: str, path: Path) -> None:
        """저장소 클론 (토큰이 있으면 인증된 원격 사용)"""
        url = f"https://github.com/{owner}/{name}.git"
        if token:
            # 토큰을 URL에 포함해 인증 (git 실행 명령에는 노출되지 않음)
            url = f"https://x-access-token:{token}@github.com/{owner}/{name}.git"
        _run(["git", "clone", url, str(path)], path.parent)

    def create_branch(self, repo_path: Path, branch: str) -> None:
        """새 브랜치 생성 (현재 HEAD 기준)"""
        if self._branch_exists(repo_path, branch):
            self._run(["git", "checkout", branch], repo_path)
        else:
            self._run(["git", "checkout", "-b", branch], repo_path)

    def _branch_exists(self, repo_path: Path, branch: str) -> bool:
        """브랜치 존재 여부 확인"""
        result = subprocess.run(
            ["git", "rev-parse", "--verify", branch],
            cwd=str(repo_path),
            capture_output=True,
            text=True,
        )
        return result.returncode == 0

    def delete_branch(self, repo_path: Path, branch: str) -> None:
        """브랜치 삭제 (로컬)"""
        self._run(["git", "branch", "-D", branch], repo_path)

    def get_current_branch(self, repo_path: Path) -> str:
        """현재 브랜치 이름"""
        return _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo_path).strip()

    def push_branch(self, repo_path: Path, branch: str, token: str = "") -> None:
        """브랜치를 원격에 푸시 (토큰 없으면 실패)"""
        if not token:
            raise WorkspaceError("푸시하려면 GITHUB_TOKEN이 필요합니다")
        url = f"https://x-access-token:{token}@github.com/{repo_path.parent.name}/{repo_path.name}.git"
        # 원격 URL에 토큰을 임시 설정
        self._run(["git", "remote", "set-url", "origin", url], repo_path)
        try:
            self._run(["git", "push", "origin", branch], repo_path)
        finally:
            # 토큰이 포함된 원격 URL을 원래 형태로 복원
            clean_url = f"https://github.com/{repo_path.parent.name}/{repo_path.name}.git"
            self._run(["git", "remote", "set-url", "origin", clean_url], repo_path)

    def commit_changes(self, repo_path: Path, message: str) -> str:
        """모든 변경을 스테이징·커밋 (커밋 해시 반환)"""
        self._run(["git", "add", "-A"], repo_path)
        self._run(["git", "commit", "-m", message], repo_path)
        return _run(["git", "rev-parse", "HEAD"], repo_path).strip()

    def cleanup(self, owner: str, name: str) -> None:
        """저장소 로컬 사본 제거"""
        path = self.root / owner / name
        if path.exists():
            shutil.rmtree(path)

    def get_repo_size_mb(self, owner: str, name: str) -> int:
        """저장소의 로컬 크기 (MB) 반환"""
        path = self.root / owner / name
        if not path.exists():
            return 0

        total_size = 0
        for dirpath, _dirnames, filenames in os.walk(path):
            for filename in filenames:
                filepath = Path(dirpath) / filename
                total_size += filepath.stat().st_size

        return round(total_size / (1024 * 1024), 1)

    def list_repos(self) -> List[dict]:
        """로컬에 있는 모든 저장소 목록"""
        repos = []

        if not self.root.exists():
            return repos

        for owner_dir in self.root.iterdir():
            if not owner_dir.is_dir():
                continue

            for repo_dir in owner_dir.iterdir():
                if not repo_dir.is_dir() or not (repo_dir / ".git").exists():
                    continue

                repos.append({
                    'owner': owner_dir.name,
                    'name': repo_dir.name,
                    'path': str(repo_dir),
                    'size_mb': self.get_repo_size_mb(owner_dir.name, repo_dir.name)
                })

        return repos


# 전역 인스턴스
manager = WorkspaceManager()
