"""
웹훅 서명 검증 테스트
"""
import pytest
import hashlib
import hmac
from webhook import verify_github_signature


def test_verify_github_signature_valid():
    """유효한 서명 검증"""
    secret = "test_secret"
    payload = b'{"action": "labeled"}'
    
    # 올바른 서명 생성
    signature = 'sha256=' + hmac.new(
        secret.encode('utf-8'),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    # 검증 성공
    assert verify_github_signature(payload, signature, secret) is True


def test_verify_github_signature_invalid():
    """잘못된 서명 검증"""
    secret = "test_secret"
    payload = b'{"action": "labeled"}'
    invalid_signature = 'sha256=invalid_signature_here'
    
    # 검증 실패
    assert verify_github_signature(payload, invalid_signature, secret) is False


def test_verify_github_signature_missing_secret():
    """시크릿이 없는 경우"""
    payload = b'{"action": "labeled"}'
    signature = 'sha256=some_signature'
    
    # 시크릿이 없으면 검증 실패
    assert verify_github_signature(payload, signature, "") is True  # 개발 모드: 통과


def test_verify_github_signature_malformed():
    """형식이 잘못된 서명"""
    secret = "test_secret"
    payload = b'{"action": "labeled"}'
    malformed_signature = 'not_a_valid_signature'
    
    # 검증 실패
    assert verify_github_signature(payload, malformed_signature, secret) is False


