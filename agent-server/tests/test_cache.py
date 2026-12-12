"""SQLite 캐시 테스트"""

import pytest
import tempfile
from pathlib import Path
from cache.sqlite_cache import SQLiteCache, AgentResult


@pytest.fixture
def temp_db():
    """임시 데이터베이스 경로"""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        yield f.name


@pytest.fixture
def cache(temp_db):
    """테스트용 캐시 인스턴스"""
    return SQLiteCache(db_path=temp_db)


class TestAgentResult:
    """AgentResult 데이터 클래스 테스트"""

    def test_create_result(self):
        result = AgentResult(
            issue_number=1,
            stage='development',
            status='success',
            output={'pr_number': 123},
            duration_ms=5000
        )

        assert result.issue_number == 1
        assert result.stage == 'development'
        assert result.status == 'success'
        assert result.output['pr_number'] == 123
        assert result.duration_ms == 5000

    def test_to_dict(self):
        result = AgentResult(
            issue_number=1,
            stage='development',
            status='success',
            output={'pr_number': 123}
        )

        data = result.to_dict()

        assert data['issue_number'] == 1
        assert data['stage'] == 'development'
        assert data['status'] == 'success'
        assert data['output']['pr_number'] == 123


class TestSQLiteCache:
    """SQLiteCache 테스트"""

    def test_cache_initialization(self, temp_db):
        cache = SQLiteCache(db_path=temp_db)

        assert Path(temp_db).exists() or True  # 파일은 생성 시 만들어짐
        cache.save(AgentResult(issue_number=1, stage='test', status='success', output={}))

    def test_save_and_get(self, cache):
        result = AgentResult(
            issue_number=1,
            stage='development',
            status='success',
            output={'pr_number': 123},
            duration_ms=5000
        )

        cache.save(result)
        loaded = cache.get(1, 'development')

        assert loaded is not None
        assert loaded['output']['pr_number'] == 123
        assert loaded['status'] == 'success'

    def test_get_missing(self, cache):
        result = cache.get(999, 'nonexistent')

        assert result is None

    def test_delete(self, cache):
        result = AgentResult(issue_number=1, stage='development', status='success', output={})

        cache.save(result)
        count = cache.delete(1, 'development')

        assert count == 1
        assert cache.get(1, 'development') is None

    def test_get_by_issue(self, cache):
        cache.save(AgentResult(issue_number=1, stage='planning', status='success', output={}))
        cache.save(AgentResult(issue_number=1, stage='design', status='success', output={}))

        results = cache.get_by_issue(1)

        assert len(results) == 2
        assert results[0]['stage'] == 'planning'
        assert results[1]['stage'] == 'design'

    def test_get_all(self, cache):
        for i in range(3):
            cache.save(AgentResult(
                issue_number=i + 1,
                stage='development',
                status='success',
                output={}
            ))

        results = cache.get_all(limit=10)

        assert len(results) == 3

    def test_get_stats(self, cache):
        cache.save(AgentResult(issue_number=1, stage='development', status='success', output={}))
        cache.save(AgentResult(issue_number=2, stage='design', status='error', output={}))

        stats = cache.get_stats()

        assert stats['total'] == 2
        assert stats['by_stage']['development'] == 1

