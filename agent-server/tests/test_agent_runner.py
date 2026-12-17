import pytest
"""에이전트 실행기: OpenCode를 컨테이너에서 돌리고, 사본의 변경(수정·새 파일·삭제·이름 바꿈)을 작업 폴더에 반영하는지"""
import subprocess
from pathlib import Path
from unittest.mock import patch

import agent_runner


def _git(cwd: Path, *args: str):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _repo(path: Path, files: dict) -> Path:
    path.mkdir()
    _git(path, "init", "-q")
    _git(path, "config", "user.email", "t@t")
    _git(path, "config", "user.name", "t")
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    _git(path, "add", "-A")
    _git(path, "commit", "-qm", "base")
    return path


def test_apply_back_copies_changes_and_deletions_but_not_ignored(tmp_path):
    """바뀐·새 파일은 복사하고, 지운 파일은 지우고, 이름 바꾼 파일은 옮긴다. node_modules 같은 무시 파일은 가져오지 않는다"""
    files = {".gitignore": "node_modules/\n", "a.ts": "old", "gone.ts": "x", "old-name.ts": "same"}
    repo = _repo(tmp_path / "repo", files)
    staged = _repo(tmp_path / "staged", files)
    (staged / "a.ts").write_text("new")
    (staged / "src").mkdir()
    (staged / "src" / "new.ts").write_text("added")
    (staged / "gone.ts").unlink()
    (staged / "node_modules").mkdir()
    (staged / "node_modules" / "x.js").write_text("dep")
    _git(staged, "mv", "old-name.ts", "renamed.ts")

    changed = agent_runner.apply_back(staged, repo)

    assert (repo / "a.ts").read_text() == "new" and (repo / "src" / "new.ts").read_text() == "added"
    assert not (repo / "gone.ts").exists() and not (repo / "old-name.ts").exists() and (repo / "renamed.ts").exists()
    assert not (repo / "node_modules").exists()
    assert set(changed) == {"a.ts", "src/new.ts", "gone.ts", "old-name.ts", "renamed.ts"}


def test_config_allows_tools_but_denies_commit_and_push():
    cfg = agent_runner.opencode_config("qwen4-35b-a3b-mlx")
    assert cfg["model"] == "lmstudio/qwen4-35b-a3b-mlx"
    rules = {(r["action"], r["resource"]): r["effect"] for r in cfg["permissions"]}
    assert rules[("shell", "*")] == "allow" and rules[("edit", "*")] == "allow"
    assert rules[("shell", "git commit *")] == "deny" and rules[("shell", "git push *")] == "deny"


def test_script_makes_base_commit_installs_then_runs_opencode():
    script = agent_runner.run_script("pnpm")
    assert script.index("git commit -qm base") < script.index("pnpm install --frozen-lockfile") < script.index("opencode run")


def test_disabled_without_docker(monkeypatch):
    monkeypatch.setenv("AGENT_RUNNER", "1")
    with patch("agent_runner.shutil.which", return_value=None):
        assert agent_runner.enabled() is False


def test_designer_gets_browser_tool_without_code_mode():
    """디자이너(gemma)에게만 브라우저 도구를 주고, 코드 모드는 끈다 (도구를 직접 부르게)"""
    assert "mcp" not in agent_runner.opencode_config("qwen", "developer")
    server = agent_runner.opencode_config("google/gemma-4-26b-a4b", "designer")["mcp"]["servers"]["playwright"]
    assert server["codemode"] is False and server["command"][0] == "playwright-mcp" and "--headless" in server["command"]


def test_final_answer_takes_last_reply_without_thoughts():
    log = "\n".join([
        "> build · gemma", "→ Read /task/shots/a.png",
        "> build · gemma", "<thought>", "속으로 생각", "</thought>", "", "# 디자인 문서", "- 색: 검정",
    ])
    assert agent_runner.final_answer(log) == "# 디자인 문서\n- 색: 검정"


def test_final_answer_is_empty_when_last_step_was_a_tool_call():
    assert agent_runner.final_answer("> build · gemma\n$ ls /task\nout.log") == ""
    assert agent_runner.final_answer("설치 로그만 있음") == ""


def test_run_retries_once_when_model_failed_to_load(monkeypatch):
    monkeypatch.setattr(agent_runner, "LOAD_RETRY_SECONDS", 0)
    failed = agent_runner.RunResult(False, "Error: Failed to load model \"g\"")
    done = agent_runner.RunResult(True, "끝", ["a.ts"])
    with patch.object(agent_runner, "_run_once", side_effect=[failed, done]) as once:
        assert agent_runner.run(Path("."), "작업", "m") is done
    assert once.call_count == 2
    # 다른 실패는 다시 하지 않는다
    with patch.object(agent_runner, "_run_once", return_value=agent_runner.RunResult(False, "검사 실패")) as once:
        agent_runner.run(Path("."), "작업", "m")
    assert once.call_count == 1


def test_designer_script_nudges_once_when_no_result():
    script = agent_runner.run_script("pnpm", "designer")
    assert "opencode run --continue" in script and "/task/result.md" in script
    # 개발자는 결과 재촉이 없고, 서버의 바로잡는 지시가 있을 때만 이어 간다
    assert "/task/result.md" not in agent_runner.run_script("pnpm")


def test_script_links_task_dir_for_relative_paths_and_hides_it_from_git():
    script = agent_runner.run_script("pnpm", "designer")
    assert "ln -sfn /task /app/task" in script and ".git/info/exclude" in script


def test_cleanup_removes_only_old_leftovers(tmp_path):
    import os, time
    old, new = tmp_path / ".agent-cfg-old", tmp_path / ".check-repo-new"
    old.mkdir(), new.mkdir()
    past = time.time() - agent_runner.TIMEOUT_SECONDS - 3600
    os.utime(old, (past, past))
    agent_runner._cleanup_stale(tmp_path)
    assert not old.exists() and new.exists()


def test_reviewer_gets_browser_and_app_started_before_opencode():
    script = agent_runner.run_script("pnpm", "reviewer")
    assert script.index("nohup pnpm run dev") < script.index('opencode run "$(cat /task/task.txt)"')
    assert "nohup" not in agent_runner.run_script("pnpm", "designer")
    assert "playwright" in agent_runner.opencode_config("g", "reviewer")["mcp"]["servers"]


def test_reviewer_app_gets_dummy_values_for_empty_env_vars(tmp_path):
    """검수용 개발 서버에는 .env.example의 빈 변수를 가짜 값으로 채운다 (CineHouse: 환경변수가 없어 오류 화면만 보고 검수 실패)"""
    (tmp_path / ".env.example").write_text(
        "# 설명\nNEXT_PUBLIC_SUPABASE_URL=\nNEXT_PUBLIC_SUPABASE_ANON_KEY=\nPORT=3000\n", encoding="utf-8"
    )
    out = subprocess.run(["sh", "-c", f"{agent_runner.DUMMY_ENV}\nenv"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert "NEXT_PUBLIC_SUPABASE_URL=https://example.com" in out
    assert "NEXT_PUBLIC_SUPABASE_ANON_KEY=dummy" in out
    # 값이 이미 있는 변수는 건드리지 않는다
    assert "PORT=dummy" not in out
    script = agent_runner.run_script("pnpm", "reviewer")
    assert script.index(agent_runner.DUMMY_ENV) < script.index("nohup pnpm run dev")
    # .env.example이 없어도 실패하지 않는다
    assert subprocess.run(["sh", "-c", agent_runner.DUMMY_ENV], cwd=tmp_path / "..", capture_output=True).returncode == 0


def test_designer_roles_use_smaller_context_than_developer():
    dev = agent_runner.opencode_config("q")["providers"]["lmstudio"]["models"]["q"]["limit"]
    rev = agent_runner.opencode_config("g", "reviewer")["providers"]["lmstudio"]["models"]["g"]["limit"]
    assert rev["context"] < dev["context"] and rev["context"] <= 32768


def test_final_answer_strips_thought_tag_broken_by_newline():
    log = "> build · g\n<thought\n>\n생각\n</thought>\n# 결과"
    assert agent_runner.final_answer(log) == "# 결과"


def test_timeout_keeps_changes_made_so_far(tmp_path, monkeypatch):
    """시간이 다 돼도 그때까지 바꾼 파일은 가져온다"""
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(agent_runner.local_check, "stage_source", lambda p: tmp_path / "staged")
    (tmp_path / "staged").mkdir()
    monkeypatch.setattr(agent_runner.local_check, "package_manager", lambda p: "pnpm")
    monkeypatch.setattr(agent_runner, "RUN_LOGS", tmp_path / "logs")
    monkeypatch.setattr(agent_runner, "apply_back", lambda staged, repo_path: ["src/a.ts"])

    monkeypatch.setattr(agent_runner, "_watch", lambda cmd, cfg, role: False)
    monkeypatch.setattr(agent_runner.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0))
    result = agent_runner._run_once(repo, "작업", "m", "developer")
    assert result.changed == ["src/a.ts"] and not result.ok and "끝내지 못했습니다" in result.summary


def test_script_continues_same_conversation_when_server_steers():
    script = agent_runner.run_script("pnpm")
    assert "/task/steer" in script and 'opencode run --continue "$(cat /task/steer.now)"' in script


@pytest.mark.parametrize("lines, idle, elapsed, expected", [
    (["$ cat node_modules/a/x.js", "$ sed -n 1,9p node_modules/a/y.js", "$ grep x node_modules/b"], 0, 60, "dig"),
    (["$ pnpm exec prettier --check a.md"] * 4, 0, 60, "format"),
    (["✗ pnpm test failed"] * 3, 0, 60, "repeat"),
    (["→ Read a.ts"], 600, 700, "no_write"),
    (["← Write a.ts"], 0, 1900, "time"),
    (["→ Read a.ts", "← Write a.ts"], 30, 120, ""),
])
def test_detect_stray(lines, idle, elapsed, expected):
    assert agent_runner.detect_stray(lines, idle, elapsed, set()) == expected


def test_detect_stray_uses_each_reason_once():
    assert agent_runner.detect_stray(["→ Read a"], 600, 700, {"no_write"}) == ""
