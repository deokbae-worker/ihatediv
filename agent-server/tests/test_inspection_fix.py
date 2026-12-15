"""점검 이슈 자동 처리: 대표 개입 없이 해결 확인·설정 조치·닫기까지 하는지"""
from unittest.mock import AsyncMock, Mock, patch

import pytest

import inspection_fix as fix
from orchestrator import Orchestrator, Stage, Task

DEPENDABOT_OFF = "Dependabot 보안 경고가 꺼져 있어 의존성 취약점을 알 수 없습니다"
NO_CONFIG = "의존성 자동 업데이트 설정"

# 정상 저장소의 원자료 (assess가 아무 항목도 내지 않는다)
HEALTHY = {"repo": "o/r", "ci": "success", "dependabot_alerts": {}, "dependabot_config": True,
           "changelog_version": "0.1.0", "release": "v0.1.0", "open_pulls": []}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(fix, "RECHECK_WAITS", (0,))


def test_finding_key_matches_the_screen_rule():
    """화면(RepoHealthPanel.findingKey)과 같은 규칙이어야 이슈 표식과 점검 항목이 맞는다"""
    assert fix.finding_key("의존성 자동 업데이트 설정(.github/dependabot.yml)이 없습니다") == NO_CONFIG
    assert fix.finding_key("7일 넘게 열린 PR 2건: #3, #4") == "N일 넘게 열린 PR N건"
    assert fix.finding_key("CHANGELOG 0.2.0의 릴리스가 없습니다 (최신 릴리스 v0.1.0)") == "CHANGELOG N의 릴리스가 없습니다"
    assert fix.marker_key(f"설명\n<!-- inspection: {NO_CONFIG} -->") == NO_CONFIG
    assert fix.marker_key("일반 이슈") is None


def test_kinds():
    assert fix.kind_of(DEPENDABOT_OFF) == "dependabot_alerts"
    assert fix.kind_of("CHANGELOG N의 릴리스가 없습니다") == "release"
    assert fix.kind_of("N일 넘게 열린 PR N건") == "manual"
    assert fix.kind_of(NO_CONFIG) == "code"
    assert fix.kind_of("main 브랜치 CI 실패") == "code"


@pytest.mark.asyncio
async def test_already_fixed_issue_is_resolved():
    gh = Mock(repo_snapshot=Mock(return_value=HEALTHY))
    outcome, _ = await fix.handle_start(gh, "o/r", NO_CONFIG)
    assert outcome == fix.RESOLVED


@pytest.mark.asyncio
async def test_dependabot_alerts_are_enabled_by_api_then_resolved():
    off = {**HEALTHY, "dependabot_alerts": None}
    gh = Mock(repo_snapshot=Mock(side_effect=[off, HEALTHY]), enable_vulnerability_alerts=Mock())
    outcome, note = await fix.handle_start(gh, "o/r", fix.finding_key(DEPENDABOT_OFF))
    gh.enable_vulnerability_alerts.assert_called_once_with("o/r")
    assert outcome == fix.RESOLVED and "켰습니다" in note


@pytest.mark.asyncio
async def test_api_permission_error_asks_the_boss():
    off = {**HEALTHY, "dependabot_alerts": None}
    gh = Mock(repo_snapshot=Mock(return_value=off), enable_vulnerability_alerts=Mock(side_effect=RuntimeError("403")))
    outcome, note = await fix.handle_start(gh, "o/r", fix.finding_key(DEPENDABOT_OFF))
    assert outcome == fix.MANUAL and "403" in note


@pytest.mark.asyncio
async def test_code_items_go_through_normal_development():
    gh = Mock(repo_snapshot=Mock(return_value={**HEALTHY, "dependabot_config": False}))
    outcome, _ = await fix.handle_start(gh, "o/r", NO_CONFIG)
    assert outcome == fix.PROCEED


@pytest.mark.asyncio
async def test_stale_prs_need_the_boss():
    stale = {**HEALTHY, "open_pulls": [{"number": 3, "created_at": "2020-01-01T00:00:00+00:00"}]}
    gh = Mock(repo_snapshot=Mock(return_value=stale))
    outcome, _ = await fix.handle_start(gh, "o/r", "N일 넘게 열린 PR N건")
    assert outcome == fix.MANUAL


# ---- 오케스트레이터 연결 ----

def _issue(body):
    return {"number": 11, "title": "[점검]", "body": body, "labels": ["stage/pending"]}


@pytest.mark.asyncio
async def test_resolved_inspection_issue_is_closed_without_triage_or_qa():
    orch = Orchestrator()
    task = Task(stage=Stage.PENDING, issue_number=11, repo_owner="o", repo_name="r")
    agent = AsyncMock()
    with patch.object(orch.github, "get_issue", return_value=_issue(f"<!-- inspection: {NO_CONFIG} -->")), \
         patch.object(orch.github, "repo_snapshot", return_value=HEALTHY), \
         patch.object(orch.github, "add_comment") as comment, \
         patch.object(orch.github, "replace_label_group") as replace, \
         patch.object(orch.github, "set_issue_state") as state, \
         patch.object(orch, "get_agent", return_value=agent), \
         patch.object(orch, "process_stage", new=AsyncMock()) as process, \
         patch("websocket.manager.broadcast", new=AsyncMock()):
        await orch._execute_task(task)

    agent.execute.assert_not_awaited()
    process.assert_not_awaited()
    replace.assert_called_once_with("o/r", 11, "stage/", "stage/closed")
    state.assert_called_once_with("o/r", 11, "closed")
    assert fix.RESOLVED_HEADER in comment.call_args.args[2]


@pytest.mark.asyncio
async def test_manual_inspection_issue_goes_to_qa_with_note():
    orch = Orchestrator()
    task = Task(stage=Stage.PENDING, issue_number=11, repo_owner="o", repo_name="r")
    stale = {**HEALTHY, "open_pulls": [{"number": 3, "created_at": "2020-01-01T00:00:00+00:00"}]}
    with patch.object(orch.github, "get_issue", return_value=_issue("<!-- inspection: N일 넘게 열린 PR N건 -->")), \
         patch.object(orch.github, "repo_snapshot", return_value=stale), \
         patch.object(orch.github, "add_comment") as comment, \
         patch.object(orch, "_move_to_qa", new=AsyncMock()) as qa, \
         patch.object(orch, "get_agent", return_value=AsyncMock()) as get_agent:
        await orch._execute_task(task)

    qa.assert_awaited_once_with("o/r", 11)
    assert fix.MANUAL_HEADER in comment.call_args.args[2]
    get_agent.assert_not_called()


@pytest.mark.asyncio
async def test_merged_inspection_fix_closes_when_resolved_else_qa():
    orch = Orchestrator()
    body = f"<!-- inspection: {NO_CONFIG} -->"
    with patch.object(orch.github, "repo_snapshot", return_value=HEALTHY), \
         patch.object(orch, "_close_resolved", new=AsyncMock()) as close, \
         patch.object(orch, "_move_to_qa", new=AsyncMock()) as qa:
        await orch._finish_after_merge("o/r", 10, body)
    close.assert_awaited_once()
    qa.assert_not_awaited()

    with patch.object(orch.github, "repo_snapshot", return_value={**HEALTHY, "dependabot_config": False}), \
         patch.object(orch, "_close_resolved", new=AsyncMock()) as close, \
         patch.object(orch, "_move_to_qa", new=AsyncMock()) as qa:
        await orch._finish_after_merge("o/r", 10, body)
    close.assert_not_awaited()
    qa.assert_awaited_once_with("o/r", 10)


def test_closing_an_issue_clears_the_inspection_cache():
    """점검 이슈가 자동으로 닫히면 점검 탭이 5분 캐시 대신 새 결과를 읽는다"""
    from routers import inspection
    inspection._cache["at"] = 12345.0
    inspection._on_broadcast({"type": "issue_updated", "issue_id": 1, "repo": "o/r", "new_stage": "qa"})
    assert inspection._cache["at"] == 12345.0
    inspection._on_broadcast({"type": "issue_updated", "issue_id": 1, "repo": "o/r", "new_stage": "closed"})
    assert inspection._cache["at"] == 0.0
