import { useMemo } from 'react';
import type { ApiIssue } from '../services/api';

interface AgentSummaryProps {
  issues: ApiIssue[];
}

// 현황판 컬럼 정의: 대기 / 작업(착수+기획+디자인+개발+QA+배포) / 확인 / 재고
const COLUMNS: Array<{ id: string; name: string; stages: string[] }> = [
  { id: 'pending', name: '대기', stages: ['pending'] },
  { id: 'work', name: '작업', stages: ['kickoff', 'planning', 'design', 'development', 'qa', 'deploy'] },
  { id: 'confirm', name: '확인', stages: ['confirm'] },
  { id: 'review', name: '재고', stages: ['review'] }
];

/** 컬럼별 이슈 수를 보여주는 현황판 (4개 컬럼) */
export function AgentSummary({ issues }: AgentSummaryProps) {
  // 컬럼별 이슈 수 계산
  const columnCounts = useMemo(() => {
    const counts: Record<string, number> = {};

    for (const column of COLUMNS) {
      counts[column.id] = issues.filter(issue =>
        column.stages.includes(issue.stage)
      ).length;
    }

    return counts;
  }, [issues]);

  return (
    <section className="px-4 py-6 sm:px-6 lg:px-8" aria-label="현황판">
      <div className="border-2 border-crt-line p-4">
        {/* 4개 컬럼 */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {COLUMNS.map(column => (
            <div
              key={column.id}
              className="border-2 border-crt-line rounded p-3 text-center"
            >
              <span className="text-sm text-crt-dim block mb-1">{column.name}</span>
              <span className="text-lg font-bold text-crt-fg">
                {columnCounts[column.id] === 0 ? '-' : columnCounts[column.id]}
              </span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default AgentSummary;
