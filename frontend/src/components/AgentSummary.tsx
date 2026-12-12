import { useMemo } from 'react';
import type { ApiIssue } from '../services/api';

interface AgentInfo {
  id: string;
  name: string;
  icon: string;
}

interface AgentSummaryProps {
  issues: ApiIssue[];
}

// 에이전트 정의 (순서: representative, planner, designer, developer, qa)
const AGENTS: AgentInfo[] = [
  { id: 'representative', name: '대표', icon: '👤' },
  { id: 'planner', name: '기획', icon: '📋' },
  { id: 'designer', name: '디자인', icon: '🎨' },
  { id: 'developer', name: '개발', icon: '💻' },
  { id: 'qa', name: 'QA', icon: '🔍' }
];

/** 에이전트별 현재 보유 이슈 수를 표시하는 컴포넌트 */
export function AgentSummary({ issues }: AgentSummaryProps) {
  // 종료(closed) 단계를 제외한 모든 이슈 카운트
  const activeIssues = useMemo(() => {
    return issues.filter(issue => issue.stage !== 'closed');
  }, [issues]);

  // 에이전트별 이슈 수 계산
  const agentIssueCounts = useMemo(() => {
    const counts: Record<string, number> = {};

    for (const agent of AGENTS) {
      // 각 에이전트가 담당하는 단계 정의
      const stages = getAgentStages(agent.id);
      counts[agent.id] = activeIssues.filter(issue => stages.includes(issue.stage)).length;
    }

    return counts;
  }, [activeIssues]);

  // 이슈가 있는 에이전트만 필터링 (0개인 에이전트는 노출하지 않음)
  const visibleAgents = AGENTS.filter(agent => agentIssueCounts[agent.id] > 0);

  return (
    <section className="px-4 py-6 sm:px-6 lg:px-8" aria-label="현황판">
      <div className="border-2 border-crt-line p-4">
        {/* 상단: 총 이슈 수 */}
        <div className="flex items-center justify-between mb-4">
          <div>
            <span className="text-3xl font-bold">{activeIssues.length}</span>
            <span className="ml-2 text-sm text-crt-dim">Total</span>
          </div>
        </div>

        {/* 하단: 에이전트별 보유 이슈 */}
        {visibleAgents.length > 0 ? (
          <div className="flex flex-wrap gap-3">
            {visibleAgents.map(agent => (
              <div
                key={agent.id}
                className="flex items-center gap-2 px-3 py-2 border border-crt-line rounded hover:bg-crt-fg/10 transition-colors"
                aria-label={`${agent.name} 에이전트, ${agentIssueCounts[agent.id]}개 이슈 보유`}
              >
                <span className="text-xl" role="img" aria-hidden="true">
                  {agent.icon}
                </span>
                <span className="text-sm text-crt-dim">{agent.name}</span>
                <span className="ml-1 text-lg font-bold">{agentIssueCounts[agent.id]}</span>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-sm text-crt-dim py-2">
            진행 중인 이슈가 없습니다.
          </div>
        )}
      </div>
    </section>
  );
}

/** 에이전트별 담당 단계 매핑 */
function getAgentStages(agentId: string): string[] {
  switch (agentId) {
    case 'representative':
      // 대표: 대기, 확인, 종료 단계
      return ['pending', 'confirm', 'closed'];
    case 'planner':
      // 기획: 착수, 기획, 재검토
      return ['kickoff', 'planning', 'review'];
    case 'designer':
      // 디자인: 디자인만
      return ['design'];
    case 'developer':
      // 개발: 개발, 배포
      return ['development', 'deploy'];
    case 'qa':
      // QA: QA만
      return ['qa'];
    default:
      return [];
  }
}

export default AgentSummary;
