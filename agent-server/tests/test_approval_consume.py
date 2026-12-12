"""승인 소진 테스트: 한 번 승인한 배포가 다음 배포를 자동 통과시키지 않는다"""
from approval import ApprovalQueue


def test_consumed_approval_requires_new_request(tmp_path):
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(1, "deploy")
    queue.respond_to_approval(1, "deploy", approved=True)
    assert queue.is_approved(1)

    queue.consume_approval(1, "deploy")
    assert not queue.is_approved(1)

    # 다시 요청하면 대기 상태로 돌아간다
    queue.request_approval(1, "deploy")
    assert queue.get_approval_status(1)["status"] == "pending"


def test_consume_ignores_non_approved(tmp_path):
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(2, "deploy")
    queue.consume_approval(2, "deploy")
    assert queue.get_approval_status(2)["status"] == "pending"


def test_approval_stores_repo(tmp_path):
    queue = ApprovalQueue(db_path=str(tmp_path / "a.db"))
    queue.request_approval(3, "deploy", "o/other")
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
    queue.request_approval(4, "deploy", "o/r")
    assert queue.get_approval_status(4)["repo"] == "o/r"
