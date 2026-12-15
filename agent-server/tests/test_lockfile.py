"""package.json이 바뀌면 커밋 전에 잠금 파일을 다시 만드는지 (모델은 잠금 파일을 못 만든다)"""
import subprocess
from pathlib import Path
from unittest.mock import patch

import workspace


def _repo(tmp_path: Path) -> Path:
    for cmd in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"], ["git", "config", "user.name", "t"]):
        subprocess.run(cmd, cwd=tmp_path, check=True)
    (tmp_path / "package.json").write_text('{"dependencies": {}}')
    (tmp_path / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tmp_path, check=True)
    return tmp_path


def _fake_pnpm(calls, write=None):
    real_run = workspace._run

    def run(cmd, cwd):
        if cmd[0] == "pnpm":
            calls.append(cmd)
            if write:
                (Path(cwd) / "pnpm-lock.yaml").write_text(write)
            return ""
        return real_run(cmd, cwd)
    return run


def test_out_of_sync_lockfile_is_refreshed_without_scripts(tmp_path):
    """앞 커밋에서 package.json만 바뀐 PR도 맞춘다 (잠금 파일이 바뀌면 그 이름을 돌려준다)"""
    repo = _repo(tmp_path)
    calls = []
    with patch.object(workspace, "_run", side_effect=_fake_pnpm(calls, write="lockfileVersion: '9.0'\nx: 1\n")):
        assert workspace.refresh_lockfile(repo) == "pnpm-lock.yaml"
    assert calls == [["pnpm", "install", "--lockfile-only", "--ignore-scripts"]]


def test_lockfile_already_in_sync_returns_none(tmp_path):
    repo = _repo(tmp_path)
    with patch.object(workspace, "_run", side_effect=_fake_pnpm([])):
        assert workspace.refresh_lockfile(repo) is None


def test_lockfile_failure_does_not_block_commit(tmp_path):
    repo = _repo(tmp_path)
    real_run = workspace._run

    def failing(cmd, cwd):
        if cmd[0] == "pnpm":
            raise workspace.WorkspaceError("네트워크 오류")
        return real_run(cmd, cwd)

    with patch.object(workspace, "_run", side_effect=failing):
        assert workspace.refresh_lockfile(repo) is None


import pytest
from unittest.mock import AsyncMock, Mock


@pytest.mark.asyncio
async def test_fix_pull_request_pushes_lockfile_only_without_llm(tmp_path):
    """CI가 실패했고 잠금 파일만 맞추면 되는 PR은 모델을 부르지 않고 바로 푸시한다"""
    from agents.development import DevelopmentAgent
    llm = Mock(chat=AsyncMock())
    agent = DevelopmentAgent(llm, Mock(get_issue=Mock(return_value={"title": "t", "body": ""})))
    agent.workspace = Mock()
    with patch.object(agent, "_checkout_for_fix", return_value=tmp_path), \
         patch("agents.development.refresh_lockfile", return_value="pnpm-lock.yaml"):
        ok = await agent.fix_pull_request("o/r", "agent/issue-7-x", 7, ["verify 실패"], [])
    assert ok is True
    llm.chat.assert_not_awaited()
    agent.workspace.push_branch.assert_called_once()
