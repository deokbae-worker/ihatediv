"""
오케스트레이터가 다루는 작업 단위와, 서버가 이슈 코멘트에 남기는 머리말(복구 순찰이 상태를 알아보는 표식) 상수
"""

import os
from dataclasses import dataclass
from enum import Enum


class Stage(str, Enum):
    """서버가 실행하는 단계 (종료는 서버가 할 일이 없어 제외)"""
    PENDING = "pending"          # 대기: 검토 에이전트가 다음 단계를 판단
    PLANNING = "planning"        # 기획 및 디자인
    DEVELOPMENT = "development"  # 개발 및 배포
    QA = "qa"                    # 에이전트 없음: 대표가 화면을 확인하고 종료/대기를 응답


# 복구 순찰: 끊긴 작업을 찾아 다시 시작하는 주기(초)와, 한 이슈·단계를 자동으로 다시 시작하는 최대 횟수
RECOVERY_INTERVAL_SECONDS = float(os.getenv("RECOVERY_INTERVAL_SECONDS", "600"))
RECOVERY_START_DELAY_SECONDS = float(os.getenv("RECOVERY_START_DELAY_SECONDS", "20"))
MAX_RECOVERY_ATTEMPTS = 3
# 복구 순찰이 남기는 코멘트 머리말
RECOVERY_GIVE_UP_HEADER = "## ⚠️ 자동 재시도 중단"
# PR 병합·릴리스가 끝났다는 코멘트 머리말 (복구 순찰이 "개발은 끝났고 다음 칸으로만 못 넘긴 이슈"를 알아보는 표식)
DEPLOYED_HEADER = "## ✅ 배포 완료"
# 봇 PR 자동 수정: 감시 목록 키 머리말과, 수정을 포기했다는 PR 코멘트 머리말 (다시 고치지 않는 표식)
BOT_FIX_PREFIX = "bot:"
BOT_FIX_STOPPED_HEADER = "## ⚠️ 봇 PR 자동 수정 중단"
# 대표 확인(QA)을 받는 중요도 라벨과, 그 밖의 이슈를 병합 뒤 자동 종료할 때의 코멘트 머리말
QA_PRIORITY_LABEL = "priority/높음"
AUTO_CLOSED_HEADER = "## ✅ 자동 종료"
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

    def key(self) -> str:
        """작업 식별 키 (중복 제거용)"""
        # 저장소가 다르면 이슈 번호가 같아도 다른 작업이므로 저장소를 키에 포함
        return f"{self.repo_owner}/{self.repo_name}:{self.stage.value}:{self.issue_number}"
