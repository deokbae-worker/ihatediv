import { useEffect, useId, useRef, useState } from 'react';
import { api, type ApiIssue, type ServerStatus } from '../services/api';
import { secretaryAlerts, type AlertKind } from '../services/secretary';
import secretaryImage from '../assets/secretary.png';

// 서버 현황을 다시 읽는 주기 (실시간 알림이 오면 그때도 바로 읽는다)
const STATUS_POLL_MS = 30_000;

const KIND_CLASS: Record<AlertKind, string> = {
  이상: 'text-red-400',
  긴급: 'text-yellow-400',
  병목: 'text-blue-400'
};

interface SecretaryProps {
  issues: ApiIssue[];
  /** 실시간 연결이 완전히 끊겼는지 (재연결 중은 제외) */
  wsDown: boolean;
}

/** 좌측 하단에 고정된 비서: 이상·긴급 이슈·병목을 모아 알린다 */
export function Secretary({ issues, wsDown }: SecretaryProps) {
  const [status, setStatus] = useState<ServerStatus | null>(null);
  const [statusFailed, setStatusFailed] = useState(false);
  const [open, setOpen] = useState(false);
  // 실행 시간 계산용 현재 시각 (현황을 읽을 때마다 갱신)
  const [now, setNow] = useState(() => Date.now());
  const panelId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await api.getStatus();
        if (cancelled) return;
        setStatus(data);
        setStatusFailed(false);
      } catch {
        if (!cancelled) setStatusFailed(true);
      }
      if (!cancelled) setNow(Date.now());
    };
    void load();
    const timer = setInterval(load, STATUS_POLL_MS);
    // 단계 변경 알림이 오면 작업 현황도 바뀌었을 수 있으므로 바로 다시 읽는다
    window.addEventListener('ws-message', load);
    return () => {
      cancelled = true;
      clearInterval(timer);
      window.removeEventListener('ws-message', load);
    };
  }, []);

  // 열린 상태에서 Escape를 누르면 닫고 비서 버튼으로 초점을 돌린다
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      setOpen(false);
      buttonRef.current?.focus();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  const alerts = secretaryAlerts({ issues, status, statusFailed, wsDown, now });
  const summary = alerts.length === 0 ? '알릴 문제가 없습니다' : `알림 ${alerts.length}건`;

  return (
    <div className="fixed left-4 z-40" style={{ bottom: 'calc(1rem + env(safe-area-inset-bottom, 0px))' }}>
      {open && (
        <section
          id={panelId}
          aria-label="비서 알림"
          className="absolute bottom-full left-0 mb-2 w-80 max-w-[calc(100vw-2rem)] max-h-[60vh] overflow-y-auto border-2 border-crt-line bg-crt-bg text-crt-fg shadow-lg p-3"
        >
          <h2 className="text-sm font-semibold mb-2">비서</h2>
          {alerts.length === 0 ? (
            <p className="text-sm text-crt-dim">지금은 급한 일이나 막힌 곳이 없습니다.</p>
          ) : (
            <ul className="space-y-2">
              {alerts.map(alert => (
                <li key={`${alert.kind}:${alert.text}`} className="text-sm leading-snug">
                  <span className={`font-semibold mr-1 ${KIND_CLASS[alert.kind]}`}>[{alert.kind}]</span>
                  {alert.text}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen(v => !v)}
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        aria-label={`비서: ${summary}`}
        className="relative w-14 h-14 bg-crt-fg/20 border-2 border-crt-line shadow-lg hover:bg-crt-fg/30 transition-colors flex items-center justify-center"
      >
        <img src={secretaryImage} alt="" aria-hidden="true" className="w-10 h-10" />
        {/* 알림 개수 배지: 이상이 하나라도 있으면 빨강, 아니면 노랑 */}
        {alerts.length > 0 && (
          <span
            aria-hidden="true"
            className={`absolute -top-2 -right-2 min-w-[1.5rem] h-6 px-1 flex items-center justify-center text-xs font-bold text-black ${
              alerts.some(a => a.kind === '이상') ? 'bg-red-400' : 'bg-yellow-400'
            }`}
          >
            {alerts.length}
          </span>
        )}
      </button>

      {/* 화면 읽기 프로그램에 알림 개수 변화를 알린다 */}
      <p role="status" className="sr-only">
        {summary}
      </p>
    </div>
  );
}
