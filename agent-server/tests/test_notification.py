"""알림 재시도 큐 단위 테스트"""

import os
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from notification import NotificationRetryQueue, NotificationManager


class TestNotificationRetryQueue:
    """NotificationRetryQueue 클래스 테스트"""

    def test_init(self):
        """큐 초기화 테스트"""
        queue = NotificationRetryQueue()
        assert queue.pending_count() == 0
        assert len(queue._pending) == 0

    def test_add(self):
        """메시지 추가 테스트"""
        queue = NotificationRetryQueue()
        
        queue.add("test message", "info")
        assert queue.pending_count() == 1
        
        # 중복 추가 방지 테스트
        queue.add("test message", "info")
        assert queue.pending_count() == 1  # 여전히 1개만

    def test_add_different_levels(self):
        """다른 레벨의 동일 메시지 테스트"""
        queue = NotificationRetryQueue()
        
        queue.add("test message", "info")
        queue.add("test message", "error")
        
        assert queue.pending_count() == 2  # 레벨이 다르면 별개로 처리

    def test_delay_for(self):
        """지수 백오프 지연 시간 계산 테스트"""
        queue = NotificationRetryQueue()
        
        # 1초, 2초, 4초...
        assert queue._delay_for(0) == 1.0
        assert queue._delay_for(1) == 2.0
        assert queue._delay_for(2) == 4.0
        assert queue._delay_for(3) == 8.0

    @pytest.mark.asyncio
    async def test_process_pending_success(self):
        """대기 중인 메시지 처리 성공 테스트"""
        queue = NotificationRetryQueue()
        mock_manager = Mock()
        mock_manager._broadcast = AsyncMock(return_value=True)
        
        queue.add("test message", "info")
        # next_attempt_at을 과거로 설정하여 즉시 처리 가능하게
        queue._pending[0]["next_attempt_at"] = 0
        
        result = await queue.process_pending(mock_manager)
        
        assert result["success"] == 1
        assert result["failed"] == 0
        assert queue.pending_count() == 0  # 모두 처리됨
        mock_manager._broadcast.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_pending_max_retries(self):
        """최대 재시도 초과 테스트"""
        queue = NotificationRetryQueue()
        mock_manager = Mock()
        mock_manager._broadcast = AsyncMock(return_value=False)  # 계속 실패
        
        queue.add("test message", "info")
        
        # 최대 재시도 횟수(3)를 초과할 때까지 시도
        for i in range(4):  # 4번 시도 (1초, 2초, 4초, 8초...)
            # next_attempt_at을 과거로 설정
            if queue._pending:
                queue._pending[0]["next_attempt_at"] = 0
            await queue.process_pending(mock_manager)
        
        # 4번째 시도에서 최대 횟수 초과로 폐기
        assert queue.pending_count() == 0

    @pytest.mark.asyncio
    async def test_process_pending_mixed(self):
        """성공과 실패가 혼합된 테스트 (두 메시지, 첫 번째는 실패→재시도 큐 유지)"""
        queue = NotificationRetryQueue()
        mock_manager = Mock()

        # 첫 번째 호출은 실패(False), 두 번째 호출은 성공(True)
        call_count = 0

        async def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return call_count > 1  # 두 번째 호출부터 성공

        mock_manager._broadcast = AsyncMock(side_effect=side_effect)

        queue.add("message1", "info")
        queue.add("message2", "info")
        # 두 메시지 모두 즉시 처리 가능하게
        for item in queue._pending:
            item["next_attempt_at"] = 0

        result = await queue.process_pending(mock_manager)

        assert result["success"] == 1  # message2만 성공
        assert result["failed"] == 0  # 실패한 것은 다음 주기에 다시 시도 (폐기 아님)
        assert queue.pending_count() == 1  # 실패한 message1이 큐에 유지됨


class TestNotificationManager:
    """NotificationManager 클래스 테스트"""

    def test_load_providers(self):
        """제공자 로드 테스트"""
        with patch.dict(os.environ, {'SLACK_WEBHOOK_URL': 'https://example.com'}):
            manager = NotificationManager()
            assert 'slack' in manager.providers

    def test_is_enabled(self):
        """알림 설정 여부 테스트"""
        with patch.dict(os.environ, {'SLACK_WEBHOOK_URL': 'https://example.com'}):
            manager = NotificationManager()
            assert manager.is_enabled() is True

    @pytest.mark.asyncio
    async def test_send(self):
        """알림 전송 테스트: 제공자에게 send가 호출되고 결과를 반환한다"""
        with patch.dict(os.environ, {'SLACK_WEBHOOK_URL': 'https://example.com'}):
            manager = NotificationManager()

            # slack 제공자를 목킹으로 교체 (전송 성공 시뮬레이션)
            mock_provider = AsyncMock()
            mock_provider.send.return_value = True
            manager.providers['slack'] = mock_provider

            result = await manager.send('test', 'info')

            assert result == {'slack': True}
            mock_provider.send.assert_called_once_with('test', 'info')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
