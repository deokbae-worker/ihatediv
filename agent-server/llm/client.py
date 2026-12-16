"""
ihatediv LLM Client
OpenAI 호환 API 클라이언트 (LM Studio / Ollama)
지수 백오프 재시도 로직 포함
"""

import os
import re
import asyncio
import subprocess
import shutil
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from openai import AsyncOpenAI, APIError, APITimeoutError, RateLimitError
from typing import List, Dict, Optional, Tuple
from logger import get_logger

# print 대신 구조화 로거로 남겨 logs/backend.log에서 찾을 수 있게 한다
logger = get_logger("llm")


def _is_load_failure(error: Exception) -> bool:
    """LM Studio가 모델을 올리다 실패한 오류인지 (다른 모델로 바꾸는 도중 겹치면 생긴다: 잠시 뒤 다시 하면 된다)"""
    text = str(error)
    return "Failed to load model" in text or "Engine protocol startup was aborted" in text


# 한국어·영어가 아닌 글자(키릴, 한자, 일본 가나, 아랍, 태국 문자). 모델이 한국어 글에 섞어 쓰는 일이 있어 응답에서 지운다
_FOREIGN = re.compile(r"[\u0400-\u04FF\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\uFF66-\uFF9F\u0600-\u06FF\u0E00-\u0E7F]+")


def strip_foreign(text: str) -> str:
    """응답에서 다른 나라 글자를 지운다 (예: "금す" → "금", "인пут" → "인")"""
    return _FOREIGN.sub("", text)


def with_today(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """system 지시문 끝에 오늘 날짜(한국 시간)를 붙인다. 모델은 오늘을 몰라 문서 날짜를 지어내기 때문이다"""
    today = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
    note = f"\n\n오늘 날짜는 {today}(한국 시간)입니다. 문서의 기준 일자·작성일·일정은 이 날짜를 기준으로 씁니다."
    if messages and messages[0].get("role") == "system":
        return [{**messages[0], "content": messages[0]["content"] + note}, *messages[1:]]
    return [{"role": "system", "content": note.strip()}, *messages]


# 모델을 쓰는 모든 일(LLM 호출, OpenCode 실행)이 함께 쓰는 잠금. 64GB 맥에 두 모델이 함께 올라가지 못해
# 기획 모델과 개발 모델을 동시에 부르면 LM Studio의 모델 적재가 중단된다 (OpenCode 실행기는 스레드에서 잡는다)
MODEL_LOCK = threading.Lock()


def free_other_models(model: str) -> None:
    """다른 모델이 올라와 있으면 내린다. 64GB 맥에 gemma(15.6GB)와 qwen(32GB)이 함께 못 올라가
    LM Studio가 새 모델 적재를 중단하는 일이 있었다(CineHouse #9 두 번째 실패). lms가 없거나 실패하면 그냥 넘어간다"""
    if os.getenv("LLM_FREE_OTHER_MODELS", "1") == "0":
        return
    lms = shutil.which("lms") or os.path.expanduser("~/.lmstudio/bin/lms")
    try:
        out = subprocess.run([lms, "ps", "--json"], capture_output=True, text=True, timeout=30).stdout
        loaded = [m.get("identifier") or m.get("modelKey") or "" for m in json.loads(out or "[]")]
        if any(name != model for name in loaded):
            subprocess.run([lms, "unload", "--all"], capture_output=True, timeout=120)
            logger.info(f"다른 모델을 내렸습니다({', '.join(loaded)}) → {model}")
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        logger.warning(f"모델 정리를 하지 못했습니다(그대로 진행): {e}")


async def hold_model_lock() -> None:
    """MODEL_LOCK을 이벤트 루프를 막지 않고 잡는다 (기다리는 중 취소돼도 잠금이 새지 않게 직접 시도한다)"""
    while not MODEL_LOCK.acquire(blocking=False):
        await asyncio.sleep(1)


class LLMClient:
    """LLM API 클라이언트 (재시도 로직 포함)"""

    # 모든 LLM 호출을 한 번에 하나씩 보낸다. LM Studio는 JIT로 모델을 바꿔 올리는데,
    # 대기열 작업(기획 모델)과 PR 수정(개발 모델)이 동시에 다른 모델을 부르면 적재가 중단되어 실패한다.
    # 잠금은 이벤트 루프마다 따로 만든다 (테스트처럼 루프가 바뀌어도 안전하게)
    _lock: Optional[Tuple[asyncio.AbstractEventLoop, asyncio.Lock]] = None

    @classmethod
    def _call_lock(cls) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        if cls._lock is None or cls._lock[0] is not loop:
            cls._lock = (loop, asyncio.Lock())
        return cls._lock[1]
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0):
        self.base_url = os.getenv(
            "LLM_BASE_URL",
            "http://localhost:1234/v1"  # LM Studio 기본값
        )
        self.api_key = os.getenv("LLM_API_KEY", "lm-studio")  # 로컬이므로 더미
        self.client = AsyncOpenAI(base_url=self.base_url, api_key=self.api_key)
        self.max_retries = max_retries
        # 32768토큰을 초당 약 58토큰으로 만들면 9분 반쯤 걸리므로 대기 한도를 그보다 넉넉히 둔다
        self.timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "1200"))
        # 생각하기를 끌 수 없는 개발 모델은 생각에만 16384토큰을 다 써 본문이 비는 일이 있어 기본을 32768로 둔다 (생각 토큰 포함)
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "32768"))
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.7"))
        self.base_delay = base_delay
        # 모델 적재 실패 뒤 기다리는 시간(초): 앞 모델이 내려가고 새 모델이 올라갈 여유
        self.load_retry_delay = float(os.getenv("LLM_LOAD_RETRY_SECONDS", "10"))
        # 본문 없이 생각만 이 시간(초)을 넘기면 끊는다. 생각하기를 끌 수 없는 모델이 한도(32768토큰, 약 8분 반)까지
        # 생각만 하다 빈손으로 끝나는 일이 잦아, 일찍 끊고 호출한 쪽이 "짧게 생각하라"며 다시 묻게 한다. 0이면 끄기
        self.think_limit = float(os.getenv("LLM_THINK_LIMIT_SECONDS", "150"))
    
    async def chat(self, messages: List[Dict[str, str]], model: str = None) -> str:
        """채팅 완료 (지수 백오프 재시도)"""
        if model is None:
            model = os.getenv("DEFAULT_MODEL", "qwen2.5-coder-32b")
        
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                # 비동기 클라이언트로 호출해 응답 대기 중에도 이벤트 루프(WebSocket·API)가 멈추지 않게 한다
                async with self._call_lock():
                    await hold_model_lock()
                    try:
                        await asyncio.to_thread(free_other_models, model)
                        content = await self._stream(model, messages)
                    finally:
                        MODEL_LOCK.release()
                return strip_foreign(content) if content else content
                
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
                # 모델 적재 실패는 모델 전환이 겹친 일시 오류라 잠시 뒤 다시 한다 (다른 API 오류는 즉시 실패)
                if not _is_load_failure(e):
                    raise Exception(f"LLM API 오류: {e}")
                last_error = e
                delay = self.load_retry_delay * (attempt + 1)
                logger.warning(f"모델 적재 실패. {delay}초 후 재시도 ({attempt + 1}/{self.max_retries}): {e}")
                await asyncio.sleep(delay)
        
        # 모든 재시도 실패
        raise Exception(f"LLM API 호출 실패 ({self.max_retries}회 시도): {last_error}")
    
    async def _stream(self, model: str, messages: List[Dict[str, str]]) -> str:
        """응답을 조각으로 받아 본문을 모은다. 본문 없이 생각만 think_limit초를 넘기면 끊고 빈 문자열을 돌려준다"""
        stream = await self.client.chat.completions.create(
            model=model,
            messages=with_today(messages),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
            # 로컬 모델은 JIT 로드(수십 초)와 긴 답변(수 분)이 있어 넉넉히 둔다. 환경변수로 조절
            timeout=self.timeout,
        )
        parts: List[str] = []
        finish = None
        started = time.monotonic()
        try:
            async for chunk in stream:
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                if choice.delta and choice.delta.content:
                    parts.append(choice.delta.content)
                if choice.finish_reason:
                    finish = choice.finish_reason
                if self.think_limit and not parts and time.monotonic() - started > self.think_limit:
                    # 연결을 끊으면 LM Studio도 생성을 멈춘다
                    logger.warning(f"본문 없이 생각만 {int(self.think_limit)}초를 넘겨 끊었습니다 (모델: {model})")
                    return ""
        finally:
            await stream.close()
        content = "".join(parts)
        # 생각만 하다 한도에 걸려 본문이 비면 원인을 로그에 남긴다 (호출한 쪽은 빈 응답으로 실패를 알린다)
        if not content.strip() and finish == "length":
            logger.warning(f"출력 한도({self.max_tokens}토큰)에 걸려 본문 없이 끝났습니다 (모델: {model})")
        return content

    async def chat_with_system(self, system: str, user: str, model: str = None) -> str:
        """시스템 프롬프트 포함 채팅"""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]
        
        return await self.chat(messages, model)
