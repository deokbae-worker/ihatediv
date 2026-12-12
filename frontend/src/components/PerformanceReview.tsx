import { useState, useEffect } from 'react';
import { githubService } from '../services/github';
import type { PerformanceMetrics } from '../services/github';

const INITIAL_METRICS: PerformanceMetrics = {
  totalIssues: 0,
  completedIssues: 0,
  averageCompletionTime: '0시간',
  stageData: [
    { stage: 'planning', count: 0, avgHours: 0 },
    { stage: 'design', count: 0, avgHours: 0 },
    { stage: 'development', count: 0, avgHours: 0 },
    { stage: 'qa', count: 0, avgHours: 0 },
    { stage: 'deploy', count: 0, avgHours: 0 }
  ]
};

const STAGE_LABELS: Record<string, string> = {
  planning: '기획',
  design: '디자인',
  development: '개발',
  qa: 'QA',
  deploy: '배포'
};

export function PerformanceReview() {
  const [metrics, setMetrics] = useState<PerformanceMetrics>(INITIAL_METRICS);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function loadStats() {
      try {
        const issues = await githubService.fetchIssues();
        const stats = await githubService.getIssuesStats(issues);
        setMetrics(stats);
      } catch (error) {
        console.error('통계 로딩 실패:', error);
      } finally {
        setIsLoading(false);
      }
    }

    loadStats();
  }, []);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-32 text-muted-foreground" role="region" aria-label="로딩 중">
        <p>통계를 불러오는 중...</p>
      </div>
    );
  }

  const completionRate = metrics.totalIssues > 0
    ? Math.round((metrics.completedIssues / metrics.totalIssues) * 100)
    : 0;

  const maxCount = Math.max(...metrics.stageData.map(s => s.count), 1);

  return (
    <div className="w-full" role="region" aria-label="성과 지표 대시보드">
      <h2 className="text-xl font-semibold mb-6">📊 성과 지표</h2>

      {/* 요약 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <div className="bg-card rounded-lg p-4 border" role="article" aria-label="총 이슈">
          <div className="text-2xl font-bold">{metrics.totalIssues}</div>
          <div className="text-sm text-muted-foreground">총 이슈</div>
        </div>

        <div className="bg-card rounded-lg p-4 border" role="article" aria-label="완료된 이슈">
          <div className="text-2xl font-bold">{metrics.completedIssues}</div>
          <div className="text-sm text-muted-foreground">완료된 이슈</div>
        </div>

        <div className="bg-card rounded-lg p-4 border" role="article" aria-label="완료율">
          <div className="text-2xl font-bold">{completionRate}%</div>
          <div className="text-sm text-muted-foreground">완료율</div>
        </div>

        <div className="bg-card rounded-lg p-4 border" role="article" aria-label="평균 소요 시간">
          <div className="text-2xl font-bold">{metrics.averageCompletionTime}</div>
          <div className="text-sm text-muted-foreground">평균 소요 시간</div>
        </div>
      </div>

      {/* 단계별 분포 */}
      <section className="mb-8" aria-labelledby="stage-distribution">
        <h3 id="stage-distribution" className="text-base font-semibold mb-4">단계별 분포</h3>
        <div className="space-y-3" role="img" aria-label={`단계별 이슈 분포: ${metrics.stageData.map(s => `${STAGE_LABELS[s.stage] || s.stage} ${s.count}`).join(', ')}`}>
          {metrics.stageData.map((stage, index) => (
            <div key={stage.stage} className="flex items-center gap-3">
              <span className="text-sm w-16">{STAGE_LABELS[stage.stage] || stage.stage}</span>
              <div className="flex-1 h-6 bg-muted rounded overflow-hidden">
                <div
                  className="h-full bg-primary transition-all duration-500"
                  style={{
                    width: `${(stage.count / maxCount) * 100}%`,
                    transitionDelay: `${index * 0.1}s`
                  }}
                />
              </div>
              <span className="text-sm w-12 text-right">{stage.count}개</span>
            </div>
          ))}
        </div>
      </section>

      {/* 평균 소요 시간 */}
      <section aria-labelledby="avg-time">
        <h3 id="avg-time" className="text-base font-semibold mb-4">단계별 평균 소요 시간</h3>
        <div className="space-y-2">
          {metrics.stageData.map((stage) => (
            <div key={stage.stage} className="flex items-center justify-between py-2 px-3 bg-muted rounded">
              <span className="text-sm">{STAGE_LABELS[stage.stage] || stage.stage}</span>
              <span className="text-sm font-mono">{stage.avgHours}h</span>
            </div>
          ))}
        </div>
      </section>

      {/* 접근성 대체 텍스트 */}
      <div className="sr-only">
        성과 지표 요약: 총 이슈 {metrics.totalIssues}개 중 {metrics.completedIssues}개 완료,
        완료율 {completionRate}%
      </div>
    </div>
  );
}
