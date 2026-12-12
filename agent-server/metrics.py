"""
에이전트 실행 메트릭 추적
실행 시간, 토큰 사용량, 성공/실패 여부 등 구조화된 메트릭 수집
"""

import time
from typing import Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class AgentMetrics:
    """에이전트 실행 메트릭"""
    agent_name: str
    action: str  # execute, validate, retry 등
    status: str  # success, error, timeout
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None

    # LLM 사용량 (선택)
    prompt_tokens: int = 0
    completion_tokens: int = 0

    # 에러 정보 (선택)
    error_type: Optional[str] = None
    error_message: Optional[str] = None

    def end(self):
        """종료 시간 기록"""
        self.end_time = time.time()

    @property
    def duration_ms(self) -> int:
        """실행 시간 (ms)"""
        end = self.end_time or time.time()
        return int((end - self.start_time) * 1000)

    @property
    def total_tokens(self) -> int:
        """총 토큰 사용량"""
        return self.prompt_tokens + self.completion_tokens

    def to_dict(self) -> Dict[str, Any]:
        """Dict 형식으로 반환"""
        return {
            'agent': self.agent_name,
            'action': self.action,
            'status': self.status,
            'duration_ms': self.duration_ms,
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'error_type': self.error_type,
            'error_message': self.error_message[:200] if self.error_message else None
        }


class MetricsTracker:
    """메트릭 추적 및 집계"""

    def __init__(self):
        self._metrics: list[AgentMetrics] = []

    def create(self, agent_name: str, action: str) -> AgentMetrics:
        """새 메트릭 인스턴스 생성"""
        return AgentMetrics(agent_name=agent_name, action=action)

    def record(self, metrics: AgentMetrics):
        """메트릭 기록"""
        self._metrics.append(metrics)

        # 요청이 많을 때 메모리 절약 (최근 1000개만 유지)
        if len(self._metrics) > 1000:
            self._metrics = self._metrics[-500:]

    def get_stats(self) -> Dict[str, Any]:
        """전체 통계"""
        if not self._metrics:
            return {'total': 0, 'by_agent': {}, 'by_status': {}}

        by_agent: Dict[str, int] = {}
        by_status: Dict[str, int] = {}
        total_duration = 0

        for m in self._metrics:
            by_agent[m.agent_name] = by_agent.get(m.agent_name, 0) + 1
            by_status[m.status] = by_status.get(m.status, 0) + 1
            total_duration += m.duration_ms

        avg_duration = total_duration / len(self._metrics)

        return {
            'total': len(self._metrics),
            'by_agent': by_agent,
            'by_status': by_status,
            'total_duration_ms': total_duration,
            'avg_duration_ms': round(avg_duration, 1)
        }


# 전역 메트릭 인스턴스 (싱글턴)
_tracker: Optional[MetricsTracker] = None


def get_metrics() -> MetricsTracker:
    """전역 메트릭 인스턴스 반환"""
    global _tracker
    if _tracker is None:
        _tracker = MetricsTracker()
    return _tracker


def track_agent(agent_name: str, action: str):
    """데코레이터 없이 간단히 사용"""
    return get_metrics().create(agent_name, action)
