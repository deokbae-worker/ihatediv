"""
FastAPI 엔드포인트 테스트
"""
import os
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

# 테스트용 API Key (auth.py의 기본값과 동일하게 설정)
TEST_API_KEY = "test-api-key-for-unit-tests"
os.environ["IHATEDIV_API_KEY"] = TEST_API_KEY

from main import app


@pytest.fixture
def client():
    """테스트 클라이언트 픽스처"""
    return TestClient(app)


@pytest.fixture
def auth_headers():
    """인증 헤더 픽스처"""
    return {"X-API-Key": TEST_API_KEY}


MOCK_HEALTHY_STATUS = {
    "status": "healthy",
    "timestamp": 0,
    "components": {
        "llm": {"status": "healthy"},
        "github": {"status": "healthy"},
    },
}


def test_root_endpoint(client):
    """루트 엔드포인트 테스트"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ihatediv Agent Server"


def test_health_endpoint(client):
    """헬스 체크 엔드포인트 테스트 (외부 의존성은 목킹)"""
    with patch("main.get_health_status", return_value=MOCK_HEALTHY_STATUS):
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_health_endpoint_degraded(client):
    """일부 컴포넌트 실패 시 503 반환"""
    degraded = {
        "status": "degraded",
        "timestamp": 0,
        "components": {
            "llm": {"status": "healthy"},
            "github": {"status": "unhealthy"},
        },
    }
    with patch("main.get_health_status", return_value=degraded):
        response = client.get("/health")
    assert response.status_code == 503


def test_update_stage_invalid_input(client, auth_headers):
    """잘못된 입력으로 단계 변경 시도"""
    response = client.post("/api/update-stage", json={}, headers=auth_headers)
    assert response.status_code == 400


def test_update_stage_invalid_stage(client, auth_headers):
    """유효하지 않은 단계명"""
    response = client.post("/api/update-stage", json={
        "issue_id": 1,
        "stage": "invalid-stage"
    }, headers=auth_headers)
    assert response.status_code == 400
