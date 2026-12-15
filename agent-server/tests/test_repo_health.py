"""저장소 점검 판정 규칙과 점검 API 테스트"""

from datetime import datetime, timezone
from unittest.mock import patch

from repo_health import assess

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def snap(**over):
    base = {
        "repo": "o/r", "url": "u", "default_branch": "main", "release": "v1.2.0", "changelog_version": "1.2.0",
        "open_pulls": [], "latest_pull": None, "ci": "success", "ci_failures": [],
        "dependabot_config": True, "dependabot_alerts": {"critical": 0, "high": 0, "medium": 0, "low": 0},
    }
    return {**base, **over}


def test_clean_repo_is_normal():
    r = assess(snap(), NOW)
    assert (r["level"], r["findings"], r["version"]) == ("정상", [], "1.2.0")


def test_ci_failure_and_high_alerts_are_critical():
    r = assess(snap(ci="failure", ci_failures=["frontend"], dependabot_alerts={"critical": 1, "high": 2, "medium": 0, "low": 0}), NOW)
    assert r["level"] == "심각"
    assert [f["level"] for f in r["findings"]] == ["심각", "심각"]
    assert "frontend" in r["findings"][0]["text"] and "3건" in r["findings"][1]["text"]


def test_missing_ci_and_release_are_warnings():
    r = assess(snap(ci="none", changelog_version="1.3.0"), NOW)
    assert r["level"] == "경고"
    assert any("CI 검사가 없습니다" in f["text"] for f in r["findings"])
    assert any("1.3.0의 릴리스가 없습니다" in f["text"] for f in r["findings"])


def test_disabled_dependabot_and_stale_pr_are_notices_sorted_by_level():
    pulls = [{"number": 5, "created_at": "2026-12-01T00:00:00+00:00"}, {"number": 6, "created_at": "2026-12-14T00:00:00+00:00"}]
    r = assess(snap(dependabot_alerts=None, dependabot_config=False, open_pulls=pulls, ci="none"), NOW)
    assert r["level"] == "경고" and r["open_pull_count"] == 2
    assert [f["level"] for f in r["findings"]] == ["경고", "주의", "주의", "주의"]
    assert any("#5" in f["text"] and "#6" not in f["text"] for f in r["findings"])


def test_repo_health_api_inspects_owned_repos_and_caches(monkeypatch):
    """프로필 저장소와 제외 목록(ihatediv)은 빼고 점검하며, 결과는 캐시하고 refresh=true면 새로 읽는다. 한 저장소가 실패해도 나머지는 보인다"""
    from fastapi.testclient import TestClient
    import main
    from routers import inspection
    monkeypatch.setenv("IHATEDIV_API_KEY", "k")
    inspection._cache.update(at=0.0, body=None)
    repos = [{"name": "a", "full_name": "o/a", "private": False}, {"name": "b", "full_name": "o/b", "private": False},
             {"name": "o", "full_name": "o/o", "private": False}, {"name": "ihatediv", "full_name": "o/ihatediv", "private": False}]

    def fake_snapshot(name):
        if name == "o/b":
            raise RuntimeError("권한 없음")
        return snap(repo=name, ci="failure")
    with patch.object(main.orchestrator.github, "get_repos", return_value=repos), \
         patch.object(main.orchestrator.github, "repo_snapshot", side_effect=fake_snapshot) as snapshot:
        client = TestClient(main.app)
        body = client.get("/api/repo-health", headers={"X-API-Key": "k"}).json()
        client.get("/api/repo-health", headers={"X-API-Key": "k"})
        assert snapshot.call_count == 2
        client.get("/api/repo-health?refresh=true", headers={"X-API-Key": "k"})
        assert snapshot.call_count == 4
    assert [(r["repo"], r["level"]) for r in body["repos"]] == [("o/a", "심각"), ("o/b", "경고")]
    assert "권한 없음" in body["repos"][1]["findings"][0]["text"]
    inspection._cache.update(at=0.0, body=None)
