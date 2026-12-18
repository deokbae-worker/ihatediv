import { useEffect, useId, useRef, useState } from 'react';
import { api, type ApiIssue, type RepoHealth, type ServerStatus } from '../services/api';
import { secretaryAlerts, type AlertKind, type AlertTarget } from '../services/secretary';
import secretaryImage from '../assets/secretary.png';
import { useBackToClose } from '../hooks/useBackToClose';

// 서버 현황을 다시 읽는 주기 (실시간 알림이 오면 그때도 바로 읽는다)
const STATUS_POLL_MS = 30_000;

const KIND_CLASS: Record<AlertKind, string> = {
  이상: 'text-red-400',
  긴급: 'text-yellow-400',
  병목: 'text-blue-400',
  점검: 'text-orange-400'
};

interface SecretaryProps {
  issues: ApiIssue[];
  /** 실시간 연결이 완전히 끊겼는지 (재연결 중은 제외) */
  wsDown: boolean;
  /** 알림을 누르면 그 탭을 열고 해당 위치로 이동한다 */
  onNavigate: (target: AlertTarget) => void;
}

/** 좌측 하단에 고정된 비서: 이상·긴급 이슈·병목을 모아 알린다 */
export function Secretary({ issues, wsDown, onNavigate }: SecretaryProps) {
  const [status, setStatus] = useState<ServerStatus | null>(null);
  // 저장소 점검 결과 (서버가 5분 동안 함께 쓰므로 30초마다 읽어도 GitHub 호출은 늘지 않는다)
  const [health, setHealth] = useState<RepoHealth | null>(null);
  // 기획자의 착수 질문에 답을 기다리는 이슈 (긴급 알림으로 보인다)
  const [waiting, setWaiting] = useState<Array<{ repo: string; id: number }>>([]);
  const [statusFailed, setStatusFailed] = useState(false);
  const [open, setOpen] = useState(false);
  // 알림 목록도 팝업이라 뒤로가기(모바일 뒤로가기 버튼 포함)로 닫는다
  useBackToClose(open, () => setOpen(false));
  // 실행 시간 계산용 현재 시각 (현황을 읽을 때마다 갱신)
  const [now, setNow] = useState(() => Date.now());
  const panelId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  // 비서 버튼과 알림 목록을 감싼 영역 (이 밖을 누르면 목록을 닫는다)
  const rootRef = useRef<HTMLDivElement>(null);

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
      // 점검 실패는 비서의 다른 알림을 막지 않도록 조용히 넘긴다
      try {
        const h = await api.getRepoHealth();
        if (!cancelled) setHealth(h);
      } catch {
        // 점검 결과 없이 나머지 알림만 보인다
      }
      try {
        const questions = await api.getKickoffQuestions();
        if (!cancelled) setWaiting(questions.map(q => ({ repo: q.repo, id: q.issue_number })));
      } catch {
        // 질문 목록 없이 나머지 알림만 보인다
      }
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

  // 열린 상태에서 비서 영역 밖을 누르면 닫는다 (초점은 누른 곳에 그대로 둔다)
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (rootRef.current && e.target instanceof Node && !rootRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    return () => document.removeEventListener('pointerdown', onPointerDown);
  }, [open]);

  const alerts = secretaryAlerts({ issues, status, statusFailed, wsDown, now, health, waiting });

  // 알림을 누르면 패널을 닫고 해당 위치로 이동한다
  const go = (target: AlertTarget) => {
    setOpen(false);
    onNavigate(target);
  };
  const summary = alerts.length === 0 ? '알릴 문제가 없습니다' : `알림 ${alerts.length}건`;

  return (
    <div ref={rootRef} className="fixed left-4 sm:left-6 lg:left-8 z-40" style={{ bottom: 'calc(1rem + env(safe-area-inset-bottom, 0px))' }}>
      {open && (
        <section
          id={panelId}
          aria-label="비서 알림"
          className="absolute bottom-full left-0 mb-2 w-80 max-w-[calc(100vw-2rem)] max-h-[60vh] overflow-y-auto border-2 border-crt-line bg-screen text-crt-fg shadow-lg p-3"
        >
          {alerts.length === 0 ? (
            <p className="text-sm text-crt-dim">지금은 급한 일이나 막힌 곳이 없습니다.</p>
          ) : (
            <ul className="space-y-2">
              {alerts.map(alert => (
                <li key={`${alert.kind}:${alert.text}`} className="text-sm leading-snug">
                  {alert.target ? (
                    // 이동할 곳이 있는 알림은 버튼으로 둔다 (누르면 그 탭의 해당 카드로 이동)
                    <button
                      type="button"
                      onClick={() => alert.target && go(alert.target)}
                      className="w-full text-left px-1 py-1 -mx-1 hover:bg-crt-line/20"
                    >
                      <span className={`font-semibold mr-1 ${KIND_CLASS[alert.kind]}`}>[{alert.kind}]</span>
                      {alert.text}
                      <span aria-hidden="true" className="text-crt-dim"> →</span>
                    </button>
                  ) : (
                    <>
                      <span className={`font-semibold mr-1 ${KIND_CLASS[alert.kind]}`}>[{alert.kind}]</span>
                      {alert.text}
                    </>
                  )}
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
        // 박스 없이 이미지만 보인다. 누르는 영역은 56px로 두고, 키보드 초점은 전역 :focus-visible 외곽선으로 보인다
        className="relative w-14 h-14 flex items-center justify-center hover:brightness-110 transition-[filter]"
      >
        {/* 원본 비서를 형광 초록 명암으로 다시 칠한 그림. 글자처럼 초록빛이 번지게 한다 */}
        <img
          src={secretaryImage}
          alt=""
          aria-hidden="true"
          className="w-14 h-14"
          style={{ filter: 'drop-shadow(0 0 4px rgb(var(--glow-rgb) / 0.6))' }}
        />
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
