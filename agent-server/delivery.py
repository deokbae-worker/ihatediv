"""
ihatediv Delivery (개발 및 배포 단계의 PR 감시)

개발 에이전트가 PR을 올린 뒤 이 모듈이 이어받는다.
1. CI 결과와 CodeRabbit 리뷰가 나올 때까지 기다린다.
2. CI 실패나 CodeRabbit 인라인 지적이 있으면 개발 모델이 고쳐 같은 브랜치에 다시 푸시한다(최대 N회).
3. CI가 통과하고 새 지적이 없으면 PR을 squash로 병합한다(= 배포).
GitHub 호출은 동기 라이브러리라 스레드로 실행하고, 시간 관련 설정은 환경변수로 바꿀 수 있다.
"""

import asyncio
import os
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set


def _cfg() -> Dict[str, float]:
    """환경변수에서 읽는 시간·횟수 설정 (호출할 때마다 읽어 테스트에서 바꾸기 쉽게 한다)"""
    return {
        "poll": float(os.getenv("DELIVERY_POLL_SECONDS", "20")),
        # CI가 끝나기를 기다리는 최대 시간
        "ci_timeout": float(os.getenv("DELIVERY_CI_TIMEOUT_SECONDS", "1200")),
        # PR을 올린 직후에는 검사가 아직 등록되지 않았을 수 있어, 검사가 하나도 안 보여도 이만큼은 기다린다
        "ci_grace": float(os.getenv("DELIVERY_CI_GRACE_SECONDS", "90")),
        # CodeRabbit 검사가 아예 안 보이면(설정 안 됨·한도 초과) 이만큼만 기다리고 넘어간다
        "review_grace": float(os.getenv("DELIVERY_REVIEW_GRACE_SECONDS", "120")),
        # CodeRabbit 검사가 보이는데 끝나지 않을 때 기다리는 최대 시간
        "review_timeout": float(os.getenv("DELIVERY_REVIEW_TIMEOUT_SECONDS", "600")),
        "max_fix_rounds": int(os.getenv("DELIVERY_MAX_FIX_ROUNDS", "3")),
    }


@dataclass
class DeliveryResult:
    merged: bool
    message: str
    fix_rounds: int = 0
    aborted: bool = False  # 사용자가 카드를 다른 단계로 옮겨 감시를 멈춘 경우 (실패로 알리지 않는다)


# 수정 함수: (저장소, 브랜치, 이슈 번호, CI 실패 목록, 리뷰 지적 목록) → 푸시까지 성공했는지
Fixer = Callable[[str, str, int, List[str], List[Dict[str, Any]]], Awaitable[bool]]


class DeliveryPipeline:
    """PR 하나를 CI 통과·리뷰 반영·병합까지 이끄는 감시자"""

    def __init__(
        self,
        github,
        fixer: Fixer,
        progress: Optional[Callable[[str], Awaitable[None]]] = None,
        is_active: Optional[Callable[[], Awaitable[bool]]] = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.github = github
        self.fixer = fixer
        self._progress = progress
        self._is_active = is_active
        self._sleep = sleep

    async def _say(self, message: str):
        """진행 상황을 알린다 (알림 실패가 감시를 멈추지 않도록 예외는 삼킨다)"""
        if self._progress:
            try:
                await self._progress(message)
            except Exception as e:
                print(f"배포 진행 알림 실패 (무시): {e}")

    async def run(self, repo: str, issue_number: int, pr_number: int, branch: str) -> DeliveryResult:
        cfg = _cfg()
        seen: Set[int] = set()  # 이미 반영한 CodeRabbit 코멘트 (같은 지적을 다시 고치지 않도록)

        for round_no in range(cfg["max_fix_rounds"] + 1):
            # 사용자가 카드를 다른 단계로 옮겼다면 더 진행하지 않는다
            if self._is_active and not await self._is_active():
                return DeliveryResult(False, "이슈가 개발 및 배포 단계를 벗어나 감시를 멈췄습니다", round_no, aborted=True)

            checks = await self._wait_for_checks(repo, pr_number)
            if checks.get("merged"):
                return DeliveryResult(True, "PR이 이미 병합되어 있습니다", round_no)
            if checks.get("closed"):
                return DeliveryResult(False, "PR이 병합되지 않고 닫혔습니다", round_no)
            if checks["timed_out"]:
                return DeliveryResult(False, "CI가 제한 시간 안에 끝나지 않았습니다", round_no)

            feedback = await asyncio.to_thread(self.github.get_review_feedback, repo, pr_number, "coderabbitai", seen)
            seen.update(f["id"] for f in feedback)
            failures = checks["failures"] if checks["ci"] == "failure" else []

            if not failures and not feedback:
                return await self._merge(repo, pr_number, round_no)

            if round_no >= cfg["max_fix_rounds"]:
                what = "CI 실패" if failures else "CodeRabbit 지적"
                return DeliveryResult(False, f"{what}이 {cfg['max_fix_rounds']}번 고친 뒤에도 남아 있어 멈췄습니다", round_no)

            await self._say(
                f"수정 {round_no + 1}회차: CI 실패 {len(failures)}건, CodeRabbit 지적 {len(feedback)}건을 반영합니다."
            )
            ok = await self.fixer(repo, branch, issue_number, failures, feedback)
            if not ok:
                return DeliveryResult(False, "수정본을 만들거나 푸시하지 못했습니다", round_no + 1)

        return DeliveryResult(False, "알 수 없는 이유로 멈췄습니다", cfg["max_fix_rounds"])

    async def _wait_for_checks(self, repo: str, pr_number: int) -> Dict[str, Any]:
        """CI와 CodeRabbit 검사가 끝날 때까지 기다린다"""
        cfg = _cfg()
        start = time.monotonic()
        while True:
            info = await asyncio.to_thread(self.github.get_pr_info, repo, pr_number)
            if info.get("merged"):
                return {"merged": True, "timed_out": False}
            if info.get("state") == "closed":
                return {"closed": True, "timed_out": False}

            status = await asyncio.to_thread(self.github.get_ci_status, repo, info["head_sha"])
            elapsed = time.monotonic() - start

            # 검사가 하나도 안 보이면 등록될 시간을 준다 (그냥 "검사 없음"으로 보고 병합하지 않도록)
            ci_done = status["ci"] in ("success", "failure") or (status["ci"] == "none" and elapsed >= cfg["ci_grace"])
            review_done = (
                status["review"] == "done"
                or (status["review"] == "none" and elapsed >= cfg["review_grace"])
                or elapsed >= cfg["review_timeout"]
            )
            if ci_done and review_done:
                return {**status, "timed_out": False}
            if elapsed >= cfg["ci_timeout"]:
                return {**status, "timed_out": True}
            await self._sleep(cfg["poll"])

    async def _merge(self, repo: str, pr_number: int, round_no: int) -> DeliveryResult:
        """병합한다 (GitHub가 병합 가능 여부를 계산하는 중이면 잠깐 기다린다)"""
        cfg = _cfg()
        for _ in range(6):
            info = await asyncio.to_thread(self.github.get_pr_info, repo, pr_number)
            if info.get("mergeable") is not None:
                break
            await self._sleep(cfg["poll"] / 4 if cfg["poll"] else 0)
        result = await asyncio.to_thread(self.github.squash_merge_pr, repo, pr_number)
        if result.get("merged"):
            return DeliveryResult(True, "CI 통과, 리뷰 지적 없음: PR을 병합했습니다", round_no)
        return DeliveryResult(False, f"병합하지 못했습니다: {result.get('message', '')}", round_no)
