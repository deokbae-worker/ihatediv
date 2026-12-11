"""
FastAPI 엔드포인트 테스트
"""
import pytest
from fastapi.testclient import TestClient
from main import app


@pytest.fixture
def client():
    """테스트 클라이언트 픽스처"""
    return TestClient(app)


def test_root_endpoint(client):
    """루트 엔드포인트 테스트"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ihatediv Agent Server"


def test_health_endpoint(client):
    """헬스 체크 엔드포인트 테스트"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_update_stage_invalid_input(client):
    """잘못된 입력으로 단계 변경 시도"""
    response = client.post("/api/update-stage", json={})
    assert response.status_code == 400


def test_update_stage_invalid_stage(client):
    """유효하지 않은 단계명"""
    response = client.post("/api/update-stage", json={
        "issue_id": 1,
        "stage": "invalid-stage"
    })
    assert response.status_code == 400
