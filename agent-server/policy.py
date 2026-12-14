"""
ihatediv 변경 정책
에이전트가 코드를 수정할 때의 상한과 보호 경로를 강제한다.
"""

import fnmatch
import re
from typing import List, Tuple
from pathlib import Path


# 수정 금지 경로 (글로브 패턴) — 에이전트가 건드릴 수 없는 핵심 설정
PROTECTED_PATHS: List[str] = [
    ".git/*",
    ".env",
    ".env.*",
    # 하위 폴더의 비밀값 파일도 막는다 (모노레포의 apps/web/.env 등)
    "**/.env",
    "**/.env.*",
    "secrets/**",
    "credentials/**",
    "**/*.pem",
    "**/*.key",
    ".github/workflows/shell.yml",
    # 서버 실행·노출 설정 (127.0.0.1 바인딩, tailnet 전용)은 에이전트가 바꾸지 못하게 한다
    "scripts/start-servers.sh",
    "scripts/Caddyfile",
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

# 명령어 최대 길이 (shell injection 방지)
MAX_COMMAND_LENGTH = 500


class PolicyError(Exception):
    """정책 위반 오류"""
    pass


# 보호 패턴에 걸려도 허용하는 예시 파일 (비밀값 없이 변수 이름만 적는 틀이라 새 프로젝트 구성에 필요하다)
ALLOWED_PATHS: List[str] = [".env.example", "**/.env.example", ".env.sample", "**/.env.sample"]


def is_outside_repo(file_path: str) -> bool:
    """저장소 밖을 가리키는 경로인지 (절대 경로, 상위 폴더 이동 '..', 윈도 드라이브·역슬래시)

    모델이 준 경로를 그대로 작업 폴더에 붙이면 '/etc/x'는 그 절대 경로로, '../x'는 폴더 밖으로 쓰인다.
    """
    if not file_path or file_path.startswith(("/", "~")) or "\\" in file_path or re.match(r"^[A-Za-z]:", file_path):
        return True
    return ".." in Path(file_path).parts


def is_protected_path(file_path: str) -> bool:
    """보호된 경로인지 확인 (글로브 패턴 매칭, 예시 파일은 제외)"""
    if any(fnmatch.fnmatch(file_path, pattern) for pattern in ALLOWED_PATHS):
        return False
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
        if is_outside_repo(path):
            return False, f"저장소 밖을 가리키는 경로 '{path}'"
        if is_protected_path(path):
            return False, f"보호된 경로 '{path}' 수정 시도"

    return True, ""

# 파일 확장자 제한 (보안 강화)
ALLOWED_EXTENSIONS = {
    ".py", ".md", ".txt", ".yml", ".yaml", ".json",
    ".tsx", ".js", ".jsx", ".ts", ".css", ".scss",
    ".html", ".xml", ".sh", ".bash", ".gitignore",
}

# 차단할 위험한 확장자 (실행 파일 등)
DANGEROUS_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".sh", ".bin",
    ".dll", ".so", ".dylib", ".app", ".deb",
}

# 코드 실행 방지: eval, exec() 등 동적 코드 실행 함수 금지
FORBIDDEN_CODE_PATTERNS = [
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"\bcompile\s*\(",
    r"__import__\s*\(",
    r"subprocess\.call\s*\(\s*shell\s*=\s*True",
    r"os\.system\s*\(",
]


def validate_extension(file_path: str) -> None:
    """파일 확장자 보안 검사"""
    path = Path(file_path)
    extension = path.suffix.lower()

    # 허용된 확장자만 커밋
    if extension and extension not in ALLOWED_EXTENSIONS:
        raise PolicyError(
            f"허용되지 않는 파일 형식입니다: {extension}. "
            f"허용 확장자: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    # 위험한 확장자 사용 차단 (실행 파일 등)
    if extension in DANGEROUS_EXTENSIONS:
        raise PolicyError(
            f"위험한 확장자 사용이 차단됩니다: {extension}. "
            f"실행 파일은 커밋할 수 없습니다."
        )


def validate_code_content(content: str) -> None:
    """코드 내용 보안 검사 (위험한 패턴 체크)"""
    import re

    for pattern in FORBIDDEN_CODE_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            raise PolicyError(
                "코드에 위험한 패턴이 감지되었습니다. "
                "subprocess, eval, exec 등의 동적 코드 실행"
            )


def validate_file_content(file_path: str, content: str) -> None:
    """파일 내용 종합 보안 검사 (확장자 + 코드 패턴)"""
    # 1. 확장자 검사
    validate_extension(file_path)

    # 2. 코드 내용 검사 (위험한 함수 사용)
    validate_code_content(content)

    # 3. 인증 파일 접근 차단 (이름에 'secret', 'token' 등 포함)
    dangerous_names = ['.env', '.credentials', 'secrets', 'token']
    path_name = Path(file_path).name.lower()

    for dangerous in dangerous_names:
        if dangerous in path_name:
            raise PolicyError(f"인증 파일에 대한 접근이 차단됩니다: {file_path}")


def validate_command(command: str) -> None:
    """명령어 보안 검사 (shell injection 방지)"""
    import shlex

    # 명령어 길이 제한
    if len(command) > MAX_COMMAND_LENGTH:
        raise PolicyError(
            f"명령어가 너무 깁니다: {len(command)}자 (상한 {MAX_COMMAND_LENGTH}자)"
        )

    # 위험한 shell 메타문자 체크
    dangerous_chars = [';', '&', '|', '>', '<', '$', '`', '\\']
    for char in dangerous_chars:
        if char in command:
            raise PolicyError(
                f"위험한 shell 문자가 포함되어 있습니다: {char}"
            )

