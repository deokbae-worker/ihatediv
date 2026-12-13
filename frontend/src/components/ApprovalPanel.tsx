import { useCallback, useEffect, useState } from 'react';
import { api, type PendingApproval } from '../services/api';
import { issueRef } from '../services/format';

// 저장소를 아는 요청은 "저장소#번호", 모르면 "#번호"로 부른다
const approvalRef = (a: PendingApproval) => (a.repo ? issueRef(a.repo, a.issue_number) : `#${a.issue_number}`);

/** 확인 단계에서 대표의 응답을 기다리는 이슈를 보여주고 승인(종료)·반려(재고)하는 패널 (대기 건이 없으면 표시하지 않음) */
export function ApprovalPanel() {
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  // 응답 처리 중인 이슈 번호 (중복 클릭 방지)
  const [busy, setBusy] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      return await api.getApprovals();
    } catch (error) {
      console.error('승인 목록 로딩 실패:', error);
      return null;
    }
  }, []);

  useEffect(() => {
    // 언마운트 뒤에 상태를 바꾸지 않도록 취소 플래그를 둔다
    let cancelled = false;
    const refresh = async () => {
      const list = await load();
      if (!cancelled && list) setApprovals(list);
    };
    void refresh();
    // 에이전트가 승인을 요청하거나 다른 화면에서 처리돼도 갱신되도록 WebSocket 메시지마다 다시 읽는다
    window.addEventListener('ws-message', refresh);
    return () => {
      cancelled = true;
      window.removeEventListener('ws-message', refresh);
    };
  }, [load]);

  const respond = async (target: PendingApproval, approve: boolean) => {
    const issueNumber = target.issue_number;
    setBusy(issueNumber);
    try {
      await api.respondApproval(issueNumber, approve);
      setMessage({ type: 'success', text: `이슈 ${approvalRef(target)}을(를) ${approve ? '승인해 종료로' : '반려해 재고로'} 옮겼습니다.` });
      const list = await load();
      if (list) setApprovals(list);
    } catch (error) {
      console.error('승인 처리 실패:', error);
      setMessage({ type: 'error', text: '처리에 실패했습니다. 다시 시도해주세요.' });
    } finally {
      setBusy(null);
    }
  };

  if (approvals.length === 0 && !message) return null;

  return (
    <section className="px-4 sm:px-6 lg:px-8" aria-label="확인 대기">
      <div className="border-2 border-crt-line p-4">
        <h2 className="text-base font-semibold mb-2">확인 대기 ({approvals.length})</h2>
        <ul className="space-y-2">
          {approvals.map(a => (
            <li key={a.issue_number} className="flex flex-wrap items-center justify-between gap-2 border border-crt-line p-2">
              <span className="text-sm">이슈 {approvalRef(a)} · {a.stage}</span>
              <span className="flex gap-2">
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a, true)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line bg-crt-fg/20 hover:bg-crt-fg/30 disabled:opacity-50"
                >
                  승인
                </button>
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a, false)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line hover:bg-crt-line/10 disabled:opacity-50"
                >
                  반려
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
