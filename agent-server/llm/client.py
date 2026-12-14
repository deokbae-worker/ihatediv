"""
ihatediv LLM Client
OpenAI 호환 API 클라이언트 (LM Studio / Ollama)
지수 백오프 재시도 로직 포함
"""

import os
import time
import asyncio
from openai import AsyncOpenAI, APIError, APITimeoutError, RateLimitError
from typing import List, Dict, Any
from logger import get_logger

# print 대신 구조화 로거로 남겨 logs/backend.log에서 찾을 수 있게 한다
logger = get_logger("llm")


class LLMClient:
    """LLM API 클라이언트 (재시도 로직 포함)"""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0):
        self.base_url = os.getenv(
            "LLM_BASE_URL",
            "http://localhost:1234/v1"  # LM Studio 기본값
        )
        self.api_key = os.getenv("LLM_API_KEY", "lm-studio")  # 로컬이므로 더미
        self.client = AsyncOpenAI(base_url=self.base_url, api_key=self.api_key)
        self.max_retries = max_retries
        self.timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "600"))
        # 문서 여러 개나 긴 코드는 4096토큰을 넘어 잘리므로 기본을 넉넉히 둔다 (생각하기를 켠 모델은 생각 토큰도 포함)
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "16384"))
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.7"))
        self.base_delay = base_delay
    
    async def chat(self, messages: List[Dict[str, str]], model: str = None) -> str:
        """채팅 완료 (지수 백오프 재시도)"""
        if model is None:
            model = os.getenv("DEFAULT_MODEL", "qwen2.5-coder-32b")
        
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                # 비동기 클라이언트로 호출해 응답 대기 중에도 이벤트 루프(WebSocket·API)가 멈추지 않게 한다
                response = await self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    # 로컬 모델은 JIT 로드(수십 초)와 긴 답변(수 분)이 있어 넉넉히 둔다. 환경변수로 조절
                    timeout=self.timeout
                )
                
                return response.choices[0].message.content
                
            except RateLimitError as e:
                # Rate limit 오류: 지수 백오프로 재시도
                last_error = e
                delay = self.base_delay * (2 ** attempt)
                logger.warning(f"Rate limit 초과. {delay}초 후 재시도 ({attempt + 1}/{self.max_retries})...")
                await asyncio.sleep(delay)
                
            except APITimeoutError as e:
                # 타임아웃 오류: 재시도
                last_error = e
                delay = self.base_delay * (2 ** attempt)
                logger.warning(f"타임아웃 발생. {delay}초 후 재시도 ({attempt + 1}/{self.max_retries})...")
                await asyncio.sleep(delay)
                
            except APIError as e:
                # 다른 API 오류: 즉시 실패 (재시도 불가)
                raise Exception(f"LLM API 오류: {e}")
        
        # 모든 재시도 실패
        raise Exception(f"LLM API 호출 실패 ({self.max_retries}회 시도): {last_error}")
    
    async def chat_with_system(self, system: str, user: str, model: str = None) -> str:
        """시스템 프롬프트 포함 채팅"""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]
        
        return await self.chat(messages, model)
