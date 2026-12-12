import { useMemo } from 'react';
import type { ApiIssue } from '../services/api';

interface AgentSummaryProps {
  issues: ApiIssue[];
}

/** 현재 진행 중인 이슈 수를 표시하는 컴포넌트 */
export function AgentSummary({ issues }: AgentSummaryProps) {
  // 종료(closed) 단계를 제외한 모든 이슈 카운트
  const activeIssues = useMemo(() => {
    return issues.filter(issue => issue.stage !== 'closed');
  }, [issues]);

  return (
    <section className="px-4 py-6 sm:px-6 lg:px-8" aria-label="현황판">
      <div className="border-2 border-crt-line p-4">
        <div className="flex items-center justify-between">
          <span className="text-sm text-crt-dim">Total</span>
          <span className="ml-2 text-3xl font-bold">{activeIssues.length}</span>
        </div>
      </div>
    </section>
  );
}


export default AgentSummary;
