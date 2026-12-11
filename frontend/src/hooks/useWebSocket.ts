import { useState, useEffect, useRef } from 'react';

interface UseWebSocketReturn {
  isConnected: boolean;
  connect: (options?: any) => void;
  disconnect: () => void;
}

export function useWebSocket(url: string = 'ws://localhost:8000/ws'): UseWebSocketReturn {
  const [isConnected, setIsConnected] = useState(false);
  const ws = useRef<WebSocket | null>(null);

  const connect = (options?: any) => {
    if (ws.current?.readyState === WebSocket.OPEN) return;

    ws.current = new WebSocket(url);

    ws.current.onopen = () => {
      setIsConnected(true);
      console.log('WebSocket connected');

      // 옵션을 받아서 메시지 전송 (예: 구독 요청)
      if (options) {
        ws.current?.send(JSON.stringify(options));
      }
    };

    ws.current.onclose = () => {
      setIsConnected(false);
      console.log('WebSocket disconnected');
    };

    ws.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);

        // 전역 이벤트로_dispatch (컴포넌트에서 수신)
        window.dispatchEvent(new CustomEvent('ws-message', { detail: data }));
      } catch (error) {
        console.error('WebSocket message parse error:', error);
      }
    };

    ws.current.onerror = (error) => {
      console.error('WebSocket error:', error);
      setIsConnected(false);
    };
  };

  const disconnect = () => {
    if (ws.current) {
      ws.current.close();
      ws.current = null;
    }
  };

  useEffect(() => {
    return () => {
      disconnect();
    };
  }, []);

  return { isConnected, connect, disconnect };
}
