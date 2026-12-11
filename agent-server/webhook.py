"""
GitHub 웹훅 서명 검증
X-Hub-Signature-256 HMAC-SHA256 검증
"""

import hashlib
import hmac
import os


def verify_github_signature(payload: bytes, signature: str, secret: str) -> bool:
    """
    GitHub 웹훅 서명 검증
    
    Args:
        payload: 요청 본문 (bytes)
        signature: X-Hub-Signature-256 헤더 값 (sha256=...)
        secret: GITHUB_WEBHOOK_SECRET
    
    Returns:
        bool: 서명 유효 여부
    """
    if not secret:
        # 시크릿이 없으면 검증 건너뛰기 (개발 모드)
        return True
    
    if not signature:
        return False
    
    # sha256= 접두사 제거
    if signature.startswith('sha256='):
        signature = signature[7:]
    
    # HMAC-SHA256 계산
    expected = hmac.new(
        secret.encode('utf-8'),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    # 타이밍 공격 방지를 위해 constant-time 비교
    return hmac.compare_digest(expected, signature)


def verify_webhook_request(body: bytes, signature_header: str) -> bool:
    """
    웹훅 요청 검증 (환경변수에서 시크릿 조회)
    
    Args:
        body: 요청 본문 (bytes)
        signature_header: X-Hub-Signature-256 헤더 값
    
    Returns:
        bool: 서명 유효 여부
    
    Raises:
        ValueError: GITHUB_WEBHOOK_SECRET이 설정되지 않은 경우
    """
    secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    
    if not secret:
        # 시크릿이 없으면 에러 (운영 환경에서는 필수)
        raise ValueError("GITHUB_WEBHOOK_SECRET이 설정되지 않았습니다")
    
    return verify_github_signature(body, signature_header, secret)
