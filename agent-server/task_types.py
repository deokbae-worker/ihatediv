"""
오케스트레이터가 다루는 작업 단위와, 서버가 이슈 코멘트에 남기는 머리말(복구 순찰이 상태를 알아보는 표식) 상수
"""

import os
from dataclasses import dataclass
from enum import Enum


class Stage(str, Enum):
    """서버가 실행하는 단계 (종료는 서버가 할 일이 없어 제외)"""
    PENDING = "pending"          # 대기: 등록·재작업이면 바로 개발로 보낸다 (대표가 직접 옮긴 것은 보류)
    DEVELOPMENT = "development"  # 개발: 구현·검사 → PR
    DEPLOY = "deploy"            # 배포: PR의 CI·리뷰 반영 → 병합·릴리스 (서버의 PR 감시)
    QA = "qa"                    # 에이전트 없음: 대표가 화면을 확인하고 종료/대기를 응답


# v2.0.0에서 없앤 단계 라벨이 남은 이슈를 옮길 곳 (다시 열린 옛 이슈 등)
LEGACY_STAGES = {"planning": "development"}
# 중요도 차례 (작을수록 먼저 개발한다). 높음은 보통·낮음 개발에 끼어든다
PRIORITY_ORDER = {"높음": 0, "보통": 1, "낮음": 2}
INTERRUPTING_PRIORITY = "높음"


# 복구 순찰: 끊긴 작업을 찾아 다시 시작하는 주기(초)와, 한 이슈·단계를 자동으로 다시 시작하는 최대 횟수
RECOVERY_INTERVAL_SECONDS = float(os.getenv("RECOVERY_INTERVAL_SECONDS", "600"))
RECOVERY_START_DELAY_SECONDS = float(os.getenv("RECOVERY_START_DELAY_SECONDS", "20"))
MAX_RECOVERY_ATTEMPTS = 3
# 복구 순찰이 남기는 코멘트 머리말
RECOVERY_GIVE_UP_HEADER = "## ⚠️ 자동 재시도를 멈췄어요"
# PR 병합·릴리스가 끝났다는 코멘트 머리말 (복구 순찰이 "개발은 끝났고 다음 칸으로만 못 넘긴 이슈"를 알아보는 표식)
DEPLOYED_HEADER = "## ✅ 배포를 마쳤어요"
# 봇 PR 자동 수정: 감시 목록 키 머리말과, 수정을 포기했다는 PR 코멘트 머리말 (다시 고치지 않는 표식)
BOT_FIX_PREFIX = "bot:"
BOT_FIX_STOPPED_HEADER = "## ⚠️ 봇 PR 자동 수정을 멈췄어요"
# 대표 확인(QA)을 받는 중요도 라벨과, 그 밖의 이슈를 병합 뒤 자동 종료할 때의 코멘트 머리말
QA_PRIORITY_LABEL = "priority/높음"
AUTO_CLOSED_HEADER = "## ✅ 자동으로 종료했어요"
# 대표가 카드를 개발 칸으로 다시 옮겼다는 코멘트: PR 수정 횟수를 여기서부터 새로 센다 (한도를 다 쓴 PR도 다시 진행할 수 있게)
MANUAL_RESTART_PREFIX = "🔁 **다시 진행**"
MANUAL_RESTART_NOTE = f"{MANUAL_RESTART_PREFIX}: 대표가 카드를 다시 옮겼어요. PR 수정 횟수를 새로 셀게요."
# 대표가 카드를 직접 대기로 옮겼다는 코멘트 (복구 순찰이 보류 중인 이슈를 다시 시작하지 않는 표식)
HOLD_NOTE = "⏸️ **보류**: 대표가 카드를 대기로 옮겼어요. 개발이나 배포로 옮기면 다시 시작해요."
# 중요도 높은 이슈에 개발을 양보했다는 코멘트 머리말과, 하던 작업을 보관한 브랜치 표식 (다시 시작할 때 이 브랜치에서 이어 간다)
PAUSED_HEADER = "## ⏸️ 중요도 높은 이슈 때문에 잠시 멈췄어요"
PAUSED_BRANCH_MARK = "<!-- paused-branch: {branch} -->"
# 자동 QA 시작 코멘트 머리말 (복구 순찰이 "자동 QA를 기다리다 끊긴 이슈"를 알아보는 표식)
AUTO_QA_STARTED = "🔎 **자동 QA**"

# 같은 이슈가 같은 단계를 연쇄로 다시 도는 최대 횟수 (QA FAIL → 개발 → QA 무한 반복 방지)
MAX_CHAIN_PER_STAGE = 3


@dataclass
class Task:
    """에이전트 작업"""
    stage: Stage
    issue_number: int
    repo_owner: str
    repo_name: str
    # 개발 차례: 중요도(PRIORITY_ORDER 값)가 작은 것부터, 같으면 먼저 들어온 순번(seq)부터
    priority: int = 1
    seq: int = 0

    def key(self) -> str:
        """작업 식별 키 (중복 제거용)"""
        # 저장소가 다르면 이슈 번호가 같아도 다른 작업이므로 저장소를 키에 포함
        return f"{self.repo_owner}/{self.repo_name}:{self.stage.value}:{self.issue_number}"


class PriorityTaskQueue:
    """중요도 순 작업 큐 (asyncio.Queue와 같은 put·get·task_done·join).
    중요도가 높은 것(PRIORITY_ORDER 값이 작은 것)부터, 같으면 먼저 들어온 것부터 꺼낸다"""

    def __init__(self):
        import asyncio
        self._items: list = []
        self._unfinished = 0
        self._seq = 0
        self._changed = asyncio.Event()
        self._done = asyncio.Event()
        self._done.set()

    def next_seq(self) -> int:
        self._seq += 1
        return self._seq

    async def put(self, task: "Task") -> None:
        if not task.seq:
            task.seq = self.next_seq()
        self._items.append(task)
        self._unfinished += 1
        self._done.clear()
        self._changed.set()

    async def get(self) -> "Task":
        while not self._items:
            self._changed.clear()
            await self._changed.wait()
        best = min(self._items, key=lambda t: (t.priority, t.seq))
        self._items.remove(best)
        return best

    def task_done(self) -> None:
        self._unfinished = max(0, self._unfinished - 1)
        if self._unfinished == 0:
            self._done.set()

    async def join(self) -> None:
        await self._done.wait()

    def qsize(self) -> int:
        return len(self._items)

    def reprioritize(self, repo: str, issue_number: int, priority: int) -> bool:
        """줄 서 있는 그 이슈의 작업 중요도를 바꾼다 (바꾼 게 있으면 True)"""
        owner, name = repo.split("/", 1)
        hit = False
        for t in self._items:
            if (t.repo_owner, t.repo_name, t.issue_number) == (owner, name, issue_number):
                t.priority, hit = priority, True
        return hit


# 코멘트 제목을 해요체로 바꾸기 전(2026-12-15)의 옛 제목. 이미 달린 코멘트도 같은 표식으로 알아본다 (새 제목 → 옛 제목)
LEGACY_HEADERS = {
    RECOVERY_GIVE_UP_HEADER: "## ⚠️ 자동 재시도 중단",
    DEPLOYED_HEADER: "## ✅ 배포 완료",
    BOT_FIX_STOPPED_HEADER: "## ⚠️ 봇 PR 자동 수정 중단",
    AUTO_CLOSED_HEADER: "## ✅ 자동 종료",
    "## ↩️ 대기로 돌려보냈어요": "## ↩️ 대기로 이동",
    "## 🏗️ 저장소 설정을 마쳤어요": "## 🏗️ 저장소 설정 완료",
    "## 🏗️ 개발 뼈대를 병합했어요": "## 🏗️ 개발 뼈대 병합",
    "## 🏗️ AGENTS.md를 준비했어요": "## 🏗️ AGENTS.md 준비",
    "## 🏗️ 기본 문서를 준비했어요": "## 🏗️ 기본 문서 준비",
    "## 🏗️ 프로젝트 문서를 작성하고 있어요": "## 🏗️ 문서 작성 시작",
    "## 🗺️ 로드맵 작업을 등록했어요": "## 🗺️ 로드맵 작업 등록",
}


def has_header(body: str, header: str) -> bool:
    """코멘트가 이 제목으로 시작하는지 (옛 제목으로 달린 코멘트도 같은 것으로 본다)"""
    old = LEGACY_HEADERS.get(header)
    return body.startswith(header) or bool(old and body.startswith(old))


def normalize_header(line: str) -> str:
    """옛 제목이면 지금 제목으로 바꿔 돌려준다 (진행 단계 판단용)"""
    return next((new for new, old in LEGACY_HEADERS.items() if line == old), line)
