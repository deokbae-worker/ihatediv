import { useCallback, useEffect, useState } from 'react';
import { api, type PendingApproval } from '../services/api';
import { issueRef } from '../services/format';

// 저장소를 아는 요청은 "저장소#번호", 모르면 "#번호"로 부른다
const approvalRef = (a: PendingApproval) => (a.repo ? issueRef(a.repo, a.issue_number) : `#${a.issue_number}`);

// 온보딩 질문 코멘트에서 "1. ..." 형태의 질문 줄만 뽑는다 (질문 코멘트가 아니면 빈 목록)
const parseQuestions = (text?: string | null): string[] =>
  text?.startsWith('## ❓ 온보딩 질문') ? text.split('\n').map(l => l.trim()).filter(l => /^\d+[.)]\s*\S/.test(l)) : [];

/** QA 단계에서 대표의 화면 확인을 기다리는 이슈를 보여주고 종료(이슈 닫힘)·대기(재작업)로 응답하는 패널 (대기 건이 없으면 표시하지 않음) */
export function ApprovalPanel() {
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  // 응답 처리 중인 이슈 번호 (중복 클릭 방지)
  const [busy, setBusy] = useState<number | null>(null);
  // 이슈별 답변·사유 입력값 (대기로 돌릴 때 이슈 코멘트로 남고, 온보딩 질문의 답변이 된다)
  const [answers, setAnswers] = useState<Record<number, string>>({});
  // 질문이 여러 개일 때 질문별 답변 (이슈 번호 → 질문 순서 → 답)
  const [qAnswers, setQAnswers] = useState<Record<number, string[]>>({});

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
      // 질문별 답변이 있으면 "번호. 답" 줄로 합쳐 보낸다 (빈 답은 "(답변 없음)")
      const questions = parseQuestions(target.last_comment);
      const perQuestion = questions
        .map((q, i) => `${q.match(/^\d+/)?.[0] ?? i + 1}. ${qAnswers[issueNumber]?.[i]?.trim() || '(답변 없음)'}`)
        .join('\n');
      await api.respondApproval(issueNumber, approve, questions.length > 0 ? perQuestion : answers[issueNumber] ?? '');
      setAnswers(prev => ({ ...prev, [issueNumber]: '' }));
      setQAnswers(prev => ({ ...prev, [issueNumber]: [] }));
      setMessage({ type: 'success', text: `이슈 ${approvalRef(target)}을(를) ${approve ? '종료했습니다(이슈 닫힘).' : '대기로 돌려 재작업합니다.'}` });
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
    <section className="px-4 sm:px-6 lg:px-8" aria-label="QA 대기">
      <div className="border-2 border-crt-line p-4">
        <h2 className="text-base font-semibold mb-2">QA 대기 ({approvals.length})</h2>
        <ul className="space-y-6">
          {approvals.map(a => (
            <li key={a.issue_number} className="flex flex-wrap items-center justify-between gap-x-2 gap-y-6 border border-crt-line p-4">
              <span className="text-sm">이슈 {approvalRef(a)} · {a.stage}</span>
              {parseQuestions(a.last_comment).length > 0 ? (
                // 질문마다 답변칸을 둔다
                parseQuestions(a.last_comment).map((q, i) => (
                  <label key={q} className="basis-full text-sm leading-relaxed">
                    <span className="block mb-2">{q}</span>
                    <textarea
                      value={qAnswers[a.issue_number]?.[i] ?? ''}
                      onChange={e =>
                        setQAnswers(prev => {
                          const next = [...(prev[a.issue_number] ?? [])];
                          next[i] = e.target.value;
                          return { ...prev, [a.issue_number]: next };
                        })
                      }
                      rows={3}
                      className="w-full border-2 border-crt-line bg-screen p-2"
                    />
                  </label>
                ))
              ) : (
                <>
                  {a.last_comment && (
                    <pre className="basis-full whitespace-pre-wrap break-words border border-crt-line p-2 text-sm font-sans max-h-64 overflow-y-auto">
                      {a.last_comment}
                    </pre>
                  )}
                  <label className="basis-full text-sm leading-relaxed">
                    <span className="block mb-2">답변 또는 사유 (대기로 돌릴 때 이슈에 남습니다)</span>
                    <textarea
                      value={answers[a.issue_number] ?? ''}
                      onChange={e => setAnswers(prev => ({ ...prev, [a.issue_number]: e.target.value }))}
                      rows={3}
                      className="w-full border-2 border-crt-line bg-screen p-2"
                    />
                  </label>
                </>
              )}
              <span className="flex gap-2 mt-2">
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a, true)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line bg-crt-fg/20 hover:bg-crt-fg/30 disabled:opacity-50"
                >
                  {busy === a.issue_number ? '처리 중...' : '종료'}
                </button>
                <button
                  type="button"
                  disabled={busy === a.issue_number}
                  onClick={() => void respond(a, false)}
                  className="px-3 py-1 min-h-[44px] border-2 border-crt-line hover:bg-crt-line/10 disabled:opacity-50"
                >
                  {busy === a.issue_number ? '처리 중...' : '대기'}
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
