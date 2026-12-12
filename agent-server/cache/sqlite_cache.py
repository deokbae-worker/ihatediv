"""
SQLite 기반 에이전트 결과 캐시
이슈별 단계별 결과를 영구 저장하고, 재시도 시 컨텍스트로 로드
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional


class AgentResult:
    """에이전트 결과 데이터 클래스"""

    def __init__(
        self,
        issue_number: int,
        stage: str,
        status: str,
        output: Dict[str, Any],
        duration_ms: int = 0
    ):
        self.issue_number = issue_number
        self.stage = stage
        self.status = status  # success, error, timeout
        self.output = output
        self.duration_ms = duration_ms
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            'issue_number': self.issue_number,
            'stage': self.stage,
            'status': self.status,
            'output': self.output,
            'duration_ms': self.duration_ms,
            'timestamp': self.timestamp
        }


class SQLiteCache:
    """SQLite 기반 에이전트 결과 캐시"""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            # 기본 경로: agent-server/cache/agent_results.db
            base_dir = Path(__file__).resolve().parent.parent
            db_path = str(base_dir / "cache" / "agent_results.db")

        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """데이터베이스 초기화"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agent_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    issue_number INTEGER NOT NULL,
                    stage TEXT NOT NULL,
                    status TEXT NOT NULL,
                    output TEXT NOT NULL,
                    duration_ms INTEGER DEFAULT 0,
                    timestamp TEXT NOT NULL,

                    UNIQUE(issue_number, stage)
                )
            """)

            # 인덱스 추가 (조회 성능 향상)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_issue_stage
                ON agent_results(issue_number, stage)
            """)

    def save(self, result: AgentResult) -> None:
        """결과 저장 (upsert)"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_results
                (issue_number, stage, status, output, duration_ms, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    result.issue_number,
                    result.stage,
                    result.status,
                    json.dumps(result.output, ensure_ascii=False),
                    result.duration_ms,
                    result.timestamp
                )
            )

    def get(self, issue_number: int, stage: str) -> Optional[Dict[str, Any]]:
        """특정 이슈·단계의 결과 조회"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT output, status, duration_ms, timestamp
                FROM agent_results
                WHERE issue_number = ? AND stage = ?
                """,
                (issue_number, stage)
            ).fetchone()

        if row is None:
            return None

        return {
            'output': json.loads(row[0]),
            'status': row[1],
            'duration_ms': row[2],
            'timestamp': row[3]
        }

    def get_by_issue(self, issue_number: int) -> List[Dict[str, Any]]:
        """특정 이슈의 모든 단계 결과 조회"""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT stage, status, output, duration_ms, timestamp
                FROM agent_results
                WHERE issue_number = ?
                ORDER BY timestamp ASC
                """,
                (issue_number,)
            ).fetchall()

        return [
            {
                'stage': row[0],
                'status': row[1],
                'output': json.loads(row[2]),
                'duration_ms': row[3],
                'timestamp': row[4]
            }
            for row in rows
        ]

    def get_all(self, limit: int = 100) -> List[Dict[str, Any]]:
        """전체 결과 조회 (최 recent first)"""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT issue_number, stage, status, output, duration_ms, timestamp
                FROM agent_results
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [
            {
                'issue_number': row[0],
                'stage': row[1],
                'status': row[2],
                'output': json.loads(row[3]),
                'duration_ms': row[4],
                'timestamp': row[5]
            }
            for row in rows
        ]

    def delete(self, issue_number: int, stage: Optional[str] = None) -> int:
        """결과 삭제 (stage가 없으면 이슈의 모든 결과 삭제)"""
        with sqlite3.connect(self.db_path) as conn:
            if stage:
                cursor = conn.execute(
                    "DELETE FROM agent_results WHERE issue_number = ? AND stage = ?",
                    (issue_number, stage)
                )
            else:
                cursor = conn.execute(
                    "DELETE FROM agent_results WHERE issue_number = ?",
                    (issue_number,)
                )

            return cursor.rowcount

    def get_stats(self) -> Dict[str, Any]:
        """통계 조회"""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM agent_results").fetchone()[0]

            by_stage = {}
            rows = conn.execute(
                "SELECT stage, COUNT(*) FROM agent_results GROUP BY stage"
            ).fetchall()
            for stage, count in rows:
                by_stage[stage] = count

            by_status = {}
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM agent_results GROUP BY status"
            ).fetchall()
            for status, count in rows:
                by_status[status] = count

        return {
            'total': total,
            'by_stage': by_stage,
            'by_status': by_status
        }


# 전역 캐시 인스턴스 (싱글턴)
_cache_instance: Optional[SQLiteCache] = None


def get_cache() -> SQLiteCache:
    """전역 캐시 인스턴스 반환"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = SQLiteCache()
    return _cache_instance
