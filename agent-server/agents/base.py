"""
ihatediv Agent Base Interface
모든 에이전트가 상속받을 기본 클래스
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import os


class BaseAgent(ABC):
    """에이전트 기본 클래스"""
    
    def __init__(self, llm_client, github_client):
        self.llm = llm_client
        self.github = github_client
        self.model = os.getenv("AGENT_MODEL", "qwen2.5-coder-32b")
    
    @abstractmethod
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행 (서브클래스에서 구현)"""
        pass
    
    @abstractmethod
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증 (서브클래스에서 구현)"""
        pass
    
    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행 (검증 포함)"""
        result = await self.execute(task)
        
        if not await self.validate_output(task, result):
            raise ValueError("Agent output validation failed")
        
        return result
    
    def _build_prompt(self, system: str, user: str) -> list:
        """프롬프트 구성"""
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]