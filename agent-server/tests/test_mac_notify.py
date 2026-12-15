"""맥 알림: 점검 심각·작업 멈춤·QA 확인 필요를 알림 센터로 보내고, 같은 알림은 반복하지 않는지"""
from unittest.mock import patch

import mac_notify


def _enable(monkeypatch):
    monkeypatch.setenv("MAC_NOTIFY", "1")
    monkeypatch.setattr(mac_notify.sys, "platform", "darwin")
    mac_notify._sent.clear()


def test_sends_once_within_dedup_window(monkeypatch):
    _enable(monkeypatch)
    with patch("mac_notify.subprocess.Popen") as popen:
        assert mac_notify.notify("작업 멈춤: r#1", "자동 배포를 멈췄어요", key="stop:r#1") is True
        assert mac_notify.notify("작업 멈춤: r#1", "또", key="stop:r#1") is False
    assert popen.call_count == 1
    script = popen.call_args.args[0][2]
    assert 'subtitle "작업 멈춤: r#1"' in script and 'with title "ihatediv"' in script


def test_quotes_are_escaped_for_applescript(monkeypatch):
    _enable(monkeypatch)
    with patch("mac_notify.subprocess.Popen") as popen:
        mac_notify.notify("t", 'say "hi" \\ end\n다음 줄')
    assert 'display notification "say \\"hi\\" \\\\ end 다음 줄"' in popen.call_args.args[0][2]


def test_disabled_sends_nothing(monkeypatch):
    monkeypatch.setenv("MAC_NOTIFY", "0")
    with patch("mac_notify.subprocess.Popen") as popen:
        assert mac_notify.notify("t", "m") is False
    popen.assert_not_called()


import pytest
from unittest.mock import AsyncMock, Mock


@pytest.mark.asyncio
async def test_qa_request_notifies_boss():
    """QA 확인을 요청하면 대표에게 맥 알림을 보낸다"""
    from orchestrator import Orchestrator, Stage, Task
    orch = Orchestrator()
    task = Task(stage=Stage.QA, issue_number=32, repo_owner="o", repo_name="CineHouse")
    with patch("approval.get_approval_queue", return_value=Mock()), \
         patch("websocket.manager.broadcast", new=AsyncMock()), \
         patch.object(orch.github, "add_comment"), \
         patch("orchestrator.mac_notify.notify") as notify:
        await orch._request_qa_check(task, "o/CineHouse")
    assert notify.call_args.args[0] == "QA 확인 필요: CineHouse#32"
