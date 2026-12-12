"""
ihatediv 변경 정책
에이전트가 코드를 수정할 때의 상한과 보호 경로를 강제한다.
"""

import fnmatch
from typing import List, Tuple


# 수정 금지 경로 (글로브 패턴) — 에이전트가 건드릴 수 없는 핵심 설정
PROTECTED_PATHS: List[str] = [
    ".git/*",
    ".env",
    ".env.*",
    "secrets/**",
    "credentials/**",
    "**/*.pem",
    "**/*.key",
    ".github/workflows/shell.yml",
    "deploy.sh",
    "start_agent_server.sh",
    "agent-server/venv/**",
    "workspaces/**",
]

# 한 번에 수정할 수 있는 최대 파일 수 (변경 상한)
MAX_CHANGED_FILES = 50

# 커밋 메시지 최대 길이
MAX_COMMIT_MESSAGE_LENGTH = 500

# 허용되는 커밋 타입 (Conventional Commits)
ALLOWED_COMMIT_TYPES = [
    "feat", "fix", "docs", "test", "style", "refactor",
    "perf", "ci", "build", "chore", "revert",
]

# 허용되는 최대 변경 라인 수
MAX_DIFF_LINES = 1000


class PolicyError(Exception):
    """정책 위반 오류"""
    pass


def is_protected_path(file_path: str) -> bool:
    """보호된 경로인지 확인 (글로브 패턴 매칭)"""
    return any(fnmatch.fnmatch(file_path, pattern) for pattern in PROTECTED_PATHS)


def validate_file_count(count: int) -> None:
    """변경 파일 수 상한 검사"""
    if count > MAX_CHANGED_FILES:
        raise PolicyError(
            "변경 파일 수가 {n}개로 상한({max}개)을 초과했습니다".format(
                n=count, max=MAX_CHANGED_FILES
            )
        )


def validate_commit_message(message: str) -> None:
    """커밋 메시지 형식 검사"""
    if not message or not message.strip():
        raise PolicyError("커밋 메시지가 비어있습니다")

    first_line = message.strip().split("\n")[0]
    if len(first_line) > MAX_COMMIT_MESSAGE_LENGTH:
        raise PolicyError(
            f"커밋 메시지 첫 줄이 {MAX_COMMIT_MESSAGE_LENGTH}자를 초과했습니다: {first_line[:50]}..."
        )

    # Conventional commits 타입 검사 (feat|fix|...)
    if ":" not in first_line:
        raise PolicyError(
            "커밋 메시지가 형식에 맞지 않습니다: '타입: 내용' 형태 (예: feat: added new endpoint)"
        )

    commit_type = first_line.split(":")[0].lower()
    if commit_type not in ALLOWED_COMMIT_TYPES:
        raise PolicyError(
            f"허용되지 않는 커밋 타입입니다: '{commit_type}'. "
            f"허용 타입: {', '.join(ALLOWED_COMMIT_TYPES)}"
        )


def validate_diff_size(max_lines: int) -> None:
    """변경 라인 수 상한 검사"""
    if max_lines > MAX_DIFF_LINES:
        raise PolicyError(
            f"변경 라인 수가 {max_lines}줄을 초과했습니다 (상한 {MAX_DIFF_LINES}줄)"
        )


def validate_path(file_path: str) -> None:
    """개별 파일 경로 정책 검사 (보호된 paths 체크)"""
    if is_protected_path(file_path):
        raise PolicyError(
            f"보호된 경로는 수정할 수 없습니다: '{file_path}'. "
            f"보호 경로 목록: {PROTECTED_PATHS}"
        )


def validate_changes(files: List[dict]) -> Tuple[bool, str]:
    """전체 변경사항에 대한 정책 검증 실행

    Args:
        files: [{path, content}, ...] 형태

    Returns:
        (통과 여부, 실패 시 사유)
    """
    if not files:
        return True, ""

    for f in files:
        path = f.get("path", "")
        if is_protected_path(path):
            return False, f"보호된 경로 '{path}' 수정 시도"

    return True, ""
