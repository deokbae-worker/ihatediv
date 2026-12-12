interface ConnectionStatusProps {
  /** 상태 표시 위치: 'inline' (헤더용) 또는 'floating' (우하단 플로팅) */
  variant?: 'inline' | 'floating';
}

/**
 * 데이터 동기화 상태 표시 컴포넌트
 * - polling 주기: 30초
 */
export function ConnectionStatus({ variant = 'inline' }: ConnectionStatusProps) {
  // polling은 백그라운드에서 동작하므로 별도의 상태 표시는 불필요
  // 필요 시 마지막 업데이트 시간 등을 표시할 수 있음
  
  const status = {
    color: 'bg-green-500',
    text: '실시간',
    detail: ''
  };

  if (variant === 'floating') {
    return (
      <div className="fixed bottom-4 left-4 z-40 flex items-center gap-2 px-3 py-2 rounded-lg bg-crt-bg/90 border border-crt-line">
        <span className={`w-2 h-2 rounded-full ${status.color}`} />
        <span className="text-xs text-crt-fg">{status.text}</span>
        {status.detail && (
          <span className="text-xs text-crt-dim">{status.detail}</span>
        )}
      </div>
    );
  }

  return (
    <div className="flex items-center gap-2" role="status" aria-live="polite">
      <span className={`w-2 h-2 rounded-full ${status.color}`} />
      <span className="text-xs text-crt-dim">{status.text}</span>
      {status.detail && (
        <span className="text-xs text-crt-dim">{status.detail}</span>
      )}
    </div>
  );
}
