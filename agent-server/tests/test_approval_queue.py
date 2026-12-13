"""승인 큐 테스트: 재요청, 취소, 저장소 저장, 구 DB 마이그레이션"""
from approval import ApprovalQueue


def test_rerequest_resets_to_pending(tmp_path):
    """승인된 이슈가 다시 확인 단계에 오면 새 요청이 대기 상태로 시작한다"""
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(1, "confirm")
    queue.respond_to_approval(1, "confirm", approved=True)
    assert queue.is_approved(1, "confirm")

    queue.request_approval(1, "confirm")
    assert queue.get_approval_status(1, "confirm")["status"] == "pending"


def test_cancel_only_affects_pending(tmp_path):
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(2, "confirm")
    queue.cancel_approval(2, "confirm")
    assert queue.get_approval_status(2, "confirm")["status"] == "cancelled"
    assert queue.get_pending_approvals() == []

    queue.request_approval(3, "confirm")
    queue.respond_to_approval(3, "confirm", approved=True)
    queue.cancel_approval(3, "confirm")
    assert queue.get_approval_status(3, "confirm")["status"] == "approved"


def test_approval_stores_repo(tmp_path):
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(3, "confirm", "o/other")
    assert queue.get_approval_status(3)["repo"] == "o/other"
    assert queue.get_pending_approvals()[0]["repo"] == "o/other"


def test_old_db_without_repo_column_is_migrated(tmp_path):
    import sqlite3
    db = str(tmp_path / "old.db")
    conn = sqlite3.connect(db)
    conn.execute("""CREATE TABLE approval_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT, issue_number INTEGER NOT NULL,
        stage TEXT NOT NULL DEFAULT 'deploy', status TEXT NOT NULL DEFAULT 'pending',
        requested_at TEXT NOT NULL, responded_at TEXT, response_comment TEXT,
        retry_count INTEGER DEFAULT 0, UNIQUE(issue_number, stage))""")
    conn.commit(); conn.close()

    queue = ApprovalQueue(db_path=db)
    queue.request_approval(4, "confirm", "o/r")
    assert queue.get_approval_status(4)["repo"] == "o/r"
