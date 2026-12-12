"""
ihatediv 승인 메커니즘
배포 전 사용자 승인을 위한 큐 관리 및 상태 저장
"""

import os
import json
import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path


class ApprovalQueue:
    """승인 대기열 관리 (SQLite 기반)"""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.getenv(
            "APPROVAL_DB_PATH",
            Path(__file__).resolve().parent / "approval_queue.db"
        )
        self._init_db()

    def _init_db(self):
        """데이터베이스 초기화"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS approval_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    issue_number INTEGER NOT NULL,
                    stage TEXT NOT NULL DEFAULT 'deploy',
                    status TEXT NOT NULL DEFAULT 'pending',
                    requested_at TEXT NOT NULL,
                    responded_at TEXT,
                    response_comment TEXT,
                    UNIQUE(issue_number, stage)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_approval_status 
                ON approval_queue(status)
            """)
            conn.commit()

    def request_approval(self, issue_number: int, stage: str = "deploy") -> Dict[str, Any]:
        """승인 요청 생성"""
        now = datetime.utcnow().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            # 기존 요청이 있으면 업데이트, 없으면 생성
            conn.execute("""
                INSERT INTO approval_queue (issue_number, stage, status, requested_at)
                VALUES (?, ?, 'pending', ?)
                ON CONFLICT(issue_number, stage) 
                DO UPDATE SET status = 'pending', requested_at = ?
            """, (issue_number, stage, now, now))
            conn.commit()

        return {
            "issue_number": issue_number,
            "stage": stage,
            "status": "pending",
            "requested_at": now
        }

    def get_pending_approvals(self) -> List[Dict[str, Any]]:
        """대기 중인 승인 요청 목록 (FIFO)"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM approval_queue 
                WHERE status = 'pending'
                ORDER BY requested_at ASC
            """)
            rows = cursor.fetchall()

        return [dict(row) for row in rows]

    def respond_to_approval(self, issue_number: int, stage: str, approved: bool, comment: str = "") -> Dict[str, Any]:
        """승인/거부 응답 처리"""
        now = datetime.utcnow().isoformat()
        status = "approved" if approved else "rejected"

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE approval_queue 
                SET status = ?, responded_at = ?, response_comment = ?
                WHERE issue_number = ? AND stage = ?
            """, (status, now, comment, issue_number, stage))
            conn.commit()

        return {
            "issue_number": issue_number,
            "stage": stage,
            "status": status,
            "responded_at": now,
            "comment": comment
        }

    def get_approval_status(self, issue_number: int, stage: str = "deploy") -> Optional[Dict[str, Any]]:
        """특정 이슈/단계의 승인 상태 조회"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM approval_queue 
                WHERE issue_number = ? AND stage = ?
            """, (issue_number, stage))
            row = cursor.fetchone()

        return dict(row) if row else None

    def is_approved(self, issue_number: int, stage: str = "deploy") -> bool:
        """승인 여부 확인"""
        approval = self.get_approval_status(issue_number, stage)
        return approval is not None and approval["status"] == "approved"

    def reject_approval(self, issue_number: int, stage: str = "deploy", comment: str = "") -> Dict[str, Any]:
        """승인 거부 (자동 재시도 로직에서 사용)"""
        return self.respond_to_approval(issue_number, stage, approved=False, comment=comment)

    def get_history(self, issue_number: int, limit: int = 10) -> List[Dict[str, Any]]:
        """이슈별 승인/거부 히스토리"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM approval_queue 
                WHERE issue_number = ?
                ORDER BY requested_at DESC
                LIMIT ?
            """, (issue_number, limit))
            rows = cursor.fetchall()

        return [dict(row) for row in rows]


# 전역 인스턴스
_queue: Optional[ApprovalQueue] = None


def get_approval_queue() -> ApprovalQueue:
    """전역 승인 큐 인스턴스 반환"""
    global _queue
    if _queue is None:
        _queue = ApprovalQueue()
    return _queue
