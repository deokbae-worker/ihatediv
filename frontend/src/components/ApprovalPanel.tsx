import { useCallback, useEffect, useState } from 'react';
import { api, type PendingApproval } from '../services/api';

/** 승인 대기 중인 배포 요청을 보여주고 승인·거부하는 패널 (대기 건이 없으면 표시하지 않음) */
export function ApprovalPanel() {
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  // 응답 처리 중인 이슈 번호 (중복 클릭 방지)
  const [busy, setBusy] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setApprovals(await api.getApprovals());
    } catch (error) {
      console.error('승인 목록 로딩 실패:', error);
    }
  }, []);

  useEffect(() => {
    void load();
    // 에이전트가 승인을 요청하거나 다른 화면에서 처리돼도 갱신되도록 WebSocket 메시지마다 다시 읽는다
    const onMessage = () => void load();
    window.addEventListener('ws-message', onMessage);
    return () => window.removeEventListener('ws-message', onMessage);
  }, [load]);

  const respond = async (issueNumber: number, approve: boolean) => {
    setBusy(issueNumber);
    try {
      await api.respondApproval(issueNumber, approve);
      setMessage({ type: 'success', text: `이슈 #${issueNumber} 배포를 ${approve ? '승인' : '거부'}했습니다.` });
      await load();
    } catch (error) {
      console.error('승인 처리 실패:', error);
      setMessage({ type: 'error', text: '처리에 실패했습니다. 다시 시도해주세요.' });
    } finally {
      setBusy(null);
    }
  };

  if (approvals.length === 0 && !message) return null;

  return (
    <section className="px-4 sm:px-6 lg:px-8" aria-label="배포 승인 대기">
      <div className="border-2 border-crt-line p-4">
        <h2 className="text-base font-semibold mb-2">배포 승인 대기 ({approvals.length})</h2>
        <ul className="space-y-2">
          {approvals.map(a => (
            <li key={a.issue_number} className="flex flex-wrap items-center justify-between gap-2 border border-crt-line p-2">
              <span className="text-sm">{a.repo ? `${a.repo} ` : ''}이슈 #{a.issue_number} · {a.stage}</span>
              <span className="flex gap-2">
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a.issue_number, true)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line bg-crt-fg/20 hover:bg-crt-fg/30 disabled:opacity-50"
                >
                  승인
                </button>
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a.issue_number, false)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line hover:bg-crt-line/10 disabled:opacity-50"
                >
                  거부
                </button>
              </span>
            </li>
          ))}
        </ul>
        {message && (
          <p role={message.type === 'error' ? 'alert' : 'status'} className="mt-2 text-sm">
            {message.text}
          </p>
        )}
      </div>
    </section>
  );
}
