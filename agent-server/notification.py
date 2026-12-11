"""
ihatediv 외부 알림
Slack, 이메일 등 외부 채널로 상태 알림 전송
"""

import os
import json
import asyncio
from typing import Dict, Any, Optional
from abc import ABC, abstractmethod


class NotificationProvider(ABC):
    """알림 제공자 인터페이스"""
    
    @abstractmethod
    async def send(self, message: str, level: str = "info") -> bool:
        """알림 전송"""
        pass
    
    @abstractmethod
    async def test_connection(self) -> bool:
        """연결 테스트"""
        pass


class WebhookProvider(NotificationProvider):
    """웹훅 알림 (Slack, Discord, etc.)"""
    
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
    
    async def send(self, message: str, level: str = "info") -> bool:
        """웹훅으로 알림 전송"""
        if not self.webhook_url:
            return False
        
        payload = {
            "text": f"[{level.upper()}] ihatediv: {message}",
            "level": level,
            "timestamp": asyncio.get_event_loop().time()
        }
        
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.webhook_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    return response.status == 200
        except Exception as e:
            print(f"웹훅 전송 실패: {e}")
            return False
    
    async def test_connection(self) -> bool:
        """연결 테스트"""
        return await self.send("测试通知", level="info")


class SlackProvider(NotificationProvider):
    """Slack 알림 (Webhook URL)"""
    
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
    
    async def send(self, message: str, level: str = "info") -> bool:
        """Slack으로 알림 전송"""
        if not self.webhook_url:
            return False
        
        # Slack 메시지 형식
        color = {"info": "#36a64f", "warning": "#ffa500", "error": "#ff0000"}
        payload = {
            "text": f"ihatediv: {message}",
            "attachments": [{
                "color": color.get(level, "#36a64f"),
                "text": message,
                "ts": int(asyncio.get_event_loop().time())
            }]
        }
        
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.webhook_url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    return response.status == 200
        except Exception as e:
            print(f"Slack 전송 실패: {e}")
            return False
    
    async def test_connection(self) -> bool:
        """연결 테스트"""
        return await self.send("테스트 알림입니다", level="info")


class NotificationManager:
    """알림 관리자를 통한 통합 알림 전송"""
    
    def __init__(self):
        self.providers: Dict[str, NotificationProvider] = {}
        self._load_providers()
    
    def _load_providers(self):
        """환경변수에서 알림 제공자 로드"""
        # Slack (Webhook)
        slack_url = os.getenv("SLACK_WEBHOOK_URL", "")
        if slack_url:
            self.providers["slack"] = SlackProvider(slack_url)
        
        # 일반 웹훅
        webhook_url = os.getenv("WEBHOOK_URL", "")
        if webhook_url and "SLACK_WEBHOOK_URL" not in os.environ:
            self.providers["webhook"] = WebhookProvider(webhook_url)
    
    def is_enabled(self) -> bool:
        """알림 설정 여부"""
        return len(self.providers) > 0
    
    async def send(self, message: str, level: str = "info") -> Dict[str, bool]:
        """모든 제공자에게 알림 전송"""
        results = {}
        
        for name, provider in self.providers.items():
            try:
                success = await provider.send(message, level)
                results[name] = success
            except Exception as e:
                results[name] = False
                print(f"알림 전송 실패 ({name}): {e}")
        
        return results
    
    async def send_stage_update(self, stage: str, issue_number: int, success: bool):
        """단계 변경 알림"""
        status = "✅ 성공" if success else "❌ 실패"
        message = f"이슈 #{issue_number} {status} (단계: {stage})"
        
        await self.send(message, level="info" if success else "error")
    
    async def send_agent_result(self, agent_name: str, success: bool, duration_ms: int):
        """에이전트 실행 결과 알림"""
        status = "✅" if success else "❌"
        message = f"{status} [{agent_name}] {duration_ms}ms"
        
        await self.send(message, level="info" if success else "error")
    
    async def test(self) -> Dict[str, bool]:
        """모든 제공자 연결 테스트"""
        results = {}
        
        for name, provider in self.providers.items():
            try:
                results[name] = await provider.test_connection()
            except Exception as e:
                results[name] = False
        
        return results


# 전역 알림 관리자
_manager: Optional[NotificationManager] = None

def get_notification_manager() -> NotificationManager:
    """알림 관리자 싱글턴 반환"""
    global _manager
    if _manager is None:
        _manager = NotificationManager()
    return _manager

def send_notification(message: str, level: str = "info") -> bool:
    """기본 알림 전송"""
    manager = get_notification_manager()
    if not manager.is_enabled():
        return False
    
    # 이벤트 루프가 없으면 동기 실행, 있으면 비동기 실행
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 기존 이벤트 루프에서_task로 실행
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, manager.send(message, level))
                return future.result()
        else:
            return loop.run_until_complete(manager.send(message, level))
    except RuntimeError:
        # 이벤트 루프 없으면 새로 생성
        return asyncio.run(manager.send(message, level))
