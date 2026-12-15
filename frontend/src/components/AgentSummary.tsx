import { useMemo } from 'react';
import type { ApiIssue } from '../services/api';
import { stageAnchor } from '../services/format';

interface AgentSummaryProps {
  issues: ApiIssue[];
  // 칸을 누르면 보드의 해당 칸(앵커 id)으로 이동한다
  onSelect: (anchor: string) => void;
}

// 현황판 컬럼 정의: 대기 / 작업(기획 및 디자인 + 개발 및 배포 + QA) / 종료. 작업은 보드의 첫 작업 칸(기획 및 디자인)으로 간다
const COLUMNS: Array<{ id: string; name: string; stages: string[]; target: string }> = [
  { id: 'pending', name: '대기', stages: ['pending'], target: 'pending' },
  { id: 'work', name: '작업', stages: ['planning', 'development', 'qa'], target: 'planning' },
  { id: 'closed', name: '종료', stages: ['closed'], target: 'closed' }
];

/** 컬럼별 이슈 수를 보여주는 현황판 (3개 컬럼) */
export function AgentSummary({ issues, onSelect }: AgentSummaryProps) {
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
        {/* 3개 컬럼 */}
        <div className="grid grid-cols-3 gap-4">
          {COLUMNS.map(column => (
            <button
              type="button"
              key={column.id}
              onClick={() => onSelect(stageAnchor(column.target))}
              aria-label={`${column.name} ${columnCounts[column.id]}건, 보드의 ${column.name} 칸으로 이동`}
              className="border-2 border-crt-line rounded p-3 text-center hover:bg-crt-line/20"
            >
              <span className="text-sm text-crt-dim block mb-1">{column.name}</span>
              <span className="text-lg font-bold text-crt-fg">
                {columnCounts[column.id] === 0 ? '-' : columnCounts[column.id]}
              </span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

export default AgentSummary;
