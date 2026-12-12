"""
ihatediv 외부 알림
Slack, 이메일 등 외부 채널로 상태 알림 전송

이메일 알림: SMTP 설정 필요 (EMAIL_SMTP_SERVER, EMAIL_USERNAME, etc.)
"""

import os
import json
import asyncio
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, Optional, List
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


class EmailProvider(NotificationProvider):
    """이메일 알림 (SMTP)"""
    
    def __init__(self):
        self.smtp_server = os.getenv("EMAIL_SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("EMAIL_SMTP_PORT", "587"))
        self.username = os.getenv("EMAIL_USERNAME", "")
        self.password = os.getenv("EMAIL_PASSWORD", "")
        self.from_email = os.getenv("EMAIL_FROM", "noreply@ihatediv.com")
        
        # recipients: 쉼표로 구분된 이메일 목록
        recipients_str = os.getenv("EMAIL_RECIPIENTS", "")
        self.recipients: List[str] = [r.strip() for r in recipients_str.split(",") if r.strip()]
    
    @property
    def is_enabled(self) -> bool:
        """이메일 설정 완료 여부"""
        return bool(self.smtp_server and self.username and self.recipients)
    
    async def send(self, message: str, level: str = "info") -> bool:
        """이메일로 알림 전송"""
        if not self.is_enabled:
            return False
        
        # level별 제목
        subject_prefix = {"info": "[INFO]", "warning": "[WARNING]", "error": "[ERROR]"}
        subject = f"{subject_prefix.get(level, '[INFO]')} ihatediv 알림"

        # HTML + 텍스트 조합 본문
        body_text = f"[ihatediv] {message}"
        body_html = f"""
        <div style="font-family: sans-serif; line-height: 1.5;">
          <h2 style="color: #333;">[ihatediv] {level.upper()} 알림</h2>
          <p>{message}</p>
        </div>
        """

        try:
            # SMTP 연결 및 전송 (동기, 별도 스레드에서 실행 권장)
            with smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(self.username, self.password)
                
                # 메일 생성
                msg = MIMEMultipart('alternative')
                msg['Subject'] = subject
                msg['From'] = self.from_email
                msg['To'] = ', '.join(self.recipients)
                msg['Reply-To'] = self.from_email
                msg['X-Priority'] = '1 (Highest)' if level == "error" else '3 (Normal)'
                
                # 텍스트 + HTML 동시 전송 (클라이언트 호환성)
                part1 = MIMEText(body_text, 'plain', 'utf-8')
                part2 = MIMEText(body_html, 'html', 'utf-8')
                msg.attach(part1)
                msg.attach(part2)

                # 전송
                server.sendmail(self.from_email, self.recipients, msg.as_string())
                print(f"이메일 전송 성공: {len(self.recipients)}명")
                return True
                
        except Exception as e:
            print(f"이메일 전송 실패: {e}")
            return False
    
    async def test_connection(self) -> bool:
        """SMTP 연결 테스트"""
        if not self.is_enabled:
            return False
        
        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=5) as server:
                server.noop()  # 연결만 확인
            return True
        except Exception as e:
            print(f"SMTP 연결 실패: {e}")
            return False
    
    async def send_approval_request(self, issue_number: int, repo: str, requester: str, reason: str) -> bool:
        """승인 요청 이메일 (ID/비밀번호 없이, 제목과 본문만 사용)"""
        subject = f"[ihatediv] 승인 요청: 이슈 #{issue_number}"
        body = f"""
승인 요청이 도착했습니다.

이슈: #{issue_number}
저장소: {repo}
요청자: {requester}
사유: {reason}

대시보드에서 승인 또는 거부할 수 있습니다.

-- ihatediv 자동화 시스템
"""
        
        return await self._send_email(subject, body)
    
    async def send_approval_result(self, issue_number: int, repo: str, approved: bool, reviewer: str, comment: str) -> bool:
        """승인/거부 결과 알림 이메일"""
        status = "✅ 승인" if approved else "❌ 거부"
        subject = f"[ihatediv] {status}: 이슈 #{issue_number}"
        
        body = f"""승인/거부 결정이 완료되었습니다.

이슈: #{issue_number}
저장소: {repo}
결정자: {reviewer}
상태: {status}

{f"사유: {comment}" if comment else "(사유 없음)"}

-- ihatediv 자동화 시스템
"""
        
        return await self._send_email(subject, body)
    
    async def _send_email(self, subject: str, body: str) -> bool:
        """이메일 전송 (내부용)"""
        if not self.is_enabled:
            return False
        
        try:
            msg = MIMEMultipart()
            msg['Subject'] = subject
            msg['From'] = self.from_email
            msg['To'] = ', '.join(self.recipients)
            
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=10) as server:
                if self.smtp_port == 587:
                    server.starttls()
                server.login(self.username, self.password)
                server.sendmail(self.from_email, self.recipients, msg.as_string())
            
            return True
            
        except Exception as e:
            print(f"이메일 전송 실패: {e}")
            return False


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
        return await self.send("테스트 알림입니다", level="info")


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
        # Email (SMTP)
        email_user = os.getenv("EMAIL_USERNAME", "")
        email_password = os.getenv("EMAIL_PASSWORD", "")
        email_recipients = os.getenv("EMAIL_RECIPIENTS", "")
        
        if email_user and email_recipients:
            self.providers["email"] = EmailProvider()
        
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
        status = "성공" if success else "실패"
        message = f"이슈 #{issue_number} {status} (단계: {stage})"
        
        await self.send(message, level="info" if success else "error")
    
    async def send_agent_result(self, agent_name: str, success: bool, duration_ms: int):
        """에이전트 실행 결과 알림"""
        status = "성공" if success else "실패"
        message = f"[{agent_name}] {status} ({duration_ms}ms)"
        
        await self.send(message, level="info" if success else "error")
    
    async def send_approval_request(self, issue_number: int, repo: str, requester: str, reason: str) -> Dict[str, bool]:
        """승인 요청 알림 (이메일 + Slack)"""
        message = f"승인 요청: 이슈 #{issue_number} ({repo})\n사유: {reason}"
        
        # 모든 제공자에게 동시 전송
        return await self.send(message, level="warning")
    
    async def send_approval_result(self, issue_number: int, repo: str, approved: bool, reviewer: str, comment: str) -> Dict[str, bool]:
        """승인/거부 결과 알림"""
        status = "승인" if approved else "거부"
        message = f"승인/거부 결정: 이슈 #{issue_number} - {status}"
        
        if comment:
            message += f"\n사유: {comment}"
        
        return await self.send(message, level="info")
    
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
            # 기존 이벤트 루프에서 _task로 실행
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, manager.send(message, level))
                return future.result()
        else:
            return loop.run_until_complete(manager.send(message, level))
    except RuntimeError:
        # 이벤트 루프 없으면 새로 생성
        return asyncio.run(manager.send(message, level))
