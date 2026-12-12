import type { WebSocketStatus } from '../hooks/useWebSocket';

interface ConnectionStatusProps extends WebSocketStatus {
  /** 상태 표시 위치: 'inline' (헤더용) 또는 'floating' (우하단 플로팅) */
  variant?: 'inline' | 'floating';
}

/**
 * WebSocket 연결 상태 표시 컴포넌트
 * - 연결됨: 초록 점 + "실시간"
 * - 재연결 중: 노란색 점 + 시도 횟수/남은 시간
 * - 끊김: 빨간색 점 + "연결 끊김"
 */
// 연결은 App에서 한 번만 만들고, 이 컴포넌트는 받은 상태만 표시한다 (탭당 연결 1개 유지)
export function ConnectionStatus({ variant = 'inline', isConnected, reconnectAttempts, maxReconnectAttempts, nextRetryDelay, isReconnecting }: ConnectionStatusProps) {

  const getStatusInfo = () => {
    if (isConnected) {
      return {
        color: 'bg-green-500',
        text: '실시간',
        detail: ''
      };
    }

    if (isReconnecting) {
      const seconds = nextRetryDelay ? Math.ceil(nextRetryDelay / 1000) : 0;
      return {
        color: 'bg-yellow-500',
        text: '재연결 중',
        detail: `(${reconnectAttempts}/${maxReconnectAttempts}) ${seconds}초 후`
      };
    }

    return {
      color: 'bg-red-500',
      text: '연결 끊김',
      detail: ''
    };
  };

  const status = getStatusInfo();

  if (variant === 'floating') {
    return (
      <div className="fixed bottom-4 left-4 z-40 flex items-center gap-2 px-3 py-2 rounded-lg bg-crt-bg/90 border border-crt-line">
        <span className={`w-2 h-2 rounded-full ${status.color} ${isReconnecting ? 'animate-pulse' : ''}`} />
        <span className="text-xs text-crt-fg">{status.text}</span>
        {status.detail && (
          <span className="text-xs text-crt-dim">{status.detail}</span>
        )}
      </div>
    );
  }

  return (
    <div className="flex items-center gap-2" role="status" aria-live="polite">
      <span className={`w-2 h-2 rounded-full ${status.color} ${isReconnecting ? 'animate-pulse' : ''}`} />
      <span className="text-xs text-crt-dim">{status.text}</span>
      {status.detail && (
        <span className="text-xs text-crt-dim">{status.detail}</span>
      )}
    </div>
  );
}
