"""
ihatediv LLM Client
OpenAI 호환 API 클라이언트 (LM Studio / Ollama)
"""

import os
from openai import OpenAI
from typing import List, Dict, Any


class LLMClient:
    """LLM API 클라이언트"""
    
    def __init__(self):
        self.base_url = os.getenv(
            "LLM_BASE_URL",
            "http://localhost:1234/v1"  # LM Studio 기본값
        )
        self.api_key = os.getenv("LLM_API_KEY", "lm-studio")  # 로컬이므로 더미
        self.client = OpenAI(base_url=self.base_url, api_key=self.api_key)
    
    async def chat(self, messages: List[Dict[str, str]], model: str = None) -> str:
        """채팅 완료"""
        if model is None:
            model = os.getenv("DEFAULT_MODEL", "qwen2.5-coder-32b")
        
        response = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7,
            max_tokens=4096
        )
        
        return response.choices[0].message.content
    
    async def chat_with_system(self, system: str, user: str, model: str = None) -> str:
        """시스템 프롬프트 포함 채팅"""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]
        
        return await self.chat(messages, model)