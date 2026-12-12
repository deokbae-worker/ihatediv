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
