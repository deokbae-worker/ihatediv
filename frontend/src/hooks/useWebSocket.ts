import { useState, useEffect, useRef, useCallback } from 'react';

export interface WebSocketStatus {
  isConnected: boolean;
  reconnectAttempts: number;
  maxReconnectAttempts: number;
  nextRetryDelay: number | null; // 다음 재시도까지 남은 시간 (ms), 연결됨이면 null
  isReconnecting: boolean;      // 재연결 시도 중인지 여부
}

export interface UseWebSocketReturn extends WebSocketStatus {
  connect: () => void;
  disconnect: () => void;
}

const MAX_RECONNECT_ATTEMPTS = 10;
const BASE_RECONNECT_DELAY = 1000;

interface UseWebSocketOptions {
  /** 마운트 시 자동 연결 (기본값: true) */
  autoConnect?: boolean;
}

export function useWebSocket(url?: string, options: UseWebSocketOptions = {}): UseWebSocketReturn {
  const { autoConnect = true } = options;
  // 현재 접속한 호스트를 기준으로 WebSocket URL 결정 (https면 wss, http면 ws)
  const wsUrl = url ?? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`;
  const [status, setStatus] = useState<WebSocketStatus>({
    isConnected: false,
    reconnectAttempts: 0,
    maxReconnectAttempts: MAX_RECONNECT_ATTEMPTS,
    nextRetryDelay: null,
    isReconnecting: false
  });

  const ws = useRef<WebSocket | null>(null);
  const reconnectAttempts = useRef(0);
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const countdownInterval = useRef<ReturnType<typeof setInterval> | null>(null);

  // 순환 참조(connect <-> scheduleReconnect) 방지를 위한 ref
  const connectRef = useRef<() => void>(() => {});

  // 재시도 카운트다운 타이머 (UI 표시용)
  const startCountdown = useCallback((delayMs: number) => {
    if (countdownInterval.current) {
      clearInterval(countdownInterval.current);
    }

    let remaining = delayMs;
    countdownInterval.current = setInterval(() => {
      remaining -= 100;
      setStatus(prev => ({ ...prev, nextRetryDelay: Math.max(0, remaining) }));
    }, 100);
  }, []);

  const stopCountdown = useCallback(() => {
    if (countdownInterval.current) {
      clearInterval(countdownInterval.current);
      countdownInterval.current = null;
    }
    setStatus(prev => ({ ...prev, nextRetryDelay: null, isReconnecting: false }));
  }, []);

  const scheduleReconnect = useCallback(() => {
    if (reconnectAttempts.current >= MAX_RECONNECT_ATTEMPTS) {
      console.error('[ws] 최대 재연결 시도 횟수 초과');
      setStatus(prev => ({ ...prev, isReconnecting: false, nextRetryDelay: null }));
      return;
    }

    const delay = BASE_RECONNECT_DELAY * Math.pow(2, reconnectAttempts.current);
    reconnectAttempts.current += 1;

    console.log(`[ws] ${delay}ms 후 재연결 시도 (${reconnectAttempts.current}/${MAX_RECONNECT_ATTEMPTS})`);

    setStatus(prev => ({
      ...prev,
      reconnectAttempts: reconnectAttempts.current,
      isReconnecting: true,
      nextRetryDelay: delay
    }));

    startCountdown(delay);

    reconnectTimeout.current = setTimeout(() => {
      stopCountdown();
      connectRef.current();
    }, delay);
  }, [startCountdown, stopCountdown]);

  const connect = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) return;

    ws.current = new WebSocket(wsUrl);

    ws.current.onopen = () => {
      setStatus({
        isConnected: true,
        reconnectAttempts: 0,
        maxReconnectAttempts: MAX_RECONNECT_ATTEMPTS,
        nextRetryDelay: null,
        isReconnecting: false
      });
      reconnectAttempts.current = 0;
      stopCountdown();
    };

    ws.current.onclose = () => {
      setStatus(prev => ({ ...prev, isConnected: false }));
      scheduleReconnect();
    };

    ws.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        window.dispatchEvent(new CustomEvent('ws-message', { detail: data }));
      } catch (error) {
        console.error('WebSocket message parse error:', error);
      }
    };

    ws.current.onerror = () => {
      setStatus(prev => ({ ...prev, isConnected: false }));
    };
  }, [scheduleReconnect, stopCountdown, wsUrl]);

  // connectRef를 통해 최신 connect 함수에 접근 (의존성 없이 참조)
  useEffect(() => {
    connectRef.current = connect;
  }, [connect]);

  const disconnect = useCallback(() => {
    if (reconnectTimeout.current) {
      clearTimeout(reconnectTimeout.current);
    }
    stopCountdown();
    if (ws.current) {
      ws.current.close();
      ws.current = null;
    }
  }, [stopCountdown]);

  // 마운트 시 자동 연결, 언마운트 시 해제
  useEffect(() => {
    if (autoConnect) {
      connectRef.current();
    }
    return () => {
      disconnect();
      if (countdownInterval.current) {
        clearInterval(countdownInterval.current);
      }
    };
  }, [autoConnect, disconnect]);

  return { ...status, connect, disconnect };
}
