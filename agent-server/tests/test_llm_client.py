"""LLM 클라이언트 설정 테스트"""
import pytest
from unittest.mock import AsyncMock, Mock

from llm.client import LLMClient


def _client_with_response(monkeypatch, timeout_env=None):
    if timeout_env is None:
        monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    else:
        monkeypatch.setenv("LLM_TIMEOUT_SECONDS", timeout_env)
    llm = LLMClient()
    create = AsyncMock(return_value=Mock(choices=[Mock(message=Mock(content="ok"))]))
    llm.client = Mock(chat=Mock(completions=Mock(create=create)))
    return llm, create


@pytest.mark.asyncio
async def test_default_timeout_allows_slow_local_models(monkeypatch):
    llm, create = _client_with_response(monkeypatch)
    assert await llm.chat([{"role": "user", "content": "hi"}], model="m") == "ok"
    assert create.call_args.kwargs["timeout"] == 600.0


@pytest.mark.asyncio
async def test_timeout_is_configurable(monkeypatch):
    llm, create = _client_with_response(monkeypatch, "1200")
    await llm.chat([{"role": "user", "content": "hi"}], model="m")
    assert create.call_args.kwargs["timeout"] == 1200.0
