"""푸시 전 검사: CI와 같은 순서로 Docker 안에서 돌리고, 실패하면 모델이 고친 뒤 다시 검사하는지"""
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest

import local_check


def _pkg(tmp_path: Path, scripts: dict, lockfile: str = "pnpm-lock.yaml") -> Path:
    (tmp_path / "package.json").write_text(json.dumps({"scripts": scripts}))
    (tmp_path / lockfile).write_text("x")
    return tmp_path


def test_script_runs_install_then_only_existing_scripts_in_ci_order(tmp_path):
    repo = _pkg(tmp_path, {"build": "next build", "lint": "eslint .", "dev": "next dev"})
    script = local_check.check_script(repo)
    assert "pnpm install --frozen-lockfile" in script
    assert script.index("pnpm lint") < script.index("pnpm build")
    assert "typecheck" not in script and "pnpm dev" not in script


def test_source_is_mounted_read_only_into_named_container(tmp_path):
    repo = _pkg(tmp_path, {"test": "vitest run"}, "package-lock.json")
    cmd = local_check.docker_command(repo, "ihatediv-check-x")
    mount = cmd[cmd.index("--mount") + 1]
    assert mount.endswith(",dst=/src,readonly") and "npm ci" in cmd[-1]
    # 시간이 초과되면 이 이름으로 컨테이너를 지운다
    assert cmd[cmd.index("--name") + 1] == "ihatediv-check-x"


def test_staged_source_excludes_git_and_secrets(tmp_path):
    """컨테이너에는 .git(토큰이 든 origin 주소)과 .env를 뺀 사본만 넘긴다. 커밋 전 새 파일과 .env.example은 넘긴다"""
    import subprocess
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://x-access-token:ghp_FAKE@github.com/o/r.git"], cwd=repo, check=True)
    for name, text in {"package.json": "{}", ".env": "TOKEN=1", "apps/.env.local": "x", ".env.example": "TOKEN=", "src/new.ts": "x"}.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    staged = local_check.stage_source(repo)
    try:
        files = sorted(str(p.relative_to(staged)) for p in staged.rglob("*") if p.is_file())
        assert files == [".env.example", "package.json", "src/new.ts"]
        assert not any("ghp_FAKE" in p.read_text() for p in staged.rglob("*") if p.is_file())
    finally:
        import shutil
        shutil.rmtree(staged)


def test_broken_package_json_is_a_check_failure(tmp_path, monkeypatch):
    """깨진 package.json은 예외가 아니라 검사 실패로 돌려줘 모델이 고치게 한다"""
    import subprocess
    monkeypatch.setenv("LOCAL_CHECK", "1")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "package.json").write_text("{")
    with patch("local_check.shutil.which", return_value="/usr/bin/docker"):
        ok, report = local_check.run(tmp_path)
    assert not ok and "package.json" in report


def test_skips_when_disabled(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCAL_CHECK", "0")
    assert local_check.run(_pkg(tmp_path, {"lint": "x"})) == (True, "")


def test_docker_daemon_problem_is_not_a_code_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCAL_CHECK", "1")
    failed = Mock(returncode=125, stdout="", stderr="Cannot connect to the Docker daemon at unix:///var/run/docker.sock")
    repo = _pkg(tmp_path, {"lint": "x"})
    with patch("local_check.shutil.which", return_value="/usr/bin/docker"), \
         patch("local_check.stage_source", return_value=repo), patch("local_check.shutil.rmtree"), \
         patch("local_check.subprocess.run", return_value=failed):
        assert local_check.run(repo) == (True, "")


@pytest.mark.asyncio
async def test_failed_check_is_fixed_by_model_then_pushed(tmp_path):
    """검사가 실패하면 출력을 모델에게 보여 주고, 고친 뒤 다시 검사해 통과하면 푸시한다"""
    from agents.development import DevelopmentAgent
    agent = DevelopmentAgent(Mock(), Mock())
    agent.workspace = Mock()
    agent._ask = AsyncMock(return_value="===FILE: package.json===\n{}\n===END_FILE===")
    checks = iter([(False, "Error: Cannot find module scripts/noop.mjs"), (True, "")])
    with patch.object(agent, "_prepare_branch", return_value=tmp_path), \
         patch("agents.development.local_check.enabled", return_value=True), \
         patch("agents.development.local_check.run", side_effect=lambda _p: next(checks)), \
         patch("agents.development.refresh_lockfile", return_value=None):
        changed = await agent._publish("o", "r", "", "b", [{"path": "a.ts", "content": "x"}], "feat: x", False, "역할")
    assert changed == ["a.ts", "package.json"]
    assert "noop.mjs" in agent._ask.await_args.args[0][1]["content"]
    agent.workspace.push_branch.assert_called_once()
