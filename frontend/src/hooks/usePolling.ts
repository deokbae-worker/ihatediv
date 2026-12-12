import { useState, useEffect, useRef, useCallback } from 'react';

export interface UsePollingReturn {
  isPolling: boolean;
  lastUpdated: Date | null;
}

interface UsePollingOptions {
  /** polling 주기 (ms), 기본값: 30초 */
  interval?: number;
  /** 자동 시작 (기본값: true) */
  autoStart?: boolean;
}

export function usePolling(onUpdate: () => void, options: UsePollingOptions = {}): UsePollingReturn {
  const { interval = 30000, autoStart = true } = options;
  const [isPolling, setIsPolling] = useState(false);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const start = useCallback(() => {
    if (intervalRef.current) return;
    
    setIsPolling(true);
    intervalRef.current = setInterval(() => {
      onUpdate();
      setLastUpdated(new Date());
    }, interval);
  }, [onUpdate, interval]);

  const stop = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    setIsPolling(false);
  }, []);

  useEffect(() => {
    if (autoStart) {
      start();
    }
    
    return () => {
      stop();
    };
  }, [autoStart, start, stop]);

  return { isPolling, lastUpdated };
}
